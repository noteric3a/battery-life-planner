"""Sandbox circuits have no target layout. Check their live electrical behavior."""

import unittest
from itertools import product

from battery_quest.island.island_circuit import pin_holes
from battery_quest.island.island_flow import trace
from battery_quest.sandbox.sandbox_circuit import CATALOG, SandboxCircuit, make_level, next_id
from tests.island.test_island import build


def board(keys, wiring="", *, alternate=False, switch_open=False, **bits):
    """Build a free-play circuit from catalog keys, named connections and input bits."""
    lesson = make_level(keys.split())
    pins = pin_holes(lesson, range(len(lesson.modules)))
    wires = build(pins, wiring, alternate) if wiring else []
    return SandboxCircuit(lesson, pins, wires, switch_open, bits)


class SandboxChecks(unittest.TestCase):
    """Check sandbox predictions across analog and digital circuits."""

    def test_enabled_without_a_signal_remains_different_from_disabled_or_unpowered(self):
        c = board("button not", "A O1-")
        rows = list(c.truth_samples(False, (c.pins["O1"], c.pins["-"])))
        self.assertEqual([r.reading for r in rows], ["FLOAT", "FLOAT"])
        self.assertEqual(rows[0].enabled, {"O1"})
        self.assertNotIn("O1", rows[0].levels)
        self.assertEqual(rows[1].disabled, {"O1"})
        self.assertFalse(c.inverter_controls())
        level = make_level(["button", "not"])
        pins = pin_holes(level, (0, 1))
        wires = build(pins, "A O1-", power_gates=False)
        unpowered = SandboxCircuit(level, pins, wires)
        self.assertTrue(all(not row.enabled and not row.disabled for row in unpowered.truth_samples(False)))

    def test_table_voltage_matches_actual_led_and_switch_readings_in_both_directions(self):
        for opened in (False, True):
            for probe in ("O1", "T1", "A1", "K1"):
                c = board("button button not r330 green switch", "A X1, B O1-, O1 R1, T1 A1, K1 S1, S2 -",
                          switch_open=opened)
                for tips in ((c.pins[probe], c.pins["-"]), (c.pins["-"], c.pins[probe])):
                    for sample in c.truth_samples(opened, tips):
                        a, b, closed = map(int, sample.inputs)
                        actual = SandboxCircuit(c.lesson, c.pins, c.wires, not closed, {"A": a, "B": b})
                        value = actual.probe_dc(*tips).removeprefix("LED branch ")
                        self.assertEqual(sample.reading, "FLOAT" if value.startswith("Floating") else value)
                    self.assertFalse(any(row.reading for row in c.truth_samples(opened, tips[:1])))

    def test_each_button_has_its_own_supply(self):
        """Only powered buttons can drive gates, and held high starts at the rail."""
        level = make_level(["button", "button", "and", "r330", "green"])
        pins = pin_holes(level, range(len(level.modules)))
        plan = "A X1, B Y1, O1 R1, T1 A1, K1 -, + A+"
        wires = build(pins, plan, power_buttons=False)
        circuit = SandboxCircuit(level, pins, wires, bits={"A": 1, "B": 1})
        self.assertIn("Connect B+", circuit.error)
        self.assertEqual(circuit.fault_hole, pins["B+"])
        self.assertEqual(circuit.rows[0].levels["A"], 1)
        self.assertNotIn("B", circuit.rows[0].levels)
        self.assertFalse(circuit.lit)
        self.assertNotIn(("B+", "B"), trace(circuit).parts)

        supply = (pins["+"], pins["B+"])
        circuit = SandboxCircuit(level, pins, [*wires, supply], bits={"A": 1, "B": 1})
        self.assertFalse(circuit.error)
        self.assertEqual(circuit.lit, {"A1"})
        flow = trace(circuit)
        self.assertLess(flow.wires[supply][1], flow.parts["B+", "B"])
        self.assertLess(flow.parts["B+", "B"], flow.parts["O1+", "O1"])

    def test_a_gate_controlling_enable_never_hides_a_missing_input_or_a_loop(self):
        keys = "button button and not"
        waiting = board(keys, "A X1 X2, O1 O2-")
        self.assertEqual(waiting.floating_input, "Y1")
        self.assertEqual(waiting.fault_hole, waiting.pins["Y1"])
        self.assertIsNone(waiting.held_enable)
        for plan in ("A X1, B Y1 X2, O2 O2-", "A X1 X2, O2 Y1, O1 O2-"):
            loop = board(keys, plan)
            self.assertIn("Logic loop", loop.error)
            self.assertNotIn("blue", loop.error)
            self.assertIsNone(loop.held_enable)

    def test_enable_help_finds_an_actual_button_or_row_and_preserves_the_switch(self):
        for op in ("and", "or", "nand", "nor", "xor"):
            for a, b, opened in product((0, 1), repeat=3):
                c = board(f"button button {op} not switch", "A X1 X2, B Y1, O1 O2-",
                          A=a, B=b, switch_open=opened)
                row = c.rows[0]
                if row.levels["O1"] == 0:
                    self.assertIsNone(c.held_enable)
                    self.assertEqual(row.levels["O2"], 1 - a)
                    continue
                hint = c.held_enable
                self.assertEqual((hint.source, hint.output), ("O1", "O2"))
                self.assertEqual(hint.row[-1], str(1 - opened))
                samples = list(c.truth_samples(opened))
                target = next(s for s in samples if s.inputs == hint.row)
                self.assertIn("O2", target.enabled)
                changes = [p for p, v in zip(c.inputs, hint.row) if int(v) != c.inputs[p]]
                self.assertEqual(hint.button, changes[0] if len(changes) == 1 else None)
                self.assertFalse(any("O2" in s.enabled and s.inputs[-1] == hint.row[-1] and
                                     sum(x != y for x, y in zip(row.inputs, s.inputs)) < len(changes)
                                     for s in samples))

    def test_enable_help_rejects_unprotected_and_unreachable_settings(self):
        unsafe = board("button or not green", "A X1 Y1 X2, O1 O2-, O2 A1, K1 -", A=1)
        fixed = board("button or not", "+ X1, A Y1 X2, O1 O2-", A=1)
        for c in (unsafe, fixed):
            self.assertIsNone(c.held_enable.row)
            self.assertIsNone(c.held_enable.button)
            self.assertNotIn("Click", c.error)
        self.assertTrue(unsafe.unsafe_setting())

    def test_each_gate_has_its_own_power_pins(self):
        """A powered inverter drives its output even with an unpowered inverter downstream."""
        level = make_level(["button", "not", "not", "r330", "red"])
        pins = pin_holes(level, range(len(level.modules)))
        plan = "A X1, O1 X2, O2 R1, T1 A1, K1 -, + O1+, - O1-"
        wires = build(pins, plan, power_gates=False)
        circuit = SandboxCircuit(level, pins, wires, bits={"A": 1})
        self.assertEqual(circuit.fault_hole, pins["O2+"])
        self.assertEqual(circuit.rows[0].levels["O1"], 0)
        self.assertNotIn("O2", circuit.rows[0].levels)
        self.assertFalse(circuit.lit)

        circuit = SandboxCircuit(level, pins, build(pins, plan), bits={"A": 1})
        self.assertFalse(circuit.error)
        self.assertEqual(circuit.rows[0].levels["O2"], 1)
        self.assertEqual(circuit.lit, {"A1"})

    def test_downstream_probe_only_suggests_a_button_that_can_restore_its_signal(self):
        keys = "button button button not not r330 red"
        output = "O2 R1, T1 A1, K1 -"
        connected = "A X1, B O1-, O1 X2, - O2-"

        def circuit(plan, b=1):
            return board(keys, f"{plan}, {output}", A=1, B=b, C=1)

        stopped = circuit(connected)
        tips = stopped.pins["O2"], stopped.pins["-"]
        before = stopped.inputs.copy(), stopped.wires, stopped.rows.copy()
        issue = stopped.floating_probe(*tips)
        self.assertEqual(stopped.probe_dc(*tips), "Floating output at O2. B holds O1 off.")
        self.assertEqual((issue.downstream, issue.enable), ("O2", ("O1", "B")))
        self.assertEqual((stopped.inputs, stopped.wires, stopped.rows), before)
        self.assertEqual(circuit(connected, b=0).probe_dc(*tips), "5.00 V")

        for plan in (
            "A X1, B O1-, - O2-",  # Unconnected downstream input.
            "A X1, + O1-, O1 X2, - O2-",  # No button can change this EN.
            "A X1, B O1-, O1 X2, C O2-",  # A second independent control still holds the gate off.
            "B O1-, O2 X1, O1 X2, - O2-",  # Enabling the first gate leaves a cycle.
        ):
            with self.subTest(plan=plan):
                held = circuit(plan)
                self.assertIsNone(held.floating_probe(*tips).downstream)
                self.assertTrue(circuit(plan, b=0).probe_dc(*tips).startswith("Floating"))

    def test_downstream_probe_requires_both_parked_tips_to_be_readable(self):
        chain = "A X1, B O1-, O1 X2, - O2-"
        reference = "+ X3, O4 O3-, B X4, - O4-"
        keys = "button button not not not not red"
        held = board(keys, f"{chain}, {reference}, K1 -", A=1, B=1)
        released = board(keys, f"{chain}, {reference}, K1 -", A=1, B=0)
        red, other, ground = (held.pins[p] for p in ("O2", "O3", "-"))
        for pair in ((red, other), (other, red)):
            self.assertIsNone(held.floating_probe(*pair).downstream)
            self.assertIn("Floating output at O3", released.probe_dc(*pair))
        self.assertEqual(held.floating_probe(red, ground).enable, ("O1", "B"))
        self.assertEqual(released.probe_dc(red, ground), "5.00 V")

        unsafe = board(keys, f"{chain}, {reference}, O2 A1, K1 -", A=1, B=1)
        unsafe_released = board(keys, f"{chain}, {reference}, O2 A1, K1 -", A=1, B=0)
        self.assertIsNone(unsafe.floating_probe(red, ground).enable)
        self.assertEqual(unsafe_released.rows[0].unprotected, {"A1"})

    def test_first_led_repair_removes_a_real_break_even_with_parallel_jumpers(self):
        """Duplicated leads may make it impossible to clear a bare LED with one edit."""
        level = make_level(["red", "r330"])
        pins = pin_holes(level, (0, 4))
        wires = build(pins, "+ A1, K1 -")
        extra = build(pins, "+ A1, K1 -", alternate=True)
        for index, pin in enumerate(("A1", "K1")):
            c = SandboxCircuit(level, pins, [*wires, extra[1 - index]])
            self.assertEqual(c.bare_lamp_lead(), (wires[index], pins[pin]))
        self.assertIsNone(SandboxCircuit(level, pins, wires + extra).bare_lamp_lead())
        self.assertIsNone(board("red button", "+ A1, K1 -").bare_lamp_lead())
        c = board("red r330", "+ T1, R1 A1, K1 -", alternate=True)
        self.assertEqual(len(c.lamp_layouts), 4)
        self.assertIsNone(c.bare_lamp_lead())

    def test_open_led_advice_follows_the_actual_free_pin_across_boards(self):
        """Trace the unfinished branch across boards to the exact disconnected pin."""
        level = make_level(["r330", "red", "blue", "r680", "r220"])
        pins = pin_holes(level, (0, 4, 13, 16, 26))
        for plan, pin, advice in (
            ("+ R2, T2 A2", "K2", "ground"),
            ("K2 T2, R2 -", "A2", "signal output"),
            ("+ A2, K2 T2, R2 R3", "T3", "ground"),
            ("R3 R2, T2 A2, K2 -", "T3", "signal output"),
            ("+ K2", "A2", "polarity"),
            ("- R2, T2 A2", "K2", "polarity"),
        ):
            for alt in (False, True):
                with self.subTest(plan=plan, alternate=alt):
                    wires = build(pins, "+ R1, T1 A1, K1 -, " + plan, alt)
                    c = SandboxCircuit(level, pins, wires)
                    self.assertFalse(c.error)
                    self.assertEqual(c.lit, {"A1"})
                    target, note = c.open_led_end()
                    self.assertEqual(target, pin)
                    self.assertIn(advice, note)
                    self.assertIsNone(c.fault_hole)

    def test_a_float_on_a_gate_output_is_different_from_a_loose_probe(self):
        for gate, plan in (
            ("not", "A X1, O1- +"), ("not", "- O1-"),
            ("and", "A X1"), ("or", "A Y1"), ("xor", "A X1, O1+ -"),
        ):
            c = board(f"button {gate}", plan)
            for a, b in (("O1", "-"), ("-", "O1")):
                self.assertEqual(c.row_voltage(c.rows[0], c.pins[a], c.pins[b]), "FLOAT")
                issue = c.floating_probe(c.pins[a], c.pins[b])
                self.assertEqual(issue.gate, c.blocks[0])
                self.assertIsNone(issue.move)

    def test_one_loose_gate_and_lamp_need_only_the_signal_wire(self):
        """The free end can be on either side of the resistor, including through spare holes."""
        for gate, layout, alt, bit in product(
            ("not", "and", "or", "xor", "nand", "nor"),
            (("T1 A1, K1 -", "R1"), ("K1 R1, T1 -", "A1")),
            (False, True), (0, 1),
        ):
            branch, free = layout
            parts = f"button {gate} r330 green"
            plan = ("A X1" if gate == "not" else "A X1 Y1") + ", " + branch
            c = board(parts, plan, alternate=alt, A=bit)
            self.assertEqual(c.open_gate_path(c.rows[0]), ("O1", free))
            fixed = board(parts, plan + f", O1 {free}", alternate=alt, A=bit)
            self.assertFalse(fixed.error or fixed.bare_leds or fixed.open_gate_path(fixed.rows[0]))
            self.assertEqual("A1" in fixed.lit, bool(c.rows[0].levels["O1"]))

    def test_gate_advice_never_suggests_a_bare_lamp_or_another_source(self):
        for parts, plan in (
            ("green", "K1 -"), ("green r330", "A1 R1, T1 -"),
            ("green r330", "T1 A1, K1 -, R1 +"), ("green r330", "T1 A1, K1 -, O1- +"),
            ("green r330 r680", "T1 A1, K1 -, O1 R2"), ("green r330 red", "T1 A1, K1 -"),
            ("green r330 not", "T1 A1, K1 -, O1 X2"),
        ):
            c = board("button not " + parts, "A X1, " + plan)
            self.assertIsNone(c.open_gate_path(c.rows[0]), plan)

    def test_closed_switch_marks_the_free_contact_even_when_its_other_side_is_wired(self):
        """Identify the unwired switch contact regardless of the direction of current."""
        for first, last in (("S1", "S2"), ("S2", "S1")):
            for alt in (True, False):
                for path, rail in (("+ A1, K1 R1, T1", "-"), ("K1 -, A1 R1, T1", "+")):
                    plan = f"{path} {first}"
                    circuit = board("r330 red switch", plan, alternate=alt)
                    self.assertEqual(circuit.open_led_end()[0], last)
                    opened = board("r330 red switch", plan, alternate=alt, switch_open=True)
                    self.assertIsNone(opened.open_led_end())
                    repaired = board("r330 red switch", f"{plan}, {last} {rail}", alternate=alt)
                    self.assertEqual(repaired.lit, {"A1"})
                    self.assertIsNone(repaired.open_led_end())

    def test_spare_lamps_open_switches_and_active_low_leds_need_no_repair(self):
        """Avoid false repair prompts for intentionally dark or unused LEDs."""
        for keys, plan in (
            ("red blue r330", "+ R1, T1 A1, K1 -"),
            ("red r330 switch", "+ S1, S2 R1, T1 A1, K1 -"),
            ("button red r330", "+ R1, T1 A1, K1 A"),
            ("button red r330", "A R1, T1 A1, K1 -"),
        ):
            for bit in (0, 1):
                c = board(keys, plan, switch_open=True, A=bit)
                self.assertIsNone(c.open_led_end())

    def test_series_advice_uses_outer_pins_and_leaves_the_middle_floating(self):
        """Diagnose insufficient series voltage without inventing a midpoint reading."""
        for plan in ("+ R1, T1 A2, K2 A1, K1 -", "+ A2, K2 T1, R1 A1, K1 -"):
            c = board("r330 red blue", plan)
            self.assertFalse(c.lit)
            hint = c.led_hint
            self.assertEqual((hint.anode, hint.cathode, hint.count), ("A2", "K1", 2))
            self.assertIn("5.10 V", hint.reason)
            self.assertIn("5.00 V", hint.reason)
            self.assertIn("Floating", c.probe_dc(c.pins["K2"]))
        for plan in ("+ R1, T1 A2, K2 A1", "+ A1, K1 K2, A2 R1, T1 -", "+ R1, T1 A1, K1 A2, K2 A1"):
            self.assertIsNone(board("r330 red blue", plan).led_hint)

    def test_bypassed_led_and_reversed_divider_leads(self):
        """Locate a bypass jumper and check the sign of a reversed divider measurement."""
        c = board("r330 red", "+ R1, T1 A1, K1 -, A1 K1")
        self.assertIn("bypasses", c.error)
        self.assertEqual(c.fault_wire, c.wires[-1])
        self.assertFalse(c.lit)
        for plan in ("+ R1, T1 R2 K1, T2 A1 -", "+ R1 K1, T1 R2 A1, T2 -"):
            c = board("r330 r330 red", plan)
            self.assertIn("reversed", c.error)
            self.assertIsNone(c.led_hint)

    def test_wire_bypass_is_permanent_even_with_a_switch(self):
        """Distinguish a fixed bypass wire from an intentional switch across an LED."""
        base = "+ R1, T1 A1, K1 -"
        shunt = base + ", A1 S1, K1 S2"
        for plan in (base, shunt):
            for opened in (True, False):
                c = board("r330 red switch", plan + ", A1 K1", switch_open=opened)
                self.assertIn("bypasses", c.error)
                self.assertEqual(c.fault_wire, c.wires[-1])
        closed = board("r330 red switch", shunt)
        self.assertFalse(closed.error)
        self.assertFalse(closed.lit)
        self.assertIsNone(closed.fault_wire)
        self.assertEqual(board("r330 red switch", shunt, switch_open=True).lit, {"A1"})

    def test_polarity_follows_the_led_branch_instead_of_the_number_of_parts(self):
        """Detect reversed polarity in several resistor and divider layouts."""
        for plan in ("+ R1, T1 R2 K1, T2 A1 -", "+ R1 K1, T1 R2 A1, T2 -", "+ R1, T1 K1, A1 R2, T2 -"):
            c = board("r330 r330 red switch button r220", plan, A=1)
            self.assertIn("reversed", c.error)
            self.assertEqual(c.fault_hole, c.pins["A1"])
        switched = "+ R1, T1 S1, S2 K1, A1 -"
        self.assertIn("reversed", board("r330 red switch", switched).error)
        self.assertFalse(board("r330 red switch", switched, switch_open=True).error)
        # A button can change the polarity, even when driving through a resistor.
        for bit in (0, 1):
            c = board("button red r330 r330 r330", "A R1, T1 A1, + R2, T2 K1 R3, T3 -", A=bit)
            self.assertFalse(c.error)
            self.assertEqual("A1" in c.lit, bool(bit))

    def test_closed_switch_extends_dark_series_path_across_boards(self):
        """Trace the combined LED drop through a closed switch on another board."""
        lesson = make_level(["r330", "red", "blue", "switch"])
        pins = pin_holes(lesson, (0, 4, 16, 22))
        for alternate in (False, True):
            wires = build(pins, "+ R1, T1 A1, K1 S1, S2 A2, K2 -", alternate)
            c = SandboxCircuit(lesson, pins, wires)
            self.assertEqual((c.led_hint.anode, c.led_hint.cathode), ("A1", "K2"))
            self.assertIn("5.10 V", c.led_hint.reason)
            self.assertIn("5.00 V", c.led_hint.reason)
            self.assertIsNone(SandboxCircuit(lesson, pins, wires, switch_open=True).led_hint)

    def test_leds_share_the_actual_tap_voltage(self):
        """Check that a conducting red LED can hold a parallel green LED below threshold."""
        # A lower-drop red LED pulls the common tap below green's threshold.
        c = board("r220 red green", "+ R1, T1 A1 A2, K1 K2 -")
        self.assertEqual(c.lit, {"A1"})
        self.assertEqual(c.dim_led()[0], "A2")
        self.assertEqual(set(trace(c).leds), {"A1"})
        # In series, the tap must support both drops together.
        for lower, expected in ((330, set()), (1000, {"A1", "A2"})):
            c = board(f"r220 r{lower} red green", "+ R1, T1 R2 A1, K1 A2, T2 K2 -")
            self.assertEqual(c.lit, expected)
            self.assertEqual(set(trace(c).leds), expected)

    def test_dark_upper_led_does_not_disconnect_a_series_pair_below_the_tap(self):
        """Keep the lower LED path active when the upper diode stops conducting."""
        # The two red LEDs each drop 1.9 V plus 1 ohm times their common current.
        # The unloaded divider is equivalent to a source with R1 and R2 in parallel.
        unloaded = 5 * 1000 / (220 + 1000)
        source_ohms = 220 * 1000 / (220 + 1000)
        amps = (unloaded - 3.8) / (source_ohms + 2)
        for alternate in (False, True):
            c = board(
                "r220 r1000 red red green",
                "+ R1 A3, T1 R2 A1 K3, T2 K2 -, K1 A2",
                alternate=alternate,
            )
            self.assertFalse(c.error)
            self.assertEqual(c.lit, {"A1", "A2"})
            self.assertEqual(set(trace(c).leds), c.lit)
            self.assertAlmostEqual(c.rows[0].voltages[c.nodes["T1"]], 3.8 + 2 * amps)
            self.assertAlmostEqual(c.rows[0].voltages[c.nodes["A2"]], 1.9 + amps)

    def test_led_between_two_powered_branches_remains_below_threshold(self):
        """Use the difference between two live nodes to decide whether an LED lights."""
        # The first LED bridges a 2.5 V divider and the anode of the second LED.
        # A2 and A3 share a 330 ohm series path independently of the divider.
        c = board("r330 r220 r220 green green green", "+ R2 A3, T2 R3 A1, R1 K1 A2, T1 K3, - T3 K2")
        self.assertEqual(c.lit, {"A2", "A3"})
        self.assertEqual(set(trace(c).leds), c.lit)
        volts = c.rows[0].voltages
        self.assertAlmostEqual(volts[c.nodes["A1"]], 2.5)
        self.assertAlmostEqual(volts[c.nodes["K1"]], 2 + (5 - 4) / (330 + 2))

    def test_unprotected_led_preserves_voltage_checks_on_a_separate_divider(self):
        """Keep divider measurements available despite a separate unsafe lamp branch."""
        # A2 is directly across the rails. A1 still sees only 0.90 V.
        c = board("r1000 r220 red blue", "+ R1 A2, T1 R2 A1, T2 K1 K2 -")
        self.assertEqual(c.bare_leds, {"A2"})
        self.assertEqual(c.fault_hole, c.pins["A2"])
        self.assertIn("resistor", c.error)
        self.assertNotIn("A1", c.lit)
        self.assertFalse(trace(c).leds)
        self.assertAlmostEqual(c.rows[0].voltages[c.nodes["T1"]], 5 * 220 / (1000 + 220))

    def test_sampling_a_different_driver_does_not_change_live_voltage(self):
        """Leave probe readings unchanged after evaluating hypothetical inputs."""
        c = board("button r330 r330 red", "A R1, T1 R2 A1, T2 K1 -", A=0)
        row = c.evaluate({"A": 1}, "")
        self.assertEqual(set(trace(c, row).leds), {"A1"})
        self.assertFalse(trace(c).leds)
        self.assertIn("0.000 V", c.probe_dc(c.pins["A1"]))
        self.assertIsNone(c.dim_led())

    def test_dark_led_safety_matches_the_truth_table_and_preserves_live_inputs(self):
        """Find unsafe truth-table rows without changing the active button settings."""
        for alternate in (True, False):
            c = board("button button and red", "A X1, B Y1, O1 A1, K1 -", alternate=alternate)
            live = c.rows[0]
            self.assertFalse(c.bare_leds)
            self.assertEqual(c.unsafe_setting(), ("A1", "A=1, B=1"))
            rows = list(c.input_rows())
            self.assertEqual([r.inputs for r in rows], ["00", "01", "10", "11"])
            self.assertEqual([r.unprotected for r in rows], [set(), set(), set(), {"A1"}])
            self.assertIs(rows[0], live)
            self.assertEqual(c.rows, [live])
            self.assertEqual(c.inputs, {"A": 0, "B": 0})
            self.assertFalse(c.lit or c.error or c.fault_hole)
            self.assertEqual(c.probe_dc(c.pins["O1"]), "0.00 V to ground")

    def test_safety_handles_active_low_indicators_and_open_switches(self):
        """Check active-low LED protection only when the switch completes its path."""
        plan = "+ A1, K1 S1, S2 A"
        opened = board("button switch red", plan, switch_open=True, A=1)
        self.assertIsNone(opened.unsafe_setting())
        closed = board("button switch red", plan, A=1)
        self.assertEqual(closed.unsafe_setting(), ("A1", "A=0"))
        conducting = board("button switch red", plan, A=0)
        self.assertEqual(conducting.bare_leds, {"A1"})
        self.assertIsNone(conducting.unsafe_setting())
        for safe in ("+ R1, T1 A1, K1 A", "+ A1, K1 R1, T1 A", "A A1", "A A1 K1"):
            self.assertIsNone(board("button red r330", safe, A=1).unsafe_setting())

    def test_safety_uses_the_actual_button_and_lamp_labels(self):
        """Preserve nonconsecutive device IDs in safety advice."""
        level = make_level(["button", "button", "red"], [4, 2, 9])
        pins = pin_holes(level, (3, 0, 12))
        c = SandboxCircuit(level, pins, build(pins, "D A9, K9 B"))
        self.assertEqual(c.unsafe_setting(), ("A9", "D=1, B=0"))
        short = board("button red", "A +, K1 -")
        self.assertEqual(list(short.input_rows()), [])
        self.assertIsNone(short.unsafe_setting())

    def test_divider_can_carry_current_without_lighting_its_led(self):
        """Trace divider current even when the LED lacks forward voltage."""
        # The tap has 5 * lower / (upper + lower) volts before the LED conducts.
        # Exactly the forward drop leaves no voltage to drive LED current.
        for upper, lower, color, lights in (
            (1000, 220, "red", False),
            (680, 330, "red", False),
            (330, 220, "red", True),
            (330, 220, "green", False),
            (330, 330, "green", True),
            (330, 330, "blue", False),
            (330, 680, "blue", True),
        ):
            for alternate in (False, True):
                with self.subTest(upper=upper, lower=lower, color=color, alternate=alternate):
                    c = board(f"r{upper} r{lower} {color}", "+ R1, T1 R2 A1, T2 K1 -", alternate=alternate)
                    expected = {"A1"} if lights else set()
                    self.assertEqual(c.lit, expected)
                    flow = trace(c)
                    self.assertEqual(set(flow.leds), expected)
                    self.assertEqual(("A1", "K1") in flow.parts, lights)
                    self.assertTrue({("R1", "T1"), ("R2", "T2")} <= flow.parts.keys())

    def test_divider_voltage_is_relative_to_the_led_cathode(self):
        """Measure the drop across the upper branch with the cathode above ground."""
        # Place the LED across the upper resistor and reverse both resistors.
        # The anode stays at 5 V while the cathode moves from 4.1 V to 2.5 V.
        for upper, lights in ((220, False), (1000, True)):
            c = board(f"r{upper} r1000 red", "+ T1 A1, R1 T2 K1, R2 -")
            self.assertEqual("A1" in c.lit, lights)
            self.assertEqual("A1" in trace(c).leds, lights)

    def test_divider_advice_depends_on_the_measured_nodes(self):
        """Match divider guidance to the selected tap and reference."""
        for alternate in (True, False):
            c = board("r680 r220", "+ T2, R2 T1, R1 -", alternate=alternate)
            for tap in ("R2", "T1"):
                pair = (c.pins[tap], c.pins["-"])
                self.assertEqual([p.ohms for p in c.measured_divider(pair)], [220, 680])
                self.assertIsNone(c.measured_divider(pair[::-1]))
            self.assertIsNone(c.measured_divider((c.pins["+"], c.pins["-"])))
        for wiring in ("+ T2, R2 T1", "+ T2 T1, R1 R2 -", "+ T2, R2 T1, R1 -, + -"):
            c = board("r330 r330", wiring)
            self.assertIsNone(c.measured_divider((c.pins["R2"], c.pins["-"])))

    def test_labels_stay_unique_across_families_and_deletions(self):
        """Keep pin names distinct as parts are removed and IDs become available."""
        level = make_level(list(CATALOG))
        self.assertEqual(len(level.pins), len(set(level.pins)))
        self.assertTrue(all(len(pin) <= 3 for pin in level.pins))
        keys, ids = ["green", "r330", "button", "nor"], [2, 2, 3, 2]
        level = make_level(keys, ids)
        self.assertEqual(level.inputs, "C")
        self.assertEqual(level.modules[0].pins, ("A2", "K2"))
        self.assertEqual(level.modules[-1].pins, ("X2", "Y2", "O2"))
        self.assertEqual(level.modules[-1].supply, (("O2+", "+"), ("O2-", "-")))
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
        """Allow empty boards and independent lamp branches without campaign goals."""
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
        """Flag conflicting sources and LED paths missing a current-limiting resistor."""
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
        """Distinguish a backward LED from one driven by a sinking output."""
        c = board("red r330", "+ T1, R1 K1, A1 -")
        self.assertIn("reversed", c.error)
        self.assertFalse(c.lit)
        plan = "+ R1, T1 A1, K1 A"
        self.assertEqual(board("button red r330", plan, A=0).lit, {"A1"})
        off = board("button red r330", plan, A=1)
        self.assertFalse(off.error)
        self.assertFalse(off.lit)

    def test_switch_can_gate_light_or_logic(self):
        """Test a switch in both a lamp path and a gate's input path."""
        for keys, plan in (
            ("switch red r330", "+ R1, T1 S1, S2 A1, K1 -"),
            ("switch button not red r330", "A S1, S2 X1, + R1, T1 A1, K1 O1"),
        ):
            c = board(keys, plan, A=1)
            self.assertFalse(c.error)
            self.assertIn(("S1", "S2"), trace(c).parts)
            self.assertIn("A1", trace(c).leds)
            self.assertFalse(board(keys, plan, switch_open=True, A=1).lit)

    def test_live_buttons_drive_every_gate(self):
        """Compare live LED states with the truth table for each gate."""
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
        self.assertIn("X1", board("not", "+ O1+, - O1-").error)

    def test_bridge_trace_follows_the_measured_drop_in_both_directions(self):
        """Reverse or suppress the bridge animation as the voltage difference changes."""
        wiring = "+ R1 R3, T1 R2 R5, T3 R4 T5, - T2 T4"
        for upper, direction in ((220, 1), (330, 0), (680, -1)):
            with self.subTest(upper=upper):
                c = board(f"r{upper} r330 r330 r330 r330", wiring)
                drop = float(c.probe_dc(c.pins["R5"], c.pins["T5"]).split()[0])
                self.assertEqual((drop > 0) - (drop < 0), direction)
                flow = trace(c)
                self.assertEqual(("R5", "T5") in flow.parts, direction > 0)
                self.assertEqual(("T5", "R5") in flow.parts, direction < 0)
                self.assertEqual(len(flow.wires), 8 if direction else 6)

    def test_bridge_shares_rails_with_an_independent_logic_led(self):
        """Keep bridge behavior independent of a logic lamp on the same rails."""
        c = board(
            "r330 r330 r330 r330 r330 button not red r220",
            "+ R1 R3, T1 R2 R5, T3 R4 T5, - T2 T4 K1, A X1, O1 R6, T6 A1",
        )
        self.assertEqual(c.probe_dc(c.pins["R5"], c.pins["T5"]), "0.00 V")
        self.assertIn("LED branch", c.probe_dc(c.pins["A1"], c.pins["-"]))
        flow = trace(c)
        self.assertIn("A1", flow.leds)
        self.assertIn(("O1+", "O1"), flow.parts)
        self.assertFalse({("R5", "T5"), ("T5", "R5")} & flow.parts.keys())

    def test_resistors_carry_a_defined_gate_input_without_acting_as_drivers(self):
        """Propagate through a series path in both states and flag ambiguous paths."""
        parts = "button not r330 r680"
        for bit in (0, 1):
            circuit = board(parts, "A R1, T1 T2, R2 X1", A=bit)
            self.assertFalse(circuit.error, circuit.error)
            row = circuit.rows[0]
            self.assertEqual((row.levels["X1"], row.levels["O1"]), (bit, 1 - bit))
            self.assertNotIn(circuit.nodes["X1"], circuit.sources)
            flow = trace(circuit, row)
            expected = {("R1", "T1"), ("T2", "R2")} if bit else set()
            self.assertEqual(flow.signal_parts, expected)
        for layout, diagnostic in (
            ("T1 T2, R2 X1", "Connect NOT input X1"),
            ("+ R1, T1 T2 X1, R2 -", "reaches several sources"),
        ):
            circuit = board(parts, layout)
            self.assertNotIn("X1", circuit.rows[0].levels)
            self.assertNotIn("O1", circuit.rows[0].levels)
            self.assertIn(diagnostic, circuit.error)

    def test_logic_outputs_can_drive_a_resistor_in_either_direction(self):
        """Reverse the resistor trace when the signal and its inverse trade levels."""
        for bit in (0, 1):
            c = board("button not r330", "A X1 R1, O1 T1", A=bit)
            flow = trace(c)
            self.assertIn(("R1", "T1") if bit else ("T1", "R1"), flow.parts)
            driver = ("A+", "A") if bit else ("O1+", "O1")
            self.assertIn(driver, flow.parts)
            # The NOT trainer sinks internally. No load current passes through EN.
            self.assertNotIn(("O1", "O1-"), flow.parts)
            self.assertNotIn(("O1-", "O1"), flow.parts)

    def test_two_input_gate_sinks_through_its_ground_contact(self):
        """Other trainers still have a dedicated ground path for a low output."""
        c = board("button nand r330", "A X1 Y1 R1, O1 T1", A=1)
        flow = trace(c)
        self.assertIn(("R1", "T1"), flow.parts)
        self.assertIn(("O1", "O1-"), flow.parts)

    def test_parallel_chains_trace_every_component_once(self):
        """Trace each branch once even when the circuit has thousands of complete paths."""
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
