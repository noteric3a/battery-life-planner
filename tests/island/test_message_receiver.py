"""Verify both physical circuit routes and electrically misleading outputs."""

import unittest
from unittest.mock import patch

from battery_quest.common import board_text
from battery_quest.common.wiring import normalized_wire
from battery_quest.island.message_receiver import STOP, command
from tests.island.test_board_workspace import BoardWindowFixture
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


class MessageReceiverWindow(BoardWindowFixture):
    def test_radio_mismatch_names_the_received_decision_and_goal(self):
        self.begin(STOP, wired=True)
        g = self.g
        g.c.reduced_motion = True
        check_bit = normalized_wire(g.pins["C"], g.pins["Y2"])
        color = g.wires.pop(check_bit)
        g.update()

        def readings():
            with (patch.object(g.c, "text", wraps=g.c.text) as text,
                  patch.object(board_text, "show", wraps=board_text.show) as fitted):
                self.frame()
            return ([call.args[0] for call in text.call_args_list]
                    + [call.args[2] for call in fitted.call_args_list])

        self.assertIn("No signal at Y2. Wire this input.", readings())
        g.wires[normalized_wire(g.pins["-"], g.pins["Y2"])] = color
        for inputs, expected in (("111", "Resend (0) · Goal Accept (1)"), ("101", "Accept (1) · Goal Resend (0)")):
            with self.subTest(inputs=inputs):
                g.bits.update(zip("ABC", map(int, inputs), strict=True))
                g.update()
                self.assertIn(expected, readings())
        g.bits.update(A=0, B=0, C=0)
        g.update()
        self.assertTrue(any(line.startswith("Live row passes") for line in readings()))
        g.wires[normalized_wire(g.pins["+"], g.pins["-"])] = color
        g.update()
        self.assertIn("Short detected. Use Check circuit.", readings())
