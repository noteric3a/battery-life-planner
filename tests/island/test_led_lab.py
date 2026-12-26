"""An isolated 5 V activity with two solutions and no unprotected LED state."""

from itertools import product
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from battery_quest.island import led_lab as lab, lesson_zoom
from battery_quest.island.island_levels import LESSONS
from tests.island.test_board_workspace import BoardWindowFixture, board, pg


class LoopModel(TestCase):
    def test_every_insert_order_on_each_catalog_lamp_and_the_open_switch(self):
        for lamp in [m for m in LESSONS[4].modules if m.led]:
            game = SimpleNamespace(mode="sheet", sheet_module=lamp, level=LESSONS[4], time=0)
            demo = lab.CurrentLab(game)
            solutions = set()
            for wanted in product((False, True), repeat=3):
                for index, bit in enumerate(wanted):
                    if bit != demo.inserted[index]:
                        demo.change(game, index)
                ohms = sum(r for r, bit in zip((330, 470, 680), wanted, strict=True) if bit)
                self.assertEqual(demo.ohms, ohms)
                if not demo.closed:
                    demo.change(game, "switch")
                if not ohms:
                    self.assertFalse(demo.closed)
                    self.assertEqual((demo.ma, demo.in_zone), (0, False))
                    continue
                self.assertTrue(demo.closed)
                self.assertAlmostEqual(demo.ma, (5.0 - lamp.profile.forward_v) / ohms * 1000)
                if demo.in_zone:
                    solutions.add(ohms)
                demo.change(game, "switch")
                self.assertEqual(demo.ma, 0)
                self.assertFalse(demo.in_zone)
            self.assertEqual(solutions, {680, 800})
            self.assertEqual(demo.solutions, {1, 2})


class LoopPlay(BoardWindowFixture):
    def state(self):
        g = self.g
        return (g.snapshot(), g.bits.copy(), g.start, g.hints, g.past[:], g.future[:],
                g.best.copy(), g.stage, g.drafts.path.read_bytes(), g.view.crop.copy())

    def test_both_routes_survive_zoom_and_the_safety_switch(self):
        self.begin(4)
        g = self.g
        before = self.state()
        g.teach()
        self.frame()
        self.key(pg.K_z)
        self.key(pg.K_1)
        example = g.example
        self.assertIs(example.controls, lesson_zoom.LARGE)
        self.click(example.controls.sheet.center)
        self.assertEqual(g.mode, "led_lab")
        demo = g.led_lab
        self.click((lab.SLOTS[0].centerx, 295))
        self.assertFalse(demo.closed)
        with patch.object(lab, "pulse", wraps=lab.pulse) as pulses:
            self.key(pg.K_s)
            self.assertEqual(demo.ma, 0)
            self.assertFalse(pulses.called)
            self.key(pg.K_KP3)
            self.assertEqual((demo.ohms, demo.ma, demo.solutions), (680, 0, set()))
            self.click(lab.SWITCH.center)
            self.assertTrue(pulses.called)
        self.assertEqual(demo.solutions, {1})
        first = demo.lamp
        self.key(pg.K_TAB)
        self.assertIsNot(demo.lamp, first)
        self.key(pg.K_2)
        self.key(pg.K_KP1)
        self.assertFalse(demo.in_zone)
        self.click(lab.SLOTS[2].center)
        self.assertEqual((demo.ohms, demo.solutions), (800, {1, 2}))
        for i in range(4):
            self.click(lab.CLUE.center)
            self.assertEqual(demo.hint, i + 1)
        self.assertIn(f"{demo.ma:.1f} mA", demo.message)
        self.key(pg.K_r)
        self.assertEqual((demo.lamp, demo.ohms, demo.solutions), (first, 330, set()))
        self.click(lab.BACK.center)
        self.assertEqual(g.mode, "lesson")
        self.assertIs(g.example, example)
        self.assertIs(example.controls, lesson_zoom.LARGE)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.state(), before)

    def test_keep_sheet_selection_switch_and_half_wired_real_lead(self):
        self.begin(7)
        g = self.g
        self.use(board.point(g.pins["+"]))
        before = self.state()
        for module in [m for m in g.level.modules if m.led or m.ohms]:
            g.datasheet(module)
            self.frame()
            if module.led:
                self.key(pg.K_r)
                self.key(pg.K_SPACE)
            settings = g.pin_setting, g.pin_enabled
            self.key(pg.K_c, repeat=True)
            self.key(pg.K_c, mod=pg.KMOD_CTRL)
            self.assertEqual(g.mode, "sheet")
            self.player.meter_key(pg.K_c)
            self.player.meter_key(pg.K_1)
            self.press(lab.SWITCH.center)
            self.release(lab.SWITCH.center)
            demo = g.led_lab
            self.assertEqual((demo.ohms, demo.closed), (330, True))
            self.frame()
            self.key(pg.K_2)
            self.assertEqual((demo.ohms, demo.solutions), (800, {2}))
            self.key(pg.K_3, repeat=True)
            self.key(pg.K_3, mod=pg.KMOD_CTRL)
            self.assertEqual(demo.ohms, 800)
            self.player.meter_key(pg.K_ESCAPE)
            self.player.meter_key(pg.K_SPACE)
            self.frame()
            self.assertIs(g.sheet_module, module)
            self.assertEqual((g.mode, g.pin_setting, g.pin_enabled), ("sheet", *settings))
            self.key(pg.K_ESCAPE)
            self.assertEqual(self.state(), before)

    def test_c_cannot_launch_the_wrong_lab_while_the_part_is_changing(self):
        self.begin(18)
        g = self.g
        g.datasheet()
        self.frame()
        self.assertEqual(g.sheet_module.label, "D flip-flop")
        for arrow, destination in ((pg.K_DOWN, "led_lab"), (pg.K_UP, "clock_lab")):
            self.player.meter_key(arrow)
            self.player.meter_key(pg.K_c)
            self.assertEqual(g.mode, "sheet")
            self.frame()
            self.key(pg.K_c)
            self.assertEqual(g.mode, destination)
            self.key(pg.K_ESCAPE)

    def test_steady_mode_and_non_led_lesson(self):
        self.app.settings["reduced_motion"] = self.g.c.reduced_motion = True
        self.begin(5)
        g = self.g
        g.teach()
        self.frame()
        self.key(pg.K_c)
        self.assertEqual(g.mode, "lesson")
        self.key(pg.K_ESCAPE)
        self.begin(1)
        g.teach()
        self.frame()
        self.key(pg.K_c)
        self.key(pg.K_2)
        self.frame(.85)
        self.assertEqual(g.led_lab.solutions, {2})
        steady = pg.image.tobytes(g.c.screen, "RGB")
        self.frame(.44)
        self.assertEqual(pg.image.tobytes(g.c.screen, "RGB"), steady)
