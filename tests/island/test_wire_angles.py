"""A compact bend must be as usable as the original square turn."""

import unittest

from battery_quest.common.wiring import TOP_MINUS, hole
from battery_quest.island.island_wire_layout import WireLayout, WireTraffic, lane_path
from battery_quest.island.wire_tidy import route_cost
from tests.island.test_board_workspace import BoardWindowFixture, board, pg
from tests.island.test_island import build
from tests.island.test_lagoon_levels import ALTERNATES


class WireAngles(unittest.TestCase):
    area = pg.Rect(0, 0, 180, 180)
    square = ((25, 40), (90, 40), (90, 120))
    bevel = ((25, 40), (78, 40), (90, 52), (90, 120))

    def test_both_directions_shorten_without_moving_tips_or_charging_extra_turns(self):
        layout = WireLayout(self.area, ())
        wire = hole(0, 1, 1), hole(0, 4, 5)
        for step in (1, -1):
            square = self.square[::step]
            cut = layout.bevel(square, WireTraffic())
            self.assertEqual(cut, self.bevel[::step])
            self.assertEqual(lane_path(cut), square)
            before = route_cost({wire: square})
            after = route_cost({wire: cut})
            self.assertLess(after[0], before[0])
            self.assertEqual(after[1:], before[1:])

    def test_never_cut_across_a_terminal_part_badge_or_earlier_diagonal(self):
        for layout in (WireLayout(self.area, (), contacts=((84, 46),)),
                       WireLayout(self.area, (pg.Rect(82, 46, 3, 3),))):
            self.assertEqual(layout.bevel(self.square, WireTraffic()), self.square)
        layout = WireLayout(self.area, ())
        for previous, remote in ((self.bevel, False), (((84, 90), (84, 46)), True)):
            traffic = WireTraffic()
            traffic.add(previous, badge=remote)
            self.assertEqual(layout.bevel(self.square, traffic), self.square)

    def test_bridge_follows_visible_cut_and_ignores_tips_and_removed_elbow(self):
        cross = ((84, 20), (84, 65))
        self.assertEqual(board.wire_crossings((cross, self.bevel))[1], ((2, 84, 46),))
        self.assertEqual(board.wire_crossings((self.bevel, cross))[1], ((1, 84, 46),))
        self.assertEqual(board.wire_crossings((self.bevel, ((75, 55), (95, 35))))[1], ((3, 84, 46),))
        joint = ((78, 20), (78, 65))
        self.assertEqual(board.wire_crossings((joint, self.bevel))[1], ((2, 78, 40),))
        for lower in (((84, 20), (84, 43)), ((25, 20), (25, 65)), ((25, 40), (25, 75))):
            self.assertFalse(board.wire_crossings((lower, self.bevel))[1])

    def test_neighboring_strokes_may_touch_but_keep_separate_centers(self):
        traffic = WireTraffic()
        traffic.add(((10, 55), (100, 55)))
        lanes = [((25, y), (85, y)) for y in (55, 61, 62, 65)]
        scores = [traffic.cost(*lane, lane) for lane in lanes]
        self.assertTrue(all(a > b for a, b in zip(scores, scores[1:])))
        self.assertGreater(traffic.cost(*lanes[1]), 0)
        self.assertEqual(traffic.cost(*lanes[2]), 0)

    def test_crossing_at_two_bends_in_either_direction_or_paint_order(self):
        # A 45° cut across the center gap crosses a square turn at (144,397).
        first = ((156, 431), (156, 409), (144, 397), (100, 397), (100, 356), (106, 356))
        second = ((231, 356), (231, 385), (219, 397), (144, 397), (144, 456), (131, 456))
        for a in (first, first[::-1]):
            for b in (second, second[::-1]):
                for routes in ((a, b), (b, a)):
                    (bridge,) = board.wire_crossings(routes)[1]
                    self.assertEqual(bridge[1:], (144, 397))
        # Turning north instead merely touches the other elbow.
        self.assertFalse(board.wire_crossings((first, second[:4] + ((144, 356),)))[1])


class PickWireAngles(BoardWindowFixture):
    def test_click_the_diagonal_away_from_both_original_legs(self):
        self.begin(1, wired=True)
        g = self.g
        wire = next(w for w in g.wires if w[0][3] == TOP_MINUS)
        path = board.paths(g)[wire]
        before = lane_path(path)
        point = (681, 241)
        self.assertFalse(any(board.near_segment(point, a, b) for a, b in zip(before, before[1:])))
        self.use(point)
        self.assertEqual(g.selected, wire)
        self.key(pg.K_ESCAPE)
        self.use(point, button=3)
        self.assertNotIn(wire, g.wires)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(board.paths(g)[wire], path)

    def test_both_touching_crew_vote_strokes_select_at_640(self):
        g = self.g
        self.app.settings["reduced_motion"] = g.c.reduced_motion = g.c.small_window = True
        self.begin(37)
        g.wires = dict.fromkeys(build(g.pins, ALTERNATES[37], alternate=True), "Auto")
        g.update()
        self.frame()
        for y, wire in ((522, (hole(0, 5, 9), hole(0, 20, 0))),
                        (515, (hole(0, 1, TOP_MINUS), hole(0, 18, 9)))):
            # Quantize the projected pointer through the half-size window.
            pos = tuple(2 * round(n / 2) for n in self.ui.project((489, y)))
            self.move(pos)
            self.assertEqual(board.target_at(g, g.pointer), (None, wire))
            self.click(pos)
            self.assertEqual(g.selected, wire)
            self.key(pg.K_ESCAPE)
