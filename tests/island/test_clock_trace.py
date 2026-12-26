"""Walkthrough, history and handoff checks on the live Clock Lab controls."""

from itertools import product
import unittest
from unittest.mock import patch

from tests.island import test_clock_prediction as prediction
from battery_quest.common.console import font
from battery_quest.island import clock_art, clock_lab, clock_trace

pg = prediction.pg


class ClockTraceCases(unittest.TestCase):
    def test_all_three_tables_remember_the_old_bit_even_when_the_target_is_missed(self):
        for kind, table in {"D": ("01", "01"), "T": ("01", "10"), "JK": ("0011", "1010")}.items():
            for old, inputs in enumerate(table):
                for value, digit in enumerate(inputs):
                    for guess in (None, 0, 1):
                        chip = clock_lab.Register(kind, value, old, guess=guess)
                        chip.tick()
                        first = chip.samples[0]
                        self.assertEqual(first.edge, (value, old, int(digit), guess))
                        self.assertEqual((first.number, first.target, first.hit), (1, 1, digit == "1"))
                        chip.inputs ^= 1
                        chip.tick()
                        self.assertEqual(chip.samples[-1].edge.before, int(digit))
                        self.assertEqual(chip.samples[0], first)

    def test_every_jk_solution_keeps_its_targets_after_extra_ticks_and_rollover(self):
        solutions = 0
        for plan in product(range(4), repeat=4):
            chip = clock_lab.Register("JK")
            for value in plan:
                chip.inputs = value
                chip.tick()
            if chip.done:
                solutions += 1
                chip.tick()
                column = clock_trace.Replay(chip, 0)
                chip.tick()
                self.assertEqual([s.number for s in chip.samples], [2, 3, 4, 5, 6])
                self.assertEqual([s.target for s in column.samples], [1, 1, 0, 1, None])
                self.assertIsNone(chip.samples[-1].target)
                self.assertEqual(column.samples[0].edge.inputs, plan[0])
        self.assertEqual(solutions, 16)


class ClockTracePlay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prediction.ClockPredictionPlay.setUpClass()
        cls.addClassCleanup(prediction.ClockPredictionPlay.doClassCleanups)

    def setUp(self):
        p = self.player = prediction.ClockPredictionPlay()
        self.addCleanup(p.doCleanups)
        p.setUp()
        self.key, self.click, self.frame = p.key, p.click, p.frame
        self.game, self.app = p.game, p.app

    def test_review_misses_cannot_tick_the_chip_or_change_a_new_guess(self):
        lab = self.player.enter()
        g = self.game
        before = g.snapshot(), g.drafts.path.read_bytes()
        self.key(pg.K_w)
        self.assertIsNone(lab.replay)
        self.key(pg.K_p)
        self.frame()
        self.key(pg.K_1)
        for guess in (pg.K_3, pg.K_4, pg.K_4):
            self.key(guess)
            self.key(pg.K_t)
        self.key(pg.K_1)
        self.key(pg.K_3)
        self.frame()
        self.click(clock_trace.OPEN.center)
        self.key(pg.K_t)
        self.key(pg.K_ESCAPE)
        g.c.hit(clock_lab.TICK.center)
        self.frame()
        replay = lab.replay
        self.assertEqual(replay.index, 2)
        self.assertEqual([s.edge.after for s in replay.samples], [1, 1, 1])
        self.assertEqual([s.hit for s in replay.samples], [True, True, False])
        self.assertEqual(replay.samples[-1].target, 0)
        self.click(clock_trace.COLUMNS[0].center)
        self.frame(.04)
        self.assertEqual(replay.index, 0)
        self.assertEqual(replay.samples[0].edge, (1, 0, 1, 0))
        self.click(clock_art.BUBBLE.center)
        self.assertTrue(replay.revealed)
        self.key(pg.K_RIGHT)
        self.assertFalse(replay.revealed)
        self.assertEqual(replay.index, 1)
        for key in (pg.K_1, pg.K_t, pg.K_r, pg.K_p, pg.K_f):
            self.key(key)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_t)
        self.frame()
        self.assertIsNone(lab.replay)
        self.assertEqual((g.mode, lab.predicting, lab.chip.inputs, lab.chip.guess), ("clock_lab", True, 0, 0))
        self.assertEqual(lab.chip.samples, list(replay.samples))
        self.assertEqual((g.snapshot(), g.drafts.path.read_bytes()), before)
        self.key(pg.K_t)
        self.assertEqual((lab.chip.q, lab.chip.matched), (0, 3))

    def test_steady_review_survives_a_visit_to_the_same_datasheet(self):
        lab = self.player.enter(steady=True)
        self.key(pg.K_RIGHT)
        self.frame()
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.key(pg.K_t)
        self.key(pg.K_w)
        self.frame(.05)
        self.assertEqual(lab.replay.samples[1].edge, (1, 1, 0, None))
        screen = self.game.c.screen.subsurface((27, 14, 1226, 756))
        before = pg.image.tobytes(screen, "RGB")
        self.frame(1.5)
        self.assertTrue(pg.image.tobytes(screen, "RGB") == before)
        self.click(clock_trace.BACK.center)
        self.frame()
        self.key(pg.K_ESCAPE)
        self.frame()
        self.key(pg.K_c)
        self.frame()
        self.assertIs(self.game.clock_lab, lab)
        self.assertEqual((lab.chip.kind, lab.chip.q, len(lab.chip.samples)), ("T", 0, 2))
        self.key(pg.K_ESCAPE)
        self.frame()
        self.key(pg.K_ESCAPE)
        self.frame()
        self.click((837, 35))
        self.frame()
        self.key(pg.K_c)
        self.frame()
        self.assertEqual(self.game.mode, "clock_lab")
        self.assertFalse(any(c.samples for c in self.game.clock_lab.chips))

    def test_no_prediction_spoilers_and_one_large_line_per_thought(self):
        lab = self.player.enter()
        self.key(pg.K_p)
        self.frame()
        self.key(pg.K_1)
        self.key(pg.K_3)
        with patch.object(self.game.c, "text", wraps=self.game.c.text) as labels:
            self.frame(.1)
        contents = [call.args[0] for call in labels.call_args_list]
        self.assertIn("Next Q", contents)
        self.assertNotIn("Saved Q", contents)
        self.assertNotIn(clock_trace.OPEN, [rect for rect, _ in self.game.c.targets])
        self.key(pg.K_t)
        self.key(pg.K_w)
        self.frame(.05)
        self.key(pg.K_SPACE)
        with patch.object(self.game.c, "text", wraps=self.game.c.text) as labels:
            self.frame(.1)
        lines = [call.args for call in labels.call_args_list if call.args[2] in (653, 693)]
        self.assertEqual(len(lines), 2)
        self.assertIn("guess was 0", lines[1][0])
        self.assertTrue(all(args[3] >= 28 for args in lines))
        for chip in lab.chips:
            for row in range(1 << len(chip.kind)):
                chip.inputs = row
                chip.tick()
                _, text = lab.message(chip)
                for line in (*text, clock_trace.lesson(chip.samples[-1])[1]):
                    self.assertLessEqual(font(30).size(line)[0], clock_art.BUBBLE.w - 46, line)
