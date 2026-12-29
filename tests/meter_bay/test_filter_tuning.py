"""Verify the two filter jobs against the analytic RC transfer function."""

import unittest
from itertools import product
from math import atan, hypot, tau

from battery_quest.meter_bay.filter_tuning import CAPACITORS, JOBS, RESISTORS, FilterTuning


class FilterTuningTests(unittest.TestCase):
    def test_all_part_pairs_match_the_low_pass_equations(self):
        passing = ({(1, 3), (2, 2), (3, 1)}, {(0, 3), (1, 2), (2, 1), (3, 0)})
        for job, frequencies in enumerate(JOBS):
            wins = set()
            filter_test = FilterTuning(job)
            for r, c in product(range(len(RESISTORS)), range(len(CAPACITORS))):
                with self.subTest(job=job, resistor=r, capacitor=c):
                    filter_test.select(0, r)
                    filter_test.select(1, c)
                    filter_test.test(0)
                    expected_swings = []
                    for frequency, reading in zip(frequencies, filter_test.outputs, strict=True):
                        reactance_ratio = tau * frequency * RESISTORS[r] * CAPACITORS[c] * 1e-9
                        expected_swing = 4 / hypot(1, reactance_ratio)
                        expected_swings.append(expected_swing)
                        self.assertFalse(reading.error)
                        self.assertEqual(reading.frequency, frequency)
                        self.assertAlmostEqual(reading.value, 2.5)
                        self.assertAlmostEqual(2 * reading.amplitude, expected_swing)
                        self.assertAlmostEqual(reading.phase, -atan(reactance_ratio))
                    keeps_signal = expected_swings[0] >= 3.60
                    quiets_noise = expected_swings[1] <= 1.10
                    self.assertEqual((filter_test.result.pass_signal, filter_test.result.pass_noise),
                                     (keeps_signal, quiets_noise))
                    self.assertEqual(filter_test.ready, keeps_signal and quiets_noise)
                    if filter_test.ready:
                        wins.add((r, c))
            self.assertEqual(wins, passing[job])

    def test_weak_and_strong_pairs_fail_different_checks(self):
        for job in range(len(JOBS)):
            for pair, expected in (((0, 0), (True, False)), ((3, 3), (False, True))):
                with self.subTest(job=job, pair=pair):
                    filter_test = FilterTuning(job)
                    filter_test.select(0, pair[0])
                    filter_test.select(1, pair[1])
                    filter_test.test(0)
                    result = filter_test.result
                    self.assertEqual((result.pass_signal, result.pass_noise), expected)
                    self.assertFalse(filter_test.ready)

    def test_a_saved_test_never_uses_unvalidated_parts_or_saved_results(self):
        for bad in ((True, 3), (2, -1), (4, 0), (2,), "2,2"):
            with self.subTest(parts=bad):
                self.assertIsNone(FilterTuning.from_record({"job": 0, "parts": bad, "tested": (2, 2)}))
                record = {"job": 0, "parts": (2, 2), "tested": bad, "ready": True}
                resumed = FilterTuning.from_record(record)
                self.assertIsNone(resumed.tested)
                self.assertFalse(resumed.ready)
        record = {"job": 0, "parts": (3, 3), "tested": (3, 3), "result": [3.9, 0.4]}
        resumed = FilterTuning.from_record(record)
        self.assertFalse(resumed.ready)
        self.assertFalse(resumed.result.pass_signal)
        self.assertTrue(resumed.result.pass_noise)
