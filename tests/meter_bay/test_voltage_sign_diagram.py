"""The board explains the polarity of the real voltage in both motion modes."""

import os
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from battery_quest.common.console import SIZE, Console, font
from battery_quest.common.wiring import TOP_MINUS, hole
from battery_quest.meter_bay import bench_board
from battery_quest.meter_bay.bench_board import pad
from battery_quest.meter_bay.bench_motion import MeterMotion
from battery_quest.meter_bay.bench_session import Experiment


class VoltageSignDiagram(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.init()
        font.cache_clear()
        cls.canvas = Console(pg.display.set_mode(SIZE))

    @classmethod
    def tearDownClass(cls):
        font.cache_clear()
        pg.quit()

    def render(self, s, age, steady, motion):
        c = self.canvas
        c.reduced_motion = steady
        c.animation_time = age
        motion.watch(c, s)
        with patch.object(bench_board, "center", wraps=bench_board.center) as text:
            bench_board.draw_bench(c, s, s.read(), None, None, age, motion=motion)
        plate = c.screen.subsurface(bench_board.VOLTAGE_CARD)
        terms = tuple(call.args[1] for call in text.call_args_list)
        return terms, pg.image.tobytes(plate, "RGB")

    def test_swapping_tips_updates_the_sign_immediately_and_animates_only_if_allowed(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                s = Experiment(2)
                motion = MeterMotion()
                s.probe(pad("A"))
                s.probe(hole(0, 15, 4))
                words, _ = self.render(s, 1, steady, motion)
                self.assertIn("Red higher", words)
                self.assertIn("5.00 V", words)
                s.log()
                s.advance()
                self.assertEqual(s.index, 1)
                s.swap()
                before = s.settings(), s.history[:], s.hints
                first, start = self.render(s, 1.5, steady, motion)
                next_frame, middle = self.render(s, 1.6, steady, motion)
                late, end = self.render(s, 1.9, steady, motion)
                self.assertEqual(first, next_frame)
                self.assertEqual(first, late)
                self.assertIn("Red lower", first)
                self.assertIn("−5.00 V", first)
                self.assertEqual(start == middle == end, steady)
                self.assertEqual((s.settings(), s.history, s.hints), before)
                s.log()
                self.assertEqual(s.history, ["5.00 V", "-5.00 V"])

    def test_the_comparison_requires_two_powered_connected_voltage_tips(self):
        s = Experiment(3)
        motion = MeterMotion()
        outcomes = {"Same level", "Red lower", "Red higher"}

        def words():
            return set(self.render(s, 1, True, motion)[0])

        s.probe(pad("-"))
        self.assertIn("Black tip", words())
        self.assertFalse(outcomes & words())
        s.probe(hole(0, 21, TOP_MINUS))
        self.assertEqual(outcomes & words(), {"Same level"})
        s.power()
        self.assertFalse(outcomes & words())
        s.select("mA")
        self.assertEqual(s.mode, "mA")
        self.assertFalse(outcomes & words())
        s.select("V")
        s.power()
        s.clear()
        s.probe(pad("-"))
        s.probe(hole(0, 20, 4))
        self.assertIsNotNone(s.read().fault_tip)
        self.assertFalse(outcomes & words())


if __name__ == "__main__":
    unittest.main()
