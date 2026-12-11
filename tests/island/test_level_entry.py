"""Test the shared confirmation, travel effect and settings with actual map clicks."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from battery_quest.island.island_entry import CANCEL, DURATION, ENTER
from battery_quest.island.island_route import ROUTES, STORY, display_number
from battery_quest.island.island_transitions import CURTAIN_SECONDS, HALL, draw_level_transition
from battery_quest.island.island_travel import CONTINUE, CROSSING_TIME, RETURN_TIME, WELCOME_TIME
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
        self.click_stop = self.player.select_stop
        self.click_ferry = self.player.click_ferry

    def key(self, key):
        """Send a keyboard shortcut to the same handler used during play."""
        self.app.event(play.pg.event.Event(play.pg.KEYDOWN, key=key))

    def test_all_worlds_preview_then_travel(self):
        """Enter each world's first stop, sampling both halves of its animation."""
        g = self.g
        for world in range(4):
            with self.subTest(world=world):
                if world == 3:
                    index = 1
                else:
                    index = ROUTES[world][0]
                    g.best = {i: 3 for i in STORY[:display_number(index)]}
                self.click((424 + world * 144, 34))
                if self.g.travel is not None:
                    self.key(play.pg.K_ESCAPE)
                self.click_stop(index)
                self.app.advance(3)
                self.assertEqual(g.mode, "map")
                self.assertIsNone(g.entry.elapsed)
                self.click(ENTER.center)
                duration = CURTAIN_SECONDS if world == HALL else DURATION
                self.app.advance(duration * 0.4)
                with patch(
                    "battery_quest.island.island_entry.draw_level_transition", wraps=draw_level_transition
                ) as wipe:
                    self.app.draw()
                self.assertEqual(wipe.call_args.args[-1], world)
                self.assertEqual(g.mode, "map")
                self.assertFalse(g.c.targets)
                self.app.advance(duration * 0.2)
                self.app.draw()
                self.assertFalse(g.c.targets)
                self.assertNotEqual(g.mode, "map")
                self.app.advance(duration * 0.41)
                self.assertIsNone(g.entry)
                if world == 3:
                    self.assertEqual((g.mode, g.bay.number), ("bay", index))
                else:
                    self.assertEqual((g.mode, g.number), ("story", index))
                    self.assertNotIn(index, g.drafts.boards)
                    g.show_map()

    def test_locked_and_cancelled_visits_leave_no_draft(self):
        """A locked marker previews only. No other control can fire through a prompt."""
        self.click_stop(1)
        self.assertEqual(self.g.focus, 1)
        self.assertIsNone(self.g.entry)
        self.click_stop(0)
        self.click(MAP_GEAR.center)
        self.click((1195, 33))
        self.assertFalse(self.app.settings_open)
        self.assertEqual(self.app.view, "island")
        self.click(CANCEL.center)
        self.assertEqual(self.g.focus, 1)
        self.assertIsNone(self.g.entry)
        self.click((849, 34))
        self.key(play.pg.K_ESCAPE)
        self.click_stop(2)
        self.assertEqual(self.g.bay.focus, 2)
        self.assertIsNone(self.g.entry)
        self.click_stop(1)
        self.key(play.pg.K_ESCAPE)
        self.assertEqual(self.g.mode, "map")
        self.assertIsNone(self.g.entry)
        self.assertFalse(self.g.drafts.boards or self.g.bay.drafts.entries)

    def test_settings_persist_independently_and_can_skip(self):
        """Toggle each option via the map gear, reload and check the resulting behavior."""
        self.click(MAP_GEAR.center)
        self.click((1180, 276))  # Confirm entry off
        self.key(play.pg.K_ESCAPE)
        self.launch()
        self.assertFalse(self.app.settings["confirm_entry"])
        self.click((1110, 646))  # The sidebar no longer starts the tutorial.
        self.assertIsNone(self.g.entry)
        self.click_stop(0)
        self.assertIsNone(self.g.entry.elapsed)
        self.assertEqual(self.g.mode, "map")
        self.click(ENTER.center)
        self.assertIsNotNone(self.g.entry.elapsed)
        self.key(play.pg.K_SPACE)
        self.assertIsNone(self.g.entry)
        self.assertEqual(self.g.mode, "story")
        self.player.skip_intro()
        self.player.place_wires(0)
        self.g.show_map()
        self.click(MAP_GEAR.center)
        self.click((1180, 276))  # Confirm entry on
        self.click((1180, 352))  # Entry animations off
        self.click((1180, 140))
        self.launch()
        self.click_stop(0)
        self.assertEqual(self.g.entry.verb, "Resume")
        self.key(play.pg.K_RETURN)
        self.assertIsNone(self.g.entry)
        self.assertEqual(self.g.mode, "play")

    def test_reduced_motion_keeps_confirmation_and_restart_protection(self):
        """The motion override never skips confirmation or changes the animation setting."""
        self.click(MAP_GEAR.center)
        self.click((1180, 200))
        self.click((1180, 140))
        self.assertTrue(self.app.settings["entry_animation"])
        self.click_stop(0)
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

    def test_victory_replay_reopens_an_editable_board(self):
        """Keep colored wires and pages after the replay confirmation and transition."""
        g = self.g
        g.best[0] = 0
        g.begin(1)
        g.pick_color("Violet")
        g.slots = [(0, 8, 2), (0, 21, 4)]
        g.update()
        self.player.place_wires(1)
        self.click((906, 640))
        self.assertEqual(g.pages, 2)
        original = g.snapshot()
        self.player.check_circuit()
        self.assertEqual(g.mode, "win")
        self.click((555, 615))
        self.assertEqual(g.entry.verb, "Replay")
        self.key(play.pg.K_RETURN)
        self.app.advance(DURATION)
        self.assertEqual(g.mode, "play")
        self.assertFalse(g.won or g.first_win)
        self.assertEqual(g.snapshot(), original)
        self.assertEqual(set(g.wires.values()), {"Violet"})
        self.launch()
        g = self.g
        self.click_stop(1)
        self.key(play.pg.K_RETURN)
        self.app.advance(DURATION)
        self.assertEqual(g.snapshot(), original)
        self.assertIn(1, g.drafts.completed)
        self.assertNotIn(1, g.drafts.boards)
        self.click((224, 641))
        self.assertFalse(g.wires)
        self.click((51, 641))
        self.assertEqual(g.snapshot(), original)

    def test_ferry_welcome_saves_and_return_crossing_is_short(self):
        """Board the pier ferry twice with a fresh app instance between the trips."""
        self.g.best = {i: 3 if i else 0 for i in range(7)}
        self.g.path.write_text(json.dumps(self.g.best))
        self.click_ferry()
        self.assertTrue(self.g.travel.first)
        self.assertEqual(self.g.world, 0)
        self.assertFalse(self.g.arrivals_path.exists())
        self.app.advance(CROSSING_TIME + 0.2)
        self.click(CONTINUE.center)
        self.assertEqual(self.g.world, 1)
        self.assertEqual(json.loads(self.g.arrivals_path.read_text()), [1])

        self.launch()
        self.click((423, 34))
        self.app.advance(RETURN_TIME)
        self.assertEqual(self.g.world, 0)
        self.click_ferry()
        self.assertFalse(self.g.travel.first)
        self.app.advance(RETURN_TIME)
        self.assertEqual(self.g.world, 1)
        self.assertIsNone(self.g.travel)

    def test_onward_boats_have_their_own_welcomes(self):
        """Continue from the grove to the theater and from there to the rooftop."""
        unlocked = STORY[: display_number(ROUTES[2][0])]
        self.g.best = {i: 3 if i else 0 for i in unlocked}
        self.g.visit(1)
        self.click((1113, 760))
        self.assertTrue(self.g.travel.first)
        self.assertEqual(self.g.travel.world, 2)
        self.click(MAP_GEAR.center)
        self.assertFalse(self.app.settings_open)
        self.app.advance(CROSSING_TIME + WELCOME_TIME)
        self.assertEqual(self.g.world, 2)
        self.assertEqual(self.g.arrivals, {2})
        self.click((1113, 760))
        self.assertTrue(self.g.travel.first)
        self.assertEqual(self.g.travel.world, 3)
        self.key(play.pg.K_ESCAPE)
        self.assertEqual(self.g.world, 3)
        self.assertEqual(self.g.arrivals, {2, 3})
        self.assertEqual(self.g.best, {i: 3 if i else 0 for i in unlocked})

    def test_crossing_from_victory_starts_after_confirming_the_level(self):
        """Keep Cancel on the result and open the chosen level when the ferry docks."""
        self.g.best = {i: 3 if i else 0 for i in range(6)}
        self.g.begin(6)
        self.g.complete()
        self.click((750, 615))
        self.assertIsNotNone(self.g.entry)
        self.click(CANCEL.center)
        self.assertEqual(self.g.mode, "win")
        self.assertIsNone(self.g.travel)
        self.click((750, 615))
        self.key(play.pg.K_RETURN)
        self.assertIsNone(self.g.entry)
        self.assertTrue(self.g.travel.first)
        self.assertEqual(self.g.number, 6)
        self.key(play.pg.K_SPACE)
        self.assertEqual((self.g.mode, self.g.number), ("story", ROUTES[1][0]))
        self.assertEqual(self.g.arrivals, {1})

    def test_locked_previews_and_motion_settings(self):
        """Preview locked worlds freely and keep welcomes still under reduced motion."""
        self.click_ferry()
        self.assertEqual(self.g.world, 1)
        self.assertIsNone(self.g.travel)
        self.assertFalse(self.g.arrivals)
        self.g.visit(0)
        self.g.best = {i: 3 if i else 0 for i in range(7)}
        self.g.c.reduced_motion = True
        self.click_ferry()
        self.assertEqual(self.g.travel.elapsed, CROSSING_TIME)
        self.app.advance(10)
        self.assertEqual(self.g.travel.elapsed, CROSSING_TIME)
        self.click(CONTINUE.center)
        self.click((423, 34))
        self.assertEqual(self.g.world, 0)
        self.click_ferry()
        self.assertEqual(self.g.world, 1)
        self.assertIsNone(self.g.travel)

        self.g.c.reduced_motion = False
        self.app.settings["entry_animation"] = False
        self.click((848, 34))
        self.assertEqual(self.g.world, 3)
        self.assertIsNone(self.g.travel)
        self.assertEqual(self.g.arrivals, {1})
