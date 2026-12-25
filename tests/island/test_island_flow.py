"""Regression tests for Check playback, independent of the graphics clock."""

import unittest

from battery_quest.common.wiring import hole, normalized_wire
from battery_quest.island.island_circuit import Circuit, pin_holes
from battery_quest.island.island_flow import trace
from battery_quest.island.island_labs import ALL_LEVELS
from tests.island.test_island import BUILDS, build


def board(index, plan=None, *, alternate=False, switch_open=False):
    """Build a traceable lesson circuit from a reference or custom jumper plan."""
    lesson = ALL_LEVELS[index]
    pins = pin_holes(lesson, range(len(lesson.modules)))
    wires = build(pins, plan or BUILDS[index], alternate)
    return Circuit(lesson, pins, wires, switch_open, program="Invert" if lesson.programmable else "Copy")


class FlowTests(unittest.TestCase):
    """Step circuit playback independently of frame rate."""

    def test_all_builds_and_live_states(self):
        """Validate current routes for both wiring variants and every live input row."""
        for index in range(len(ALL_LEVELS)):
            for alternate in (False, True):
                circuit = board(index, alternate=alternate)
                for row in circuit.rows or [None]:
                    with self.subTest(level=index, alternate=alternate, inputs=row and row.inputs):
                        flow = trace(circuit, row)
                        self.assertEqual(set(flow.leds), (row or circuit).lit)
                        if index == 26 and row.inputs == "0":
                            # A directly drives the lamp. With A low there is no
                            # current path and no intermediate gate to animate.
                            self.assertFalse(flow.wires or flow.parts or flow.leds)
                        if not flow.active:
                            self.assertFalse(flow.leds)
                            continue
                        moving = {s for _, s in flow.wires.values()} | set(flow.strips.values())
                        self.assertEqual(moving, set(range(flow.stages)))
                        for wire, (start, _) in flow.wires.items():
                            self.assertIn(wire, circuit.wires)
                            self.assertIn(start, wire)

    def test_free_strips_detour_and_unused_leads(self):
        """Follow conducting detours through spare strips while skipping dead ends."""
        circuit = board(0, alternate=True)
        _, second, last = circuit.wires
        pins = circuit.pins
        via_in, via_out = hole(2, 10, 9), hole(2, 10, 5)
        first = normalized_wire(pins["+"], via_in)
        onward = normalized_wire(via_out, pins["R1"])
        dead_end = normalized_wire(via_out, hole(2, 4, 8))
        wires = [dead_end, last, second, onward, first]
        flow = trace(Circuit(circuit.lesson, pins, wires))
        self.assertEqual(flow.wires[first], (pins["+"], 0))
        self.assertEqual(flow.wires[onward], (via_out, 1))
        self.assertEqual(flow.wires[second][1], 2)
        self.assertEqual(flow.wires[last][1], 3)
        self.assertEqual(flow.leds, {"A": 3})
        self.assertNotIn(dead_end, flow.wires)

    def test_parallel_paths_and_incomplete_branch(self):
        """Animate both parallel branches and retain the intact one after a disconnection."""
        both = board(4)
        flow = trace(both)
        self.assertEqual(flow.leds, {"A1": 2, "A2": 2})
        self.assertEqual(flow.stages, 3)
        one = trace(Circuit(both.lesson, both.pins, both.wires[:-1]))
        self.assertEqual(one.leds, {"A1": 2})
        self.assertEqual(len(one.wires), 3)

    def test_coral_fork_joins_before_using_the_shared_lead(self):
        """Wait for the branch with a longer jumper route in both accepted layouts."""
        for plan, incoming, shared in (
            (BUILDS[6], ("T2", "R2"), ("R2", "A")),
            ("+ A, K R1 T1, R2 T2 -", ("T2", "R2"), ("R2", "-")),
        ):
            with self.subTest(plan=plan):
                circuit = board(6, plan)
                flow = trace(circuit)
                pins = circuit.pins
                tail = normalized_wire(*(pins[pin] for pin in shared))
                splice = normalized_wire(*(pins[pin] for pin in incoming))
                self.assertEqual(flow.wires[tail], (pins[shared[0]], flow.wires[splice][1] + 1))
                self.assertEqual(set(flow.wires), set(circuit.wires))
                if shared[-1] == "A":
                    self.assertEqual(flow.leds["A"], flow.wires[tail][1] + 1)
                else:
                    self.assertEqual(flow.wires[tail][1], flow.stages - 1)

    def test_coral_fork_shares_the_same_clip_after_merging(self):
        """Animate the shared length between the second jumper and the LED once."""
        circuit = board(6, "+ R1 T1, A R2 T2, K -")
        pins = circuit.pins
        _, page, column, _ = pins["A"]
        first, second = hole(page, column, 0), hole(page, column, 1)
        branches = [normalized_wire(pins[p], h) for p, h in (("R2", first), ("T2", second))]
        wires = (*circuit.wires[:2], *branches, circuit.wires[-1])
        circuit = Circuit(circuit.lesson, pins, wires)
        self.assertFalse(circuit.error)
        flow = trace(circuit)
        merged = second, pins["A"]
        self.assertEqual(set(flow.strips), {(first, second), merged})
        self.assertGreater(flow.strips[merged], max(flow.wires[w][1] for w in branches))
        self.assertEqual(flow.leds["A"], flow.strips[merged] + 1)

    def test_open_switch_short_reversed_or_bare_led_stay_dark(self):
        """Suppress LED animation for open, shorted, reversed and unprotected paths."""
        for circuit in (
            board(3, switch_open=True),
            board(0, "+ R1, R2 A, K -, + -"),
            board(0, "+ R1, R2 K, A -"),
            board(0, "+ A, K -"),
            board(0, "+ R1, R2 A"),
        ):
            flow = trace(circuit)
            self.assertFalse(flow.wires)
            self.assertFalse(flow.leds)
            self.assertGreaterEqual(flow.stages, 1)

    def test_inverter_waits_for_input_and_follows_selected_row(self):
        """Trace the selected supply through the inverter after the input arrives."""
        circuit = board(7)
        lit = trace(circuit, circuit.rows[0])
        vcc = normalized_wire(circuit.pins["+"], circuit.pins["N+"])
        self.assertNotIn(circuit.wires[0], lit.wires)
        self.assertLess(lit.wires[vcc][1], lit.parts["N+", "N"])
        self.assertNotIn(("N1", "N"), lit.parts)
        self.assertEqual(lit.wires[circuit.wires[1]], (circuit.pins["N"], 1))
        self.assertEqual(lit.leds, {"L": 2})
        dark = trace(circuit, circuit.rows[1])
        self.assertFalse(dark.leds)
        supply = normalized_wire(circuit.pins["+"], circuit.pins["PWR"])
        self.assertEqual(set(dark.wires), {supply, circuit.wires[0]})
        self.assertLess(dark.wires[supply][1], dark.wires[circuit.wires[0]][1])
        self.assertNotIn(("N-", "N"), dark.parts)
        self.assertNotIn(("N+", "N"), dark.parts)

    def test_balanced_bridge_and_meter_do_not_draw_current(self):
        """Exclude voltage probes and a balanced bridge's zero-current branch."""
        circuit = board(24)
        flow = trace(circuit)
        for wire in build(circuit.pins, "R2 F1 M, U2 F2"):
            self.assertNotIn(wire, flow.wires)
        self.assertEqual(len(flow.wires), 6)
        self.assertFalse(any("F1" in pair for pair in flow.parts))

    def test_part_traces_follow_actual_current_direction(self):
        """Enter each part from the conducting end even when resistor leads are flipped."""
        self.assertEqual(trace(board(1)).parts, {("A", "K"): 1, ("R1", "R2"): 2})
        reversed_resistor = trace(board(1, "+ R2, R1 A, K -"))
        self.assertEqual(reversed_resistor.parts, {("R2", "R1"): 1, ("A", "K"): 2})
        self.assertFalse(trace(board(3, switch_open=True)).parts)

    def test_follower_output_waits_for_sense_signal_and_includes_feedback(self):
        """Schedule the follower after its sense input and include the feedback route."""
        for alternate in (False, True):
            circuit = board(25, alternate=alternate)
            flow = trace(circuit)
            sensed = flow.parts["3", "6"]
            self.assertGreater(sensed, flow.parts["R1", "R2"])
            self.assertEqual(len(flow.output), 2)
            for wire in flow.output:
                self.assertGreaterEqual(flow.wires[wire][1], sensed)
                for h in wire:
                    self.assertEqual(circuit.net(h), circuit.nodes["6"])

    def test_unpowered_output_on_divider_is_not_a_second_source(self):
        """Keep a floating amplifier output from injecting charge into the divider."""
        circuit = board(25, "+ R1, R2 6 T1, T2 -")
        flow = trace(circuit)
        self.assertFalse(flow.output)
        self.assertNotIn(("3", "6"), flow.parts)
        self.assertNotIn(circuit.wires[1], flow.wires)  # dangling wire to pin 6
        self.assertEqual(flow.parts, {("R1", "R2"): 1, ("T1", "T2"): 2})

    def test_output_joined_to_both_inputs_is_not_a_follower(self):
        circuit = board(25, "+ R1 7, Z 4, 3 2 6 R2 T1, - T2")
        flow = trace(circuit)
        self.assertFalse(flow.output)
        self.assertNotIn(("3", "6"), flow.parts)

    def test_missing_meter_probe_does_not_disable_working_follower(self):
        """Show a functioning follower even before its measurement probe is attached."""
        circuit = board(25, "+ R1 7, Z 4, 3 R2 T1, 6 U1 2, - T2 U2")
        self.assertTrue(circuit.error)
        flow = trace(circuit)
        self.assertEqual(len(flow.output), 2)
        self.assertGreater(flow.parts["U1", "U2"], flow.parts["3", "6"])

    def test_wave_can_sink_or_source_on_an_unfinished_mixer(self):
        """Reverse current with waveform polarity and stop it at the zero crossing."""
        circuit = board(23, "W T1, T2 U2, U1 -")
        lead = circuit.wires[0]
        self.assertEqual(trace(circuit, time=1).wires[lead], (circuit.pins["W"], 0))
        self.assertEqual(trace(circuit, time=3).wires[lead], (circuit.pins["T1"], 2))
        self.assertFalse(trace(circuit, time=0).wires)
