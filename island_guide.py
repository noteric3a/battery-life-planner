"""Free lessons and one-page references for the Signal Island trainer."""

from functools import partial

import pygame as pg

from console import GOLD, INK, MINT, MUTED, TILE, WHITE
from island_art import DEEP, EDGE, FOAM, SEA, SUN, center, wrap
from island_circuit import FUNCTIONS
from island_parts import pixel_part
from island_pulse import CYAN, YELLOW, pulse
from island_scenery import dock_view, lesson_frame, pennant
from wiring import ROWS, hole, strip

# The example uses the level's own specification, never the player's wires.
# Each prompt describes an experiment, without prescribing a wiring route.
TOPICS = (
    (
        "Breadboard strips",
        "A breadboard hides metal clips under the holes. Five holes in a numbered column share a clip. The center gap separates the two sides. A jumper joins separate clips.",
        "Pick a hole, then bridge the gap. Which holes join it?",
    ),
    (
        "LED polarity",
        "An LED is a light-emitting diode. It lights when current flows from its anode (A) to its cathode (K). Put a resistor anywhere in that path to limit the current.",
        "Reverse the LED in this protected circuit. Does it still light?",
    ),
    (
        "Limiting current",
        "A resistor limits current. Divide the voltage across it by its resistance in ohms to get current in amps. In series, the same current flows through the resistor and the LED.",
        "The resistors share 3.2 V. Start with 100 Ω and add 220 Ω in series. What happens to the current?",
    ),
    (
        "Switches in series",
        "A switch makes or breaks a path. A closed switch lets current flow. An open switch leaves a gap. In a series circuit, that one gap stops current everywhere.",
        "Open the switch. Then close it to complete the loop.",
    ),
    (
        "Parallel branches",
        "Parallel branches connect across the same two points, so each gets the full supply voltage. If one path opens, current can still flow through the other.",
        "Disconnect one branch. Watch the other lamp.",
    ),
    (
        "Voltage dividers",
        "Two resistors in series share the voltage. The bottom one gets its fraction of the total resistance. If the resistors are equal, a meter across the bottom one reads half the supply.",
        "1 kΩ means 1,000 ohms. Try 2 kΩ on the bottom.",
    ),
    (
        "Parallel resistance",
        "Parallel resistors give current more than one path. Their combined resistance is smaller than either resistor alone. Two equal resistors in parallel give half the resistance of one.",
        "Add a second path. Watch the combined resistance change.",
    ),
    (
        "The NOT gate",
        "A logic gate takes signals in and sends a result out. Here, 0 means off and 1 means on. A NOT gate has one input. It turns 0 into 1 and 1 into 0.",
        "Toggle A. Watch the beacon show the opposite value.",
    ),
    (
        "The two-input AND gate",
        "Think of a door with two locks. An AND gate has two inputs and one output. Both inputs must be 1 for the output to be 1. A single 0 keeps the output off.",
        "Turn on A, then B. Turn either one off and watch L.",
    ),
    (
        "The OR gate",
        "OR turns on when at least one input is 1. Both inputs can be 1 at the same time. You can feed one gate's result into another to handle a third input.",
        "Try one call, then all three. When does the beacon go dark?",
    ),
    (
        "Exclusive OR",
        "A two-input XOR gate turns on when its inputs differ. Unlike OR, it turns off when both are 1. Chaining XOR gates tells us whether an odd number of inputs are on.",
        "Turn on one, two, then three flags. Look for the pattern.",
    ),
    (
        "The NAND gate",
        "NAND means NOT AND. First ask whether both inputs are on. Then flip that answer. Only one of the four input combinations makes the result 0.",
        "Set A and B to 1. What changes when you release just one?",
    ),
    (
        "A veto signal",
        "A veto overrides a request. OR detects a request from either source. NOT turns a danger signal into a safe signal. AND requires both a request and safe conditions.",
        "Leave A on and toggle the storm sensor C.",
    ),
    (
        "A half adder",
        "A half adder adds two bits. L0 shows the ones digit. L1 shows the carry into the twos digit. In binary, 1 plus 1 is written 10, so only the carry lights up.",
        "Compare one button with two. Read the number as L1 then L0.",
    ),
    (
        "A multiplexer",
        "A multiplexer is a selector. It passes one of several inputs to a single output. The select bit C picks A at 0 and B at 1. Changing an unselected input has no effect.",
        "Make A and B different. Toggle C to switch channels.",
    ),
    (
        "Microcontroller pins",
        "A microcontroller (MCU) runs a program. Power goes to V and ground to G. Input I reads a signal. Output E sends a result. This program simply copies I to E.",
        "Try the powered example. Change A and watch the copy.",
    ),
    (
        "An input mask",
        "A program can block an input. Here the MCU passes I to E only while J is low. If J is high, it forces E low. Swapping the input pins changes the behavior.",
        "Turn on A, then use B to block and release the signal.",
    ),
    (
        "Emergency override",
        "A signal can take a path outside a microcontroller. An OR gate lets either the MCU result or an emergency signal activate the same beacon. Each source gets its own input.",
        "Set B to block A. Can you still light L with C?",
    ),
    (
        "A D flip-flop",
        "A flip-flop stores one bit at Q. The input D holds the value to store next. A clock edge, called Tick here, copies D to Q. Between ticks, Q stays put even when D changes.",
        "Press Tick, change A and compare D0 with Q0. Tick again.",
    ),
    (
        "Feedback and toggling",
        "Feedback sends a stored value back through logic to calculate its next value. XOR with 0 keeps a bit. XOR with 1 flips it. The flip-flop waits for Tick to store that result.",
        "Turn A on and tick twice. Turn A off and tick again.",
    ),
    (
        "Finite state machines",
        "A finite state machine remembers one of a fixed set of states. Two bits give four states. Q1 is worth two and Q0 is worth one. Both flip-flops copy their D inputs on the same tick.",
        "Turn A on and tick through 00, 01, 10, 11. Turn B on to hold.",
    ),
)


# A short series of observations for each new gate. Always free and skippable.
GATE_STEPS = {
    7: (
        ("1", "A starts at 0, so L is on. Turn A on."),
        ("0", "See the opposite result? Turn A off again."),
    ),
    8: (
        ("10", "Turn on just A. Will one key open the door?"),
        ("11", "One key was not enough. Now turn on B too."),
        ("01", "Both keys worked! Leave B on and switch A off."),
    ),
    9: (
        ("100", "Turn on A alone. One call is enough."),
        ("110", "Add B. OR stays on with two callers."),
        ("111", "Now add C. The second OR hears that call too."),
    ),
    10: (
        ("100", "Turn on just A. One flag gives 1."),
        ("110", "Add B. Two flags cancel. Compare that with OR."),
        ("111", "Now add C. Three is odd, so the light returns."),
    ),
    11: (
        ("10", "Turn on A alone. NAND stays on."),
        ("11", "Turn on B too. AND is now 1. What does NOT do?"),
        ("01", "Turn A off. Watch the inverted result."),
    ),
    12: (
        ("100", "Turn on A to request a launch in clear weather."),
        ("101", "Keep A on. Turn on storm sensor C. Can the boat leave?"),
        ("111", "Add a request from B. Can two captains override the storm?"),
        ("110", "Clear the storm by turning off C. Watch the final AND gate."),
    ),
    13: (
        ("10", "Load one crate with A. Which light shows one?"),
        ("11", "Add a second crate with B. Watch the carry light L1."),
        ("01", "Unload A. Which gate detects the one remaining crate?"),
    ),
    14: (
        ("100", "Turn A on. With C off, the selector listens to A."),
        ("101", "Turn C on to select B. Does A still reach the lamp?"),
        ("111", "Turn on B. Follow the lower path through the gates."),
        ("011", "Switch A off. Does it matter while B is selected?"),
    ),
}


class Example:
    """An isolated preview. Switching a lesson input never changes the real test."""

    def __init__(self, level, index=None):
        self.index = index
        self.level = level
        self.bits = dict.fromkeys(level.inputs.split(), 0)
        self.changed = False
        self.alternate = False
        self.step = 0
        self.started = None
        self.contact = hole(0, 5, 1)
        self.bridge_column = None

    def trace_hole(self, contact):
        self.contact = contact
        self.started = None

    def bridge_gap(self):
        self.toggle()
        self.bridge_column = self.contact[2] if self.alternate else None

    def connected(self, contact):
        return strip(contact) == strip(self.contact) or (
            contact[2] == self.contact[2] == self.bridge_column
        )

    def coach(self, n):
        return (
            GATE_STEPS[n][self.step][1]
            if self.step < len(GATE_STEPS[n])
            else "Try any combination, or take it to the board."
        )

    def next_setting(self):
        steps = GATE_STEPS.get(self.index, ())
        if self.step >= len(steps):
            return ""
        pattern = steps[self.step][0]
        return "Try    " + "    ".join(f"{name}={b}" for name, b in zip(self.bits, pattern))

    def advance(self):
        n = self.index
        if n not in GATE_STEPS or self.step >= len(GATE_STEPS[n]):
            return
        bits = "".join(map(str, self.bits.values()))
        if bits == GATE_STEPS[n][self.step][0]:
            self.step += 1

    @property
    def result(self):
        index = int("".join(map(str, self.bits.values())), 2)
        return dict(zip(self.level.outputs, map(int, self.level.table[index]), strict=True))

    def toggle(self, name=None):
        self.changed = True
        self.started = None
        if name is None:
            self.alternate = not self.alternate
            return
        self.bits[name] ^= 1
        self.advance()

    def tick(self):
        self.changed = True
        self.started = None
        next_bits = {"Q" + p[1:]: v for p, v in self.result.items() if p.startswith("D")}
        self.bits.update(next_bits)


def skip_button(c, back):
    # A pixel face avoids missing emoji glyphs in SDL's platform fonts.
    rect = pg.Rect(142, 621, 282, 49)
    c.button(rect, "", back)
    x, y = c.button_face(rect).center
    center(c, "I already know this", (x - 18, y), 16)
    x += 95
    for w, h in ((26, 14), (22, 22), (14, 26)):
        c.box((x - w // 2, y - h // 2, w, h), GOLD)
    for dx in (-8, 2):
        c.box((x + dx, y - 5, 7, 2), INK)
        c.box((x + dx, y - 3, 3, 3), INK)
    c.box((x - 4, y + 4, 8, 2), INK)
    c.box((x - 6, y + 6, 2, 2), INK)
    c.box((x + 4, y + 6, 2, 2), INK)


def draw_lesson(game):
    c, n, demo = game.c, game.number, game.example
    title, words, prompt = TOPICS[n]
    coast = game.coast
    lesson_frame(c, (104, 74, 1072, 636), coast)
    c.text(game.guide.upper(), 142, 111, 16, coast.accent, True)
    label = f"Level {n}    /    {game.level.title}" if n else f"Tutorial    /    {game.level.title}"
    c.text(label, 487, 108, 17, FOAM)
    c.text("No star cost", 1017, 108, 16, SUN)
    c.text(title, 142, 161, 23, SUN, True)
    pennant(c, coast, 1136, 171)
    dock_view(c, coast, (142, 201, 385, 181), game.now)
    game.portrait(334, 369)
    wrap(c, words, (142, 396, 385, 186), 19, WHITE, 6)
    c.box((559, 222, 578, 355), DEEP, EDGE)
    c.text("TRY IT", 589, 248, 16, MINT, True)
    if n in GATE_STEPS:
        prompt = demo.coach(n)
        count = len(GATE_STEPS[n])
        c.text(f"{demo.step} / {count} tried", 980, 245, 16, SUN)
    wrap(c, prompt, (589, 280, 517, 56), 17, WHITE, 4)
    if demo.next_setting():
        c.text(demo.next_setting(), 706, 245, 15, FOAM, width=258)
    if demo.started is None:
        demo.started = game.now
    phase = ((game.now - demo.started) / 2.6) % 1
    if demo.bits:
        digital_demo(c, demo, n, phase)
        center(c, "1   High", (785, 555), 15, YELLOW)
        center(c, "0   Low", (911, 555), 15, CYAN)
    else:
        passive_demo(c, demo, n, phase)
    skip_button(c, game.back)
    if demo.bits:
        c.button((559, 621, 198, 49), "Mini datasheet", game.datasheet, FOAM, INK)
    if demo.changed and demo.step >= len(GATE_STEPS.get(n, ())):
        c.button((891, 621, 246, 49), "Go to board   >", game.back, MINT, INK)
    else:
        center(c, "Follow the steps or skip", (1004, 645), 16, MUTED)


def lamp(c, x, y, on, flash, *, dim=False):
    if on and flash and not c.reduced_motion:
        pg.draw.circle(c.screen, YELLOW, (x, y), 26, 3)
    glow = "#bf8e40" if dim else SUN
    pg.draw.circle(c.screen, "#264e58" if on else TILE, (x, y), 24)
    pg.draw.circle(c.screen, glow if on else EDGE, (x, y), 17)
    pg.draw.circle(c.screen, WHITE if on else MUTED, (x - 5, y - 6), 4)


def combined_gates(c, demo, phase):
    """Follow one example through the gates. Dots are branches, gaps are crossings."""
    bits, result = demo.bits, demo.result
    a, b = bits["A"], bits["B"]

    def lead(bit, start, end, *path):
        color = YELLOW if bit else CYAN
        pg.draw.lines(c.screen, DEEP, False, path, 8)
        pg.draw.lines(c.screen, color, False, path, 2)
        pulse(c.screen, path, (phase - start) / (end - start), color, steady=c.reduced_motion, radius=5)

    def branch(x, y, bit):
        pg.draw.circle(c.screen, YELLOW if bit else CYAN, (x, y), 5)

    def gate(name, x, y, w, h):
        c.box((x, y, w, h), SEA, FOAM)
        center(c, name, (x + w // 2, y + h // 2), 16, WHITE)

    def output(pin, x, y, role=""):
        value = result[pin]
        lamp(c, x, y, value, phase >= 0.93)
        color = YELLOW if value else CYAN
        location = (x, y + 44) if demo.index == 14 else (x + 69, y - 10 if role else y)
        center(c, f"{pin} = {value}", location, 17, color)
        if role:
            center(c, role, (x + 69, y + 12), 15, FOAM)

    for j, (pin, value) in enumerate(bits.items()):
        row = 409 + (2 * j - len(bits) + 1) * 26
        c.button(
            (593, row - 20, 116, 40),
            f"{pin}     {value}",
            partial(demo.toggle, pin),
            MINT if value else TILE,
            INK if value else WHITE,
        )

    if demo.index == 13:
        # Each button fans out to both gates, with no join where B crosses A.
        lead(a, 0, 0.16, (709, 383), (750, 383))
        lead(a, 0.16, 0.46, (750, 383), (750, 352), (835, 352))
        lead(a, 0.16, 0.46, (750, 383), (750, 407), (812, 407), (812, 429), (835, 429))
        lead(b, 0, 0.16, (709, 435), (786, 435))
        lead(b, 0.16, 0.46, (786, 435), (786, 386), (835, 386))
        lead(b, 0.16, 0.46, (786, 435), (786, 466), (835, 466))
        branch(750, 383, a)
        branch(786, 435, b)
        for name, pin, role, row in (("AND", "L1", "Carry", 369), ("XOR", "L0", "Ones", 448)):
            gate(name, 835, row - 30, 79, 60)
            lead(result[pin], 0.51, 0.91, (914, row), (960, row))
            output(pin, 984, row, role)
        hi, lo = result["L1"], result["L0"]
        note = f"Binary {hi}{lo}    •    {hi} × 2 + {lo} × 1 = {hi * 2 + lo}"
    elif demo.index == 12:
        storm = bits["C"]
        request, safe = a | b, 1 - storm
        lead(a, 0, 0.26, (709, 357), (758, 357))
        lead(b, 0, 0.26, (709, 409), (758, 409))
        lead(storm, 0, 0.26, (709, 461), (758, 461))
        gate("OR", 758, 344, 74, 78)
        gate("NOT", 758, 439, 74, 44)
        for value, row in ((request, 383), (safe, 461)):
            lead(value, 0.31, 0.59, (832, row), (902, row))
            center(c, str(value), (867, row - 16), 16, YELLOW if value else CYAN)
        gate("AND", 902, 365, 70, 111)
        lead(result["L"], 0.65, 0.91, (972, 420), (1006, 420))
        output("L", 1030, 420)
        note = f"Request {request}    •    Safe weather {safe}    •    " + (
            "Launch!" if result["L"] else "Stay docked"
        )
    else:
        select = bits["C"]
        lead(a, 0, 0.42, (709, 357), (845, 357))
        lead(b, 0, 0.42, (709, 409), (778, 409), (778, 426), (845, 426))
        lead(select, 0, 0.08, (709, 461), (730, 461))
        lead(select, 0.08, 0.42, (730, 461), (845, 461))
        lead(select, 0.08, 0.26, (730, 461), (730, 383), (753, 383))
        branch(730, 461, select)
        gate("NOT", 753, 366, 58, 34)
        lead(1 - select, 0.29, 0.42, (811, 383), (845, 383))
        for value, row in ((a & (1 - select), 370), (b & select, 444)):
            gate("AND", 845, row - 30, 60, 60)
            lead(value, 0.48, 0.68, (905, row), (951, row))
            center(c, str(value), (928, row - 15), 16, YELLOW if value else CYAN)
        gate("OR", 951, 356, 52, 103)
        lead(result["L"], 0.73, 0.91, (1003, 407), (1030, 407))
        output("L", 1054, 407)
        channel = "B" if select else "A"
        note = f"C is {select}. Only {channel} gets through, so L copies {channel} = {bits[channel]}."
    center(c, note, (848, 519), 16, FOAM)


def digital_demo(c, demo, n, phase):
    if n in (12, 13, 14):
        combined_gates(c, demo, phase)
        return

    def signal(x1, x2, row, bit, start, end):
        color = YELLOW if bit else CYAN
        pg.draw.line(c.screen, color, (x1, row), (x2, row), 2)
        progress = (phase - start) / (end - start)
        pulse(c.screen, ((x1, row), (x2, row)), progress, color, steady=c.reduced_motion)

    data = demo.result
    memory = "Q0" in demo.bits
    inputs = [p for p in demo.bits if not p.startswith("Q")]
    y = 409
    if n in (9, 10, 11, 17):
        # Show two real stages and the intermediate result for three-input gates.
        a, b = demo.bits["A"], demo.bits["B"]
        middle = {9: a | b, 10: a ^ b, 11: a & b, 17: a & (1 - b)}[n]
        label = {9: "OR", 10: "XOR", 11: "AND", 17: "MCU"}[n]
        for j, p in enumerate(inputs):
            y0 = y + (2 * j - len(inputs) + 1) * 26
            on = demo.bits[p]
            if j == 2:
                signal(709, 836, y0, on, 0, 0.56)
            else:
                signal(709, 742, y0, on, 0, 0.25)
            c.button(
                (593, y0 - 20, 116, 40),
                f"{p}     {on}",
                partial(demo.toggle, p),
                MINT if on else TILE,
                INK if on else WHITE,
            )
        top = 383 if n != 11 else y
        c.box((742, top - 36, 66, 72), SEA, FOAM)
        center(c, label, (775, top), 17)
        signal(808, 836, top, middle, 0.30, 0.56)
        center(c, str(middle), (821, top - 17), 16, YELLOW if middle else CYAN)
        c.box((836, top - 15, 76, 111 if n != 11 else 45), SEA, FOAM)
        second = {11: "NOT", 17: "OR"}.get(n, label)
        center(c, second, (874, top + 38 if n != 11 else top + 7), 17)
        signal(912, 959, y, data["L"], 0.61, 0.92)
        lamp(c, 983, y, data["L"], phase >= 0.92)
        c.text(f"L = {data['L']}", 1020, y - 11, 17, YELLOW if data["L"] else CYAN)
        center(
            c,
            f"{label} gives {middle}. Then {second} sends {data['L']} to L.",
            (848, 524),
            16,
            FOAM,
        )
        return
    if n == 8:
        # The AND silhouette shows two distinct inputs and one output.
        pg.draw.circle(c.screen, FOAM, (850, y), 52)
        c.box((786, y - 52, 64, 105), FOAM)
        c.box((790, y - 48, 60, 97), DEEP)
        pg.draw.circle(c.screen, DEEP, (850, y), 48)
    else:
        c.box((786, 350, 119, 118), SEA, FOAM)
    label = (
        "NOT",
        "AND",
        "OR",
        "XOR",
        "NAND",
        "Veto",
        "Adder",
        "Select",
        "MCU",
        "MCU",
        "Relay",
        "Store",
        "Toggle",
        "Count",
    )[n - 7]
    center(c, label, (844, y), 18, WHITE)
    for i, p in enumerate(inputs):
        row = y + (2 * i - len(inputs) + 1) * 26
        on = demo.bits[p]
        signal(709, 786, row, on, 0, 0.42)
        c.button(
            (593, row - 20, 116, 40),
            f"{p}     {on}",
            partial(demo.toggle, p),
            MINT if on else TILE,
            INK if on else WHITE,
        )
    beacons = [p for p in data if p.startswith("L")]
    for i, p in enumerate(beacons):
        row = y + (2 * i - len(beacons) + 1) * 29
        on = data[p]
        signal(900 if n == 8 else 905, 959, row, on, 0.50, 0.90)
        lamp(c, 983, row, on, phase >= 0.90)
        c.text(f"{p} = {on}", 1020, row - 11, 17, YELLOW if on else CYAN)
    if memory:
        c.button((593, 497, 116, 42), "Tick", demo.tick, GOLD, INK)
        now = "".join(str(demo.bits[p]) for p in ("Q1", "Q0") if p in demo.bits)
        after = "".join(str(data[p]) for p in ("D1", "D0") if p in data)
        present, future = ("Q1 Q0", "D1 D0") if n == 20 else ("Q0", "D0")
        center(c, f"{present} = {now}     Next   {future} = {after}", (908, 518), 16, FOAM)
        return
    if n == 7:
        note = f"A is {demo.bits['A']}. NOT flips it, so L is {data['L']}."
    elif n == 8:
        note = (
            "Both inputs are 1. The output is on."
            if data["L"]
            else "At least one input is 0. The output stays off."
        )
    else:
        note = (
            "Beacon on    •    Output is high (1)" if data["L"] else "Beacon off    •    Output is low (0)"
        )
    center(c, note, (848, 520), 17, FOAM)


def resistor(x, y, vertical=False):
    zig = [(-24, 0)] + [(k * 6, 7 * (-1) ** k) for k in range(-3, 4)] + [(24, 0)]
    if vertical:
        return [(x + dy, y + dx) for dx, dy in zig]
    return [(x + dx, y + dy) for dx, dy in zig]


def current_path(c, points, phase, active=True, *, arrow=None):
    pg.draw.lines(c.screen, FOAM if active else EDGE, False, points, 3)
    if active:
        # Pick a straight run for the still arrow so it doesn't point along a resistor zigzag.
        if c.reduced_motion and arrow:
            points = arrow
        pulse(c.screen, points, phase, steady=c.reduced_motion)


def draw_loop(c, n, alt, phase):
    center(c, "+", (623, 409), 25, SUN)
    center(c, "−", (1076, 409), 25, FOAM)
    # A single pulse splits at the fork. Only conducting branches carry it to the return.
    parallel = n == 4 or (n == 6 and alt)
    active = n in (2, 4, 6) or not alt
    current_path(c, [(642, 409), (689, 409)], phase / 0.10, active)
    current_path(c, [(1011, 409), (1058, 409)], (phase - 0.90) / 0.10, active)
    for lane in (381, 450) if parallel else (409,):
        draw_branch(c, n, alt, lane, phase)
    if parallel:
        for x in (689, 1011):
            pg.draw.circle(c.screen, SUN, (x, 409), 5)


def draw_branch(c, n, alt, lane, phase):
    switched = n == 3 or (n == 4 and lane == 381)
    on = not (alt and (n == 1 or switched))
    points = [(689, 409)]
    if lane != 409:
        points.append((689, lane))
    if switched:
        points.extend([(717, lane), (799, lane)])
    if n == 2:
        points.extend(resistor(751, lane))
        center(c, "100 Ω", (751, lane - 32), 16)
        if alt:
            points.extend(resistor(853, lane))
            center(c, "220 Ω", (853, lane - 32), 16)
    else:
        x = {1: 744, 3: 854, 4: 854, 6: 850}[n]
        points.extend(resistor(x, lane))
        if n == 6:
            center(c, "680 Ω", (x, lane - 25), 16)
    if lane != 409:
        points.append((1011, lane))
    points.append((1011, 409))
    current_path(c, points, (phase - 0.10) / 0.80, on, arrow=((968, lane), (1008, lane)))
    if switched:
        if not on:
            c.box((717, lane - 3, 82, 7), DEEP)
            pg.draw.line(c.screen, SUN, (717, lane), (799, lane - 32), 4)
        for x in (717, 799):
            pg.draw.circle(c.screen, FOAM, (x, lane), 6)
    if n != 6:
        lamp(c, 905 if n == 1 else 939, lane, on, 0.70 <= phase < 0.82, dim=n == 2 and alt)
    if n == 4:
        center(c, "1" if lane == 381 else "2", (939, lane), 15, INK if on else WHITE)


def strip_demo(c, demo, phase):
    """Show the same column orientation and five-hole groups as the playable board."""
    _, _, col, row = demo.contact
    joined = demo.bridge_column == col
    label = f"{ROWS[row]}{col + 1}"
    center(c, f"Tracing {label}", (685, 344), 16, SUN, True)
    center(c, "10 connected holes" if joined else "5 connected holes", (685, 381), 17, MINT)
    if joined:
        note = "The jumper joins A–E to F–J. Try a neighboring column."
    elif demo.alternate:
        note = f"The jumper only joins column {demo.bridge_column + 1}. This strip stays separate."
    else:
        note = "The center gap keeps A–E separate from F–J."
    wrap(c, note, (592, 407, 204, 80), 16, WHITE, 4)
    c.button(
        (592, 496, 183, 44), "Remove bridge" if demo.alternate else "Bridge gap", demo.bridge_gap, MINT, INK
    )

    def point(column, r):
        return 860 + (column - 2) * 35, 342 + r * 19 + (27 if r >= 5 else 0)

    pg.draw.rect(c.screen, "#b7b4a9", (815, 314, 294, 244), border_radius=9)
    pg.draw.rect(c.screen, "#eeeae0", (815, 310, 294, 244), border_radius=9)
    c.box((819, 431, 286, 19), "#d1cdc2")
    c.box((819, 430, 286, 2), "#bcb9ae")
    c.box((819, 450, 286, 2), "#fffdf3")
    first, last = (0, 9) if joined else (0, 4) if row < 5 else (5, 9)
    start, end = point(col, first), point(col, last)
    pg.draw.line(c.screen, "#78cfb6", start, end, 13)
    for r in range(10):
        center(c, ROWS[r].lower(), (832, point(col, r)[1]), 14, INK)
    for column in range(2, 9):
        x = point(column, 0)[0]
        center(c, column + 1, (x, 323), 14, INK, column == col)
        for r in range(10):
            h = hole(0, column, r)
            pos = point(column, r)
            if demo.connected(h):
                pg.draw.circle(c.screen, "#157660", pos, 8)
            else:
                c.box((pos[0] - 5, pos[1] - 5, 10, 10), "#b0aea3")
            c.box((pos[0] - 3, pos[1] - 3, 6, 6), INK)
            hit = pg.Rect(0, 0, 32, 19)
            hit.center = pos
            c.targets.append((hit, partial(demo.trace_hole, h)))
    if demo.alternate:
        a, b = point(demo.bridge_column, 4), point(demo.bridge_column, 5)
        for width, color in ((8, INK), (4, "#b93923")):
            pg.draw.line(c.screen, color, a, b, width)
        for tip in (a, b):
            pg.draw.circle(c.screen, INK, tip, 6)
            pg.draw.circle(c.screen, "#e06138", tip, 4)
    pulse(c.screen, [start, end], phase, CYAN, steady=c.reduced_motion, radius=6)
    pg.draw.circle(c.screen, "#a5520e", point(col, row), 11, 3)
    pg.draw.circle(c.screen, GOLD, point(col, row), 9, 2)


def passive_demo(c, demo, n, phase):
    if n == 0:
        strip_demo(c, demo, phase)
        return
    alt = int(demo.alternate)
    changes = (
        ("Reverse LED", "Flip back"),
        ("Add 220 Ω", "Remove 220 Ω"),
        ("Open switch", "Close switch"),
        ("Unplug lamp 1", "Restore lamp 1"),
        ("Try 2,000 ohms", "Try 1,000 ohms"),
        ("Add second path", "Use one path"),
    )
    c.button((592, 496, 183, 44), changes[n - 1][alt], demo.toggle, MINT, INK)
    if n == 5:
        # The meter senses the center tap without drawing current.
        points = [
            (682, 345),
            (733, 345),
            *resistor(733, 377, True),
            (733, 409),
            *resistor(733, 441, True),
            (733, 473),
            (682, 473),
        ]
        current_path(c, points, phase, arrow=points[:2])
        center(c, "5 V", (656, 345), 16, SUN)
        center(c, "0 V", (656, 473), 16, FOAM)
        center(c, "1 kΩ", (666, 377), 17)
        center(c, ("1 kΩ", "2 kΩ")[alt], (666, 441), 17)
        pg.draw.circle(c.screen, SUN, (733, 409), 5)
        pg.draw.line(c.screen, FOAM, (733, 409), (819, 409), 3)
        center(c, "M", (838, 409), 17, SUN)
        center(c, ("5 V × 1,000 / 2,000", "5 V × 2,000 / 3,000")[alt], (963, 408), 17)
        note = ("Meter reads 2.50 V", "Meter reads 3.33 V")[alt]
    else:
        draw_loop(c, n, alt, phase)
        if n == 1:
            for x, pin in zip((853, 957), ("AK", "KA")[alt]):
                center(c, pin, (x, 382), 18, SUN)
            center(c, ("Forward", "Reversed")[alt], (905, 455), 16, MUTED)
        elif n == 2:
            center(c, ("3.2 V / 100 Ω", "3.2 V / (100 + 220) Ω")[alt], (848, 462), 17, SUN)
        note = {
            1: ("Lamp on", "Lamp off"),
            2: ("32 mA", "10 mA"),
            3: ("Lamp on", "Lamp off"),
            4: ("Both lamps on", "Only lamp 2 is on"),
            6: ("680 Ω", "680 Ω / 2 = 340 Ω"),
        }[n][alt]
    center(c, note, (945, 517), 17, FOAM)


# These are trainer pin names. No physical package numbering or part ratings apply.
PAPER, PRINT, RUBY, RULE, TINT = "#fffefa", "#202e3b", "#ab2036", "#b9c5cb", "#edf1f3"


def pin_row(module):
    """Module, receiving contacts, driving contacts and a compact function."""
    pins = module.pins
    if module.op:
        out = pins[-1]
        terms = pins[:-1]
        expr = {
            "COPY": "Copies I",
            "MASK": "I AND NOT J",
            "NOT": f"NOT {terms[0]}",
        }.get(module.op, f" {module.op} ".join(terms))
        return module.label, "  ".join(terms), out, expr
    if pins[0].startswith("D"):
        return module.label, pins[0], pins[1], f"Stores {pins[0]} on Tick"
    if module.led:
        return module.label, "  ".join(pins), "–", "Anode / cathode"
    if module.ohms:
        return module.label, "  ".join(pins), "–", "Limits current"
    return module.label, "–", "  ".join(pins), "Switch sets 0 or 1"


def pin_diagram(game, top):
    """Try one part in isolation without changing the lesson, board or target table."""
    c, module = game.c, game.sheet_module
    name, incoming, outgoing, _ = pin_row(module)
    passive = bool(module.led or module.ohms)
    memory = module.pins[0].startswith("D")
    buttons = module.label.startswith("Button")
    pins = module.pins if buttons else module.pins[:-1]
    inputs = [p for p in pins if p not in ("V", "G")]
    bits = tuple(map(int, f"{game.pin_setting:0{len(inputs)}b}"))
    values = dict(zip(inputs, bits))
    if module.op:
        values[module.pins[-1]] = int(FUNCTIONS[module.op](bits))
    if memory:
        values[module.pins[-1]] = game.pin_stored
    if passive:
        incoming, outgoing = module.pins
    live = not passive or game.pin_setting == 0
    phase = ((game.now - game.pin_started) / 2.4) % 1

    def change():
        game.pin_setting = (game.pin_setting + 1) % (2 ** len(inputs))
        game.pin_started = game.now

    def tick():
        game.pin_stored = bits[0]
        game.pin_started = game.now

    label = "Next input"
    if passive:
        label = "Open path" if live else "Close path"
    if memory:
        label = "Toggle D"
        c.button((463, top - 51, 81, 33), "Tick", tick, GOLD, INK)
    c.button((558, top - 51, 151, 33), label, change, SEA, WHITE)
    c.box((202, top, 158, 116), TINT, PRINT)
    center(c, name, (281, top + 24), 15, PRINT, True)
    state = bits if buttons else (live if passive else values[module.pins[-1]],)
    image = pixel_part(module, state, 2)
    c.screen.blit(image, image.get_rect(center=(281, top + 58)))
    if passive:
        caption = "Current flows" if live else "Open circuit"
    else:
        caption = "1 high   /   0 low"
    center(c, caption, (281, top + 94), 15, PRINT)
    for labels, edge, direction in ((incoming.split(), 202, -1), (outgoing.split(), 360, 1)):
        if labels == ["–"]:
            continue
        for j, pin in enumerate(labels):
            y = top + round(116 * (j + 1) / (len(labels) + 1))
            x = edge + direction * 45
            start, end = sorted((x, edge))
            pg.draw.line(c.screen, PRINT, (start, y), (end, y), 3)
            pg.draw.circle(c.screen, RUBY, (x, y), 4)
            label = pin
            if not passive and pin in values:
                label = f"{pin}={values[pin]}"
            center(c, label, (x + direction * 28, y), 15, PRINT)
            if passive or pin in ("V", "G"):
                continue
            color = YELLOW if values[pin] else CYAN
            # Q holds its stored value independently of D until the player ticks.
            stage = phase if buttons or memory else (phase * 2 - int(direction > 0))
            pulse(c.screen, [(start, y), (end, y)], stage, color, steady=c.reduced_motion, radius=6)
    if passive and live:
        y = top + 58
        # Draw after both leads so the moving dot stays visible on its way out.
        start = 360 if c.reduced_motion else 157
        pulse(c.screen, [(start, y), (405, y)], phase, steady=c.reduced_motion, radius=6)


def module_notes(module):
    if module.op:
        return {
            "MASK": "V takes power from +. G returns to the minus rail. E copies I while J is 0. A high J forces E to 0.",
            "COPY": "V takes power from +. G returns to the minus rail. E copies input I whenever the MCU has power.",
            "NOT": "The output is high when the input is low, and low when the input is high. Power is built in.",
            "AND": "Both inputs must be high for a high output. Either low input turns the output off. Power is built in.",
            "OR": "One or both inputs high gives a high output. Only two low inputs give a low output. Power is built in.",
            "XOR": "Different inputs give a high output. Matching inputs give a low output. Power is built in.",
        }[module.op]
    if module.pins[0].startswith("D"):
        d, q = module.pins
        return f"{q} holds the stored bit. Tick copies {d} into {q}. The clock and power are built in."
    if module.led:
        a, k = module.pins
        return f"{a} is the anode. {k} is the cathode. Run from a signal through the LED and a separate resistor to minus."
    if module.ohms:
        return (
            "A resistor limits current. Use one per LED. Either end can face the LED, on either side of it."
        )
    return "Each button sends 0 or 1 from its amber output. One output can feed several inputs. Keep outputs separate."


def draw_datasheet(game):
    """A single page for the current challenge, independent of the live test."""
    c, level = game.c, game.level
    c.box((65, 22, 1150, 740), PAPER)
    c.box((65, 22, 1150, 8), RUBY)
    c.text("SIGNAL ISLAND    /    TRAINING MODULES", 98, 48, 15, RUBY, True)
    c.text(f"SI-{game.number:02}     •     1 / 1", 871, 49, 16, PRINT)
    c.button((1031, 44, 150, 39), "Back", game.back)
    c.text(TOPICS[game.number][0], 97, 81, 28, PRINT)
    wrap(c, level.goal, (478, 85, 704, 40), 16, PRINT, 2)
    c.box((98, 128, 1084, 2), RUBY)
    c.text("1    Pin functions", 98, 145, 15, RUBY, True)
    c.text("Click a row to see its pinout", 481, 145, 15, PRINT)
    c.text("3    Target function table", 742, 145, 15, RUBY, True)
    columns = (108, 274, 412, 513)
    pin_rows = [("Module", "In / power", "Out", "Function"), *map(pin_row, level.modules)]
    height = min(32, 288 // len(pin_rows))
    for j, row in enumerate(pin_rows):
        y = 180 + j * height
        c.box((98, y, 614, height), PRINT if not j else (TINT if j % 2 else PAPER))
        if j:
            module = level.modules[j - 1]
            rect = pg.Rect(98, y, 614, height)
            c.targets.append((rect, partial(game.select_pin_demo, module)))
            if module is game.sheet_module:
                c.box(rect, "#d5ebf4")
                c.box((98, y, 5, height), EDGE)
            elif rect.collidepoint(game.pointer):
                pg.draw.rect(c.screen, EDGE, rect, 1)
        for x, label in zip(columns, row):
            c.text(label, x, y + (height - 19) // 2, 15, WHITE if not j else PRINT)
    end = 180 + len(pin_rows) * height
    c.box((98, end, 614, 1), RULE)
    top = end + 65
    c.text("2    Pin demo   ·   practice only", 98, end + 23, 15, RUBY, True)
    pin_diagram(game, top)
    wrap(c, module_notes(game.sheet_module), (467, top, 243, 136), 16, PRINT, 3)

    inputs = level.inputs.split()
    settings = game.example.bits if game.sheet_return == "lesson" else game.bits
    current = "".join(str(settings[k]) for k in inputs)
    labels = [*inputs, *level.outputs]
    step = min(41, 409 // len(level.table))
    w = 440 / len(labels)
    divider = 742 + round(w * len(inputs))
    c.box((742, 180, 440, 31), PRINT)
    for j, text in enumerate(labels):
        center(c, text, (742 + round((j + 0.5) * w), 195), 15, WHITE)
    for index, row in enumerate(level.table):
        y = 211 + step * index
        bits = f"{index:0{len(inputs)}b}"
        c.box((742, y, 440, step), TINT if index % 2 == 0 else PAPER)
        if bits == current:
            c.box((742, y, 440, step), "#ffebc0")
            c.box((742, y, 5, step), RUBY)
        for j, bit in enumerate(bits + row):
            center(
                c, bit, (742 + round((j + 0.5) * w), y + step // 2), 16, PRINT if j < len(inputs) else RUBY
            )
    end_table = 211 + step * len(level.table)
    c.box((divider, 211, 2, end_table - 211), RULE)
    c.box((742, end_table, 440, 1), RULE)
    note = "Black shows button settings. Red shows the expected beacon values. 0 is low and 1 is high."
    if game.number == 13:
        note = "Read L1 first, then L0. L1 counts twos and L0 counts ones. Binary 10 means two crates."
    elif "Q0" in level.pins:
        note = "Black shows inputs and current Q. Red shows lights and D. All Q bits take their D values together on Tick."
    wrap(c, note, (742, end_table + 11, 440, 80), 15, PRINT, 3)
    c.box((98, 704, 1084, 2), RUBY)
    c.text(
        "Signal Island trainer pins only. Use the manufacturer's pinout for a physical chip.",
        98,
        720,
        15,
        PRINT,
    )
    c.box((849, 721, 21, 16), "#ffebc0")
    source = "example" if game.sheet_return == "lesson" else "board"
    c.text(f"Highlighted row follows the {source}", 882, 719, 15, PRINT)
