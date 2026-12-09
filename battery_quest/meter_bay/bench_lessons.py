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
    hidden: bool = False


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


@dataclass(frozen=True)
class Question:
    """Ask the player to interpret the measurements they recorded."""

    prompt: str
    options: tuple[str, str, str]
    answer: int
    clue: str


@dataclass(frozen=True)
class Lab:
    """Group the apparatus, measurements and closing question for one lesson."""

    title: str
    intro: str
    rig: Rig
    tasks: tuple[Task, ...]
    question: Question | None = None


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


LABS = (
    Lab(
        "First volts",
        "Voltage is the difference between two points. Let's check the pier supply. In V mode, put red on + and black on −.",
        loop(),
        (
            Task(
                "V",
                "+-",
                "Check the supply. Click a top + hole for red, then a top − hole for black. Log the reading.",
                "The supply is 5 V. The meter compares the red tip with the black one without breaking the circuit.",
            ),
        ),
    ),
    Lab(
        "Backwards",
        "A minus sign can be useful! A voltmeter always shows red minus black. Flip the tips and see what changes.",
        loop(),
        (
            Task(
                "V",
                "AB",
                "Measure A relative to B. Click A for red, then B for black.",
                "A is 5 V above B. Now we'll keep the same circuit and change only the probes.",
            ),
            Task(
                "V",
                "BA",
                "Use Swap tips to measure B relative to A.",
                "The sign flipped to −5 V. The supply hasn't changed. You changed which point counts as zero.",
            ),
        ),
    ),
    Lab(
        "Halfway",
        "Two resistors in a row form a voltage divider. Equal resistors share the voltage equally. How high is the middle point?",
        divider(1000, 1000),
        (
            Task(
                "V",
                "B-",
                "Read the midpoint voltage. Put red at B and use the top − rail as your reference.",
                "B sits 2.50 V above the return rail. Both resistors carry the same current and each drops half the supply.",
            ),
        ),
    ),
    Lab(
        "Split the drop",
        "A voltage drop is the change across a part. Walk along the two resistors from + to − and compare their drops.",
        divider(1000, 3000),
        (
            Task(
                "V",
                "AB",
                "Measure the drop across the smaller resistor, from A to B.",
                "The 1 kΩ part drops 1.25 V. Keep going along the path to measure the other part.",
            ),
            Task(
                "V",
                "BC",
                "Measure the drop across the larger resistor, from B to C.",
                "The 3 kΩ part drops 3.75 V. Three times the resistance gives three times the drop. Together the drops add to 5 V.",
            ),
        ),
    ),
    Lab(
        "Dock inspector",
        "A new divider powers a sensor. Check the input and the tap at B. Which resistor takes the bigger share?",
        divider(3000, 1000, hidden=True),
        (
            Task(
                "V",
                "A-",
                "Measure the input at A relative to the return rail.",
                "You measured 5 V across the whole pair. B is the tap between them.",
            ),
            Task(
                "V",
                "B-",
                "Now read the sensor tap at B relative to the same return.",
                "The tap is 1.25 V above the return. Subtract this from the input to find the drop before the tap.",
            ),
        ),
        Question(
            "Which part drops more voltage?",
            ("A to B", "B to C", "Equal drops"),
            0,
            "B to C drops 1.25 V. What is left of 5 V for A to B?",
        ),
    ),
    Lab(
        "Power down",
        "Resistance limits current. An ohmmeter supplies its own test current, so switch the bench off first. Here OFF disconnects both supply leads.",
        loop(),
        (
            Task(
                "Ω",
                "AB",
                "Turn power off, select Ω and measure the resistor between A and B. Either tip can go first.",
                "1.00 kΩ means 1,000 ohms. A plain resistor reads the same in either direction.",
            ),
        ),
    ),
    Lab(
        "In a row",
        "Current has just one path through these two parts. In series, their resistances add. Check one part and then the whole chain.",
        divider(1000, 2200),
        (
            Task(
                "Ω",
                "BC",
                "With power off, measure the resistance of the second part alone.",
                "B to C measures 2.20 kΩ. The first resistor leads to a dead end with the supply disconnected.",
            ),
            Task(
                "Ω",
                "AC",
                "Now span both resistors in series and log their combined resistance.",
                "The pair measures 3.20 kΩ. Current must pass through both, so the resistances add.",
            ),
        ),
    ),
    Lab(
        "Two paths",
        "Both ends of these resistors are joined in pairs. Current has two parallel paths. Does that make it easier or harder to get through?",
        parallel(1000, 1000),
        (
            Task(
                "Ω",
                "AB",
                "Disconnect power. Measure the resistance across the two parallel branches.",
                "The pair reads 500 Ω, half of 1 kΩ. Even with both probes on the top part, the meter sees both paths.",
            ),
        ),
    ),
    Lab(
        "The fork",
        "A single resistor leads into a fork. Measure the parallel section first, then include the resistor before it.",
        Rig("ABCEF", (("A", "B", 1000), ("B", "C", 2000), ("E", "F", 2000)), ("+A", "C-", "BE", "CF")),
        (
            Task(
                "Ω",
                "BC",
                "Measure just the parallel section of the unpowered network.",
                "Two 2 kΩ branches in parallel act like one 1 kΩ resistor.",
            ),
            Task(
                "Ω",
                "AC",
                "Find the total resistance from the start of the path to its return.",
                "The first 1 kΩ plus the fork's 1 kΩ gives 2 kΩ in all.",
            ),
        ),
    ),
    Lab(
        "Lost label",
        "The last resistor lost its label. Check the entire series path, then use your meter to identify the missing part.",
        divider(1000, 4700, hidden=True),
        (
            Task(
                "Ω",
                "AC",
                "Power down and measure the whole chain.",
                "You found 5.70 kΩ. The first part accounts for 1.00 kΩ.",
            ),
            Task(
                "Ω",
                "BC",
                "Now isolate the mystery value with the tips across that part.",
                "The display uses kΩ. Multiply the number on the display by 1,000 to get ohms.",
            ),
        ),
        Question(
            "Which label belongs on the mystery part?",
            ("470 Ω", "4,700 Ω", "5,700 Ω"),
            1,
            "The whole chain reads 5,700 Ω. Subtract the known 1,000 Ω.",
        ),
    ),
    Lab(
        "Bridge the gap",
        "Current is moving charge. A current meter becomes part of the path. Never put it across a supply. I've opened a gap for you.",
        loop(gap="+A"),
        (
            Task(
                "mA",
                "+A",
                "With power off, select mA. Bridge the gap from + to A, then turn power on.",
                "5 mA flows through the meter and the resistor in series. That's 0.005 A. Power down before moving the tips.",
            ),
        ),
    ),
    Lab(
        "Open the loop",
        "Replace a jumper with the ammeter. Cut power first, open the link, then let the current flow through the meter instead.",
        loop(2000, gap="+A"),
        (
            Task(
                "mA",
                "+A",
                "Measure the current entering A. Turn power off and open the link before fitting the meter.",
                "5 V divided by 2,000 Ω gives 0.0025 A, or 2.50 mA. Twice the resistance halves the current.",
            ),
        ),
    ),
    Lab(
        "Return trip",
        "Is current used up by a resistor? Measure the voltage across the pair, then check the current on the way back.",
        divider(1000, 1000, gap="C-"),
        (
            Task(
                "V",
                "AC",
                "Keep the return link closed. Measure the voltage across both parts from A to C.",
                "5 V across 2 kΩ predicts 2.50 mA. Let's check at the other end.",
            ),
            Task(
                "mA",
                "C-",
                "Measure the current leaving C with the meter in place of the return link.",
                "The return carries the full 2.50 mA. Each resistor drops voltage, but current is the same everywhere in a series loop.",
            ),
        ),
    ),
    Lab(
        "Branch patrol",
        "A fork splits current. Opening only one branch lets the meter sample that branch while the other keeps working.",
        parallel(1000, 2000, gap="AD"),
        (
            Task(
                "mA",
                "AD",
                "Measure the current flowing down from A into the 2 kΩ branch at D.",
                "The lower path carries 2.50 mA. The upper path has half the resistance, so it carries twice that current.",
            ),
        ),
    ),
    Lab(
        "Dock audit",
        "Find how much current the supply delivers to both paths together. Use resistance to predict it, then check the feed.",
        parallel(1000, 2000, gap="+A"),
        (
            Task(
                "Ω",
                "AB",
                "Disconnect the supply. Measure the combined resistance of the two branches.",
                "About 667 Ω. With 5 V across the pair, expect about 7.50 mA in the main feed.",
            ),
            Task(
                "mA",
                "+A",
                "Measure the supply current before it splits between the two branches.",
                "Total current is 7.50 mA. The 1 kΩ path takes 5 mA. The rest travels down the other branch.",
            ),
        ),
        Question(
            "How much flows through the 2 kΩ branch?",
            ("7.50 mA", "5.00 mA", "2.50 mA"),
            2,
            "Subtract the 5 mA in the upper branch from the total.",
        ),
    ),
    Lab(
        "First wave",
        "The oscilloscope draws voltage over time. The generator now makes a smooth repeating wave. Start with the signal tip at A and ground at −.",
        loop(volts=2.5, hz=1000),
        (
            Task(
                "Scope",
                "A-",
                "Switch to Scope. Probe the signal at A relative to −, then freeze the trace.",
                "Peak to peak measures the distance from the lowest voltage to the highest. Here the wave spans 0.5 V to 4.5 V, or 4 V peak to peak.",
                freeze=True,
            ),
        ),
    ),
    Lab(
        "Count cycles",
        "A period is the time for one repeat. Use the ms/div button to change the time per square. Ten squares should add up to one period.",
        loop(volts=2.5, hz=500),
        (
            Task(
                "Scope",
                "A-",
                "Show exactly one full cycle of the input across the ten grid squares. Freeze it.",
                "500 cycles per second means each cycle takes 2 ms. Ten squares at 0.2 ms each span one cycle.",
                scale=0.2,
                freeze=True,
            ),
        ),
        Question(
            "At 1,000 Hz, how long would one cycle take?",
            ("1 ms", "2 ms", "10 ms"),
            0,
            "Double the frequency and each cycle takes half as long.",
        ),
    ),
    Lab(
        "Hidden ripple",
        "The DC meter shows the average. A steady number can hide a changing voltage. Compare the two instruments on the same signal.",
        loop(volts=2.5, hz=1000),
        (
            Task(
                "V",
                "A-",
                "Use the DC voltmeter to read A relative to the return.",
                "2.50 V is the average, called the DC offset. Keep the probes there and switch tools.",
            ),
            Task(
                "Scope",
                "A-",
                "Use the scope at the same points to find how far the voltage swings.",
                "The signal swings 2 V above and below its 2.50 V average. The meter and scope tell different parts of the same story.",
            ),
        ),
        Question(
            "What is the highest voltage in this wave?",
            ("2.50 V", "4.50 V", "6.50 V"),
            1,
            "Add half the peak-to-peak swing to the average.",
        ),
    ),
    Lab(
        "Signal splitter",
        "Measure a wave on both sides of a voltage divider. Watch what changes and what stays the same as the wave passes through.",
        divider(1000, 1000, volts=2.5, hz=1000),
        (
            Task(
                "Scope",
                "A-",
                "Use the scope to record the input at A relative to ground.",
                "The input spans 4 V peak to peak at 1,000 Hz. Now check the tap.",
            ),
            Task(
                "Scope",
                "B-",
                "Measure the output at B with the same ground reference.",
                "The output is 2 V peak to peak. The divider halves the wave's height, but it still repeats 1,000 times per second.",
            ),
        ),
    ),
    Lab(
        "Filter lab",
        "A capacitor stores charge. Paired with a resistor, it can filter a signal. Test two frequencies with the same 4 V peak-to-peak input.",
        Rig("ABC", (("A", "B", 1000),), ("+A", "C-"), capacitor=("B", "C", 100e-9), volts=2.5, hz=100),
        (
            Task(
                "Scope",
                "B-",
                "Probe the filter output B at 100 Hz. Fit one cycle across the screen and freeze.",
                "The slow wave is almost unchanged. Keep the output probes in place. Next, change the generator to 2,000 Hz.",
                hz=100,
                scale=1,
                freeze=True,
            ),
            Task(
                "Scope",
                "B-",
                "At 2,000 Hz, fit two cycles across the screen. Freeze and compare the peak-to-peak readings.",
                "The faster wave shrinks more. The capacitor offers an easier path to ground as frequency rises.",
                hz=2000,
                scale=0.1,
                freeze=True,
            ),
        ),
        Question(
            "Which signal does this low-pass filter preserve better?",
            ("2,000 Hz", "Both equally", "100 Hz"),
            2,
            "Compare the two output swings. Which one stayed closer to the 4 V input?",
        ),
    ),
)
