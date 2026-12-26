"""Recorded scope readings use their own signal and stay clear of the circuit."""

import unittest
from unittest.mock import patch

from battery_quest.common.console import MINT, font
from battery_quest.island.island_hint import HintVisit
from battery_quest.meter_bay import scope_note
from battery_quest.meter_bay.bench_board import pad
from battery_quest.meter_bay.bench_drafts import restore, snapshot
from battery_quest.meter_bay.bench_lessons import LABS
from battery_quest.meter_bay.bench_session import Experiment
from battery_quest.meter_bay.meter_bay import scope_explanation
from tests.meter_bay import test_meter_bay_play as play

pg = play.pg


class RecordedScope(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.MeterBayPlay.setUpClass()
        cls.addClassCleanup(play.MeterBayPlay.tearDownClass)

    def setUp(self):
        self.player = play.MeterBayPlay()
        self.addCleanup(self.player.doCleanups)

    def accepted(self, number):
        s = Experiment(number)
        for i, task in enumerate(s.lab.tasks):
            if i:
                s.advance()
            s.select(task.mode)
            s.red, s.black = map(pad, task.pair)
            s.scale = task.scale or s.scale
            s.frequency = task.hz or s.frequency
            if task.freeze:
                s.freeze()
            s.log()
            self.assertTrue(s.logged)
            yield s

    def test_previous_measurement_on_return_and_bars_use_the_same_voltage_scale(self):
        c = self.player.window_lab(19).c
        for number, names, values in ((19, ("Input A", "Tap B"), ("4.00 Vpp", "2.00 Vpp")),
                                      (20, ("100 Hz", "2,000 Hz"), ("3.99 Vpp", "2.49 Vpp"))):
            s = list(self.accepted(number))[-1]
            s.show_reference = False
            saved = snapshot(s, "logged")
            s, _ = restore(number, saved)
            note = scope_note.ScopeNote.record(s, s.read())
            self.assertFalse(s.show_reference)
            if number == 20:
                self.assertAlmostEqual(note.saved.amplitude, play.filter_peak(100))
                self.assertAlmostEqual(note.reading.amplitude, play.filter_peak(2000))
            for wide, box in enumerate((scope_note.DOCKED, scope_note.WIDE)):
                with patch.object(scope_note, "center", wraps=scope_note.center) as text:
                    note.draw(c, 2, wide, 5)
                labels = [call.args[1] for call in text.call_args_list]
                self.assertEqual(labels[::2], list(names))
                self.assertEqual(labels[1::2], list(values))
                left, width = box.x + box.w // 4, box.w // 2
                row = box.centery + box.h // 5
                last = max(x for x in range(width) if c.screen.get_at((left + x, row)) == pg.Color(MINT))
                self.assertAlmostEqual(last + 1, width * note.reading.amplitude / 2, delta=3)
            self.assertEqual(snapshot(s, "logged"), saved)

    def test_failed_attempt_then_back_pause_and_fast_layout_switch_do_not_change_the_mark(self):
        b = self.player.window_lab(17)
        app, s = self.player.app, b.session
        for key in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_SPACE, pg.K_RETURN):
            self.player.key(key)
        self.assertFalse(s.logged)
        self.assertFalse(b.pending_dialogue)
        for key in (pg.K_SPACE, pg.K_RIGHT, pg.K_SPACE, pg.K_UP, pg.K_m):
            self.player.key(key)
        before = s.settings(), b.scope_anchor
        self.assertIsNotNone(b.scope_anchor)
        for key in (pg.K_F2, pg.K_RETURN):
            app.event(pg.event.Event(pg.KEYDOWN, key=key, mod=0))
        app.draw()
        visit = b.game.hint_visit
        self.assertTrue(visit.wide)
        self.assertEqual(app.workspace.board_frame(), play.LARGE)
        self.assertEqual(visit.reading_note.period, 2)
        self.assertIsNone(visit.illustration)
        draft = b.drafts.path.read_bytes()
        visit.advance(.9)
        visit.draw()
        visit.event(pg.event.Event(pg.KEYDOWN, key=pg.K_RIGHT))
        visit.advance(.4)
        visit.draw()
        visit.pause()
        def pixels():
            return pg.image.tobytes(b.c.screen.subsurface(scope_note.WIDE), "RGB")
        still = pixels()
        visit.advance(9)
        visit.draw()
        self.assertEqual(still, pixels())
        visit.event(pg.event.Event(pg.KEYDOWN, key=pg.K_LEFT))
        visit.advance(.4)
        visit.draw()
        self.assertEqual(visit.page, 0)
        self.assertNotEqual(still, pixels())
        self.assertEqual((s.settings(), b.scope_anchor), before)
        self.assertEqual(b.drafts.path.read_bytes(), draft)

    def test_drawings_are_static_with_reduced_motion_and_keep_the_ripple_peak_a_question(self):
        c = self.player.window_lab(18).c
        c.reduced_motion = True
        for number in range(16, 21):
            for s in self.accepted(number):
                if s.mode != "Scope":
                    continue
                note = scope_note.ScopeNote.record(s, s.read())
                for page in range(3):
                    for wide, box in enumerate((scope_note.DOCKED, scope_note.WIDE)):
                        c.screen.fill("black")
                        with patch.object(scope_note, "center", wraps=scope_note.center) as text:
                            note.draw(c, page, wide, 0)
                        initial = pg.image.tobytes(c.screen.subsurface(box), "RGB")
                        note.draw(c, page, wide, 8)
                        self.assertEqual(initial, pg.image.tobytes(c.screen.subsurface(box), "RGB"))
                        for call in text.call_args_list:
                            label, pos, size = call.args[1:4]
                            rect = pg.Rect((0, 0), font(size).size(str(label)))
                            rect.center = pos
                            self.assertTrue(box.contains(rect), (number, page, label, rect))
                            if number == 18:
                                self.assertNotIn("4.50", str(label))
                if number == 18:
                    self.assertNotIn("4.50", " ".join(scope_explanation(s.read(), s.saved_signal)))

    def test_intro_clue_first_hint_and_recorded_pages_retain_readable_type(self):
        c = self.player.window_lab(16).c
        lines = set()
        for number, lab in enumerate(LABS, 1):
            lines.add(lab.intro)
            if lab.question:
                lines.add(lab.question.clue)
            for i, task in enumerate(lab.tasks):
                attempt = Experiment(number)
                attempt.index = i
                attempt.hint()
                lines.update((task.takeaway, attempt.message))
            if number >= 16:
                for s in self.accepted(number):
                    if s.mode == "Scope":
                        lines.update(scope_explanation(s.read(), s.saved_signal))
        visit = HintVisit(c, "Triple T", "Reading logged", ("",))
        for visit.wide in (False, True):
            for line in lines:
                visit.lines = (line,)
                with patch.object(c, "text", wraps=c.text) as text:
                    visit.page_text(visit.explain_text, 30 if visit.wide else 32)
                self.assertEqual(" ".join(call.args[0] for call in text.call_args_list), line)
                for call in text.call_args_list:
                    label, x, y, size = call.args[:4]
                    self.assertGreaterEqual(size, 28, line)
                    self.assertTrue(visit.explain_text.contains(pg.Rect((x, y), font(size).size(label))), line)
