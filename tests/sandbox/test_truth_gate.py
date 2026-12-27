"""Separate a NOT output driver's state from the pin voltage and meter delta."""

import unittest
from unittest.mock import patch

import pygame as pg

from battery_quest.common.wiring import normalized_wire
from battery_quest.sandbox import sandbox_library as library, truth_gate
from battery_quest.sandbox.sandbox_circuit import SandboxCircuit
from tests.island.test_board_workspace import BoardWindowFixture
from tests.sandbox.test_sandbox_circuit import board


NOTS = (("O1", "NOT"), ("O2", "NOT"), ("O3", "NOT"))


def selected(circuit, *pins):
    tips = tuple(circuit.pins[p] for p in pins)
    return [(row, truth_gate.select(row, NOTS)) for row in circuit.truth_samples(circuit.switch_open, tips)]


class TruthReadings(unittest.TestCase):
    def test_off_is_independent_of_the_voltage_and_probe_order(self):
        for pin, volts, flipped in (("+", "5.00 V", "-5.00 V"), ("-", "0.00 V", "0.00 V"),
                                    (None, "FLOAT", "FLOAT")):
            wiring = "A X1, B O1-" + (f", O1 R1, T1 {pin}" if pin else "")
            c = board("button button not r330", wiring)
            for probes, delta in ((("O1", "-"), volts), (("-", "O1"), flipped),
                                  (("+", "-"), "5.00 V"), ((), None)):
                rows = selected(c, *probes)
                for i, bit in ((0, 1), (2, 0)):
                    self.assertEqual(rows[i][1], ("O1", False, bit, f"{bit * 5}.00 V"))
                for i in (1, 3):
                    row, diagram = rows[i]
                    self.assertEqual(diagram, ("O1", True, None, volts))
                    self.assertEqual(row.reading, delta)
                    self.assertEqual("floats" in diagram.caption, volts == "FLOAT")

    def test_voltage_uses_each_rows_switch_position_and_preserves_analog_values(self):
        c = board("button not r330 switch", "A O1-, + X1, O1 R1, T1 S1, S2 +")
        values = {row.inputs: diagram.volts for row, diagram in selected(c)}
        self.assertEqual((values["10"], values["11"]), ("FLOAT", "5.00 V"))
        c = board("button not r330 r330", "A O1-, - X1 T1, O1 R1 R2, T2 +")
        row, diagram = selected(c, "O1", "+")[1]
        self.assertEqual((row.reading, diagram.volts), ("-2.50 V", "2.50 V"))
        c = board("button not r330 red", "A O1-, + X1 T1, O1 A1 R1, - K1")
        row, diagram = selected(c, "O1", "-")[1]
        self.assertTrue(diagram.volts.startswith("≈ "))
        self.assertEqual(diagram.volts, row.reading)

    def test_measured_pin_has_priority_only_when_visible_and_powered(self):
        c = board("button not not r330", "A O1- O2-, - X1 X2, O2 R1, + T1")
        for probes in (("O2", "-"), ("-", "O2"), ("O2", "O1")):
            row, diagram = selected(c, *probes)[1]
            self.assertEqual(diagram, ("O2", True, None, "5.00 V"))
            self.assertEqual(truth_gate.select(row, NOTS[:1]).volts, "FLOAT")
            self.assertIsNone(truth_gate.select(row, (("A1", "LED"),)))
        c = board("button not not not", "A O3-, - X1 X3, O1 O2")
        wires = [w for w in c.wires if c.pins["O2+"] not in w]
        with_spare = SandboxCircuit(c.lesson, c.pins, wires)
        self.assertIn(c.blocks[1], with_spare.gate_supply_faults)
        self.assertEqual(selected(with_spare, "O1", "-")[1][1], ("O1", False, 1, "5.00 V"))

    def test_safety_and_unknown_rows_never_borrow_a_value(self):
        c = board("button not red", "A O1-, - X1 K1, O1 A1")
        self.assertIsNone(selected(c)[0][1])
        c = board("button not switch", "A X1, + S1, - S2", switch_open=True)
        blocked = [diagram for row, diagram in selected(c) if row.short]
        self.assertEqual(blocked, [None, None])
        c = board("button not", "A O1-")
        diagram = selected(c)[0][1]
        self.assertIsNone(diagram.bit)
        self.assertIn("input", diagram.caption)


class TruthGateWindow(BoardWindowFixture):
    def setUp(self):
        super().setUp()
        self.g.open_logic_board()
        self.frame()
        self.key(pg.K_F2)
        self.key(pg.K_n)
        self.s = self.g.sandbox

    def test_run_and_truth_follow_the_output_even_with_swapped_probes(self):
        s = self.s
        self.key(pg.K_m)
        del s.wires[normalized_wire(s.pins["T1"], s.pins["A1"])]
        s.wires[normalized_wire(s.pins["T1"], s.pins["+"])] = "Auto"
        s.update()
        self.key(pg.K_2)
        self.use(library.RUN.center, delay=10)
        self.assertIn("5.00 V", s.message)
        self.assertNotIn("float", s.message)
        self.key(pg.K_v)
        self.key(pg.K_s)
        self.assertEqual(s.manual_reading, "-5.00 V")
        original = s.snapshot(), len(s.past), s.tips.copy(), s.path.read_bytes()
        with patch.object(truth_gate, "draw", wraps=truth_gate.draw) as draw:
            self.key(pg.K_t)
            self.assertEqual(draw.call_args.args[2], ("O1", True, None, "5.00 V"))
            self.key(pg.K_UP)
            self.assertEqual(draw.call_args.args[2], ("O1", False, 1, "5.00 V"))
            self.key(pg.K_ESCAPE)
        self.assertEqual((s.snapshot(), len(s.past), s.tips, s.path.read_bytes()), original)

    def test_diagram_highlight_settles_and_reduced_motion_is_immediate(self):
        s = self.s
        self.key(pg.K_t)
        panel = library.truth_layout(s)[2]

        def image():
            return pg.image.tobytes(s.c.screen.subsurface((194, panel.bottom - 125, 892, 54)), "RGB")

        self.key(pg.K_DOWN, delay=.01)
        early = image()
        self.frame(.5)
        settled = image()
        self.assertNotEqual(early, settled)
        s.c.reduced_motion = True
        self.key(pg.K_UP)
        self.key(pg.K_DOWN, delay=.01)
        self.assertEqual(image(), settled)
        self.frame(.2)
        self.assertEqual(image(), settled)

    def test_release_with_led_load_never_suggests_turning_on_without_a_resistor(self):
        s = self.s
        self.key(pg.K_m)
        self.key(pg.K_2)
        before = normalized_wire(s.pins["T1"], s.pins["A1"])
        del s.wires[before]
        for left, right in (("O1", "A1"), ("T1", "+")):
            s.wires[normalized_wire(s.pins[left], s.pins[right])] = "Auto"
        s.update()
        self.assertIn("O1", s.circuit.disabled)
        self.assertNotIn("B", s.circuit.probe_enable_trials)
        with patch.object(library.board_text, "show", wraps=library.board_text.show) as show:
            self.frame()
        self.assertIn("Check the LED resistor first.", [call.args[2] for call in show.call_args_list])
        self.assertEqual(s.bits["B"], 1)
