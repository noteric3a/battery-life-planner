"""Exercise the clickable truth tables inside the six single-gate lessons."""

import unittest

from battery_quest.island.island_guide import GATE_STEPS
from battery_quest.island.island_pulse import CYAN, YELLOW
from tests.island import test_campaign as play


class GateRows(unittest.TestCase):
    """Use real mouse clicks to verify the lesson diagram and guided progress."""

    @classmethod
    def setUpClass(cls):
        """Share one test display for the practice circuit previews."""
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        """Give each test an isolated campaign and save directory."""
        self.player = play.CampaignChecks()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()

    def test_click_patterns_and_follow_the_lamp(self):
        """Match every preview to its truth table and finish a lesson using rows alone."""
        t = self.player
        g = t.g
        for level in (7, 8, 27, 28, 29, 30):
            with self.subTest(level=level):
                g.begin(level)
                g.teach()
                g.c.reduced_motion = level % 2 == 0
                demo = g.example
                first = 843 if level == 7 else 738
                for bits, _ in GATE_STEPS[level]:
                    t.click((first + 105 * int(bits, 2), 507))
                self.assertEqual(demo.step, len(GATE_STEPS[level]))
                for i, result in enumerate(g.level.table):
                    x = first + 105 * i
                    t.click((x, 507))
                    t.app.draw()
                    self.assertEqual(tuple(demo.bits.values()), tuple(map(int, format(i, f"0{len(g.bits)}b"))))
                    color = YELLOW if int(result) else CYAN
                    self.assertEqual(t.surface.get_at((940, 409)), play.pg.Color(color))
                self.assertFalse(g.hints or g.wires or any(g.bits.values()))

    def test_two_input_change_counts_only_the_selected_pattern(self):
        """Selecting 11 from 00 must not credit the intermediate AND exercise for 10."""
        t = self.player
        t.g.begin(8)
        t.g.teach()
        t.click((1053, 507))
        self.assertEqual(t.g.example.result["L"], 1)
        self.assertEqual(t.g.example.step, 0)
