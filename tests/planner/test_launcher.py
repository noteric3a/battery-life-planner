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
from battery_quest.planner.breadboard import load_catalog
from battery_quest.workbench.game import Workbench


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
