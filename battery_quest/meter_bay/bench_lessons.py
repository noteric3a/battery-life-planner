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
        "Come up to my bench. I start in V mode. Red on +, black on −. I want the difference between those two points.",
        loop(),
        (
            Task(
                "V",
                "+-",
                "Check the supply. Click a top + hole for red, then a top − hole for black. Log the reading.",
                "I get 5 V between the rails. A voltmeter compares red to black with the loop still connected.",
            ),
        ),
    ),
    Lab(
        "Backwards",
        "I like to swap the tips once to see the sign change. The meter subtracts black from red. Try it both "
        "ways and see.",
        loop(),
        (
            Task(
                "V",
                "AB",
                "Measure A relative to B. Click A for red, then B for black.",
                "I get 5 V from A relative to B. Leave the circuit in place and swap the tips for me.",
            ),
            Task(
                "V",
                "BA",
                "Use Swap tips to measure B relative to A.",
                "Now I read −5 V. Same supply. I’ve just moved my zero reference to the other point.",
            ),
        ),
    ),
    Lab(
        "Halfway",
        "I’ve put two equal resistors in a row. They split the voltage evenly. I’d check their junction against "
        "the return.",
        divider(1000, 1000),
        (
            Task(
                "V",
                "B-",
                "Read the midpoint voltage. Put red at B and use the top − rail as your reference.",
                "I read 2.50 V at B. The same current flows through both resistors, so each drops half of 5 V.",
            ),
        ),
    ),
    Lab(
        "Split the drop",
        "I call it a drop when I measure across a part in the direction of current. Walk these two resistors "
        "with me, from + toward −.",
        divider(1000, 3000),
        (
            Task(
                "V",
                "AB",
                "Measure the drop across the smaller resistor, from A to B.",
                "My first reading is 1.25 V across the 1 kΩ part. Let’s take the next one along the same path.",
            ),
            Task(
                "V",
                "BC",
                "Measure the drop across the larger resistor, from B to C.",
                "I get 3.75 V across the 3 kΩ part. Triple the resistance, triple the drop at this current. I "
                "can add them to get 5 V.",
            ),
        ),
    ),
    Lab(
        "Dock inspector",
        "I’ve got a sensor that needs the right voltage. I’ll check the whole divider first, then put my red tip "
        "at the tap, B.",
        divider(3000, 1000, hidden=True),
        (
            Task(
                "V",
                "A-",
                "Measure the input at A relative to the return rail.",
                "I read the full 5 V across the pair. Next I’m moving red to the tap between the two resistors.",
            ),
            Task(
                "V",
                "B-",
                "Now read the sensor tap at B relative to the same return.",
                "I get 1.25 V from B to the return. Subtract that from 5 V and I know the drop on the first resistor.",
            ),
        ),
        Question(
            "Which part drops more voltage?",
            ("A to B", "B to C", "Equal drops"),
            0,
            "I’ve got 1.25 V from B to C. How much of the 5 V is left for A to B?",
        ),
    ),
    Lab(
        "Power down",
        "I switch the bench off before I use Ω. The meter supplies its own test current. OFF here disconnects "
        "both supply leads.",
        loop(),
        (
            Task(
                "Ω",
                "AB",
                "Turn power off, select Ω and measure the resistor between A and B. Either tip can go first.",
                "I read 1.00 kΩ, which is 1,000 Ω. I can swap the tips on this plain resistor and get the same reading.",
            ),
        ),
    ),
    Lab(
        "In a row",
        "I’m following one path through both resistors. I’ll measure the second part by itself, then take the "
        "whole chain.",
        divider(1000, 2200),
        (
            Task(
                "Ω",
                "BC",
                "With power off, measure the resistance of the second part alone.",
                "I get 2.20 kΩ from B to C. With the supply disconnected, the other resistor leads to a dead end.",
            ),
            Task(
                "Ω",
                "AC",
                "Now span both resistors in series and log their combined resistance.",
                "The whole chain gives me 3.20 kΩ. I add the two resistances because current goes through both.",
            ),
        ),
    ),
    Lab(
        "Two paths",
        "I’ve tied both ends of these resistors in pairs. That gives current two routes. I’ll put my tips across "
        "them and see what the meter reads.",
        parallel(1000, 1000),
        (
            Task(
                "Ω",
                "AB",
                "Disconnect power. Measure the resistance across the two parallel branches.",
                "I get 500 Ω, half of either 1 kΩ part. The tips touch the top resistor, and my meter can reach "
                "both paths.",
            ),
        ),
    ),
    Lab(
        "The fork",
        "I’ve got one resistor before the path splits. I measure the fork by itself first. Then I include the "
        "part leading into it.",
        Rig("ABCEF", (("A", "B", 1000), ("B", "C", 2000), ("E", "F", 2000)), ("+A", "C-", "BE", "CF")),
        (
            Task(
                "Ω",
                "BC",
                "Measure just the parallel section of the unpowered network.",
                "I get 1 kΩ across the fork. That’s the combined resistance of two 2 kΩ paths in parallel.",
            ),
            Task(
                "Ω",
                "AC",
                "Find the total resistance from the start of the path to its return.",
                "I add the first 1 kΩ to the fork’s 1 kΩ. The whole path reads 2 kΩ.",
            ),
        ),
    ),
    Lab(
        "Lost label",
        "I’ve lost the label on the last resistor. I can measure the whole chain and use that first part’s known "
        "value to work out the rest.",
        divider(1000, 4700, hidden=True),
        (
            Task(
                "Ω",
                "AC",
                "Power down and measure the whole chain.",
                "I read 5.70 kΩ for the whole chain. The first part accounts for 1.00 kΩ of that.",
            ),
            Task(
                "Ω",
                "BC",
                "Now isolate the mystery value with the tips across that part.",
                "I set the units down beside the number. This meter shows kΩ, so multiply its reading by 1,000 "
                "for ohms.",
            ),
        ),
        Question(
            "Which label belongs on the mystery part?",
            ("470 Ω", "4,700 Ω", "5,700 Ω"),
            1,
            "I know the chain reads 5,700 Ω and the first part is 1,000 Ω. Subtract the part I already know.",
        ),
    ),
    Lab(
        "Bridge the gap",
        "I opened a gap for the current meter. I put it in series so charge flows through it. For a reading "
        "across the supply, I use V mode.",
        loop(gap="+A"),
        (
            Task(
                "mA",
                "+A",
                "With power off, select mA. Bridge the gap from + to A, then turn power on.",
                "I see 5 mA through the meter and the resistor. That’s 0.005 A. I turn power off before I move "
                "the tips.",
            ),
        ),
    ),
    Lab(
        "Open the loop",
        "I turn power off before I lift a jumper. Then I put my ammeter in the gap so it carries the current "
        "when I switch back on.",
        loop(2000, gap="+A"),
        (
            Task(
                "mA",
                "+A",
                "Measure the current entering A. Turn power off and open the link before fitting the meter.",
                "I divide 5 V by 2,000 Ω and get 0.0025 A, or 2.50 mA. Doubling the resistance halves the current.",
            ),
        ),
    ),
    Lab(
        "Return trip",
        "I want to check the current on its way back. We’ll get the voltage across both resistors first, then "
        "put the meter in the return.",
        divider(1000, 1000, gap="C-"),
        (
            Task(
                "V",
                "AC",
                "Keep the return link closed. Measure the voltage across both parts from A to C.",
                "I can use 5 V across 2 kΩ to predict 2.50 mA. Now I’ll take that reading at the return.",
            ),
            Task(
                "mA",
                "C-",
                "Measure the current leaving C with the meter in place of the return link.",
                "I still read 2.50 mA there. The resistors each drop voltage, and the same current goes around "
                "the whole series loop.",
            ),
        ),
    ),
    Lab(
        "Branch patrol",
        "I’ll measure just the lower branch. Opening that branch gives my meter a place to go in series. The "
        "upper branch keeps working.",
        parallel(1000, 2000, gap="AD"),
        (
            Task(
                "mA",
                "AD",
                "Measure the current flowing down from A into the 2 kΩ branch at D.",
                "I read 2.50 mA in the lower branch. The upper branch has half that resistance and carries twice "
                "the current.",
            ),
        ),
    ),
    Lab(
        "Dock audit",
        "I’ll work out what the supply has to give both branches. I start with their combined resistance and "
        "check my prediction at the feed.",
        parallel(1000, 2000, gap="+A"),
        (
            Task(
                "Ω",
                "AB",
                "Disconnect the supply. Measure the combined resistance of the two branches.",
                "My meter reads about 667 Ω. At 5 V, I expect about 7.50 mA through the main feed.",
            ),
            Task(
                "mA",
                "+A",
                "Measure the supply current before it splits between the two branches.",
                "I get 7.50 mA in all. The 1 kΩ branch takes 5 mA, so the rest goes down the other branch.",
            ),
        ),
        Question(
            "How much flows through the 2 kΩ branch?",
            ("7.50 mA", "5.00 mA", "2.50 mA"),
            2,
            "I measured the total. Take away the 5 mA in the upper branch and see what’s left.",
        ),
    ),
    Lab(
        "First wave",
        "I use a scope when I want to see voltage change over time. My generator is making a smooth wave. Put "
        "the signal tip on A and ground on −.",
        loop(volts=2.5, hz=1000),
        (
            Task(
                "Scope",
                "A-",
                "Switch to Scope. Probe the signal at A relative to −, then freeze the trace.",
                "I read 0.5 V at the bottom and 4.5 V at the top. The difference is 4 V peak to peak.",
                freeze=True,
            ),
        ),
    ),
    Lab(
        "Count cycles",
        "I measure one full repeat to get the period. I set ms/div so that one repeat fills all ten squares. "
        "Makes it easier to count.",
        loop(volts=2.5, hz=500),
        (
            Task(
                "Scope",
                "A-",
                "Show exactly one full cycle of the input across the ten grid squares. Freeze it.",
                "At 500 cycles per second, I get 2 ms per cycle. I can see that as ten squares at 0.2 ms each.",
                scale=0.2,
                freeze=True,
            ),
        ),
        Question(
            "At 1,000 Hz, how long would one cycle take?",
            ("1 ms", "2 ms", "10 ms"),
            0,
            "I’d start with the time for one cycle. At twice the frequency, I see each cycle take half as long.",
        ),
    ),
    Lab(
        "Hidden ripple",
        "I can get one steady number from the DC meter while the voltage is changing. I’ll use the scope on the "
        "same two points to see the swing.",
        loop(volts=2.5, hz=1000),
        (
            Task(
                "V",
                "A-",
                "Use the DC voltmeter to read A relative to the return.",
                "I read 2.50 V on the meter. That’s the average, or DC offset. Keep the tips right there and "
                "switch tools.",
            ),
            Task(
                "Scope",
                "A-",
                "Use the scope at the same points to find how far the voltage swings.",
                "I see a swing of 2 V on either side of 2.50 V. The scope gives me the swing, and the DC meter "
                "gives me the average.",
            ),
        ),
        Question(
            "What is the highest voltage in this wave?",
            ("2.50 V", "4.50 V", "6.50 V"),
            1,
            "I’d start at the average and add half the peak-to-peak swing to find the top.",
        ),
    ),
    Lab(
        "Signal splitter",
        "I’ll measure this wave going into the divider and again at its tap. I check the height and the rate at "
        "both points.",
        divider(1000, 1000, volts=2.5, hz=1000),
        (
            Task(
                "Scope",
                "A-",
                "Use the scope to record the input at A relative to ground.",
                "I see 4 V peak to peak at 1,000 Hz going in. Now I’ll move the signal tip to the tap.",
            ),
            Task(
                "Scope",
                "B-",
                "Measure the output at B with the same ground reference.",
                "At the tap I see 2 V peak to peak, half the input. The wave still repeats 1,000 times per second.",
            ),
        ),
    ),
    Lab(
        "Filter lab",
        "I’ve paired a capacitor with a resistor to filter the signal. I’ll try two speeds with the same 4 V "
        "peak-to-peak input.",
        Rig("ABC", (("A", "B", 1000),), ("+A", "C-"), capacitor=("B", "C", 100e-9), volts=2.5, hz=100),
        (
            Task(
                "Scope",
                "B-",
                "Probe the filter output B at 100 Hz. Fit one cycle across the screen and freeze.",
                "I see the slow wave come through almost full size. Same tips for the next one. Set the "
                "generator to 2,000 Hz.",
                hz=100,
                scale=1,
                freeze=True,
            ),
            Task(
                "Scope",
                "B-",
                "At 2,000 Hz, fit two cycles across the screen. Freeze and compare the peak-to-peak readings.",
                "I get a smaller swing with the faster wave. As frequency rises, the capacitor gives it an "
                "easier path to ground.",
                hz=2000,
                scale=0.1,
                freeze=True,
            ),
        ),
        Question(
            "Which signal does this low-pass filter preserve better?",
            ("2,000 Hz", "Both equally", "100 Hz"),
            2,
            "I’d put both output swings alongside the 4 V input. Which one came through closer to full size?",
        ),
    ),
)
