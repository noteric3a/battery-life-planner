"""Test next-Q prediction through the real clock lab without touching a circuit."""

import unittest
from unittest.mock import patch

from battery_quest.common.console import MINT
from battery_quest.island import clock_lab, clock_prediction as prediction
from battery_quest.island.island_art import DEEP
from tests.island import test_clock_lab as clock_play

pg = clock_play.pg


class ClockPredictionPlay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        clock_play.ClockPlay.setUpClass()
        cls.addClassCleanup(clock_play.ClockPlay.doClassCleanups)

    def setUp(self):
        self.route = clock_play.ClockPlay()
        self.addCleanup(self.route.doCleanups)
        self.route.setUp()
        self.game, self.app = self.route.g, self.route.app
        self.key, self.click = self.route.key, self.route.p.click

    def frame(self, seconds=.2):
        self.app.advance(seconds)
        self.app.draw()

    def enter(self, steady=False):
        g = self.game
        self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
        g.begin(40)
        self.route.p.place_wires(40, alternate=True)
        self.frame()
        self.click((837, 35))
        self.frame()
        self.assertEqual(g.mode, "sheet")
        self.key(pg.K_c)
        self.frame()
        self.assertEqual(g.mode, "clock_lab")
        return g.clock_lab

    def rendered_cells(self, seconds):
        with patch.object(clock_lab, "storage_cell", wraps=clock_lab.storage_cell) as cell:
            self.frame(seconds)
        return cell.call_args.args[4:6]

    def test_toggle_edges_animate_the_actual_sample_before_previewing_the_next(self):
        lab = self.enter()
        for tab in (1, 2):
            with self.subTest(chip=tab):
                self.click(clock_lab.TABS[tab].center)
                self.app.draw()
                self.key(pg.K_1)
                if tab == 2:
                    self.key(pg.K_2)
                for before, captured in ((0, 1), (1, 0)):
                    self.assertEqual(lab.chip.q, before)
                    self.key(pg.K_t)
                    values, phase = self.rendered_cells(.085)
                    self.assertIsNotNone(phase)
                    self.assertEqual(values, (captured, captured))
                    self.assertEqual(lab.chip.edge, (lab.chip.inputs, before, captured, None))
                    self.assertEqual(self.rendered_cells(.53), ((1 - captured, captured), None))

    def test_wrong_guess_still_captures_matches_and_clears_when_input_changes(self):
        lab = self.enter()
        g, chip = self.game, lab.chip
        before = g.snapshot(), g.bits.copy(), g.stage, g.hints, g.past.copy(), g.drafts.path.read_bytes()
        self.key(pg.K_p)
        self.key(pg.K_3)  # The guess buttons have not appeared yet.
        self.assertIsNone(chip.guess)
        self.assertEqual(self.rendered_cells(.12), ((None, 0), None))
        self.key(pg.K_1)
        self.frame()
        self.assertEqual(g.c.screen.get_at((985, 310)), pg.Color(DEEP))
        self.key(pg.K_4, repeat=True)
        self.key(pg.K_4, mod=pg.KMOD_CTRL)
        self.assertIsNone(chip.guess)
        self.key(pg.K_KP3)
        self.assertEqual((chip.guess, chip.q, chip.matched, chip.history), (0, 0, 0, []))
        self.key(pg.K_t)
        self.assertEqual((chip.edge, chip.q, chip.matched, chip.guess), ((1, 0, 1, 0), 1, 1, None))
        with patch.object(g.c, "text", wraps=g.c.text) as labels:
            self.frame(.2)
        self.assertIn("Your guess differed", [call.args[0] for call in labels.call_args_list])
        self.assertEqual(g.c.screen.get_at((985, 310)), pg.Color(MINT))
        self.click(prediction.GUESSES[1].center)
        self.frame()
        self.assertEqual(g.c.screen.get_at((985, 310)), pg.Color(DEEP))
        self.click(clock_lab.TICK.center)
        self.assertEqual((chip.edge, chip.matched), ((1, 1, 1, 1), 2))
        self.key(pg.K_t)  # Predict remains optional even when the drawer is on.
        self.assertEqual((chip.edge, chip.matched), ((1, 1, 1, None), 2))
        self.key(pg.K_4)
        self.key(pg.K_1)
        self.assertEqual((chip.guess, chip.edge, chip.q), (None, None, 1))
        self.key(pg.K_3)
        self.key(pg.K_p)
        self.assertIsNone(chip.guess)
        self.assertEqual(self.rendered_cells(.2), ((0, 1), None))
        self.assertEqual(g.c.screen.get_at((985, 274)), pg.Color(MINT))
        self.key(pg.K_ESCAPE)
        self.frame()
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), g.bits, g.stage, g.hints, g.past, g.drafts.path.read_bytes()), before)

    def test_jk_prediction_uses_previous_q_from_both_directions_in_steady_motion(self):
        lab = self.enter(steady=True)
        self.click(prediction.PREDICT.center)
        self.frame()
        self.click(clock_lab.TABS[2].center)
        self.key(pg.K_4)
        self.assertIsNone(lab.chip.guess)
        self.frame()
        chip = lab.chip
        self.click((215, 293))
        self.click((215, 367))
        self.assertEqual(chip.inputs, 3)
        for expected in (1, 0):
            self.click(prediction.GUESSES[expected].center)
            self.click(clock_lab.TICK.center)
            self.assertEqual(chip.edge, (3, 1 - expected, expected, expected))
            self.assertEqual(self.rendered_cells(.1), ((None, expected), None))
            area = self.game.c.screen.subsurface(prediction.COMPARE)
            first = pg.image.tobytes(area, "RGB")
            self.frame(.75)
            self.assertEqual(pg.image.tobytes(area, "RGB"), first)
        self.key(pg.K_r)
        self.key(pg.K_4)
        self.assertEqual((lab.chip.q, lab.chip.guess, lab.chip.history), (0, None, []))
