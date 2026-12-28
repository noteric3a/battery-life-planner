"""Try interchangeable votes without skipping either majority branch."""

import unittest

from battery_quest.island.island_board import point
from battery_quest.island.island_check import task_list
from battery_quest.island.island_route import STORY
from battery_quest.island.island_table import TABLE_BUTTON, table_layout
from battery_quest.island.island_trials import input_action
from tests.island import test_campaign as play
from tests.island.test_island import build
from tests.island.test_lagoon_levels import ALTERNATES, BUILDS

VOTE = 37


class VoteTrials(unittest.TestCase):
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
        _, _, self.rows = table_layout(8)

    def enter(self, plan=BUILDS[VOTE], *, alternate=False):
        g = self.g
        g.begin(VOTE)
        self.click((1171, 44))
        for wire in build(g.pins, plan, alternate):
            for end in wire:
                self.click(point(end))
            self.assertIn(wire, g.wires)

    def try_row(self, bits):
        self.click(TABLE_BUTTON.center)
        self.assertEqual(self.g.mode, "table")
        self.click(self.rows[int(bits, 2)].center)
        self.assertEqual((self.g.mode, self.g.live.inputs), ("table", bits))
        self.player.meter_key(play.pg.K_ESCAPE)
        self.assertEqual((self.g.mode, self.g.live.inputs), ("play", bits))

    def test_any_single_vote_and_either_c_pair_can_lead_to_three_stars(self):
        g = self.g
        for single, pair in (("100", "101"), ("010", "011"), ("001", "011")):
            with self.subTest(single=single, pair=pair):
                self.enter(ALTERNATES[VOTE] if pair == "011" else BUILDS[VOTE], alternate=pair == "011")
                self.assertTrue(all(row.passed for row in g.circuit.rows))
                self.assertIsNone(input_action(g.bits, g.trial[0]))
                self.assertIn("A, B or C", g.trial[1])
                self.assertEqual(task_list(g)[0][1:], ("Any 1 · Dark", "C + (A or B)", "A + B · C off"))
                board = g.snapshot(), tuple(g.past)
                for stage, bits in enumerate((single, pair, "110")):
                    self.try_row(bits)
                    self.assertEqual((g.live.actual, g.check_caption),
                                     ("0" if stage == 0 else "1", "Check task"))
                    self.assertIsNone(input_action(g.bits, g.trial[0]))
                    self.player.check_circuit()
                    self.assertEqual(g.stage, stage + 1)
                self.assertEqual((g.snapshot(), tuple(g.past), g.hints), (*board, 0))
                self.player.check_circuit()
                self.assertEqual((g.mode, g.best[VOTE]), ("win", 3))

    def test_lit_states_cannot_substitute_for_the_wrong_trial_and_prompts_recover(self):
        g = self.g
        self.enter()
        for bits, remedy in (("000", "just one"), ("110", "either vote"), ("111", "two votes")):
            self.try_row(bits)
            self.assertIsNone(input_action(g.bits, g.trial[0]))
            self.player.check_circuit()
            self.assertEqual(g.stage, 0)
            self.assertIn(remedy, g.message)
        self.try_row("010")
        self.player.check_circuit()
        self.assertEqual(input_action(g.bits, g.trial[0]), ("C", "Turn C on"))
        self.try_row("110")
        self.player.check_circuit()
        self.assertEqual(g.stage, 1)
        self.assertIn("Turn on C", g.message)
        self.try_row("111")
        self.assertIsNone(input_action(g.bits, g.trial[0]))
        self.player.check_circuit()
        self.assertEqual(g.stage, 1)
        self.assertIn("Turn off A or B", g.message)

        self.try_row("011")
        self.player.check_circuit()
        for bits in ("011", "101", "111"):
            self.try_row(bits)
            self.assertTrue(g.is_lit("L"))
            self.player.check_circuit()
            self.assertEqual(g.stage, 2)
            self.assertIn("Leave C off", g.message)
        self.try_row("110")
        self.player.check_circuit()
        self.assertEqual(g.check_caption, "Finish level")

    def test_draft_resumes_nondefault_vote_then_keeps_distinct_remaining_branch(self):
        g = self.g
        g.best.update(dict.fromkeys(STORY[:STORY.index(VOTE)], 3))
        self.enter(ALTERNATES[VOTE], alternate=True)
        for bits in ("010", "011"):
            self.try_row(bits)
            self.player.check_circuit()
        self.assertEqual(g.drafts.boards[VOTE]["stage"], 2)
        saved_board = g.snapshot()
        self.click((57, 640))
        self.assertEqual(g.stage, 0)
        self.click((138, 640))
        self.assertEqual((g.snapshot(), g.stage), (saved_board, 2))
        g.begin(STORY[STORY.index(VOTE) - 1])
        g.show_map()
        self.player.click_stop(VOTE)
        self.assertEqual((g.mode, g.snapshot(), g.stage, g.live.inputs), ("play", saved_board, 2, "011"))
        self.assertIn("Leave C off", g.trial[1])
        self.assertFalse(g.hints)

    def test_a_working_pair_does_not_excuse_a_failed_row_elsewhere(self):
        g = self.g
        # Misroute B to T1. B+C still wins, but B alone wrongly lights L.
        plan = BUILDS[VOTE].replace("B P2 O2, C T1", "B P2 O2 T1")
        self.enter(plan)
        self.try_row("011")
        self.assertTrue(g.live.passed and g.is_lit("L"))
        self.assertFalse(g.circuit.rows[2].passed)
        self.assertFalse(g.can_record)
        self.player.check_circuit()
        self.assertEqual((g.stage, g.check_caption), (0, "Check circuit"))
        self.assertNotIn(VOTE, g.best)
