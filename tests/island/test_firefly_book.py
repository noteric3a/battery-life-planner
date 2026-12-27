"""Travel between starting lights without mistaking a repeated test for a new one."""

from itertools import product
import unittest
from unittest.mock import patch

from battery_quest.island import firefly_book as book, workshop, workshop_firefly as fire
from tests.island import test_fpga_entry as entry


pg = entry.pg


def run_rows(board, rows):
    for row in rows:
        for mask in (2, 1):
            if (row ^ board.inputs) & mask:
                board.change(mask)
        board.tick()


class StartingLight(unittest.TestCase):
    def test_a_repeat_can_reach_either_column_without_recording_an_extra_box(self):
        for rows, target, crossing in (((0, 1, 3, 1, 2, 3), 1, 3),
                                       ((3, 0, 1, 3, 3, 3, 2), 0, 3)):
            b = fire.Firefly()
            run_rows(b, rows)
            self.assertFalse(b.done)
            self.assertEqual(b.q, 1 - target)
            self.assertTrue(all((row, b.q) in b.seen for row in range(4)))
            self.assertIn(f"Start {fire.LIGHT[b.q]} is full", b.advice()[1][0])
            seen = b.seen.copy()
            run_rows(b, [crossing])
            self.assertEqual((b.q, b.seen, b.last.fresh), (target, seen, False))
            self.assertEqual(b.advice()[0], "lantern")
            self.assertIn(fire.LIGHT[target], b.advice()[1][0])

    def test_flags_require_the_exact_pair_and_start_in_any_order(self):
        # Every two-test prefix, every flag, then any other test or useful repeat.
        for a, b, row, start, other in product(range(4), range(4), range(4), range(2), range(4)):
            board = fire.Firefly()
            run_rows(board, [a, b])
            before = (board.q, board.inputs, board.last, board.seen.copy())
            key = row, start
            board.mark(key)
            self.assertEqual((board.q, board.inputs, board.last, board.seen), before)
            if key in board.seen:
                self.assertIsNone(board.flag)
                continue
            self.assertEqual(board.flag, key)
            if start != board.q:
                self.assertIn("flag", board.advice()[1][0])
            hit = (other, board.q) == key
            run_rows(board, [other])
            self.assertEqual(board.found, hit)
            self.assertEqual(board.flag, None if hit else key)
            if not hit:
                if board.q != start:
                    # Flip gets to the required start without sampling that start.
                    run_rows(board, [3])
                self.assertEqual(board.flag, key)
                run_rows(board, [row])
                self.assertTrue(board.found)
                self.assertIsNone(board.flag)
            self.assertIn(key, board.seen)
            self.assertIn("Flag reached", board.advice()[1][0])


class FieldBookJourney(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        entry.FPGAEntry.setUpClass()
        cls.addClassCleanup(entry.FPGAEntry.doClassCleanups)

    def setUp(self):
        r = self.r = entry.FPGAEntry()
        self.addCleanup(r.doCleanups)
        r.setUp()
        self.key, self.click, self.frame = r.key, r.click, r.frame
        self.frame(.6)
        for key in (pg.K_f, pg.K_w, pg.K_6):
            self.key(key)
            self.frame(.6)
        self.y = r.game.deck.workshop
        self.b = self.y.board

    def stored(self):
        b, y = self.b, self.y
        return (b.inputs, b.q, b.edited, b.last, b.seen.copy(), b.done, y.badges.copy(), y.unsaved,
                y.path.read_bytes() if y.path.exists() else None, self.r.map_state())

    def test_see_only_observed_results_and_no_hidden_click_can_set_a_marker(self):
        y, b = self.y, self.b
        self.key(pg.K_j)
        self.key(pg.K_t)
        self.key(pg.K_v)
        self.click(workshop.REPLAY.center)
        self.assertIsNone(y.replay)
        self.frame()
        before = self.stored()
        self.click(workshop.REPLAY.center)
        self.key(pg.K_ESCAPE)
        self.click(fire.TICK.center)
        with patch.object(book, "lane", wraps=book.lane) as render:
            self.frame(.6)
        self.assertEqual(self.r.app.transition.scene, ("fpga", book.FieldBook.scene))
        self.assertEqual([call.args[2:4] for call in render.call_args_list], [(0, 1), (1, None)])
        p = y.replay
        self.assertEqual(p.row, 2)
        self.assertIsNone(b.rule(2))
        self.click(book.PAIRS[0].center)
        # The previous Replay button would become a Flag button.
        self.click(book.ACTIONS[0].center)
        self.click(book.ARROWS[1].center)
        self.key(pg.K_b)
        self.assertEqual((p.row, p.replaying, b.flag), (0, None, None))
        self.assertIs(y.replay, p)
        self.frame(.2)
        self.key(pg.K_LEFT)
        self.key(pg.K_a)
        self.assertIsNone(b.flag)
        self.assertEqual(p.row, 3)
        self.frame()
        self.click(book.ARROWS[1].center)
        self.frame()
        self.assertEqual(p.row, 0)
        self.click(book.ACTIONS[0].center)
        self.key(pg.K_t)
        self.click(fire.K.center)
        self.frame(.6)
        self.assertEqual(b.flag, (0, 0))
        self.assertEqual(self.stored(), before)
        self.assertIsNone(y.replay)
        self.key(pg.K_v)
        self.frame()
        self.assertEqual(y.replay.row, 0)
        self.key(pg.K_b)
        self.frame()
        self.assertEqual(b.flag, (0, 1))
        self.key(pg.K_v)
        self.frame()
        self.key(pg.K_b)
        self.frame()
        self.assertIsNone(b.flag)
        self.assertEqual(self.stored(), before)

    def test_book_replays_only_the_selected_result_without_ticking(self):
        self.key(pg.K_j)
        self.key(pg.K_k)
        self.key(pg.K_t)
        self.key(pg.K_t)
        self.frame(.5)
        before = self.stored()
        self.key(pg.K_v)
        self.frame(.5)
        p = self.y.replay
        self.assertIn("Flip", p.explain()[1])
        c = self.r.game.c

        def pixels(y):
            return pg.image.tobytes(c.screen.subsurface((662, y - 70, 155, 140)), "RGB")

        for steady in (False, True):
            self.r.app.settings["reduced_motion"] = c.reduced_motion = steady
            self.click(book.ACTIONS[1].center)
            self.frame(.64)
            during = [pixels(r.centery) for r in book.ACTIONS]
            self.frame(.8)
            after = [pixels(r.centery) for r in book.ACTIONS]
            self.assertEqual(during[0], after[0])
            self.assertEqual(during[1] == after[1], steady)
            self.assertIn("on to off", p.explain()[1])
        for key in "jktr":
            self.key(ord(key))
        self.key(pg.K_a)
        self.assertIn("off to on", p.explain()[1])
        self.key(pg.K_ESCAPE)
        self.frame()
        self.assertEqual(self.stored(), before)
        self.assertIsNone(self.b.flag)

    def test_flag_and_replay_cannot_complete_the_eighth_case(self):
        b, y = self.b, self.y
        for command in ("t", "kt", "jkt", "jt", "jt", "jkt", "jt"):
            for key in command:
                self.key(ord(key))
        self.frame(.6)
        self.assertEqual((b.inputs, b.q, len(b.seen)), (3, 1, 7))
        self.key(pg.K_v)
        self.frame()
        self.key(pg.K_a)
        self.frame()
        self.assertFalse(b.done or y.path.exists())
        self.key(pg.K_b)
        self.frame()
        self.assertEqual(b.flag, (3, 1))
        self.assertFalse(b.done or y.path.exists())
        self.click(fire.TICK.center)
        self.frame(.6)
        self.assertIsNone(b.flag)
        self.assertTrue(b.done)
        self.assertEqual(workshop.read_badges(y.path), {y.page})
        stored = self.stored()
        self.key(pg.K_v)
        self.frame()
        self.key(pg.K_b)
        self.frame()
        self.key(pg.K_KP_ENTER)
        self.key(pg.K_RETURN)
        self.frame(.5)
        self.assertEqual(self.stored(), stored)
        self.assertIs(y.board, b)
        self.key(pg.K_r)
        self.frame()
        self.assertIsNone(y.board.flag)
        self.assertEqual(y.board.seen, {})
        self.assertEqual(workshop.read_badges(y.path), {y.page})
