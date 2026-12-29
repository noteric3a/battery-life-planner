"""Use Clock Lab controls only after their chip has been painted."""

import unittest
from unittest.mock import patch

from battery_quest.common.console import font
from battery_quest.island import clock_lab, clock_prediction
from tests.island import test_clock_lab as clock_play

pg = clock_play.pg


class ClockLabHandoff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        clock_play.ClockPlay.setUpClass()
        cls.addClassCleanup(clock_play.ClockPlay.doClassCleanups)

    def setUp(self):
        self.player = clock_play.ClockPlay()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()
        self.app, self.g = self.player.app, self.player.g
        self.key = self.player.key

    def frame(self):
        self.app.advance(.08)
        self.app.draw()

    def mouse(self, pos):
        """Send a complete click without drawing between inputs."""
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
        for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.app.event(pg.event.Event(kind, pos=pos, button=1))

    def open_lab(self, steady):
        self.app.settings["reduced_motion"] = self.g.c.reduced_motion = steady
        self.g.begin(40)
        self.g.teach()
        self.frame()
        self.key(pg.K_d)
        self.frame()
        while self.g.sheet_module.label != "D flip-flop":
            self.key(pg.K_DOWN)
        self.frame()
        self.key(pg.K_c)
        self.frame()
        self.assertEqual(self.g.mode, "clock_lab")
        return self.g.clock_lab

    def campaign_state(self):
        g = self.g
        return g.snapshot(), g.example.bits.copy(), g.past.copy(), g.drafts.boards.copy()

    def test_practice_title_and_arrow_shortcut_fit_before_predict(self):
        self.open_lab(True)
        positions = {}
        c = self.g.c
        draw_text, draw_center = c.text, clock_lab.center

        def record_title(label, x, y, size, color, pixel=False, width=None):
            if label == "Clock practice":
                positions["title"] = x + font(size, pixel).size(label)[0]
            return draw_text(label, x, y, size, color, pixel, width)

        def record_shortcut(canvas, label, point, size, *args):
            if label == "Left / Right":
                bounds = pg.Rect((0, 0), font(size).size(label))
                bounds.center = point
                positions["arrows"] = bounds
            return draw_center(canvas, label, point, size, *args)

        with patch.object(c, "text", record_title), patch.object(clock_lab, "center", record_shortcut):
            self.frame()
        self.assertLessEqual(positions["title"] + 12, positions["arrows"].left)
        self.assertLessEqual(positions["arrows"].right + 10, clock_prediction.PREDICT.left)

    def test_clicks_on_the_painted_d_switch_and_tick_cannot_clock_unpainted_jk(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                lab = self.open_lab(steady)
                before = self.campaign_state()
                old_switch = (242, 329)
                self.assertTrue(any(rect.collidepoint(old_switch) for rect, _ in self.g.c.targets))
                self.mouse(clock_lab.TABS[2].center)
                self.mouse(old_switch)
                self.mouse(clock_lab.TICK.center)
                self.assertEqual((lab.index, lab.chip.inputs, lab.chip.q, lab.chip.history), (2, 0, 0, []))

                self.frame()
                self.mouse(old_switch)
                self.assertEqual(lab.chip.inputs, 0)
                self.mouse((242, 293))  # J is now visibly available.
                self.mouse(clock_lab.TICK.center)
                self.assertEqual(lab.chip.history, [(2, 1, True)])
                self.assertFalse(lab.chips[0].history)
                self.assertEqual(self.campaign_state(), before)

    def test_new_chip_keys_wait_for_paint_without_delaying_deliberate_actions(self):
        lab = self.open_lab(False)
        self.key(pg.K_RIGHT)
        self.frame()
        # Switching and ticking the already painted T chip needs no intermediate frame.
        self.key(pg.K_KP1)
        self.key(pg.K_t)
        t = lab.chip
        self.assertEqual((t.kind, t.inputs, t.q, t.history), ("T", 1, 1, [(1, 1, True)]))
        self.key(pg.K_LEFT)
        self.frame()
        self.mouse(clock_prediction.PREDICT.center)
        self.frame()

        self.key(pg.K_RIGHT)
        self.mouse(clock_prediction.GUESSES[1].center)
        for code in (pg.K_KP1, pg.K_KP4, pg.K_t, pg.K_r):
            self.key(code)
        self.assertIs(lab.chip, t)
        self.assertEqual((t.inputs, t.q, t.history, t.guess), (1, 1, [(1, 1, True)], None))
        self.assertTrue(lab.predicting)

        self.frame()
        self.key(pg.K_KP3)
        self.key(pg.K_t)
        self.assertEqual(t.edge, (1, 1, 0, 0))
        self.key(pg.K_r)
        self.assertEqual((lab.chip.q, lab.chip.history), (0, []))

    def test_painted_navigation_stays_available_while_a_tab_is_changing(self):
        lab = self.open_lab(True)
        self.mouse(clock_lab.TABS[2].center)
        self.mouse(clock_lab.TABS[1].center)
        self.assertEqual(lab.chip.kind, "T")
        self.mouse(clock_prediction.PREDICT.center)
        self.assertTrue(lab.predicting)
        self.mouse(clock_lab.BACK.center)
        self.assertEqual(self.g.mode, "sheet")

    def test_reset_retires_unpainted_chip_actions_but_keeps_first_painted_tick_live(self):
        for steady in (False, True):
            for mouse_reset in (False, True):
                with self.subTest(steady=steady, mouse_reset=mouse_reset):
                    lab = self.open_lab(steady)
                    before = self.campaign_state()
                    self.mouse(clock_lab.TABS[2].center)
                    self.frame()
                    self.key(pg.K_p)
                    self.frame()
                    self.key(pg.K_1)
                    self.key(pg.K_4)
                    self.key(pg.K_t)
                    self.key(pg.K_4)
                    self.frame()
                    old_chip = lab.chip
                    self.assertEqual((old_chip.inputs, old_chip.q, old_chip.guess), (2, 1, 1))

                    if mouse_reset:
                        self.mouse(clock_lab.RESTART.center)
                        self.key(pg.K_t)
                    else:
                        self.key(pg.K_r)
                        self.mouse(clock_lab.TICK.center)
                    reset_chip = lab.chip
                    self.assertIsNot(reset_chip, old_chip)
                    self.assertEqual((reset_chip.inputs, reset_chip.q, reset_chip.history), (0, 0, []))
                    self.mouse((242, 293))
                    self.mouse(clock_prediction.GUESSES[1].center)
                    self.mouse(clock_lab.RESTART.center)
                    self.key(pg.K_KP2)
                    self.key(pg.K_KP4)
                    self.key(pg.K_r)
                    self.assertIs(lab.chip, reset_chip)
                    self.assertEqual((reset_chip.inputs, reset_chip.guess, reset_chip.history), (0, None, []))

                    self.frame()
                    self.mouse((242, 293))
                    self.key(pg.K_KP4)
                    self.key(pg.K_t)
                    self.assertEqual(reset_chip.edge, (2, 0, 1, 1))
                    self.assertEqual(reset_chip.history, [(2, 1, True)])
                    self.assertEqual(self.campaign_state(), before)


if __name__ == "__main__":
    unittest.main()
