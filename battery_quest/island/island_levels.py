"""Signal Island lessons with explicit power connections and labeled breadboard contacts.
"""

from dataclasses import dataclass, replace
from itertools import pairwise, permutations, product

from battery_quest.common.logic import OPERATIONS
from battery_quest.planner.breadboard import load_catalog

CATALOG = load_catalog()
BOOT_CAMP = 15


@dataclass(frozen=True)
class Module:
    """Describe a lesson part, its contacts and optional logic operation."""

    label: str
    pins: tuple
    op: str = ""  # For a logic block, the last contact is the output.
    product: str = ""
    power: str = ""
    ground: str = ""
    fixture: str = ""
    optional: bool = False
    enable: str = ""  # Active low. The NOT trainer has an internal ground reference.

    @property
    def is_button(self):
        """Identify button banks independently of the number of gate control pads."""
        return bool(self.power and not self.op)

    @property
    def supply(self):
        """Default wiring, including a low enable for an always-on inverter."""
        return tuple((pin, rail) for pin, rail in ((self.power, "+"), (self.ground or self.enable, "-")) if pin)

    @property
    def terminals(self):
        """Include added supply pads alongside the original signal pins."""
        return (*self.pins, *(pin for pin, _ in self.supply))

    @property
    def is_controller(self):
        """Select the controller board for either built-in program."""
        return self.op in ("COPY", "MASK")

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
    terminals = tuple(pins.split())
    if op and op not in ("COPY", "MASK"):
        out = terminals[-1]
        if op == "NOT":
            # Reuse the original fourth socket and ID so saved jumpers still work.
            return Module(label, terminals, op, power=out + "+", enable=out + "-")
        return Module(label, terminals, op, power=out + "+", ground=out + "-")
    return Module(label, terminals, op)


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
    open_gates: bool = False
    optimum: int = 0
    programmable: bool = False
    requirements: tuple = ()
    guided_input: str = ""  # A fixed-gate lesson can offer a verified Move for this input.

    def required(self, module):
        """Keep a challenge's input, output and controller parts mandatory."""
        return not (module.optional or (self.open_gates and module.op in OPERATIONS))

    @property
    def pins(self):
        """Enumerate both supply contacts and all component terminals for the lesson."""
        return ("+", "-") + tuple(p for m in self.modules for p in m.terminals)

    @property
    def drivers(self):
        """List the supply, external input and device pins that originate signals."""
        extra = tuple(p for p in ("W", "Z", "6") if p in self.pins)
        return ("+", "-", *extra, *self.inputs.split(), *(m.pins[-1] for m in self.modules if m.op))

    @property
    def par(self):
        """Estimate the fewest jumpers required by the accepted networks or logic pins."""
        if self.optimum:
            return self.optimum
        # Each tree of n isolated strips needs n-1 links. In logic levels each
        # driven tree has exactly one source, so every sink adds one link.
        if self.networks:
            return min(sum(len(group) - 1 for group in nets) for nets in self.networks)
        # Each LED/resistor pair has one undriven intermediate junction.
        spare_pins = sum(len(m.terminals) for m in self.modules if m.optional)
        return len(self.pins) - spare_pins - len(self.drivers) - sum(m.led for m in self.modules)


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


def digital(
    title, goal, dialogue, hint1, hint2, modules, inputs, outputs, table, *,
    programmable=False, requirements=(), guided_input="",
):
    """Assemble a logic challenge with its inputs, outputs and expected truth table."""
    button_pins = ", ".join(m.power for m in modules if m.is_button)
    inverters = [m for m in modules if m.enable]
    if inverters:
        # Use the round contact names, even when another chip has a pin called P+.
        power = ", ".join(m.power for m in modules if m.power)
        low = ", ".join(m.ground or m.enable for m in modules if m.ground or m.enable)
        if len(inverters) == 1:
            gate = inverters[0]
            role = f"On NOT, {gate.power} is power (P+) and {gate.enable} is enable (EN)."
        else:
            role = "Both NOT gates use + for power (P+) and − for enable (EN)."
        hint2 = f"Wire {power} to red +. Wire {low} to blue −. {role}\n{hint2}"
    elif any(m.ground for m in modules):
        feed = f"Connect {button_pins} and each gate + to red." if button_pins else "Connect each gate + to red."
        hint2 = f"{feed} Connect each gate − to blue.\n{hint2}"
    elif button_pins:
        hint2 = f"Connect {button_pins} to the top + rail.\n" + hint2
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
        programmable=programmable,
        requirements=requirements,
        guided_input=guided_input,
    )


def led(pins, green=False, *, fixture=""):
    """Link a red or green lesson LED to the corresponding catalog part."""
    product = "Green LED · WP7113GD" if green else "Kingbright WP7113ID"
    return Module("Green LED" if green else "Red LED", tuple(pins.split()), product=product, fixture=fixture)


def extra_gate(kind, index):
    """Use the same pin names in the picker, installed chip and restored draft."""
    if not isinstance(kind, str) or kind not in OPERATIONS:
        raise ValueError("Unknown logic gate.")
    name = f"G{index}"
    inputs = f"{name}a" if kind == "NOT" else f"{name}a {name}b"
    return part(kind, f"{inputs} {name}", kind)


def with_gates(lesson, kinds):
    """Append user-selected gates with stable contacts and preserve the reference wire budget."""
    if not kinds:
        return lesson
    if not lesson.open_gates:
        raise ValueError("This lesson has a fixed parts library.")
    modules = tuple(extra_gate(kind, i) for i, kind in enumerate(kinds, 1))
    return replace(lesson, modules=(*lesson.modules, *modules), optimum=lesson.par)


def resistance(pins, ohms=330, *, optional=False):
    """Create a two-terminal resistor with the requested catalog value in ohms."""
    return Module(f"{ohms} Ω", tuple(pins.split()), product=f"{ohms:,} Ω resistor", optional=optional)


diode = led("A K")
resistor = resistance("R1 R2")
switch = part("Closed switch", "S1 S2")
button = Module("Button", ("A",), power="PWR")
buttons = Module("Buttons", ("A", "B"), power="PWR")
three = Module("Buttons", ("A", "B", "C"), power="PWR")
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
        "Close the loop. Light the lantern.",
        "Out from red, round the resistor and lamp, home to blue. That’s the loop I’m taking you round.",
        "I’ve marked our next two holes in gold. Click one, click the other, and we’ve run the line.",
        "Wire + to R1, R2 to A, then K to −.",
        (resistor, diode),
        LED_PATHS,
        (r,),
    ),
    passive(
        "Light the pier",
        "Light the green LED with a 330 Ω resistor in series between the top rails.",
        "Look for the two legs on my green lamp. Current goes in at A (+) and out at K (−). "
        "How could we protect it from too much current?",
        "Trace one loop from red to blue. It needs both the lamp and resistor, in either order.",
        "Look for the lamp’s + and − legs. The resistor works either way.",
        (led("A K", True), resistor),
        LED_PATHS,
        (r,),
    ),
    passive(
        "Optical link",
        "Set the emitter current to the bench target. Use 320 Ω in its loop.",
        "The emitter sends light across the gap. This test bench needs a steady drive current. "
        "A beam can shine even when its drive is too high.",
        "Both resistors belong in the emitter’s loop. Their values add up to 320 Ω.",
        "Look for the two sets of stripes. Trace one path through both resistors and the emitter.",
        (resistance("R1 R2", 100), resistance("S1 S2", 220), diode),
        series,
        (r, s),
    ),
    passive(
        "Drawbridge",
        "Put the switch, resistor and LED in one loop. The switch must break the loop when opened.",
        "Steady, crew. I want one switch that can stop the whole loop. Put it in series and I can open the route "
        "with a click.",
        "The lamp, resistor and switch need to share one loop between + and −.",
        "Trace a path through all three parts. The switch needs to be able to break the loop.",
        (switch, resistor, diode),
        series,
        (r, s),
    ),
    passive(
        "Twin buoys",
        "Light two LEDs in parallel. Give each branch its own 330 Ω resistor.",
        "I’ve two lights to steer by. Give each buoy its own run from red to blue and its own resistor, and "
        "we’ll keep one lit if the other goes out.",
        "Give each buoy its own route from + to −. The two routes can use the same power rails.",
        "Follow each path from one rail to the other. Does it pass through its own 330 Ω resistor?",
        (led("A1 K1"), resistor, led("A2 K2", True), resistance("T1 T2")),
        tuple(parallel_pairs()),
        (r, ("T1", "T2")),
    ),
    passive(
        "Half tide",
        "Build a voltage divider. Send half the supply voltage to the meter at M.",
        "My tide gauge wants half the rail voltage. I’ll give two equal resistors a share each, then tie my "
        "meter into the junction.",
        "Give the two equal resistors one path from the + rail to the − rail.",
        "Follow the path from rail to rail. Where do the two equal resistors share the voltage?",
        (resistance("R1 R2", 1000), part("Meter", "M"), resistance("T1 T2", 1000)),
        ("+ R1, R2 T1 M, T2 -", "+ T1, T2 R1 M, R2 -"),
        (r, ("T1", "T2")),
    ),
    passive(
        "Coral fork",
        "Feed the LED through two parallel 680 Ω resistors for a combined 340 Ω.",
        "Here’s our way through the reef. I split the route through two equal resistors and get half the "
        "resistance. The lamp goes along the shared run.",
        "Give the resistors two paths that split and join again. The lamp goes on the shared path.",
        "Trace each resistor from the split to the join. Two working 680 Ω paths give a combined 340 Ω.",
        (resistance("R1 R2", 680), resistance("T1 T2", 680), diode),
        ("+ R1 T1, R2 T2 A, K -", "+ A, K R1 T1, R2 T2 -"),
        (r, ("T1", "T2")),
    ),
    digital(
        "Night watch",
        "Enable NOT. Light L when A is off and turn L off when A is on.",
        "N+ powers the gate. N− lets it send a signal. Can you keep the gate green as A flips the lamp?",
        "Green means enabled. On this NOT, N1 is IN and N is OUT. Try A on. Watch OUT drop to 0.",
        "Follow the button to IN and OUT through the lamp and resistor. A low EN keeps the gate enabled.",
        (button, inv, *light),
        "A",
        "L",
        "1 0",
    ),
    digital(
        "Two keys",
        "Turn L on only when both A and B are on.",
        "One key? Dark. Two keys? I bet that’s it. AND gives me a 1 only when both inputs say 1.",
        "One button to each AND input. Then I try A by itself, B by itself, and both together. Which one lights L?",
        "Wire A to P1 and B to P2. Connect P to L, K to R1 and R2 to top −.",
        (buttons, both, *light),
        "A B",
        "L",
        "0 0 0 1",
    ),
    digital(
        "Workshop fan",
        "Run the fan when any bench requests air. Stop it when all three are off.",
        "Three benches share one fan. Each button asks for air. The signal at L tells the fan when to run. "
        "The LED shows that signal.",
        "Try C by itself. Can the end bench start the fan while the first two are quiet?",
        "Wire A to O1 and B to O2. Wire O to T1 and C to T2. Connect T to L, K to R1 and R2 to top −.",
        (three, either, part("OR", "T1 T2 T", "OR"), *light),
        "A B C",
        "L",
        "0 1 1 1 1 1 1 1",
    ),
    digital(
        "Radio check",
        "Accept a message only when exactly one or three of A, B and C are 1. Send 1 to L to accept it.",
        "A and B carry the message. C is an extra check bit that makes the number of 1s odd. If one bit flips on "
        "the way, the total becomes even and the receiver asks for a resend.",
        "Try a message with just one 1. Flip one bit. Can your receiver spot the change?",
        "Wire A to X1 and B to X2. Wire X to Y1 and C to Y2. Connect Y to L, K to R1 and R2 to top −.",
        (three, xor, part("XOR", "Y1 Y2 Y", "XOR"), *light),
        "A B C",
        "L",
        "0 1 1 0 1 0 0 1",
    ),
    digital(
        "Fog warning",
        "Build NAND with AND and NOT. Keep L lit until A and B both report clear skies.",
        "A and B each watch one shore. I need two clear reports to switch off the fog light.",
        "Can I find the single dark case first? I use AND for 11, then turn that result over.",
        "Wire A to P1 and B to P2. Connect P to N1. Wire N to L, K to R1 and R2 to top −.",
        (buttons, both, inv, *light),
        "A B",
        "L",
        "1 1 1 0",
    ),
    digital(
        "Sample feeder",
        "Run the sample feeder for request A or B. Stop it whenever sensor C says the tray is full.",
        "Either bench can request a sample. C reads the tray sensor. The protected LED at L tells a separately "
        "powered motor driver to run.",
        "Keep a request on and fill the tray. Can the full sensor stop the feeder while someone is still asking?",
        "Wire A to O1, B to O2 and C to N1. Connect O to P1 and N to P2.\n"
        "Wire P to L, K to R1 and R2 to top −.",
        (three, either, inv, both, *light),
        "A B C",
        "L",
        "0 0 1 0 1 0 1 0",
    ),
    digital(
        "Cargo count",
        "Add A and B. Light L0 for one crate or L1 for two. With no crates, both lights stay off.",
        "Count with me. One crate, L0. Two crates, L1 alone. I’ll give both gates A and B and see which bit each "
        "one lights.",
        "One crate? I want XOR. Two? I want AND. I’d send both buttons to both gates.",
        "Wire A to X1 and P1. Wire B to X2 and P2.\n"
        "Wire X to L0, K0 to R1 and R2 to −. Wire P to L1, K1 to U1 and U2 to −.",
        (buttons, xor, both, *lights),
        "A B",
        "L1 L0",
        "00 01 01 10",
    ),
    digital(
        "Choose a route",
        "Choose which input the lamp copies. C = 0 picks A. C = 1 picks B.",
        "What does C pick? At 0 I get A. At 1 I get B. I want to try it with A and B different so I can see the change.",
        "Try A on and B off. When you switch C, does the lamp change from copying A to copying B?",
        "Wire C to N1. Connect A to P1, N to P2, B to T1 and C to T2.\n"
        "Wire P to O1 and T to O2. Connect O to L, K to R1 and R2 to −.",
        (three, inv, both, part("AND", "T1 T2 T", "AND"), either, *light),
        "A B C",
        "L",
        "0 0 0 1 1 0 1 1",
    ),
    digital(
        "Boot camp",
        "Power the Arduino Nano and make its output E mirror A on the beacon.",
        "My Nano needs two power pins. Then it can read a button and send a copy to the beacon. "
        "Open the Nano pin map from Mini datasheet.",
        "I’d like the supply pair in place before the cue. Feed PWR from the rail and bring A to D2 (I).",
        "Wire + to V, − to G and A to I. Connect E to L, K to R1 and R2 to −.",
        (button, part("MCU • copy", "V G I E", "COPY"), *light),
        "A",
        "L",
        "0 1",
    ),
    digital(
        "Greenhouse pump",
        "Water the plants when A asks. Stop the pump if B says the tank is dry.",
        "A asks for water. B trips when the tank runs low. The little LED at L sends the run signal to a separately "
        "powered pump driver. Keep the motor from running dry.",
        "I reads the request and J reads the tank warning. What happens if the tank dries up while A is still on?",
        "Wire + to V and − to G. Wire A to I and B to J. Connect E to L, K to R1 and R2 to −.",
        (buttons, cpu, *light),
        "A B",
        "L",
        "0 0 1 0",
    ),
    digital(
        "Radio relay",
        "Light the beacon when A is on and B is off, or any time C is on.",
        "The rescue crew uses C. Can they turn the light on even when the Nano sends a 0?",
        "I’d like C to have an entrance of its own. Place it beside E at the two inputs of OR.",
        "Wire + to V, − to G, A to I and B to J.\n"
        "Wire E to O1 and C to O2. Connect O to L, K to R1 and R2 to −.",
        (three, cpu, either, *light),
        "A B C",
        "L",
        "0 1 0 1 1 1 0 1",
    ),
    digital(
        "Keep a bit",
        "Store the opposite of A on each clock tick. L must show the current stored bit Q0.",
        "I prepare the next pose at D0 while Q0 holds the last one. Change A, then wait for Tick before you "
        "expect Q0 to take its cue.",
        "I’d like the opposite of A waiting at D0. Place NOT before it, and let Q0 show what we have stored.",
        "Wire A to N1 and N to D0. Connect Q0 to L, K to R1 and R2 to −. Try Tick with A off.",
        (button, inv, memory, *light),
        "A Q0",
        "L D0",
        "01 11 00 10",
    ),
    digital(
        "Blink buoy",
        "L shows Q0. On Tick, flip Q0 if A is 1. Otherwise hold the current state.",
        "With A high, I change the pose once per tick. With A low, I hold it. XOR prepares the next pose and the "
        "flip-flop waits for my count.",
        "I would send Q0 to both the lamp and XOR. A decides whether I change, and Tick decides when.",
        "Wire Q0 to L and X1, A to X2 and X to D0. Wire K to R1 and R2 to −. Try Tick with A on.",
        (button, xor, memory, *light),
        "A Q0",
        "L D0",
        "00 11 01 10",
    ),
    digital(
        "Lighthouse FSM",
        "Count 0, 1, 2, 3, then 0 on Tick when A is on and B is off. Otherwise hold. Show Q1 on L1 and Q0 on L0.",
        "I count Q0 as one and Q1 as two. I move on E, with I high and J low. The two lights take their cues together.",
        "On my go cue, Q0 turns. I cue Q1 to turn only if E and the old Q0 were both high before the beat.",
        "Power the chip with + to V and − to G. Wire A to I and B to J.\n"
        "For the first bit, wire E to X1, Q0 to X2 and X to D0.\n"
        "For the second bit, wire E to P1 and Q0 to P2. Connect Q1 to Y1, P to Y2 and Y to D1.\n"
        "Wire Q0 to L0, K0 to R1 and R2 to −. Wire Q1 to L1, K1 to U1 and U2 to −.",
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
        requirements=(
            "Count 0, 1, 2, 3, then back to 0. Advance on each Tick while A is on and B is off.",
            "Hold the current count with A off or B on.",
            "Show the stored bits on the two lights. L1 shows Q1 and L0 shows Q0.",
        ),
    ),
)
