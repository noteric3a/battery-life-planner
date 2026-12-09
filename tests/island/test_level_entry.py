"""Test the shared confirmation, travel effect and settings with actual map clicks."""

import tempfile
import unittest
from pathlib import Path

from battery_quest.island.island_art import STOPS
from battery_quest.island.island_entry import CANCEL, DURATION, ENTER
from battery_quest.island.island_route import ROUTES, STORY, display_number
from battery_quest.meter_bay.bench_map import STOPS as LAB_STOPS
from battery_quest.workbench.preferences import MAP_GEAR
from tests.island import test_campaign as play


class EntryFlow(unittest.TestCase):
    """Exercise the normal app defaults separately from direct-entry gameplay tests."""

    @classmethod
    def setUpClass(cls):
        """Share the full-window Pygame fixture with the rest of the campaign."""
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        """Use a pristine save directory so default settings are tested too."""
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.launch()

    def launch(self):
        """Reopen the game with the same local preferences and saved work."""
        self.player = play.CampaignChecks()
        self.app = self.player.app = play.Workbench(self.player.surface, self.player.catalog, self.directory)
        self.app.play_island()
        self.g = self.player.g = self.app.campaign
        self.click = self.player.click

    def key(self, key):
        """Send a keyboard shortcut to the same handler used during play."""
        self.app.event(play.pg.event.Event(play.pg.KEYDOWN, key=key))

    def test_all_worlds_preview_then_travel(self):
        """Enter each world's first stop, sampling both halves of its animation."""
        g = self.g
        for world in range(4):
            with self.subTest(world=world):
                if world == 3:
                    index, stops = 1, LAB_STOPS
                else:
                    index, stops = ROUTES[world][0], STOPS
                    g.best = {i: 3 for i in STORY[:display_number(index)]}
                self.click((424 + world * 144, 34))
                self.click(stops[index])
                self.app.advance(3)
                self.assertEqual(g.mode, "map")
                self.assertIsNone(g.entry.elapsed)
                self.click(ENTER.center)
                self.app.advance(DURATION * 0.25)
                self.app.draw()
                self.assertEqual(g.mode, "map")
                self.assertFalse(g.c.targets)
                self.app.advance(DURATION * 0.5)
                self.app.draw()
                self.assertFalse(g.c.targets)
                self.app.advance(DURATION)
                self.assertIsNone(g.entry)
                if world == 3:
                    self.assertEqual((g.mode, g.bay.number), ("bay", index))
                else:
                    self.assertEqual((g.mode, g.number), ("story", index))
                    self.assertNotIn(index, g.drafts.boards)
                    g.show_map()

    def test_locked_and_cancelled_visits_leave_no_draft(self):
        """A locked marker previews only. No other control can fire through a prompt."""
        self.click(STOPS[1])
        self.assertEqual(self.g.focus, 1)
        self.assertIsNone(self.g.entry)
        self.click(STOPS[0])
        self.click(MAP_GEAR.center)
        self.click((1195, 33))
        self.assertFalse(self.app.settings_open)
        self.assertEqual(self.app.view, "island")
        self.click(CANCEL.center)
        self.assertEqual(self.g.focus, 1)
        self.assertIsNone(self.g.entry)
        self.click((849, 34))
        self.click(LAB_STOPS[2])
        self.assertEqual(self.g.bay.focus, 2)
        self.assertIsNone(self.g.entry)
        self.click(LAB_STOPS[1])
        self.key(play.pg.K_ESCAPE)
        self.assertEqual(self.g.mode, "map")
        self.assertIsNone(self.g.entry)
        self.assertFalse(self.g.drafts.boards or self.g.bay.drafts.entries)

    def test_settings_persist_independently_and_can_skip(self):
        """Toggle each option via the map gear, reload and check the resulting behavior."""
        self.click(MAP_GEAR.center)
        self.click((1180, 580))  # Confirm entry off
        self.key(play.pg.K_ESCAPE)
        self.launch()
        self.click((1110, 646))
        self.assertIsNotNone(self.g.entry.elapsed)
        self.key(play.pg.K_SPACE)
        self.assertIsNone(self.g.entry)
        self.assertEqual(self.g.mode, "story")
        self.player.skip_intro()
        self.player.place_wires(0)
        self.g.show_map()
        self.click(MAP_GEAR.center)
        self.click((1180, 580))  # Confirm entry on
        self.click((1180, 656))  # Entry animation off
        self.click((1180, 140))
        self.launch()
        self.click(STOPS[0])
        self.assertEqual(self.g.entry.verb, "Resume")
        self.key(play.pg.K_RETURN)
        self.assertIsNone(self.g.entry)
        self.assertEqual(self.g.mode, "play")

    def test_reduced_motion_keeps_confirmation_and_restart_protection(self):
        """The motion override never skips confirmation or changes the animation setting."""
        self.click(MAP_GEAR.center)
        self.click((1180, 504))
        self.click((1180, 140))
        self.assertTrue(self.app.settings["entry_animation"])
        self.click(STOPS[0])
        self.assertIsNone(self.g.entry.elapsed)
        self.key(play.pg.K_RETURN)
        self.assertIsNone(self.g.entry)
        self.assertEqual(self.g.mode, "story")
        self.player.skip_intro()
        self.player.place_wires(0)
        self.g.show_map()
        self.app.settings["confirm_entry"] = False
        self.click((1110, 715))
        self.assertTrue(self.g.confirm_restart)
        self.click((1110, 646))
        self.assertEqual(self.g.mode, "story")
        self.assertIsNone(self.g.entry)

    def test_victory_actions_cancel_and_skip_into_next_level(self):
        """Replay and next both preview without losing the previous result on Cancel."""
        self.g.begin(0)
        self.g.complete()
        self.click((555, 615))
        self.assertEqual(self.g.entry.verb, "Replay")
        self.click(CANCEL.center)
        self.assertEqual(self.g.mode, "win")
        self.click((750, 615))
        self.assertEqual(self.g.entry.label, "Level 1")
        self.key(play.pg.K_RETURN)
        self.click((1150, 50))  # Only skip the wipe, never skip the first story.
        self.assertIsNone(self.g.entry)
        self.assertEqual((self.g.mode, self.g.number), ("story", 1))
