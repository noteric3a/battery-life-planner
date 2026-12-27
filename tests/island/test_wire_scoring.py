"""Keep ordinary wire strokes distinct from unrelated sockets and earlier tips."""

from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import pygame as pg

from battery_quest.common.wiring import strip
from battery_quest.island import island_board as board
from battery_quest.island.campaign import Campaign
from battery_quest.island.island_wire_layout import WireLayout, WireTraffic
from tests.island.test_island import build
from tests.island.test_lagoon_levels import ALTERNATES


class WireScoring(unittest.TestCase):
    def test_crew_vote_output_lead_avoids_unrelated_tips_and_keeps_earlier_paths(self):
        with TemporaryDirectory() as folder, patch("pygame.key.get_mods", return_value=0):
            game = Campaign(SimpleNamespace(targets=[]), Path(folder), None)
            game.begin(37)
            game.place_all()
            wires = build(game.pins, ALTERNATES[37], alternate=True)
            names = {strip(point): pin for pin, point in game.pins.items()}
            index = next(i for i, wire in enumerate(wires) if {names[strip(h)] for h in wire} == {"H", "R2"})
            wire = wires[index]
            earlier = board.wire_paths(game.level.modules, game.slots, 0, wires[:index])
            routes = board.wire_paths(game.level.modules, game.slots, 0, wires)
            self.assertEqual({w: routes[w] for w in earlier}, earlier)
            route = routes[wire]
            self.assertEqual((route[0], route[-1]), tuple(map(board.point, wire)))
            layout = board.wire_layout(game.level.modules, game.slots, 0)
            self.assertEqual(route, board.next_wire_path(wire, 0, layout, tuple(earlier.items())))
            tips = {board.point(h) for w in earlier for h in w if names[strip(h)] in ("A", "B")}
            self.assertEqual(len(tips), 2)
            for a, b in pairwise(route):
                for tip in tips:
                    self.assertFalse(pg.Rect(tip, (1, 1)).clipline(a, b), tip)

    def test_same_socket_can_join_and_new_tips_update_traffic(self):
        traffic = WireTraffic()
        start, tip = (25, 30), (40, 30)
        join = traffic.cost(start, tip, (start, tip))
        traffic.add((tip, (40, 50)))
        self.assertEqual(traffic.cost(start, tip, (start, tip)), join)
        self.assertGreater(traffic.cost(start, tip, (start, (55, 30))), join)
        self.assertGreater(traffic.cost((25, 40), (55, 40), ((25, 40), (55, 40))), join)

    def test_turning_two_pixels_short_still_covers_the_plug(self):
        traffic = WireTraffic()
        traffic.add(((606, 214), (615, 214), (615, 281)))
        # The elbow avoids the center but still catches clicks on the socket.
        start, corner, end = (550, 214), (604, 214), (604, 268)
        for a, b in pairwise((start, corner, end)):
            self.assertTrue(board.near_segment((606, 214), a, b))
            self.assertGreater(traffic.cost(a, b, (start, end)), traffic.cost(a, b))

    def test_a_long_row_of_open_sockets_uses_the_gap_but_near_sockets_can_join_directly(self):
        contacts = tuple((x, y) for x in range(50, 151, 20) for y in (64, 80, 96))
        layout = WireLayout(pg.Rect(0, 0, 240, 180), (), contacts=contacts)
        start, near, far = (50, 80), (70, 80), (150, 80)
        self.assertEqual(layout.route(start, near, WireTraffic()), (start, near))
        path = layout.route(start, far, WireTraffic())
        self.assertEqual((path[0], path[-1]), (start, far))
        self.assertTrue(all(not pg.Rect(point, (1, 1)).clipline(a, b)
                            for point in contacts if point[1] == 80 and point not in (start, far)
                            for a, b in pairwise(path)))
