"""A part only moves when the player finishes the drag on the board."""

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from battery_quest.common.console import SIZE, font
from battery_quest.island import island_board as board
from battery_quest.planner.breadboard import load_catalog
from battery_quest.sandbox.sandbox_library import card
from battery_quest.workbench.game import Workbench


class IslandDragTests(unittest.TestCase):
    """Check accepted and canceled part moves through pointer gestures."""

    @classmethod
    def setUpClass(cls):
        """Initialize the display, fonts and component catalog used by drag tests."""
        pg.init()
        font.cache_clear()
        cls.surface = pg.display.set_mode(SIZE)
        cls.catalog = load_catalog()

    @classmethod
    def tearDownClass(cls):
        """Clear the font cache before closing Pygame."""
        font.cache_clear()
        pg.quit()

    def setUp(self):
        """Launch a campaign with fresh save files for each drag scenario."""
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.app = Workbench(self.surface, self.catalog, Path(temp.name))
        self.app.play_island()
        self.game = self.app.campaign

    def press(self, pos):
        """Refresh clickable targets and send a left-button press at the given point."""
        self.app.draw()
        self.app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=pos))

    def move(self, pos, held=True):
        """Move the pointer while simulating the specified left-button state."""
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(held, 0, 0)))

    def release(self, pos):
        """End the simulated drag at the supplied screen position."""
        self.app.event(pg.event.Event(pg.MOUSEBUTTONUP, button=1, pos=pos))

    def divider(self):
        """Prepare a sandbox voltage divider with probes for checking drag recovery."""
        self.game.open_sandbox()
        self.press((206, 132))
        self.release((206, 132))
        self.press((800, 109))
        self.release((800, 109))
        sandbox = self.game.sandbox
        self.assertEqual(sandbox.manual_reading, "2.50 V")
        return sandbox

    def test_swap_without_a_motion_event_uses_release_position_and_can_undo(self):
        """Swap on release alone and verify that Undo restores the divider measurement."""
        sandbox = self.divider()
        before = sandbox.snapshot()
        self.press(card("r680").center)
        self.release(board.block(2).center)
        self.assertEqual(sandbox.manual_reading, "1.63 V")
        self.press((52, 642))
        self.release((52, 642))
        self.assertEqual(sandbox.snapshot(), before)
        self.assertEqual(sandbox.manual_reading, "2.50 V")

    def test_passing_over_a_part_then_releasing_above_it_does_not_swap(self):
        """Release on free holes above a resistor to add a second part without swapping."""
        sandbox = self.divider()
        before = sandbox.snapshot()
        self.press(card("r680").center)
        self.move(board.block(2).center)
        self.release((board.block(2).centerx, 272))
        self.assertEqual(sandbox.keys, before["keys"] + ["r680"])
        self.assertEqual(sandbox.slots, before["slots"] + [(0, 12, 0)])
        self.assertEqual(sandbox.wires, before["wires"])
        self.press((52, 642))
        self.release((52, 642))
        self.assertEqual(sandbox.snapshot(), before)

    def test_lost_focus_cancels_campaign_drag_even_if_release_arrives_later(self):
        """Prevent a late mouse release from completing a drag canceled by focus loss."""
        self.game.begin(1)
        self.game.place_all()
        before = self.game.snapshot(), len(self.game.past)
        self.press(board.block(self.game.slots[0]).center)
        self.move(board.block(6).center)
        self.app.event(pg.event.Event(pg.WINDOWFOCUSLOST))
        self.release(board.block(6).center)
        self.assertEqual((self.game.snapshot(), len(self.game.past)), before)
        self.assertIsNone(self.game.moving)

    def test_preview_recovers_from_blocked_drop_and_warns_about_a_shared_strip(self):
        """The guide and preview must agree before a second placement click."""
        g = self.game
        g.begin(28)
        g.place_all()
        g.put_back(1)
        self.press(board.card(g, 1).center)
        self.release(board.card(g, 1).center)
        before = g.snapshot(), len(g.past)
        blocked = board.block(g.slots[0]).center
        self.move(blocked, held=False)
        self.assertIn("Blocked by Buttons", board.draw_placement(g, None)[0])
        self.press(blocked)
        self.release(blocked)
        self.assertTrue(g.alert and g.indication)
        self.move(board.block(4).center, held=False)
        self.assertFalse(g.alert or g.indication)
        label, _ = board.draw_placement(g, None)
        self.assertIn("X1 at D21", label)
        self.assertLess(label.index("X+"), label.index("X2"))
        self.assertEqual((g.snapshot(), len(g.past)), before)

        g.begin(1)
        self.press(board.card(g, 1).center)
        self.release(board.card(g, 1).center)
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_r, mod=0))
        self.move(board.block((0, 12, 0, 1)).center, held=False)
        self.assertIn("Both leads share", board.draw_placement(g, None)[0])
        self.move(board.block((0, 12, 2, 1)).center, held=False)
        self.assertIn("R2 at G13", board.draw_placement(g, None)[0])
        self.assertFalse(g.past)

    def test_shared_strip_preview_names_the_two_pins_that_will_connect(self):
        """Check the landing preview against the actual wiring after placement."""
        g = self.game
        g.begin(1)
        self.press(board.card(g, 0).center)
        self.release(board.card(g, 0).center)
        self.press(board.block(1).center)
        self.release(board.block(1).center)
        self.press(board.card(g, 1).center)
        self.release(board.card(g, 1).center)
        target = board.block((0, 10, 0)).center
        self.move(target, held=False)
        self.assertIn("R1 with K", board.draw_placement(g, None)[0])
        self.press(target)
        self.release(target)
        self.assertEqual(g.circuit.nodes["R1"], g.circuit.nodes["K"])
        self.assertFalse(g.wires)

    def test_interrupted_swap_restores_probes_and_keeps_autosave(self):
        """Cancel a swap without changing the original probes or persisted board."""
        sandbox = self.divider()
        before = sandbox.path.read_bytes(), sandbox.tips.copy()
        self.press(card("r680").center)
        self.move(board.block(2).center)
        self.app.event(pg.event.Event(pg.WINDOWFOCUSLOST))
        self.app.event(pg.event.Event(pg.WINDOWFOCUSGAINED))
        self.release(board.block(2).center)
        self.assertEqual((sandbox.path.read_bytes(), sandbox.tips), before)
        self.assertEqual(sandbox.manual_reading, "2.50 V")
        self.assertIsNone(sandbox.moving)

    def test_missing_release_cancels_physical_drag_but_not_click_to_place(self):
        """Recover a lost mouse release while preserving intentional click-to-place mode."""
        self.game.begin(1)
        source = board.card(self.game, 0).center
        target = board.block(1).center
        self.press(source)
        self.move(target)
        self.app.event(pg.event.Event(pg.WINDOWLEAVE))
        self.app.event(pg.event.Event(pg.WINDOWENTER))
        self.move(target, held=False)
        self.assertIsNone(self.game.moving)
        self.assertIsNone(self.game.slots[0])
        self.press(source)
        self.release(source)
        self.move(target, held=False)
        self.press(target)
        self.release(target)
        self.assertEqual(self.game.slots[0], 1)
