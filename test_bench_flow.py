"""The moving markers on Meter Bay fixtures must follow the instrument connections."""

import os
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from bench_board import draw_bench, pad
from bench_session import Experiment
from console import SIZE, Console, font
from island_pulse import CYAN, YELLOW
from wiring import hole


class BenchFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.init()
        font.cache_clear()
        cls.c = Console(pg.display.set_mode(SIZE))

    @classmethod
    def tearDownClass(cls):
        font.cache_clear()
        pg.quit()

    def paths(self, s, t=0.5, *, color=YELLOW, steady=False):
        self.c.reduced_motion = steady
        with patch("bench_board.pulse") as pulse:
            legend = draw_bench(self.c, s, s.read(), None, None, t)
        self.assertEqual(bool(legend), pulse.called)
        paths = []
        for call in pulse.call_args_list:
            self.assertEqual(call.args[3], color)
            self.assertEqual(call.kwargs["steady"], steady)
            paths.append(tuple(call.args[1]))
        return paths

    def test_reversing_ac_heats_only_the_resistor_in_each_direction(self):
        self.c.reduced_motion = False
        s = Experiment(20)
        traces = []
        for t in (1, 3):
            with patch("island_pulse._heat") as heat:
                draw_bench(self.c, s, s.read(), None, None, t)
                heat.assert_called_once()
                traces.append(heat.call_args.args[1])
        self.assertEqual(traces[0], traces[1][::-1])

    def test_voltage_probes_do_not_conduct_or_reverse_current(self):
        s = Experiment(2)
        active = self.paths(s)
        self.assertEqual(len(active), 3)
        s.probe(pad("B"))
        s.probe(pad("A"))
        self.assertLess(s.read().value, 0)
        self.assertEqual(self.paths(s), active)
        s.power()
        self.assertFalse(self.paths(s))

    def test_meter_supplies_only_the_measured_path_in_ohms(self):
        s = Experiment(7)
        s.power()
        s.select("Ω")
        s.probe(hole(0, 15, 4))  # Same strip as B.
        self.assertFalse(self.paths(s))
        s.probe(pad("C"))
        # Two tips and only the second resistor.
        self.assertEqual(len(self.paths(s, color=CYAN)), 3)
        s.probe(pad("A"))
        s.probe(pad("C"))
        self.assertEqual(len(self.paths(s, color=CYAN)), 4)

    def test_open_branch_is_dark_until_meter_bridges_it(self):
        s = Experiment(14)
        s.power()
        s.link()
        s.power()
        upper = self.paths(s)
        self.assertEqual(len(upper), 3)  # Top resistor and its two supply leads.
        s.power()
        s.select("mA")
        s.probe(pad("A"))
        s.probe(pad("D"))
        self.assertFalse(self.paths(s))
        s.power()
        both = self.paths(s)
        self.assertEqual(len(both), 7)  # Lower branch adds resistor, return and both tips.
        self.assertTrue(set(upper).issubset(both))

    def test_filter_current_reverses_and_stops_at_the_plates(self):
        s = Experiment(20)
        charge = self.paths(s)
        self.assertEqual(len(charge), 5)
        self.assertLess(charge[-2][-1][0], charge[-1][0][0])
        self.assertEqual(self.paths(s, 2.5), [p[::-1] for p in charge])
        self.assertEqual(len(self.paths(s, 0, steady=True)), 5)

    def test_filter_ohmmeter_keeps_test_current_direction_with_generator_off(self):
        s = Experiment(20)
        s.power()
        s.select("Ω")
        s.probe(pad("A"))
        s.probe(pad("B"))
        self.assertAlmostEqual(s.read().value, 1000)
        paths = self.paths(s, color=CYAN)
        self.assertEqual(len(paths), 3)  # The two probes and the resistor only.
        self.assertEqual(self.paths(s, 2.5, color=CYAN), paths)
        for t in (0.5, 2.5):
            legend = draw_bench(self.c, s, s.read(), None, None, t)
            self.assertEqual(legend, (CYAN, "Meter test current  ·  supply off"))
        s.swap()
        self.assertEqual(self.paths(s, color=CYAN)[0], paths[0][::-1])
