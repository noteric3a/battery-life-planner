"""Verify both physical circuit routes and electrically misleading outputs."""

import unittest

from battery_quest.island.message_receiver import STOP, command
from tests.island.test_island_flow import board


class MessageReceiverChecks(unittest.TestCase):
    def test_all_messages_on_both_physical_routes(self):
        for plan, spare_contacts in (
            ("A X1, B X2, X Y1, C Y2, Y L, K R1, R2 -", False),
            ("C X2, A X1, X Y2, B Y1, Y R2, R1 L, K -", True),
        ):
            circuit = board(STOP, plan, alternate=spare_contacts)
            self.assertFalse(circuit.error)
            self.assertEqual([command(circuit, row) for row in circuit.rows], list("01101001"))
            readings = {row.inputs: command(circuit, row) for row in circuit.rows}
            # One corrupt bit gets caught. Two corrupt bits can still pass.
            self.assertEqual([readings[bits] for bits in ("100", "110", "111")], ["1", "0", "1"])

    def test_wrong_circuit_result_and_disconnected_result_are_distinct(self):
        bypass = board(STOP, "A X1, B X2, X Y1 L, C Y2, K R1, R2 -")
        floating = board(STOP, "A X1, B X2, X Y1, C Y2, K R1, R2 -")
        unsafe = board(STOP, "A X1, B X2, X Y1, C Y2, Y L, K -")
        for circuit in (bypass, floating, unsafe):
            self.assertTrue(circuit.error)
        self.assertEqual(command(bypass, bypass.rows[-1]), "0")
        self.assertEqual(command(floating, floating.rows[-1]), "?")
        self.assertEqual(command(unsafe, unsafe.rows[-1]), "!")
