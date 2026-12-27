"""Exercise the large Field Guide examples and keep them separate from the real bench."""

import unittest
from unittest.mock import patch

from battery_quest.common.console import font
from battery_quest.meter_bay import bench_keys, field_guide_art as art, meter_bay
from battery_quest.meter_bay.bench_board import pad
from battery_quest.meter_bay.bench_instruments import DIV, scope_sample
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

    def hover(self, bay, mode):
        app = self.player.app
        pos = bay.guide_tabs()[mode][1].center
        app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, buttons=(0, 0, 0), rel=(1, 0)))
        app.draw()

    def test_example_diagrams_match_the_solved_demo_boards(self):
        for mode, value, power in (("V", 5, True), ("Ω", 1000, False), ("mA", 5, True)):
            reading, _, powered = art.sample(mode)
            self.assertEqual((reading.error, reading.unit, powered), ("", mode, power))
            self.assertAlmostEqual(reading.value, value)
        wave, scale, powered = art.sample("Scope")
        self.assertTrue(powered)
        self.assertEqual((wave.frequency, scale), (1000, .1))
        self.assertEqual(scope_sample(wave, scale, DIV * 2.5), (.25, 4.5))
        self.assertEqual(scope_sample(wave, scale, DIV * 7.5), (.75, .5))
        self.assertIn("directly across + and −", art.INSTRUCTIONS["mA"][1][1])

    def test_three_steps_and_real_probe_strip_leave_the_larger_controls_clear(self):
        for number in (1, 16):
            bay = self.open_lab(number, steady=True)
            self.player.key(pg.K_F1)
            tabs = bay.guide_tabs()
            self.assertEqual(len(tabs), 4 if number == 16 else 3)
            for mode, (name, rect) in tabs.items():
                self.hover(bay, mode)
                self.assertEqual(bay.guide_mode, mode)
                self.assertGreaterEqual(rect.height, 84)
                self.assertLess(font(26).size(name)[0], rect.width - 16)
                self.assertEqual(len(art.INSTRUCTIONS[mode]), 3)
                for box, (title, detail) in zip(art.STEPS, art.INSTRUCTIONS[mode], strict=True):
                    self.assertLess(font(28).size(title)[0], box.width - 93)
                    self.assertLess(font(24).size(detail)[0], box.width - 93)
                    self.assertLess(44 + font(24).get_height(), box.height)
                targets = [r for r, _ in bay.c.targets]
                self.assertCountEqual(targets, [
                    meter_bay.BACK_TO_BENCH, *bench_keys.GUIDE.values(), *(r for _, r in tabs.values()),
                ])
                boxes = [art.PREVIEW, *art.STEPS, art.BENCH, *targets]
                for i, box in enumerate(boxes):
                    self.assertTrue(bay.c.screen.get_rect().contains(box))
                    self.assertEqual(box.collidelistall(boxes), [i])

    def test_changing_preview_keeps_the_held_tip_and_the_real_measurement(self):
        bay = self.open_lab(3, steady=False)
        s, app = bay.session, self.player.app
        self.player.key(pg.K_a)
        self.player.key(pg.K_c)
        self.player.click(app.workspace.project(meter_bay.MOVE_TIP["red"].center))
        self.assertEqual(s.moving, "red")
        before = s.settings(), s.history[:], s.hints, bay.drafts.path.read_bytes()
        self.player.key(pg.K_F1)
        with patch.object(art, "preview", wraps=art.preview) as preview, patch.object(
            art, "bench", wraps=art.bench
        ) as bench:
            self.hover(bay, "mA")
            self.assertEqual(preview.call_args.args[1], "mA")
            bench.assert_called_with(bay, ("A", "C"))
            self.assertEqual(art.bench_note(bay)[0], "Red selected")
            self.player.key(pg.K_TAB, pg.KMOD_SHIFT)
            self.assertEqual(preview.call_args.args[1], "Ω")
        self.assertFalse(bay.game.hint_visit)
        self.player.key(pg.K_F1)
        self.assertEqual((s.settings(), s.history, s.hints, bay.drafts.path.read_bytes()), before)
        self.player.key(pg.K_b)
        self.assertEqual((s.red, s.black, s.moving), (pad("B"), pad("C"), None))

    def test_scope_preview_moves_only_with_motion_enabled(self):
        for steady in (False, True):
            bay = self.open_lab(16, steady)
            app = self.player.app
            self.player.key(pg.K_F1)
            self.hover(bay, "Scope")
            self.assertEqual(bay.session.mode, "V")
            self.assertEqual(bay.guide_mode, "Scope")
            panel = bay.c.screen.subsurface(art.PREVIEW)
            first = pg.image.tobytes(panel, "RGB")
            app.advance(.37)
            app.draw()
            self.assertEqual(first == pg.image.tobytes(panel, "RGB"), steady)

    def test_guide_close_does_not_cancel_or_place_a_probe_on_the_hidden_bench(self):
        for closing, extra in ((pg.K_ESCAPE, pg.K_ESCAPE), (pg.K_F1, pg.K_b)):
            bay = self.open_lab(3, steady=True)
            s, app = bay.session, self.player.app
            for key in (pg.K_a, pg.K_c, pg.K_TAB, pg.K_F1):
                self.player.key(key)
            self.assertEqual((bay.screen, s.moving), ("guide", "red"))
            before = bay.drafts.path.read_bytes()
            for key in (closing, extra):
                for kind in (pg.KEYDOWN, pg.KEYUP):
                    app.event(pg.event.Event(kind, key=key, mod=0, repeat=False))
            self.assertEqual((bay.screen, s.red, s.black, s.moving), ("bench", pad("A"), pad("C"), "red"))
            self.assertEqual(bay.drafts.path.read_bytes(), before)
            app.draw()
            self.player.key(extra)
            self.assertIsNone(s.moving)
            self.assertEqual(s.red, pad("B" if extra == pg.K_b else "A"))

    def test_aim_and_frozen_scope_each_describe_the_live_bench(self):
        bay = self.open_lab(16, steady=False)
        for key in (pg.K_4, pg.K_a, pg.K_w, pg.K_F1):
            self.player.key(key)
        self.assertEqual(art.bench_note(bay)[0], "Aiming black")
        for key in (pg.K_F1, pg.K_ESCAPE, pg.K_MINUS, pg.K_SPACE, pg.K_F1):
            self.player.key(key)
        self.hover(bay, "Ω")
        self.assertEqual(art.bench_note(bay)[0], "Scope frozen")
        self.assertEqual((bay.session.red, bay.session.black), (pad("A"), pad("-")))
