"""Independent builds for every island puzzle, using named pins only in these fixtures."""

import unittest
from collections import Counter

from battery_quest.common.wiring import hole, normalized_wire, strip
from battery_quest.island.island_circuit import Circuit, pin_holes, score
from battery_quest.island.island_labs import ALL_LEVELS as LESSONS
from battery_quest.island.island_meter import meter, readout
from tests.island.test_cove_levels import BUILDS as COVE_BUILDS
from tests.island.test_lagoon_levels import BUILDS as LAGOON_BUILDS

BUILDS = (
    "+ R1, R2 A, K -",
    "+ A, K R1, R2 -",
    "+ R1, R2 S1, S2 A, K -",
    "+ S1, S2 A, K R1, R2 -",
    "+ R1 T1, R2 A1, T2 A2, K1 -, K2 -",
    "+ R1, R2 M T1, T2 -",
    "+ R1 T1, R2 T2 A, K -",
    "A N1, N L, K R1, R2 -",
    "A P1, B P2, P L, K R1, R2 -",
    "B O1, A O2, O T1, C T2, T L, K R1, R2 -",
    "A X1, B X2, X Y1, C Y2, Y L, K R1, R2 -",
    "B P1, A P2, P N1, N L, K R1, R2 -",
    "A O2, B O1, C N1, O P1, N P2, P L, K R1, R2 -",
    "A X1 P1, B X2 P2, X L0, P L1, K0 R1, R2 -, K1 U1, U2 -",
    "A P1, C N1 T1, N P2, B T2, P O1, T O2, O L, K R1, R2 -",
    "+ V, - G, A I, E L, K R1, R2 -",
    "+ V, - G, A I, B J, E L, K R1, R2 -",
    "+ V, - G, A I, B J, E O1, C O2, O L, K R1, R2 -",
    "A N1, N D0, Q0 L, K R1, R2 -",
    "A X1, Q0 L X2, X D0, K R1, R2 -",
    "+ V, - G, A I, B J, E X1 P1, Q0 X2 P2 L0, X D0, Q1 L1 Y1, P Y2, Y D1, K0 R1, R2 -, K1 U1, U2 -",
    "+ R1, R2 T1 U1, T2 U2 A, K -",
    "+ R1, R2 T1, T2 U1 S1 M, U2 S2 -",
    "+ R1, W T1, - U1, R2 T2 U2 M",
    "+ R1 U1, R2 T1 F1 M, U2 S1 F2, T2 S2 -",
    "+ R1 7, Z 4, 3 R2 T1, 6 M U1 2, - T2 U2",
    *(LAGOON_BUILDS[i] for i in range(26, 38)),
    *(COVE_BUILDS[i] for i in range(38, 46)),
    "A D0 X1, Q0 X2, X L, K R1, R2 -",
    "A D0 P1, Q0 N1, N P2, P L, K R1, R2 -",
    "+ V, - G, A O1, Q0 O2 L, O I, B J, E D0, K R1, R2 -",
    "Q0 D1 L0, Q1 N1 L1, N D0, K0 R1, R2 -, K1 U1, U2 -",
    "+ V, - G, A I, B J, E P1 T1, Q1 N1 L1, N P2, P D0, Q0 T2 L0, T D1, K0 R1, R2 -, K1 U1, U2 -",
)


def build(pins, plan, alternate=False, *, power_buttons=True, power_gates=True):
    """Turn named connection groups into jumper pairs for a reference solution."""
    named = plan.replace(",", " ").split()
    gate_returns = {p for p in pins if p != "-" and p.endswith("-") and p[:-1] + "+" in pins}
    gate_supplies = {p[:-1] + "+" for p in gate_returns}
    extras = []
    if power_buttons:
        buttons = [p for p in pins if p == "PWR" or (len(p) == 2 and p.endswith("+"))]
        extras.extend(f"+ {p}" for p in buttons if p not in named and p not in gate_supplies)
    if power_gates:
        gates = gate_supplies | gate_returns
        extras.extend(f"{p[-1]} {p}" for p in pins if p not in named and p in gates)
    plan = ", ".join([plan, *extras])
    wires = []
    for group in plan.split(","):
        ends = [pins[p] for p in group.split()]
        if alternate:
            ends = [hole(page, col, row if row < 0 else 0 if row < 5 else 9) for _, page, col, row in ends]
            ends.reverse()
        wires.extend(normalized_wire(ends[0], h) for h in ends[1:])
    return wires


class IslandChecks(unittest.TestCase):
    """Evaluate independent solutions to the campaign challenges."""

    def test_levels(self):
        """Solve each campaign circuit and check the supported alternative layouts."""
        self.assertEqual(len(LESSONS), 51)
        for i, (lesson, plan) in enumerate(zip(LESSONS, BUILDS, strict=True)):
            with self.subTest(level=i):
                pins = pin_holes(lesson, range(len(lesson.modules)))
                program = "Invert" if lesson.programmable else "Copy"
                self.assertEqual(len(pins), len(lesson.pins))
                self.assertEqual(len(set(map(strip, pins.values()))), len(pins))
                self.assertTrue(Circuit(lesson, pins, []).error)
                self.assertEqual(len(set(lesson.hints)), 2)
                wires = build(pins, plan)
                self.assertEqual(lesson.par, len(wires))
                self.assertNotEqual(wires, build(pins, plan, True))
                for alternate in (False, True):
                    trial = build(pins, plan, alternate)
                    self.assertFalse(Circuit(lesson, pins, trial, program=program).error)
                    for w in trial:
                        self.assertTrue(Circuit(lesson, pins, [x for x in trial if x != w], program=program).error)
                self.assertTrue(Circuit(lesson, pins, wires + [(pins["+"], pins["-"])]).error)
                a, b = wires.pop()
                bridge = hole(4, 21, 7)
                self.assertFalse(Circuit(lesson, pins, wires + [(a, bridge), (b, bridge)], program=program).error)
                if lesson.networks:
                    for groups in lesson.networks:
                        self.assertEqual(
                            Counter(p for group in groups for p in group),
                            Counter(lesson.pins),
                        )
                else:
                    self.assertEqual(len(lesson.table), 2 ** len(lesson.inputs.split()))
                    for m in lesson.modules:
                        if m.op in ("AND", "XOR", "OR", "NAND", "NOR"):
                            a, b = m.pins[:2]
                            names = {a: b, b: a}
                            swap = ", ".join(
                                " ".join(names.get(pin, pin) for pin in group.split()) for group in plan.split(",")
                            )
                            self.assertFalse(Circuit(lesson, pins, build(pins, swap), program=program).error)

    def test_bad_function_and_short(self):
        """Distinguish an incorrect logic function from two outputs shorted together."""
        pins = pin_holes(LESSONS[16], range(4))
        wrong = build(pins, "+ V, - G, B I, A J, E L, K R1, R2 -")
        wrong_circuit = Circuit(LESSONS[16], pins, wrong)
        self.assertEqual(wrong_circuit.logic_feedback.result, "Lamp L was on (1). It should have been off (0).")
        self.assertIn("outputs", Circuit(LESSONS[16], pins, wrong + [(pins["A"], pins["B"])]).error)

    def test_button_bank_needs_five_volts_on_its_shared_power_pin(self):
        """Require an actual rail connection before either button can send a bit."""
        level = LESSONS[8]
        pins = pin_holes(level, range(len(level.modules)))
        wires = build(pins, BUILDS[8], power_buttons=False)
        for leads in (wires, [*wires, (pins["-"], pins["PWR"])]):
            with self.subTest(leads=leads):
                circuit = Circuit(level, pins, leads)
                self.assertIn("Connect PWR", circuit.error)
                self.assertEqual(circuit.fault_hole, pins["PWR"])
                self.assertTrue(all(not ({"A", "B"} & row.levels.keys()) for row in circuit.rows))
                self.assertFalse(any(row.lit for row in circuit.rows))
        # Any socket on the supply pin's strip can feed the button bank.
        _, page, column, _ = pins["PWR"]
        circuit = Circuit(level, pins, [*wires, (pins["+"], hole(page, column, 0))])
        self.assertFalse(circuit.error)
        self.assertEqual([row.actual for row in circuit.rows], ["0", "0", "0", "1"])

    def test_button_power_repair_requires_one_cut_that_preserves_power(self):
        level = LESSONS[7]
        pins = pin_holes(level, range(len(level.modules)))
        signal, power, red, gate_power = (pins[pin] for pin in ("A", "PWR", "+", "N+"))
        bridge = normalized_wire(signal, power)
        feed = normalized_wire(power, red)
        parallel = normalized_wire(hole(0, signal[2], 0), hole(0, power[2], 0))
        shared_supply = normalized_wire(signal, gate_power)

        def evaluate(wires):
            return Circuit(level, pins, wires)

        for alternate in (parallel, shared_supply):
            with self.subTest(alternate=alternate):
                circuit = evaluate((bridge, alternate, feed))
                self.assertTrue(circuit.short)
                self.assertIsNone(circuit.button_power_repair())
                self.assertEqual(circuit.fault_wire, feed)

        # A gate and button can legitimately share one feed on two strips.
        gate_feed = normalized_wire(gate_power, power)
        circuit = evaluate((shared_supply, gate_feed, feed))
        self.assertEqual(circuit.fault_wire, feed)
        self.assertEqual(circuit.button_power_repair(), (shared_supply, signal, "A", "PWR"))

        # A directly joined to red is also disconnected as a source until PWR has power.
        tied_high = normalized_wire(signal, red)
        before = evaluate((tied_high,))
        self.assertFalse(before.short)
        self.assertIn("A is on 5 V", before.button_power_note(power, red))
        after = evaluate((tied_high, feed))
        self.assertTrue(after.short)
        self.assertEqual(after.fault_wire, tied_high)

        # The bad branch can have a redundant connection farther from A.
        spare = hole(0, 0, 0)
        upstream = normalized_wire(signal, spare)
        downstream = normalized_wire(spare, power)
        extra = normalized_wire(hole(0, spare[2], 1), hole(0, power[2], 0))
        circuit = evaluate((upstream, downstream, extra, feed))
        self.assertEqual(circuit.button_power_repair(), (upstream, signal, "A", "PWR"))

    def test_wrong_supplies_identify_the_bad_jumper_before_requesting_another_rail(self):
        """Following the suggested repair should never bridge the two supply rails."""
        for i, pin, rail in ((7, "PWR", "+"), (7, "N+", "+"), (7, "N-", "-"),
                             (8, "P+", "+"), (8, "P-", "-")):
            level = LESSONS[i]
            pins = pin_holes(level, range(len(level.modules)))
            valid = build(pins, BUILDS[i])
            correct = next(w for w in valid if pins[pin] in w)
            base = [w for w in valid if w != correct]
            wrong = "-" if rail == "+" else "+"
            _, page, col, _ = pins[pin]
            for end in (pins[pin], hole(page, col, 0)):
                with self.subTest(pin=pin, end=end):
                    bad = normalized_wire(end, pins[wrong])
                    c = Circuit(level, pins, [bad, *base])
                    self.assertEqual(c.fault_wire, bad)
                    self.assertEqual(c.fault_hole, end)
                    self.assertIn("Separate", c.error)
                    self.assertFalse(c.short)
                    fixed = Circuit(level, pins, [*base, correct])
                    self.assertFalse(fixed.error)

    def test_supply_diagnosis_preserves_good_ground_when_it_was_added_last(self):
        """Recognize a wrong jumper even before either end is connected to a rail."""
        level = LESSONS[8]
        pins = pin_holes(level, range(len(level.modules)))
        wires = build(pins, BUILDS[8], power_buttons=False)
        wrong = normalized_wire(pins["PWR"], pins["P-"])
        for leads in ([wrong], [wrong, *wires], [*wires, wrong]):
            c = Circuit(level, pins, leads)
            self.assertEqual(c.fault_wire, wrong)
            self.assertEqual(c.fault_hole, pins["PWR"])
            self.assertIn("Separate PWR", c.error)

    def test_not_has_no_output_until_power_and_enable_are_valid(self):
        """Test the signal without power, with EN floating, and with reversed rails."""
        lesson = LESSONS[7]
        pins = pin_holes(lesson, range(len(lesson.modules)))
        signal = build(pins, BUILDS[7], power_gates=False)
        supply = (pins["+"], pins["N+"])
        enable = (pins["-"], pins["N-"])
        reversed_leads = [(pins["-"], pins["N+"]), (pins["+"], pins["N-"])]
        cases = (([], "N+", "Connect N+"), ([supply], "N-", "No signal at N- (EN)"),
                 ([enable], "N+", "Connect N+"), (reversed_leads, "N+", "Connect N+"))
        for leads, missing, caption in cases:
            with self.subTest(leads=leads):
                circuit = Circuit(lesson, pins, [*signal, *leads])
                self.assertIn(caption, circuit.error)
                self.assertEqual(circuit.fault_hole, pins[missing])
                self.assertEqual([row.actual for row in circuit.rows], ["?", "?"])
                self.assertTrue(all("N" not in row.levels for row in circuit.rows))
                self.assertFalse(any(row.lit for row in circuit.rows))
        circuit = Circuit(lesson, pins, [*signal, supply, enable])
        self.assertFalse(circuit.error)
        self.assertEqual([row.actual for row in circuit.rows], ["1", "0"])

    def test_logic_loop_points_inside_feedback_instead_of_at_a_downstream_gate(self):
        """Trace a cycle back to its feedback pair even when another gate receives it."""
        for n, plan, driver, pin in (
            (7, "N N1, N L, K R1, R2 -", "N", "N1"),
            (9, "O T1, T O1, A O2, B T2, T L, K R1, R2 -", "T", "O1"),
            (9, "O T1, T O1, A O2, B T2, O L, K R1, R2 -", "O", "T1"),
            (9, "T O1 T1, A O2, B T2, O L, K R1, R2 -", "T", "T1"),
        ):
            with self.subTest(plan=plan):
                lesson = LESSONS[n]
                pins = pin_holes(lesson, range(len(lesson.modules)))
                circuit = Circuit(lesson, pins, build(pins, plan, alternate=True))
                self.assertIn("Logic loop", circuit.error)
                self.assertNotIn("flip-flop", circuit.error)
                self.assertEqual(circuit.fault_hole, pins[pin])
                self.assertIn(f"{driver} from {pin}", circuit.error)

    def test_unused_logic_button_and_tied_inputs_preserve_the_failed_truth_row(self):
        """Keep the counterexample visible when a button is unused or inputs are tied."""
        lesson = LESSONS[8]
        pins = pin_holes(lesson, (13, 0, 7, 3))
        for plan, unused, row in (
            ("A P1 P2", "B", "Tested A on (1), B off (0)."),
            ("B P1 P2", "A", "Tested A off (0), B on (1)."),
            ("A P1, + P2", "B", "Tested A on (1), B off (0)."),
        ):
            with self.subTest(plan=plan):
                wires = build(pins, plan + ", P L, K R1, R2 -", alternate=True)
                circuit = Circuit(lesson, pins, wires)
                self.assertEqual(circuit.fault_hole, pins[unused])
                self.assertIn(f"{unused} is unused", circuit.error)
                self.assertIn(row, circuit.error)
                self.assertIn("Lamp L was on (1). It should have been off (0).", circuit.error)
                self.assertEqual("P1 and P2" in circuit.error, "+" not in plan)

    def test_quiet_water_identifies_only_the_direct_repair_for_the_unused_lookout(self):
        lesson = LESSONS[30]
        pins = pin_holes(lesson, (0, 1, 12, 13, 6, 14))
        plan = "A O2, B O1, O P2, B P1, P R2, R1 L, K -"
        wires = build(pins, plan, alternate=True)
        wrong, = build(pins, "B P1", alternate=True, power_buttons=False, power_gates=False)
        right, = build(pins, "C P1", alternate=True, power_buttons=False, power_gates=False)
        gate_end = next(h for h in wrong if strip(h) == strip(pins["P1"]))
        circuit = Circuit(lesson, pins, wires)
        fault = circuit.failed_cases["001"]
        self.assertEqual((fault.pin, circuit.case_wire(fault)), ("P1", ("P1", gate_end, wrong)))
        self.assertEqual(fault.advice, "Button C is unused. Keep P1 wired. Move its B end to C.")
        self.assertEqual((fault.input_move.lead, fault.input_move.source, fault.input_move.target),
                         (circuit.case_wire(fault), "B", "C"))
        self.assertEqual(circuit.input_repairs((circuit.nodes["C"],)), ["P1"])
        remaining = [w for w in wires if w != wrong]
        self.assertFalse(Circuit(lesson, pins, remaining + [right]).error)

        # The same wrong signal can pass through an unnamed strip. Moving that
        # end is no longer the direct, labeled repair the guide can promise.
        bus = hole(0, 29, 1)
        self.assertNotIn(strip(bus), map(strip, pins.values()))
        indirect = Circuit(lesson, pins, remaining + [normalized_wire(h, bus) for h in wrong])
        fault = indirect.failed_cases["001"]
        self.assertEqual(indirect.input_repairs((indirect.nodes["C"],)), ["P1"])
        reroute = "Button C is unused. Reroute the input wiring to use C. Keep outputs separate."
        self.assertEqual((fault.pin, fault.advice), ("C", reroute))
        self.assertIsNone(fault.input_move)
        self.assertIsNone(indirect.case_wire(fault))

        doubled = Circuit(lesson, pins, wires + [normalized_wire(pins["B"], pins["P1"])])
        fault = doubled.failed_cases["001"]
        self.assertEqual(doubled.input_repairs((doubled.nodes["C"],)), ["P1"])
        self.assertEqual((fault.pin, fault.advice), ("C", reroute))
        self.assertIsNone(fault.input_move)
        self.assertIsNone(doubled.case_wire(fault))

        spare = hole(0, 29, 6)
        self.assertNotIn(strip(spare), map(strip, pins.values()))
        c_spare = normalized_wire(pins["C"], spare)
        ambiguous = Circuit(lesson, pins, [*indirect.wires, c_spare])
        fault = ambiguous.failed_cases["001"]
        self.assertEqual((fault.pin, fault.advice), ("C", reroute))
        self.assertEqual(ambiguous.strip_lead("C").wire, c_spare)
        self.assertIsNone(fault.input_move)
        self.assertIsNone(ambiguous.case_wire(fault))

        open_and = Circuit(lesson, pins, remaining)
        self.assertEqual(open_and.fault_hole, pins["P1"])
        self.assertIn("P1 is floating", open_and.error)
        self.assertFalse(open_and.failed_cases)

    def test_equivalent_circuits_and_bypass(self):
        """Accept electrically equivalent paths while rejecting bypassed components."""
        for i, plan in (
            (2, "+ A, K R2, R1 S2, S1 -"),
            (3, "+ A, K S2, S1 R2, R1 -"),
            (5, "+ T2, T1 M R1, R2 -"),
            (6, "+ A, K T1 R2, R1 T2 -"),
            (9, "A T1, C T2, T O1, B O2, O L"),
            (10, "B Y1, C Y2, Y X2, A X1, X L"),
            (14, "B P1, C P2 N1, A T1, N T2, P O2, T O1, O L"),
            (20, "+ V, - G, A I, B J, E Y2 P2, Q0 Y1 P1 L0, Y D0, Q1 L1 X1, P X2, X D1"),
        ):
            lesson = LESSONS[i]
            pins = pin_holes(lesson, range(len(lesson.modules)))
            if i >= 7:
                plan += ", K0 R2, R1 -, K1 U2, U1 -" if i == 20 else ", K R2, R1 -"
            trial = build(pins, plan)
            self.assertFalse(Circuit(lesson, pins, trial).error, i)
            self.assertEqual(len(trial), lesson.par)
        pins = pin_holes(LESSONS[15], range(4))
        self.assertIn(
            "bypassed", Circuit(LESSONS[15], pins, build(pins, "+ V I, - G, A L, K R1, R2 -")).error
        )
        pins = pin_holes(LESSONS[11], range(5))
        self.assertTrue(Circuit(LESSONS[11], pins, build(pins, "P N1, N P1, A P2, N L, K R1, R2 -")).error)

    def test_counter_transitions(self):
        """Verify both the displayed state and the next count for each control pattern."""
        counter = LESSONS[20]
        self.assertEqual(counter.inputs, "A B Q1 Q0")
        self.assertEqual(counter.outputs, ("L1", "L0", "D1", "D0"))
        for row, value in enumerate(counter.table):
            buttons, count = divmod(row, 4)
            new = (count + int(buttons == 0b10)) % 4
            self.assertEqual(value, f"{count:02b}{new:02b}")

    def test_live_voltmeter(self):
        """Check expected DC and AC readings and suppress readings across a short."""
        for i, offset, amplitude in (
            (5, 2.5, 0),
            (22, 1, 0),
            (23, 5 / 3, 2 / 3),
            (24, 2.5, 0),
            (25, 2.5, 0),
        ):
            with self.subTest(i=i):
                level = LESSONS[i]
                pins = pin_holes(level, range(len(level.modules)))
                circuit = Circuit(level, pins, build(pins, BUILDS[i]))
                self.assertFalse(circuit.error)
                reading = meter(circuit)
                self.assertAlmostEqual(reading[0], offset)
                self.assertAlmostEqual(reading[1], amplitude)
                self.assertIn(f"{offset + amplitude:.2f} V", readout(reading, 1))
                self.assertIn(f"{offset - amplitude:.2f} V", readout(reading, 3))
        self.assertIsNone(meter(Circuit(level, pins, [])))
        for plan, expected in (("+ M", 5), ("+ R1, R2 M", 5), ("Z M", -5), ("- M", 0)):
            circuit = Circuit(level, pins, build(pins, plan))
            self.assertTrue(circuit.error)
            self.assertEqual(meter(circuit), (expected, 0))
        self.assertIsNone(meter(Circuit(level, pins, build(pins, "+ M -"))))

    def test_interchangeable_resistors_and_digital_led(self):
        """Accept equivalent resistor assignments and verify LED state across input rows."""
        level = LESSONS[21]
        pins = pin_holes(level, range(len(level.modules)))
        for plan in ("+ A, K R2, R1 U1 T2, U2 T1 -", "+ T2 U2, T1 U1 A, K R2, R1 -"):
            circuit = Circuit(level, pins, build(pins, plan))
            self.assertFalse(circuit.error)
            self.assertSetEqual(circuit.lit, {"A"})
        level = LESSONS[22]
        pins = pin_holes(level, range(len(level.modules)))
        for mapping in ({"R": "U", "U": "R"}, {"R": "S", "S": "T", "T": "R"}):
            circuit = Circuit(level, pins, build(pins, BUILDS[22].translate(str.maketrans(mapping))))
            self.assertFalse(circuit.error)
            self.assertAlmostEqual(meter(circuit)[0], 1)
        level = LESSONS[24]
        pins = pin_holes(level, range(len(level.modules)))
        other_tap = build(pins, "+ R1 U1, R2 T1 F1, U2 S1 F2 M, T2 S2 -")
        circuit = Circuit(level, pins, other_tap)
        self.assertFalse(circuit.error)
        self.assertAlmostEqual(meter(circuit)[0], 2.5)
        level = LESSONS[8]
        pins = pin_holes(level, range(len(level.modules)))
        circuit = Circuit(level, pins, build(pins, "A P1,B P2,P R2,R1 L,K -"))
        self.assertFalse(circuit.error)
        self.assertEqual([r.lit for r in circuit.rows], [set(), set(), set(), {"L"}])

    def test_switch_short_depends_on_position(self):
        """Detect a supply short only when closing the switch completes the path."""
        level = LESSONS[3]
        pins = pin_holes(level, range(len(level.modules)))
        wires = build(pins, "+ S1,S2 -")
        self.assertFalse(Circuit(level, pins, wires, switch_open=True).short)
        self.assertIn("Short", Circuit(level, pins, wires, switch_open=False).short)

    def test_stars(self):
        """Apply a single half-star wire penalty and preserve the one-star minimum."""
        for extra in (0, 1, 10):
            self.assertEqual(
                [score(5 + extra, 5, h) for h in range(4)],
                [3 - 0.5 * bool(extra), 2 - 0.5 * bool(extra), 1, 1],
            )
