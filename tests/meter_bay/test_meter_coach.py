"""Use real lesson buttons with an unfinished reading behind Triple T."""

import unittest

from battery_quest.meter_bay import bench_demo, demo_strip
from battery_quest.meter_bay.bench_board import pad
from battery_quest.meter_bay.meter_bay import BENCH_HINT
from battery_quest.workbench.board_workspace import BENCH_HELP, INSTRUMENT, LARGE
from tests.meter_bay import test_meter_bay_play as play

pg = play.pg


class MeterCoach(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.MeterBayPlay.setUpClass()
        cls.addClassCleanup(play.MeterBayPlay.tearDownClass)

    def lab(self, number, steady=False):
        self.player = play.MeterBayPlay()
        self.addCleanup(self.player.doCleanups)
        self.bay = self.player.window_lab(number)
        self.app = self.player.app
        self.app.settings["reduced_motion"] = self.bay.c.reduced_motion = steady
        return self.bay.session

    def draw(self, seconds=.36):
        self.app.advance(seconds)
        self.app.draw()

    def click(self, pos):
        for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.app.event(pg.event.Event(kind, pos=pos, button=1))

    def press(self, code):
        for kind in (pg.KEYDOWN, pg.KEYUP):
            self.app.event(pg.event.Event(kind, key=code, repeat=False, mod=0))

    def state(self):
        s = self.bay.session
        return s.settings(), s.moving, s.history[:], s.hints, self.bay.drafts.path.read_bytes()

    def practice(self, mode, steady):
        s = self.lab(16, steady)
        for key in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_TAB, pg.K_TAB):
            self.player.key(key)
        self.assertEqual(s.moving, "black")
        self.before = self.state()
        self.player.key(pg.K_F1)
        self.click(self.bay.guide_tabs()[mode][1].center)
        self.draw(.04)
        self.draw(.9)
        v = self.player.game.hint_visit
        self.click((700, 400))  # Not an action, even when the demo is running.
        self.assertIsNone(v.leaving)
        for key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_RIGHT):
            self.press(key)
        self.assertEqual(v.page, 1)
        self.draw()
        self.click(v.controls[2].center)
        self.draw()
        self.assertTrue(v.manual)
        self.draw(60)
        self.assertEqual(v.page, 2)
        self.assertIs(self.player.game.hint_visit, v)
        return v

    def test_current_requires_the_visible_step_and_rejects_a_live_swap(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                v = self.practice("mA", steady)
                s = v.illustration.example
                off, swap, on = demo_strip.STEPS
                self.click(swap.center)
                self.draw()
                self.assertIn("still on", v.current_line)
                self.assertEqual((s.powered, s.read().value), (True, -5))
                self.click(on.center)
                self.assertTrue(s.powered)
                self.click(bench_demo.TRY.center)
                self.click(bench_demo.TRY.center)
                self.assertEqual((s.powered, s.current_step()), (False, "swap"))
                self.draw()
                self.click(swap.center)
                self.draw()
                self.assertEqual((s.powered, s.current_step()), (False, "power"))
                self.click(off.center)
                self.assertFalse(s.powered)
                self.click(on.center)
                self.draw()
                self.assertEqual((s.powered, s.read().value), (True, 5))
                self.assertIn("enters red", v.current_line)
                self.press(pg.K_r)
                self.draw()
                self.assertEqual(v.illustration.example.read().value, -5)
                self.click(v.controls[2].center)
                self.draw(.8)
                self.assertIsNone(self.player.game.hint_visit)
                self.assertEqual(self.state(), self.before)

    def test_tip_replies_update_in_both_directions_without_touching_the_lab(self):
        for mode in ("V", "Ω"):
            with self.subTest(mode=mode):
                v = self.practice(mode, False)
                s = v.illustration.example
                self.click(bench_demo.TRY.center)
                self.draw()
                if mode == "V":
                    self.assertEqual(s.read().value, 5)
                    self.assertIn("higher", v.current_line)
                    self.press(pg.K_s)
                    self.assertEqual(s.read().value, -5)
                    self.assertIn("lower", v.current_line)
                else:
                    self.assertEqual((s.black, s.read().value), (pad("B"), 1000))
                    self.assertIn("complete", v.current_line)
                    self.press(pg.K_b)
                    self.assertIn("OL", s.read().error)
                    self.assertIn("OL", v.current_line)
                self.assertEqual(self.state(), self.before)

    def test_wide_timer_waits_for_focus_and_done_cannot_record_a_hidden_voltage(self):
        s = self.lab(4)
        for key in (pg.K_a, pg.K_b, pg.K_RETURN, pg.K_RETURN, pg.K_BACKSPACE, pg.K_b, pg.K_c, pg.K_F2):
            self.player.key(key)
        self.click(BENCH_HELP.center)
        self.draw()
        self.click(self.app.workspace.project(BENCH_HINT.center))
        self.draw()
        self.draw(.85)
        v = self.player.game.hint_visit
        self.assertTrue(v.wide)
        self.assertEqual((s.history, s.read().value), (["1.25 V"], 3.75))
        self.assertTrue(all(not rect.colliderect(LARGE) for rect in (*v.controls, v.bubble)))
        before = self.state()
        self.app.event(pg.event.Event(pg.WINDOWFOCUSLOST))
        elapsed = v.read
        self.draw(30)
        self.app.event(pg.event.Event(pg.WINDOWFOCUSGAINED))
        self.click(LARGE.center)
        self.assertTrue(v.paused)
        self.assertEqual(v.read, elapsed)
        self.click(v.controls[0].center)
        self.assertFalse(v.paused)
        self.draw()
        self.click(v.controls[2].center)
        self.press(pg.K_RETURN)
        self.press(pg.K_KP_ENTER)
        self.click(v.controls[0].center)  # Old Pause still covers the instrument tab.
        self.draw(.9)
        self.assertFalse(self.app.workspace.panels)
        self.assertEqual(before, self.state())
        self.press(pg.K_RETURN)
        self.assertEqual(s.history, ["1.25 V", "3.75 V"])

    def test_try_again_cannot_answer_the_covered_quiz(self):
        s = self.lab(5)
        for code in (pg.K_a, pg.K_MINUS, pg.K_RETURN, pg.K_RETURN,
                     pg.K_TAB, pg.K_b, pg.K_RETURN, pg.K_RETURN):
            self.player.key(code)
        self.assertEqual(self.bay.screen, "question")
        self.press(pg.K_2)
        self.draw()
        self.draw(.9)
        v = self.player.game.hint_visit
        self.assertEqual(v.title, "Try again")
        self.click(v.controls[2].center)
        self.press(pg.K_1)
        self.draw(.9)
        self.assertEqual((s.last_choice, self.bay.screen), (1, "question"))
        self.press(pg.K_1)
        self.assertEqual(self.bay.screen, "sensor_check")
        self.assertNotIn(5, self.bay.best)

    def test_visible_instrument_tab_is_live_as_the_guide_walks_out(self):
        self.lab(3)
        for key in (pg.K_b, pg.K_c, pg.K_F2):
            self.player.key(key)
        self.click(BENCH_HELP.center)
        self.draw()
        self.click(self.app.workspace.project(BENCH_HINT.center))
        self.draw()
        self.draw(.85)
        v = self.player.game.hint_visit
        self.assertTrue(v.wide)
        self.click(v.controls[2].center)
        self.draw(.12)
        self.assertIsNotNone(v.exit_sprite)
        self.click(INSTRUMENT.center)
        self.assertTrue(self.app.workspace.panels)

    def test_escape_from_practice_cannot_switch_the_covered_bench(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                s = self.lab(1, steady)
                self.bay.teach_meter("V")
                self.draw(.04)
                self.draw(.9)
                self.assertIsNotNone(self.player.game.hint_visit.illustration)
                self.assertTrue(s.powered)
                self.press(pg.K_ESCAPE)
                self.press(pg.K_p)
                self.press(pg.K_a)
                self.draw(.9)
                self.assertIsNone(self.player.game.hint_visit)
                self.assertEqual((s.powered, s.red), (True, None))
                self.press(pg.K_p)
                self.assertFalse(s.powered)
