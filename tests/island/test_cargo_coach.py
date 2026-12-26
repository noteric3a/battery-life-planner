"""Cargo Count's guide reacts to checked answers without touching the player's bits."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from battery_quest.common.console import Console, SIZE, font
from battery_quest.island import island_binary as cargo, lesson_zoom


class CargoCoach(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.init()
        pg.display.set_mode(SIZE)
        font.cache_clear()

    @classmethod
    def tearDownClass(cls):
        font.cache_clear()
        pg.quit()

    def start(self):
        self.c = Console(pg.Surface(SIZE, pg.SRCALPHA))
        self.guide = cargo.CountingGuide()
        for _ in range(4):
            self.guide.advance()

    def draw(self, time, large=False, steady=False):
        c = self.c
        c.screen.fill((0, 0, 0, 0))
        c.animation_time = time
        c.reduced_motion = steady
        c.menu.begin()
        before = vars(self.guide).copy()
        cargo.cargo_guide(c, self.guide, large=large)
        self.assertEqual(before, vars(self.guide))
        self.assertFalse(c.targets)
        area = pg.Rect(475, 713, 410, 71) if large else pg.Rect(142, 201, 385, 381)
        self.assertTrue(area.contains(c.screen.get_bounding_rect()))
        if large:
            controls = lesson_zoom.LARGE
            for button in (controls.skip, controls.sheet, controls.back, controls.next):
                self.assertFalse(area.colliderect(button))
        return pg.image.tobytes(c.screen.subsurface(area), "RGB")

    def test_a_check_changes_the_heading_and_changing_bits_resets_it(self):
        for answer, label in enumerate(("No crates yet", "One short", "That's two!", "One extra")):
            self.guide = cargo.CountingGuide()
            for _ in range(4):
                self.guide.advance()
            for bit in (1, 2):
                if answer & bit:
                    self.guide.flip(bit)
            self.assertEqual(self.guide.heading, "Show two crates")
            self.guide.advance()
            self.assertEqual(self.guide.heading, label)
            if answer != 2:
                self.guide.flip(1)
                self.assertEqual(self.guide.heading, "Show two crates")

    def test_wrong_guess_speaks_and_correct_guess_jumps_without_creating_targets(self):
        for large in (False, True):
            with self.subTest(large=large):
                self.start()
                self.draw(0, large)
                self.guide.flip(1)
                self.guide.advance()
                first = self.draw(.1, large)
                self.assertNotEqual(first, self.draw(.3, large))
                self.guide.flip(1)
                self.guide.flip(2)
                self.draw(.5, large)
                self.guide.advance()
                self.draw(.6, large)
                self.assertNotEqual(self.draw(.88, large), self.draw(1.3, large))

    def test_steady_keeps_distinct_readable_poses_in_both_views(self):
        for large in (False, True):
            self.start()
            waiting = self.draw(.2, large, True)
            self.guide.advance()
            question = self.draw(.3, large, True)
            self.assertEqual(question, self.draw(1.4, large, True))
            self.guide.flip(2)
            self.guide.advance()
            match = self.draw(2, large, True)
            self.assertEqual(match, self.draw(3, large, True))
            self.assertEqual(len({waiting, question, match}), 3)
