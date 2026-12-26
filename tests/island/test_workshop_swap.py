"""Check simultaneous captures and the Swap station's actual input targets."""

import unittest

import pygame as pg

from battery_quest.common.console import Console, SIZE, font
from battery_quest.island.workshop_swap import Capture, PREDICTIONS, TICK, Swap


class SwapTests(unittest.TestCase):
    def setUp(self):
        self.station = Swap()
        self.keys = {key: action for _, key, action in self.station.controls()}

    def submit(self, key):
        self.keys[key]()
        self.keys[pg.K_t]()

    def test_wrong_prediction_still_clocks_and_both_old_words_must_match(self):
        station = self.station
        self.keys[pg.K_t]()
        self.assertEqual((station.saved, station.last, station.done), (1, None, False))
        self.submit(pg.K_1)  # Guess 00. A serial update could be 00 or 11.
        first = station.last
        self.assertEqual((first, station.saved, station.done), (Capture(1, 2, 0), 2, False))
        self.assertFalse(first.matched)
        self.assertIsNone(station.prediction)

        self.keys[pg.K_2]()
        self.assertEqual((station.saved, station.prediction), (2, 1))
        self.assertIs(station.last, first)
        self.keys[pg.K_t]()
        self.assertEqual((station.last, station.saved, station.done), (Capture(2, 1, 1), 1, False))
        self.assertEqual(station.correct_starts, {2})
        self.submit(pg.K_3)
        self.assertEqual((station.saved, station.correct_starts, station.done), (2, {1, 2}, True))
        self.submit(pg.K_4)
        self.assertFalse(station.last.matched)
        self.assertTrue(station.done)

    def test_repeating_one_correct_start_does_not_finish_the_station(self):
        for _ in range(3):
            self.submit(pg.K_3)
            self.assertEqual(self.station.correct_starts, {1})
            self.assertFalse(self.station.done)
            self.submit(pg.K_3)
            self.assertEqual(self.station.saved, 1)
        self.assertEqual(Swap().correct_starts, set())


class SwapDrawingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.font.init()
        font.cache_clear()
        cls.addClassCleanup(pg.font.quit)
        cls.addClassCleanup(font.cache_clear)

    def test_pointer_actions_are_bound_once_and_use_the_same_words_as_keys(self):
        station, c = Swap(), Console(pg.Surface(SIZE))
        c.board_buttons = True
        c.pointer_override = PREDICTIONS[2].center
        pressed = []

        def bind(action):
            def press():
                pressed.append(action)
                action()
            return press

        station.draw(c, None, bind)
        self.assertEqual([rect for rect, _ in c.targets], [*PREDICTIONS, TICK])
        c.hit(PREDICTIONS[2].center)
        self.assertEqual((station.prediction, station.saved, len(pressed)), (2, 1, 1))
        c.targets.clear()
        station.draw(c, None, bind)
        c.hit(TICK.center)
        self.assertEqual((station.last, station.saved, len(pressed)), (Capture(1, 2, 2), 2, 2))

    def test_clock_replay_uses_station_bounds_and_reduced_motion_is_steady(self):
        station, c = Swap(), Console(pg.Surface(SIZE))
        c.pointer_override = (0, 0)
        station.predict(2)
        station.tick()

        def pixels(age):
            c.targets.clear()
            c.screen.fill("#c00040")
            station.draw(c, age)
            for box in ((0, 0, 1280, 166), (0, 578, 1280, 206),
                        (0, 166, 75, 412), (1205, 166, 75, 412)):
                region = c.screen.subsurface(box)
                self.assertEqual(set(pg.image.tobytes(region, "RGB")[::3]), {192})
            return pg.image.tobytes(c.screen, "RGB")

        trace, edge, saved = (pixels(age) for age in (.1, .52, None))
        self.assertEqual(len({trace, edge, saved}), 3)
        c.reduced_motion = True
        self.assertEqual(pixels(.1), pixels(.52))
        self.assertEqual(pixels(.52), pixels(None))
        self.assertEqual((station.saved, station.last), (2, Capture(1, 2, 2)))
