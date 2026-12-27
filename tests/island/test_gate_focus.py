"""Carry a real chip into Guide and a safe practice copy without changing the build."""

from unittest.mock import patch

from battery_quest.common import board_text
from battery_quest.island.gate_focus import PRACTICE, SHEET
from battery_quest.island.island_monitor import FLIGHT, pair_window, relay_cells
from battery_quest.sandbox.sandbox_sheets import ENABLE, RESTORE, part_rect, truth_rect
from tests.island.test_board_workspace import BoardWindowFixture, board, pg, ui


class GateFocusChecks(BoardWindowFixture):
    def inspect(self, g, pin):
        i = next(i for i, m in enumerate(g.level.modules) if pin in m.terminals)
        pos = g.view.screen(board.point(g.pins[pin]))
        self.move(self.ui.project(pos))
        self.frame(.03)
        self.frame(.44)
        self.assertEqual(g.inspected_gate, i)
        self.assertTrue(any(r == PRACTICE for r, _ in g.c.targets))
        return i

    def check_aim_readings(self, readings):
        g = self.g
        before = g.snapshot(), g.bits.copy(), g.last_sample, len(g.past)
        for pin, note in readings:
            i = self.inspect(g, pin)
            self.assertIn(note, g.pin_readout(pin))
            self.key(pg.K_w)
            with patch.object(board_text, "show", wraps=board_text.show) as rows:
                self.frame(.5)
            self.assertEqual(self.ui.contacts.target, g.pins[pin])
            self.assertTrue(any(note in call.args[2] and "Start wire" in call.args[2]
                                for call in rows.call_args_list))
            self.key(pg.K_d)
            self.assertEqual((g.mode, g.sheet_module), ("sheet", g.level.modules[i]))
            self.key(pg.K_ESCAPE)
            if self.ui.contacts.target:
                self.key(pg.K_ESCAPE)
            self.assertEqual((g.snapshot(), g.bits, g.last_sample, len(g.past)), before)
            self.key(pg.K_F2, .7)

    def test_aim_keeps_the_current_input_and_saved_bit_readable_after_feedback(self):
        self.begin(19, True)
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.check_aim_readings((("D0", "0 now"), ("Q0", "Saved 1 · Next 0")))

    def test_aim_reads_gate_signals_and_supplies_beside_the_wire_action(self):
        for number, readings in (
            (7, (("N-", "0 · Enabled"), ("N", "0 Low"))),
            (8, (("P+", "5 V rail"), ("P-", "0 V rail"), ("P1", "1 High"), ("P", "0 Low"))),
        ):
            self.begin(number, True)
            self.key(pg.K_1)
            self.check_aim_readings(readings)

    def sandbox(self, example=None):
        self.g.open_logic_board()
        self.frame()
        s = self.g.sandbox
        if example:
            s.replace_board(example)
            self.frame()
        return s

    def test_pointer_and_keyboard_keep_the_second_not_in_guide_and_practice(self):
        self.begin(31, True)
        g = self.g
        original = g.snapshot(), g.bits.copy(), len(g.past), g.view.crop.copy()
        for click in (True, False):
            gate = self.inspect(g, "F1")
            if click:
                self.click(ui.GUIDE.center)
            else:
                self.key(pg.K_F2)
            self.frame(1.7)
            self.assertEqual((self.ui.panels, g.inspected_gate, g.inspect_pin), (True, gate, "F1"))
            if click:
                self.click(SHEET.center)
            else:
                self.key(pg.K_d)
            self.assertEqual((g.mode, g.sheet_module.pins, g.pin_setting), ("sheet", ("F1", "F"), 1))
            self.key(pg.K_e)
            self.assertFalse(g.pin_enabled)
            self.assertEqual((g.live.levels["F"], g.live.levels["F-"]), (0, 0))
            self.key(pg.K_UP)
            self.assertEqual(g.sheet_module.pins, ("N1", "N"))
            self.key(pg.K_DOWN)
            self.assertEqual(g.sheet_module.pins, ("F1", "F"))
            self.key(pg.K_ESCAPE)
            self.assertEqual(g.inspected_gate, gate)
            self.assertEqual((g.snapshot(), g.bits, len(g.past), g.view.crop), original)
            self.key(pg.K_F2)

    def test_direct_button_keeps_its_copy_while_the_pointer_travels(self):
        self.begin(31, True)
        g = self.g
        self.inspect(g, "F")
        target = self.ui.project(PRACTICE.center)
        self.move((472, 615))
        self.frame(.35)
        self.move(target)
        self.frame(2)
        self.click(target)
        self.assertEqual((g.mode, g.sheet_module.pins[0]), ("sheet", "F1"))
        self.key(pg.K_ESCAPE)
        self.assertFalse(self.ui.panels)
        self.key(pg.K_d, repeat=True)
        self.key(pg.K_d, mod=pg.KMOD_CTRL)
        self.assertEqual(g.mode, "play")
        self.move((300, 35))
        self.frame()
        self.key(pg.K_F2)
        self.assertEqual(len(relay_cells(g)), 2)

    def test_forecast_is_accessible_after_a_chip_and_the_live_buttons(self):
        self.begin(49, True)
        g = self.g
        gate = self.inspect(g, "D0")
        self.key(pg.K_F2)
        self.move((983, 532))
        self.frame(.65)
        self.assertEqual(g.inspected_gate, gate)
        self.move(FLIGHT.center)
        self.frame(.05)
        self.assertIsNone(g.inspected_gate)
        self.assertIsNotNone(pair_window(g))

    def test_fast_shortcut_uses_the_current_pin_before_the_next_draw(self):
        self.begin(31, True)
        g = self.g
        self.inspect(g, "N1")
        self.move(self.ui.project(g.view.screen(board.point(g.pins["F1"]))))
        self.key(pg.K_d, delay=.02)
        self.assertEqual((g.mode, g.sheet_module.pins[0]), ("sheet", "F1"))
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.inspected_gate, g.inspect_pin), (2, "F1"))
        self.use(board.point(g.pins["N1"]))
        self.key(pg.K_d)
        self.assertEqual((g.mode, g.start), ("play", g.pins["N1"]))

    def test_sandbox_quick_pointer_move_and_parts_tray_override_previous_gate(self):
        s = self.sandbox("NOT with enable")
        self.inspect(s, "O1")
        index = s.keys.index("green")
        self.move(self.ui.project(s.view.screen(board.body(s, index).center)))
        self.key(pg.K_d, delay=.02)
        self.assertEqual((s.mode, s.sheet.key), ("sheet", "green"))
        self.key(pg.K_ESCAPE)
        self.inspect(s, "X1")
        self.key(pg.K_d)
        self.key(pg.K_ESCAPE)
        self.assertTrue(s.gate_focus.pinned)
        self.key(pg.K_F3)
        self.assertEqual(self.ui.drawer, "parts")
        self.assertIsNone(s.inspected_gate)
        self.assertIsNone(s.gate_focus.target(s))
        self.key(pg.K_d)
        self.assertEqual((s.mode, s.sheet.key), ("sheet", "red"))

    def test_cursor_returns_to_the_same_contact_and_moves_to_the_next_pin(self):
        self.begin(31, True)
        g = self.g
        self.inspect(g, "F1")
        self.key(pg.K_w)
        original = self.ui.contacts.target
        self.assertEqual(original, g.pins["F1"])
        self.key(pg.K_d)
        self.assertEqual(g.mode, "sheet")
        self.assertIsNone(g.c.keyboard_contact)
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.ui.contacts.target, original)
        self.key(pg.K_TAB)
        self.assertNotEqual(original, self.ui.contacts.target)
        self.assertFalse(g.gate_focus.pinned)
        self.assertFalse(g.start)

    def test_crowded_second_board_keeps_a_practice_key_and_shows_the_right_copy(self):
        s = self.sandbox()
        s.set_page(1)
        for row in (0, 9, 3, 6):
            for col in (2, 7, 12, 17, 22, 27):
                s.add_part("not" if col == 7 else "and")
                s.relocate((1, col, row))
                self.assertFalse(s.pending)
        self.frame()
        original = s.snapshot(), len(s.past)
        self.inspect(s, "X2")
        self.assertLessEqual(self.ui.diagram.bottom, ui.LARGE.top)
        self.assertFalse(self.ui.diagram.colliderect(ui.GUIDE))
        self.click(ui.GUIDE.center)
        self.assertEqual(s.inspected_gate, 1)
        self.click(PRACTICE.center)
        self.assertEqual((s.mode, s.sheet.module.pins), ("sheet", ("X2", "O2")))
        self.assertIsNone(s.sheet.source)
        self.key(pg.K_ESCAPE)
        self.assertEqual((s.snapshot(), len(s.past)), original)
        self.use((751, 643))
        self.assertEqual(s.page, 0)
        self.assertIsNone(s.gate_focus.target(s))

    def test_practice_and_copies_a_low_pair_without_changing_the_project(self):
        s = self.sandbox("Two-button AND")
        self.inspect(s, "O1")
        s.autosave()
        original = s.snapshot(), s.path.read_bytes(), len(s.past)
        self.use(PRACTICE.center)
        demo = s.sheet
        self.assertEqual((demo.source, demo.row.inputs), (("00", True), "00"))
        self.assertFalse(demo.row.lit)
        self.key(pg.K_1)
        self.key(pg.K_2)
        self.assertTrue(demo.row.lit)
        self.click(RESTORE.center)
        self.assertEqual(demo.row.inputs, "00")
        self.key(pg.K_LEFT)
        self.assertEqual(demo.row.inputs, "11")
        self.key(pg.K_RIGHT)
        self.assertEqual(demo.row.inputs, "00")
        self.key(pg.K_ESCAPE)
        self.assertEqual((s.snapshot(), s.path.read_bytes(), len(s.past)), original)

    def test_not_high_low_and_disconnected_are_distinct_and_copy_restores_enable(self):
        s = self.sandbox("NOT with enable")
        self.key(pg.K_1)
        self.assertEqual(s.live.levels["O1"], 0)
        self.inspect(s, "O1")
        self.key(pg.K_d)
        demo = s.sheet
        self.assertEqual((demo.source, demo.row.levels["O1"]), (("1", True), 0))
        self.key(pg.K_1)
        self.assertEqual(demo.row.levels["O1"], 1)
        self.click(ENABLE.center)
        self.assertFalse(demo.enabled)
        for row in demo.rows:
            self.assertEqual(row.levels["O1-"], 1)
            self.assertNotIn("O1", row.levels)
            self.assertFalse(row.lit)
        self.key(pg.K_1)
        self.key(pg.K_c)
        self.assertTrue(demo.enabled)
        self.assertEqual((demo.row.inputs, demo.row.levels["O1"]), ("1", 0))
        self.key(pg.K_ESCAPE)
        self.key(pg.K_2)
        self.assertIn("O1", s.circuit.disabled)
        self.inspect(s, "X1")
        self.key(pg.K_d)
        self.assertEqual(s.sheet.source, ("1", False))
        self.assertNotIn("O1", s.sheet.row.levels)
        self.key(pg.K_e)
        self.assertEqual(s.sheet.row.levels["O1"], 0)
        self.assertIn("O1", s.circuit.disabled)

    def test_catalog_motion_and_truth_selector_stay_still_with_reduced_motion(self):
        s = self.sandbox("Two-button AND")
        self.inspect(s, "X1")
        self.key(pg.K_d)
        for still in (False, True):
            self.app.settings["reduced_motion"] = s.c.reduced_motion = still
            self.click(part_rect("not").center)
            self.key(pg.K_DOWN, delay=.01)
            self.assertEqual(s.sheet.key, "and")
            self.key(pg.K_RIGHT, delay=.01)
            frame = pg.image.tobytes(s.c.screen, "RGB")
            self.frame(.075)
            self.assertEqual(frame == pg.image.tobytes(s.c.screen, "RGB"), still)
            self.click(part_rect("switch").center)
            self.key(pg.K_SPACE)
            self.assertTrue(s.sheet.switch_open)
            self.assertFalse(s.sheet.row.lit)

    def test_truth_click_or_arrow_uses_the_new_enable_state_in_the_same_frame(self):
        s = self.sandbox("NOT with enable")
        original = s.snapshot(), len(s.past)
        self.inspect(s, "X1")
        self.key(pg.K_d)
        demo = s.sheet
        for mouse in (True, False):
            self.player.meter_key(pg.K_e)
            if mouse:
                self.press(truth_rect(1).center)
                self.release(truth_rect(1).center)
            else:
                self.player.meter_key(pg.K_RIGHT)
            self.frame(.01)
            self.assertIs(demo.row, demo.rows[1])
            self.assertFalse(demo.enabled)
            self.assertNotIn("O1", demo.row.levels)
            self.player.meter_key(pg.K_1)
            self.key(pg.K_c, delay=.01)
            self.assertTrue(demo.enabled)
            self.assertTrue(demo.row.lit)
        self.key(pg.K_ESCAPE)
        self.assertEqual((s.snapshot(), len(s.past)), original)

    def test_open_change_part_and_flip_two_inputs_between_draws(self):
        s = self.sandbox("NOT with enable")
        self.inspect(s, "X1")
        for key in (pg.K_d, pg.K_DOWN, pg.K_1, pg.K_2):
            self.player.meter_key(key)
        self.frame(.01)
        self.assertEqual((s.sheet.key, s.sheet.row.inputs), ("and", "00"))
        self.assertFalse(s.sheet.row.lit)
        for key in (pg.K_DOWN, pg.K_DOWN, pg.K_UP):
            self.player.meter_key(key)
        self.frame(.01)
        self.assertEqual(s.sheet.key, "or")
        self.assertTrue(s.sheet.row.lit)
