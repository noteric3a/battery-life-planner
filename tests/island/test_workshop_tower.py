"""Cross-check every clock tower setting with two independent Clock Lab chips."""

from itertools import product
import unittest

from battery_quest.island.clock_lab import Register
from battery_quest.island.workshop_tower import Tower


class TowerLogic(unittest.TestCase):
    def test_all_rules_sample_the_old_low_window_and_only_two_rules_make_laps(self):
        for start, low, source in product(range(4), range(2), range(4)):
            with self.subTest(start=start, low=low, source=source):
                board = Tower()
                board.q = start
                board.edit()
                if low:
                    board.low()
                for _ in range(source):
                    board.high()
                self.assertEqual((board.q, board.route), (start, [start]))
                hi, lo = Register("T", q=start >> 1), Register("T", q=start & 1)
                for n in range(1, 13):
                    before = board.q
                    hi.inputs = (0, 1, lo.q, 1 - lo.q)[source]
                    lo.inputs = low
                    sampled = hi.inputs * 2 + lo.inputs
                    self.assertEqual(board.inputs, sampled)
                    hi.tick()
                    lo.tick()
                    board.tick()
                    self.assertEqual(board.q, 2 * hi.q + lo.q)
                    self.assertEqual(board.last, (before, sampled, board.q))
                    self.assertEqual(board.done, n >= 4 and low == 1 and source in (2, 3))
                    self.assertLessEqual(len(board.route), 5)
                    if board.done:
                        self.assertEqual(board.route[0], board.route[-1])
                        self.assertEqual(len(set(board.route)), 4)
                        direction = 1 if source == 2 else -1
                        self.assertEqual(board.q, (start + direction * n) % 4)

    def test_stalls_skips_and_double_backs_give_distinct_hints_without_fake_progress(self):
        board = Tower()
        board.tick()
        self.assertEqual((board.miss, board.route), ("hold", [0]))
        hold = board.advice()
        board.high()
        board.tick()
        self.assertEqual((board.miss, board.route), ("skip", [2]))
        skip = board.advice()
        board.low()
        board.tick()
        board.tick()
        self.assertEqual((board.miss, board.route), ("reverse", [1, 2]))
        reverse = board.advice()
        for n in range(3):
            self.assertEqual(len({tips[n] for mood, tips in (hold, skip, reverse) if mood == "oops"}), 3)
        self.assertIn("Both windows flipped", reverse[1][1])
        self.assertIn("Q0 stayed at 0", skip[1][1])
        self.assertFalse(board.done)
        board.high()
        self.assertEqual((board.q, board.route, board.last, board.miss), (2, [2], None, None))
        self.assertIn("fresh lap from 2", board.advice()[1][0])

    def test_reversal_can_also_come_from_flipping_just_the_right_window(self):
        for start in range(4):
            board = Tower()
            board.q = start
            board.low()
            board.tick()
            board.tick()
            self.assertEqual((board.miss, board.q), ("reverse", start))
            _, (path, changes, _) = board.advice()
            self.assertIn(f"from {start} to {start ^ 1}", path)
            self.assertIn("Only Q0 flipped", changes)

    def test_next_tick_input_can_differ_from_the_one_just_sampled(self):
        board = Tower()
        board.low()
        board.high()
        board.high()
        board.tick()
        self.assertEqual((board.last.inputs, board.inputs), (1, 3))
        board.tick()
        self.assertEqual((board.last.inputs, board.inputs), (3, 1))
        self.assertEqual(board.last.after, 2)
