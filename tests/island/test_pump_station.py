"""Verify the pump responds to the built circuit and the tank independently."""

import unittest

from battery_quest.island.pump_station import pump_status
from tests.island.test_island_flow import board


class PumpStationChecks(unittest.TestCase):
    def test_two_valid_builds_and_all_tank_conditions(self):
        for plan, alternate in (
            ("+ V, - G, A I, B J, E L, K R1, R2 -", False),
            ("+ V, - G, A I, B J, E R2, R1 L, K -", True),
        ):
            circuit = board(16, plan, alternate=alternate)
            self.assertFalse(circuit.error)
            self.assertEqual(
                [pump_status(row.actual, row.inputs[1] == "1") for row in circuit.rows],
                ["Stopped", "Stopped", "Pumping", "Stopped"],
            )

    def test_command_without_cutoff_runs_dry(self):
        circuit = board(16, "+ V, - G, A I L, B J, K R1, R2 -")
        self.assertTrue(circuit.error)
        self.assertEqual(circuit.rows[3].actual, "1")
        self.assertEqual(pump_status(circuit.rows[2].actual, False), "Pumping")
        self.assertEqual(pump_status(circuit.rows[3].actual, True), "Dry run")

    def test_unknown_or_unsafe_runs_no_motor(self):
        floating = board(16, "+ V, A I, B J, E L, K R1, R2 -")
        bypassed = board(16, "+ V, - G, A I, B J, E L, K -")
        self.assertEqual(floating.rows[2].actual, "?")
        self.assertEqual(bypassed.rows[2].actual, "!")
        self.assertEqual(pump_status(floating.rows[2].actual, False), "No signal")
        self.assertEqual(pump_status(bypassed.rows[2].actual, False), "Check wiring")
