"""Operate the real clock from its Testbench while preserving row inspection."""

import unittest
from unittest.mock import patch

from battery_quest.island import island_board as board
from battery_quest.island.island_table import table_layout
from tests.island import test_campaign as play
from tests.island.test_island import BUILDS, build

pg = play.pg
BENCH = (1095, 605)
LEVEL = 20  # Lighthouse FSM has two live inputs and 16 cases.


class TestbenchKeys(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        self.player = play.CampaignChecks()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()
        self.g = self.player.g
        self.app = self.player.app
        self.key = self.player.meter_key
        self.click = self.player.click

    def build_board(self, *, steady=False, missing_d=False, unpowered=False, swapped=False):
        g = self.g
        self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
        g.begin(LEVEL)
        self.click((1171, 44))
        plan = BUILDS[LEVEL].replace("X D0", "") if missing_d else BUILDS[LEVEL]
        if swapped:
            plan = plan.replace("L0", "@").replace("L1", "L0").replace("@", "L1")
        for wire in build(g.pins, plan, alternate=True, power_buttons=not unpowered):
            for h in wire:
                self.click(board.point(h))
            self.assertIn(wire, g.wires)
        self.assertEqual(len(g.circuit.rows), 16)
        self.assertEqual(g.live.inputs, "0000")

    def paint(self, seconds=.24):
        self.app.advance(seconds)
        self.app.draw()

    def test_number_and_tick_shortcuts_act_on_live_state_not_the_focused_case(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                self.build_board(steady=steady)
                g = self.g
                before = g.snapshot(), g.stage, g.hints, g.best.copy(), g.past.copy()
                self.click(BENCH)
                self.assertEqual((g.mode, g.drawn_mode), ("table", "play"))
                self.key(pg.K_1)
                self.key(pg.K_t)
                self.assertEqual(g.live.inputs, "0000")
                top, _, rows = table_layout(16)
                with patch.object(g.c, "button", wraps=g.c.button) as drawn:
                    self.paint()
                keys = {call.args[0].center: (call.args[1], call.kwargs.get("picture"))
                        for call in drawn.call_args_list if isinstance(call.args[0], pg.Rect)}
                self.assertEqual(keys[(513, top + 35)][1], "low-1")
                self.assertEqual(keys[(589, top + 35)][1], "low-2")
                self.assertEqual(keys[(671, top + 35)][0], "Tick [T]")
                self.key(pg.K_UP)
                self.assertEqual(g.test_focus, 15)
                self.key(pg.K_KP1, repeat=True)
                self.key(pg.K_1, mod=pg.KMOD_SHIFT)
                self.key(pg.K_KP1)
                self.assertEqual(g.live.inputs, "1000")
                self.key(pg.K_t, repeat=True)
                self.key(pg.K_t, mod=pg.KMOD_CTRL)
                self.assertEqual(g.live.inputs, "1000")
                self.key(pg.K_t)
                self.assertEqual((g.live.inputs, g.test_focus), ("1001", 15))
                self.assertTrue(g.is_lit("L0"))
                self.assertFalse(g.is_lit("L1"))
                self.assertEqual(g.c.press_point, None if steady else (671, top + 35))
                self.click((671, top + 35))
                self.assertEqual(g.live.inputs, "1010")
                self.key(pg.K_2)
                self.key(pg.K_t)
                self.assertEqual(g.live.inputs, "1110")  # B stops the clocked count.
                self.key(pg.K_SPACE)
                self.key(pg.K_2)
                self.key(pg.K_t)
                self.assertEqual(g.live.inputs, "1110")
                self.paint(6)
                self.assertEqual(g.tested_cases, len(rows))
                self.key(pg.K_KP2)
                self.key(pg.K_t)
                self.assertEqual(g.live.inputs, "1011")  # First visible controls work again.
                self.assertEqual(g.drafts.boards[LEVEL]["bits"], g.bits)
                self.assertEqual((g.snapshot(), g.stage, g.hints, g.best, g.past), before)

    def test_missing_clock_signal_and_held_jumper_keep_tick_inactive(self):
        for missing in (False, True):
            with self.subTest(missing_clock_signal=missing):
                self.build_board(steady=True, missing_d=missing)
                g = self.g
                if not missing:
                    self.click(board.point(g.pins["L0"]))
                    self.assertEqual(g.start, g.pins["L0"])
                self.click(BENCH)
                self.paint()
                self.key(pg.K_1)
                self.paint()
                original = g.live.inputs, g.start, g.tick_at
                self.key(pg.K_t)
                self.assertEqual((g.live.inputs, g.start, g.tick_at), original)
                self.assertIsNone(g.tick_key_target)  # No latent board shortcut upon dismissal.
                self.key(pg.K_ESCAPE)
                self.assertEqual(g.start, original[1])

    def test_quick_case_selection_waits_for_the_first_table_frame(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                self.build_board(steady=steady, swapped=True)
                g = self.g
                before = g.snapshot(), g.bits.copy(), g.stage, g.hints
                self.assertIn("0001", g.circuit.failed_cases)
                self.click(BENCH)
                self.assertEqual((g.mode, g.drawn_mode), ("table", "play"))
                self.key(pg.K_DOWN)
                self.key(pg.K_KP_ENTER)
                self.assertEqual((g.mode, g.test_focus, g.marked_case), ("table", None, None))
                self.paint()
                self.key(pg.K_DOWN)
                self.key(pg.K_KP_ENTER)
                self.assertEqual(g.mode, "play")
                self.assertEqual(g.marked_case.inputs, "0001")
                self.assertEqual((g.snapshot(), g.bits, g.stage, g.hints), before)

    def test_unpowered_switch_does_not_arm_a_number_shortcut(self):
        self.build_board(steady=True, unpowered=True)
        g = self.g
        self.assertIn("A", g.circuit.undriven_buttons)
        self.click(BENCH)
        self.paint()
        self.key(pg.K_1)
        self.assertFalse(g.bits["A"])
        self.click((513, table_layout(16)[0] + 35))
        self.assertTrue(g.bits["A"])  # The cap can still be held mechanically by mouse.
