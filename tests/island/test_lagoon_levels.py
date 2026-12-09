"""Independent wiring plans and equivalence checks for Logic Lagoon."""

import unittest

from battery_quest.island.island_circuit import Circuit, pin_holes
from battery_quest.island.lagoon_levels import LEVELS, STORIES, TOPICS, TRIALS

BUILDS = {
    26: "A L, K R1, R2 -",
    27: "A O1, B O2, O L, K R1, R2 -",
    28: "A X1, B X2, X L, K R1, R2 -",
    29: "A P1, B P2, P L, K R1, R2 -",
    30: "A O1, B O2, O L, K R1, R2 -",
    31: "A N1, N F1, F L, K R1, R2 -",
    32: "A O1, B O2, O N1, N L, K R1, R2 -",
    33: "B N1, A P1, N P2, P L, K R1, R2 -",
    34: "A X1, B X2, X N1, N L, K R1, R2 -",
    35: "A L1 N1, N L0, K0 R1, R2 -, K1 U1, U2 -",
    36: "A P1 T1, B N1 T2, N P2, P L0, T L1, K0 R1, R2 -, K1 U1, U2 -",
    37: "A P1 O1, B P2 O2, C T1, O T2, P H1, T H2, H L, K R1, R2 -",
}

# Reorder real signal paths, not just the holes carrying a jumper. In Crew vote
# B and C form the first pair here, with A deciding a split vote.
ALTERNATES = {
    26: "A R2, R1 L, K -",
    27: "B O1, A O2, O R2, R1 L, K -",
    28: "B X1, A X2, X R2, R1 L, K -",
    29: "B P1, A P2, P R2, R1 L, K -",
    30: "B O1, A O2, O R2, R1 L, K -",
    31: "A F1, F N1, N R2, R1 L, K -",
    32: "B O1, A O2, O N1, N R2, R1 L, K -",
    33: "B N1, N P1, A P2, P R2, R1 L, K -",
    34: "B X1, A X2, X N1, N R2, R1 L, K -",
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
