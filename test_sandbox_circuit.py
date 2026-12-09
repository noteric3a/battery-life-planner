"""Sandbox circuits have no target layout. Check their live electrical behavior."""

import unittest
from itertools import product

from island_circuit import pin_holes
from island_flow import trace
from sandbox_circuit import CATALOG, SandboxCircuit, make_level, next_id
from test_island import build


def board(keys, wiring="", *, alternate=False, switch_open=False, **bits):
    lesson = make_level(keys.split())
    pins = pin_holes(lesson, range(len(lesson.modules)))
    wires = build(pins, wiring, alternate) if wiring else []
    return SandboxCircuit(lesson, pins, wires, switch_open, bits)


class SandboxChecks(unittest.TestCase):
    def test_labels_stay_unique_across_families_and_deletions(self):
        level = make_level(list(CATALOG))
        self.assertEqual(len(level.pins), len(set(level.pins)))
        self.assertTrue(all(len(pin) <= 2 for pin in level.pins))
        keys, ids = ["green", "r330", "button", "nor"], [2, 2, 3, 2]
        level = make_level(keys, ids)
        self.assertEqual(level.inputs, "C")
        self.assertEqual(level.modules[0].pins, ("A2", "K2"))
        self.assertEqual(level.modules[-1].pins, ("X2", "Y2", "O2"))
        self.assertEqual(next_id(keys, ids, "red"), 1)
        self.assertIsNone(next_id(["switch"], [1], "switch"))
        self.assertIsNone(next_id(["button"] * 4, [1, 2, 3, 4], "button"))
        for bad_keys, bad_ids in (
            (["blue", "red"], [1, 1]),
            (["button"], [True]),
            (["button"], [5]),
            (["and"], [0]),
            (["or"], []),
            (["invalid"], [1]),
        ):
            with self.assertRaises(ValueError):
                make_level(bad_keys, bad_ids)

    def test_free_layout_with_multiple_lamps_and_no_goal(self):
        self.assertFalse(board("").error)
        for alternate in (True, False):
            c = board(
                "blue r220 green r1000 red r330",
                "+ A1 R2, K1 T1, R1 - K2, T2 A2",
                alternate=alternate,
            )
            self.assertFalse(c.error)
            self.assertEqual(c.lit, {"A1", "A2"})
            self.assertEqual(set(trace(c).leds), c.lit)
        self.assertFalse(board("blue red r680", "+ A1, K1 A2, K2 R1, T1 -").lit)
        self.assertTrue(board("green red r680", "+ A1, K1 A2, K2 R1, T1 -").lit)

    def test_shorts_and_unprotected_leds(self):
        for keys, wiring in (("", "+ -"), ("switch", "+ S1, S2 -"), ("button", "A +")):
            c = board(keys, wiring)
            self.assertTrue(c.short)
            self.assertTrue(c.fault_hole)
            self.assertFalse(trace(c).wires)
        c = board("red r330", "+ A1 R1 T1, K1 -")
        self.assertEqual(c.bare_leds, {"A1"})
        self.assertEqual(c.fault_hole, c.pins["A1"])
        self.assertFalse(trace(c).leds)
        short = board("switch", "+ S1, S2 -")
        self.assertIn(short.fault_hole, (short.pins["S1"], short.pins["S2"]))
        self.assertIsNone(short.fault_wire)  # The internal switch contact is not a jumper.

    def test_reversed_fixed_supply_and_intentionally_active_low_indicator(self):
        c = board("red r330", "+ T1, R1 K1, A1 -")
        self.assertIn("reversed", c.error)
        self.assertFalse(c.lit)
        plan = "+ R1, T1 A1, K1 A"
        self.assertEqual(board("button red r330", plan, A=0).lit, {"A1"})
        off = board("button red r330", plan, A=1)
        self.assertFalse(off.error)
        self.assertFalse(off.lit)

    def test_switch_can_gate_light_or_logic(self):
        for keys, plan in (
            ("switch red r330", "+ R1, T1 S1, S2 A1, K1 -"),
            ("switch button not red r330", "A S1, S2 X1, O1 R1, T1 A1, K1 -"),
        ):
            c = board(keys, plan)
            self.assertFalse(c.error)
            self.assertIn(("S1", "S2"), trace(c).parts)
            self.assertIn("A1", trace(c).leds)
            self.assertFalse(board(keys, plan, switch_open=True).lit)

    def test_live_buttons_drive_every_gate(self):
        table = {"and": "0001", "or": "0111", "xor": "0110", "nand": "1110", "nor": "1000"}
        for op, expected in table.items():
            for (a, b), bit in zip(product((0, 1), repeat=2), expected):
                c = board(
                    f"button button {op} green r330",
                    "A X1, B Y1, O1 A1, K1 T1, R1 -",
                    A=a,
                    B=b,
                )
                self.assertFalse(c.error)
                self.assertEqual(c.rows[0].levels["O1"], int(bit))
                self.assertEqual("A1" in trace(c).leds, bit == "1")
        self.assertIn("Logic loop", board("not not", "O1 X2, O2 X1").error)
        self.assertIn("X1", board("not").error)

    def test_parallel_chains_trace_every_component_once(self):
        # Eleven groups of three parallel branches imply 177147 full paths.
        level = make_level(["r330"] * 33 + ["red"])
        pins = pin_holes(level, range(len(level.modules)))
        junctions = [["+"]] + [[] for _ in range(11)]
        for i, part in enumerate(level.modules[:-1]):
            junctions[i // 3].append(part.pins[0])
            junctions[i // 3 + 1].append(part.pins[1])
        junctions[-1].append("A1")
        wires = build(pins, ", ".join(" ".join(group) for group in junctions) + ", K1 -")
        circuit = SandboxCircuit(level, pins, wires)
        self.assertEqual(circuit.lit, {"A1"})
        self.assertEqual(len(trace(circuit).parts), 34)
