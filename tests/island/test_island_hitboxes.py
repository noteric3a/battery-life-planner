"""Visible parts, exposed contacts and jumpers share the same breadboard."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from battery_quest.island.campaign import Campaign
from battery_quest.island.island_board import block, part_at, point, target_at, wire_at, wire_path
from battery_quest.sandbox.sandbox import Sandbox
from battery_quest.common.wiring import hole


class BoardHitTests(unittest.TestCase):
    """Resolve clicks where traces, component bodies and pins compete."""

    def setUp(self):
        """Isolate saved boards and supply a minimal canvas for pointer tests."""
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.canvas = SimpleNamespace(targets=[])

    def test_visible_edges_can_be_swapped_and_removed_in_both_banks(self):
        """Target exposed part edges for replacement and deletion on either bank."""
        game = Sandbox(self.canvas, self.folder / "sandbox.json", None)
        for slot, key, replacement, offset in ((0, "red", "green", 17), (7, "and", "or", -17)):
            with self.subTest(key=key):
                game.add_part(key)
                game.relocate(slot)
                x, y = block(slot).center
                game.pointer = (x, y + offset)
                game.add_part(replacement)
                game.handle_board(game.pointer, 1)
                self.assertEqual(game.keys, [replacement])
                game.handle_board(game.pointer, 3)
                self.assertEqual(game.keys, [])

    def test_jumper_visible_beside_an_led_can_still_be_removed(self):
        """Remove an adjacent jumper without picking up the LED beside it."""
        game = Sandbox(self.canvas, self.folder / "sandbox.json", None)
        game.add_part("red")
        game.relocate(0)
        game.connect(hole(0, 0, 3))
        game.connect(hole(0, 0, 6))
        x, y = block(0).center
        exposed = x - 30, y + 17
        self.assertIsNone(part_at(game, exposed))
        self.assertIn(wire_at(game, exposed), game.wires)
        game.handle_board(exposed, 3)
        self.assertFalse(game.wires)
        self.assertEqual(game.keys, ["red"])

    def test_campaign_drags_from_the_edge_and_keeps_pins_available(self):
        """Drag a campaign part by its outline while keeping its terminals clickable."""
        game = Campaign(self.canvas, self.folder, None)
        game.begin(1)
        game.place_all()
        led = next(i for i, part in enumerate(game.level.modules) if part.led)
        x, y = block(game.slots[led]).center
        game.handle_board((x, y + 17), 1)
        self.assertEqual(game.moving, led)
        game.handle_board(block(6).center, 1)
        self.assertEqual(game.slots[led], 6)
        for pin in ("A", "K"):
            game.handle_board(point(game.pins[pin]), 1)
            self.assertEqual(game.start, game.pins[pin])
            game.reset_tools()

    @patch("pygame.key.get_mods", return_value=0)
    def test_stacked_badges_follow_and_remove_the_visible_wire(self, _mods):
        """Navigate and delete the visible lead when destination badges overlap."""
        game = Sandbox(self.canvas, self.folder / "sandbox.json", None)
        common = hole(0, 3, 0)
        for page in (1, 2):
            game.set_page(page)
            game.connect(common)
            game.connect(hole(page, 20, 1))
        first, second = game.wires
        badge = wire_path(first, 0)[-1]
        self.assertEqual(badge, wire_path(second, 0)[-1])
        game.set_page(1)
        other_end = wire_path(first, 1)[-1]
        game.handle_board(other_end, 1)
        self.assertEqual((game.page, game.selected), (0, first))
        self.assertEqual(target_at(game, badge), (None, first))
        game.handle_board(badge, 1)
        self.assertEqual((game.page, game.selected), (1, first))
        game.handle_board(other_end, 1)
        game.handle_board(badge, 3)
        self.assertEqual(list(game.wires), [second])

    def test_marked_jumper_takes_precedence_over_a_selected_badge(self):
        """Give a fault marker priority over a selected lead during removal."""
        game = Campaign(self.canvas, self.folder, None)
        game.begin(1)
        common = hole(0, 3, 0)
        for page in (1, 2):
            game.set_page(page)
            game.connect(common)
            game.connect(hole(page, 20, 1))
        first, second = game.wires
        game.selected = second
        game.alert = True
        game.indicate(common, "Remove this wire.", wire=first)
        badge = wire_path(first, 0)[-1]
        self.assertEqual(wire_at(game, badge), first)
        game.handle_board(badge, 3)
        self.assertEqual(list(game.wires), [second])
