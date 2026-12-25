"""Independent wiring plans and equivalence checks for Logic Lagoon."""

import unittest

from battery_quest.common.wiring import hole, normalized_wire
from battery_quest.island.island_circuit import Circuit, pin_holes
from battery_quest.island.island_labs import ALL_LEVELS
from battery_quest.island.island_levels import with_gates
from battery_quest.island.lagoon_levels import LEVELS, STORIES, TOPICS, TRIALS

BUILDS = {
    26: "A L, K R1, R2 -",
    27: "A O1, B O2, O P1, C P2, P L, K R1, R2 -",
    28: "A X1, B X2, X O1, C O2, O L, K R1, R2 -",
    29: "A P1, B P2, P L N1, K R1, R2 -, N L1, K1 U1, U2 -",
    30: "A O1, B O2, O P1, C P2, P L, K R1, R2 -",
    31: "A N1, N L F1, F L1, K R1, R2 -, K1 U1, U2 -",
    32: "A O1, B O2, O N1, N L, K R1, R2 -",
    33: "B N1, A P1, N P2, P L, K R1, R2 -",
    34: "A X1, B X2, X N1, N P1, C P2, P L, K R1, R2 -",
    35: "A L1 N1, N L0, K0 R1, R2 -, K1 U1, U2 -",
    36: "A P1 T1, B N1 T2, N P2, P L0, T L1, K0 R1, R2 -, K1 U1, U2 -",
    37: "A P1 O1, B P2 O2, C T1, O T2, P H1, T H2, H L, K R1, R2 -",
}

# Reorder real signal paths, not just the holes carrying a jumper. In Crew vote
# B and C form the first pair here, with A deciding a split vote.
ALTERNATES = {
    26: "A R2, R1 L, K -",
    27: "B O1, A O2, O P2, C P1, P R2, R1 L, K -",
    28: "B X1, A X2, X O2, C O1, O R2, R1 L, K -",
    29: "B P1, A P2, P R2 N1, R1 L, N U2, U1 L1, K K1 -",
    30: "B O1, A O2, O P2, C P1, P R2, R1 L, K -",
    31: "A F1, F R2 N1, R1 L, N U2, U1 L1, K K1 -",
    32: "B O1, A O2, O N1, N R2, R1 L, K -",
    33: "B N1, N P1, A P2, P R2, R1 L, K -",
    34: "B X1, A X2, X N1, N P2, C P1, P R2, R1 L, K -",
    35: "A U2 N1, U1 L1, N R1, R2 L0, K0 K1 -",
    36: "A P2 T2, B N1 P1, N T1, T R1, R2 L0, P U1, U2 L1, K0 K1 -",
    37: "B P1 O1, C P2 O2, A T1, O T2, P H1, T H2, H R2, R1 L, K -",
}


class LagoonChecks(unittest.TestCase):
    """Verify alternative valid gate connections in Logic Lagoon."""

    def test_station_content_and_trials(self):
        """Check lesson coverage and require trials that demonstrate changing outputs."""
        ids = set(range(26, 38))
        self.assertEqual(len(LEVELS), len(ids))
        for collection in (TRIALS, TOPICS, STORIES, BUILDS, ALTERNATES):
            self.assertEqual(set(collection), ids)
        for i, level in enumerate(LEVELS, 26):
            with self.subTest(level=i):
                self.assertLessEqual(len(level.title), 15)
                self.assertEqual(len(TOPICS[i]), 3)
                self.assertGreaterEqual(len(STORIES[i]), 2)
                self.assertTrue(all(len(text) <= 155 for text in level.hints[-1].splitlines()))
                observed = set()
                for bits, _ in TRIALS[i]:
                    self.assertEqual(len(bits), len(level.inputs.split()))
                    self.assertLessEqual(set(bits), {"0", "1"})
                    observed.add(level.table[int(bits, 2)])
                self.assertGreaterEqual(len(observed), 2)

    def test_distinct_lagoon_solutions_and_unprotected_lights(self):
        """Accept different valid networks and detect an LED protection bypass."""
        from tests.island.test_island import build

        for i, level in enumerate(LEVELS, 26):
            with self.subTest(level=i):
                pins = pin_holes(level, range(len(level.modules)))
                trial = build(pins, ALTERNATES[i], alternate=True)
                self.assertEqual(len(trial), level.par)
                alternate = Circuit(level, pins, trial)
                self.assertFalse(alternate.error, alternate.error)
                self.assertTrue(all(row.passed for row in alternate.rows))
                canonical = Circuit(level, pins, build(pins, BUILDS[i]))
                self.assertFalse(canonical.error, canonical.error)
                # Compare actual connectivity instead of wire order or net root.
                self.assertTrue(
                    any(
                        (canonical.nodes[a] == canonical.nodes[b])
                        != (alternate.nodes[a] == alternate.nodes[b])
                        for a in pins
                        for b in pins
                    )
                )
                for wire in trial:
                    self.assertTrue(Circuit(level, pins, [w for w in trial if w != wire]).error)
                bypassed = Circuit(level, pins, trial + [(pins["R1"], pins["R2"])])
                self.assertTrue(bypassed.bare_leds)

    def test_crew_vote_moves_the_verified_source_end_of_an_already_driven_input(self):
        from tests.island.test_island import build

        level = with_gates(ALL_LEVELS[37], ("NAND",) * 3)
        slots = [None if m.op and m.pins[-1] in ("P", "T", "H") else i for i, m in enumerate(level.modules)]
        pins = pin_holes(level, slots)
        plan = "A O1 G1a, B O2 G1b G2a, O G2b, G1 G3a, G2 G3b, G3 L, K R1, R2 -"
        wires = set(build(pins, plan))
        wrong = normalized_wire(pins["B"], pins["G2a"])
        fixed = normalized_wire(pins["C"], pins["G2a"])
        circuit = Circuit(level, pins, wires)
        self.assertEqual(set(circuit.failed_cases), {"010", "101"})
        feedback = circuit.failed_cases["101"]
        self.assertEqual(feedback.advice, "Button C is unused. Keep G2a wired. Move its B end to C.")
        lead = circuit.case_wire(feedback)
        self.assertEqual((lead.pin, lead.wire, lead.fixed), ("G2a", wrong, pins["B"]))
        empty = Circuit(level, pins, wires - {wrong})
        self.assertIn("G2a is floating", empty.error)
        repaired = Circuit(level, pins, wires - {wrong} | {fixed})
        self.assertFalse(repaired.error)
        self.assertTrue(all(row.passed for row in repaired.rows))

        _, page, column, row = pins["G2a"]
        shared_input = {**pins, "G1b": hole(page, column, row + 1)}
        _, page, column, row = pins["B"]
        shared_source = {**pins, "G1b": hole(page, column, row + 1)}
        source_plan = plan.replace("B O2 G1b G2a", "B O2, G1b G2a")
        junction = hole(1, 2, 0)
        routed = wires - {wrong} | {
            normalized_wire(pins["B"], junction), normalized_wire(junction, pins["G2a"]),
        }
        for candidate in (
            Circuit(level, shared_input, build(shared_input, plan)),
            Circuit(level, shared_source, build(shared_source, source_plan)),
            Circuit(level, pins, routed),
        ):
            self.assertEqual(candidate.suspect_inputs, ["G2a"])
            feedback = candidate.failed_cases["101"]
            self.assertEqual(feedback.pin, "C")
            self.assertIn("Reroute the input wiring to use C", feedback.advice)
            self.assertIsNone(candidate.case_wire(feedback))

        extended = with_gates(ALL_LEVELS[37], ("NAND", "NAND", "NAND", "AND", "OR"))
        expanded = pin_holes(extended, [*slots, len(slots), len(slots) + 1])
        driver = plan.replace("B O2 G1b G2a", "B O2 G1b G4a G5a, G5 G4b, G4 G2a, - G5b")
        routed = set(build(expanded, driver))
        circuit = Circuit(extended, expanded, routed)
        self.assertEqual(circuit.suspect_inputs, ["G2a"])
        self.assertEqual(circuit.failed_cases["101"].pin, "C")
        self.assertIsNone(circuit.case_wire(circuit.failed_cases["101"]))
        removed = normalized_wire(expanded["G4"], expanded["G2a"])
        added = normalized_wire(expanded["C"], expanded["G2a"])
        bypassed = Circuit(extended, expanded, routed - {removed} | {added})
        self.assertTrue(all(row.passed for row in bypassed.rows))
        self.assertIn("bypassed", bypassed.error)

    def test_crew_vote_accepts_every_pair_wired_with_five_user_selected_gates(self):
        """Compare a reference majority network and the expanded three-pair network."""
        from tests.island.test_island import build

        level = ALL_LEVELS[37]
        pins = pin_holes(level, range(len(level.modules)))
        reference = Circuit(level, pins, build(pins, BUILDS[37]))
        expanded = with_gates(level, ("AND", "AND", "AND", "OR", "OR"))
        slots = [None if m.op and i < len(level.modules) else i for i, m in enumerate(expanded.modules)]
        pins = pin_holes(expanded, slots)
        plan = (
            "A G1a G2a, B G1b G3a, C G2b G3b, G1 G4a, G2 G4b, "
            "G4 G5a, G3 G5b, G5 L, K R1, R2 -"
        )
        circuit = Circuit(expanded, pins, build(pins, plan))
        self.assertFalse(reference.error, reference.error)
        self.assertFalse(circuit.error, circuit.error)
        self.assertEqual([row.actual for row in circuit.rows], [row.actual for row in reference.rows])
        self.assertGreater(len(circuit.wires), len(reference.wires))
