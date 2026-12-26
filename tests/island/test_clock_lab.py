"""Exercise the memory trainer without changing any real breadboard state."""

from itertools import product
import unittest

import pygame as pg

from battery_quest.island import clock_lab
from tests.island import test_campaign as play


class ClockCases(unittest.TestCase):
    def test_every_rising_edge_from_both_old_values(self):
        # Entries are grouped by old Q. Within each, inputs count up from zero.
        for kind, cases in {"D": ("01", "01"), "T": ("01", "10"), "JK": ("0011", "1010")}.items():
            for q, inputs in enumerate(cases):
                for number, expected in enumerate(inputs):
                    with self.subTest(kind=kind, q=q, pattern=number):
                        chip = clock_lab.Register(kind, q=q)
                        chip.inputs = number
                        self.assertEqual(chip.sampled, int(expected))
                        self.assertEqual(chip.q, q)
                        chip.tick()
                        self.assertEqual(chip.q, int(expected))

    def test_every_jk_solution_and_a_missed_light(self):
        solutions = 0
        for plan in product(range(4), repeat=4):
            chip = clock_lab.Register("JK")
            for number in plan:
                chip.inputs = number
                chip.tick()
            if chip.done:
                self.assertEqual(tuple(q for _, q, _ in chip.history), clock_lab.TARGET)
                solutions += 1
        self.assertEqual(solutions, 16)
        chip = clock_lab.Register("T", inputs=1)
        chip.tick()
        chip.tick()
        self.assertEqual((chip.matched, chip.q), (1, 0))
        chip.tick()
        self.assertEqual((chip.matched, chip.q), (2, 1))


class ClockPlay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        self.p = play.CampaignChecks()
        self.addCleanup(self.p.doCleanups)
        self.p.setUp()
        self.app, self.g = self.p.app, self.p.g

    def key(self, key, *, repeat=False, mod=0):
        self.app.event(pg.event.Event(pg.KEYDOWN, key=key, repeat=repeat, mod=mod))

    def test_compare_all_chips_with_a_live_alternate_build(self):
        g = self.g
        g.begin(40)
        self.p.place_wires(40, alternate=True)
        self.app.draw()
        self.p.click((837, 35))
        self.app.draw()
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.key(pg.K_1)
        self.assertEqual((g.pin_setting, g.pin_stored), (0, 1))
        before = g.snapshot(), g.bits.copy(), g.stage, g.hints, g.past.copy()
        self.key(pg.K_c)
        self.key(pg.K_t)
        self.assertFalse(g.clock_lab.chip.history)
        self.app.draw()
        self.assertEqual(g.mode, "clock_lab")
        lab = g.clock_lab
        for i, sequence in enumerate(("1tt1t1t", "1t1t1tt", "1tt21t21t")):
            self.assertEqual(lab.index, i)
            self.app.draw()
            self.key(pg.K_1, mod=pg.KMOD_CTRL)
            self.key(pg.K_t, repeat=True)
            self.assertFalse(lab.chip.inputs or lab.chip.history)
            for letter in sequence:
                self.key(pg.key.key_code(letter))
                self.app.advance(.15)
                self.app.draw()
            self.assertTrue(lab.chip.done)
            self.key(pg.K_RIGHT)
        self.assertTrue(all(chip.done for chip in lab.chips))
        self.key(pg.K_LEFT)
        self.app.draw()
        self.key(pg.K_r)
        self.assertEqual([chip.matched for chip in lab.chips], [4, 4, 0])
        self.key(pg.K_ESCAPE)
        self.key(pg.K_t)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((g.mode, g.pin_setting, g.pin_stored), ("sheet", 0, 1))
        self.app.draw()
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.mode, "play")
        self.assertEqual((g.snapshot(), g.bits, g.stage, g.hints, g.past), before)

    def test_pointer_jk_and_still_capture_on_an_aurora_lesson(self):
        g = self.g
        self.app.settings["reduced_motion"] = g.c.reduced_motion = True
        g.begin(50)
        g.teach()
        before = g.example.bits.copy()
        g.datasheet(next(m for m in g.level.modules if "D1" in m.pins))
        self.p.click(clock_lab.OPEN.center)
        self.p.click(clock_lab.TABS[2].center)
        chip = g.clock_lab.chip
        self.p.click((220, 290))
        self.p.click((220, 369))
        self.assertEqual((chip.inputs, chip.q), (3, 0))
        self.p.click(clock_lab.TICK.center)
        self.assertEqual((chip.inputs, chip.q), (3, 1))
        self.app.advance(.02)
        self.app.draw()
        area = self.p.surface.subsurface((110, 209, 1060, 500))
        first = pg.image.tobytes(area, "RGB")
        self.app.advance(.75)
        self.app.draw()
        self.assertTrue(pg.image.tobytes(area, "RGB") == first)
        self.p.click(clock_lab.BACK.center)
        self.assertEqual(g.sheet_module.pins, ("D1", "Q1"))
        self.p.click((1100, 62))
        self.assertEqual((g.mode, g.example.bits), ("lesson", before))
