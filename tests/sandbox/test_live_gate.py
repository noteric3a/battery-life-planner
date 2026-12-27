"""Verify the live diagram against actual gate drivers, not assumed button order."""

from itertools import product
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import pygame as pg

from battery_quest.sandbox import live_gate, part_examples
from battery_quest.sandbox.sandbox_library import card
from tests.island.test_board_workspace import BoardWindowFixture
from tests.sandbox.test_sandbox_circuit import board


def observe(circuit, *contacts):
    tips = tuple(circuit.pins[p] for p in contacts) or None
    game = SimpleNamespace(mode="play", circuit=circuit, tips=tips, input_pause="", alert=False,
                           live=circuit.rows[0] if circuit.rows else None)
    return live_gate.read(game)


class LiveLogic(unittest.TestCase):
    def test_inputs_follow_the_actual_sources_even_through_a_resistor(self):
        tables = {"and": "0001", "or": "0111", "xor": "0110", "nand": "1110", "nor": "1000"}
        for op, (a, b), alternate in product(tables, product((0, 1), repeat=2), (True, False)):
            circuit = board(f"button button {op} r330", "B R1, T1 X1, A Y1", A=a, B=b, alternate=alternate)
            reading = observe(circuit, "O1", "-")
            self.assertEqual(reading, observe(circuit))
            self.assertEqual(reading.inputs, (("B", "X1", b), ("A", "Y1", a)))
            self.assertEqual(reading.bit, int(tables[op][2 * b + a]))
            for pair in (("O1",), ("-", "O1"), ("O1", "+"), ("X1", "-")):
                self.assertIsNone(observe(circuit, *pair))

    def test_output_driver_and_voltage_are_distinct_when_not_is_off(self):
        for rail, voltage in (("+", "5.00 V"), ("-", "0.00 V"), (None, "Floating")):
            circuit = board("button button not r330", "B X1, A O1-" + (f", O1 R1, T1 {rail}" if rail else ""),
                            A=1, B=0)
            reading = observe(circuit, "O1", "-")
            self.assertEqual(reading.inputs, (("B", "IN", 0), ("A", "EN", 1)))
            self.assertIsNone(reading.bit)
            self.assertTrue(circuit.probe_dc(circuit.pins["O1"], circuit.pins["-"]).startswith(voltage))
            self.assertIn("Other parts" if rail else "No fixed voltage", reading.caption)
            self.assertIsNone(observe(circuit, "O1-", "-"))

    def test_two_stages_require_a_measurement_and_follow_the_probed_stage(self):
        circuit = board("button and xor", "A X1, + Y1, O1 X2, A Y2", A=1)
        self.assertIsNone(observe(circuit))
        first = observe(circuit, "X2", "-")
        second = observe(circuit, "O2", "-")
        self.assertEqual((first.op, first.output, first.bit), ("AND", "O1", 1))
        self.assertEqual((second.op, second.output, second.bit), ("XOR", "O2", 0))
        self.assertEqual(second.inputs, (("O1", "X2", 1), ("A", "Y2", 1)))

    def test_shared_enable_reports_the_measured_chip_even_if_another_fault_is_first(self):
        circuit = board("button button not not", "A X1 X2, B O1- O2-", B=1)
        self.assertIsNone(observe(circuit))
        for output in ("O1", "O2"):
            reading = observe(circuit, output, "-")
            self.assertEqual((reading.output, reading.bit), (output, None))
            self.assertEqual(reading.inputs[1], ("B", "EN", 1))
            self.assertIn(output, reading.caption)

    def test_not_live_card_checks_the_suggested_input_before_showing_it(self):
        for button, bit in (("A", 0), ("B", 1)):
            plan = f"B X1, A O1-, {button} A1, K1 -"
            unsafe = board("button button not red", plan, B=1 - bit)
            protected = board("button button not red r330", plan.replace("K1 -", "K1 R1, T1 -"), B=1 - bit)
            for c, text in ((unsafe, "Check LED A1 first."), (protected, f"Try {button}")):
                reading = observe(c, "O1", "-")
                self.assertEqual(reading.bit, bit)
                self.assertIn(text, reading.caption)
                self.assertEqual(reading, observe(c))

    def test_unresolved_inputs_and_wiring_faults_never_turn_into_a_zero(self):
        for circuit in (board("button and", "A X1"), board("button not", "A O1-", A=1),
                        board("button not", "A X1, + -"), board("not", "O1 X1"),
                        board("button not red", "A X1, O1 A1, K1 -")):
            self.assertTrue(circuit.error)
            self.assertIsNone(observe(circuit))
            self.assertIsNone(observe(circuit, "O1", "-"))


class LiveGateWindow(BoardWindowFixture):
    def setUp(self):
        super().setUp()
        self.g.open_logic_board()
        self.frame()
        self.key(pg.K_F2)
        self.key(pg.K_n)
        self.s = self.g.sandbox

    def display(self):
        with patch.object(live_gate, "draw", wraps=live_gate.draw) as draw:
            self.frame()
        if draw.called:
            return draw.call_args.args[1]

    def test_live_signals_yield_to_library_and_probe_gestures_without_altering_the_save(self):
        s = self.s
        before = s.snapshot(), s.path.read_bytes(), s.tips.copy(), len(s.past)
        self.assertEqual(self.display().bit, 1)
        self.move(self.ui.project(card("nand").center))
        self.assertIsNone(self.display())
        self.move((2, 2))
        self.key(pg.K_TAB)
        self.assertIsNone(self.display())
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.display().bit, 1)
        self.key(pg.K_s)
        self.assertIsNone(self.display())
        self.key(pg.K_s)
        self.assertEqual(self.display().bit, 1)
        self.assertEqual((s.snapshot(), s.path.read_bytes(), s.tips, len(s.past)), before)

    def test_only_changed_traces_move_and_reduced_motion_is_immediate(self):
        c = self.s.c

        def picture():
            return pg.image.tobytes(c.screen.subsurface(part_examples.GUIDE), "RGB")

        for key, expected in ((pg.K_1, 0), (pg.K_2, None), (pg.K_2, 0)):
            c.reduced_motion = False
            self.key(key, .01)
            self.assertEqual(live_gate.read(self.s).bit, expected)
            first = picture()
            self.frame(.20)
            self.assertNotEqual(first, picture())
            self.frame(.27)
            settled = picture()
            c.reduced_motion = True
            self.frame(.20)
            self.assertEqual(picture(), settled)
