"""Verify probe readings against closed-form circuits and common learner mistakes."""

import unittest
from math import pi, sqrt, tau

from battery_quest.meter_bay.bench_meter import Reading, measure

SUPPLY = {"+": 5.0, "-": 0.0}


class MeterTests(unittest.TestCase):
    """Cover multimeter modes, probe order and invalid measurements."""

    def test_missing_leads_and_power(self):
        """Require both probes and the correct supply state for every instrument."""
        for mode in ("V", "mA", "Ω", "Scope"):
            with self.subTest(mode=mode):
                missing = measure(mode, None, "-", [], SUPPLY, powered=mode != "Ω")
                self.assertIsNone(missing.value)
                self.assertIn("tip", missing.error)
                wrong_power = measure(mode, "+", "-", [], SUPPLY, powered=mode == "Ω")
                self.assertIsNone(wrong_power.value)
                self.assertIn("power", wrong_power.error)

    def test_effective_resistance_with_sources_disconnected(self):
        """Measure a series-parallel network in either direction with power removed."""
        # 1 kΩ in series with two parallel 2 kΩ resistors. Supply pins stay separate.
        parts = [("+", 1, 1000), (1, "-", 2000), ("-", 1, 2000)]
        for red, black in (("+", "-"), ("-", "+")):
            reading = measure("Ω", red, black, parts, SUPPLY, powered=False)
            self.assertEqual(reading.unit, "Ω")
            self.assertAlmostEqual(reading.value, 2000)
        self.assertAlmostEqual(measure("Ω", 1, "-", parts, SUPPLY, powered=False).value, 1000)

    def test_continuity_and_open_circuit(self):
        """Distinguish a shared net from an open DC path through a capacitor."""
        self.assertEqual(measure("Ω", 0, 0, [], {}, powered=False), Reading(0, "Ω"))
        reading = measure("Ω", 0, 1, [(0, 2, 1000)], {}, powered=False, capacitor=(2, 1, 1e-6))
        self.assertIsNone(reading.value)
        self.assertIn("OL", reading.error)

    def test_signed_voltage_and_floating_island(self):
        """Check signed divider readings and flag probes on disconnected nodes."""
        tap = (0, 3)
        parts = [("+", tap, 1000), (tap, "-", 4000), (tap, tap, 100), ("x", "y", 200)]
        self.assertAlmostEqual(measure("V", tap, "-", parts, SUPPLY).value, 4)
        self.assertAlmostEqual(measure("V", tap, "+", parts, SUPPLY).value, -1)
        self.assertEqual(measure("V", "+", "-", [], SUPPLY), Reading(5, "V"))
        self.assertEqual(measure("V", tap, tap, parts, SUPPLY), Reading(0, "V"))
        self.assertIsNone(measure("V", "x", "-", parts, SUPPLY).value)

    def test_current_insertion_sign_and_parallel_branch(self):
        """Measure only the bridged branch and reverse the sign when tips swap."""
        parts = [("+", 1, 1000), (2, "-", 1000), ("+", "-", 100)]
        self.assertAlmostEqual(measure("mA", 1, 2, parts, SUPPLY).value, 2.5)
        self.assertAlmostEqual(measure("mA", 2, 1, parts, SUPPLY).value, -2.5)
        self.assertAlmostEqual(measure("mA", "+", 2, parts, SUPPLY).value, 5)
        self.assertAlmostEqual(measure("mA", "-", 1, parts, SUPPLY).value, -5)
        # Removing the meter leaves the original open gap.
        self.assertAlmostEqual(measure("V", 1, 2, parts, SUPPLY).value, 5)

    def test_dc_levels_use_the_same_solution_as_the_meter(self):
        parts = [("+", "tap", 1000), ("tap", "-", 3000)]
        for pair, levels in ((("+", "tap"), (5, 3.75)), (("tap", "+"), (3.75, 5)),
                             (("tap", "tap"), (3.75, 3.75)), (("tap", "-"), (3.75, 0))):
            reading = measure("V", *pair, parts, SUPPLY)
            for actual, expected in zip(reading.tip_volts, levels, strict=True):
                self.assertAlmostEqual(actual, expected)
            self.assertAlmostEqual(reading.value, levels[0] - levels[1])
        for mode, contact, powered in (("V", "unused", True), ("V", "tap", False),
                                       ("Ω", "tap", False), ("Scope", "tap", True)):
            self.assertIsNone(measure(mode, contact, "-", parts, SUPPLY, powered=powered).tip_volts)

    def test_current_meter_errors(self):
        """Check the diagnostic for each unsafe or disconnected ammeter placement."""
        for red, black, message in (
            ("+", "-", "Short"),
            (0, 0, "strip"),
            (0, "x", "Open"),
            (0, "+", "resistor"),
        ):
            with self.subTest(red=red, black=black):
                reading = measure("mA", red, black, [("+", 0, 1000)], SUPPLY)
                self.assertIsNone(reading.value)
                self.assertIn(message, reading.error)


class ScopeTests(unittest.TestCase):
    """Check waveform measurements against the simulated test points."""

    def test_dc_coupling_and_reverse_polarity(self):
        """Confirm that reversing scope leads inverts the offset and shifts phase by π."""
        parts = [("+", 1, 1000), (1, "-", 1000)]
        self.assertEqual(measure("Scope", "+", "-", [], SUPPLY), Reading(5, "V"))
        result = measure("Scope", "-", 1, parts, SUPPLY, wave=("+", 2, 500))
        self.assertEqual(result.unit, "V")
        self.assertAlmostEqual(result.value, -2.5)
        self.assertAlmostEqual(result.amplitude, 1)
        self.assertAlmostEqual(abs(result.phase), pi)
        self.assertEqual(result.frequency, 500)

    def test_rc_cutoff_low_pass_and_high_pass(self):
        """Verify gain, phase and DC offset for both RC filter orientations at cutoff."""
        frequency = 1000
        capacitance = 1 / (tau * frequency * 1000)
        for resistor_end, cap_end, offset, phase in (("+", "-", 5, -pi / 4), ("-", "+", 0, pi / 4)):
            with self.subTest(resistor_end=resistor_end):
                parts = [(resistor_end, 1, 1000)]
                params = {"wave": ("+", 2, frequency), "capacitor": (cap_end, 1, capacitance)}
                result = measure("Scope", 1, "-", parts, SUPPLY, **params)
                self.assertAlmostEqual(result.value, offset)
                self.assertAlmostEqual(result.amplitude, sqrt(2))
                self.assertAlmostEqual(result.phase, phase)
                self.assertEqual(result.frequency, frequency)
                self.assertAlmostEqual(measure("V", 1, "-", parts, SUPPLY, **params).value, offset)
