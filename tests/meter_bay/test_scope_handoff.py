"""Use graph clicks only when the displayed scope samples match the painted trace."""

import unittest

from battery_quest.meter_bay.bench_instruments import GRID, scope_marks, scope_point
from tests.meter_bay import test_meter_bay_play as play


pg = play.pg


class ScopeHandoff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.MeterBayPlay.setUpClass()
        cls.addClassCleanup(play.MeterBayPlay.tearDownClass)

    def setUp(self):
        self.player = play.MeterBayPlay()
        self.addCleanup(self.player.doCleanups)

    def start(self, number=17, *, steady=False):
        bay = self.player.window_lab(number)
        app = self.player.app
        app.settings["reduced_motion"] = bay.c.reduced_motion = steady
        return bay, app

    def key(self, code):
        for kind in (pg.KEYDOWN, pg.KEYUP):
            self.player.app.event(pg.event.Event(kind, key=code, mod=0, repeat=False))

    def click(self, point):
        app = self.player.app
        visible = app.workspace.project(point)
        self.assertIsNotNone(visible)
        for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            app.event(pg.event.Event(kind, pos=visible, button=1))

    def test_click_on_the_painted_meter_does_not_mark_a_new_scope(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                bay, app = self.start(steady=steady)
                s = bay.session
                for code in (pg.K_a, pg.K_MINUS):
                    self.player.key(code)
                self.assertEqual((s.mode, s.read().value), ("V", 2.5))
                self.key(pg.K_4)
                self.key(pg.K_SPACE)
                self.assertTrue(s.frozen)
                pos = (GRID.centerx - 10, GRID.top + 40)
                self.click(pos)
                self.assertIsNone(bay.scope_anchor)

                # A deliberate keyboard mark remains available in the same input batch.
                self.key(pg.K_m)
                self.assertIsNotNone(bay.scope_anchor)
                self.key(pg.K_m)
                self.assertIsNone(bay.scope_anchor)
                app.advance(.02)
                app.draw()
                self.click(pos)
                self.assertEqual(bay.scope_anchor, scope_point(s.read(), s.scale, pos, ()))
                self.assertTrue(s.matches("A-"))
                self.assertEqual((s.history, s.hints), ([], 0))

    def test_click_on_an_old_peak_does_not_sample_the_new_time_base(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                bay, app = self.start(steady=steady)
                s = bay.session
                for code in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_RIGHT, pg.K_SPACE):
                    self.player.key(code)
                self.assertTrue(s.frozen)
                old_high, _ = scope_marks(s.read(), s.scale)
                self.assertEqual((old_high.ms, old_high.volts), (.5, 4.5))

                for code in (pg.K_SPACE, pg.K_LEFT, pg.K_SPACE):
                    self.key(code)
                self.assertEqual((s.frozen, s.scale), (True, .1))
                self.click(old_high.pos)
                self.assertIsNone(bay.scope_anchor)
                app.advance(.02)
                app.draw()
                self.click(old_high.pos)
                self.assertEqual(bay.scope_anchor.ms, .25)
                self.assertAlmostEqual(bay.scope_anchor.volts, 3.914213562)

                for code in (pg.K_SPACE, pg.K_RIGHT, pg.K_SPACE):
                    self.player.key(code)
                self.click(old_high.pos)
                self.assertEqual(bay.scope_anchor, old_high)
                self.player.key(pg.K_RETURN)
                self.assertEqual((s.history, s.hints), (["4.00 Vpp  ·  500 Hz"], 0))

    def test_notebook_click_waits_for_the_selected_trace_to_be_drawn(self):
        bay, app = self.start(19)
        s = bay.session
        for code in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_RETURN, pg.K_RETURN, pg.K_TAB, pg.K_b, pg.K_RETURN):
            self.player.key(code)
        history = s.history[:]
        self.assertEqual(history, ["4.00 Vpp  ·  1000 Hz", "2.00 Vpp  ·  1000 Hz"])
        tap_peak, _ = scope_marks(s.read(), s.scale)
        self.assertEqual(tap_peak.volts, 2.25)
        self.key(pg.K_LEFT)
        earlier = bay.displayed
        self.assertIsNot(earlier, s)
        self.click(tap_peak.pos)
        self.assertIsNone(bay.scope_anchor)

        self.key(pg.K_UP)
        self.key(pg.K_m)
        self.assertEqual(bay.scope_anchor.volts, 4.5)
        self.key(pg.K_m)
        app.draw()
        input_peak, _ = scope_marks(earlier.read(), earlier.scale)
        self.click(input_peak.pos)
        self.assertEqual(bay.scope_anchor, input_peak)
        self.assertEqual((s.history, s.index, s.hints), (history, 1, 0))
