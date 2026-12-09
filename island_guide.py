"""Tralalero Tralala's free lessons and one-page references for the Signal Island trainer."""

from functools import partial

import pygame as pg

from console import GOLD, INK, MINT, MUTED, TILE, WHITE
from island_art import DEEP, EDGE, FOAM, GUIDE, SEA, SUN, center, shark, wrap

# The example uses the level's own specification, never the player's wires.
# Each prompt describes an experiment, without prescribing a wiring route.
TOPICS = (
    (
        "Breadboard strips",
        "A breadboard hides metal clips under the holes. Five holes in a numbered column share a clip. The center gap separates the two sides. A jumper joins separate clips.",
        "Bridge the gap and watch which holes share a connection.",
    ),
    (
        "LED polarity",
        "An LED is a light-emitting diode. It lights when current flows from its anode (A) to its cathode (K). Put a resistor anywhere in that path to limit the current.",
        "Reverse the LED in this protected circuit. Does it still light?",
    ),
    (
        "Limiting current",
        "A resistor limits current. Divide the voltage across it by its resistance in ohms to get current in amps. In series, the same current flows through the resistor and the LED.",
        "The example leaves 3.2 V across the resistors. Start with 100 Ω, then add 220 Ω in series. What happens to the current?",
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
        "Keep the top resistor at 1,000 ohms. Change the bottom one.",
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
        if name is None:
            self.alternate = not self.alternate
            return
        self.bits[name] ^= 1
        self.advance()

    def tick(self):
        self.changed = True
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
    c.box((104, 74, 1072, 636), SEA, FOAM)
    c.box((105, 75, 1070, 6), MINT)
    c.text(GUIDE.upper(), 142, 111, 16, MINT, True)
    label = f"Level {n}    /    {game.level.title}" if n else f"Tutorial    /    {game.level.title}"
    c.text(label, 453, 108, 17, FOAM)
    c.text("No star cost", 1017, 108, 16, SUN)
    c.text(title, 142, 161, 23, SUN, True)
    shark(c, 326, 362, 190, game.now)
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
    if demo.bits:
        digital_demo(c, demo, n)
    else:
        passive_demo(c, demo, n)
    skip_button(c, game.back)
    if demo.bits:
        c.button((559, 621, 198, 49), "Mini datasheet", game.datasheet, FOAM, INK)
    if demo.changed and demo.step >= len(GATE_STEPS.get(n, ())):
        c.button((891, 621, 246, 49), "Go to board   >", game.back, MINT, INK)
    else:
        center(c, "Follow the steps or skip", (1004, 645), 16, MUTED)


def lamp(c, x, y, on):
    pg.draw.circle(c.screen, "#264e58" if on else TILE, (x, y), 24)
    pg.draw.circle(c.screen, SUN if on else EDGE, (x, y), 17)
    pg.draw.circle(c.screen, WHITE if on else MUTED, (x - 5, y - 6), 4)


def digital_demo(c, demo, n):
    data = demo.result
    memory = "Q0" in demo.bits
    inputs = [p for p in demo.bits if not p.startswith("Q")]
    y = 409
    # The AND silhouette shows the two distinct inputs and its single output.
    if n in (9, 10, 11):
        # Show two real stages and the intermediate result for three-input gates.
        a, b = demo.bits["A"], demo.bits["B"]
        middle = {9: a | b, 10: a ^ b, 11: a & b}[n]
        label = {9: "OR", 10: "XOR", 11: "AND"}[n]
        for j, p in enumerate(inputs):
            y0 = y + (2 * j - len(inputs) + 1) * 26
            on = demo.bits[p]
            end = 836 if j == 2 else 742
            c.box((709, y0 - 2, end - 709, 4), MINT if on else EDGE)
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
        c.box((808, top - 2, 28, 4), MINT if middle else EDGE)
        center(c, str(middle), (821, top - 17), 16, SUN)
        c.box((836, top - 15, 76, 111 if n != 11 else 45), SEA, FOAM)
        center(c, label if n != 11 else "NOT", (874, top + 38 if n != 11 else top + 7), 17)
        c.box((912, y - 2, 57, 4), SUN if data["L"] else EDGE)
        lamp(c, 983, y, data["L"])
        c.text(f"L = {data['L']}", 1020, y - 11, 17, SUN)
        center(
            c,
            f"A and B give {middle} at the first gate. The final result is {data['L']}.",
            (848, 524),
            16,
            FOAM,
        )
        return
    if n == 8:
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
        c.box((709, row - 2, 77, 4), MINT if on else EDGE)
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
        c.box((902, row - 2, 79, 4), SUN if on else EDGE)
        lamp(c, 983, row, on)
        c.text(f"{p} = {on}", 1020, row - 11, 17, SUN if on else MUTED)
    if memory:
        c.button((593, 497, 116, 42), "Tick", demo.tick, GOLD, INK)
        now = "".join(str(demo.bits[p]) for p in ("Q1", "Q0") if p in demo.bits)
        after = "".join(str(data[p]) for p in ("D1", "D0") if p in data)
        present, future = ("Q1 Q0", "D1 D0") if n == 20 else ("Q0", "D0")
        center(c, f"{present} = {now}     Next   {future} = {after}", (908, 518), 16, FOAM)
        return
    if n == 13:
        note = f"Binary {data['L1']}{data['L0']}    •    {data['L1']} × 2 + {data['L0']} × 1 = {data['L1'] * 2 + data['L0']}"
    elif n == 7:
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


def passive_demo(c, demo, n):
    alt = int(demo.alternate)
    changes = (
        ("Bridge gap", "Remove bridge"),
        ("Reverse LED", "Flip back"),
        ("Add 220 Ω", "Remove 220 Ω"),
        ("Open switch", "Close switch"),
        ("Unplug lamp 1", "Restore lamp 1"),
        ("Try 2,000 ohms", "Try 1,000 ohms"),
        ("Add second path", "Use one path"),
    )
    c.button((592, 496, 183, 44), changes[n][alt], demo.toggle, MINT, INK)
    if n == 0:
        for i in range(10):
            x = 623 + i * 45 + 40 * (i >= 5)
            col = MINT if i < 5 or alt else EDGE
            pg.draw.circle(c.screen, col, (x, 412), 15)
            pg.draw.circle(c.screen, DEEP, (x, 412), 8)
            center(c, "ABCDEFGHIJ"[i], (x, 452), 15, WHITE)
        if alt:
            pg.draw.lines(c.screen, SUN, False, [(803, 412), (803, 372), (888, 372), (888, 412)], 4)
        note = ("Two separate strips", "All ten holes connected")[alt]
    elif n in (1, 3, 4):
        center(c, "+", (640, 410), 25, SUN)
        center(c, "−", (1056, 410), 25, FOAM)
        pg.draw.line(c.screen, FOAM, (661, 410), (1035, 410), 3)
        # The drawing also shows the separate current-limiting resistors.
        for lane in (410, 465) if n == 4 else (410,):
            pos = 732 if n == 1 else 862
            c.box((pos - 28, lane - 4, 56, 9), DEEP)
            pg.draw.lines(
                c.screen,
                SUN,
                False,
                [(pos - 28, lane)]
                + [(pos + j * 7, lane + 7 * (-1) ** j) for j in range(-3, 4)]
                + [(pos + 28, lane)],
                3,
            )
        if n == 1:
            lamp(c, 848, 410, not alt)
            for x, pin in zip((796, 900), ("AK", "KA")[alt]):
                center(c, pin, (x, 383), 18, SUN)
            center(c, ("Forward", "Reversed")[alt], (848, 456), 16, MUTED)
        if n in (3, 4):
            c.box((725, 404, 89, 12), DEEP)
            pg.draw.line(c.screen, SUN, (725, 410), (814, 410 - 37 * alt), 4)
            for x in (725, 814):
                pg.draw.circle(c.screen, FOAM, (x, 410), 6)
            lamp(c, 923, 410, not alt)
        if n == 4:
            pg.draw.lines(c.screen, FOAM, False, [(685, 410), (685, 465), (834, 465)], 3)
            pg.draw.lines(c.screen, FOAM, False, [(890, 465), (1001, 465), (1001, 410)], 3)
            lamp(c, 923, 465, True)
            for y, name in ((410, "1"), (465, "2")):
                center(c, name, (923, y), 15, INK if y == 465 or not alt else WHITE)
        note = ("Lamp on", "Lamp off")[alt] if n != 4 else ("Both lamps on", "Only lamp 2 is on")[alt]
    else:
        formula, note = {
            2: (("3.2 V  /  100 Ω", "3.2 V  /  (100 + 220) Ω")[alt], ("32 mA", "10 mA")[alt]),
            5: (
                ("5 V  ×  1,000 / 2,000", "5 V  ×  2,000 / 3,000")[alt],
                ("Meter reads 2.50 V", "Meter reads 3.33 V")[alt],
            ),
            6: (("680 ohms", "680 ohms  /  2")[alt], ("680 ohms", "340 ohms")[alt]),
        }[n]
        center(c, formula, (848, 388), 22, SUN)
        c.box((640, 435, 416, 14), EDGE)
        fraction = {2: (1, 10 / 32), 5: (0.5, 2 / 3), 6: (1, 0.5)}[n][alt]
        c.box((640, 435, round(416 * fraction), 14), MINT)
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


def pin_diagram(c, module, top):
    """Show the selected block with its inputs on the left."""
    name, incoming, outgoing, _ = pin_row(module)
    c.box((202, top, 158, 116), PAPER, PRINT)
    center(c, name, (281, top + 58), 15, PRINT, True)
    for labels, edge, direction in ((incoming.split(), 202, -1), (outgoing.split(), 360, 1)):
        if labels == ["–"]:
            continue
        for j, pin in enumerate(labels):
            y = top + round(116 * (j + 1) / (len(labels) + 1))
            x = edge + direction * 55
            pg.draw.line(c.screen, PRINT, (edge, y), (x, y), 2)
            pg.draw.circle(c.screen, RUBY, (x, y), 4)
            center(c, pin, (x + direction * 23, y), 16, PRINT)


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
            c.targets.append((rect, partial(setattr, game, "sheet_module", module)))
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
    c.text("2    Functional pinout", 98, end + 23, 15, RUBY, True)
    pin_diagram(c, game.sheet_module, top)
    wrap(c, module_notes(game.sheet_module), (467, top, 243, 136), 16, PRINT, 3)
    if top + 230 < 700:
        wrap(c, level.goal, (98, top + 153, 600, 74), 17, PRINT, 3)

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
    if "Q0" in level.pins:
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
