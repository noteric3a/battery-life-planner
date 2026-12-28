"""Check both physical one-crate choices and the complete Cargo count circuit."""

import unittest

from battery_quest.island.island_binary import CARGO_COUNT
from battery_quest.island.island_board import point
from battery_quest.island.island_check import task_list
from battery_quest.island.island_route import STORY
from battery_quest.island.island_table import TABLE_BUTTON, table_layout
from battery_quest.island.island_trials import input_action
from tests.island import test_campaign as play
from tests.island.test_island import BUILDS, build

pg = play.pg


class CargoTrial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        self.player = play.CampaignChecks()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()
        self.g = self.player.g
        self.click = self.player.click
        self.key = self.player.meter_key
        _, _, self.rows = table_layout(4)

    def enter(self, *, alternate=False):
        self.g.begin(CARGO_COUNT)
        self.player.place_wires(CARGO_COUNT, alternate=alternate)
        self.assertTrue(all(row.passed for row in self.g.circuit.rows))

    def try_row(self, row):
        self.click(TABLE_BUTTON.center)
        self.assertEqual(self.g.mode, "table")
        self.click(self.rows[row].center)
        self.assertEqual(self.g.mode, "table")
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.g.mode, "play")

    def test_each_single_switch_counts_before_both_switches(self):
        g = self.g
        for start, finish in (("A", "B"), ("B", "A")):
            with self.subTest(start=start):
                self.enter(alternate=start == "B")
                board = g.snapshot()
                self.assertEqual(task_list(g)[0][1:], ("A or B · 1 crate", "Both · 2 crates"))
                self.assertIn("Turn on A or B", g.trial[1])
                self.assertIsNone(input_action(g.bits, g.trial[0]))
                self.player.check_circuit()
                self.assertEqual(g.stage, 0)

                self.try_row(3)
                self.assertEqual(g.live.actual, "10")
                self.assertIsNone(input_action(g.bits, g.trial[0]))
                self.player.check_circuit()
                self.assertEqual(g.stage, 0)
                self.assertIn("Turn off A or B", g.message)
                if start == "A":
                    self.click(g.input_rect(1).center)
                else:
                    self.key(pg.K_1)
                self.assertEqual((g.bits, g.live.actual, g.check_caption),
                                 ({start: 1, finish: 0}, "01", "Check task"))
                self.assertIsNone(input_action(g.bits, g.trial[0]))
                self.player.check_circuit()
                self.assertEqual((g.stage, task_list(g)[1]), (1, 2))
                self.assertEqual(input_action(g.bits, g.trial[0])[0], finish)
                self.player.check_circuit()  # Re-checking the same lamp does not advance.
                self.assertEqual(g.stage, 1)
                self.assertIn(f"Turn {finish} on", g.message)

                self.click(g.input_rect(tuple(g.bits).index(finish)).center)
                self.assertEqual((g.live.actual, g.check_caption), ("10", "Check task"))
                self.player.check_circuit()
                self.assertEqual((g.stage, g.check_caption), (2, "Finish level"))
                self.assertEqual((g.snapshot(), g.hints), (board, 0))
                self.player.check_circuit()
                self.assertEqual(g.best[CARGO_COUNT], 3)

    def test_b_only_progress_survives_wiring_history_and_reopening_the_saved_board(self):
        g = self.g
        g.best.update(dict.fromkeys(STORY[:STORY.index(CARGO_COUNT)], 3))
        self.enter(alternate=True)
        self.try_row(1)
        self.player.check_circuit()
        original = g.snapshot()
        self.assertEqual((g.stage, g.bits), (1, {"A": 0, "B": 1}))
        self.click((57, 640))  # Undo the last jumper
        self.assertEqual(g.stage, 0)
        self.click((138, 640))
        self.assertEqual((g.snapshot(), g.stage, g.bits), (original, 1, {"A": 0, "B": 1}))
        g.begin(STORY[STORY.index(CARGO_COUNT) - 1])
        g.show_map()
        self.player.click_stop(CARGO_COUNT)
        self.assertEqual((g.mode, g.snapshot(), g.stage, g.bits), ("play", original, 1, {"A": 0, "B": 1}))
        self.assertIn("Turn A on", g.trial[1])
        self.assertFalse(g.hints)

    def test_a_correct_b_only_row_cannot_hide_a_different_failing_row(self):
        g = self.g
        g.begin(CARGO_COUNT)
        self.click((1171, 44))
        # Feed Twos from A. Only the A-only setup then has an incorrect lamp.
        plan = "A X1 P1 L1, B X2 P2, X L0, K0 R1, R2 -, K1 U1, U2 -"
        for wire in build(g.pins, plan):
            for end in wire:
                self.click(point(end))
        self.try_row(1)
        self.assertTrue(g.live.passed)
        self.assertFalse(g.circuit.rows[2].passed)
        self.assertFalse(g.can_record)
        self.player.check_circuit()
        self.assertEqual((g.stage, g.check_caption), (0, "Check circuit"))
        self.assertNotIn(CARGO_COUNT, g.best)
