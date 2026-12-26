"""Keep the station hit areas apart and stop the clock's motion when required."""

import os
from types import SimpleNamespace
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from battery_quest.common.console import Console, SIZE, font
from battery_quest.island import workshop_yard
from battery_quest.island.signal_deck import RESET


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
        titles = ("Swap on Tick", "Route counter", "Repair the display", "Parcel ferry", "Clock tower", "Firefly grove")
        self.stations = tuple(SimpleNamespace(title=title) for title in titles)

    def frame(self, focus, time):
        c = self.canvas
        c.menu.begin()
        c.targets.clear()
        c.animation_time = time
        workshop_yard.draw(c, self.stations, [False] * len(self.stations), focus, self.visits.append)

    def test_six_distinct_houses_and_stop_buttons_reach_their_station(self):
        yard = pg.Rect(75, 166, 1130, 412)
        targets = (*workshop_yard.HOUSES, *workshop_yard.STOPS)
        self.assertEqual(len(targets), 12)
        self.assertTrue(all(yard.contains(rect) for rect in targets))
        for i, rect in enumerate(targets):
            self.assertEqual(rect.collidelistall(targets), [i])

        self.frame(workshop_yard.GROVE_STOP, 0)
        for i, (house, button) in enumerate(zip(workshop_yard.HOUSES, workshop_yard.STOPS, strict=True)):
            self.canvas.hit(house.center)
            self.canvas.hit(button.center)
            self.assertEqual(self.visits[-2:], [i, i])
        _, clues = workshop_yard.guide(workshop_yard.CLOCK_STOP, False)
        self.assertIn("up or down", clues[0])
        self.assertIn("holds", clues[1])
        self.assertIn("old bits", clues[2])
        _, clues = workshop_yard.guide(workshop_yard.GROVE_STOP, False)
        self.assertIn("starting off and starting on", clues[0])
        self.assertIn("only when you Tick", clues[1])
        self.assertIn("both starts", clues[2])
        mood, clues = workshop_yard.guide(workshop_yard.GROVE_STOP, True)
        self.assertEqual(mood, "cheer")
        self.assertIn("All six badges", clues[0])

    def test_only_the_focused_clock_changes_and_steady_mode_holds_its_pose(self):
        clock, grove = workshop_yard.CLOCK_STOP, workshop_yard.GROVE_STOP
        x = 76 + workshop_yard.CENTERS[clock] * 3
        face = self.canvas.screen.subsurface((x - 27, 168 + 31 * 3, 54, 54))

        def pixels(focus, time):
            self.frame(focus, time)
            return pg.image.tobytes(face, "RGB")

        self.assertEqual(pixels(grove, 0), pixels(grove, .5))
        first = pixels(clock, .6)
        self.assertNotEqual(pixels(clock, 1.1), first)
        self.canvas.reduced_motion = True
        self.assertEqual(pixels(clock, 1.2), pixels(clock, 1.8))

    def test_focused_firefly_flies_while_reduced_motion_keeps_it_visible_and_still(self):
        clock, grove = workshop_yard.CLOCK_STOP, workshop_yard.GROVE_STOP
        x = 76 + workshop_yard.CENTERS[grove] * 3
        air = self.canvas.screen.subsurface((x - 78, 222, 110, 61))

        def pixels(focus, time):
            self.frame(focus, time)
            return pg.image.tobytes(air, "RGB")

        self.assertEqual(pixels(clock, 0), pixels(clock, .5))
        self.assertNotEqual(pixels(grove, .6), pixels(grove, .9))
        self.canvas.reduced_motion = True
        self.assertEqual(pixels(grove, 1), pixels(grove, 1.6))
        self.assertIn(bytes(pg.Color(workshop_yard.CREAM)[:3]), pixels(grove, 2))

    def test_sixth_badge_and_reward_particles_clear_reset(self):
        c = self.canvas
        c.screen.fill("#000000")
        untouched = pg.image.tobytes(c.screen.subsurface(RESET), "RGB")
        complete = [True] * len(self.stations)
        for age in (0, .14, .29, .43, .58, .649):
            workshop_yard.badges(c, complete, workshop_yard.GROVE_STOP, age)
        self.assertEqual(pg.image.tobytes(c.screen.subsurface(RESET), "RGB"), untouched)


if __name__ == "__main__":
    unittest.main()
