"""The shark points to an affected contact on the player's actual board."""

import unittest

from island_circuit import Circuit, pin_holes
from island_labs import ALL_LEVELS, REPAIRS
from test_island import BUILDS, build
from wiring import TOP_MINUS, TOP_PLUS, hole


class FaultTargets(unittest.TestCase):
    def test_reversed_led_is_identified_by_name_and_pin_across_all_islands(self):
        for index, level in enumerate(ALL_LEVELS):
            pins = pin_holes(level, range(len(level.modules)))
            for led in (part for part in level.modules if part.led):
                a, k = led.pins
                reversed_pins = {**pins, a: pins[k], k: pins[a]}
                for alternate in (False, True):
                    with self.subTest(level=index, led=a, alternate=alternate):
                        wires = build(reversed_pins, BUILDS[index], alternate)
                        circuit = Circuit(level, pins, wires)
                        self.assertIn(f"{led.label} is reversed", circuit.error)
                        self.assertIn(f"enters {a} and leaves {k}", circuit.error)
                        self.assertEqual(circuit.fault_hole, pins[a])
                        self.assertFalse(circuit.lit.intersection({a}))
                        self.assertFalse(any(a in row.lit for row in circuit.rows))

    def test_resistor_on_output_side_and_incomplete_branches(self):
        level = ALL_LEVELS[7]
        pins = pin_holes(level, range(len(level.modules)))
        for plan, expected in (
            ("A N1, N R2, R1 K, L -", True),
            ("A N1, N R2, R1 K", False),
            ("A N1, N R2, R1 L, K -", False),
        ):
            circuit = Circuit(level, pins, build(pins, plan))
            self.assertEqual("is reversed" in circuit.error, expected)
        level = ALL_LEVELS[1]
        pins = pin_holes(level, range(len(level.modules)))
        for plan in ("+ K, A R1", "+ A R1 R2, K -"):
            circuit = Circuit(level, pins, build(pins, plan))
            self.assertTrue(circuit.error)
            self.assertNotIn("is reversed", circuit.error)

    def test_wrong_half_adder_output_names_the_failing_bit_and_inputs(self):
        level = ALL_LEVELS[13]
        pins = pin_holes(level, range(len(level.modules)))
        swapped = "A X1 P1, B X2 P2, X L1, P L0, K0 R1, R2 -, K1 U1, U2 -"
        circuit = Circuit(level, pins, build(pins, swapped))
        self.assertIn("A=0, B=1", circuit.error)
        self.assertIn("L0 reads 0", circuit.error)
        self.assertIn("target is 1", circuit.error)
        self.assertEqual(circuit.fault_hole, pins["L0"])

    def test_open_path_and_repairs(self):
        for index, level in enumerate(ALL_LEVELS):
            pins = pin_holes(level, range(len(level.modules)))
            wires = build(pins, BUILDS[index], alternate=True)
            self.assertIsNone(Circuit(level, pins, wires).fault_hole)
            for a, b in wires:
                with self.subTest(level=index, missing=(a, b)):
                    circuit = Circuit(level, pins, [w for w in wires if w != (a, b)])
                    self.assertIn(circuit.fault_hole, pins.values())
                    self.assertIn(circuit.net(circuit.fault_hole), (circuit.net(a), circuit.net(b)))

    def test_short_points_to_actual_jumper_even_with_other_leads_on_same_net(self):
        level = ALL_LEVELS[1]
        pins = pin_holes(level, (None, None))
        self.assertIsNone(Circuit(level, pins, []).fault_hole)
        short = (hole(1, 13, 7), hole(1, 18, 9))
        wires = [
            (hole(0, 24, TOP_PLUS), hole(1, 13, 8)),
            (hole(1, 18, 7), hole(0, 26, TOP_MINUS)),
            short,
            (hole(1, 18, 6), hole(1, 28, 4)),
        ]
        self.assertIn(Circuit(level, pins, iter(wires)).fault_hole, short)

    def test_switch_conflict_and_unprotected_led(self):
        level = ALL_LEVELS[3]
        pins = pin_holes(level, range(3))
        short = Circuit(level, pins, build(pins, "+ S1, S2 -"))
        self.assertIn(short.fault_hole, (pins["S1"], pins["S2"]))
        level = ALL_LEVELS[8]
        pins = pin_holes(level, (0, 1, 12, None))
        self.assertEqual(Circuit(level, pins, build(pins, "A B")).fault_hole, pins["B"])
        bare = Circuit(level, pins, build(pins, "A P1, B P2, P L, K -"))
        self.assertFalse(bare.rows[0].lit)
        self.assertEqual(bare.bare_leds, {"L"})
        self.assertEqual(bare.fault_hole, pins["L"])

    def test_bypass_points_to_wire_across_resistor(self):
        level = ALL_LEVELS[22]
        repair = REPAIRS[1]
        pins = pin_holes(level, repair.slots)
        wires = repair.wires(level)
        self.assertIn(Circuit(level, pins, wires).fault_hole, next(reversed(wires)))

    def test_two_interchangeable_resistors_cannot_both_use_one_source(self):
        level = ALL_LEVELS[23]
        repair = REPAIRS[2]
        pins = pin_holes(level, repair.slots)
        wires = repair.wires(level)
        self.assertIn(Circuit(level, pins, wires).fault_hole, list(wires)[1])
