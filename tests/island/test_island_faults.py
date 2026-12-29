"""The shark points to an affected contact on the player's actual board."""

from pathlib import Path
import subprocess
import sys
import unittest

from battery_quest.common.wiring import LOWER_MINUS, TOP_MINUS, TOP_PLUS, hole, normalized_wire
from battery_quest.island.fixture_names import fixture_name as model_fixture_name
from battery_quest.island.fixtures import fixture_name
from battery_quest.island.island_circuit import Circuit, pin_holes
from battery_quest.island.island_labs import ALL_LEVELS, REPAIRS
from battery_quest.island.island_levels import LESSONS
from tests.island.test_island import BUILDS, build


class FaultTargets(unittest.TestCase):
    """Trace a reported fault back to an affected breadboard contact."""

    def test_swapped_signals_require_a_full_table_match(self):
        def cross(plan, letter):
            return plan.replace(letter + "0", "@").replace(letter + "1", letter + "0").replace("@", letter + "1")

        for i in (20, 43, 44, 45, 49, 50):
            level = ALL_LEVELS[i]
            pins = pin_holes(level, range(len(level.modules)))
            for alternate in (False, True):
                with self.subTest(level=i, alternate=alternate):
                    for letter, part in (("L", "lamp"), ("D", "D")):
                        plan = cross(BUILDS[i], letter)
                        c = Circuit(level, pins, build(pins, plan, alternate))
                        self.assertIn(f"{part} signals are swapped", c.error)
                        self.assertEqual(c.fault_hole, pins[letter + "1"])
                    double = cross(cross(BUILDS[i], "D"), "L")
                    c = Circuit(level, pins, build(pins, double, alternate))
                    self.assertTrue(c.error)
                    self.assertNotIn("signals are swapped", c.error)

    def test_dock_lamps_only_report_a_swap_when_both_columns_are_reversed(self):
        for n, source in ((35, "N"), (13, "X"), (36, "P")):
            level = ALL_LEVELS[n]
            pins = pin_holes(level, range(len(level.modules)))
            for spare in (False, True):
                crossed = BUILDS[n].replace("L0", "@").replace("L1", "L0").replace("@", "L1")
                c = Circuit(level, pins, build(pins, crossed, spare))
                self.assertIn("Switch the wires at L1 and L0", c.error)
                self.assertEqual(c.fault_hole, pins[source])
                inputs = BUILDS[n].split(", K0")[0]
                before = inputs.replace("L0", "U2").replace("L1", "R1") + ", R2 L0, U1 L1, K0 K1 -"
                c = Circuit(level, pins, build(pins, before, spare))
                self.assertIn("Switch the wires at U2 and R1", c.error)
                self.assertEqual(c.fault_hole, pins["U2"])
                if n != 35:
                    # The AND gets two equal inputs. Trading the lamp leads cannot fix this.
                    bad = crossed.replace("P1", "").replace("P2", "P1 P2")
                else:
                    bad = crossed.replace("A L0 N1", "A L0, + N1")
                c = Circuit(level, pins, build(pins, bad, spare))
                self.assertTrue(c.error)
                self.assertNotIn("swapped", c.error)

    def test_mark_the_shared_lamp_return_but_allow_common_ground_after_two_resistors(self):
        for n in (35, 13, 36):
            level = ALL_LEVELS[n]
            pins = pin_holes(level, range(len(level.modules)))
            for spare in (False, True):
                wires = build(pins, BUILDS[n].replace("K1 U1", "K1 K0"), spare)
                c = Circuit(level, pins, wires)
                self.assertEqual(set(c.shared_return), {"K1", "K0"})
                self.assertIn("own resistor", c.error)
                self.assertEqual(c.fault_wire, wires[BUILDS[n].split(", K1")[0].count(",") + 1
                                                     + (1 if n == 35 else 2)])
                good = BUILDS[n].replace("R2 -, K1 U1, U2 -", "R2 U2 -, K1 U1")
                c = Circuit(level, pins, build(pins, good, spare))
                self.assertFalse(c.shared_return)
                self.assertFalse(c.error)

    def test_swapped_lamps_mark_the_resistor_input_when_it_comes_first(self):
        level = ALL_LEVELS[49]
        pins = pin_holes(level, range(len(level.modules)))
        plan = "Q0 D1 U2, Q1 N1 R1, N D0, R2 L0, K0 -, U1 L1, K1 -"
        c = Circuit(level, pins, build(pins, plan, True))
        self.assertEqual(c.fault_hole, pins["U2"])
        self.assertIn("Switch the wires at U2 and R1", c.error)

    def test_open_memory_wire_must_lead_directly_to_an_empty_terminal_strip(self):
        level = ALL_LEVELS[49]
        pins = pin_holes(level, range(len(level.modules)))
        plan = BUILDS[49].replace("Q0 D1 L0", "Q0 L0")
        wires = build(pins, plan)
        empty = hole(0, 10, 9)
        another_empty = hole(0, 12, 9)
        direct = normalized_wire(pins["D1"], empty)
        c = Circuit(level, pins, wires + [direct])
        self.assertEqual(c.empty_strip_lead("D1").wire, direct)
        cases = (
            (),
            (direct, normalized_wire(pins["D1"], another_empty)),
            (direct, normalized_wire(hole(0, 10, 5), another_empty)),
            (normalized_wire(pins["D1"], pins["D0"]),),
            (normalized_wire(pins["D1"], hole(0, 10, LOWER_MINUS)),),
        )
        for additions in cases:
            with self.subTest(additions=additions):
                c = Circuit(level, pins, wires + list(additions))
                self.assertIsNone(c.empty_strip_lead("D1"))

    def test_lit_but_incorrect_pier_builds_explain_the_actual_difference(self):
        """Identify the missing circuit requirement even when a pier LED already lights."""
        for index, plan, pin, message in (
            (2, "+ R1, R2 A, K -", "S1", "220 Ω resistor"),
            (2, "+ S2 R1, R2 S1 A, K -", "S1", "parallel paths"),
            (3, "+ R1, R2 A, K -", "S1", "switch is disconnected"),
            (4, "+ R1, R2 A1 A2, K1 K2 -", "A2", "share both ends"),
            (4, "+ R1, R2 A1, K1 T1, T2 A2, K2 -", "A2", "one series loop"),
            (6, "+ R2, R1 T2, T1 A, K -", "T1", "1360 Ω"),
            (6, "+ A, K T1, T2 R2, R1 -", "T1", "1360 Ω"),
            (6, "+ R1 T1, R2 A, K -", "T2", "branch at T2"),
        ):
            level = ALL_LEVELS[index]
            pins = pin_holes(level, reversed(range(len(level.modules))))
            for alternate in (False, True):
                with self.subTest(index=index, plan=plan, alternate=alternate):
                    circuit = Circuit(level, pins, build(pins, plan, alternate))
                    self.assertTrue(circuit.lit)
                    self.assertNotIn("reversed", circuit.error)
                    self.assertIn(message, circuit.error)
                    self.assertEqual(circuit.fault_hole, pins[pin])
                    self.assertIsNone(circuit.fault_wire)

    def test_open_supply_ground_and_meter_have_distinct_diagnoses(self):
        """Point to the correct missing connection for each divider terminal."""
        level = ALL_LEVELS[5]
        pins = pin_holes(level, (1, 4, 7))
        for plan, pin, message in (
            ("R2 T1 M, T2 -", "R1", "5 V supply"),
            ("+ R1, R2 T1 M", "T2", "return path"),
            ("+ R1, R2 T1, T2 -", "M", "floating"),
            ("+ R1 M, R2 T1, T2 -", "M", "reads 5 V"),
            ("+ R1, R2 T1, T2 - M", "M", "reads 0 V"),
        ):
            with self.subTest(plan=plan):
                circuit = Circuit(level, pins, build(pins, plan, alternate=True))
                self.assertEqual(circuit.fault_hole, pins[pin])
                self.assertIn(message, circuit.error)
                self.assertIsNone(circuit.fault_wire)

    def test_independent_rails_follow_the_actual_source_across_three_boards(self):
        """Distinguish the printed polarity, an isolated wire and a real supply."""
        level = ALL_LEVELS[5]
        pins = pin_holes(level, (1, 4, 7))
        extra = hole(1, 4, TOP_PLUS)
        remote = hole(2, 7, TOP_MINUS)
        base = list(build(pins, "R2 T1 M, T2 -"))
        free = Circuit(level, pins, base)
        self.assertEqual(free.rail_label(extra), "FREE")
        self.assertEqual(free.rail_label(pins["+"]), "5 V")
        base.extend([(pins["R1"], extra), (extra, remote)])
        open_circuit = Circuit(level, pins, base)
        self.assertEqual(open_circuit.rail_label(remote), "OPEN")
        self.assertEqual(open_circuit.fault_hole, extra)
        self.assertIn("Link B2 top + to B1 top +", open_circuit.error)
        base.append((remote, pins["+"]))
        fed = Circuit(level, pins, base)
        self.assertFalse(fed.error)
        self.assertEqual(fed.rail_label(extra), "5 V")
        self.assertEqual(fed.rail_label(remote), "5 V")
        short = Circuit(level, pins, [*base, (pins["-"], extra)])
        self.assertTrue(short.short)
        self.assertEqual(short.rail_label(remote), "!")
        self.assertEqual(short.fault_wire, (pins["-"], extra))

    def test_reversed_led_is_identified_by_name_and_pin_across_all_islands(self):
        """Name the mounted fixture, highlight its anode and keep it dark across all levels."""
        self.assertIs(fixture_name, model_fixture_name)
        for index, level in enumerate(ALL_LEVELS):
            pins = pin_holes(level, range(len(level.modules)))
            for led in (part for part in level.modules if part.led):
                a, k = led.pins
                reversed_pins = {**pins, a: pins[k], k: pins[a]}
                for alternate in (False, True):
                    with self.subTest(level=index, led=a, alternate=alternate):
                        wires = build(reversed_pins, BUILDS[index], alternate)
                        circuit = Circuit(level, pins, wires)
                        self.assertIn(f"{fixture_name(led)} is reversed", circuit.error)
                        self.assertIn(f"enters {a} and leaves {k}", circuit.error)
                        self.assertEqual(circuit.fault_hole, pins[a])
                        self.assertFalse(circuit.lit.intersection({a}))
                        self.assertFalse(any(a in row.lit for row in circuit.rows))

    def test_unnamed_reversed_led_keeps_its_catalog_label(self):
        level = LESSONS[1]
        pins = pin_holes(level, (12, 1))
        circuit = Circuit(level, pins, build(pins, "+ R1, R2 K, A -", alternate=True))
        self.assertEqual(circuit.error, "Green LED is reversed. Swap the leads so current enters A and leaves K.")
        self.assertEqual(circuit.fault_hole, pins["A"])

    def test_named_polarity_diagnostic_can_run_without_graphics(self):
        source = """
from dataclasses import replace
import sys

from battery_quest.island.island_circuit import Circuit, pin_holes
from battery_quest.island.island_levels import LESSONS

lamp, resistor = LESSONS[1].modules
level = replace(LESSONS[1], modules=(replace(lamp, fixture="starboard"), resistor))
pins = pin_holes(level, (12, 1))
wires = [(pins[a], pins[b]) for a, b in (("+", "R1"), ("R2", "K"), ("A", "-"))]
assert Circuit(level, pins, wires).error.startswith("Starboard buoy is reversed.")
assert "pygame" not in sys.modules
"""
        result = subprocess.run(
            [sys.executable, "-E", "-S", "-c", source],
            cwd=Path(__file__).resolve().parents[2], capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_resistor_on_output_side_and_incomplete_branches(self):
        """Accept output-side resistance and avoid calling incomplete branches reversed."""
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

    def test_logic_lamps_point_to_the_failed_end_on_either_side_of_the_resistor(self):
        """Locate an incorrect LED connection regardless of resistor placement."""
        for n, plan, pin, note in (
            (7, "A N1, N L, K +, R2 -", "K", "through a resistor"),
            (7, "A N1, N L, K R2, R1 A", "R1", "tied to A"),
            (7, "A N1, N R2, R1 L, K +", "K", "Connect K to the top"),
            (7, "A N1, R2 L, K -", "R1", "needs the signal"),
            (7, "A N1, L K, R2 -", "K", "Separate the two LED legs"),
            (9, "B O1, A O2, O T1, C T2, + L, K R1, R2 -", "L", "tied to +"),
            (9, "B O1, A O2, O T1, C T2, + R2, R1 L, K -", "R2", "tied to +"),
            (9, "B O1, A O2, O T1, C T2, A L, K R1, R2 -", "T", "bypassed"),
            (18, "A N1, N D0, A R1, R2 L, K -", "A", "A drives lamp L"),
        ):
            level = ALL_LEVELS[n]
            pins = pin_holes(level, [i * 13 for i in range(len(level.modules))])
            for alt in (False, True):
                with self.subTest(plan=plan, alt=alt):
                    circuit = Circuit(level, pins, build(pins, plan, alt))
                    self.assertIn(note, circuit.error)
                    self.assertEqual(circuit.fault_hole, pins[pin])

    def test_follow_a_failing_row_to_an_input_without_rewriting_the_truth_table(self):
        """Trace a bad output to its input while retaining the observed failing case."""
        for n, plan, pin, note in (
            (13, BUILDS[13].replace("A X1 P1", "A P1, + X1"), "X1", "Check input X1. It currently gets its signal from +5 V."),
            (13, BUILDS[13].replace("A X1 P1", "A P1, B X1"), "X1", "X1 and X2 share"),
            (14, BUILDS[14].replace("C N1 T1", "C N1, - T1"), "T1", "Check input T1. It currently gets its signal from ground."),
            (20, BUILDS[20].replace("A I", "P I"), "I", "Disconnect P from I"),
            (20, BUILDS[20].replace("B J", "Y J"), "J", "Disconnect Y from J"),
        ):
            level = ALL_LEVELS[n]
            pins = pin_holes(level, reversed(range(len(level.modules))))
            for alt in (False, True):
                with self.subTest(plan=plan, alt=alt):
                    wires = build(pins, plan, alt)
                    circuit = Circuit(level, pins, wires)
                    self.assertIn(note, circuit.error)
                    self.assertEqual(circuit.fault_hole, pins[pin])
                    self.assertEqual(circuit.wires, tuple(wires))
                    self.assertTrue(any(not row.passed for row in circuit.rows))
                    for row in circuit.rows:
                        bits = dict(zip(level.inputs.split(), map(int, row.inputs), strict=True))
                        self.assertEqual(row, circuit.evaluate(bits, row.target))

    def test_missing_or_unsafe_leds_never_match_the_truth_table(self):
        """Prevent unsafe or absent lamps from passing even a row that expects darkness."""
        level = ALL_LEVELS[8]
        pins = pin_holes(level, range(len(level.modules)))
        for plan, expected, detail in (
            ("A P1, P L, K R1, R2 -", "????", "P2 is floating"),
            ("A P1, B P2, P L", "????", "Connect K through"),
            ("A P1, B P2, P L, K R1", "????", "Connect R2"),
            ("A P1, B P2, P L, K -", "???!", "series resistor"),
        ):
            circuit = Circuit(level, pins, build(pins, plan))
            self.assertIn(detail, circuit.error)
            self.assertEqual("".join(row.actual for row in circuit.rows), expected)
            self.assertFalse(any(row.passed for row in circuit.rows))

    def test_mcu_reversed_supply_is_distinct_from_a_missing_lead(self):
        """Distinguish reversed microcontroller power from a disconnected supply pin."""
        for index in (15, 16, 17, 20):
            level = ALL_LEVELS[index]
            pins = pin_holes(level, range(12, 12 + len(level.modules)))
            flipped = {**pins, "V": pins["G"], "G": pins["V"]}
            for alternate in (False, True):
                with self.subTest(level=index, alternate=alternate):
                    circuit = Circuit(level, pins, build(flipped, BUILDS[index], alternate))
                    self.assertEqual(circuit.fault_hole, pins["V"])
                    self.assertIsNotNone(circuit.fault_wire)
                    self.assertIn("power is reversed", circuit.error)
                    self.assertIn("Remove both power leads", circuit.error)
                    self.assertNotIn("top", circuit.error)
                    self.assertFalse(any("E" in row.levels for row in circuit.rows))
                    for pin, lead in (("V", "+ V, "), ("G", "- G, ")):
                        plan = BUILDS[index].replace(lead, "")
                        missing = Circuit(level, pins, build(pins, plan, alternate))
                        self.assertIn("power missing", missing.error)
                        self.assertEqual(missing.fault_hole, pins[pin])

    def test_swapped_mcu_inputs_point_to_the_chip_and_keep_the_failed_row(self):
        """Highlight a swapped chip input and retain the mismatched output evidence."""
        for index in (16, 17, 20):
            level = ALL_LEVELS[index]
            pins = pin_holes(level, reversed(range(len(level.modules))))
            swapped = {**pins, "A": pins["B"], "B": pins["A"]}
            for alternate in (False, True):
                with self.subTest(level=index, alternate=alternate):
                    circuit = Circuit(level, pins, build(swapped, BUILDS[index], alternate))
                    self.assertEqual(circuit.fault_hole, pins["I"])
                    self.assertTrue(circuit.nano_inputs_crossed())
                    self.assertIn("Which button reaches D2?", circuit.error)
                    self.assertNotIn("A to I and B to J", circuit.error)
                    self.assertIn("Tested A off (0), B on (1)", circuit.error)
                    result = "D0 was high (1). It should have been low (0)." if index == 20 else (
                        "Lamp L was on (1). It should have been off (0)."
                    )
                    self.assertEqual(circuit.logic_feedback.result, result)

    def test_wrong_half_adder_output_names_the_failing_bit_and_inputs(self):
        """Report the offending half-adder bit and the input combination that exposes it."""
        level = ALL_LEVELS[13]
        pins = pin_holes(level, range(len(level.modules)))
        swapped = "A X1 P1, B X2 P2, X L1, P L0, K0 R1, R2 -, K1 U1, U2 -"
        circuit = Circuit(level, pins, build(pins, swapped))
        self.assertIn("Tested A off (0), B on (1)", circuit.error)
        self.assertEqual(circuit.logic_feedback.result, "Lamp L1 was on (1). It should have been off (0).")
        self.assertIn("The XOR output X drives lamp L1.", circuit.error)
        self.assertEqual(circuit.fault_hole, pins["X"])

    def test_open_path_and_repairs(self):
        """Locate the open net after removing a lead from a working build or repair."""
        for index, level in enumerate(ALL_LEVELS):
            pins = pin_holes(level, range(len(level.modules)))
            wires = build(pins, BUILDS[index], alternate=True)
            program = "Invert" if level.programmable else "Copy"
            self.assertIsNone(Circuit(level, pins, wires, program=program).fault_hole)
            for a, b in wires:
                with self.subTest(level=index, missing=(a, b)):
                    circuit = Circuit(level, pins, [w for w in wires if w != (a, b)], program=program)
                    self.assertIn(circuit.fault_hole, pins.values())
                    self.assertIn(circuit.net(circuit.fault_hole), (circuit.net(a), circuit.net(b)))

    def test_short_points_to_actual_jumper_even_with_other_leads_on_same_net(self):
        """Identify the jumper that closed the short among several leads on its net."""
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
        circuit = Circuit(level, pins, iter(wires))
        self.assertIn(circuit.fault_hole, short)
        self.assertEqual(circuit.fault_wire, short)

    def test_switch_conflict_and_unprotected_led(self):
        """Separate a switch-induced connection conflict from missing LED protection."""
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
        """Highlight the jumper that shunts the resistor in the repair example."""
        level = ALL_LEVELS[22]
        repair = REPAIRS[1]
        pins = pin_holes(level, repair.slots)
        wires = repair.wires(level)
        circuit = Circuit(level, pins, wires)
        self.assertIn(circuit.fault_hole, next(reversed(wires)))
        self.assertEqual(circuit.fault_wire, next(reversed(wires)))
        self.assertIn("bypasses the 1000 Ω resistor", circuit.error)

    def test_two_interchangeable_resistors_cannot_both_use_one_source(self):
        """Reject a mixer with both interchangeable input resistors on the same source."""
        level = ALL_LEVELS[23]
        repair = REPAIRS[2]
        pins = pin_holes(level, repair.slots)
        wires = repair.wires(level)
        self.assertIn(Circuit(level, pins, wires).fault_hole, list(wires)[1])
