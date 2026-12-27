"""Try an alternate rising edge through the real Clock Lab and compare the recorded data."""

from copy import deepcopy
from itertools import permutations
from types import SimpleNamespace
import unittest

from battery_quest.common.console import font
from battery_quest.island import clock_art, clock_copy, clock_lab, clock_trace
from tests.island import test_clock_prediction as prediction

pg = prediction.pg


class ClockCopyCases(unittest.TestCase):
    def test_alternate_inputs_are_always_sampled_from_the_recorded_start(self):
        game = SimpleNamespace(time=1)
        for kind, table in {"D": ("01", "01"), "T": ("01", "10"), "JK": ("0011", "1010")}.items():
            for old, expected in enumerate(table):
                for first, *rest in permutations(range(len(expected))):
                    chip = clock_lab.Register(kind, first, old)
                    chip.tick()
                    trial = clock_copy.Trial(kind, chip.samples[0], 0)
                    self.assertEqual(trial.seen, {first: int(expected[first])})
                    self.assertIsNone(trial.result)
                    for row in rest:
                        trial.choose(game, row)
                        self.assertIsNone(trial.result)
                        self.assertNotIn(row, trial.seen)
                        for _ in range(2):
                            trial.tick(game)
                            self.assertEqual(trial.result, int(expected[row]))
                    self.assertEqual(trial.seen, dict(enumerate(map(int, expected))))
                    self.assertEqual(trial.message()[0], "warm")
                    self.assertEqual(chip.history, [(first, int(expected[first]), expected[first] == "1")])

    def test_replay_separates_predictions_from_the_lamp_goal(self):
        for guess in (0, 1):
            for saved in (0, 1):
                chip = clock_lab.Register("D", saved, guess=guess)
                chip.tick()
                _, line = clock_trace.lesson(chip.samples[0])
                self.assertIn("Goal hit!" if saved else "Goal missed.", line)
                self.assertIn("correctly" if saved == guess else f"guess was {guess}", line)


class ClockCopyPlay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prediction.ClockPredictionPlay.setUpClass()
        cls.addClassCleanup(prediction.ClockPredictionPlay.doClassCleanups)

    def setUp(self):
        p = self.player = prediction.ClockPredictionPlay()
        self.addCleanup(p.doCleanups)
        p.setUp()
        self.game = p.game
        self.key, self.click, self.frame = p.key, p.click, p.frame

    def test_old_jk_edge_survives_two_alternatives_and_a_waiting_guess(self):
        lab = self.player.enter()
        g = self.game
        board = g.snapshot(), g.drafts.path.read_bytes(), g.stage, g.hints
        self.click(clock_lab.TABS[2].center)
        self.frame()
        self.key(pg.K_p)
        self.frame()
        # Set, then flip. The second edge starts at 1 but the live chip now holds 0.
        for code in (pg.K_1, pg.K_3, pg.K_t, pg.K_2, pg.K_3, pg.K_t, pg.K_4):
            self.key(code)
        before = deepcopy(lab.chips)
        self.assertEqual((lab.chip.q, lab.chip.guess), (0, 1))
        self.frame()
        self.key(pg.K_w)
        self.frame()
        replay = lab.replay
        self.key(pg.K_LEFT)
        self.key(pg.K_c)
        self.assertIsNone(replay.trial)  # No copying an unseen column.
        self.frame()
        self.key(pg.K_RIGHT)
        self.frame()
        self.key(pg.K_c)
        self.key(pg.K_t)
        g.c.hit(clock_trace.COLUMNS[0].center)
        trial = replay.trial
        self.assertEqual((trial.sample.number, trial.sample.edge.before, trial.result), (2, 1, None))
        self.frame(.05)
        self.key(pg.K_t, repeat=True)
        self.key(pg.K_t, mod=pg.KMOD_SHIFT)
        self.assertIsNone(trial.result)
        self.key(pg.K_KP2)
        self.key(pg.K_t)
        self.assertEqual((trial.inputs, trial.result), (2, 1))
        self.frame(.34)
        self.click(clock_copy.choices("JK")[0].center)
        self.assertIsNone(trial.result)
        self.click(clock_copy.TICK.center)
        self.assertEqual(trial.result, 1)
        self.assertIn("Different light", trial.message()[1][1])
        self.key(pg.K_2)
        self.key(pg.K_t)
        self.assertEqual(trial.seen, {3: 0, 2: 1, 0: 1, 1: 0})
        self.key(pg.K_SPACE)
        self.assertTrue(trial.revealed)
        self.click(clock_copy.BACK.center)
        self.key(pg.K_ESCAPE)
        g.c.hit(clock_copy.TICK.center)
        self.frame()
        self.assertIs(lab.replay, replay)
        self.assertEqual((replay.index, replay.trial), (1, None))
        self.key(pg.K_ESCAPE)
        self.key(pg.K_t)
        self.frame()
        self.assertEqual(lab.chips, before)
        self.key(pg.K_t)
        self.assertEqual(lab.chip.edge, (3, 0, 1, 1))
        self.assertEqual((g.snapshot(), g.drafts.path.read_bytes(), g.stage, g.hints), board)

    def test_steady_copy_can_select_every_card_without_a_hidden_tick(self):
        lab = self.player.enter(steady=True)
        for tab, kind in enumerate(clock_lab.KINDS):
            self.click(clock_lab.TABS[tab].center)
            self.frame()
            self.key(pg.K_t)
            self.key(pg.K_w)
            self.frame()
            self.click(clock_copy.OPEN.center)
            self.frame()
            trial = lab.replay.trial
            self.assertEqual(trial.kind, kind)
            for row, rect in enumerate(clock_copy.choices(kind)):
                self.click(rect.center)
                self.assertEqual((trial.inputs, trial.result), (row, None))
                self.click(clock_copy.TICK.center)
                self.frame(.05)
                area = self.game.c.screen.subsurface((27, 14, 1226, 756))
                first = pg.image.tobytes(area, "RGB")
                self.frame(1.4)
                self.assertTrue(first == pg.image.tobytes(area, "RGB"))
                for line in trial.message()[1]:
                    self.assertLessEqual(font(30).size(line)[0], clock_art.BUBBLE.w - 46, line)
            self.key(pg.K_ESCAPE)
            self.frame()
            self.key(pg.K_ESCAPE)
            self.frame()
            self.assertEqual(lab.chip.history, [(0, 0, False)])
