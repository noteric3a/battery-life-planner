"""Optional schematic-reading challenges on the pier. Values describe ideal sources."""

from collections import Counter
from dataclasses import dataclass, replace
from itertools import permutations

from battery_quest.common.wiring import hole, normalized_wire, valid_hole
from battery_quest.island.aurora_levels import LEVELS as AURORA_LEVELS
from battery_quest.island.cove_levels import LEVELS as COVE_LEVELS
from battery_quest.island.fixtures import dress
from battery_quest.island.island_circuit import pin_holes
from battery_quest.island.island_levels import LESSONS, diode, part, passive, resistance, series_plans
from battery_quest.island.island_route import difficulty
from battery_quest.island.lagoon_levels import LEVELS as LAGOON_LEVELS

FIRST_LAB = len(LESSONS)
METER = part("Meter", "M")
WAVE = part("Wave source", "W")
NEGATIVE = part("−5 V supply", "Z")
AMP = part("Op-amp", "1 2 3 4 5 6 7 8")


def bank(*values):
    """Assign a unique pair of terminal names to each resistor in the set."""
    return tuple(resistance(k + "1 " + k + "2", v) for k, v in zip("RTUSF", values))


def lab(name, goal, intro, hint, solution, parts, *routes):
    """Assemble an instrument lesson with its accepted networks and interchangeable parts."""
    # Swapping two identical resistors leaves the physical circuit unchanged.
    families = {}
    for m in parts:
        if m.ohms:
            families.setdefault(m.ohms, []).append(m.pins)
    plans = {tuple(tuple(net.split()) for net in plan.split(",")) for plan in routes}
    for family in families.values():
        if len(family) < 2:
            continue
        originals = sum(family, ())
        swaps = [dict(zip(originals, sum(order, ()))) for order in permutations(family)]
        plans = {
            tuple(tuple(swap.get(pin, pin) for pin in net) for net in nets)
            for nets in plans
            for swap in swaps
        }
    alternatives = [", ".join(" ".join(net) for net in nets) for nets in sorted(plans)]
    return passive(
        name, goal, intro, hint, solution, parts, alternatives, [m.pins for m in parts if m.ohms]
    )


LABS = (
    lab(
        "Reef lights",
        "Light the LED through 100 Ω in series with a parallel pair of 470 Ω and 1 kΩ.",
        "We’ll split our run at the reef and bring it together on the far side. I can put the LED anywhere both "
        "routes share the same line.",
        "I’d start our run through 100 Ω, fork through the other two parts, and bring the branches home at the LED.",
        "Wire + to R1. Connect R2 to T1 and U1. Connect T2 and U2 to A, then K to −.",
        (*bank(100, 470, 1000), diode),
        *series_plans(("R1", "R2"), ("T1 U1", "T2 U2"), ("A", "K")),
    ),
    lab(
        "Tide sensor",
        "Make M read 1 V. Use two 1 kΩ resistors in series from +5 V to M and two in parallel from M to ground.",
        "I’ll tap M for our tide reading. With two equal parts I get twice the resistance in a row and half "
        "along two parallel routes.",
        "I need 2 kΩ out from + to M, then 500 Ω from M back to ground.",
        "Wire + to R1 and R2 to T1. Connect T2 to M, U1 and S1. Wire U2 and S2 to −.",
        (*bank(1000, 1000, 1000, 1000), METER),
        "+ R1, R2 T1, T2 U1 S1 M, U2 S2 -",
    ),
    lab(
        "Radio mixer",
        "Mix a steady 5 V and a wave at M through equal resistors. Add a third path to ground.",
        "I’ve a steady signal on one line and a wave on the other. With equal resistors and a third line to "
        "ground, I read the average at M.",
        "Run +, W and ground through a resistor each. I’ll take my reading where the three free ends meet at M.",
        "Wire + to R1, W to T1 and − to U1. Connect R2, T2 and U2 to M.",
        (WAVE, *bank(10000, 10000, 10000), METER),
        "+ R1, W T1, - U1, R2 T2 U2 M",
    ),
    lab(
        "Balance bridge",
        "Build two dividers, 1 kΩ over 1 kΩ and 10 kΩ over 10 kΩ. Bridge the taps with 330 Ω and meter either tap.",
        "Picture my two tanks at the same height, crew. Their joining tube has no flow. I’m aiming for the same "
        "level on both taps.",
        "Both my midpoints should read 2.5 V. Run the 330 Ω resistor from one tap to the other.",
        "Wire + to R1 and U1. Wire R2 to T1 and U2 to S1. Connect T2 and S2 to −.\n"
        "Bridge the two sides with R2 to F1 and U2 to F2. Connect M to R2.",
        (*bank(1000, 1000, 10000, 10000, 330), METER),
        "+ R1 U1, R2 T1 F1 M, U2 S1 F2, T2 S2 -",
        "+ R1 U1, R2 T1 F1, U2 S1 F2 M, T2 S2 -",
    ),
    lab(
        "Echo station",
        "Power the eight-pin amplifier. Make its output follow a half-voltage input and drive a 10 kΩ load.",
        "I need the output to follow my half-voltage signal. Run a line back from output to the minus input and "
        "we can copy what’s on plus.",
        "Check our feeds first. I take −5 V from Z to pin 4 and 0 V from blue. Leave pins 1, 5 and 8 clear.",
        "Wire + to 7 and R1. Wire Z to 4. Connect R2 to T1 and pin 3. Wire T2 to −.\n"
        "Wire pin 6 back to pin 2 so the output follows the input. Connect 6 to U1 and M, then U2 to −.",
        (AMP, NEGATIVE, *bank(1000, 1000, 10000), METER),
        "+ 7 R1, Z 4, R2 T1 3, 6 2 U1 M, T2 U2 -, 1, 5, 8",
    ),
)
ALL_LEVELS = tuple(
    dress(i, replace(level, open_gates=True) if level.inputs and difficulty(i) else level)
    for i, level in enumerate(LESSONS + LABS + LAGOON_LEVELS + COVE_LEVELS + AURORA_LEVELS)
)


@dataclass(frozen=True)
class Repair:
    """Define a faulty starter layout and the symptom the player investigates."""

    symptom: str
    slots: tuple
    jumpers: str

    def guidance(self, circuit, slots):
        """Use the crew's original report until the first edit, then diagnose the live board."""
        if not circuit.error and not circuit.bare_leds:
            return "The wiring works. Choose Check circuit to finish."
        if tuple(slots) == self.slots and set(circuit.wires) == self.wires(circuit.lesson).keys():
            return self.symptom
        if circuit.bare_leds:
            return "The lamp needs a resistor in series. Choose Check circuit to find the unprotected path."
        if circuit.fault_wire:
            return "Choose Check circuit to mark the wire. " + circuit.error
        if circuit.fault_hole:
            return circuit.error + " Choose Check circuit to locate the pin."
        return circuit.error

    def wires(self, lesson):
        """Use exposed holes so each lead can be traced and removed independently."""
        pins = pin_holes(lesson, self.slots)
        used = Counter()

        def contact(pin, other):
            """Choose a jumper socket on the pin's strip while spacing repeated connections."""
            _, page, col, row = pins[pin]
            if row < 0:
                near = pins[other][2]
                for column in sorted(range(30), key=lambda x: abs(x - near)):
                    end = hole(page, column, row)
                    if valid_hole(end) and not used[end]:
                        used[end] += 1
                        return end
            used[pin] += 1
            return hole(page, col, row + (-1 if row < 5 else 1) * used[pin])

        result = {}
        for pair in self.jumpers.split(","):
            a, b = pair.split()
            result[normalized_wire(contact(a, b), contact(b, a))] = "Auto"
        return result


# Keep both lamps at the right so the broken control lead is easy to trace.
MOORING_REPAIR = Repair(
    "I’d try both rope buttons. I see the warning work, and the green lamp stays dark.",
    ((0, 3, 3), (0, 10, 3), (0, 18, 3), (0, 24, 3), (0, 15, 6), 10, 11),
    "+ PWR, + P+, - P-, + N+, - N-, A P1, B P2, P L, K R1, R2 -, N L1, K1 U1, U2 -",
)


# These are damaged starts, never used as answer keys. The same network checker
# and scoring rules apply when players build from scratch or replace every wire.
REPAIRS = (
    Repair(
        "The crew saw light with only one branch working. Trace both ways through the fork.",
        (0, 2, 8, 4),
        "+ R1, R2 T1, T2 U2, T2 A, K -",
    ),
    Repair(
        "The crew saw 1.67 V instead of 1 V. Open Lab drawing and choose Try fault to see why one branch is idle.",
        (0, 2, 4, 10, 8),
        "+ R1, R2 T1, T2 U1, T2 M, U2 S2, S2 -, S1 S2",
    ),
    Repair(
        "The scope went flat. Open Lab drawing and choose Flat signal. Check each source and the return to ground.",
        (10, 0, 9, 4, 2),
        "+ R1, + T1, R2 T2, T2 U2, U2 M",
    ),
    Repair(
        "M reads 2.50 V, but a wire joins the taps. Place the 330 Ω resistor, then choose Check circuit.",
        (1, 4, 7, 10, None, 9),
        "+ R1, + U1, R2 T1, U2 S1, T2 -, S2 -, R2 M, R2 U2",
    ),
    Repair(
        "The crew mixed up the supply and input connections. Trace the feedback path and the load's return, too.",
        (2, 7, 0, 6, 4, 10),
        "+ 7, + R1, - 4, R2 T1, R2 2, 6 3, 6 M, 6 U1, - T2",
    ),
)
