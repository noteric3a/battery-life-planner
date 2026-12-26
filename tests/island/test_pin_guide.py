"""Headroom for a guide over a crowded connection and its return from practice."""

from unittest.mock import patch

from battery_quest.island.island_art import GuideClearance
from battery_quest.island.island_hint import HintVisit
from tests.island.test_board_workspace import BoardWindowFixture, BUILDS, board, build, pg


class PinGuide(BoardWindowFixture):
    def test_guide_cannot_cover_a_wire_another_pin_or_the_target_ring(self):
        target = (360, 280)
        area = pg.Rect(90, 115, 650, 430)

        def place(parts, wires):
            visit = HintVisit(self.g.c, self.g.guide, "PWR", ["Check power"], target=target)
            visit.focus = target, GuideClearance(area, parts, 18, wires)
            return visit.pin_badge

        above = pg.Rect(90, 115, 650, 144)
        below = pg.Rect(90, 302, 650, 242)
        self.assertIsNone(place([above], (below,)))
        self.assertEqual(place([above], ())[1], 1)
        self.assertEqual(place([], (below,))[1], -1)
        # This wire misses the portrait but crosses the tip of its first candidate.
        crossing = pg.Rect(90, 246, 650, 6)
        box, direction = place([below], (crossing,))
        self.assertEqual(direction, -1)
        self.assertLessEqual(box.bottom + 14, crossing.top)
        self.assertTrue(area.contains(box))
        self.assertLess(box.bottom + 14, target[1] - 18 - 7)

    def test_two_keys_checks_the_actual_busy_pin_in_both_motion_modes(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                self.app.settings["reduced_motion"] = self.g.c.reduced_motion = steady
                self.begin(8)
                g = self.g
                for pair in build(g.pins, BUILDS[8], power_buttons=False):
                    for h in pair:
                        self.use(board.point(h), delay=.05)
                self.key(pg.K_RETURN)
                self.key(pg.K_h, delay=.91)
                visit = g.hint_visit
                self.assertEqual(visit.target, g.pins["PWR"])
                with patch.object(visit, "hover", wraps=visit.hover) as badge:
                    self.frame(.11)
                    badge.assert_called_once()
                    box = visit.pin_badge[0]
                    pixels = lambda: pg.image.tobytes(g.c.screen.subsurface(box), "RGB")
                    first = pixels()
                    self.frame(.23)
                    self.assertEqual(first == pixels(), steady)
                    badge.reset_mock()
                    self.key(pg.K_RETURN)
                    badge.assert_not_called()
                    self.key(pg.K_RETURN)
                    badge.assert_called_once()
                    self.key(pg.K_ESCAPE, delay=.8)
                    self.assertIsNone(g.hint_visit)
                self.use(board.point(g.pins["PWR"]))
                self.assertEqual(g.start, g.pins["PWR"])
                self.key(pg.K_ESCAPE)
