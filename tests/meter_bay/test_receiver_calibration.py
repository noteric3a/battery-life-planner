"""Check the receiver work orders against an independent divider calculation."""

import unittest

from battery_quest.meter_bay import receiver_calibration as receiver


class ReceiverCalibrationTests(unittest.TestCase):
    def test_each_job_accepts_two_parts_and_preserves_frequency(self):
        for job, frequency, valid in ((0, 800, {1500, 2000}), (1, 1200, {560, 680})):
            wins = set()
            test = receiver.ReceiverCalibration(job)
            for index, ohms in enumerate(receiver.SPARES):
                with self.subTest(job=job, part=ohms):
                    source = receiver.scope_read(job, index, receiver.INPUT)
                    tap = receiver.scope_read(job, index, receiver.TAP)
                    ratio = 1000 / (ohms + 1000)
                    self.assertEqual((source.error, tap.error), ("", ""))
                    self.assertAlmostEqual(source.amplitude, 2)
                    self.assertAlmostEqual(tap.amplitude, 2 * ratio)
                    self.assertAlmostEqual(tap.value, 2.5 * ratio)
                    self.assertEqual((source.frequency, tap.frequency), (frequency, frequency))
                    self.assertAlmostEqual(tap.phase, source.phase)
                    test.select(index)
                    test.choose_probe(receiver.INPUT)
                    test.log(0)
                    self.assertFalse(test.ready)
                    test.choose_probe(receiver.TAP)
                    test.log(0)
                    if test.ready:
                        wins.add(ohms)
            self.assertEqual(wins, valid)

    def test_a_restored_receipt_recomputes_the_range_and_rejects_bad_evidence(self):
        passing = receiver.SPARES.index(1500)
        record = {"job": 0, "part": passing, "tap_part": passing,
                  "input_logged": True, "tap_current": True, "probe": receiver.TAP}
        self.assertTrue(receiver.ReceiverCalibration.from_record(record).ready)
        for override in ({"job": 1}, {"part": 0}, {"input_logged": 1}, {"tap_current": False},
                         {"tap_current": 1}, {"tap_part": True}):
            with self.subTest(override=override):
                self.assertFalse(receiver.ReceiverCalibration.from_record({**record, **override}).ready)
        for override in ({"job": True}, {"job": 2}, {"part": -1}, {"part": len(receiver.SPARES)}):
            with self.subTest(override=override):
                self.assertIsNone(receiver.ReceiverCalibration.from_record({**record, **override}))
