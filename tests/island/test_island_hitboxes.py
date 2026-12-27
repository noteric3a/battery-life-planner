"""Visible parts, exposed contacts and jumpers share the same breadboard."""

import tempfile
import unittest
from itertools import pairwise
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pygame as pg

from battery_quest.common.wiring import LOWER_MINUS, TOP_MINUS, TOP_PLUS, hole
from battery_quest.island import island_board as board
from battery_quest.island.campaign import Campaign
from battery_quest.island.island_board import block, footprint, part_at, paths, point, target_at, wire_at, wire_path, wire_paths
from battery_quest.sandbox.sandbox import Sandbox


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
        wire = next(iter(game.wires))
        path = paths(game)[wire]
        a, b = path[len(path) // 2 - 1 : len(path) // 2 + 1]
        exposed = ((a[0] + b[0]) // 2, (a[1] + b[1]) // 2)
        self.assertIsNone(part_at(game, exposed))
        self.assertIn(wire_at(game, exposed), game.wires)
        game.handle_board(exposed, 3)
        self.assertFalse(game.wires)
        self.assertEqual(game.keys, ["red"])

    @patch("pygame.key.get_mods", return_value=0)
    def test_jumper_detours_around_chip_and_follows_part_moves(self, _mods):
        """Keep both ends and the click target when the drawing changes around a part."""
        game = Sandbox(self.canvas, self.folder / "sandbox.json", None)
        gate_slot = (0, 23, 3)
        for kind, slot in (("or", gate_slot), ("red", (0, 21, 6))):
            game.add_part(kind)
            game.relocate(slot)
        game.connect(hole(0, 22, 7))
        game.connect(hole(0, 28, TOP_MINUS))
        wire = next(iter(game.wires))
        stock = game.wires.copy()
        clearances = footprint(game.level.modules[0], gate_slot)

        def hits_chip(route):
            return any(rect.clipline(a, b) for rect in clearances for a, b in pairwise(route))

        self.assertTrue(hits_chip(tuple(map(point, wire))))
        route = paths(game)[wire]
        self.assertFalse(hits_chip(route))
        self.assertEqual((route[0], route[-1]), tuple(map(point, wire)))
        a, b = max(pairwise(route), key=lambda edge: sum(abs(a - b) for a, b in zip(*edge)))
        exposed = ((a[0] + b[0]) // 2, (a[1] + b[1]) // 2)
        game.handle_board(exposed, 1)
        self.assertEqual(game.selected, wire)

        game.pick_part(0)
        game.relocate((0, 26, 3))
        self.assertNotEqual(paths(game)[wire], route)
        self.assertEqual(game.wires, stock)
        game.history()
        self.assertEqual(paths(game)[wire], route)
        game.handle_board(exposed, 3)
        self.assertFalse(game.wires)
        self.assertEqual(game.keys, ["or", "red"])

    def test_new_jumpers_leave_existing_routes_in_separate_lanes(self):
        """Avoid overlapping leads, using right-angle bends between the holes."""
        first = hole(0, 4, 1), hole(0, 14, 1)
        second = hole(0, 5, 1), hole(0, 16, 1)
        before = wire_paths((), (), 0, (first,))
        after = wire_paths((), (), 0, (first, second))
        self.assertEqual(after[first], before[first])
        for wire, route in after.items():
            self.assertEqual((route[0], route[-1]), tuple(map(point, wire)))
            self.assertTrue(all(a[0] == b[0] or a[1] == b[1] for a, b in pairwise(route)))
        self.assertGreaterEqual(abs(after[first][1][1] - after[second][1][1]), 10)

    @patch("pygame.key.get_mods", return_value=0)
    def test_cross_board_badge_moves_away_from_a_pin(self, _mods):
        """Keep the number visible and navigation on the same wire after routing."""
        game = Sandbox(self.canvas, self.folder / "sandbox.json", None)
        game.add_part("or")
        game.relocate((0, 23, 3))
        game.connect(hole(0, 20, 4))
        game.set_page(1)
        game.connect(hole(1, 8, 2))
        wire = next(iter(game.wires))
        game.set_page(0)

        badge = paths(game)[wire][-1]
        self.assertNotEqual(badge, wire_path(wire, 0)[-1])
        self.assertEqual(target_at(game, badge), (None, wire))
        game.handle_board(badge, 1)
        self.assertEqual((game.page, game.selected), (1, wire))
        self.assertEqual(list(game.wires), [wire])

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

    def test_open_board_numbers_leave_the_socket_grid_and_row_letters_clear(self):
        disk = pg.mask.from_surface(board.wire_badge_face())
        socket = pg.mask.Mask((8, 8), True)
        for h in board.CONTACTS:
            if h[3] not in range(10):
                continue
            route = wire_path((h, hole(1, 10, 0)), 0)
            x, y = route[-1]
            if h[2] in (0, 29):
                self.assertLess(abs(x - board.BOARD.centerx), abs(route[0][0] - board.BOARD.centerx))
            for (u, v), _, _ in board.dots():
                self.assertIsNone(disk.overlap(socket, (u - x + 8, v - y + 8)), (h, route, (u, v)))

    @patch("pygame.key.get_mods", return_value=0)
    def test_five_adjacent_supply_jumpers_each_keep_their_own_destination(self, _mods):
        game = Campaign(self.canvas, self.folder, None)
        game.begin(1)
        for row, first in ((TOP_PLUS, 0), (LOWER_MINUS, 24)):
            for i, page in enumerate((1, 2, 1, 1, 2)):
                game.set_page(page)
                game.connect(hole(0, first + i, row))
                game.connect(hole(page, 2 * i, 0 if row == TOP_PLUS else 9))
        game.set_page(0)
        routes = paths(game)
        self.assertEqual(len(routes), 10)
        for wire, route in routes.items():
            x, y = route[-1]
            for dx in (-10, 0, 10):
                self.assertEqual(target_at(game, (x + dx, y)), (None, wire))
            game.handle_board((x, y), 1)
            self.assertEqual((game.page, game.selected), (wire[1][1], wire))
            game.set_page(0)
        self.assertEqual(paths(game), routes)

    @patch("pygame.key.get_mods", return_value=0)
    def test_follow_supply_badges_without_hiding_the_other_rail(self, _mods):
        """A second board link used to start a new wire from the round supply lead."""
        game = Campaign(self.canvas, self.folder, None)
        game.begin(7)
        plus = hole(0, 0, TOP_PLUS)
        minus = hole(0, 0, TOP_MINUS)
        for page in (1, 2, 3):
            game.set_page(page)
            game.connect(plus)
            game.connect(hole(page, 7, TOP_PLUS))
        game.set_page(0)
        for wire, path in paths(game).items():
            x, y = path[-1]
            self.assertLess(y, point(plus)[1])
            for pos in ((x, y), (x, y + 6), (x - 6, y)):
                self.assertEqual(target_at(game, pos), (None, wire))
            game.handle_board((x, y), 1)
            self.assertEqual((game.page, game.selected, game.start), (wire[1][1], wire, None))
            game.set_page(0)
        for h in (plus, minus):
            self.assertEqual(target_at(game, point(h)), (h, None))
            self.assertEqual(target_at(game, (34, point(h)[1])), (h, None))

    @patch("pygame.key.get_mods", return_value=0)
    def test_badge_stays_clickable_above_a_later_wire_on_the_bottom_rail(self, _mods):
        """A visible number wins over the longer lead behind its top edge."""
        game = Sandbox(self.canvas, self.folder / "sandbox.json", None)
        for page in (1, 2, 3):
            game.set_page(page)
            game.connect(hole(0, 0, LOWER_MINUS))
            game.connect(hole(page, 7, LOWER_MINUS))
        game.set_page(0)
        for wire, path in paths(game).items():
            x, y = path[-1]
            self.assertEqual(target_at(game, (x, y - 5)), (None, wire))

    @patch("pygame.key.get_mods", return_value=0)
    def test_shared_socket_badges_follow_and_remove_the_selected_wire(self, _mods):
        """Give two leads from one socket separate badges and remove the selected one."""
        game = Sandbox(self.canvas, self.folder / "sandbox.json", None)
        common = hole(0, 3, 0)
        for page in (1, 2):
            game.set_page(page)
            game.connect(common)
            game.connect(hole(page, 20, 1))
        first, second = game.wires
        badge = wire_path(first, 0)[-1]
        game.set_page(0)
        self.assertNotEqual(paths(game)[first][-1], paths(game)[second][-1])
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
