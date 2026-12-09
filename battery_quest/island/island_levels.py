"""Signal Island lessons. A module exposes labeled contacts on separate breadboard strips.
Trainer gates have internal power. MCU power and LED current limiting are explicit.
"""

from dataclasses import dataclass
from itertools import pairwise, permutations, product

from battery_quest.planner.breadboard import load_catalog

CATALOG = load_catalog()


@dataclass(frozen=True)
class Module:
    """Describe a lesson part, its contacts and optional logic operation."""

    label: str
    pins: tuple
    op: str = ""  # For a logic block, the last contact is the output.
    product: str = ""

    @property
    def is_chip(self):
        """Identify modules requiring a chip package, including non-logic devices."""
        return bool(self.op) or self.label in ("D flip-flop", "Op-amp")

    @property
    def profile(self):
        """Look up the catalog specifications linked to this lesson component."""
        return CATALOG.get(self.product)

    @property
    def led(self):
        """Recognize LEDs by the forward voltage specified in their catalog entry."""
        return bool(self.profile and self.profile.forward_v)

    @property
    def ohms(self):
        """Get the rated resistance, defaulting to zero for parts without a profile."""
        return self.profile.ohms if self.profile else 0


def part(label, pins, op=""):
    """Build a lesson module from its caption, terminal list and optional operation."""
    return Module(label, tuple(pins.split()), op)


@dataclass(frozen=True)
class Lesson:
    """Bundle a challenge's goal, available parts, expected behavior and guide text."""

    title: str
    goal: str
    dialogue: str
    hints: tuple
    modules: tuple
    networks: tuple = ()  # Alternative partitions of named terminals, for passive circuits.
    inputs: str = ""
    outputs: tuple = ()
    table: tuple = ()  # Bit strings ordered by binary input value, including state bits.

    @property
    def pins(self):
        """Enumerate both supply contacts and all component terminals for the lesson."""
        return ("+", "-") + tuple(p for m in self.modules for p in m.pins)

    @property
    def drivers(self):
        """List the supply, external input and device pins that originate signals."""
        extra = tuple(p for p in ("W", "Z", "6") if p in self.pins)
        return ("+", "-", *extra, *self.inputs.split(), *(m.pins[-1] for m in self.modules if m.op))

    @property
    def par(self):
        """Estimate the fewest jumpers required by the accepted networks or logic pins."""
        # Each tree of n isolated strips needs n-1 links. In logic levels each
        # driven tree has exactly one source, so every sink adds one link.
        if self.networks:
            return min(sum(len(group) - 1 for group in nets) for nets in self.networks)
        # Each LED/resistor pair has one undriven intermediate junction.
        return len(self.pins) - len(self.drivers) - sum(m.led for m in self.modules)


def passive(title, goal, dialogue, hint1, hint2, modules, plans, reversible=()):
    """A plan describes nets (comma-separated), never specific pairs of jumper holes."""
    networks = []
    for plan, flips in product(plans, product((False, True), repeat=len(reversible))):
        swap = {}
        for (a, b), flip in zip(reversible, flips):
            if flip:
                swap.update({a: b, b: a})
        networks.append(tuple(tuple(swap.get(p, p) for p in group.split()) for group in plan.split(",")))
    return Lesson(title, goal, dialogue, (hint1, hint2), modules, tuple(networks))


def digital(title, goal, dialogue, hint1, hint2, modules, inputs, outputs, table):
    """Assemble a logic challenge with its inputs, outputs and expected truth table."""
    return Lesson(
        title,
        goal,
        dialogue,
        (hint1, hint2),
        modules,
        (),
        inputs,
        tuple(outputs.split()),
        tuple(table.split()),
    )


def led(pins, green=False):
    """Link a red or green lesson LED to the corresponding catalog part."""
    product = "Green LED · WP7113GD" if green else "Kingbright WP7113ID"
    return Module("Green LED" if green else "Red LED", tuple(pins.split()), product=product)


def resistance(pins, ohms=330):
    """Create a two-terminal resistor with the requested catalog value in ohms."""
    return Module(f"{ohms} Ω", tuple(pins.split()), product=f"{ohms:,} Ω resistor")


diode = led("A K")
resistor = resistance("R1 R2")
switch = part("Closed switch", "S1 S2")
button = part("Button", "A")
buttons = part("Buttons", "A B")
three = part("Buttons", "A B C")
light = (led("L K"), resistor)
lights = (led("L0 K0"), resistor, led("L1 K1", True), resistance("U1 U2"))
inv = part("NOT", "N1 N", "NOT")
both = part("AND", "P1 P2 P", "AND")
either = part("OR", "O1 O2 O", "OR")
xor = part("XOR", "X1 X2 X", "XOR")
memory = part("D flip-flop", "D0 Q0")
cpu = part("MCU • mask", "V G I J E", "MASK")
r = ("R1", "R2")
s = ("S1", "S2")


def series_plans(*blocks):
    """Each block exposes two ends. A parallel group may have several leads at either end."""
    plans = []
    for chain in permutations(blocks):
        joints = [left[1] + " " + right[0] for left, right in pairwise(chain)]
        plans.append(", ".join(["+ " + chain[0][0], *joints, chain[-1][1] + " -"]))
    return tuple(plans)


series = series_plans(s, r, ("A", "K"))


def parallel_pairs():
    """Both LEDs have their own resistor, on either side of the LED."""
    for first, second in permutations(("R", "T")):
        for before1, before2 in product((False, True), repeat=2):
            high, low, joins = ["+"], ["-"], []
            for i, name, before in ((1, first, before1), (2, second, before2)):
                high.append(f"{name}1" if before else f"A{i}")
                low.append(f"K{i}" if before else f"{name}2")
                joins.append(f"{name}2 A{i}" if before else f"K{i} {name}1")
            yield ", ".join([" ".join(high), *joins, " ".join(low)])


LED_PATHS = series_plans(r, ("A", "K"))

LESSONS = (
    passive(
        "Your first circuit",
        "Pick parts, practice editing, then wire and test the dock light.",
        "An LED needs a path from plus to minus through a resistor. I'll show you one pair of holes at a time.",
        "Look for the gold rings.",
        "Try + to R1, R2 to A, then K to minus.",
        (resistor, diode),
        LED_PATHS,
        (r,),
    ),
    passive(
        "Light the pier",
        "Light the green LED with a 330 Ω resistor in series between the top rails.",
        "The pier is dark! Current enters the LED at its anode (A) and leaves at its cathode (K). A separate resistor limits current.",
        "Use both top rails. Red is positive and blue is the return path. Put the resistor anywhere in the loop.",
        "Try + to R1, R2 to A, then K to the blue minus rail. Resistors work either way around.",
        (led("A K", True), resistor),
        LED_PATHS,
        (r,),
    ),
    passive(
        "Safe passage",
        "Give the red LED 320 Ω of series resistance using both resistors.",
        "A single path carries the same current through every part. In series, resistance adds up.",
        "100 Ω plus 220 Ω gives 320 Ω. Put both in the one path through the LED.",
        "Try + to R1, R2 to S1, S2 to A, then K to minus.",
        (resistance("R1 R2", 100), resistance("S1 S2", 220), diode),
        series,
        (r, s),
    ),
    passive(
        "Drawbridge",
        "Put the switch, resistor and LED in one loop. The switch must break the loop when opened.",
        "The bridge keeper needs an off switch. A series switch can stop the current anywhere along the path.",
        "The switch is closed for testing. Wire through S1 and S2 without a bypass.",
        "Try + to S1, S2 to R1, R2 to A, then K to minus. Keep A upstream of K.",
        (switch, resistor, diode),
        series,
        (r, s),
    ),
    passive(
        "Twin buoys",
        "Light two LEDs in parallel. Give each branch its own 330 Ω resistor.",
        "Two buoys mark the reef. Each branch needs its own resistor so the LEDs can run independently.",
        "Make two paths from + to minus. Each one needs a resistor and an LED pointing from A to K.",
        "Wire + to R1 and T1. Connect R2 to A1, T2 to A2, then both K pins to minus.",
        (led("A1 K1"), resistor, led("A2 K2", True), resistance("T1 T2")),
        tuple(parallel_pairs()),
        (r, ("T1", "T2")),
    ),
    passive(
        "Half tide",
        "Build a voltage divider. Send half the supply voltage to the meter at M.",
        "Our tide gauge needs half the rail voltage. Two equal resistors in series split the voltage evenly.",
        "Put one resistor above the meter tap and one below it. The meter draws negligible current.",
        "Wire + to R1 and T2 to minus. Connect R2, T1 and M together with two jumpers.",
        (resistance("R1 R2", 1000), part("Meter", "M"), resistance("T1 T2", 1000)),
        ("+ R1, R2 T1 M, T2 -", "+ T1, T2 R1 M, R2 -"),
        (r, ("T1", "T2")),
    ),
    passive(
        "Coral fork",
        "Feed the LED through two parallel 680 Ω resistors for a combined 340 Ω.",
        "Here's a shortcut! Two identical paths in parallel halve the resistance. Keep the LED in series with the pair.",
        "Both resistors must share both ends. Keep their shared junction separate from the other rail.",
        "Join +, R1 and T1. Join R2, T2 and A. Return K to minus. Each group of three needs two wires.",
        (resistance("R1 R2", 680), resistance("T1 T2", 680), diode),
        ("+ R1 T1, R2 T2 A, K -", "+ A, K R1 T1, R2 T2 -"),
        (r, ("T1", "T2")),
    ),
    digital(
        "Night watch",
        "Light L when button A is off. Turn L off when A is on.",
        "Welcome to Logic Lagoon! A 1 means on. A NOT gate flips its input. Try the A switch and watch the live test.",
        "The amber contact is a signal source. Send it to a blue input. The gate has power. The LED needs a resistor and a return.",
        "Wire A to N1 and N to L. Return K through the resistor. Connect K to R1 and R2 to the top − rail.",
        (button, inv, *light),
        "A",
        "L",
        "1 0",
    ),
    digital(
        "Two keys",
        "Turn L on only when both A and B are on.",
        "Two keepers must agree to open the gate. AND produces a 1 only if both inputs are 1.",
        "Give P1 and P2 different button signals. Their order doesn't matter.",
        "Wire A to P1 and B to P2. Send P to L. Connect K to R1 and R2 to the top − rail.",
        (buttons, both, *light),
        "A B",
        "L",
        "0 0 0 1",
    ),
    digital(
        "Distress call",
        "Light L if any of three boats calls for help, even if several call at once.",
        "An OR gate gives 1 if at least one input is 1. Each gate has room for two boats, and we have three.",
        "Send two calls into one OR. Use the second OR to add the third call. Never join outputs directly.",
        "Wire A to O1 and B to O2. Send O and C into T1 and T2. Wire T to L, K to R1 and R2 to the top − rail.",
        (three, either, part("OR", "T1 T2 T", "OR"), *light),
        "A B C",
        "L",
        "0 1 1 1 1 1 1 1",
    ),
    digital(
        "Odd one out",
        "Light L when an odd number of the three flags is raised.",
        "XOR gives 1 when its two inputs differ. Use two XOR gates to detect one or three raised flags.",
        "Start by comparing two flags. The third one should flip that result whenever it is high.",
        "Send A and B to X1 and X2. Feed X and C into Y1 and Y2. Wire Y to L, K to R1 and R2 to the top − rail.",
        (three, xor, part("XOR", "Y1 Y2 Y", "XOR"), *light),
        "A B C",
        "L",
        "0 1 1 0 1 0 0 1",
    ),
    digital(
        "Fog warning",
        "Light L unless both buttons are on. Build a NAND from two gates.",
        "Fog ahead! First detect agreement at 11. Then invert the answer to warn every other boat.",
        "The output from one gate can drive the input of the next.",
        "Send A and B to P1 and P2. Route P to N1, then N to L. Connect K to R1 and R2 to the top − rail.",
        (buttons, both, inv, *light),
        "A B",
        "L",
        "1 1 1 0",
    ),
    digital(
        "Storm veto",
        "Light L when A or B requests a launch, unless the storm sensor C is on.",
        "The storm sensor C takes priority, even when both captains request launch.",
        "Make a request with OR. Invert C to get a safe-weather signal. Both must be true.",
        "A and B feed OR. C feeds NOT. O and N feed AND. Wire P to L, K to R1 and R2 to the top − rail.",
        (three, either, inv, both, *light),
        "A B C",
        "L",
        "0 0 1 0 1 0 1 0",
    ),
    digital(
        "Cargo count",
        "Add A and B. Light L0 for one crate or L1 for two. With no crates, both lights stay off.",
        "Count the crates in binary. One crate lights L0. Two light only L1. Each button can feed two gates.",
        "XOR finds the odd count. AND finds the carry. Branch each input to both gates.",
        "A feeds X1 and P1. B feeds X2 and P2. Wire X to L0 and P to L1. Connect K0 to R1, K1 to U1, then R2 and U2 to minus.",
        (buttons, xor, both, *lights),
        "A B",
        "L1 L0",
        "00 01 01 10",
    ),
    digital(
        "Choose a route",
        "Build a selector. L follows A when C is 0 and B when C is 1.",
        "Two radio channels share one speaker. Use C to enable one path and its inverse to enable the other.",
        "Use one AND for each channel. Combine their outputs with OR. Split C between a gate and NOT.",
        "C feeds N1. A and N feed P1/P2. B and C feed T1/T2. P and T feed O1/O2. Wire O to L, K to R1 and R2 to minus.",
        (three, inv, both, part("AND", "T1 T2 T", "AND"), either, *light),
        "A B C",
        "L",
        "0 0 0 1 1 0 1 1",
    ),
    digital(
        "Boot camp",
        "Power the microcontroller and make its output E mirror A on the beacon.",
        "Give the chip power at V and a return at G. Its program copies input I to output E. Try turning A on and off.",
        "Power V and ground G first. The button supplies its own signal. The LED needs a resistor and a path to minus.",
        "Connect + to V, minus to G, A to I and E to L. Return K to R1 and R2 to minus.",
        (button, part("MCU • copy", "V G I E", "COPY"), *light),
        "A",
        "L",
        "0 1",
    ),
    digital(
        "Harbor master",
        "Use MCU firmware E = I AND NOT J. Light L for A on and B off only.",
        "Try both buttons together. The launch request goes to I. A stop signal at J always turns the light off.",
        "Power V and G. Input I is the request. A high J blocks it.",
        "Connect + to V, minus to G, A to I, B to J and E to L. Return K to R1 and R2 to minus.",
        (buttons, cpu, *light),
        "A B",
        "L",
        "0 0 1 0",
    ),
    digital(
        "Radio relay",
        "Use the MCU and a gate. L = (A AND NOT B) OR C. The MCU computes E = I AND NOT J.",
        "Turn B on to close the harbor. Now try C. The rescue signal should light the beacon even with the chip's output off.",
        "Power the MCU and give it the launch and veto signals. Put the emergency override after the MCU.",
        "Wire + to V and minus to G. A to I, B to J. Feed E and C into OR, then O to L, K to R1 and R2 to minus.",
        (three, cpu, either, *light),
        "A B C",
        "L",
        "0 1 0 1 1 1 0 1",
    ),
    digital(
        "Keep a bit",
        "Store the opposite of A on each clock tick. L must show the current stored bit Q0.",
        "D0 is the next bit. Q0 is the bit we hold. Change A, then press Tick to copy D0 into Q0. Watch the light.",
        "Invert A before the memory. Read the light from Q0, not from the changing input.",
        "Wire A to N1, N to D0 and Q0 to L. Return K to R1 and R2 to minus. Try Tick with A off.",
        (button, inv, memory, *light),
        "A Q0",
        "L D0",
        "01 11 00 10",
    ),
    digital(
        "Blink buoy",
        "L shows Q0. On Tick, flip Q0 if A is 1. Otherwise hold the current state.",
        "Send the stored bit back through XOR. A at 1 flips the bit on the next tick. A at 0 keeps it in place.",
        "Split Q0 between the light and one XOR input. The other input is the enable button.",
        "Q0 to L and X1, A to X2, then X to D0. Wire K to R1 and R2 to minus. Tick with A on to flip the bit.",
        (button, xor, memory, *light),
        "A Q0",
        "L D0",
        "00 11 01 10",
    ),
    digital(
        "Lighthouse FSM",
        "Count 0, 1, 2, 3, then 0 on Tick when A is on and B is off. Otherwise hold. Show Q1 on L1 and Q0 on L0.",
        "Count with me! Q0 is worth one and Q1 is worth two. The chip gives the go signal E when I is on and J is off.",
        "Power the chip. E tells us to count. Flip Q0 whenever E is high. Flip Q1 only when E and Q0 are both high.",
        "Power the chip. Wire + to V and − to G. Connect A to I and B to J. E goes high when only A is on.\n"
        "Use XOR X for the ones bit. Wire E to X1 and Q0 to X2. Connect X to D0 so each count flips Q0.\n"
        "For the carry, also wire E to P1 and Q0 to P2. Connect Q1 to Y1, P to Y2 and Y to D1. Q1 flips on Tick if P is high.\n"
        "Light the beacons. Wire Q0 to L0, K0 to R1 and R2 to −. Then wire Q1 to L1, K1 to U1 and U2 to −.",
        (
            buttons,
            cpu,
            both,
            *lights,
            memory,
            xor,
            part("XOR", "Y1 Y2 Y", "XOR"),
            part("D flip-flop", "D1 Q1"),
        ),
        "A B Q1 Q0",
        "L1 L0 D1 D0",
        "0000 0101 1010 1111 0000 0101 1010 1111 0001 0110 1011 1100 0000 0101 1010 1111",
    ),
)
