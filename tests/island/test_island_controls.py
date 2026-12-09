"""Open the free illustrated guide without disturbing an experiment."""

import unittest

from battery_quest.island.island_board import point
from battery_quest.island.island_labs import ALL_LEVELS
from tests.island import test_campaign as play


class IslandControlsTests(unittest.TestCase):
    """Open and close the control guide during a build."""

    @classmethod
    def setUpClass(cls):
        """Prepare the shared campaign display for help overlay tests."""
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        """Give each control test its own campaign and temporary save files."""
        self.game = play.CampaignChecks()
        self.addCleanup(self.game.doCleanups)
        self.game.setUp()

    def key(self, key):
        """Send an unmodified keyboard event through the application input handler."""
        self.game.app.event(play.pg.event.Event(play.pg.KEYDOWN, key=key, mod=0))

    def test_open_by_mouse_and_keyboard_at_every_stop_with_a_wire_in_progress(self):
        """Open and close help at every stop without dropping a pending jumper."""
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
        """Preserve sandbox probes and saved data across a keyboard help visit."""
        s = self.game.open_sandbox()
        self.game.click((800, 109))
        before = s.tips.copy(), s.path.read_bytes()
        self.key(play.pg.K_F1)
        self.assertEqual(s.mode, "controls")
        self.game.click((1068, 93))
        self.assertEqual((s.mode, s.manual_reading), ("play", "2.50 V"))
        self.assertEqual((s.tips, s.path.read_bytes()), before)
