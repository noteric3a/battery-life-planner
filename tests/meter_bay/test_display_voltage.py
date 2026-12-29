"""Check whether logged divider readings belong to the display input."""

import unittest

from battery_quest.meter_bay import display_voltage


class DisplayVoltageTests(unittest.TestCase):
    def test_an_already_correct_order_can_be_verified_from_either_return_contact(self):
        for job, order in ((0, 1), (1, 0)):
            for return_contact in ("C", "-"):
                with self.subTest(job=job, return_contact=return_contact):
                    check = display_voltage.DisplayVoltage(job, order)
                    self.assertFalse(check.ready)
                    check.place("B")
                    check.place(return_contact)
                    check.log()
                    self.assertTrue(check.ready)
                    self.assertAlmostEqual(check.recorded, display_voltage.TARGETS[job])
                    saved = check.capture()
                    self.assertTrue(display_voltage.DisplayVoltage.from_record(saved).ready)
                    self.assertFalse(display_voltage.DisplayVoltage.from_record({**saved, "log": ["A", "B"]}).ready)
                    self.assertFalse(display_voltage.DisplayVoltage.from_record({**saved, "order": 1 - order}).ready)
                    check.swap_parts()
                    check.swap_parts()
                    self.assertFalse(check.ready)
