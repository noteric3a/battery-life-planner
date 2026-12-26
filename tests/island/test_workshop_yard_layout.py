"""Keep the station hit areas apart and stop the clock's motion when required."""

import os
from types import SimpleNamespace
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from battery_quest.common.console import Console, SIZE, font
from battery_quest.island import workshop_yard


class YardLayout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.init()
        font.cache_clear()

    @classmethod
    def tearDownClass(cls):
        font.cache_clear()
        pg.quit()

    def setUp(self):
        self.canvas = Console(pg.Surface(SIZE))
        self.canvas.board_buttons = True
        self.canvas.pointer_override = (0, 0)
        self.visits = []
        titles = ("Swap on Tick", "Route counter", "Repair the display", "Parcel ferry", "Clock tower")
        self.stations = tuple(SimpleNamespace(title=title) for title in titles)

    def frame(self, focus, time):
        c = self.canvas
        c.menu.begin()
        c.targets.clear()
        c.animation_time = time
        workshop_yard.draw(c, self.stations, [False] * 5, focus, self.visits.append)

    def test_five_distinct_houses_and_stop_buttons_reach_their_station(self):
        yard = pg.Rect(75, 166, 1130, 412)
        targets = (*workshop_yard.HOUSES, *workshop_yard.STOPS)
        self.assertEqual(len(targets), 10)
        self.assertTrue(all(yard.contains(rect) for rect in targets))
        for i, rect in enumerate(targets):
            self.assertEqual(rect.collidelistall(targets), [i])

        self.frame(4, 0)
        for i, (house, button) in enumerate(zip(workshop_yard.HOUSES, workshop_yard.STOPS, strict=True)):
            self.canvas.hit(house.center)
            self.canvas.hit(button.center)
            self.assertEqual(self.visits[-2:], [i, i])
        _, clues = workshop_yard.guide(4, False)
        self.assertIn("up or down", clues[0])
        self.assertIn("holds", clues[1])
        self.assertIn("old bits", clues[2])

    def test_only_the_focused_clock_changes_and_steady_mode_holds_its_pose(self):
        x = 76 + workshop_yard.CENTERS[-1] * 3
        face = self.canvas.screen.subsurface((x - 27, 168 + 31 * 3, 54, 54))

        def pixels(focus, time):
            self.frame(focus, time)
            return pg.image.tobytes(face, "RGB")

        self.assertEqual(pixels(0, 0), pixels(0, .5))
        first = pixels(4, .6)
        self.assertNotEqual(pixels(4, 1.1), first)
        self.canvas.reduced_motion = True
        self.assertEqual(pixels(4, 1.2), pixels(4, 1.8))


if __name__ == "__main__":
    unittest.main()
