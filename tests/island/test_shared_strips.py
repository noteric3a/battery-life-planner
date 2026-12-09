"""Check lessons and free builds that use the metal clips between mounted parts."""

import unittest

from battery_quest.common.wiring import hole, strip
from battery_quest.island.island_check import follow_page
from battery_quest.island.island_circuit import Circuit, pin_holes, score
from battery_quest.island.island_flow import trace
from battery_quest.island.island_levels import LESSONS
from battery_quest.island.island_trials import experiment_key
from battery_quest.sandbox.sandbox_circuit import SandboxCircuit, make_level


class SharedStripTests(unittest.TestCase):
    """Exercise contact sharing independently of the pointer and camera."""

    def test_series_joint_needs_no_jumper(self):
        """Charge for a redundant jumper while preserving the valid two-wire solution."""
        level = LESSONS[1]
        pins = pin_holes(level, [(0, 9, 3), (0, 6, 0)])
        self.assertEqual(strip(pins["R2"]), strip(pins["A"]))
        wires = [(pins["+"], pins["R1"]), (pins["K"], pins["-"])]
        circuit = Circuit(level, pins, wires)
        self.assertFalse(circuit.error)
        self.assertEqual(circuit.effective_par, 2)
        self.assertEqual(score(len(wires), circuit.effective_par, 0), 3)
        flow = trace(circuit)
        self.assertEqual(flow.strips, {(pins["R2"], pins["A"]): 1})
        self.assertEqual(flow.leds, {"A": 2})
        self.assertEqual(flow.stages, 3)

        for extra in [(pins["R2"], pins["A"]), (pins["R2"], hole(1, 0, 0))]:
            with self.subTest(extra=extra):
                redundant = Circuit(level, pins, [*wires, extra])
                self.assertEqual(experiment_key(redundant), experiment_key(circuit))
                self.assertEqual(score(len(redundant.wires), redundant.effective_par, 0), 2.5)
        self.assertEqual(Circuit(level, pins, []).effective_par, level.par)

    def test_shared_inputs_keep_trial_identity_and_timing(self):
        """Changing how a valid input reaches a gate preserves the completed trials."""
        level = LESSONS[7]
        pins = pin_holes(level, [(0, 4, 0), (0, 5, 3), (0, 15, 3), (0, 22, 3)])
        wires = [(pins["N"], pins["L"]), (pins["K"], pins["R1"]), (pins["R2"], pins["-"])]
        direct = Circuit(level, pins, wires)
        moved = {**pins, "A": hole(0, 1, 0)}
        wired = Circuit(level, moved, [*wires, (moved["A"], pins["N1"])])
        self.assertFalse(direct.error or wired.error)
        self.assertEqual(experiment_key(direct), experiment_key(wired))
        self.assertEqual((direct.effective_par, wired.effective_par), (3, 4))
        low = trace(direct, direct.rows[0])
        self.assertIn((pins["A"], pins["N1"]), low.low)
        self.assertEqual(low.parts["N1", "N"], 1)
        self.assertEqual(low.leds, {"L": 2})
        high = trace(direct, direct.rows[1])
        self.assertFalse(high.wires or high.leds)
        self.assertTrue(high.active)
        self.assertEqual(follow_page(high, 0, 1), 0)

    def test_sandbox_gate_without_jumpers(self):
        """A strip alone can deliver a button signal to a powered trainer gate."""
        level = make_level(["button", "not"])
        pins = pin_holes(level, [(1, 4, 0), (1, 5, 3)])
        circuit = SandboxCircuit(level, pins, [])
        flow = trace(circuit)
        self.assertTrue(flow.active)
        self.assertFalse(flow.wires)
        self.assertEqual(flow.strips, {(pins["A"], pins["X1"]): 0})
        self.assertEqual(follow_page(flow, 0, 0), 1)

    def test_conflicting_placement_before_jumper(self):
        """Point at co-located pins when no removable lead caused the conflict."""
        level = LESSONS[4]
        pins = pin_holes(level, [(0, 4, 0), 2, (0, 4, 3), 4])
        circuit = Circuit(level, pins, [(pins["+"], pins["R1"])])
        self.assertIn("share a strip", circuit.error)
        self.assertIn(circuit.fault_hole, [pins[p] for p in ("A1", "K1", "A2", "K2")])
        self.assertIsNone(circuit.fault_wire)
        self.assertEqual(circuit.effective_par, level.par)

    def test_switch_between_two_shared_strips(self):
        """Cross the closed switch in sequence and stop the trace when it opens."""
        level = make_level(["button", "switch", "not"])
        pins = pin_holes(level, [(1, 4, 0), (1, 5, 3), (1, 7, 0)])
        closed = trace(SandboxCircuit(level, pins, []))
        self.assertEqual(closed.parts, {("S1", "S2"): 1, ("X1", "O1"): 2})
        self.assertEqual(closed.stages, 2)
        self.assertFalse(trace(SandboxCircuit(level, pins, [], switch_open=True)).active)
