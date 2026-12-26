"""Verify FPGA programming, clock capture and per-row checks."""

from itertools import product
import unittest

from battery_quest.island.fpga_logic import Board


class FpgaLogic(unittest.TestCase):
    def test_default_and_input_order(self):
        board = Board()
        self.assertEqual((board.inputs, board.draft, board.active, board.live, board.q), (0, 0, 0, 0, 0))
        self.assertFalse(board.dirty)
        self.assertFalse(board.tested)
        for index, row in ((0, 2), (1, 3), (0, 1), (1, 0)):
            board.flip(index)
            self.assertEqual(board.inputs, row)
        self.assertTrue(board.check(0))
        self.assertFalse(Board().tested)

    def test_all_programs_and_input_rows(self):
        for program, row, stored in product(range(16), range(4), range(2)):
            expected = int(f"{program:04b}"[3 - row])
            board = Board(inputs=row, draft=program, q=stored)
            board.load()
            self.assertEqual(board.live, expected)
            self.assertEqual(board.q, stored)
            self.assertFalse(board.dirty)
            board.tick()
            self.assertEqual(board.q, expected)
            self.assertTrue(board.check(program))
            self.assertFalse(board.check(program ^ (1 << row)))

    def test_load_retains_exactly_the_unchanged_checked_rows(self):
        for active, draft, checks in product(range(16), repeat=3):
            tested = {row for row, bit in enumerate(reversed(f"{checks:04b}")) if bit == "1"}
            programs = zip(reversed(f"{active:04b}"), reversed(f"{draft:04b}"), strict=True)
            unchanged = {row for row, (old, new) in enumerate(programs) if old == new}
            retained = tested & unchanged
            board = Board(inputs=2, draft=draft, active=active, q=1, tested=tested)
            board.load()
            self.assertEqual(board.tested, retained)
            self.assertEqual((board.active, board.inputs, board.q), (draft, 2, 1))

    def test_dirty_check_uses_active_and_mistake_requires_retesting(self):
        target = 0b0110
        board = Board()
        self.assertTrue(board.check(target))
        board.flip(0)
        board.edit(2)
        self.assertTrue(board.dirty)
        self.assertFalse(board.check(target))
        self.assertEqual(board.tested, {0, 2})
        self.assertEqual(board.matched(target), {0})
        board.load()
        self.assertEqual((board.live, board.q), (1, 0))
        self.assertEqual(board.tested, {0})
        self.assertEqual(board.matched(target), {0})
        self.assertTrue(board.check(target))
        board.tick()
        board.flip(0)
        self.assertEqual((board.live, board.q), (0, 1))
        self.assertEqual(board.matched(target), {0, 2})

    def test_two_programming_and_checking_routes_reach_xor(self):
        target = 0b0110
        for edits, input_order in (((1, 2), (0, 1, 3, 2)), ((0, 2, 1, 0), (0, 2, 3, 1))):
            with self.subTest(edits=edits):
                board = Board()
                for row in edits:
                    board.edit(row)
                board.load()
                for row in input_order:
                    if board.inputs != row:
                        board.flip(0 if (board.inputs ^ row) == 2 else 1)
                    self.assertEqual(board.inputs, row)
                    self.assertTrue(board.check(target))
                self.assertEqual(board.matched(target), {0, 1, 2, 3})
