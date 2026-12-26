"""Keep the current walkthrough attached to the real practice values and targets."""

from types import SimpleNamespace
from unittest.mock import patch

from battery_quest.island import led_lab as lab
from battery_quest.island.island_levels import LESSONS
from tests.island.test_board_workspace import BoardWindowFixture, pg


class CurrentFocus(BoardWindowFixture):
    def enter(self, steady=False):
        self.app.settings["reduced_motion"] = self.g.c.reduced_motion = steady
        self.begin(4)
        self.g.teach()
        self.frame()
        self.key(pg.K_c)
        return self.g.led_lab

    def evidence(self):
        with (
            patch.object(self.g.c, "text", wraps=self.g.c.text) as captions,
            patch.object(lab, "focus_corners", wraps=lab.focus_corners) as focus,
        ):
            self.frame(.04)
        return [call.args[0] for call in captions.call_args_list], focus.call_args_list

    def test_more_points_to_the_actual_reading_parts_drop_and_calculation(self):
        demo = self.enter()
        self.key(pg.K_KP2)
        self.key(pg.K_TAB)
        self.assertEqual((demo.ohms, demo.solutions), (800, {2}))
        original = self.g.snapshot(), self.g.hints, self.g.past[:]
        volts = 5 - demo.lamp.profile.forward_v
        slots = {pg.Rect(rect.centerx - 64, 270, 128, 50).center for rect in lab.SLOTS[:2]}
        for i, (cue, reading, expected) in enumerate((
            ("Read the meter", f"{demo.ma:.1f} mA through the whole loop", {lab.METER.center, lab.READING.center}),
            ("Add the resistors", "330 + 470 = 800 Ω", slots | {lab.TOTAL.center}),
            ("Split the supply", f"5 V = {demo.lamp.profile.forward_v:g} V at LED + {volts:g} V at resistors",
             slots | {lab.SUPPLY.center, lab.LAMP.center}),
            ("Calculate current", f"{volts:g} V ÷ 800 Ω × 1,000 = {demo.ma:.1f} mA",
             {lab.TOTAL.center, lab.READING.center}),
        ), start=1):
            if i % 2:
                self.key(pg.K_h, delay=.016)
            else:
                self.click(lab.CLUE.center, delay=.016)
            captions, focus = self.evidence()
            self.assertIn(f"{i}/4   {cue}", captions)
            self.assertIn(reading, captions)
            self.assertEqual({call.args[1].center for call in focus}, expected)
            self.assertLess(max(call.args[2] for call in focus), .32)
        self.key(pg.K_h)
        self.assertEqual(demo.hint, 1)
        self.key(pg.K_s)
        self.assertFalse(demo.hint)
        self.assertFalse(self.evidence()[1])
        self.assertEqual((self.g.snapshot(), self.g.hints, self.g.past), original)

    def test_open_switch_clues_settle_and_the_safety_control_stays_open(self):
        demo = self.enter(steady=True)
        self.click(lab.SLOTS[0].center)
        self.key(pg.K_s)
        self.assertFalse(demo.closed)
        self.assertIn("stays open", demo.message)
        self.assertEqual(demo.ma, 0)
        self.key(pg.K_h)
        captions, focus = self.evidence()
        self.assertIn("1/2   Find the gap", captions)
        self.assertIn("Open loop · 0.0 mA", captions)
        self.assertEqual([call.args[1] for call in focus], [lab.GAP, lab.READING])
        self.assertTrue(all(call.args[2] == .32 for call in focus))
        self.click(lab.CLUE.center)
        captions, focus = self.evidence()
        self.assertIn("2/2   Check the resistor slots", captions)
        self.assertIn("No resistor. The switch stays open.", captions)
        self.assertEqual(len(focus), 4)
        self.key(pg.K_3)
        self.assertEqual((demo.ohms, demo.ma, demo.hint), (680, 0, 0))
        self.key(pg.K_s)
        self.assertEqual(demo.solutions, {1})

    def test_no_lamp_sheet_has_no_current_lab_entry(self):
        level = LESSONS[5]
        game = SimpleNamespace(mode="sheet", level=level, sheet_module=level.modules[0])
        self.assertTrue(game.sheet_module.ohms)
        self.assertFalse(lab.available(game))
