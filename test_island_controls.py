"""Open the free illustrated guide without disturbing an experiment."""

import unittest

import test_campaign as play
from island_board import point
from island_labs import ALL_LEVELS


class IslandControlsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        self.game = play.CampaignChecks()
        self.addCleanup(self.game.doCleanups)
        self.game.setUp()

    def key(self, key):
        self.game.app.event(play.pg.event.Event(play.pg.KEYDOWN, key=key, mod=0))

    def test_open_by_mouse_and_keyboard_at_every_stop_with_a_wire_in_progress(self):
        g = self.game.g
        for i in range(len(ALL_LEVELS)):
            with self.subTest(level=i):
                g.begin(i)
                self.game.click(point(g.pins["+"]))
                before = g.snapshot()
                self.game.click((837 if i in (0, 1, 2, 3, 4, 6) else 469, 36))
                self.assertEqual(g.mode, "controls")
                self.game.click((1068, 93))
                self.assertEqual(g.mode, "play")
                self.key(play.pg.K_F1)
                self.assertEqual(g.mode, "controls")
                self.key(play.pg.K_ESCAPE)
                self.assertEqual((g.mode, g.start, g.hints), ("play", g.pins["+"], 0))
                self.assertEqual(g.snapshot(), before)

    def test_sandbox_keyboard_help_keeps_the_measured_voltage(self):
        s = self.game.open_sandbox()
        self.game.click((800, 109))
        before = s.tips.copy(), s.path.read_bytes()
        self.key(play.pg.K_F1)
        self.assertEqual(s.mode, "controls")
        self.game.click((1068, 93))
        self.assertEqual((s.mode, s.manual_reading), ("play", "2.50 V"))
        self.assertEqual((s.tips, s.path.read_bytes()), before)
