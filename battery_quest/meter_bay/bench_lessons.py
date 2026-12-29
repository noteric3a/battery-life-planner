"""Meter Bay's prewired experiments. Pairs name test points, never expected numbers."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Rig:
    """Describe the components, connections and excitation for a bench experiment."""

    points: str
    resistors: tuple
    links: tuple
    gap: str = ""
    capacitor: tuple | None = None
    volts: float = 5
    hz: int = 0
    hidden: tuple[int, ...] = ()


@dataclass(frozen=True)
class Task:
    """Specify a measurement the player must make on the rig."""

    mode: str
    pair: str
    goal: str
    takeaway: str
    hz: int = 0
    scale: float = 0
    freeze: bool = False
    next_prompt: str = ""

    @property
    def logged_takeaway(self):
        """Show a next action only beside the reading that has just been logged."""
        return f"{self.takeaway} {self.next_prompt}" if self.next_prompt else self.takeaway


@dataclass(frozen=True)
class Question:
    """Ask the player to interpret the measurements they recorded."""

    prompt: str
    options: tuple[str, str, str]
    answer: int
    clue: str
    labels: tuple[str, ...]


@dataclass(frozen=True)
class Lab:
    """Group the apparatus, measurements and closing question for one lesson."""

    title: str
    intro: str
    rig: Rig
    tasks: tuple[Task, ...]
    question: Question | None = None
    meter_intro: bool = False


def loop(ohms=1000, *, gap="", **kwargs):
    """Build a single-resistor circuit with an optional break for an ammeter."""
    return Rig("AB", (("A", "B", ohms),), tuple(w for w in ("+A", "B-") if w != gap), gap, **kwargs)


def divider(r1, r2, *, gap="", **kwargs):
    """Put two resistors in series with a shared test point at B."""
    links = tuple(w for w in ("+A", "C-") if w != gap)
    return Rig("ABC", (("A", "B", r1), ("B", "C", r2)), links, gap, **kwargs)


def parallel(r1, r2, gap=""):
    """Connect two branches across the rails, omitting the requested link."""
    links = tuple(w for w in ("+A", "B-", "AD", "BE") if w != gap)
    return Rig("ABDE", (("A", "B", r1), ("D", "E", r2)), links, gap)


DMM_LESSONS = {
    "V": (
        "Digital multimeter (DMM). Black in COM, red in V Ω. Three dashes mean no reading.",
        "For volts, leave the supply on. Touch one tip to each end of the resistor. Each bar is 1 V.",
        "The meter reads red minus black. Red is lower here. Swap the tips [S] and watch the sign.",
    ),
    "Ω": (
        "Switch the supply off before choosing Ω. The meter sends its own tiny test current.",
        "Touch one tip to each end. Follow the blue path through the resistor. 1 kΩ means 1,000 Ω.",
        "Black is on an empty strip. OL means the path is open. Tap B to reconnect the tip.",
    ),
    "mA": (
        "Switch off before choosing mA. Black goes in COM, red in mA. Put one tip on each side of the gap.",
        "GAP READY means I can switch on. The circled A is the meter. Each full bar is 1 mA.",
        "Current enters black, so the display shows a minus sign. Switch off [P] before swapping tips.",
    ),
}

SCOPE_LESSON = (
    "The scope shows voltage over time. I keep power on, red on signal A and black on the blue − rail.",
    "Read voltage up and time across. Each square spans a few milliseconds or less. Try Zoom [Z].",
    "Pick two points one full wave apart. A full repeat takes one period. Can you find two ways?",
    "Freeze holds the wave. Tap the rings or press Up and Down. High minus low gives the full swing.",
)


LABS = (
    Lab(
        "First volts",
        "Choose V. Red on +, black on −. The difference between the tips gives my supply voltage.",
        loop(),
        (
            Task(
                "V",
                "+-",
                "In V mode, click or type + for red, then − for black. Read the display, then log it.",
                "I measured across the rails with power on. Red is 5.00 V above black.",
            ),
        ),
        meter_intro=True,
    ),
    Lab(
        "Backwards",
        "The meter subtracts black from red. What will happen if I swap the tips?",
        loop(),
        (
            Task(
                "V",
                "AB",
                "Measure A relative to B. Click or type A for red, then B for black.",
                "5 V from A to B. I’ll keep the circuit as it is and swap the two tips.",
            ),
            Task(
                "V",
                "BA",
                "Use Swap tips to measure B relative to A.",
                "−5 V this time. Same supply. I moved my reference to the other end, so the sign changed.",
            ),
        ),
    ),
    Lab(
        "Halfway",
        "Two equal resistors in a row. I’ll keep black on − and put red where the resistors meet.",
        divider(1000, 1000),
        (
            Task(
                "V",
                "B-",
                "Read the midpoint voltage. Put red at B and use the top − rail as your reference.",
                "2.50 V at B. The same current flows through both equal resistors, so each drops half the 5 V.",
            ),
        ),
    ),
    Lab(
        "Split the drop",
        "Start at +. Work toward −. I’ll put a tip on each end of the first resistor and read the voltage drop.",
        divider(1000, 3000),
        (
            Task(
                "V",
                "AB",
                "Measure the drop across the smaller resistor, from A to B.",
                "1.25 V across 1 kΩ. I’ve got the first drop. Move on to the 3 kΩ part.",
            ),
            Task(
                "V",
                "BC",
                "Measure the drop across the larger resistor, from B to C.",
                "3.75 V across 3 kΩ. Triple the resistance, triple the drop here. Both drops add up to 5 V.",
            ),
        ),
    ),
    Lab(
        "Sensor check",
        "I’ll check the full supply first. Then I’ll keep black on − and move red to the sensor at B.",
        divider(3000, 1000, hidden=(1,)),
        (
            Task(
                "V",
                "A-",
                "Measure the input at A relative to the return rail.",
                "5 V across the pair. That’s my starting number. Move red to the tap and read again.",
            ),
            Task(
                "V",
                "B-",
                "Now read the sensor tap at B relative to the same return.",
                "1.25 V from B to the return. I subtract that from 5 V to get the drop across the first resistor.",
            ),
        ),
        Question(
            "Which part drops more voltage?",
            ("A to B", "B to C", "Equal drops"),
            0,
            "I have 1.25 V from B to C. Take it away from 5 V and you have the drop from A to B.",
            ("Input   ·   A to C", "Sensor tap   ·   B to C"),
        ),
    ),
    Lab(
        "Power down",
        "OFF disconnects both supply leads here. Then I choose Ω so the meter sends its own test current.",
        loop(),
        (
            Task(
                "Ω",
                "AB",
                "With the supply off, select Ω and put the tips at A and B in either order.",
                "1.00 kΩ. That’s 1,000 Ω. I can swap the tips on this resistor and the number stays put.",
            ),
        ),
        meter_intro=True,
    ),
    Lab(
        "In a row",
        "Two resistors in a row. I’ll measure the second one alone, then both together.",
        divider(1000, 2200),
        (
            Task(
                "Ω",
                "BC",
                "With power off, measure the resistance of the second part alone.",
                "2.20 kΩ from B to C. With power disconnected, I hit a dead end through the other resistor.",
            ),
            Task(
                "Ω",
                "AC",
                "Now span both resistors in series and log their combined resistance.",
                "3.20 kΩ end to end. I add both resistances because the test current goes through both parts.",
            ),
        ),
    ),
    Lab(
        "Two paths",
        "The meter’s test current has two paths. I’ll put the tips across the top one and read Ω.",
        parallel(1000, 1000),
        (
            Task(
                "Ω",
                "AB",
                "Disconnect power. Measure the resistance across the two parallel branches.",
                "500 Ω. Half of 1 kΩ. The jumpers join both ends, so I can measure across either branch.",
            ),
        ),
    ),
    Lab(
        "The fork",
        "I’ll measure the two paths together, then move one tip to include the resistor before the split.",
        Rig("ABCEF", (("A", "B", 1000), ("B", "C", 2000), ("E", "F", 2000)), ("+A", "C-", "BE", "CF")),
        (
            Task(
                "Ω",
                "BC",
                "Measure just the parallel section of the unpowered network.",
                "1 kΩ across the pair. I get that from two 2 kΩ paths in parallel.",
            ),
            Task(
                "Ω",
                "AC",
                "Find the total resistance from the start of the path to its return.",
                "2 kΩ end to end. I add the first 1 kΩ to the pair’s combined 1 kΩ.",
            ),
        ),
    ),
    Lab(
        "Lost label",
        "One label rubbed off. I’ll measure the whole chain and subtract the value I know.",
        divider(1000, 4700, hidden=(1,)),
        (
            Task(
                "Ω",
                "AC",
                "Power down and measure the whole chain.",
                "5.70 kΩ for the chain. I can account for 1.00 kΩ right away. That’s the first part.",
            ),
            Task(
                "Ω",
                "BC",
                "Now isolate the mystery value with the tips across that part.",
                "I write the units down with the number. The dial says kΩ. Multiply by 1,000 for ohms.",
            ),
        ),
        Question(
            "Which label belongs on the mystery part?",
            ("470 Ω", "4,700 Ω", "5,700 Ω"),
            1,
            "5,700 Ω total. I can account for 1,000 Ω. Subtract that and you have the missing part.",
            ("Whole chain   ·   A to C", "Mystery part   ·   B to C"),
        ),
    ),
    Lab(
        "Bridge the gap",
        "For mA, I put the meter in the gap before switching on. Across the supply I use V.",
        loop(gap="+A"),
        (
            Task(
                "mA",
                "+A",
                "With the supply off, select mA. Red on +, black on A. Use the power icon to turn on the supply.",
                "5 mA through the meter and the resistor. I write that as 0.005 A. Power off before moving the tips.",
            ),
        ),
        meter_intro=True,
    ),
    Lab(
        "Open the loop",
        "Switch off before lifting the jumper. Put both tips in the gap, then switch back on.",
        loop(2000, gap="+A"),
        (
            Task(
                "mA",
                "+A",
                "Measure the current entering A. Turn power off and open the link before fitting the meter.",
                "5 V divided by 2,000 Ω gives me 0.0025 A. That’s 2.50 mA. Double the resistance, half the current.",
            ),
        ),
    ),
    Lab(
        "Return trip",
        "I’ll use the voltage across the pair to predict the current. Then I’ll check mA at the return.",
        divider(1000, 1000, gap="C-"),
        (
            Task(
                "V",
                "AC",
                "Keep the return link closed. Measure the voltage across both parts from A to C.",
                "5 V across 2 kΩ. I make that 2.50 mA. Now measure it at the return.",
            ),
            Task(
                "mA",
                "C-",
                "Measure the current leaving C with the meter in place of the return link.",
                "2.50 mA at the return, too. Voltage drops at each resistor. Current is the same all around.",
            ),
        ),
    ),
    Lab(
        "Branch patrol",
        "Power off first. Open the lower link and fit the meter there. Leave the upper path connected.",
        parallel(1000, 2000, gap="AD"),
        (
            Task(
                "mA",
                "AD",
                "Measure the current flowing down from A into the 2 kΩ branch at D.",
                "2.50 mA below. The upper branch has half the resistance, so I expect twice the current.",
            ),
        ),
    ),
    Lab(
        "Power audit",
        "How much current feeds both branches? I’ll check Ω across the pair, then mA in the main wire.",
        parallel(1000, 2000, gap="+A"),
        (
            Task(
                "Ω",
                "AB",
                "Disconnect the supply. Measure the combined resistance of the two branches.",
                "About 667 Ω across both. With 5 V I expect about 7.50 mA in the feed.",
            ),
            Task(
                "mA",
                "+A",
                "Measure the supply current before it splits between the two branches.",
                "The 5.00 mA and 2.50 mA branches add up to 7.50 mA in the feed. Try auditing a new supply.",
            ),
        ),
        Question(
            "How much flows through the 2 kΩ branch?",
            ("7.50 mA", "5.00 mA", "2.50 mA"),
            2,
            "I got 7.50 mA in the feed. Take away the upper branch’s 5 mA to get the lower one.",
            ("Both branches   ·   Resistance", "Main feed   ·   Current"),
        ),
    ),
    Lab(
        "First wave",
        "The scope shows voltage over time. Red on A, black on −. I’ll look at the highs and lows.",
        loop(volts=2.5, hz=1000),
        (
            Task(
                "Scope",
                "A-",
                "Switch to Scope. Probe the signal at A relative to −, then freeze the trace.",
                "I see a smooth sine wave swinging evenly around 2.50 V. That middle line is its DC offset.",
                freeze=True,
            ),
        ),
        meter_intro=True,
    ),
    Lab(
        "Count cycles",
        "One full repeat takes one period. I’ll adjust ms/div until one wave fills all ten squares.",
        loop(volts=2.5, hz=500),
        (
            Task(
                "Scope",
                "A-",
                "Show exactly one full cycle of the input across the ten grid squares. Freeze it.",
                "I count ten squares at 0.2 ms each. A lower frequency gives each cycle more time.",
                scale=0.2,
                freeze=True,
            ),
        ),
        Question(
            "At 1,000 Hz, how long would one cycle take?",
            ("1 ms", "2 ms", "10 ms"),
            0,
            "I’d compare the time for one cycle. Twice as many cycles per second gives each cycle half the time.",
            ("One cycle across ten squares",),
        ),
    ),
    Lab(
        "Hidden ripple",
        "I want two things from the same tips. Use the DC meter for the average and the scope for the swing.",
        loop(volts=2.5, hz=1000),
        (
            Task(
                "V",
                "A-",
                "Use the DC voltmeter to read A relative to the return.",
                "2.50 V is my average, or DC offset.",
                next_prompt="Keep both tips in place and choose Next reading.",
            ),
            Task(
                "Scope",
                "A-",
                "Use the scope at the same points to find how far the voltage swings.",
                "The dashed line is my meter reading. Where do I end up if I add the rise above it?",
            ),
        ),
        Question(
            "What is the highest voltage in this wave?",
            ("2.50 V", "4.50 V", "6.50 V"),
            1,
            "I start at the average. Add half the peak-to-peak swing and you’re at the top.",
            ("Meter   ·   DC average", "Scope   ·   Peak to peak"),
        ),
    ),
    Lab(
        "Signal splitter",
        "I’ll measure the wave at the input, then at the tap. Record the height and frequency in both places.",
        divider(1000, 1000, volts=2.5, hz=1000),
        (
            Task(
                "Scope",
                "A-",
                "Use the scope to record the input at A relative to ground.",
                "4 V peak to peak at 1,000 Hz going in. I’ll move red to the tap and keep my reference where it is.",
            ),
            Task(
                "Scope",
                "B-",
                "Measure the output at B with the same ground reference.",
                "At B the wave is half as tall. The peaks still arrive as often. Next, fit a signal to a receiver's range.",
            ),
        ),
    ),
    Lab(
        "Filter test",
        "This filter pairs a resistor with a capacitor. I’ll change frequency and keep the 4 V swing.",
        Rig("ABC", (("A", "B", 1000),), ("+A", "C-"), capacitor=("B", "C", 100e-9), volts=2.5, hz=100),
        (
            Task(
                "Scope",
                "B-",
                "Probe the filter output B at 100 Hz. Fit one cycle across the screen and freeze.",
                "I’ve got the slow wave. Leave the tips here and set the generator to 2,000 Hz.",
                hz=100,
                scale=1,
                freeze=True,
            ),
            Task(
                "Scope",
                "B-",
                "At 2,000 Hz, fit two cycles across the screen. Freeze and compare the peak-to-peak readings.",
                "The fast wave shrank more. Can a new pair of parts keep a slow signal and quiet the noise?",
                hz=2000,
                scale=0.1,
                freeze=True,
            ),
        ),
        Question(
            "Which signal does this low-pass filter preserve better?",
            ("2,000 Hz", "Both equally", "100 Hz"),
            2,
            "I compare both output swings with the 4 V input. The closer one got through with less loss.",
            ("Slow signal   ·   Output B", "Fast signal   ·   Output B"),
        ),
    ),
)
