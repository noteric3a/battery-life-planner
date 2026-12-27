"""Test the Route counter logic and its rendered keyboard and pointer controls."""

from itertools import permutations, product
import unittest
from unittest.mock import patch

import pygame as pg

from battery_quest.common.console import Console, font
from battery_quest.island import workshop_counter as route


def key_actions(counter):
    return {key: action for _, key, action in counter.controls()}


def program(counter, words):
    """Enter bits through the numbered controls, then flash the draft onto the chip."""
    keys = key_actions(counter)
    for row, (old, word) in enumerate(zip(counter.draft, words, strict=True)):
        for column, bit in enumerate((2, 1)):
            if (old ^ word) & bit:
                keys[pg.K_1 + 2 * row + column]()
    keys[pg.K_l]()


class CounterModel(unittest.TestCase):
    def test_all_1024_clock_edges_sample_both_bits_from_the_old_word(self):
        for words in product(range(4), repeat=4):
            high = sum((value >> 1) << i for i, value in enumerate(words))
            low = sum((value & 1) << i for i, value in enumerate(words))
            for old in range(4):
                counter = route.Counter(old)
                keys = key_actions(counter)
                program(counter, words)
                self.assertEqual((counter.q, counter.route), (old, [old]))
                expected = ((high >> old & 1) << 1) | (low >> old & 1)
                keys[pg.K_t]()
                self.assertEqual((counter.q, counter.last_tick), (expected, (old, expected)))
                self.assertEqual(counter.route, [old, expected])

    def test_every_four_stop_loop_and_no_shorter_route_wins_from_any_start(self):
        valid = set()
        for order in permutations((1, 2, 3)):
            row_words = dict(zip((0, *order), (*order, 0), strict=True))
            valid.add(tuple(row_words[i] for i in range(4)))
        self.assertEqual(len(valid), 6)
        for words in product(range(4), repeat=4):
            for start in range(4):
                counter = route.Counter(start)
                program(counter, words)
                keys = key_actions(counter)
                for _ in range(3):
                    keys[pg.K_t]()
                    self.assertFalse(counter.done)
                keys[pg.K_t]()
                self.assertEqual(counter.done, words in valid, (start, words))
                if counter.done:
                    self.assertEqual(counter.q, start)
                    self.assertEqual(len(set(counter.route[:-1])), 4)

    def test_an_incomplete_route_is_preserved_until_a_changed_program_loads(self):
        counter = route.Counter()
        keys = key_actions(counter)
        keys[pg.K_2]()
        self.assertEqual((counter.draft, counter.active, counter.q, counter.sampled),
                         ((1, 0, 0, 0), (0, 0, 0, 0), 0, 0))
        keys[pg.K_t]()
        self.assertEqual(counter.route, [0, 0])
        self.assertEqual(counter.advice()[0], "think")
        keys[pg.K_l]()
        self.assertEqual((counter.q, counter.route, counter.sampled), (0, [0], 1))
        keys[pg.K_t]()
        keys[pg.K_l]()
        self.assertEqual((counter.q, counter.route), (1, [0, 1]))
        keys[pg.K_t]()
        self.assertFalse(counter.done)
        self.assertIn("repeated 00", counter.advice()[1][0])

    def test_wrong_return_can_be_repaired_without_resetting_the_saved_word(self):
        counter = route.Counter()
        keys = key_actions(counter)
        program(counter, (1, 2, 3, 1))
        for _ in range(4):
            keys[pg.K_t]()
        self.assertEqual((counter.q, counter.route), (1, [0, 1, 2, 3, 1]))
        self.assertIn("instead of its start at 00", counter.advice()[1][0])
        self.assertFalse(counter.done)

        program(counter, (2, 3, 1, 0))
        self.assertEqual((counter.q, counter.route), (1, [1]))
        for _ in range(4):
            keys[pg.K_t]()
        self.assertEqual(counter.route, [1, 3, 0, 2, 1])
        self.assertTrue(counter.done)
        self.assertEqual(counter.advice()[0], "cheer")
        program(counter, (0, 0, 0, 0))
        keys[pg.K_t]()
        self.assertTrue(counter.done)


class CounterFrame(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.init()
        font.cache_clear()
        cls.addClassCleanup(pg.quit)
        cls.addClassCleanup(font.cache_clear)

    def setUp(self):
        self.surface = pg.Surface((1280, 780))
        self.c = Console(self.surface)
        self.c.board_buttons = True
        self.c.pointer_override = (0, 0)

    def render(self, counter, age, bind=lambda action: action):
        self.surface.fill("#1a0817")
        self.c.targets.clear()
        counter.draw(self.c, age, bind)
        return pg.image.tobytes(self.surface, "RGB")

    def test_each_visible_button_runs_one_bound_action_and_keeps_keyboard_parity(self):
        counter = route.Counter()
        events = []

        def bind(action):
            def wrapped():
                events.append(action)
                action()
            return wrapped

        self.render(counter, None, bind)
        self.assertEqual(events, [])
        self.assertEqual([rect for rect, _ in self.c.targets], [rect for rect, _, _ in counter.controls()])
        keyboard = route.Counter()
        actions = key_actions(keyboard)
        for rect, key in ((route.DRAFT[0][1], pg.K_2), (route.DRAFT[1][0], pg.K_3),
                          (route.DRAFT[2][0], pg.K_5), (route.DRAFT[2][1], pg.K_6), (route.LOAD, pg.K_l)):
            self.c.hit(rect.center)
            actions[key]()
        for _ in range(4):
            self.c.hit(route.TICK.center)
            actions[pg.K_t]()
            self.assertEqual(keyboard.route, counter.route)
        self.assertEqual(len(events), 9)
        self.assertTrue(counter.done and keyboard.done)

    def test_motion_is_visual_and_the_station_stays_within_its_panel(self):
        counter = route.Counter()
        program(counter, (1, 2, 3, 0))
        counter.tick()
        route_before = counter.route.copy()
        still = self.render(counter, None)
        self.assertEqual(self.render(counter, None), still)
        self.assertNotEqual(self.render(counter, .05), self.render(counter, .25))
        self.assertEqual(counter.route, route_before)
        self.assertEqual((counter.q, counter.sampled), (1, 2))
        read_box = (126, route.DRAFT[0][0].centery - 20)
        saved_box = (route.TRIP[1].left + 5, route.TRIP[1].top + 5)
        self.render(counter, .05)
        self.assertEqual(self.surface.get_at(read_box), pg.Color(route.READ_COLOR))
        self.assertNotEqual(self.surface.get_at(saved_box), pg.Color(route.CAPTURE_COLOR))
        self.render(counter, .25)
        self.assertNotEqual(self.surface.get_at(read_box), pg.Color(route.READ_COLOR))
        self.assertEqual(self.surface.get_at(saved_box), pg.Color(route.CAPTURE_COLOR))
        for rect in (pg.Rect(0, 0, 1280, 166), pg.Rect(0, 578, 1280, 202),
                     pg.Rect(0, 166, 75, 412), pg.Rect(1205, 166, 75, 412)):
            self.assertEqual(pg.image.tobytes(self.surface.subsurface(rect), "RGB"),
                             bytes((26, 8, 23)) * rect.width * rect.height)
        self.assertTrue(all(pg.Rect(75, 166, 1130, 412).contains(rect) for rect, _ in self.c.targets))

    def test_tick_marks_the_chip_row_it_read_even_when_the_ferry_stays_put(self):
        counter = route.Counter()
        program(counter, (1, 2, 2, 3))
        counter.edit(0, 0)
        counter.edit(0, 1)
        counter.tick()
        with patch.object(route, "center", wraps=route.center) as label:
            self.render(counter, None)
            for x, word in ((668, "00"), (786, "01"), (905, "10")):
                self.assertTrue(any(call.args[1:3] == (word, (x, 536)) for call in label.call_args_list))
        self.assertEqual(counter.draft[0], counter.sampled)
        self.assertEqual(counter.active[0], counter.q)
        row_y = route.DRAFT[0][0].centery
        bracket = (538, row_y + 17)
        address = (157, row_y + 21)
        departed = (route.TRIP[0].centerx, 481)
        arrived = (route.TRIP[1].centerx, 481)
        for point in (address, bracket, departed):
            self.assertEqual(self.surface.get_at(point), pg.Color(route.SUN))
        self.assertEqual(self.surface.get_at(arrived), pg.Color(route.MINT))
        self.assertEqual(self.surface.get_at((110, route.DRAFT[1][0].centery)), pg.Color(route.MINT))
        counter.edit(1, 0)
        self.render(counter, .05)
        for point in (address, bracket, departed):
            self.assertNotEqual(self.surface.get_at(point), pg.Color(route.SUN))
        self.assertNotEqual(self.surface.get_at(arrived), pg.Color(route.MINT))
        counter.load()
        self.render(counter, .05)
        self.assertEqual(counter.q, 1)
        self.assertEqual(self.surface.get_at(bracket), pg.Color(route.MINT))
        counter.tick()
        self.assertEqual(counter.q, 0)
        counter.tick()
        counter.tick()
        self.assertEqual(counter.last_tick, (2, 2))
        self.render(counter, None)
        row_y = route.DRAFT[2][0].centery
        self.assertEqual(self.surface.get_at((538, row_y + 17)), pg.Color(route.SUN))
        self.assertEqual(self.surface.get_at((157, row_y + 21)), pg.Color(route.SUN))
        self.assertEqual(self.surface.get_at((110, row_y)), pg.Color(route.MINT))
        self.c.reduced_motion = True
        self.assertEqual(self.render(counter, .05), self.render(counter, .25))

    def test_clues_fit_for_draft_wrong_return_and_complete_states(self):
        counter = route.Counter()
        for words in ((1, 2, 3, 2), (1, 2, 3, 0)):
            for row, value in enumerate(words):
                for column, bit in enumerate((2, 1)):
                    if (counter.draft[row] ^ value) & bit:
                        counter.edit(row, column)
            for _ in range(5):
                mood, lines = counter.advice()
                self.assertIn(mood, ("think", "oops", "cheer"))
                self.assertEqual(len(lines), 3)
                self.assertTrue(all(len(text) <= 103 for text in lines))
                if counter.dirty:
                    counter.load()
                counter.tick()
