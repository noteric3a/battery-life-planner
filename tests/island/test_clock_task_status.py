"""The current memory task names the visible switch or clock control."""

from unittest.mock import patch

from battery_quest.common import board_text
from battery_quest.island import campaign
from battery_quest.island.island_check import task_list
from battery_quest.island.island_drafts import Drafts
from battery_quest.island.island_entry import clock_readings
from battery_quest.island.island_hint import HELP_BUTTON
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

    def test_polar_orbit_names_the_target_pair_even_when_the_next_tick_differs(self):
        self.begin(49, wired=True)
        g = self.g
        lamp_lead = next(wire for wire in g.wires if g.pins["K1"] in wire)
        g.remove(lamp_lead)
        self.frame()
        self.key(pg.K_t)
        self.assertEqual((g.memory_value(g.bits), g.stage), (1, 0))
        for end in lamp_lead:
            self.use(board.point(end))

        g.show_map()
        g.drafts = Drafts(g.drafts.path)
        g.begin(49)
        self.assertTrue(g.drafts.restore(g))
        self.assertEqual((g.memory_value(g.bits), g.memory_value(g.next_memory)), (1, 3))
        labels, done = task_list(g)
        self.assertEqual((labels[done], done), ("Target pair 01", 1))
        self.assertEqual(g.trial, ("01", "Tick until 01 returns."))
        self.assertEqual(clock_readings(49, g.drafts.boards[49])[2], "Tick until 01 returns.")

        self.key(pg.K_F2)
        with patch.object(board_text, "show", wraps=board_text.show) as fitted:
            self.frame()
        self.assertIn("Target pair", [call.args[2] for call in fitted.call_args_list])
        self.assertEqual(g.task_line, "Tick until 01 returns.")
        before = g.snapshot(), g.hints, g.stage, g.drafts.path.read_bytes()
        self.use(HELP_BUTTON.center)
        self.assertIn("Press Tick 4 times to reach 01. L1 is the left digit.", g.hint_visit.lines)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), g.hints, g.stage, g.drafts.path.read_bytes()), before)

        for pair in (3, 2, 0, 1):
            self.key(pg.K_t)
            self.assertEqual((g.memory_value(g.bits), g.stage), (pair, int(pair == 1)))
            self.assertEqual(g.trial[1], "")
        labels, done = task_list(g)
        self.assertEqual((labels[done], done), ("Target pair 11", 2))
        self.assertEqual(clock_readings(49, g.drafts.boards[49])[2], "Target pair 11.")

    def test_tick_key_uses_the_live_clock_with_an_open_lamp_path(self):
        self.begin(40, wired=True)
        g = self.g
        self.use(g.input_rect(0).center)
        lamp_lead = next(wire for wire in g.wires if g.pins["L"] in wire)
        g.remove(lamp_lead)
        self.frame()
        self.assertTrue(g.circuit.error)
        self.assertEqual((g.bits["Q0"], g.next_memory), (0, {"Q0": 1}))
        self.assertIsNotNone(g.tick_key_target)
        before = g.wires.copy(), g.stage, g.hints

        self.key(pg.K_t, repeat=True)
        self.key(pg.K_t, mod=pg.KMOD_CTRL)
        self.assertEqual(g.bits["Q0"], 0)
        self.key(pg.K_t)
        self.assertEqual((g.tick_from, g.bits["Q0"], g.is_lit("L")), (0, 1, False))

        self.key(pg.K_F2)
        self.use(g.input_rect(0).center)
        self.assertEqual((g.bits["Q0"], g.next_memory), (1, {"Q0": 0}))
        self.use(g.tick_key_target)
        self.assertEqual((g.tick_from, g.bits["Q0"], g.is_lit("L")), (1, 0, False))
        self.assertEqual((g.wires, g.stage, g.hints), before)

    def test_recent_tick_result_survives_a_pointer_parked_over_a_live_button(self):
        def footer():
            with patch.object(self.g.c, "text", wraps=self.g.c.text) as drawn:
                self.frame(.03)
            return [call.args[0] for call in drawn.call_args_list
                    if call.args[1] == 32 and 675 <= call.args[2] < 715]

        for still in (False, True):
            with self.subTest(reduced_motion=still):
                self.begin(20, wired=True)
                g = self.g
                self.app.settings["reduced_motion"] = g.c.reduced_motion = still
                old = g.memory_value(g.bits)
                self.use(g.input_rect(0).center)
                self.assertIn("A sends 1", "".join(footer()))
                self.key(pg.K_t, delay=.03)
                new = (old + 1) % 4
                self.assertEqual(g.memory_value(g.bits), new)
                self.assertIn(f"Count changed from {old} to {new}.", footer())
                self.frame(1.6)
                self.assertIn("A sends 1", "".join(footer()))

                self.use(g.input_rect(0).center)
                self.key(pg.K_t, delay=.03)
                self.assertEqual(g.memory_value(g.bits), new)
                self.assertIn(f"Count held at {new}.", footer())

                contact = g.pins["+"]
                self.use(board.point(contact))
                self.assertEqual(g.start, contact)
                self.move(self.ui.project(g.input_rect(0).center))
                self.frame(.03)
                self.assertIn("Finish the wire", g.input_tip())
                self.key(pg.K_t)
                self.assertEqual((g.start, g.memory_value(g.bits)), (contact, new))
                self.key(pg.K_ESCAPE)

    def test_tick_key_waits_for_check_to_return_to_the_open_lamp_board(self):
        self.begin(40, wired=True)
        g = self.g
        self.use(g.input_rect(0).center)
        g.remove(next(wire for wire in g.wires if g.pins["L"] in wire))
        self.frame()

        self.key(pg.K_RETURN, delay=.05)
        self.assertEqual(g.mode, "flow")
        self.key(pg.K_t, delay=.05)
        self.assertEqual((g.mode, g.bits["Q0"]), ("flow", 0))
        self.frame(g.flow_duration)
        self.key(pg.K_SPACE)
        self.assertTrue(g.alert)
        self.assertEqual((g.mode, g.bits["Q0"], g.next_memory), ("play", 0, {"Q0": 1}))
        self.assertIsNotNone(g.tick_key_target)

        self.key(pg.K_t)
        self.assertFalse(g.alert)
        self.assertEqual((g.tick_from, g.bits["Q0"], g.is_lit("L")), (0, 1, False))
