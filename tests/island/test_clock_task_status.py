"""The current memory task names the visible switch or clock control."""

from unittest.mock import patch

from battery_quest.common import board_text
from battery_quest.island import campaign
from battery_quest.island.island_monitor import pair_window
from tests.island import test_board_workspace as workspace

pg, ui, board, hole = workspace.pg, workspace.ui, workspace.board, workspace.hole


class ClockTaskStatus(workspace.BoardWindowFixture):
    def assert_status(self, expected):
        c = self.g.c
        with (patch.object(board_text, "show", wraps=board_text.show) as fitted,
              patch.object(c, "text", wraps=c.text) as normal):
            self.frame(.05)
        if c.small_window:
            status = [call.args[2] for call in fitted.call_args_list
                      if pg.Rect(call.args[1]) == pg.Rect(279, 77, 630, 21)]
        else:
            status = [call.args[0] for call in normal.call_args_list if call.args[1:3] == (525, 82)]
        self.assertEqual(status, [expected])

    def test_launch_names_the_next_switch_or_tick_in_both_layouts(self):
        self.begin(50, wired=True)
        g = self.g
        self.key(pg.K_F2)
        self.assertTrue(self.ui.panels)
        self.assert_status("Turn A on   ·   Click A or press 1")
        self.key(pg.K_1)
        self.assert_status("Turn B on   ·   Click B or press 2")
        self.use(g.input_rect(1).center)
        self.assert_status("Click Tick or press T to sample D1 and D0")
        self.use(g.tick_key_target)
        self.assertEqual((g.stage, g.memory_value(g.bits)), (1, 0))
        self.assert_status("Turn B off   ·   Click B or press 2")
        self.key(pg.K_2)
        self.key(pg.K_t)
        self.assertEqual((g.stage, g.memory_value(g.bits)), (2, 1))

        self.use(pair_window(g).center)
        self.assertEqual((g.stage, g.memory_value(g.bits)), (2, 1))
        self.key(pg.K_2)
        self.assert_status("Turn B off   ·   Click B or press 2")
        self.assertEqual((g.memory_value(g.bits), g.memory_value(g.next_memory)), (1, 0))

        self.key(pg.K_F2)
        self.assertFalse(self.ui.panels)
        self.click(ui.TASKS.center)
        self.assertEqual(self.ui.drawer, "tasks")
        self.assert_status("Turn B off   ·   Click B or press 2")
        self.key(pg.K_2)
        self.assertIsNone(self.ui.drawer)
        self.click(ui.TASKS.center)
        self.assert_status("Click Tick or press T to sample D1 and D0")
        self.key(pg.K_t)
        self.assertEqual((g.stage, g.memory_value(g.bits)), (3, 3))
        self.assertIsNone(self.ui.drawer)

        self.click(ui.TASKS.center)
        self.use((813, 132))  # The actual highlighted fourth trial row also ticks.
        self.assertEqual((g.stage, g.memory_value(g.bits)), (4, 2))
        self.assertTrue(g.ready)

    def test_single_bit_task_keeps_clear_guidance_during_a_pending_wire(self):
        self.begin(40, wired=True)
        g = self.g
        self.key(pg.K_F2)
        self.key(pg.K_1)
        self.assert_status("Click Tick or press T to sample D0")

        contact = hole(0, 1, 6)
        self.use(board.point(contact))
        self.assertEqual(g.start, contact)
        self.assert_status("Finish the wire or press Esc.")
        with patch.object(campaign, "wrap", wraps=campaign.wrap) as speeches:
            self.frame()
        self.assertIn("Finish the wire or press Esc.", [call.args[1] for call in speeches.call_args_list])
        self.key(pg.K_t)
        self.assertEqual((g.start, g.bits["Q0"], g.stage), (contact, 0, 0))
        self.key(pg.K_ESCAPE)
        self.assert_status("Click Tick or press T to sample D0")
        self.key(pg.K_t)
        self.assertEqual((g.bits["Q0"], g.stage), (1, 1))
