"""Signal Island lessons. A module exposes labeled contacts on separate breadboard strips.
Digital trainer modules have internal power and protected LEDs. MCU power is explicit.
"""

from dataclasses import dataclass
from itertools import permutations, product


@dataclass(frozen=True)
class Module:
    label: str
    pins: tuple
    op: str = ""  # For a logic block, the last contact is the output.


def part(label, pins, op=""):
    return Module(label, tuple(pins.split()), op)


@dataclass(frozen=True)
class Lesson:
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
        return ("+", "-") + tuple(p for m in self.modules for p in m.pins)

    @property
    def drivers(self):
        return ("+", "-", *self.inputs.split(), *(m.pins[-1] for m in self.modules if m.op))

    @property
    def par(self):
        # Each tree of n isolated strips needs n-1 links. In logic levels each
        # driven tree has exactly one source, so every sink adds one link.
        if self.networks:
            return min(sum(len(group) - 1 for group in nets) for nets in self.networks)
        return len(self.pins) - len(self.drivers)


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


lamp = part("LED + resistor", "A K")
diode = part("Red LED", "A K")
resistor = part("330 ohm", "R1 R2")
switch = part("Closed switch", "S1 S2")
button = part("Button", "A")
buttons = part("Buttons", "A B")
three = part("Buttons", "A B C")
light = part("Beacon", "L")
lights = part("Beacons", "L0 L1")
inv = part("NOT", "N1 N", "NOT")
both = part("AND", "P1 P2 P", "AND")
either = part("OR", "O1 O2 O", "OR")
xor = part("XOR", "X1 X2 X", "XOR")
memory = part("D flip-flop", "D0 Q0")
cpu = part("MCU • mask", "V G I J E", "MASK")
r = ("R1", "R2")
s = ("S1", "S2")

# Switch and resistor are unpolarized. Both can go on either side of a series LED.
series = tuple(
    ", ".join(["+ " + a[0], a[1] + " " + b[0], b[1] + " " + c[0], c[1] + " -"])
    for a, b, c in permutations((s, r, ("A", "K")))
)

LESSONS = (
    passive(
        "First jumper",
        "Connect the top red + rail to the dock lamp at L.",
        "I'm Finn! A storm knocked out our lighthouse. Let's start at the dock. Click a glowing red rail hole.",
        "Click a hole along the top red line. That whole rail carries power.",
        "Click L or another hole on its highlighted strip. Then press Check circuit.",
        (part("Dock lamp", "L"),),
        ("+ L",),
    ),
    passive(
        "Light the pier",
        "Light the protected LED. Connect both of its legs to the top rails.",
        "The pier is dark! Current enters an LED at its anode (A) and leaves at its cathode (K). A resistor is built in.",
        "Use both top rails. Red is positive and blue is the return path.",
        "Connect + to A, then K to the blue minus rail. The gap separates the two halves.",
        (lamp,),
        ("+ A, K -",),
    ),
    passive(
        "Safe passage",
        "Light the bare red LED with the 330 ohm resistor in series.",
        "This lamp needs protection. Put a resistor in the only path through the LED to limit current.",
        "Both parts must carry the same current. Either resistor end can go first.",
        "Try + to R1, R2 to A, then K to minus. You can also put the resistor after the LED.",
        (resistor, diode),
        ("+ R1, R2 A, K -", "+ A, K R1, R2 -"),
        (r,),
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
        "Light both protected LEDs in parallel. Each must get the full rail voltage.",
        "Two buoys mark the reef. If one fails, the other should stay bright. Give each its own path.",
        "Both anodes share one net. Both cathodes share a different net. A net is a set of connected strips.",
        "Join + to A1 and A2, then minus to K1 and K2. You can branch from a strip or from a rail.",
        (part("West LED + R", "A1 K1"), part("East LED + R", "A2 K2")),
        ("+ A1 A2, - K1 K2",),
    ),
    passive(
        "Half tide",
        "Build a voltage divider. Send half the supply voltage to the meter at M.",
        "Our tide gauge needs half the rail voltage. Two equal resistors in series split the voltage evenly.",
        "Put one resistor above the meter tap and one below it. The meter draws negligible current.",
        "Wire + to R1 and T2 to minus. Connect R2, T1 and M together with two jumpers.",
        (part("1k ohm", "R1 R2"), part("Meter", "M"), part("1k ohm", "T1 T2")),
        ("+ R1, R2 T1 M, T2 -", "+ T1, T2 R1 M, R2 -"),
        (r, ("T1", "T2")),
    ),
    passive(
        "Coral fork",
        "Feed the LED through two parallel 660 ohm resistors for a combined 330 ohms.",
        "We're out of 330s! Two identical paths in parallel halve the resistance. Keep the LED in series with the pair.",
        "Both resistors must share both ends. Keep their shared junction separate from the other rail.",
        "Join +, R1 and T1. Join R2, T2 and A. Return K to minus. Each group of three needs two wires.",
        (part("660 ohm", "R1 R2"), part("660 ohm", "T1 T2"), diode),
        ("+ R1 T1, R2 T2 A, K -", "+ A, K R1 T1, R2 T2 -"),
        (r, ("T1", "T2")),
    ),
    digital(
        "Night watch",
        "Light L when button A is off. Turn L off when A is on.",
        "Welcome to Logic Lagoon! A 1 means on. A NOT gate flips its input. Try the A switch and watch the live test.",
        "The amber contact is a signal source. Send it to a blue input. Gates and beacons have built-in power.",
        "Connect A to N1. The inverted output N goes to L.",
        (button, inv, light),
        "A",
        "L",
        "1 0",
    ),
    digital(
        "Two keys",
        "Turn L on only when both A and B are on.",
        "Two keepers must agree to open the gate. AND produces a 1 only if both inputs are 1.",
        "Give P1 and P2 different button signals. Their order doesn't matter.",
        "Connect A to P1 and B to P2. Send P to L. Test all four button settings.",
        (buttons, both, light),
        "A B",
        "L",
        "0 0 0 1",
    ),
    digital(
        "Distress call",
        "Light L if any of three boats calls for help, even if several call at once.",
        "An OR gate gives 1 if at least one input is 1. Each gate has room for two boats, and we have three.",
        "Send two calls into one OR. Use the second OR to add the third call. Never join outputs directly.",
        "A and B feed O1 and O2. Route O and C into T1 and T2. Send T to L.",
        (three, either, part("OR", "T1 T2 T", "OR"), light),
        "A B C",
        "L",
        "0 1 1 1 1 1 1 1",
    ),
    digital(
        "Odd one out",
        "Light L when an odd number of the three flags is raised.",
        "XOR gives 1 when its two inputs differ. Use two XOR gates to detect one or three raised flags.",
        "Start by comparing two flags. The third one should flip that result whenever it is high.",
        "Send A and B to X1 and X2. Feed X and C into Y1 and Y2. Use Y to light L.",
        (three, xor, part("XOR", "Y1 Y2 Y", "XOR"), light),
        "A B C",
        "L",
        "0 1 1 0 1 0 0 1",
    ),
    digital(
        "Fog warning",
        "Light L unless both buttons are on. Build a NAND from two gates.",
        "Fog ahead! First detect agreement at 11. Then invert the answer to warn every other boat.",
        "The output from one gate can drive the input of the next.",
        "Send A and B to P1 and P2. Route P to N1, then N to L.",
        (buttons, both, inv, light),
        "A B",
        "L",
        "1 1 1 0",
    ),
    digital(
        "Storm veto",
        "A or B requests launch. C must block every launch. L means launch.",
        "The storm sensor C takes priority, even when both captains request launch.",
        "Make a request with OR. Invert C to get a safe-weather signal. Both must be true.",
        "A and B feed OR. C feeds NOT. O and N feed AND. Send P to L.",
        (three, either, inv, both, light),
        "A B C",
        "L",
        "0 0 1 0 1 0 1 0",
    ),
    digital(
        "Cargo count",
        "Build a half adder. L0 is the sum bit and L1 is the carry bit for A + B.",
        "Count the crates in binary. One crate lights L0. Two light only L1. Each button can feed two gates.",
        "XOR finds the odd count. AND finds the carry. Branch each input to both gates.",
        "A feeds X1 and P1. B feeds X2 and P2. Send X to L0 and P to L1.",
        (buttons, xor, both, lights),
        "A B",
        "L0 L1",
        "00 10 10 01",
    ),
    digital(
        "Choose a route",
        "Build a selector. L follows A when C is 0 and B when C is 1.",
        "Two radio channels share one speaker. Use C to enable one path and its inverse to enable the other.",
        "Use one AND for each channel. Combine their outputs with OR. Split C between a gate and NOT.",
        "C to N1. A and N feed P1/P2. B and C feed T1/T2. P and T feed O1/O2. O lights L.",
        (three, inv, both, part("AND", "T1 T2 T", "AND"), either, light),
        "A B C",
        "L",
        "0 0 0 1 1 0 1 1",
    ),
    digital(
        "Boot camp",
        "Power the microcontroller and make its output E mirror A on the beacon.",
        "At Chip Cove our MCU runs a tiny program. V needs + and G needs minus. The program copies input I to E.",
        "A chip needs power and a return before its pins work. The other modules already have power.",
        "Connect + to V, minus to G, A to I and E to L.",
        (button, part("MCU • copy", "V G I E", "COPY"), light),
        "A",
        "L",
        "0 1",
    ),
    digital(
        "Harbor master",
        "Use MCU firmware E = I AND NOT J. Light L for A on and B off only.",
        "Our captain wants a launch signal and a veto. Firmware gives the two input pins different jobs.",
        "Power V and G. Input I is the request. A high J blocks it.",
        "Connect + to V, minus to G, A to I, B to J and E to L.",
        (buttons, cpu, light),
        "A B",
        "L",
        "0 0 1 0",
    ),
    digital(
        "Radio relay",
        "Use the MCU and a gate. L = (A AND NOT B) OR C. The MCU computes E = I AND NOT J.",
        "The rescue radio C must still work if the harbor is closed. Combine it with the programmed output.",
        "Power the MCU and give it the launch and veto signals. Put the emergency override after the MCU.",
        "Wire + to V and minus to G. A to I, B to J. Feed E and C into OR, then O to L.",
        (three, cpu, either, light),
        "A B C",
        "L",
        "0 1 0 1 1 1 0 1",
    ),
    digital(
        "Keep a bit",
        "Store the opposite of A on each clock tick. L must show the current stored bit Q0.",
        "A D flip-flop remembers. Tick copies D0 into Q0. Change A between ticks and watch the beacon hold its value.",
        "Invert A before the memory. Read the light from Q0, not from the changing input.",
        "Wire A to N1, N to D0 and Q0 to L. Try Tick. The checker tests both possible stored bits.",
        (button, inv, memory, light),
        "A Q0",
        "L D0",
        "01 11 00 10",
    ),
    digital(
        "Blink buoy",
        "L shows Q0. On Tick, flip Q0 if A is 1. Otherwise hold the current state.",
        "Feed memory back into logic. XOR with 0 leaves a bit alone. XOR with 1 flips it.",
        "Split Q0 between the light and one XOR input. The other input is the enable button.",
        "Q0 to L and X1, A to X2, then X to D0. Tick with A on to see the buoy blink.",
        (button, xor, memory, light),
        "A Q0",
        "L D0",
        "00 11 01 10",
    ),
    digital(
        "Lighthouse FSM",
        "Count 0, 1, 2, 3, then 0 on Tick when A is on and B is off. Otherwise hold. Show Q0 on L0 and Q1 on L1.",
        "The last beacon! Our finite state machine stores two bits. Q0 is the low bit. The MCU computes enable E = I AND NOT J.",
        "Power V and G. Use A and B for I and J. Toggle Q0 with E. Toggle Q1 only when E and Q0 are both high.",
        "Q0 and Q1 feed L0 and L1. XOR E with Q0 for D0. AND E with Q0, then XOR that result with Q1 for D1.",
        (
            buttons,
            cpu,
            both,
            lights,
            memory,
            xor,
            part("XOR", "Y1 Y2 Y", "XOR"),
            part("D flip-flop", "D1 Q1"),
        ),
        "A B Q0 Q1",
        "L0 L1 D0 D1",
        "0000 0101 1010 1111 0000 0101 1010 1111 0010 0111 1001 1100 0000 0101 1010 1111",
    ),
)
