"""Optional schematic-reading challenges on the pier. Values describe ideal sources."""

from collections import Counter
from dataclasses import dataclass
from itertools import permutations

from battery_quest.common.wiring import hole, normalized_wire, valid_hole
from battery_quest.island.cove_levels import LEVELS as COVE_LEVELS
from battery_quest.island.island_circuit import pin_holes
from battery_quest.island.island_levels import LESSONS, diode, part, passive, resistance, series_plans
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
        "I’d give the current two ways through the reef. The branches meet again, so I can put the LED anywhere "
        "along the shared part of the route.",
        "I’d start with 100 Ω, split through the other two resistors, then rejoin at the LED.",
        "Wire + to R1. Connect R2 to T1 and U1. Connect T2 and U2 to A, then K to −.",
        (*bank(100, 470, 1000), diode),
        *series_plans(("R1", "R2"), ("T1 U1", "T2 U2"), ("A", "K")),
    ),
    lab(
        "Tide sensor",
        "Make M read 1 V. Use two 1 kΩ resistors in series from +5 V to M and two in parallel from M to ground.",
        "I read the voltage at the tap, M. I can double resistance with two equal parts in series or halve it "
        "with two in parallel.",
        "I’m looking for 2 kΩ from + to M and 500 Ω from M back to ground.",
        "Wire + to R1 and R2 to T1. Connect T2 to M, U1 and S1. Wire U2 and S2 to −.",
        (*bank(1000, 1000, 1000, 1000), METER),
        "+ R1, R2 T1, T2 U1 S1 M, U2 S2 -",
    ),
    lab(
        "Radio mixer",
        "Mix a steady 5 V and a wave at M through equal resistors. Add a third path to ground.",
        "I’ve got one steady signal and one that rises and falls. With three equal resistors, I’ll read the "
        "average of those two voltages and ground at M.",
        "I’d give +, W and ground a resistor each. Bring the other three ends together at M.",
        "Wire + to R1, W to T1 and − to U1. Connect R2, T2 and U2 to M.",
        (WAVE, *bank(10000, 10000, 10000), METER),
        "+ R1, W T1, - U1, R2 T2 U2 M",
    ),
    lab(
        "Balance bridge",
        "Build two dividers, 1 kΩ over 1 kΩ and 10 kΩ over 10 kΩ. Bridge the taps with 330 Ω and meter either tap.",
        "I picture two tanks filled to the same height. Their connecting tube has no flow. I’m looking for the "
        "same balance at these two taps.",
        "I want 2.5 V at each midpoint. Join the taps through the 330 Ω resistor.",
        "Wire + to R1 and U1. Wire R2 to T1 and U2 to S1. Connect T2 and S2 to −.\n"
        "Bridge the two sides with R2 to F1 and U2 to F2. Connect M to R2.",
        (*bank(1000, 1000, 10000, 10000, 330), METER),
        "+ R1 U1, R2 T1 F1 M, U2 S1 F2, T2 S2 -",
        "+ R1 U1, R2 T1 F1, U2 S1 F2 M, T2 S2 -",
    ),
    lab(
        "Echo station",
        "Power the eight-pin amplifier. Make its output follow a half-voltage input and drive a 10 kΩ load.",
        "I’ll use the amplifier as a follower. Feed its output back to the minus input, and I can make the "
        "output copy the voltage at the plus input.",
        "I’d check my supply first. Pin 4 takes −5 V from Z, the blue rail is 0 V, and pins 1, 5 and 8 stay free.",
        "Wire + to 7 and R1. Wire Z to 4. Connect R2 to T1 and pin 3. Wire T2 to −.\n"
        "Wire pin 6 back to pin 2 so the output follows the input. Connect 6 to U1 and M, then U2 to −.",
        (AMP, NEGATIVE, *bank(1000, 1000, 10000), METER),
        "+ 7 R1, Z 4, R2 T1 3, 6 2 U1 M, T2 U2 -, 1, 5, 8",
    ),
)
ALL_LEVELS = LESSONS + LABS + LAGOON_LEVELS + COVE_LEVELS


@dataclass(frozen=True)
class Repair:
    """Define a faulty starter layout and the symptom the player investigates."""

    symptom: str
    slots: tuple
    jumpers: str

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


# These are damaged starts, never used as answer keys. The same network checker
# and scoring rules apply when players build from scratch or replace every wire.
REPAIRS = (
    Repair(
        "The crew saw light with only one branch working. Trace both ways through the fork.",
        (0, 2, 8, 4),
        "+ R1, R2 T1, T2 U2, T2 A, K -",
    ),
    Repair(
        "The crew saw 1.67 V instead of 1 V. Check whether a wire lets current skip a resistor.",
        (0, 2, 4, 10, 8),
        "+ R1, R2 T1, T2 U1, T2 M, U2 S2, S2 -, S1 S2",
    ),
    Repair(
        "The scope went flat. Check where each resistor gets its signal and find the missing return.",
        (10, 0, 9, 4, 2),
        "+ R1, + T1, R2 T2, T2 U2, U2 M",
    ),
    Repair(
        "The meter looked right, but a wire took the place of a part. Find the shortcut and fit the missing part.",
        (1, 4, 7, 10, None, 9),
        "+ R1, + U1, R2 T1, U2 S1, T2 -, S2 -, R2 M, R2 U2",
    ),
    Repair(
        "The crew mixed up the supply and input connections. Trace the feedback path and the load's return, too.",
        (2, 7, 0, 6, 4, 10),
        "+ 7, + R1, - 4, R2 T1, R2 2, 6 3, 6 M, 6 U1, - T2",
    ),
)
