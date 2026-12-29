"""Practice clocks never touch the live trip, even across page changes and retries."""

from copy import deepcopy
from itertools import product
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from battery_quest.island import deck_guide, ferry_trial as trial, signal_deck, workshop_counter as counter
from tests.island import test_fpga_entry as entry

pg = entry.pg


def program(table, start):
    board = counter.Counter(start)
    for row, pair in enumerate(table):
        for column, mask in enumerate((2, 1)):
            if pair & mask:
                board.edit(row, column)
    board.load()
    return board


class TwoPracticeFerries(unittest.TestCase):
    def test_every_program_and_start_follows_its_own_old_row_without_restarting_on_repeats(self):
        for start in range(4):
            loops = 0
            for table in product(range(4), repeat=4):
                live = program(table, start)
                for row in range(4):
                    live.edit(row, row % 2)
                chip, draft = program(table, start), program(live.draft, start)
                preview = trial.RouteTrial(SimpleNamespace(time=1), live, None)
                for tick in range(1, 5):
                    chip.tick()
                    draft.tick()
                    preview.advance()
                    self.assertEqual(tuple(path[-1] for path in preview.trips), (chip.q, draft.q))
                    self.assertEqual(tuple(map(len, preview.trips)), (tick + 1, tick + 1))
                loops += chip.done
                self.assertEqual(trial._loop(preview.trips[0]), chip.done)
                self.assertEqual(trial._loop(preview.trips[1]), draft.done)
                self.assertEqual(live.route, [start])
                self.assertTrue(live.dirty)
            self.assertEqual(loops, 6)

    def test_unreachable_changes_and_a_late_split_are_not_announced_as_inevitable(self):
        board = counter.Counter()
        board.edit(3, 1)
        page = trial.RouteTrial(SimpleNamespace(time=0), board, None)
        self.assertIn("Will", page.explain()[1])
        for _ in range(4):
            page.advance()
        self.assertEqual(page.trips, ((0,) * 5,) * 2)
        self.assertEqual(page.explain()[0], "think")

        board = program((1, 2, 3, 0), 0)
        board.edit(3, 1)
        page = trial.RouteTrial(SimpleNamespace(time=0), board, None)
        for _ in range(3):
            page.advance()
            self.assertEqual(page.trips[0], page.trips[1])
            self.assertIsNone(page.first_split)
        page.advance()
        self.assertIn("Only the chip", page.explain()[1])
        self.assertEqual(page.trips, ((0, 1, 2, 3, 0), (0, 1, 2, 3, 1)))
        self.assertEqual(page.first_split, 4)
        page.previous()
        self.assertEqual(page.trips[0], page.trips[1])
        self.assertIsNone(page.first_split)
        page.advance()
        self.assertTrue(trial._loop(page.trips[0]))
        self.assertEqual(page.first_split, 4)

    def test_dirty_tick_speaks_about_the_observation_even_when_the_live_plan_wins(self):
        board = counter.Counter()
        board.edit(0, 1)
        board.tick()
        self.assertIn("stayed at 00", board.advice()[1][0])
        board = program((2, 3, 1, 0), 0)
        board.edit(0, 0)
        for _ in range(4):
            board.tick()
        self.assertTrue(board.closed and board.dirty and board.done)
        mood, clues = board.advice()
        self.assertEqual(mood, "cheer")
        self.assertIn("draft", clues[0])


class TrialJourney(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        entry.FPGAEntry.setUpClass()
        cls.addClassCleanup(entry.FPGAEntry.doClassCleanups)

    def setUp(self):
        run = self.run_game = entry.FPGAEntry()
        self.addCleanup(run.doCleanups)
        run.setUp()
        self.frame, self.key, self.click = run.frame, run.key, run.click
        self.frame(.5)
        for key in (pg.K_f, pg.K_w, pg.K_2):
            self.key(key)
            self.frame(.5)
        self.c = run.game.c
        self.y = run.game.deck.workshop
        self.board = self.y.board

    def snapshot(self):
        return (deepcopy(vars(self.board)), self.y.clue, self.y.revealed, self.y.started,
                self.y.since, self.y.reward_at, self.y.badges.copy(), self.y.unsaved,
                self.y.path.read_bytes() if self.y.path.exists() else None, self.run_game.map_state())

    def test_no_inputs_leak_between_test_run_and_ferry_and_only_a_real_trip_earns_a_badge(self):
        self.click(counter.DRAFT[0][1].center)
        self.key(pg.K_l)
        for key in (pg.K_3, pg.K_5, pg.K_6, pg.K_h, pg.K_SPACE):
            self.key(key)
        self.frame()
        before = self.snapshot()
        self.click(trial.TEST_RUN.center)
        self.key(pg.K_t)
        self.click(counter.LOAD.center)
        self.frame(.3)
        self.assertEqual(self.run_game.app.transition.scene, ("fpga", trial.RouteTrial.scene))
        page = self.y.replay
        self.assertEqual(page.step, 0)
        self.key(pg.K_t, repeat=True)
        self.key(pg.K_RIGHT, mod=pg.KMOD_CTRL)
        self.assertEqual(page.step, 0)
        self.click(trial.STEP.center)
        self.frame(.5)
        self.key(pg.K_RIGHT)
        self.frame(.5)
        self.assertEqual(page.trips, ((0, 1, 0), (0, 1, 2)))
        self.assertIn("row 01", page.explain()[1])
        self.click(trial.PREVIOUS.center)
        self.assertEqual(page.step, 1)
        self.click(trial.RESTART.center)
        self.assertEqual(page.trips, ((0,), (0,)))
        for key in (pg.K_KP_ENTER, pg.K_t, pg.K_RIGHT, pg.K_RETURN, pg.K_t):
            self.key(key)
            self.frame(.5)
        self.assertEqual(page.step, 4)
        self.assertIn("draft made a full loop", page.explain()[1])
        for key in (pg.K_1, pg.K_8, pg.K_h, pg.K_l):
            self.key(key)
        self.assertEqual(self.snapshot(), before)
        self.click(signal_deck.BACK.center)
        self.key(pg.K_l)
        self.click(counter.TICK.center)
        self.frame(.06)
        self.click(signal_deck.BACK.center)
        self.assertIsNone(self.y.replay)
        self.assertIs(self.y.board, self.board)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.y.path.exists())
        self.key(pg.K_l)
        for _ in range(4):
            self.key(pg.K_t)
        self.frame(.5)
        self.assertTrue(self.board.done)
        self.assertTrue(self.y.path.exists())
        earned = self.snapshot()
        self.key(pg.K_v)
        self.frame(.3)
        self.key(pg.K_t)
        self.key(pg.K_v)
        self.frame(.3)
        self.assertEqual(self.snapshot(), earned)

    def test_both_ships_animate_only_forward_and_with_motion_enabled(self):
        area = pg.Rect(75, 170, 1130, 407)
        read, saved = (103, 267), (205, 267)

        def sample(dt):
            self.frame(dt)
            return pg.image.tobytes(self.c.screen.subsurface(area), "RGB")

        for steady in (False, True):
            self.run_game.app.settings["reduced_motion"] = self.c.reduced_motion = steady
            self.key(pg.K_v)
            self.frame(.5)
            self.key(pg.K_t)
            edge = sample(.07)
            self.assertEqual(self.c.screen.get_at(read), pg.Color(trial.SEA if steady else trial.READ_COLOR))
            self.assertEqual(self.c.screen.get_at(saved), pg.Color(trial.SEA))
            self.assertEqual(edge == sample(.23), steady)
            self.assertEqual(self.c.screen.get_at(read), pg.Color(trial.SEA))
            self.assertEqual(self.c.screen.get_at(saved), pg.Color(trial.SEA if steady else trial.CAPTURE_COLOR))
            self.key(pg.K_LEFT)
            self.assertEqual(sample(.07), sample(.23))
            self.key(pg.K_ESCAPE)
            self.frame(.5)
        self.assertFalse(self.y.path.exists())

    def test_last_tick_shows_each_departure_when_both_ferries_finish_at_the_same_stop(self):
        # Both plans repeat 00 too early, but they get there from different rows.
        for key in (pg.K_2, pg.K_l, pg.K_1, pg.K_2):
            self.key(key)
        before = self.snapshot()
        self.key(pg.K_v)
        self.frame(.5)

        def labels():
            with patch.object(trial, "center", wraps=trial.center) as text:
                self.frame(.56)
            return {pos: label for _, label, pos, *_ in (call.args for call in text.call_args_list)}

        for _ in range(4):
            self.key(pg.K_t)
            self.frame(.55)
        seen = labels()
        self.assertEqual(self.y.replay.trips, ((0, 1, 0, 1, 0), (0, 2, 0, 2, 0)))
        self.assertEqual((seen[140, 313], seen[242, 313]), ("01", "00"))
        self.assertEqual((seen[140, 524], seen[242, 524]), ("10", "00"))
        self.assertEqual((seen[191, 247], seen[191, 458]), ("Check path", "Check path"))
        self.key(pg.K_LEFT)
        seen = labels()
        self.assertEqual((seen[140, 313], seen[242, 313]), ("00", "01"))
        self.assertEqual((seen[140, 524], seen[242, 524]), ("00", "10"))
        for _ in range(3):
            self.key(pg.K_LEFT)
            self.frame(.5)
        self.assertEqual(labels()[191, 266], "Start")
        self.assertNotIn((140, 313), labels())
        self.key(pg.K_t)
        self.frame(.5)
        self.key(pg.K_r)
        self.assertNotIn((242, 524), labels())
        self.assertEqual(self.snapshot(), before)

    def test_both_split_marks_survive_reunion_and_clear_when_the_tick_leaves_the_history(self):
        # The two routes visit the ports in opposite order and rejoin at 10 and 00.
        for key in (pg.K_2, pg.K_3, pg.K_5, pg.K_6, pg.K_l, pg.K_1, pg.K_3, pg.K_5, pg.K_7):
            self.key(key)
        before = self.snapshot()
        self.key(pg.K_v)
        self.frame(.5)
        page = self.y.replay
        x = trial.DOCKS[1] - 48
        corners = ((x, 228), (x, 439))

        def marked():
            return [self.c.screen.get_at(pos) == pg.Color(trial.SUN) for pos in corners]

        self.assertEqual(marked(), [False, False])
        for expected in (False, True, False, True):
            self.key(pg.K_t)
            self.frame(.6)
            self.assertEqual(page.trips[0][-1] == page.trips[1][-1], expected)
            self.assertEqual(page.first_split, 1)
            self.assertEqual(marked(), [True, True])
        self.assertTrue(all(trial._loop(path) for path in page.trips))
        for _ in range(4):
            self.key(pg.K_LEFT)
            self.frame(.4)
        self.assertEqual(marked(), [False, False])
        self.key(pg.K_t)
        self.frame(.5)
        self.assertEqual(marked(), [True, True])
        self.key(pg.K_r)
        self.frame(.5)
        self.assertEqual(marked(), [False, False])
        self.assertEqual(self.snapshot(), before)

    def test_closing_test_run_marks_the_first_split_in_the_draft_without_touching_the_ferry(self):
        # Loaded 00→10→11→01→00. Drafts differ at 01 and 10, with 01 edited last.
        for key in (pg.K_1, pg.K_5, pg.K_6, pg.K_8, pg.K_l, pg.K_5, pg.K_4):
            self.key(key)
        before = self.snapshot()
        self.run_game.app.settings["reduced_motion"] = self.c.reduced_motion = True

        def marked(row):
            left, right = counter.DRAFT[row]
            point = left.union(right).inflate(10, 6).topleft
            return self.c.screen.get_at(point) == pg.Color(trial.SUN)

        self.key(pg.K_v)
        self.frame(.5)
        self.key(pg.K_t)
        self.frame(.5)
        self.key(pg.K_ESCAPE)
        self.frame(.5)
        self.assertFalse(any(marked(row) for row in range(4)))

        self.click(trial.TEST_RUN.center)
        self.frame(.5)
        for _ in range(3):
            self.key(pg.K_t)
            self.frame(.5)
        self.assertEqual(self.y.replay.trips, ((0, 2, 3, 1), (0, 2, 1, 1)))
        self.click(signal_deck.BACK.center)
        self.frame(.5)
        self.assertEqual([marked(row) for row in range(4)], [False, False, True, False])
        self.assertEqual(self.snapshot(), before)

        self.key(pg.K_3)
        self.frame(.5)
        self.assertFalse(any(marked(row) for row in range(4)))
        # Keep the changed turn and repair other rows to finish via a different loop.
        self.key(pg.K_8)
        self.key(pg.K_l)
        for _ in range(4):
            self.key(pg.K_t)
        self.frame(.5)
        self.assertEqual(self.board.route, [0, 2, 1, 3, 0])
        self.assertTrue(self.board.done and self.y.path.exists())

    def test_first_hint_shows_the_repeat_before_pip_points_out_the_departure_row(self):
        for key in (pg.K_1, pg.K_l, pg.K_t, pg.K_t):
            self.key(key)
        self.assertEqual(self.board.route, [0, 2, 0])
        with patch.object(deck_guide, "hover", wraps=deck_guide.hover) as hover:
            self.frame(.5)
            hover.assert_not_called()
            for clue in (1, 2):
                self.key(pg.K_h)
                self.frame(.5)
                self.assertEqual(self.y.clue, clue)
                self.assertEqual(hover.call_args.args[1], counter.DRAFT[2][0].centery)
        self.assertEqual(self.board.draft, (2, 0, 0, 0))
        self.assertFalse(self.y.path.exists())
