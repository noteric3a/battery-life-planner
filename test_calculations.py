"""Hand checks for the equations, independent of the workbench and its dependencies."""

import math
import unittest

import calculations


class CalculationChecks(unittest.TestCase):
    def test_power_in_watts_and_milliwatts(self):
        current_a = calculations.milliamps_to_amps(400)
        self.assertEqual(current_a, 0.4)
        self.assertEqual(calculations.power(current_a, 5), 2)
        self.assertEqual(calculations.power(400, 5), 2000)
        self.assertEqual(calculations.watts_to_milliwatts(2), 2000)
        self.assertEqual(calculations.battery_current_ma(2000, 10, 0.8), 250)

    def test_only_visited_states_contribute_to_peak_current(self):
        self.assertEqual(calculations.peak_current_ma(100, 4, 0), 4)
        self.assertEqual(calculations.peak_current_ma(4, 100, 1), 4)
        self.assertEqual(calculations.peak_current_ma(4, 100, 0.25), 100)
        self.assertEqual(calculations.average_current_ma(4, 100, 0.25), 76)

    def test_series_leds_and_unequal_resistors(self):
        forward_v = calculations.series_voltage_drop_v([1.9, 1.9])
        headroom_v = calculations.voltage_headroom_v(5, forward_v)
        total_ohms = calculations.series_resistance_ohms([100, 200])
        self.assertAlmostEqual(calculations.ohms_law_current_ma(headroom_v, total_ohms), 4)
        self.assertAlmostEqual(calculations.voltage_divider_v(headroom_v, 100, total_ohms), 0.4)
        self.assertAlmostEqual(calculations.voltage_divider_v(headroom_v, 200, total_ohms), 0.8)

    def test_energy_and_depletion(self):
        self.assertEqual(calculations.nominal_energy_wh(1000, 10), 10)
        usable_wh = calculations.usable_energy_wh(1000, 10, 0.8)
        load_w = calculations.total_power([0.5, 1.5])
        self.assertEqual(calculations.runtime_hours(usable_wh, load_w), 4)
        self.assertEqual(calculations.runtime_hours(usable_wh, 0), math.inf)
        self.assertEqual(calculations.remaining_energy_wh(usable_wh, load_w, 1.5), 5)
        self.assertEqual(calculations.remaining_energy_wh(usable_wh, load_w, 5), 0)
