"""Keep the new Field Guide cards legible and separate from the real bench."""

import unittest
from unittest.mock import patch

from battery_quest.common.console import font
from battery_quest.meter_bay import field_guide_art, meter_bay
from battery_quest.meter_bay.bench_board import pad
from tests.meter_bay import test_meter_bay_play as play

pg = play.pg


class FieldGuideArt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.MeterBayPlay.setUpClass()
        cls.addClassCleanup(play.MeterBayPlay.tearDownClass)

    def open_lab(self, number, steady):
        self.player = play.MeterBayPlay()
        self.addCleanup(self.player.doCleanups)
        bay = self.player.window_lab(number)
        self.player.app.settings["reduced_motion"] = bay.c.reduced_motion = steady
        return bay

    def cards(self, bay):
        with patch.object(field_guide_art, "card", wraps=field_guide_art.card) as cards:
            self.player.app.draw()
        drawn = [call.args[1:] for call in cards.call_args_list]
        self.assertEqual(len(drawn), 4)
        for i, (rect, mode, title, lines) in enumerate(drawn):
            self.assertEqual(rect, pg.Rect(200, 279 + i * 98, 878, 89))
            self.assertLess(rect.bottom, 666)
            self.assertLess(font(21).size(title)[0], 559)
            self.assertTrue(all(font(18).size(line)[0] < 559 for line in lines))
            self.assertTrue(all(30 + j * 18 + font(18).get_height() <= rect.height for j in range(len(lines))))
            self.assertFalse(any(rect.colliderect(box) for box, _ in bay.c.targets))
        return drawn

    def test_field_guide_cards_keep_the_named_probe_and_existing_demo_targets(self):
        bay = self.open_lab(3, steady=False)
        s, app = bay.session, self.player.app
        self.player.key(pg.K_a)
        self.player.key(pg.K_c)
        self.player.click(app.workspace.project(meter_bay.MOVE_TIP["red"].center))
        self.assertEqual(s.moving, "red")
        before = s.settings(), s.history[:], s.hints
        self.player.key(pg.K_F1)
        rows = self.cards(bay)
        self.assertEqual([row[1] for row in rows], ["PROBES", "V", "Ω", "mA"])
        self.assertEqual(rows[0][2:], ("Move red back at the bench", (
            "Red is on A. Black is on C.",
            "Click a contact to place red. Esc keeps both tips in place.",
        )))
        self.assertIn("Turn power off", rows[2][2])
        self.assertIn("Other paths can change", rows[2][3][0])
        self.assertIn("Power off", rows[3][3][0])
        self.assertTrue(all(rect in [r for r, _ in bay.c.targets] for _, rect in bay.guide_tabs().values()))
        self.player.key(pg.K_F1)
        self.assertEqual((s.settings(), s.history, s.hints), before)
        self.player.key(pg.K_b)
        self.assertEqual((s.red, s.black, s.moving), (pad("B"), pad("C"), None))

    def test_scope_cards_keep_voltage_and_half_cycle_timing_on_separate_rows(self):
        bay = self.open_lab(16, steady=True)
        self.player.key(pg.K_F1)
        rows = self.cards(bay)
        self.assertEqual([row[1] for row in rows], ["PROBES", "V", "SCOPE", "ms/div"])
        self.assertIn("High to Low measures half a cycle.", rows[2][3])
        self.assertIn("10 squares × 0.1 ms/div = 1 ms across.", rows[3][3])
        self.assertIn("Scope", bay.guide_tabs())
