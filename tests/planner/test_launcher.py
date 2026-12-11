"""Check the main menu and Sandbox routes using the application's click targets."""

import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from battery_quest.common.console import SIZE, font
from battery_quest.island.campaign import WORLD_GUIDES, WORLDS
from battery_quest.island.island_transitions import BAY, GROVE, HALL, PIER, SCENE_SECONDS, draw_world_transition
from battery_quest.island.island_travel import RETURN_TIME
from battery_quest.planner.breadboard import load_catalog
from battery_quest.workbench.game import Workbench
from battery_quest.workbench.preferences import MAP_GEAR
from battery_quest.workbench.scene_transition import DURATION, SceneTransition


class LauncherChecks(unittest.TestCase):
    """Exercise the destinations and a returning player's saved state."""

    @classmethod
    def setUpClass(cls):
        """Create a shared display and catalog for the menu."""
        pg.init()
        cls.screen = pg.display.set_mode(SIZE)
        font.cache_clear()
        cls.catalog = load_catalog()

    @classmethod
    def tearDownClass(cls):
        """Release the test display."""
        font.cache_clear()
        pg.quit()

    def setUp(self):
        """Use fresh player files for each route test."""
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "progress"
        self.app = self.workbench()

    def workbench(self):
        """Create a new instance reading the same player directory."""
        return Workbench(self.screen, self.catalog, self.path)

    def click(self, x, y):
        """Activate a visible button through the workbench event handler."""
        self.app.draw()
        self.app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=(x, y), button=1))
        self.app.event(pg.event.Event(pg.MOUSEBUTTONUP, pos=(x, y), button=1))

    def test_first_launch_and_returning_player(self):
        """Visit Home on the first boot and resume the map on subsequent boots."""
        self.app.launch()
        self.assertEqual(self.app.view, "home")
        second = self.workbench()
        second.launch()
        self.assertEqual((second.view, second.campaign.mode), ("island", "map"))

    def test_quitting_from_runtime_results_protects_an_unsaved_board(self):
        """Keep the circuit after canceling or a failed save, then reopen the saved copy."""
        self.click(640, 584)
        self.app.try_xor()
        expected = self.app.design()
        quit_event = pg.event.Event(pg.QUIT)
        self.app.event(quit_event)
        self.click(1200, 130)  # The Home button behind the prompt must not fire.
        self.assertTrue(self.app.quit_open)
        self.assertEqual(self.app.view, "editor")
        self.click(450, 434)
        self.assertFalse(self.app.quit_open)

        self.click(883, 607)
        self.assertEqual(self.app.view, "graph")
        self.app.event(quit_event)
        self.app.event(quit_event)
        with patch("battery_quest.workbench.game.save_board", side_effect=OSError):
            self.click(819, 434)
        self.assertTrue(self.app.running and self.app.quit_open)
        self.assertIn("Could not save", self.app.quit_error)
        self.assertEqual(self.app.design(), expected)
        self.click(819, 434)
        self.assertFalse(self.app.running)
        self.app = self.workbench()
        self.click(640, 584)
        self.assertEqual(self.app.design(), expected)

    def test_quitting_through_logic_board_protects_the_open_sandbox_project(self):
        """Let players explicitly discard edits to the active manual board."""
        self.click(640, 584)
        self.click(494, 133)
        saved = self.app.save_path.read_bytes()
        self.app.try_xor()
        self.click(202, 134)
        self.assertEqual((self.app.view, self.app.campaign.mode), ("island", "sandbox"))
        self.app.event(pg.event.Event(pg.QUIT))
        self.assertTrue(self.app.running and self.app.quit_open)
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE))
        self.assertFalse(self.app.quit_open)
        self.assertTrue(self.app.board)
        self.app.event(pg.event.Event(pg.QUIT))
        self.click(622, 434)
        self.assertFalse(self.app.running)
        self.assertEqual(self.app.save_path.read_bytes(), saved)

    def test_quit_retries_failed_logic_autosave_even_during_playback(self):
        """Keep a Logic board after a save error, then write it on retry."""
        self.click(640, 584)
        self.click(202, 134)
        logic = self.app.campaign.sandbox
        quit_event = pg.event.Event(pg.QUIT)
        with patch("battery_quest.sandbox.sandbox_save.save", side_effect=PermissionError):
            self.click(800, 109)
            self.assertTrue(logic.unsaved_edits)
            expected, history = logic.snapshot(), len(logic.past)
            self.app.event(quit_event)
            self.assertTrue(self.app.running and self.app.quit_open)
            self.click(450, 434)
            self.assertFalse(self.app.quit_open)
            self.assertEqual((logic.snapshot(), len(logic.past)), (expected, history))

            self.click(1100, 740)
            self.assertEqual(logic.mode, "flow")
            self.app.event(quit_event)
            self.click(819, 434)
            self.assertTrue(self.app.running and self.app.quit_open)
            self.assertIn("Logic board", self.app.quit_error)
            self.assertEqual(logic.mode, "flow")
            self.assertEqual(logic.snapshot(), expected)
            self.assertFalse(logic.path.exists())
        self.click(819, 434)
        self.assertFalse(self.app.running)
        self.assertFalse(self.app.save_path.exists())
        self.app = self.workbench()
        self.click(640, 584)
        self.click(202, 134)
        self.assertEqual(self.app.campaign.sandbox.snapshot(), expected)

    def test_quit_saves_both_sandbox_boards_and_retries_only_the_failed_one(self):
        """Preserve a successful write while the other board still needs saving."""
        self.click(640, 584)
        self.app.try_xor()
        battery = self.app.design()
        self.click(202, 134)
        logic = self.app.campaign.sandbox
        with patch("battery_quest.sandbox.sandbox_save.save", side_effect=PermissionError):
            self.click(800, 109)
        expected = logic.snapshot()
        self.app.event(pg.event.Event(pg.QUIT))
        with patch("battery_quest.workbench.game.save_board", side_effect=PermissionError):
            self.click(819, 434)
        self.assertTrue(self.app.running and self.app.quit_open)
        self.assertIn("battery board", self.app.quit_error)
        self.assertFalse(logic.unsaved_edits)
        with patch("battery_quest.sandbox.sandbox_save.save") as save_logic:
            self.click(819, 434)
            save_logic.assert_not_called()
        self.assertFalse(self.app.running)

        self.app = self.workbench()
        self.click(640, 584)
        self.assertEqual(self.app.design(), battery)
        self.click(202, 134)
        self.assertEqual(self.app.campaign.sandbox.snapshot(), expected)

    def test_existing_progress_also_resumes(self):
        """Recognize an existing save when installing the menu update."""
        self.path.mkdir()
        save = self.path / "signal-island.json"
        original = '{"0": 0, "1": 3}'
        save.write_text(original)
        self.app.launch()
        self.assertEqual(self.app.view, "island")
        self.assertEqual(self.app.campaign.best[1], 3)
        self.assertEqual(save.read_text(), original)

    def test_three_destinations_and_world_guides(self):
        """Show all guide names on a reachable page with a return to Home."""
        c = self.app.canvas
        self.app.draw()
        self.assertEqual(
            [action.__name__ for _, action in c.targets],
            ["play_island", "open_sandbox", "show_characters"],
        )
        self.click(968, 580)
        self.assertEqual(self.app.view, "characters")
        with patch.object(c, "text", wraps=c.text) as texts:
            self.app.draw()
        rendered = [call.args[0] for call in texts.call_args_list]
        self.assertEqual(
            WORLD_GUIDES, ("Tralalero Tralala", "Strawberry Elephant", "Ballerina Coppachina", "Triple T")
        )
        for name in (*WORLDS, *WORLD_GUIDES):
            self.assertIn(name, rendered)
        self.click(135, 90)
        self.assertEqual(self.app.view, "home")

    def test_campaign_settings_can_be_changed_before_the_first_level(self):
        """Expose motion preferences on the map and keep the first stop untouched."""
        self.app.launch()
        self.click(310, 584)
        self.click(*MAP_GEAR.center)
        self.assertTrue(self.app.settings_open)
        with patch.object(self.app.canvas, "text", wraps=self.app.canvas.text) as texts:
            self.app.draw()
        rendered = [call.args[0] for call in texts.call_args_list]
        self.assertIn("Reduced motion", rendered)
        self.assertNotIn("Start tests at 2×", rendered)
        self.click(1180, 206)
        self.assertTrue(self.app.canvas.reduced_motion)
        self.click(850, 34)  # The map keeps its current world on dismissal.
        self.assertFalse(self.app.settings_open)
        game = self.app.campaign
        self.assertEqual((game.mode, game.world, game.number), ("map", 0, None))
        self.assertIsNone(game.travel)
        self.app = self.workbench()
        self.app.launch()
        self.assertEqual(self.app.view, "island")
        self.assertTrue(self.app.canvas.reduced_motion)

    def test_sandbox_from_map_before_level_five_and_logic_board_round_trip(self):
        """Open free placement before earning stars and keep the active Sandbox build."""
        self.click(310, 584)
        self.assertFalse(self.app.campaign.best)
        self.click(990, 34)
        self.assertEqual(self.app.view, "editor")
        self.assertFalse(self.app.board)
        self.app.try_xor()
        original = self.app.design()
        self.click(202, 134)
        self.assertEqual((self.app.view, self.app.campaign.mode), ("island", "sandbox"))
        self.click(65, 36)
        self.assertEqual(self.app.view, "editor")
        self.assertEqual(self.app.design(), original)
        self.click(883, 607)
        self.assertEqual(self.app.view, "graph")

    def test_scene_transition_reveals_the_destination_and_honors_reduced_motion(self):
        """Keep the outgoing pixels ahead of the wave and finish on the actual new screen."""
        app = self.app
        wipe = SceneTransition()
        wipe.draw(app, 0)
        self.assertIsNone(wipe.outgoing)
        old = self.screen.copy()

        app.show_characters()
        wipe.draw(app, DURATION / 2)
        self.assertIsNotNone(wipe.outgoing)
        self.assertEqual(self.screen.get_at((1000, 400)), old.get_at((1000, 400)))
        region = pg.Rect(128, 104, 385, 240)
        self.assertNotEqual(
            pg.image.tobytes(self.screen.subsurface(region), "RGB"),
            pg.image.tobytes(old.subsurface(region), "RGB"),
        )
        wipe.draw(app, DURATION)
        self.assertIsNone(wipe.outgoing)
        arrived = pg.image.tobytes(self.screen, "RGB")
        app.draw()
        self.assertEqual(pg.image.tobytes(self.screen, "RGB"), arrived)

        app.canvas.reduced_motion = True
        app.home_screen()
        wipe.draw(app, 0)
        self.assertIsNone(wipe.outgoing)
        self.assertEqual(pg.image.tobytes(self.screen, "RGB"), pg.image.tobytes(old, "RGB"))

    def test_new_input_finishes_a_scene_transition(self):
        """While the wipe is visible, the destination still handles a new click."""
        wipe = SceneTransition()
        app = self.app
        wipe.draw(app, 0)
        app.show_characters()
        wipe.draw(app, DURATION / 2)
        self.assertIsNotNone(wipe.outgoing)

        click = pg.event.Event(pg.MOUSEBUTTONDOWN, pos=(135, 90), button=1)
        wipe.handle_input(click)
        app.event(click)
        wipe.draw(app, 0)
        self.assertEqual(app.view, "home")
        self.assertIsNone(wipe.outgoing)

    def test_level_entry_wipe_does_not_stack_with_the_scene_wave(self):
        """Use the map's entry animation on the way in and the wave on the way back."""
        app = self.app
        app.play_island()
        game = app.campaign
        wipe = SceneTransition()
        wipe.draw(app, 0)
        game.request_entry(0)
        game.entry.accept()
        game.advance(0.5)
        self.assertEqual(game.mode, "story")
        wipe.draw(app, 0.05)
        self.assertIsNone(wipe.outgoing)
        game.advance(1)
        wipe.draw(app, 0)
        game.show_map()
        wipe.draw(app, 0.1)
        self.assertIsNotNone(wipe.outgoing)

    def test_campaign_transitions_follow_the_destination_world(self):
        """Select the correct animation when the player previews a different map."""
        app = self.app
        app.play_island()
        app.settings["entry_animation"] = False
        wipe = SceneTransition()
        wipe.draw(app, 0)
        for world in (GROVE, HALL, BAY, PIER):
            with self.subTest(world=world):
                self.click(424 + world * 144, 34)
                wipe.draw(app, 0.15)
                self.assertEqual(wipe.world, world)
                self.assertIsNotNone(wipe.outgoing)
                wipe.draw(app, SCENE_SECONDS[world])
                self.assertIsNone(wipe.outgoing)
                arrived = pg.image.tobytes(self.screen, "RGB")
                app.draw()
                self.assertEqual(pg.image.tobytes(self.screen, "RGB"), arrived)

    def test_ferry_arrival_wipes_into_the_new_world(self):
        """Keep the ferry's own animation clear, then reveal the destination map."""
        app = self.app
        app.play_island()
        game = app.campaign
        game.arrivals.add(BAY)
        wipe = SceneTransition()
        wipe.draw(app, 0)
        self.click(856, 34)
        self.assertIsNotNone(game.travel)
        wipe.draw(app, 0.1)
        self.assertIsNone(wipe.outgoing)
        app.advance(RETURN_TIME)
        wipe.draw(app, 0.1)
        self.assertEqual((game.world, wipe.world), (BAY, BAY))
        self.assertIsNotNone(wipe.outgoing)

    def test_world_wipes_show_distinct_frames_and_leave_clear_endpoints(self):
        """All four effects reveal the entire new frame at their final position."""
        old = pg.Surface(SIZE)
        new = pg.Surface(SIZE)
        old.fill("#13273d")
        new.fill("#c3ada2")
        old_pixels = pg.image.tobytes(old, "RGB")
        new_pixels = pg.image.tobytes(new, "RGB")
        midpoints = set()
        for world in (PIER, GROVE, HALL, BAY):
            with self.subTest(world=world):
                frame = new.copy()
                draw_world_transition(frame, old, 0, world)
                self.assertEqual(pg.image.tobytes(frame, "RGB"), old_pixels)
                frame.blit(new, (0, 0))
                draw_world_transition(frame, old, 0.5, world)
                midpoints.add(pg.image.tobytes(frame, "RGB"))
                frame.blit(new, (0, 0))
                draw_world_transition(frame, old, 1, world)
                self.assertEqual(pg.image.tobytes(frame, "RGB"), new_pixels)
        self.assertEqual(len(midpoints), 4)

    def test_curtains_follow_a_parabolic_position(self):
        """The panels reach three quarters of their travel at a quarter of the duration."""
        outgoing = pg.Surface((128, 96))
        incoming = outgoing.copy()
        outgoing.fill("#13273d")
        incoming.fill("#c3ada2")
        for progress, edge in ((0.125, 28), (0.25, 48), (0.75, 48), (0.875, 28)):
            with self.subTest(progress=progress):
                frame = incoming.copy()
                background = (outgoing if progress < 0.5 else incoming).get_at((64, 48))
                draw_world_transition(frame, outgoing, progress, HALL)
                self.assertNotEqual(frame.get_at((edge - 1, 48)), background)
                self.assertEqual(frame.get_at((edge, 48)), background)
                self.assertEqual(frame.get_at((127 - edge, 48)), background)
                self.assertNotEqual(frame.get_at((128 - edge, 48)), background)

        frame = incoming.copy()
        draw_world_transition(frame, outgoing, 0.5, HALL)
        self.assertNotIn(frame.get_at((64, 48)), (outgoing.get_at((64, 48)), incoming.get_at((64, 48))))
