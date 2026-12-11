"""Independent wiring and live clock checks for the extended Chip Cove route."""

import unittest
from itertools import product

from battery_quest.island.cove_levels import LEVELS, STORIES, TOPICS, TRIALS
from battery_quest.island.island_circuit import Circuit, pin_holes
from battery_quest.island.island_trials import input_action

BUILDS = {
    38: "+ V, - G, A I, E L, K R1, R2 -",
    39: "+ V, - G, A I, B J, E P1, C P2, P L, K R1, R2 -",
    40: "A D0, Q0 L, K R1, R2 -",
    41: "Q0 N1 L, N D0, K R1, R2 -",
    42: "+ V, - G, A I, B J, E X1, Q0 X2 L, X D0, K R1, R2 -",
    43: "A D0, B D1, Q0 L0, K0 R1, R2 -, Q1 L1, K1 U1, U2 -",
    44: "A X1, B X2, X D0, Q0 L0 D1, K0 R1, R2 -, Q1 L1, K1 U1, U2 -",
    45: "A X1 P1, Q0 L0 X2 P2, X D0, Q1 L1 Y2, P Y1, Y D1, K0 R1, R2 -, K1 U1, U2 -",
}


def circuit_for(i, *, alternate=False, program="Invert"):
    """Assemble a reference Chip Cove solution with the chosen resistor placement."""
    from tests.island.test_island import build

    level = LEVELS[i - 38]
    pins = pin_holes(level, range(len(level.modules)))
    plan = BUILDS[i]
    if alternate:
        # Put the resistor before the lamp. Supply wires and shared feedback
        # paths must still work even when a different hole anchors each net.
        for lamp, cathode, r in (("L0", "K0", "R"), ("L1", "K1", "U"), ("L", "K", "R")):
            if lamp in pins:
                plan = plan.replace(f"{cathode} {r}1, {r}2 -", f"{r}2 {lamp}, {cathode} -")
                plan = plan.replace(" " + lamp, " " + r + "1", 1)
    return Circuit(level, pins, build(pins, plan, alternate), program=program)


class CoveChecks(unittest.TestCase):
    """Check the Chip Cove puzzles with independent wiring plans."""

    def test_exit_sign_uses_firmware_on_the_same_wires(self):
        """Keep the output dependent on the loaded program and the live button state."""
        for program, outputs in (("Copy", "01"), ("Invert", "10"), ("Always on", "11")):
            with self.subTest(program=program):
                circuit = circuit_for(38, program=program)
                self.assertEqual([row.actual for row in circuit.rows], list(outputs))
                self.assertEqual(not circuit.error, program == "Invert")

    def test_each_lesson_has_both_working_resistor_positions(self):
        """Check every output row with current limiting on either side of the LED."""
        for i, lesson in enumerate(LEVELS, 38):
            with self.subTest(level=i):
                self.assertLessEqual(len(lesson.title), 15)
                self.assertEqual(len(TOPICS[i]), 3)
                self.assertGreaterEqual(len(STORIES[i]), 2)
                for alternate in (False, True):
                    circuit = circuit_for(i, alternate=alternate)
                    self.assertFalse(circuit.error)
                    self.assertEqual(len(circuit.wires), lesson.par)
                    self.assertTrue(all(row.passed for row in circuit.rows))

    def test_guidance_reaches_each_trial_from_every_initial_state(self):
        """Follow suggested button presses and clock edges from every possible start."""
        for i, trials in TRIALS.items():
            circuit = circuit_for(i)
            pins = circuit.lesson.inputs.split()
            for start in product((0, 1), repeat=len(pins)):
                bits = dict(zip(pins, start))
                for pattern, _ in trials:
                    with self.subTest(level=i, state=start, target=pattern):
                        for _ in range(len(bits) + 1):
                            action = input_action(bits, pattern)
                            if action is None:
                                break
                            pin, _ = action
                            if pin == "Tick":
                                index = int("".join(map(str, bits.values())), 2)
                                row = circuit.rows[index]
                                # D inputs are sampled simultaneously, before either Q changes.
                                bits.update({p: row.levels["D" + p[1:]] for p in bits if p.startswith("Q")})
                                break
                            bits[pin] ^= 1
                        self.assertTrue(
                            all(
                                b == "-" or b == str(v) for b, v in zip(pattern, bits.values(), strict=True)
                            )
                        )

    def test_counter_increments_with_carry_and_holds_when_disabled(self):
        """Check all two-bit states, including rollover and the disabled counter."""
        for row in circuit_for(45).rows:
            enable = int(row.inputs[0])
            count = int(row.inputs[1:], 2)
            self.assertEqual(int(row.actual[:2], 2), count)
            self.assertEqual(int(row.actual[-2:], 2), (count + enable) % 4)
