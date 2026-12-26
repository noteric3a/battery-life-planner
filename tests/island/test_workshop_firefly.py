"""Compare the real JK switch paths with an independent eight-edge table."""

import os
import unittest
from itertools import permutations

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from battery_quest.common.console import Console, SIZE, font
from battery_quest.island import clock_lab, firefly_art
from battery_quest.island.workshop_firefly import Firefly

# Entries give the new Q for each possible old Q, from 00 through 11.
AFTER = (0, 1), (0, 0), (1, 1), (1, 0)
RULES = "Keep", "Always off", "Always on", "Flip"


class FireflyLogic(unittest.TestCase):
    def test_all_edges_match_the_practice_chip_and_only_tick_changes_q(self):
        for row, outputs in enumerate(AFTER):
            for before, after in enumerate(outputs):
                board = Firefly()
                board.q = before
                for bit in (1, 2):
                    if row & bit:
                        board.change(bit)
                    self.assertEqual((board.q, board.seen), (before, {}))
                chip = clock_lab.Register("JK", row, before)
                chip.tick()
                board.tick()
                self.assertEqual(board.q, after)
                self.assertEqual(chip.q, after)
                self.assertEqual(board.seen, {(row, before): after})
                self.assertIsNone(board.rule(row))
                board.tick()
                if before == after:
                    self.assertEqual(board.advice()[0], "oops")
                    self.assertIsNone(board.rule(row))
                    self.assertEqual(len(board.seen), 1)
                else:
                    self.assertEqual(board.rule(row), RULES[row])
                    self.assertEqual(len(board.seen), 2)

    def test_all_minimum_routes_record_the_actual_old_bit_and_reveal_rules_in_either_order(self):
        # Two observations per input pair. Try every ordering that can really
        # start at zero and follow the previous result without resetting.
        cases = [(row, q) for row in range(4) for q in range(2)]
        wins = [0] * 4
        for path in permutations(cases):
            if path[0][1] or any(AFTER[r][q] != following[1] for (r, q), following in zip(path, path[1:])):
                continue
            board = Firefly()
            for count, (row, before) in enumerate(path, 1):
                for bit in (2, 1):
                    if (row ^ board.inputs) & bit:
                        board.change(bit)
                self.assertEqual(board.q, before)
                board.tick()
                self.assertEqual(board.seen[row, before], AFTER[row][before])
                self.assertEqual(len(board.seen), count)
                self.assertEqual(board.done, count == 8)
                known = (row, 1 - before) in board.seen
                self.assertEqual(board.rule(row), RULES[row] if known else None)
            wins[path[0][0]] += 1
        self.assertEqual(wins, [72, 72, 72, 72])

    def test_clue_for_a_full_column_and_a_repeat_keeps_the_experiment_live(self):
        board = Firefly()
        for row in (0, 1, 2, 1, 3, 1):
            for bit in (1, 2):
                if (row ^ board.inputs) & bit:
                    board.change(bit)
            board.tick()
        self.assertEqual(board.q, 0)
        self.assertEqual(len(board.seen), 5)
        mood, clues = board.advice()
        self.assertEqual(mood, "oops")
        self.assertIn("Start off is full", clues[1])
        board.change(2)
        board.tick()
        self.assertEqual((board.q, len(board.seen)), (1, 5))
        self.assertIn("starts on", board.advice()[1][1])
        board.tick()
        self.assertEqual((board.q, len(board.seen)), (0, 6))


class GroveDrawing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.init()
        font.cache_clear()
        cls.addClassCleanup(pg.quit)
        cls.addClassCleanup(font.cache_clear)

    def setUp(self):
        self.c = Console(pg.Surface(SIZE))
        self.c.pointer_override = (0, 0)

    def test_only_the_saved_bit_lights_the_tail_and_steady_frames_are_identical(self):
        c = self.c
        c.reduced_motion = True
        board = Firefly()

        def frame(time):
            c.animation_time = time
            c.targets.clear()
            board.draw(c, time)
            return pg.image.tobytes(c.screen.subsurface((96, 185, 472, 216)), "RGB")

        dark = frame(0)
        board.change(2)
        self.assertEqual(frame(.3), dark)
        board.tick()
        lit = frame(0)
        self.assertNotEqual(lit, dark)
        self.assertEqual(frame(.29), lit)
        self.assertEqual(frame(8), lit)
        board.change(1)
        self.assertEqual(frame(.5), lit)
        board.tick()
        self.assertEqual(frame(0), dark)

    def test_firefly_reacts_to_tick_then_settles_without_spilling_out_of_the_scene(self):
        c = self.c
        c.screen.fill((0, 0, 0, 0))
        scene = pg.Rect(93, 182, 472, 216)

        def frame(age):
            firefly_art.grove(c, *scene.topleft, True, age, celebrate=True)
            return pg.image.tobytes(c.screen.subsurface(scene), "RGB")

        resting = frame(None)
        self.assertNotEqual(frame(.24), resting)
        self.assertEqual(frame(1), resting)
        c.screen.fill("black", scene)
        self.assertEqual(pg.image.tobytes(c.screen, "RGB"), bytes(SIZE[0] * SIZE[1] * 3))
