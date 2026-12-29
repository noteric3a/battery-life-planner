"""Check the diagnostic test against independent divider voltages."""

import unittest
from itertools import permutations

from battery_quest.common.wiring import hole
from battery_quest.meter_bay.bench_board import pad
from battery_quest.meter_bay.sensor_check import SensorCheck, at_pair


class SensorCheckTests(unittest.TestCase):
    def test_every_named_pair_uses_its_signed_voltage_in_both_faults(self):
        cases = {
            "B": {"A": 0, "B": 3.75, "C": 5, "D": 5, "E": 2.5, "F": 0, "+": 5, "-": 0},
            "E": {"A": 0, "B": 2.5, "C": 5, "D": 5, "E": 3.75, "F": 0, "+": 5, "-": 0},
        }
        for fault, potentials in cases.items():
            check = SensorCheck(fault)
            other = cases["E" if fault == "B" else "B"]
            for a, b in permutations(potentials, 2):
                with self.subTest(fault=fault, red=a, black=b):
                    red, black = pad(a), pad(b)
                    expected = potentials[a] - potentials[b]
                    self.assertAlmostEqual(at_pair(check.bench, red, black).value, expected)
                    evidence = check.evidence(red, black)
                    if expected == other[a] - other[b]:
                        self.assertIsNone(evidence)
                    else:
                        self.assertAlmostEqual(evidence.value, expected)

    def test_inconclusive_or_floating_saved_pair_cannot_restore_tag(self):
        plus, minus = pad("+"), pad("-")
        for pair in ((plus, minus), (pad("B"), hole(0, 2, 4)), (minus, minus)):
            with self.subTest(pair=pair):
                record = {"fault": "B", "tips": [list(plus), list(minus)],
                          "witness": [list(tip) for tip in pair], "tag": "B"}
                field = SensorCheck.from_record(record)
                self.assertEqual((field.bench.red, field.bench.black), (plus, minus))
                self.assertIsNone(field.witness)
                self.assertFalse(field.tagged)
                self.assertEqual(field.phase, "test")
