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
from battery_quest.sandbox import sandbox_link
from battery_quest.workbench.game import Workbench
from battery_quest.workbench.launcher import GUIDE_CARDS, GUIDE_KEYS, HOME_CARDS, HOME_KEYS, destinations
from battery_quest.workbench.preferences import GEAR, MAP_GEAR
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

    def logic_key(self, mod=0, repeat=False):
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_l, mod=mod, repeat=repeat))
        self.app.draw()

    def menu_key(self, key, *, mod=0, repeat=False):
        self.app.event(pg.event.Event(pg.KEYDOWN, key=key, mod=mod, repeat=repeat))
        self.app.event(pg.event.Event(pg.KEYUP, key=key, mod=mod))
        self.app.draw()

    def rendered_steps(self, area):
        frames = set()
        for _ in range(11):
            frames.add(pg.image.tobytes(self.screen.subsurface(area), "RGB"))
            self.app.advance(.025)
            self.app.draw()
        return len(frames)

    def test_home_selection_and_real_guide_demos_do_not_write_to_progress(self):
        app = self.app
        app.launch()
        app.draw()
        self.menu_key(pg.K_RIGHT)
        self.assertGreater(self.rendered_steps((141, 614, 987, 9)), 3)
        self.click(967, 572)
        self.assertEqual(app.view, "characters")
        self.click(579, 187)
        self.assertGreater(self.rendered_steps((500, 151, 118, 64)), 3)
        for i in range(1, len(WORLD_GUIDES)):
            self.menu_key(pg.K_RIGHT)
            self.menu_key(pg.K_SPACE)
            self.menu_key(pg.K_SPACE, repeat=True)
            self.assertEqual(app.guide_index, i)
        self.assertTrue(all(app.guide_inputs))
        self.menu_key(pg.K_ESCAPE)
        self.menu_key(pg.K_RETURN, repeat=True)
        self.menu_key(pg.K_RETURN, mod=pg.KMOD_CTRL)
        self.assertEqual((app.view, app.home_index), ("home", 2))
        self.assertIsNone(app.campaign)
        self.assertEqual({f.name for f in self.path.iterdir()}, {".launched"})

    def test_settings_from_home_support_keyboard_and_static_feedback(self):
        app = self.app
        app.launch()
        app.draw()
        self.menu_key(pg.K_F10)
        self.assertTrue(app.settings_open)
        self.assertGreater(self.rendered_steps((770, 170, 15, 77)), 2)
        self.menu_key(pg.K_DOWN)
        self.menu_key(pg.K_SPACE)
        self.assertFalse(app.settings["confirm_entry"])
        self.assertGreater(self.rendered_steps((1142, 261, 81, 30)), 2)
        self.menu_key(pg.K_RETURN, repeat=True)
        self.menu_key(pg.K_TAB, mod=pg.KMOD_SHIFT)
        self.menu_key(pg.K_SPACE)
        self.assertTrue(app.canvas.reduced_motion)
        self.assertEqual(self.rendered_steps((761, 102, 500, 340)), 1)
        self.menu_key(pg.K_F10)
        self.menu_key(pg.K_RIGHT)
        self.assertEqual((app.view, app.home_index, app.settings_open), ("home", 1, False))
        self.assertEqual(self.rendered_steps((141, 614, 987, 9)), 1)
        restored = self.workbench()
        self.assertTrue(restored.canvas.reduced_motion)
        self.assertFalse(restored.settings["confirm_entry"])

    def test_held_keys_do_not_leave_map_or_advance_into_a_level(self):
        self.app.launch()
        self.click(312, 575)
        g = self.app.campaign
        self.menu_key(pg.K_RETURN, mod=pg.KMOD_CTRL)
        self.menu_key(pg.K_RETURN, repeat=True)
        self.assertIsNone(g.entry)
        self.menu_key(pg.K_RETURN)
        self.assertIsNotNone(g.entry)
        self.menu_key(pg.K_F10)
        self.assertFalse(self.app.settings_open)
        self.menu_key(pg.K_ESCAPE)
        self.menu_key(pg.K_ESCAPE, repeat=True)
        self.assertEqual((self.app.view, g.mode, g.entry), ("island", "map", None))

    def test_home_logic_link_restores_a_low_output_without_opening_a_battery_project(self):
        self.app.launch()
        self.logic_key(repeat=True)
        self.logic_key(pg.KMOD_CTRL)
        self.assertEqual(self.app.view, "home")
        self.click(*sandbox_link.HOME.center)
        s = self.app.campaign.sandbox
        self.assertEqual(s.back_label, "< Home")
        self.click(610, 34)
        self.click(810, 598)
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_1, mod=0))
        self.assertEqual(s.live.levels["O1"], 0)
        self.assertFalse(self.app.pending_quit_saves())
        original, saved = s.snapshot(), s.path.read_bytes()
        self.click(65, 36)
        self.assertEqual(self.app.view, "home")
        self.logic_key()
        self.assertIs(s, self.app.campaign.sandbox)
        self.click(65, 36)
        self.app = self.workbench()
        self.app.launch()
        self.assertEqual(self.app.campaign.mode, "map")
        self.click(*sandbox_link.MAP.center)
        restored = self.app.campaign.sandbox
        self.assertEqual(restored.back_label, "< Map")
        self.assertEqual(restored.snapshot(), original)
        self.assertEqual(restored.live.levels["O1"], 0)
        self.assertFalse(restored.circuit.disabled)
        self.click(65, 36)
        self.assertEqual(self.app.campaign.mode, "map")
        self.assertFalse(self.app.save_path.exists())
        self.assertEqual(restored.path.read_bytes(), saved)

    def test_logic_shortcut_preserves_all_map_selections_and_leaves_the_preview_alone(self):
        self.app.play_island()
        g = self.app.campaign
        for world in range(len(WORLDS)):
            g.visit(world)
            state = g.world, g.focus, g.bay.focus, g.map_view.offset
            self.logic_key(pg.KMOD_SHIFT)
            self.assertEqual(g.mode, "map")
            self.logic_key()
            self.assertEqual(g.mode, "sandbox")
            self.click(65, 36)
            self.assertEqual((g.world, g.focus, g.bay.focus, g.map_view.offset), state)
        g.visit(0)
        g.request_entry(0)
        self.logic_key()
        self.assertTrue(g.entry)
        self.assertEqual(g.mode, "map")

    def test_logic_key_leaves_search_paste_and_unfinished_battery_edits_alone(self):
        self.app.open_sandbox()
        self.app.try_xor()
        before = self.app.design()
        self.app.draw()
        self.app.manager.set_focus_set(self.app.search)
        self.logic_key()
        self.assertEqual(self.app.view, "editor")
        self.app.manager.set_focus_set(None)
        with patch.object(self.app.edits, "paste") as paste:
            self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_v, mod=pg.KMOD_CTRL))
            paste.assert_called_once()
        self.logic_key()
        self.assertEqual(self.app.campaign.sandbox.back_label, "< Sandbox")
        self.assertEqual([name for name, _ in self.app.pending_quit_saves()], ["battery board"])
        self.click(65, 36)
        self.assertEqual((self.app.view, self.app.design()), ("editor", before))

    def test_first_launch_and_returning_player(self):
        """Visit Home on the first boot and resume the map on subsequent boots."""
        self.app.launch()
        self.assertEqual(self.app.view, "home")
        second = self.workbench()
        second.launch()
        self.assertEqual((second.view, second.campaign.mode), ("island", "map"))

    def test_home_keyboard_focus_and_return_from_gallery(self):
        """The first Enter opens Campaign, with the other two modes reachable either way."""
        def key(code, mod=0):
            self.app.event(pg.event.Event(pg.KEYDOWN, key=code, mod=mod))

        self.app.launch()
        self.assertEqual(self.app.home_index, 0)
        key(pg.K_TAB, pg.KMOD_SHIFT)
        self.app.draw()
        key(pg.K_KP_ENTER)
        self.assertEqual(self.app.view, "characters")
        key(pg.K_ESCAPE)
        self.assertEqual((self.app.view, self.app.home_index), ("home", 2))
        key(pg.K_LEFT)
        self.assertEqual(self.app.home_index, 1)
        key(pg.K_RIGHT)
        key(pg.K_TAB)
        key(pg.K_RETURN)
        self.assertEqual((self.app.view, self.app.campaign.focus), ("island", 0))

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

    def test_front_keys_change_mode_open_settings_and_keep_the_selected_column(self):
        app = self.app
        app.launch()
        self.click(*HOME_KEYS[pg.K_F10].center)
        self.assertTrue(app.settings_open)
        self.menu_key(pg.K_ESCAPE)
        self.click(*HOME_KEYS[pg.K_RIGHT].center)
        self.assertEqual(app.home_index, 1)
        self.menu_key(pg.K_TAB)
        self.click(*HOME_KEYS[pg.K_RETURN].center)
        self.assertEqual(app.view, "characters")
        for key, expected in ((pg.K_RIGHT, 1), (pg.K_DOWN, 3), (pg.K_DOWN, 4), (pg.K_DOWN, 4),
                              (pg.K_UP, 3), (pg.K_UP, 1), (pg.K_UP, 1), (pg.K_LEFT, 0)):
            self.click(*GUIDE_KEYS[key].center)
            self.assertEqual(app.guide_index, expected)
        self.menu_key(pg.K_TAB, repeat=True)
        self.menu_key(pg.K_RIGHT, mod=pg.KMOD_CTRL)
        self.assertEqual(app.guide_index, 0)
        self.click(*GUIDE_KEYS[pg.K_SPACE].center)
        self.assertEqual(app.guide_inputs, [True, False, False, False, False])
        self.menu_key(pg.K_ESCAPE)
        self.click(*HOME_KEYS[pg.K_LEFT].center)
        self.assertEqual((app.view, app.home_index), ("home", 1))
        self.assertEqual({f.name for f in self.path.iterdir()}, {".launched"})

    def test_double_clicking_characters_does_not_launch_the_rocket(self):
        for still in (True, False):
            self.app = self.workbench()
            self.app.canvas.reduced_motion = still
            pos = HOME_CARDS[2].center
            self.assertTrue(GUIDE_CARDS[4].collidepoint(pos))
            self.click(*pos)
            self.app.advance(.08)
            self.click(*pos)
            self.assertFalse(any(self.app.guide_inputs))
            self.app.advance(.19)
            self.click(*pos)
            self.assertTrue(self.app.guide_inputs[4])
            self.click(*pos)
            self.assertFalse(any(self.app.guide_inputs))

    def test_guide_meter_sweeps_in_place_and_settles_on_the_same_value(self):
        images = []
        for still in (True, False):
            self.app = self.workbench()
            self.app.canvas.reduced_motion = still
            self.app.show_characters()
            rect = GUIDE_CARDS[3]
            face = pg.Rect(rect.right - 106, rect.top + 23, 49, 21)
            self.click(*rect.center)
            self.app.draw()
            states = self.rendered_steps(face)
            if still:
                self.assertEqual(states, 1)
            else:
                self.assertGreater(states, 3)
            images.append(pg.image.tobytes(self.screen.subsurface(face), "RGB"))
        self.assertEqual(*images)

    def test_three_destinations_logic_shortcut_and_world_guides(self):
        """Keep the three main modes and provide a direct route to the logic board."""
        c = self.app.canvas
        self.app.draw()
        self.assertEqual([r for r, _ in c.targets[:len(HOME_KEYS)]], list(HOME_KEYS.values()))
        self.assertEqual(
            [action.__name__ for _, action in c.targets[len(HOME_KEYS):]],
            ["play_island", "open_sandbox", "show_characters", "open_logic_board", "open_watch", "toggle_settings"],
        )
        self.click(968, 580)
        self.assertEqual(self.app.view, "characters")
        with patch.object(c, "text", wraps=c.text) as texts:
            self.app.draw()
        rendered = [call.args[0] for call in texts.call_args_list]
        self.assertEqual(
            WORLD_GUIDES, ("Tralalero Tralala", "Strawberry Elephant", "Ballerina Coppachina", "Triple T", "Six Seven")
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

    def test_sandbox_returns_to_its_source_with_the_map_selection_intact(self):
        self.app.settings["entry_animation"] = False
        self.click(310, 584)
        g = self.app.campaign
        g.bay.best = {1: 3}
        g.visit(3, stop=2)
        self.click(1013, 34)
        self.app.try_xor()
        design = self.app.design()
        with patch.object(self.app.dialogs, "confirm") as ask:
            self.click(1200, 132)
            self.assertIn("to the map", ask.call_args.args[1])
            self.assertEqual(self.app.view, "editor")
            self.assertEqual(self.app.design(), design)
            ask.call_args.args[2]()
        self.assertEqual((self.app.view, g.world, g.bay.focus), ("island", 3, 2))
        self.click(1013, 34)
        self.assertFalse(self.app.board)
        self.app.try_xor()
        self.click(494, 133)
        self.click(1200, 132)
        self.assertEqual((self.app.view, g.world, g.bay.focus), ("island", 3, 2))
        self.click(1195, 32)
        self.assertEqual(self.app.view, "home")
        self.assertIn("Meter Bay   •   Level 2", destinations(self.app)[0][1])
        self.assertIn("saved battery board", destinations(self.app)[1][1])
        self.click(640, 584)
        self.assertEqual(self.app.design(), design)
        self.click(1200, 132)
        self.assertEqual(self.app.view, "home")

    def test_scene_transition_reveals_the_destination_and_honors_reduced_motion(self):
        """Keep the outgoing pixels ahead of the wave and finish on the actual new screen."""
        app = self.app
        wipe = SceneTransition()
        wipe.draw(app, 0)
        self.assertIsNone(wipe.outgoing)
        old = self.screen.copy()

        app.open_sandbox()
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

    def test_gallery_wave_shows_the_actual_destination_in_both_directions(self):
        app = self.app
        wipe = app.transition = SceneTransition()
        wipe.draw(app, 0)

        def uses_destination(area):
            wipe.draw(app, .043)
            self.assertIsNone(wipe.area)
            self.assertEqual(wipe.outgoing.get_alpha(), 64)
            actual = pg.image.tobytes(self.screen.subsurface(area), "RGB")
            app.draw()
            expected = self.screen.subsurface(area).copy()
            tint = pg.Surface(area.size, depth=32)
            tint.fill("#102a40")
            tint.set_alpha(64)
            expected.blit(tint, (0, 0))
            self.assertEqual(actual, pg.image.tobytes(expected, "RGB"))

        def press(point):
            for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
                app.event(pg.event.Event(kind, pos=point, button=1))

        self.click(*HOME_CARDS[2].center)
        self.assertEqual(app.view, "characters")
        uses_destination(HOME_CARDS[2].inflate(-24, -16))
        x, y = HOME_CARDS[2].center
        press((x + 28, y))
        self.assertTrue(app.guide_inputs[4])
        wipe.draw(app, DURATION)
        press((157, 92))
        self.assertEqual(app.view, "home")
        uses_destination(HOME_CARDS[0].inflate(-30, -20))
        press(HOME_CARDS[0].center)
        self.assertEqual((app.view, app.campaign.mode), ("island", "map"))

    def test_home_and_campaign_waves_show_the_playable_destination_on_the_first_frame(self):
        tutorial = pg.Rect(970, 620, 287, 48)

        def press(point):
            for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
                app.event(pg.event.Event(kind, pos=point, button=1))

        def check_first_frame(area, reduced):
            wipe.draw(app, .022)
            actual = self.screen.subsurface(area).copy()
            first_frame = self.screen.copy()
            app.draw()
            expected = self.screen.subsurface(area).copy()
            if reduced:
                self.assertIsNone(wipe.outgoing)
            else:
                self.assertEqual(wipe.outgoing.get_alpha(), 64)
                tint = pg.Surface(area.size, depth=32)
                tint.fill("#102a40")
                tint.set_alpha(64)
                expected.blit(tint, (0, 0))
            self.assertEqual(pg.image.tobytes(actual, "RGB"), pg.image.tobytes(expected, "RGB"))
            self.screen.blit(first_frame, (0, 0))

        for reduced in (False, True):
            with self.subTest(reduced=reduced):
                app = self.workbench()
                app.settings.update(confirm_entry=True, reduced_motion=reduced)
                app.canvas.reduced_motion = reduced
                wipe = app.transition = SceneTransition()
                wipe.draw(app, 0)
                press(HOME_CARDS[0].center)
                check_first_frame(tutorial, reduced)
                press(tutorial.center)
                game = app.campaign
                self.assertTrue(game.entry)
                self.assertEqual(game.focus, 0)

                app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))
                wipe.draw(app, DURATION)
                self.assertIsNone(game.entry)
                press((1196, 34))
                check_first_frame(HOME_CARDS[1], reduced)
                press(HOME_CARDS[1].center)
                self.assertEqual(app.view, "editor")
                self.assertFalse(app.board or game.best or game.drafts.boards)

    def test_repeated_map_home_click_keeps_settings_closed_and_the_wave_running(self):
        overlap = (1218, 34)
        for reduced in (False, True):
            with self.subTest(reduced=reduced):
                app = self.app = self.workbench()
                app.settings["reduced_motion"] = app.canvas.reduced_motion = reduced
                wipe = app.transition = SceneTransition()

                def press(point):
                    for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
                        app.event(pg.event.Event(kind, pos=point, button=1))

                def exit_map():
                    press(HOME_CARDS[0].center)
                    wipe.draw(app, DURATION)
                    self.assertEqual((app.view, app.campaign.mode), ("island", "map"))
                    press(overlap)
                    self.assertEqual(app.view, "home")

                wipe.draw(app, 0)
                exit_map()
                press(overlap)  # A repeat can arrive before the launcher has painted.
                wipe.draw(app, .018)
                outgoing = wipe.outgoing
                self.assertEqual(outgoing is None, reduced)
                press(overlap)
                self.assertFalse(app.settings_open)
                self.assertIs(wipe.outgoing, outgoing)
                press(GEAR.center)
                self.assertTrue(app.settings_open)
                self.assertIsNone(wipe.outgoing)

                self.menu_key(pg.K_ESCAPE)
                exit_map()
                wipe.draw(app, .018)
                self.menu_key(pg.K_F10)
                self.assertTrue(app.settings_open)
                self.assertIsNone(wipe.outgoing)

    def test_leaving_an_edited_sandbox_wipes_after_confirmation(self):
        """Keep the editor through a failed save or cancel, then reveal the destination."""
        for from_map in (False, True):
            for reduced in (False, True):
                with self.subTest(from_map=from_map, reduced=reduced):
                    app = self.app = Workbench(self.screen, self.catalog, self.path / f"{from_map}-{reduced}")
                    if from_map:
                        app.play_island()
                    app.open_sandbox()
                    app.try_xor()
                    original = app.design()
                    app.canvas.reduced_motion = reduced
                    wipe = app.transition = SceneTransition()
                    wipe.draw(app, 0)
                    self.click(1200, 132)
                    wipe.draw(app, .4)
                    form = app.dialogs.panel
                    self.assertIsNone(wipe.outgoing)
                    with patch("battery_quest.workbench.game.save_board", side_effect=PermissionError):
                        self.click(*form.primary.rect.center)
                    wipe.draw(app, .1)
                    self.assertIs(app.dialogs.panel, form)
                    self.assertEqual(form.primary.text, "Retry save")
                    self.assertEqual(app.design(), original)
                    self.assertFalse(app.save_path.exists())
                    self.assertIsNone(wipe.outgoing)
                    self.menu_key(pg.K_ESCAPE)
                    wipe.draw(app, .1)
                    self.assertEqual(app.view, "editor")
                    self.assertIsNone(wipe.outgoing)
                    self.assertEqual(app.design(), original)
                    self.click(1200, 132)
                    wipe.draw(app, .4)
                    form = app.dialogs.panel
                    action = form.primary if from_map else next(b for b in form.actions if b.role == "danger")
                    self.click(*action.rect.center)
                    wipe.draw(app, .12)
                    self.assertEqual(app.view, "island" if from_map else "home")
                    self.assertEqual(app.save_path.exists(), from_map)
                    self.assertEqual(wipe.outgoing is None, reduced)
                    outgoing = wipe.outgoing
                    self.click(*action.rect.center)
                    self.assertIs(wipe.outgoing, outgoing)
                    self.assertEqual(app.view, "island" if from_map else "home")
                    sandbox = (1017, 34) if from_map else HOME_CARDS[1].center
                    self.click(*sandbox)
                    self.assertIsNone(wipe.outgoing)
                    self.assertEqual(app.view, "editor")

    def test_new_input_finishes_a_scene_transition(self):
        """Keep the wipe during a modifier press and respond to a new click."""
        app = self.app
        wipe = app.transition = SceneTransition()
        wipe.draw(app, 0)
        app.show_characters()
        wipe.draw(app, DURATION / 2)
        self.assertIsNotNone(wipe.outgoing)

        outgoing = wipe.outgoing
        for key in (pg.K_LSHIFT, pg.K_RCTRL, pg.K_LALT, pg.K_RGUI):
            with self.subTest(key=key):
                app.event(pg.event.Event(pg.KEYDOWN, key=key))
                self.assertIs(wipe.outgoing, outgoing)
        click = pg.event.Event(pg.MOUSEBUTTONDOWN, pos=(135, 90), button=1)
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
