"""Use the real decoder controls to change a seven-segment sign and test it."""

import os
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from battery_quest.common.console import SIZE, Console, font
from battery_quest.island import workshop_digit as workshop


class DigitLogic(unittest.TestCase):
    def setUp(self):
        self.digit = workshop.Digit()

    def repair(self):
        for row, target in enumerate(workshop.GOALS):
            self.digit.select(row)
            for index in range(7):
                if (self.digit.draft[row] ^ target) & (1 << index):
                    self.digit.toggle(index)

    def test_seeded_glyphs_have_missing_and_extra_bars(self):
        self.assertEqual(workshop.GOALS, (0b0111111, 0b0000110, 0b1011011, 0b1001111))
        self.assertEqual(tuple(self.digit.draft), self.digit.active)
        self.assertEqual(tuple((before ^ goal).bit_count() for before, goal in zip(self.digit.active, workshop.GOALS)),
                         (1, 1, 1, 1))
        self.assertEqual(self.digit.active[1], 0b0000111)  # The extra top bar looks like a 7.
        self.assertEqual(self.digit.active[3], 0b1101111)  # The extra upper-left bar looks like a 9.

    def test_preview_load_and_tick_change_three_different_states(self):
        d = self.digit
        start = d.live
        d.select(2)
        d.toggle(0)
        self.assertEqual(d.draft[2], workshop.GOALS[2])
        self.assertEqual((d.preview, d.q, d.live, d.checks), (2, 0, start, {}))
        self.assertTrue(d.dirty)
        d.load()
        self.assertEqual((d.preview, d.q, d.live, d.checks), (2, 0, start, {}))
        self.assertFalse(d.dirty)
        d.tick()
        self.assertEqual((d.q, d.live, d.checks), (1, workshop.START[1], {1: False}))
        d.tick()
        self.assertEqual((d.q, d.live, d.checks), (2, workshop.GOALS[2], {1: False, 2: True}))
        d.toggle(3)
        self.assertEqual((d.q, d.live), (2, workshop.GOALS[2]))
        d.load()
        self.assertEqual((d.q, d.live, d.checks), (2, workshop.GOALS[2] ^ 8, {1: False}))

    def test_completion_requires_a_real_tick_at_all_four_correct_loaded_digits(self):
        d = self.digit
        self.repair()
        self.assertFalse(d.done)
        d.load()
        self.assertFalse(d.done)
        self.assertEqual(d.checks, {})
        for count in (1, 2, 3):
            d.tick()
            self.assertEqual(d.q, count)
            self.assertEqual(d.live, workshop.GOALS[count])
            self.assertFalse(d.done)
        d.tick()
        self.assertEqual((d.q, d.live), (0, workshop.GOALS[0]))
        self.assertTrue(d.done)
        self.assertEqual(d.checks, dict.fromkeys(range(4), True))

    def test_loading_bad_edits_only_invalidates_changed_rows_and_done_is_sticky(self):
        d = self.digit
        self.repair()
        d.load()
        d.tick()
        d.tick()
        d.select(1)
        d.toggle(0)
        d.load()
        self.assertEqual(d.checks, {2: True})
        d.tick()
        d.tick()
        d.tick()
        self.assertEqual(d.checks, {0: True, 1: False, 2: True, 3: True})
        self.assertFalse(d.done)
        d.toggle(0)
        d.load()
        self.assertFalse(d.done)
        for _ in range(3):
            d.tick()
            self.assertFalse(d.done)
        d.tick()
        self.assertEqual((d.q, d.done), (1, True))
        d.toggle(0)
        d.load()
        self.assertNotIn(1, d.checks)
        self.assertTrue(d.done)
        self.assertEqual(d.advice()[0], "cheer")
        self.assertIn("Badge kept", d.advice()[1][0])
        self.assertIn("Copied row 01", d.advice()[1][0])
        self.assertNotIn("All four digits passed", d.advice()[1][0])
        for _ in range(4):
            d.tick()
        self.assertFalse(d.checks[1])
        self.assertTrue(d.done)
        self.assertEqual(d.advice()[0], "oops")

    def test_pips_hints_fit_the_existing_dialogue_and_respond_to_mistakes(self):
        d = self.digit
        samples = [d.advice()]
        d.tick()
        samples.append(d.advice())
        self.assertEqual(samples[-1][0], "oops")
        self.assertIn("01", samples[-1][1][0])
        d.toggle(0)
        samples.append(d.advice())
        self.assertIn("Load", samples[-1][1][0])
        self.repair()
        d.load()
        d.tick()
        samples.append(d.advice())
        for _ in range(3):
            d.tick()
        samples.append(d.advice())
        for mood, lines in samples:
            self.assertIn(mood, ("hello", "think", "oops", "cheer"))
            self.assertEqual(len(lines), 3)
            self.assertTrue(all(1 <= len(line) <= 103 for line in lines))


class DigitControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.init()
        font.cache_clear()
        pg.display.set_mode(SIZE)

    @classmethod
    def tearDownClass(cls):
        font.cache_clear()
        pg.quit()

    def setUp(self):
        self.digit = workshop.Digit()
        self.canvas = Console(pg.Surface(SIZE))
        self.canvas.pointer_override = (-1, -1)

    def draw(self, age=None, bind=None):
        self.canvas.targets.clear()
        c = self.canvas
        c.menu.begin()
        if bind is None:
            self.digit.draw(c, age)
        else:
            self.digit.draw(c, age, bind)
        c.menu.finish(c)

    def key(self, key):
        action = next(callback for _, binding, callback in self.digit.controls() if binding == key)
        action()

    def click_scaled(self, rect, width):
        physical = tuple(round(value * width / SIZE[0]) for value in rect.center)
        self.canvas.hit(tuple(round(value * SIZE[0] / width) for value in physical))

    def test_tick_names_and_marks_the_row_it_will_sample(self):
        self.digit.select(3)
        for next_row in (1, 2, 3, 0):
            with patch.object(workshop, "control", wraps=workshop.control) as control:
                self.draw()
            self.assertEqual(control.call_args.args[2], f"Tick to {next_row:02b}")
            marked = [row for row, rect in enumerate(workshop.LOADED_ROWS)
                      if self.canvas.screen.get_at((rect.left + 31, rect.centery + 16)) == pg.Color(workshop.WHITE)]
            self.assertEqual(marked, [next_row])
            self.key(pg.K_t)
            self.assertEqual((self.digit.q, self.digit.preview), (next_row, 3))

    def test_all_bars_accept_mouse_numbers_keypad_and_letters(self):
        d = self.digit
        seed = d.draft[0]
        for width in (640, 960):
            for index, rect in enumerate(workshop.BARS):
                with self.subTest(width=width, index=index):
                    self.draw()
                    self.click_scaled(rect, width)
                    self.assertEqual(d.draft[0], seed ^ (1 << index))
                    self.key(pg.K_1 + index)
                    self.assertEqual(d.draft[0], seed)
                    self.key(pg.K_KP1 + index)
                    self.assertEqual(d.draft[0], seed ^ (1 << index))
                    self.key(pg.K_a + index)
                    self.assertEqual(d.draft[0], seed)
        self.assertEqual((d.q, d.live, d.checks), (0, workshop.START[0], {}))

    def test_row_and_clock_buttons_use_the_same_actions_and_call_bind_once(self):
        d = self.digit
        callbacks = []

        def bind(action):
            def invoke():
                callbacks.append(action)
                action()
            return invoke

        self.draw(bind=bind)
        self.assertCountEqual([rect for rect, _ in self.canvas.targets],
                              [*workshop.ROWS, *workshop.BARS, *workshop.ARROWS, workshop.LOAD, workshop.TICK])
        self.click_scaled(workshop.ROWS[3], 640)
        self.assertEqual((d.preview, d.q), (3, 0))
        self.key(pg.K_RIGHT)
        self.assertEqual(d.preview, 0)
        self.key(pg.K_LEFT)
        self.assertEqual(d.preview, 3)
        self.draw(bind=bind)
        self.click_scaled(workshop.BARS[5], 960)
        self.assertEqual(d.draft[3], workshop.GOALS[3])
        self.click_scaled(workshop.LOAD, 640)
        self.assertEqual((d.preview, d.q, d.active[3]), (3, 0, workshop.GOALS[3]))
        self.click_scaled(workshop.TICK, 960)
        self.assertEqual((d.preview, d.q, len(callbacks)), (3, 1, 4))

    def test_hit_areas_are_inside_the_station_and_do_not_overlap(self):
        area = pg.Rect(75, 166, 1130, 412)
        self.draw()
        for i, (rect, _) in enumerate(self.canvas.targets):
            self.assertTrue(area.contains(rect), rect)
            self.assertGreaterEqual(round(rect.height * 640 / SIZE[0]), 15)
            self.assertGreaterEqual(round(rect.width * 640 / SIZE[0]), 15)
            self.assertFalse(any(rect.colliderect(other) for other, _ in self.canvas.targets[i + 1:]))

    def test_row_and_bar_feedback_animate_only_with_a_motion_age(self):
        def pixels(rect):
            return pg.image.tobytes(self.canvas.screen.subsurface(rect), "RGB")

        self.key(pg.K_RIGHT)
        self.draw(.04)
        first_row = pixels(workshop.ROWS[1])
        self.draw(.18)
        self.assertNotEqual(pixels(workshop.ROWS[1]), first_row)
        self.draw(.30)
        settled_row = pixels(workshop.ROWS[1])
        self.draw()
        self.assertEqual(pixels(workshop.ROWS[1]), settled_row)

        self.key(pg.K_2)
        self.draw(.04)
        first_bar = pixels(workshop.BARS[1])
        self.draw(.30)
        settled_bar = pixels(workshop.BARS[1])
        self.assertNotEqual(settled_bar, first_bar)
        self.draw()
        self.assertEqual(pixels(workshop.BARS[1]), settled_bar)

    def test_rendered_live_segments_follow_loaded_row_and_steady_has_no_sweep(self):
        c = self.canvas
        self.digit.select(0)
        self.draw()
        lower_left = workshop.LIVE_BARS[4]
        old = pg.image.tobytes(c.screen.subsurface(lower_left), "RGB")
        self.key(pg.K_5)
        self.draw()
        self.assertEqual(pg.image.tobytes(c.screen.subsurface(lower_left), "RGB"), old)
        self.key(pg.K_l)
        self.draw()
        self.assertNotEqual(pg.image.tobytes(c.screen.subsurface(lower_left), "RGB"), old)
        self.key(pg.K_t)
        before = self.digit.q, self.digit.live, self.digit.checks.copy()
        self.draw(.04)
        region = pg.Rect(762, 518, 176, 44)
        first_clock = pg.image.tobytes(c.screen.subsurface(region), "RGB")
        self.draw(.31)
        self.assertNotEqual(pg.image.tobytes(c.screen.subsurface(region), "RGB"), first_clock)
        c.reduced_motion = True
        self.draw()
        first_steady = pg.image.tobytes(c.screen, "RGB")
        c.advance(1)
        self.draw()
        self.assertEqual(pg.image.tobytes(c.screen, "RGB"), first_steady)
        self.assertEqual((self.digit.q, self.digit.live, self.digit.checks), before)
