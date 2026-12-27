"""Check simultaneous captures and the Swap station's actual input targets."""

import unittest
from unittest.mock import patch

import pygame as pg

from battery_quest.common.console import Console, SIZE, font
from battery_quest.island import workshop_swap as swap
from battery_quest.island.workshop_swap import BOTH, CHIPS, Capture, PREDICTIONS, TICK, Swap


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

    def test_following_either_output_leaves_every_guess_and_start_untouched(self):
        s = self.station
        for guess in range(4):
            for old, sampled in ((1, 2), (2, 1)):
                self.keys[pg.K_1 + guess]()
                before = s.last, s.correct_starts.copy()
                for key, source in ((pg.K_a, 1), (pg.K_b, 0), (pg.K_c, None), (pg.K_b, 0)):
                    self.keys[key]()
                    self.assertEqual((s.focus, s.saved, s.prediction), (source, old, guess))
                    self.assertEqual((s.last, s.correct_starts), before)
                    if source is not None:
                        self.assertIn(f"Q{source} holds {old >> source & 1}", s.advice()[1][0])
                self.keys[pg.K_t]()
                self.assertEqual((s.focus, s.last, s.saved), (None, Capture(old, sampled, guess), sampled))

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
        self.assertCountEqual([rect for rect, _ in c.targets], [*PREDICTIONS, TICK, *CHIPS, BOTH])
        c.hit(PREDICTIONS[2].center)
        self.assertEqual((station.prediction, station.saved, len(pressed)), (2, 1, 1))
        c.targets.clear()
        station.draw(c, None, bind)
        c.hit(TICK.center)
        self.assertEqual((station.last, station.saved, len(pressed)), (Capture(1, 2, 2), 2, 2))

    def test_markers_do_not_touch_and_the_two_outputs_still_change_together(self):
        station, c = Swap(), Console(pg.Surface(SIZE))
        c.pointer_override = (0, 0)
        station.predict(0)
        station.tick()
        with patch.object(swap, "moving_bit") as marker:
            for tick in range(60):
                marker.reset_mock()
                swap._wires(c, None, None, swap.REACH * tick / 60, station.last.old)
                left, right = marker.call_args_list
                self.assertEqual((left.args[2], right.args[2]), (0, 1))
                boxes = []
                for call in (left, right):
                    _, path, _, phase = call.args
                    lengths = swap.arc_lengths(path)
                    start, stop = call.kwargs["inset"], call.kwargs["stop"]
                    radius = call.kwargs["size"]
                    box = pg.Rect(0, 0, 2 * radius + 1, 2 * radius + 1)
                    box.center = swap.along(path, lengths, start + (lengths[-1] - start - stop) * phase)[1]
                    boxes.append(box)
                self.assertFalse(boxes[0].colliderect(boxes[1]), tick)
        for age, bits, edge in ((.1, [0, 1], False), (swap.REACH, [0, 1], True),
                                (swap.EDGE_END, [1, 0], False)):
            with patch.object(swap, "_chip") as chip:
                station.draw(c, age)
            self.assertEqual([call.args[3:5] for call in chip.call_args_list], [(bit, edge) for bit in bits])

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
        for source in (1, 0):
            station.follow(source)
            c.reduced_motion = False
            self.assertNotEqual(pixels(.1), pixels(.85))
            c.reduced_motion = True
            self.assertEqual(pixels(.1), pixels(.85))
