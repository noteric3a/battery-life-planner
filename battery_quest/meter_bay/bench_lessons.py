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
        "I’m using a digital multimeter, or DMM. Black stays in COM and red uses V Ω for volts. "
        "The three dashes mean I still need both tips on the board.",
        "The power icon at the top switches the circuit supply. Mint means on. "
        "For V, I leave it on and touch one tip at each end of the part.",
        "I read red minus black. Each bar segment is 1 V. If black is higher, the result is negative. "
        "Try S to swap the tips here.",
    ),
    "Ω": (
        "I switch the supply off before selecting Ω. Red stays in V Ω. My meter supplies its own test current.",
        "I put one tip at each end. Cyan outlines show which resistors carry the test current. "
        "Here I read 1.00 kΩ, or 1,000 Ω.",
        "I moved black to an unused strip. OL means the path is open. Try B to put black back on B and restore the path.",
    ),
    "mA": (
        "I make sure circuit power is off before selecting mA. Black stays in COM. Red uses the mA jack. "
        "I put one tip on each side of the gap so current flows through my meter.",
        "The circled A in the diagram is my meter. When I see GAP READY, I switch on. "
        "Gold outlines mark the parts I’m measuring. Each full bar segment is 1 mA.",
        "Current entering black gives a minus sign. Try P to switch off, S to swap and P to switch on. "
        "Watch the arrow between the jacks.",
    ),
}

SCOPE_LESSON = (
    "I use Scope to see how voltage changes over time. I keep the supply on, put red on signal A, "
    "and put black on the blue − rail for my 0 V reference.",
    "I read voltage up the screen and time to the right. One square up is 1 V. The ms/div control sets "
    "how much time one square covers. Fewer ms/div spread the wave out.",
    "I measure one repeat from a peak to the next peak. That time is the period. Frequency tells me "
    "how many repeats fit in one second. Hover over the trace to read its time and voltage.",
    "I press Freeze. Up and Down read the high and low rings. High minus low gives peak-to-peak voltage. "
    "Log reading records the swing and frequency.",
)


LABS = (
    Lab(
        "First volts",
        "Meter in V. Red on +, black on −. I read the difference between the two tips. That’s my supply voltage.",
        loop(),
        (
            Task(
                "V",
                "+-",
                "In V mode, click or type + for red, then − for black. Read the display, then log it.",
                "I read 5.00 V. The red tip is 5 V above the black tip. I measured across the rails with the "
                "circuit still connected.",
            ),
        ),
        meter_intro=True,
    ),
    Lab(
        "Backwards",
        "Same two points, two readings. I’ll swap the tips after the first one. The meter takes black away from red.",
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
        "Two equal resistors in series. I’ll keep black on the return and put red at the junction. Half the drop "
        "should be there.",
        divider(1000, 1000),
        (
            Task(
                "V",
                "B-",
                "Read the midpoint voltage. Put red at B and use the top − rail as your reference.",
                "2.50 V at B. Same current through both resistors, same drop across each. I get half the 5 V at "
                "the junction.",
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
                "3.75 V across 3 kΩ. Three times the resistance, three times the drop at this current. I add "
                "them and get 5 V.",
            ),
        ),
    ),
    Lab(
        "Sensor check",
        "I need the voltage at B for a sensor. Full supply first. Keep black on the return and move red to B for "
        "the second reading.",
        divider(3000, 1000, hidden=True),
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
        "Power off. Then Ω. I let the meter supply its own test current. OFF disconnects both supply leads on "
        "this bench.",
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
        "Two resistors in a line. I need two readings. Take the second resistor by itself, then measure the "
        "whole chain.",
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
        "Both ends tied together. I have two paths for the meter’s test current. Put the tips across the top one "
        "and read Ω.",
        parallel(1000, 1000),
        (
            Task(
                "Ω",
                "AB",
                "Disconnect power. Measure the resistance across the two parallel branches.",
                "500 Ω. Half of 1 kΩ. The jumpers connect both ends of the two resistors. I can measure across either branch.",
            ),
        ),
    ),
    Lab(
        "The fork",
        "One resistor before the split. I’ll read across the parallel pair first, then move one tip to include "
        "that first part.",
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
        "One label’s rubbed off. I know the first resistor. Read the full chain, and I can get the missing value "
        "by subtraction.",
        divider(1000, 4700, hidden=True),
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
        "Current goes through the meter in mA. I fit it in the open link, then switch on. Across the supply I use V.",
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
        "Power off before I lift a jumper. Put the meter in the gap. Once both tips are in, switch the supply back on.",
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
        "I’ll take volts across the pair, then mA in the return link. First number gives me a prediction. Second "
        "number checks it.",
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
                "2.50 mA at the return, too. I see a voltage drop at each resistor. The same current goes around "
                "the full loop.",
            ),
        ),
    ),
    Lab(
        "Branch patrol",
        "I want the lower branch on its own. Open its link with power off, then put the meter in the gap. The "
        "upper branch stays connected.",
        parallel(1000, 2000, gap="AD"),
        (
            Task(
                "mA",
                "AD",
                "Measure the current flowing down from A into the 2 kΩ branch at D.",
                "2.50 mA in the lower branch. The upper branch has half the resistance. I expect twice the "
                "current up there.",
            ),
        ),
    ),
    Lab(
        "Power audit",
        "I’ll work out what the supply feeds both branches. Resistance across the pair first. Then mA in the main feed.",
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
                "7.50 mA in the feed. I know the 1 kΩ branch takes 5 mA. The rest goes through the other branch.",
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
        "Scope for voltage over time. I put red on signal A and black on −. Then I read the top and bottom of the wave.",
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
        "I need one full repeat to measure the period. Set ms/div so it takes up all ten squares. Easy to count "
        "that way.",
        loop(volts=2.5, hz=500),
        (
            Task(
                "Scope",
                "A-",
                "Show exactly one full cycle of the input across the ten grid squares. Freeze it.",
                "I count one repeat across ten squares at 0.2 ms each. A lower frequency gives each cycle more time.",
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
                "2.50 V on the meter. That’s my average, or DC offset. Leave the tips and switch to the scope.",
            ),
            Task(
                "Scope",
                "A-",
                "Use the scope at the same points to find how far the voltage swings.",
                "I read a 2.50 V average on the meter. The scope shows the ripple I missed there. "
                "The wave swings 2 V above that average and 2 V below.",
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
                "I see half the input voltage swing at the tap. The resistors divide the voltage while the peaks "
                "still arrive at the same rate.",
            ),
        ),
    ),
    Lab(
        "Filter lab",
        "Resistor and capacitor in one filter. I’ll run the generator at two frequencies. Same 4 V peak to peak "
        "going in.",
        Rig("ABC", (("A", "B", 1000),), ("+A", "C-"), capacitor=("B", "C", 100e-9), volts=2.5, hz=100),
        (
            Task(
                "Scope",
                "B-",
                "Probe the filter output B at 100 Hz. Fit one cycle across the screen and freeze.",
                "The slow wave comes through close to full height. I’ll leave the tips here. Set the generator "
                "to 2,000 Hz.",
                hz=100,
                scale=1,
                freeze=True,
            ),
            Task(
                "Scope",
                "B-",
                "At 2,000 Hz, fit two cycles across the screen. Freeze and compare the peak-to-peak readings.",
                "I see less swing at 2,000 Hz with the same 4 V input. The capacitor gives the faster signal an "
                "easier path to ground, so less of it reaches the output.",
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
