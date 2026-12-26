"""Reach the live test from Tasks on the enlarged board."""

from unittest.mock import patch

from battery_quest.island.island_hint import HELP_BUTTON
from battery_quest.island.island_table import TABLE_BUTTON
from tests.island.test_board_workspace import BoardWindowFixture, board, pg, ui


class TableFromTasks(BoardWindowFixture):
    def state(self):
        g = self.g
        return g.snapshot(), g.bits.copy(), g.start, g.stage, g.past[:], g.hints, g.best.copy()

    def test_pointer_opens_unfinished_truth_table_with_a_wire_in_hand(self):
        with patch.object(pg.display, "get_window_size", return_value=(640, 392)):
            self.begin(8)
            self.use(board.point(self.g.pins["P1"]))
            self.assertIsNotNone(self.g.start)
            before = self.state()
            self.click(ui.TASKS.center)
            self.use(TABLE_BUTTON.center)
            self.assertEqual(self.g.mode, "table")
            self.key(pg.K_ESCAPE)
            self.assertFalse(self.ui.panels)
            self.assertEqual(self.g.mode, "play")
            self.assertEqual(self.state(), before)

    def test_keyboard_requires_visible_focus_and_keeps_the_paid_action_last(self):
        for steady in (False, True):
            self.app.settings["reduced_motion"] = self.g.c.reduced_motion = steady
            self.begin(8)
            before = self.state()
            self.player.meter_key(pg.K_F4)
            self.player.meter_key(pg.K_TAB)
            self.key(pg.K_RETURN)
            self.assertEqual((self.ui.drawer, self.ui.menu_keys.focus), ("tasks", TABLE_BUTTON))
            self.player.meter_key(pg.K_END)
            self.key(pg.K_RETURN)
            self.assertEqual((self.ui.drawer, self.ui.menu_keys.focus), ("tasks", HELP_BUTTON))
            self.key(pg.K_TAB, mod=pg.KMOD_SHIFT)
            self.key(pg.K_KP_ENTER)
            self.assertEqual(self.g.mode, "table")
            self.key(pg.K_ESCAPE)
            self.assertEqual(self.state(), before)

    def test_clocked_board_sweep_and_return_leave_all_bits_alone(self):
        self.begin(20, wired=True)
        before = self.state()
        self.key(pg.K_F4)
        self.assertEqual(self.ui.menu_keys.focus, TABLE_BUTTON)
        self.key(pg.K_RETURN)
        self.assertEqual(self.g.mode, "table")
        self.key(pg.K_SPACE, delay=7)
        self.assertEqual(self.g.tested_cases, 16)
        self.key(pg.K_ESCAPE)
        self.assertFalse(self.ui.panels)
        self.assertEqual(self.state(), before)

    def test_passive_board_has_no_testbench_button(self):
        self.begin(1)
        self.click(ui.TASKS.center)
        self.assertIsNone(self.ui.project(TABLE_BUTTON.center))
