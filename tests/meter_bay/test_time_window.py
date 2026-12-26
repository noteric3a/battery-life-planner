"""Only offer a time ruler for the trace the student is trying to size."""

import unittest
from math import atan, sin, tau
from unittest.mock import patch

from battery_quest.common.console import font
from battery_quest.common.wiring import TOP_MINUS, TOP_PLUS, hole
from battery_quest.meter_bay import time_window
from battery_quest.meter_bay.bench_board import pad
from battery_quest.meter_bay.bench_drafts import restore
from battery_quest.meter_bay.bench_motion import MeterMotion
from battery_quest.meter_bay.bench_session import Experiment, SCALES
from tests.meter_bay import test_meter_bay_play as play

pg = play.pg


def setup(number, second=False):
    s = Experiment(number)
    s.select("Scope")
    s.probe(hole(0, 15, 4) if number == 20 else hole(0, 8, TOP_PLUS))
    s.probe(pad("C") if number == 20 else hole(0, 11, TOP_MINUS))
    if second:
        s.scale = 1
        s.freeze()
        s.log()
        s.advance()
        s.generator()
    return s


class TimeWindows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.MeterBayPlay.setUpClass()
        cls.addClassCleanup(play.MeterBayPlay.tearDownClass)

    def setUp(self):
        self.player = play.MeterBayPlay()
        self.addCleanup(self.player.doCleanups)

    def test_only_the_requested_signal_can_show_timing_help(self):
        s = setup(20, True)
        self.assertTrue(s.matches("B-"))

        def current():
            return time_window.TimeWindow.current(s, s.read())

        self.assertEqual(current().period, .5)
        s.generator()
        self.assertIsNone(current())
        s.hint()
        self.assertIn("2,000 Hz", s.message)
        self.assertNotIn("ms/div", s.message)
        s.generator()
        s.move_tip("red")
        self.assertIsNone(current())
        s.probe(pad("A"))
        self.assertIsNone(current())
        s.move_tip("red")
        s.probe(pad("B"))
        self.assertIsNotNone(current())
        s.swap()
        self.assertIsNone(current())
        s.swap()
        s.power()
        self.assertIsNone(current())
        s.power()
        s.select("V")
        self.assertIsNone(current())
        s.select("Scope")
        s.scale = .1
        s.freeze()
        self.assertEqual(current().action, "Log")
        s.log()
        self.assertTrue(s.logged)
        self.assertIsNone(current())
        other = setup(16)
        self.assertIsNone(time_window.TimeWindow.current(other, other.read()))

    def test_bar_lengths_share_a_scale_and_labels_fit_with_the_saved_reading(self):
        c = self.player.window_lab(20).c
        c.reduced_motion = True
        for n, second, count in ((17, False, 1), (20, False, 1), (20, True, 2)):
            s = setup(n, second)
            for scale in SCALES:
                s.scale = scale
                w = time_window.TimeWindow.current(s, s.read())
                now = scale * 10 * s.frequency / 1000
                expected = "Freeze" if now == count else "Less time" if now > count else "More time"
                self.assertEqual(w.action, expected)
                for box in (pg.Rect(110, 81, 552, 64), pg.Rect(338, 2, 564, 60)):
                    with (patch.object(time_window, "center") as text,
                          patch.object(c, "box", wraps=c.box) as paint):
                        w.header(c, box, MeterMotion())
                    fills = [pg.Rect(call.args[0]) for call in paint.call_args_list
                             if call.args[1] in (time_window.GOLD, time_window.MINT, time_window.FOAM)]
                    self.assertEqual(len(fills), 2)
                    for fill, portion in zip(fills, (now, count), strict=True):
                        self.assertAlmostEqual(fill.w, max(r.w for r in fills) * portion / max(now, count), delta=.5)
                    obstacles = fills[:]
                    for call in text.call_args_list:
                        label, pos, size = call.args[1:4]
                        image = font(size).render(label, True, "white")
                        rect = image.get_bounding_rect().move(image.get_rect(center=pos).topleft)
                        self.assertEqual(rect.collidelist(obstacles), -1, (label, box, scale))
                        self.assertTrue(box.contains(rect), label)
                        obstacles.append(rect)

    def test_guide_uses_a_full_cycle_at_the_correct_filter_phase_and_never_edits_the_signal(self):
        c = self.player.window_lab(20).c
        for fast in (False, True):
            s = setup(20, fast)
            initial = s.settings(), s.read()
            w = time_window.TimeWindow.current(s, s.read())
            self.assertEqual(w.period, .5 if fast else 10)
            c.reduced_motion = True
            area = pg.Rect(80, 420, 480, 118)
            with patch.object(pg.draw, "lines", wraps=pg.draw.lines) as draw:
                w.wave(c, area, 2)
            trace, first_period = (call.args[3] for call in draw.call_args_list[:2])
            self.assertEqual(trace[0][1], first_period[-1][1])
            phase = -atan(tau * s.frequency * 1000 * 100e-9)
            first_volts = 2.5 + play.filter_peak(s.frequency) * sin(phase)
            self.assertEqual(trace[0][1], area.bottom - 17 - round(first_volts * (area.h - 21) / 5))
            self.assertEqual(len(trace) - 1, (len(first_period) - 1) * (2 if fast else 1))
            self.assertEqual(initial, (s.settings(), s.read()))

    def test_frozen_hint_then_resume_scale_and_free_help_preserve_the_attempt(self):
        b = self.player.window_lab(17)
        app, s = self.player.app, b.session
        for key in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_SPACE, pg.K_m, pg.K_F2, pg.K_RETURN):
            self.player.key(key)
        self.assertTrue(b.compact_instrument_focus and s.checked_pair)
        self.assertEqual(b.time_window.action, "Resume")
        self.assertIn("Scope [F2]", b.compact_bench_note[0])
        tip, mark = (s.red, s.black), b.scope_anchor
        self.assertIsNotNone(mark)
        for _ in range(2):
            b.hint(b.hint_caption())
            app.draw()
            v = b.game.hint_visit
            self.assertTrue(v.wide)
            self.assertEqual(len(v.lines), 2)
            self.assertIn("milliseconds per square", v.lines[0])
            self.assertIn("0.1 ms", v.lines[0])
            self.assertIn("Space", v.lines[1])
            self.assertIn("Right", v.lines[1])
            self.assertNotIn("0.2 ms", " ".join(v.lines))
            v.advance(1)
            v.draw()
            v.event(pg.event.Event(pg.KEYDOWN, key=pg.K_RIGHT))
            v.advance(.5)
            v.draw()
            self.assertEqual((v.page, s.hints, s.scale, b.scope_anchor), (1, 1, .1, mark))
            self.player.dismiss_dialogue()
        for key in (pg.K_SPACE, pg.K_RIGHT, pg.K_SPACE):
            self.player.key(key)
        self.assertEqual((s.red, s.black), tip)
        self.assertEqual(b.time_window.action, "Log")
        self.assertIn("Free", b.hint_caption())
        self.player.ask_hint()
        original, _ = restore(17, b.drafts.entries[17])
        self.assertEqual((original.settings(), original.hints), (s.settings(), 1))
        self.assertFalse(s.history)
