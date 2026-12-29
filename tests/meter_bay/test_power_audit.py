"""Check the Power Audit work order against independent series and parallel calculations."""

import json
import unittest
from fractions import Fraction
from itertools import product

from battery_quest.meter_bay.power_audit import JOBS, LOAD_VALUES, PowerAudit


GAPS = ("feed", "A", "B")


class PowerAuditTests(unittest.TestCase):
    def test_all_loads_and_switch_positions_match_independent_current_calculations(self):
        expect_jobs = (("A", 2000, Fraction(6)), ("B", 1500, Fraction(31, 5)))
        self.assertEqual(tuple(LOAD_VALUES), (1000, 1500, 1800, 2000, 2200))
        self.assertEqual(tuple((j.adjustable, j.fixed, j.limit) for j in JOBS),
                         tuple((tray, fixed, float(limit)) for tray, fixed, limit in expect_jobs))
        expected_wins = ({1500, 1800, 2000}, {1800, 2000})
        for job, (adjustable, fixed, limit) in enumerate(expect_jobs):
            wins = set()
            for index, active in product(range(len(LOAD_VALUES)), product((False, True), repeat=2)):
                with self.subTest(job=job, parts=LOAD_VALUES[index], active=active):
                    audit = PowerAudit(job=job)
                    audit.select_load(index)
                    for tray, on in zip(("A", "B"), active, strict=True):
                        if not on:
                            audit.toggle(tray)
                    self.assertEqual(audit.active, active)
                    expected = {}
                    for tray, on in zip(("A", "B"), active, strict=True):
                        resistance = LOAD_VALUES[index] if tray == adjustable else fixed
                        expected[tray] = Fraction(5000, resistance) if on else Fraction(0)
                    expected["feed"] = expected["A"] + expected["B"]

                    passing = (expected["feed"] <= limit
                               and all(expected[tray] >= Fraction(5, 2) for tray in ("A", "B")))
                    readings = ("B", "feed", "A") if job == 0 else ("A", "B", "feed")
                    for i, gap in enumerate(readings):
                        audit.select_gap(gap)
                        audit.test(0)
                        self.assertAlmostEqual(audit.receipts[gap], float(expected[gap]))
                        self.assertEqual(audit.ready, passing and i == len(readings) - 1)
                    self.assertAlmostEqual(audit.receipts["feed"], audit.receipts["A"] + audit.receipts["B"])
                    if audit.ready:
                        wins.add(LOAD_VALUES[index])
            self.assertEqual(wins, expected_wins[job])

    def test_only_setup_changes_make_recorded_measurements_stale(self):
        for job in range(len(JOBS)):
            with self.subTest(job=job):
                audit = PowerAudit(job=job)
                chosen = LOAD_VALUES.index(1800)
                audit.select_load(chosen)
                for gap in GAPS:
                    audit.select_gap(gap)
                    audit.test(0)
                self.assertTrue(audit.ready)
                measured = audit.receipts.copy()

                audit.select_load(chosen)
                audit.select_gap("feed")
                self.assertEqual(audit.receipts, measured)
                self.assertTrue(audit.ready)

                audit.toggle("B")
                self.assertEqual(audit.receipts, {})
                self.assertFalse(audit.ready)
                audit.toggle("B")
                self.assertEqual(audit.receipts, {})
                self.assertFalse(audit.ready)

                audit.select_gap("feed")
                audit.test(1)
                self.assertEqual(set(audit.receipts), {"feed"})
                audit.select_load(LOAD_VALUES.index(2000))
                self.assertEqual(audit.receipts, {})
                self.assertFalse(audit.ready)

    def test_restoring_measurements_recomputes_currents_and_validates_setup(self):
        audit = PowerAudit(job=1)
        audit.select_load(LOAD_VALUES.index(1800))
        audit.select_gap("B")
        audit.test(0)
        record = json.loads(json.dumps(audit.capture()))
        restored = PowerAudit.from_record(record)
        self.assertEqual(restored.load, audit.load)
        self.assertEqual(restored.active, audit.active)
        self.assertEqual(restored.location, "B")
        self.assertEqual(set(restored.receipts), {"B"})
        self.assertAlmostEqual(restored.receipts["B"], 5000 / 1800)
        self.assertFalse(restored.ready)

        fabricated = {**record, "load": 0, "measured": list(GAPS),
                      "receipts": {"feed": 5.0, "A": 2.5, "B": 2.5}, "ready": True}
        restored = PowerAudit.from_record(fabricated)
        self.assertAlmostEqual(restored.receipts["feed"], 5000 / 1500 + 5000 / 1000)
        self.assertFalse(restored.ready)

        for key, invalid in (("job", True), ("job", len(JOBS)), ("load", -1),
                             ("load", True), ("load", len(LOAD_VALUES)), ("active", [True, 1])):
            with self.subTest(field=key, value=invalid):
                self.assertIsNone(PowerAudit.from_record({**record, key: invalid}))
        for measured in ("A", [None]):
            with self.subTest(measured=measured):
                restored = PowerAudit.from_record({**record, "measured": measured})
                self.assertEqual(restored.receipts, {})
                self.assertFalse(restored.ready)
