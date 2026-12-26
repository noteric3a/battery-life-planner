"""A scope measures the voltage at its probes, not the generator setting."""

import unittest

from battery_quest.common.wiring import TOP_MINUS, hole
from battery_quest.meter_bay.bench_board import pad, point
from battery_quest.meter_bay.bench_instruments import compact_value
from battery_quest.meter_bay.meter_bay import MOVE_TIP
from tests.meter_bay import test_meter_bay_play as play

pg = play.pg


class FlatTrace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.MeterBayPlay.setUpClass()
        cls.addClassCleanup(play.MeterBayPlay.tearDownClass)

    def test_no_frequency_between_grounded_contacts_and_no_loss_of_resume_guidance(self):
        p = play.MeterBayPlay()
        self.addCleanup(p.doCleanups)
        bay = p.window_lab(17)
        w, s = p.app.workspace, bay.session
        p.key(pg.K_4)
        p.key(pg.K_b)
        ground = hole(0, 18, TOP_MINUS)
        p.click(w.project(point(ground)))
        p.key(pg.K_F2)
        self.assertEqual((s.red, s.black), (pad("B"), ground))
        self.assertEqual(s.read().frequency, 500)
        self.assertEqual(compact_value(s), ("Live", "0.00 V DC"))
        p.key(pg.K_DOWN)
        self.assertIn("both tips", s.message)
        p.key(pg.K_SPACE)
        p.key(pg.K_RETURN)
        self.assertEqual(compact_value(s), ("Hold", "0.00 V DC"))
        note = bay.compact_bench_note[0]
        self.assertIn("Resume", note)
        self.assertIn("both tips", note)
        for key in (pg.K_UP, pg.K_DOWN):
            p.key(key)
            self.assertEqual(bay.compact_bench_note[0], note)
            self.assertIsNone(bay.scope_cursor)
        self.assertFalse(s.history)
        p.key(pg.K_SPACE)
        p.click(w.project(MOVE_TIP["red"].center))
        p.click(w.project(point(pad("A"))))
        p.key(pg.K_RIGHT)
        p.key(pg.K_SPACE)
        self.assertEqual(s.black, ground)
        self.assertEqual(compact_value(s), ("Hold", "4.00 Vpp  ·  500 Hz"))
        p.key(pg.K_RETURN)
        self.assertEqual(s.history, ["4.00 Vpp  ·  500 Hz"])
        self.assertEqual(s.hints, 0)
