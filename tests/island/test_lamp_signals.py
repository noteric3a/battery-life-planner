"""A dark lamp can be low, missing its path, or unsafe on the current input."""

from unittest.mock import patch

from battery_quest.common.console import font
from battery_quest.island import tick_replay
from battery_quest.workbench import dock_tasks
from tests.island.test_board_workspace import ALL_LEVELS, BoardWindowFixture, board, pg
from tests.island.test_island import BUILDS, build


class LampSignals(BoardWindowFixture):
    def wire(self, plan, alternate=True):
        g = self.g
        g.wires = dict.fromkeys(build(g.pins, plan, alternate=alternate), "Auto")
        g.update()

    def lamp(self, pin="L"):
        return next(m for m in self.g.level.modules if m.led and m.pins[0] == pin)

    def test_read_the_actual_path_even_if_the_truth_table_wants_something_else(self):
        self.begin(8)
        g, lamp = self.g, self.lamp()
        for plan, bits, expected, note in (
            (BUILDS[8], "10", "0", "P sends 0"),
            ("A P1, B P2, P R1, R2 L, K -", "11", "1", "P sends 1"),
            ("A P1 L, B P2, K R1, R2 -", "10", "1", "A sends 1"),
            ("A P1, B P2, - L, K R1, R2 -", "11", "0", "Low signal"),
            ("B P2, P L, K R1, R2 -", "10", "?", "No signal from P"),
            ("A P1, B P2, P L, K R1", "11", "?", "Trace both pins"),
            ("A P1, B P2, P K, L R1, R2 -", "11", "?", "Trace both pins"),
            ("A P1, B P2, P L, K -", "10", "?", "Trace both pins"),
            ("A P1, B P2, P L, K -", "11", "!", "Use a resistor"),
            ("+ -, " + BUILDS[8], "10", "!", "Short circuit"),
        ):
            with self.subTest(plan=plan, bits=bits):
                self.wire(plan)
                g.bits.update(A=int(bits[0]), B=int(bits[1]))
                self.assertEqual(board.lamp_signal(g, lamp), expected)
                self.assertEqual(board.lamp_note(g, lamp, expected), note)
                self.assertEqual(g.is_lit("L"), expected == "1")

    def test_open_return_high_at_the_pin_is_different_from_low_on_the_board(self):
        self.begin(7)
        g, lamp = self.g, self.lamp()
        i = g.level.modules.index(lamp)
        rect = board.body(g, i)
        left, top = self.ui.project(rect.topleft)
        right, bottom = self.ui.project(rect.bottomright)
        region = pg.Rect(left, top, right - left, bottom - top)

        def pixels():
            self.frame(.8)
            return pg.image.tobytes(g.c.screen.subsurface(region), "RGB")

        self.wire("A N1, N L, K R1")
        self.assertEqual(g.live.levels["L"], 1)
        self.assertEqual(board.lamp_signal(g, lamp), "?")
        missing = pixels()
        self.wire(BUILDS[7])
        self.assertEqual(board.lamp_signal(g, lamp), "1")
        high = pixels()
        self.key(pg.K_1)
        self.assertEqual(board.lamp_signal(g, lamp), "0")
        low = pixels()
        self.assertEqual(len({low, high, missing}), 3)
        self.app.settings["reduced_motion"] = g.c.reduced_motion = True
        self.assertEqual(pixels(), low)
        for pin in lamp.pins:
            self.use(board.point(g.pins[pin]))
            self.assertEqual(g.start, g.pins[pin])
            self.key(pg.K_ESCAPE)

    def test_detail_follows_two_separate_paths_after_a_real_tick(self):
        self.begin(43)
        g = self.g
        self.wire("A D0, B D1, Q0 L0, K0 R1, R2 -, Q1 U1, U2 L1, K1 -", alternate=False)
        self.frame()
        self.key(pg.K_2)
        self.key(pg.K_t)
        self.assertEqual((g.bits["Q1"], g.bits["Q0"]), (1, 0))
        for p in ("Q0", "L0"):
            self.use(board.point(g.pins[p]))
        self.key(pg.K_DELETE)
        before = g.snapshot(), g.past.copy(), g.hints, g.bits.copy(), g.drafts.path.read_bytes()
        self.key(pg.K_F2)
        self.key(pg.K_F4)
        for pin, signal, note in (("L0", "?", "Trace both pins"), ("L1", "1", "Q1 sends 1")):
            lamp = self.lamp(pin)
            rect = board.body(g, g.level.modules.index(lamp))
            self.move(rect.move(0, dock_tasks.BOARD.y - board.BOARD.y).center)
            self.frame()
            label, detail = dock_tasks.caption(g, self.ui.detail)
            self.assertIn(f"{pin} = {signal}", label)
            self.assertEqual(detail, note)
        self.assertEqual(before, (g.snapshot(), g.past, g.hints, g.bits, g.drafts.path.read_bytes()))

    def test_replay_strip_fits_the_longest_driver_name_and_both_current_arrows(self):
        self.begin(43)
        g, lamp = self.g, self.lamp("L1")
        self.wire(BUILDS[43])
        width = tick_replay.BOARD.left - 42
        g.bits["Q1"] = 1
        with patch.object(pg.draw, "lines", wraps=pg.draw.lines) as lines:
            board.draw_led_direction(g, lamp, width)
        arrows = [call.args[3] for call in lines.call_args_list if call.args[1] == board.MINT]
        self.assertEqual(len(arrows), 2)
        for points in arrows:
            self.assertLess(points[1][0], tick_replay.BOARD.left)
        with patch.object(board, "lamp_note", return_value="No signal from Q1"):
            with patch.object(g.c, "text", wraps=g.c.text) as text:
                board.draw_led_direction(g, lamp, width)
        for call in text.call_args_list:
            label, _, _, size, _ = call.args
            self.assertLessEqual(font(size).size(label)[0], call.kwargs["width"])

    def test_only_installed_logic_outputs_have_marks_and_flow_waits_for_arrival(self):
        g = self.g
        for n, level in enumerate(ALL_LEVELS):
            if not any(m.led for m in level.modules):
                continue
            g.begin(n)
            g.place_all()
            for m in level.modules:
                if not m.led:
                    continue
                with self.subTest(n=n, pin=m.pins[0]):
                    expected = "?" if level.table else None
                    self.assertEqual(board.lamp_signal(g, m), expected)
        g.begin(7)
        lamp = self.lamp()
        self.assertIsNone(board.lamp_signal(g, lamp))
        g.place_all()
        self.wire(BUILDS[7])
        g.check()
        self.assertEqual(g.mode, "flow")
        self.assertIsNone(board.lamp_signal(g, lamp))
