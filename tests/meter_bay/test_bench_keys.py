"""Use the bench's player-facing keys through the same window as the probe tips."""

import unittest

from battery_quest.meter_bay import bench_keys as keys
from battery_quest.meter_bay.bench_board import pad
from battery_quest.meter_bay.bench_demo import END_DEMO, TRY
from battery_quest.meter_bay.meter_bay import FIELD_GUIDE
from tests.meter_bay import test_meter_bay_play as play

pg = play.pg


class BenchKeys(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.MeterBayPlay.setUpClass()
        cls.addClassCleanup(play.MeterBayPlay.tearDownClass)

    def lab(self, n, still=False):
        self.player = play.MeterBayPlay()
        self.addCleanup(self.player.doCleanups)
        self.bay = self.player.window_lab(n)
        self.app = self.player.app
        self.app.settings["reduced_motion"] = self.app.canvas.reduced_motion = still
        self.tick(.6)
        self.pads = keys.pad_keys(self.bay.session.rig.points)
        return self.bay.session

    def tick(self, seconds=.26):
        self.app.advance(seconds)
        self.app.draw()

    def tap(self, rect, delay=.26):
        self.player.click(rect.center, dismiss_dialogue=False)
        self.tick(delay)

    def test_all_real_pads_are_reachable_and_missing_labels_never_appear(self):
        for number in range(1, 21):
            s = self.lab(number)
            targets = [r for r, _ in self.bay.c.targets]
            self.assertEqual(tuple(self.pads), tuple(map(ord, "+-" + s.rig.points.lower())))
            for key, rect in self.pads.items():
                self.assertEqual(targets.count(rect), 1)
                self.assertEqual(rect.collidelistall(targets), [targets.index(rect)])
                self.tap(rect)
                self.assertEqual(s.red, pad(chr(key).upper()))
                self.assertIsNone(s.black)
                self.player.key(pg.K_BACKSPACE)

    def test_hover_preview_and_real_tip_share_a_contact_without_spending_a_hint(self):
        s = self.lab(9)
        self.assertIsNone(s.next_pad())
        for char in ("A", "C"):
            pos = self.pads[ord(char.lower())].center
            old = s.settings()
            self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, buttons=(0, 0, 0), rel=(0, 0)))
            self.tick()
            self.assertEqual(self.bay.motion.landing, (s.next_tip, pad(char)))
            self.assertEqual(s.settings(), old)
            self.tap(self.pads[ord(char.lower())])
        self.assertEqual((s.red, s.black, s.hints), (pad("A"), pad("C"), 0))

    def test_fast_seating_does_not_clear_a_pair_or_place_a_different_tip(self):
        for still in (False, True):
            s = self.lab(9, still)
            last = self.pads[pg.K_e]
            self.assertTrue(keys.PAIR[pg.K_BACKSPACE].collidepoint(last.center))
            self.tap(self.pads[pg.K_a], .01)
            self.tap(last, .01)
            self.tap(last, .01)
            self.assertEqual((s.red, s.black), (pad("A"), pad("E")))
            self.tap(keys.PAIR[pg.K_TAB], .01)
            self.tap(keys.PAIR[pg.K_TAB], .01)
            self.assertEqual((s.moving, s.red), ("red", pad("A")))
            self.tap(self.pads[pg.K_f], .01)
            self.assertEqual((s.moving, s.red), (None, pad("F")))
            self.tap(keys.PAIR[pg.K_BACKSPACE])
            self.assertFalse(s.red or s.black)

    def test_next_pad_and_cancel_restore_the_original_aimed_pair(self):
        s = self.lab(1)
        self.tap(self.pads[pg.K_PLUS])
        self.tap(self.pads[pg.K_MINUS])
        self.player.key(pg.K_w)
        before, contact = s.settings(), self.bay.aim.target
        self.tap(keys.AIM[pg.K_TAB])
        self.assertNotEqual(self.bay.aim.target, contact)
        self.player.key(pg.K_TAB, pg.KMOD_SHIFT)
        self.assertEqual(self.bay.aim.target, contact)
        self.tap(keys.AIM[pg.K_ESCAPE], .02)
        self.tap(keys.AIM[pg.K_ESCAPE], .01)
        self.assertEqual(s.settings(), before)
        self.assertFalse(s.moving or self.bay.aim.target)

    def test_enter_opens_one_demo_and_return_keeps_the_frozen_scope_mark(self):
        for still in (False, True):
            s = self.lab(17, still)
            self.player.key(pg.K_4)
            self.tap(self.pads[pg.K_a])
            self.tap(self.pads[pg.K_MINUS])
            self.tap(keys.SCALE[pg.K_RIGHT])
            self.assertEqual(s.scale, .2)
            for key in (pg.K_SPACE, pg.K_UP, pg.K_m, pg.K_DOWN):
                self.player.key(key)
            bay, game = self.bay, self.player.game
            def saved():
                return s.settings(), bay.scope_cursor, bay.scope_anchor, bay.drafts.path.read_bytes()
            before = saved()
            self.assertIsNotNone(bay.scope_anchor)
            self.tap(FIELD_GUIDE)
            self.tap(keys.GUIDE[pg.K_RIGHT])
            self.assertEqual(bay.guide_mode, "V")
            self.tap(keys.GUIDE[pg.K_RETURN], .02)
            self.tap(keys.GUIDE[pg.K_RETURN], .02)
            self.tick(.8)
            visit = game.hint_visit
            self.assertIsNotNone(visit)
            self.assertEqual(visit.page, 0)
            self.assertIsNot(visit.illustration.example, s)
            self.tap(visit.controls[-1])
            self.tap(visit.controls[-1])
            self.tap(TRY)
            self.assertEqual(visit.illustration.example.read().value, 5)
            self.tap(END_DEMO, .8)
            self.assertFalse(game.hint_visit)
            self.assertEqual(bay.screen, "guide")
            self.tap(keys.GUIDE[pg.K_ESCAPE])
            self.assertEqual((bay.screen, saved()), ("bench", before))

    def test_keycap_reacts_without_moving_the_click_target(self):
        for still in (False, True):
            self.lab(16, still)
            self.tap(FIELD_GUIDE)
            rect = keys.GUIDE[pg.K_RIGHT]
            original = [box.copy() for box, _ in self.bay.c.targets]
            for mouse in (True, False):
                if mouse:
                    self.tap(rect, .01)
                else:
                    self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_RIGHT, mod=0))
                    self.tick(.01)
                frames = set()
                for _ in range(10):
                    self.assertEqual([box for box, _ in self.bay.c.targets], original)
                    frames.add(pg.image.tobytes(self.bay.c.screen.subsurface(rect), "RGB"))
                    self.tick(.027)
                if still:
                    self.assertEqual(len(frames), 1)
                else:
                    self.assertGreater(len(frames), 3)

    def test_locked_meter_and_frozen_wave_have_no_hidden_pad_actions(self):
        for number, steps in ((11, (pg.K_3, pg.K_PLUS, pg.K_a, pg.K_p)),
                              (17, (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_SPACE))):
            s = self.lab(number)
            for key in steps:
                self.player.key(key)
            self.assertFalse(s.probes_free)
            self.assertIsNone(self.bay.note_row)
            saved = s.settings()
            targets = [box for box, _ in self.bay.c.targets]
            for rect in self.pads.values():
                self.assertNotIn(rect, targets)
            if s.frozen:
                self.assertIn(play.MARK_TIME.move(play.PEAK_BUTTONS[0].x - play.MARK_TIME.x, 0), targets)
            else:
                self.tap(self.pads[pg.K_PLUS])
            self.assertEqual(s.settings(), saved)

    def test_replay_review_and_wrong_answer_do_not_change_the_readings(self):
        s = self.lab(5)
        for key in (pg.K_a, pg.K_MINUS, pg.K_RETURN, pg.K_RETURN, pg.K_TAB, pg.K_b, pg.K_RETURN, pg.K_RETURN):
            self.player.key(key)
        self.assertEqual(self.bay.screen, "question")
        before = s.settings(), s.history.copy(), s.previous.copy(), s.hints
        self.player.click((640, 375))
        self.tick()
        self.player.dismiss_dialogue()
        self.assertEqual(self.bay.last_choice, 1)
        self.player.click((390, 250))
        self.tick()
        for direction, expected in ((pg.K_RIGHT, 1), (pg.K_RIGHT, 0), (pg.K_LEFT, 1)):
            self.tap(keys.REVIEW[direction])
            self.assertEqual(self.bay.displayed.index, expected)
        self.player.key(pg.K_RETURN)
        self.assertEqual((self.bay.screen, self.bay.last_choice), ("question", 1))
        self.assertEqual((s.settings(), s.history, s.previous, s.hints), before)
        self.player.click((336, 375))
        self.tick()
        self.player.report_sensor_fault()
        self.assertEqual(self.bay.best[5], 3)
