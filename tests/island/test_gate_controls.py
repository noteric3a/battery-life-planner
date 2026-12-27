"""The Mini datasheet trainer uses painted controls without changing the circuit."""

from unittest.mock import patch

from battery_quest.common.wiring import strip
from battery_quest.island import gate_lab, gate_practice, island_guide, island_sheet
from battery_quest.island.gate_display import gate_values
from battery_quest.island.island_sheet import has_board_view
from tests.island.test_board_workspace import BoardWindowFixture, BUILDS, board, build, pg


class GateControls(BoardWindowFixture):
    def board_state(self):
        g = self.g
        saves = g.path.parent
        return (
            g.snapshot(), g.bits.copy(), g.start, g.stage, g.hints, g.best.copy(),
            g.past[:], g.future[:], g.page, g.view.crop.copy(), g.view.zoom,
            {path.name: path.read_bytes() for path in saves.iterdir() if path.is_file()},
        )

    def wire_gate(self, number, op, plan=None, *, power_buttons=True):
        self.begin(number)
        g = self.g
        for wire in build(g.pins, plan or BUILDS[number], alternate=True, power_buttons=power_buttons):
            for end in wire:
                self.use(board.point(end))
            self.assertIn(wire, g.wires)
        return next(module for module in g.level.modules if module.op == op)

    def show_gate(self, module):
        self.g.datasheet(module)
        self.frame()
        self.assertEqual(self.g.mode, "sheet")
        self.assertIs(self.g.sheet_module, module)
        return island_guide.practice_area(self.g.level).top + 64

    def copy_visible(self, top):
        g = self.g
        return (gate_practice.copy_rect(top), g.copy_gate) in g.c.targets

    def queued_click(self, rect):
        self.move(rect.center)
        self.press(rect.center)
        self.release(rect.center)

    def test_copy_belongs_to_the_painted_button(self):
        g = self.g
        module = self.wire_gate(8, "AND", "A P2, B P1, P L, K R1, R2 -")
        self.key(pg.K_1)
        self.assertEqual(gate_values(g, module)[0], (0, 1, 0))
        before = self.board_state()
        top = self.show_gate(module)
        copy = gate_practice.copy_rect(top)
        self.assertEqual(g.pin_setting, 1)
        self.assertFalse(self.copy_visible(top))

        key = self.player.meter_key
        key(pg.K_KP1)
        key(pg.K_b)
        self.queued_click(copy)
        self.assertEqual(g.pin_setting, 3)

        self.frame(.032)
        self.assertTrue(self.copy_visible(top))
        key(pg.K_b, mod=pg.KMOD_CTRL)
        key(pg.K_b, repeat=True)
        self.assertEqual(g.pin_setting, 3)
        key(pg.K_b)
        self.assertEqual(g.pin_setting, 1)

        self.frame()
        self.click(gate_practice.input_rects(top, module)[1].center)
        self.assertEqual(g.pin_setting, 0)
        self.assertTrue(self.copy_visible(top))
        self.click(copy.center)
        self.assertEqual(g.pin_setting, 1)
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.board_state(), before)

    def test_unmounted_and_lesson_gates_keep_an_independent_copy(self):
        g = self.g
        module = self.wire_gate(8, "AND")
        index = g.level.modules.index(module)
        self.use(board.body(g, index).center, button=3)
        self.assertIsNone(g.slots[index])
        before = self.board_state()
        top = self.show_gate(module)
        self.assertEqual(g.sheet_return, "play")
        self.assertFalse(has_board_view(g, module))
        self.assertFalse(self.copy_visible(top))
        self.key(pg.K_1)
        self.key(pg.K_b)
        self.click(gate_practice.copy_rect(top).center)
        self.assertEqual(g.pin_setting, 2)
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.board_state(), before)

        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertIsNotNone(g.slots[index])
        self.key(pg.K_2)
        before = self.board_state()
        g.teach()
        self.frame()
        self.key(pg.K_RETURN)
        self.key(pg.K_1)
        example = g.example.bits.copy(), g.example.step
        self.assertEqual(example[0], {"A": 1, "B": 0})
        self.assertEqual(g.bits, {"A": 0, "B": 1})
        top = self.show_gate(module)
        self.assertEqual(g.sheet_return, "lesson")
        self.assertFalse(has_board_view(g, module))
        self.assertFalse(self.copy_visible(top))
        self.click(gate_practice.input_rects(top, module)[1].center)
        self.key(pg.K_b)
        self.assertEqual(g.pin_setting, 1)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.example.bits, g.example.step), example)
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.board_state(), before)

    def test_wired_enable_without_button_power_is_not_an_open_pin(self):
        g = self.g
        module = self.wire_gate(7, "NOT", "+ N1, A N-, N R2, R1 L, K -", power_buttons=False)
        self.assertEqual(gate_values(g, module), ((1, None), (True, False)))
        self.assertEqual(g.circuit.idle_button(module.enable), ("A", "PWR"))
        before = self.board_state()
        top = self.show_gate(module)
        with (patch.object(island_sheet, "show", wraps=island_sheet.show) as text,
              patch.object(gate_practice, "center", wraps=gate_practice.center) as practice):
            self.frame()
        self.assertNotIn("Same inputs", [call.args[1] for call in practice.call_args_list])
        lines = [call.args[2] for call in text.call_args_list]
        self.assertIn("A no power", lines)
        self.assertIn("No signal at N-", lines)
        self.assertNotIn("Open", lines)
        self.assertNotIn("Disabled", lines)
        self.key(pg.K_e)
        self.assertFalse(self.copy_visible(top))
        self.key(pg.K_b)
        self.assertTrue(g.pin_enabled)
        self.click(gate_lab.OPEN.center)
        self.assertEqual(g.mode, "gate_lab")
        self.assertNotIn(gate_lab.COPY, [rect for rect, _ in g.c.targets])
        self.key(pg.K_b)
        self.assertTrue(g.pin_enabled)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.board_state(), before)

    def test_not_copy_copies_enable_even_when_the_input_bit_matches(self):
        g = self.g
        module = self.wire_gate(7, "NOT")
        self.key(pg.K_1)
        self.assertEqual(gate_values(g, module), ((1, 0), (True, True)))
        enable_pin = g.pins[module.enable]
        (feed,) = (wire for wire in g.wires if strip(enable_pin) in set(map(strip, wire)))
        for end in feed:
            self.use(board.point(end))
        self.assertEqual(g.selected, feed)
        self.key(pg.K_DELETE)
        self.assertNotIn(feed, g.wires)
        for end in (g.pins["+"], enable_pin):
            self.use(board.point(end))
        self.assertEqual(gate_values(g, module), ((1, None), (True, False)))
        before = self.board_state()
        top = self.show_gate(module)

        def check_output(bit, label):
            with (patch.object(gate_practice, "draw_gate", wraps=gate_practice.draw_gate) as draw,
                  patch.object(gate_practice, "center", wraps=gate_practice.center) as text):
                self.frame()
            self.assertEqual(draw.call_args.args[-1], bit)
            self.assertTrue(any(label in str(call.args[1]) for call in text.call_args_list))

        self.assertEqual((g.pin_setting, g.pin_enabled), (1, False))
        check_output(None, "No signal")
        self.assertFalse(self.copy_visible(top))
        enable = gate_practice.enable_rect(top, module)
        self.click(enable.center)
        self.assertEqual((g.pin_setting, g.pin_enabled), (1, True))
        check_output(0, "Low")
        self.assertTrue(self.copy_visible(top))
        self.key(pg.K_b)
        self.assertEqual((g.pin_setting, g.pin_enabled), (1, False))
        check_output(None, "No signal")
        self.key(pg.K_e)
        self.assertEqual((g.pin_setting, g.pin_enabled), (1, True))
        check_output(0, "Low")
        self.click(gate_practice.copy_rect(top).center)
        self.assertEqual((g.pin_setting, g.pin_enabled), (1, False))
        self.key(pg.K_ESCAPE)
        self.assertEqual(gate_values(g, module), ((1, None), (True, False)))
        self.assertEqual(self.board_state(), before)

    def test_dense_gate_controls_keep_room_for_both_target_banks_and_respect_motion(self):
        g = self.g
        self.begin(50, wired=True)
        self.assertEqual(len(g.level.table), 16)
        viewport = pg.Rect(0, 0, 640, 392)
        before = self.board_state()
        for steady in (False, True):
            self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
            for op in ("AND", "NOT"):
                with self.subTest(steady=steady, op=op):
                    module = next(module for module in g.level.modules if module.op == op)
                    top = self.show_gate(module)
                    inputs = gate_practice.input_rects(top, module)
                    controls = (*inputs, gate_practice.enable_rect(top, module)) if module.enable else inputs
                    targets = [rect for rect, _ in g.c.targets]
                    rows = {action.args[0]: rect for rect, action in g.c.targets
                            if getattr(action, "func", None) == g.open_memory_row}
                    self.assertEqual(set(rows), set(range(16)))
                    self.assertEqual(rows[0].top, rows[8].top)
                    self.assertLess(rows[0].right, rows[8].left)
                    for rect in controls:
                        small = pg.Rect(rect.x // 2, rect.y // 2, rect.w // 2, rect.h // 2)
                        self.assertTrue(viewport.contains(small), small)
                        self.assertGreaterEqual(small.w, 70)
                        self.assertGreaterEqual(small.h, 30)
                        self.assertEqual([other for other in targets if rect.colliderect(other)], [rect])

                    old = g.pin_setting
                    self.player.meter_key(pg.K_KP1)
                    self.frame(.035)
                    area = pg.Rect(105, top + 5, 591, 726 - top)
                    pressed = pg.image.tobytes(g.c.screen.subsurface(area), "RGB")
                    self.frame(.24)
                    settled = pg.image.tobytes(g.c.screen.subsurface(area), "RGB")
                    self.assertEqual(pressed == settled, steady)
                    self.assertEqual(g.pin_setting, old ^ (1 << (len(inputs) - 1)))
                    self.assertTrue(self.copy_visible(top))
                    first = inputs[0].center
                    self.click(tuple(2 * (axis // 2) for axis in first))
                    self.assertEqual(g.pin_setting, old)

                    self.click(rows[15].center)
                    self.assertEqual((g.mode, g.memory_rows.row), ("memory_rows", 15))
                    self.key(pg.K_ESCAPE)
                    self.assertEqual(g.mode, "sheet")
                    self.key(pg.K_ESCAPE)
                    self.assertEqual(self.board_state(), before)
