"""Fault explanations must follow the player's wires, including equivalent layouts."""

import unittest

from battery_quest.common.wiring import strip
from battery_quest.island.island_circuit import Circuit, pin_holes
from battery_quest.island.island_labs import ALL_LEVELS, REPAIRS
from tests.island.test_island import build


class PierFaults(unittest.TestCase):
    """Diagnose repair circuits using electrically equivalent wiring layouts."""

    def test_lit_reef_light_still_needs_the_correct_pair_of_branches(self):
        """Require the intended parallel branches even when another layout lights the LED."""
        level = ALL_LEVELS[21]
        pins = pin_holes(level, (2, 8, 4, 9))
        for plan, detail, pin in (
            ("+ A, K R1, R2 T1, T2 U1, U2 -", "All three resistors are in series", "T1"),
            ("+ T1, T2 U2 R1, U1 R2 A, K -", "100 Ω resistor is in parallel", "R1"),
        ):
            with self.subTest(plan=plan):
                board = Circuit(level, pins, build(pins, plan))
                self.assertEqual(board.lit, {"A"})
                self.assertIn(detail, board.error)
                self.assertEqual(board.fault_hole, pins[pin])
                self.assertIsNone(board.fault_wire)

    def test_repair_feedback_follows_the_remaining_faults(self):
        """Update repair advice as each faulty connection is corrected."""
        for number, faults in (
            (23, (("+ T1", "share +5 V"),)),
            (24, (("R2 U2", "taps are wired together"),)),
            (25, (("- 4", "ground (0 V)"), ("R2 2", "divider feeds pin 2"), ("6 3", "wrong input"))),
        ):
            level = ALL_LEVELS[number]
            repair = REPAIRS[number - 21]
            # The bridge starter needs its missing 330 Ω resistor before testing.
            pins = pin_holes(level, tuple(0 if slot is None else slot for slot in repair.slots))
            wires = repair.wires(level)
            for pair, message in faults:
                with self.subTest(number=number, pair=pair):
                    board = Circuit(level, pins, wires)
                    self.assertIn(message, board.error)
                    self.assertEqual(
                        set(map(strip, board.fault_wire)), {strip(pins[p]) for p in pair.split()}
                    )
                    self.assertIn(board.fault_hole, board.fault_wire)
                    del wires[board.fault_wire]
            self.assertIsNone(Circuit(level, pins, wires).fault_wire)

    def test_faults_follow_the_live_net_with_reversed_resistors_and_other_boards(self):
        """Track the actual source net across boards and reversed resistor leads."""
        for number, plan, detail in (
            (23, "W U2 T1", "share W"),
            (23, "- R2 T2", "share ground"),
            (24, "R1 T2 M, S2 U1, T2 S2", "taps are wired together"),
            (25, "Z 7", "Pin 7 is at −5 V"),
            (25, "7 8", "Pin 8 is unused"),
            (25, "M 3", "measuring the input"),
        ):
            level = ALL_LEVELS[number]
            pins = pin_holes(level, (0, 12, 13, 14, 15, 16)[: len(level.modules)])
            for alternate in (False, True):
                with self.subTest(plan=plan, alternate=alternate):
                    wires = build(pins, plan, alternate)
                    board = Circuit(level, pins, wires)
                    self.assertIn(detail, board.error)
                    self.assertEqual(board.fault_wire, wires[-1])

    def test_echo_supply_check_distinguishes_actual_split_and_common_feeds(self):
        level = ALL_LEVELS[25]
        pins = pin_holes(level, range(len(level.modules)))
        signal = "+ R1, R2 T1 3, 6 2 U1 M, T2 U2 -"
        for power, pin, detail in (
            ("+ 7 4", "4", "Pin 4 is at +5 V. It needs −5 V from Z."),
            ("Z 4 7", "7", "Pin 7 is at −5 V. It needs +5 V."),
            ("+ 7, - 4", "4", "Pin 4 is at ground (0 V). It needs −5 V from Z."),
            ("Z 4, - 7", "7", "Pin 7 is at ground (0 V). It needs +5 V."),
            ("+ 4, Z 7", None, "Amplifier power is reversed."),
        ):
            for alternate in (False, True):
                with self.subTest(power=power, alternate=alternate):
                    circuit = Circuit(level, pins, build(pins, f"{signal}, {power}", alternate=alternate))
                    self.assertIn(detail, circuit.error)
                    self.assertFalse(circuit.short)
                    if pin:
                        self.assertIn(strip(pins[pin]), tuple(map(strip, circuit.fault_wire)))
        for alternate in (False, True):
            circuit = Circuit(level, pins, build(pins, f"{signal}, + 7, Z 4", alternate=alternate))
            self.assertFalse(circuit.error)

    def test_open_sources_and_sensing_pins_identify_their_purpose(self):
        """Explain the role of a loose sensor or supply pin and mark its socket."""
        for number, plan, pin, detail in (
            (22, "+ R1, R2 T1, T2 M U1, U2 S2 -", "S1", "Resistor end S1 is loose"),
            (23, "+ R1, - T2, M R2 T1 U2", "W", "wave source"),
            (24, "+ R1 U1, R2 T1 M, U2 S1 F2, T2 S2 -", "F1", "bridge is open"),
            (25, "+ R1 7, 3 R2 T1, 6 M U1 2, - T2 U2", "Z", "−5 V supply"),
            (25, "+ R1 7, Z 4, 3 R2 T1, 6 M U1, - T2 U2", "2", "feedback path"),
            (25, "+ R1 7, Z 4, 3 R2 T1, 6 M U1 2, - T2", "U2", "load is open"),
        ):
            level = ALL_LEVELS[number]
            pins = pin_holes(level, range(len(level.modules)))
            with self.subTest(pin=pin):
                board = Circuit(level, pins, build(pins, plan, alternate=True))
                self.assertIn(detail, board.error)
                self.assertEqual(board.fault_hole, pins[pin])
                self.assertIsNone(board.fault_wire)
