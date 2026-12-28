"""Help the crew trace actual dock calls and compare the ferry's safe test rows."""

from dataclasses import dataclass

import pygame as pg

from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.island.gate_display import TRACE, gate_feed_warning
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_branches import miniature
from battery_quest.island.island_levels import Module
from battery_quest.island.island_pulse import LOW_TRACE, YELLOW, pulse
from battery_quest.island.island_troubleshooting import checked_contact
from battery_quest.island.practice_choice import choose, draw_choice


CHECK = "Choose Check circuit, then Explain, to see where to trace."
EXAMPLES = (4, 5, 1)  # A call, a call with permission, and permission alone.
CHOICES = tuple(pg.Rect(104 + 272 * i, 505, 255, 55) for i in range(4))
LABELS = ("Your board", "Call only", "Call + permit", "Permit only")
NAMES = {"A": "Dock A", "B": "Dock B", "C": "Permit C", "O": "OR output", "P": "AND output",
         "+": "5 V rail", "-": "0 V rail", "?": "Shared strip"}


@dataclass(frozen=True)
class GateReading:
    sources: tuple
    inputs: tuple
    output: int | None
    supplied: bool


@dataclass(frozen=True)
class FerryReading:
    state: str
    bits: tuple = (None, None, None)
    calls: GateReading | None = None
    permit: GateReading | None = None
    lamp: Module | None = None
    resistor: Module | None = None
    lamp_source: str | None = None
    lamp_first: bool | None = None
    lit: bool = False
    custom: bool = False
    missing: tuple = ()


def terminal_source(circuit, pin):
    """Identify a real driver or a directly wired terminal that is still undriven."""
    if pin is None:
        return None
    node = circuit.nodes[pin]
    if driver := circuit.signal_source(node):
        return driver
    attached = tuple(p for p in circuit.lesson.drivers if circuit.nodes.get(p) == node)
    if attached:
        return attached[0] if len(attached) == 1 else "?"


def observe_ferry(circuit, row):
    """The written truth table never fills in a floating terminal or predicts the real lamp."""
    if circuit.short:
        return FerryReading("short")
    nodes = circuit.nodes
    levels = row.levels if row else {}
    bits = tuple(levels.get(p) for p in "ABC")
    gates = {m.pins[-1]: m for m in circuit.blocks}
    custom = bool(gates.keys() - {"O", "P"})

    def stage(pin):
        module = gates.get(pin)
        if module is None:
            return None
        inputs = module.pins[:-1]
        supplied = all(nodes[p] == nodes[rail] for p, rail in module.supply)
        return GateReading(tuple(terminal_source(circuit, p) for p in inputs),
                           tuple(levels.get(p) for p in inputs), levels.get(pin) if supplied else None, supplied)

    calls, permit = stage("O"), stage("P")
    lamp = next((m for m in circuit.parts if m.led), None)
    resistor = next((m for m in circuit.parts if m.ohms), None)
    feed = circuit.led_feed(lamp.pins) if lamp else None
    source = terminal_source(circuit, feed)
    lamp_first = feed == "L" if source is not None else None
    lit = bool(row and "L" in row.lit and "L" not in row.unprotected)
    missing = tuple((pin, rail) for pin, rail in circuit.required_rails.items() if nodes[pin] != nodes[rail])
    if circuit.bare_leds:
        state = "bypass"
    elif not circuit.error:
        state = "ready"
    elif any(circuit.lesson.required(m) and m.pins[0] not in nodes for m in circuit.lesson.modules):
        state = "parts"
    elif missing:
        state = "power"
    elif custom:
        state = "wiring"
    elif not (calls and permit):
        state = "parts"
    elif set(calls.sources) != {"A", "B"} or set(permit.sources) != {"O", "C"}:
        state = "signal"
    elif source != "P":
        state = "load"
    else:
        state = "wiring"
    return FerryReading(state, bits, calls, permit, lamp, resistor, source, lamp_first, lit, custom, missing)


def ferry_lines(game, reading, number):
    state = reading.state
    check = "Choose Explain to trace the marked connection." if checked_contact(game) else CHECK
    if state == "short":
        return ("Two sources share a strip. Separate the conflicting connection before testing.", check)
    if game.moving_wire or game.moving is not None:
        return "Finish the move to see what changed.", "On the board, Esc puts it back."
    if state == "bypass":
        return ("The ferry lantern has a path that skips the 330 Ω resistor.",
                "Trace from the lamp toward the signal and back to ground. Which route goes around the resistor?")
    if state == "power":
        # Advise about one part at a time, using its real required feeds.
        clue = game.power_clue
        pin = clue.pin if clue else reading.missing[0][0]
        part = next((m for m in game.circuit.parts if m.power == pin or m.ground == pin), None)
        rails = {pin, part.power, part.ground} if part else {pin}
        missing = tuple(pair for pair in reading.missing if pair[0] in rails)
        if warning := gate_feed_warning(game.circuit, game.evaluate_wiring, missing):
            return warning, check
        if clue:
            return clue.question, clue.follow_up
        return "A button or gate is missing its supply.", "Trace its power path before following the signals."
    if state == "parts":
        return ("Look in Parts for the buttons, gates, lantern and striped resistor.",
                "First combine the two dock calls. Then check that the captain also gives permission.")
    if state == "signal":
        if set(reading.calls.sources) != {"A", "B"}:
            return "OR listens for either dock. Trace the two calls.", (
                "Can each dock reach its own input?" if number == 1 else "Check where each OR input gets its signal."
            )
        return "The dock calls reach OR. What reaches the next gate?", (
            "The ferry needs a call and the captain’s permission at the same time." if number == 1
            else "Follow the call result and the permit. Look for an input with no signal or the wrong source."
        )
    if state == "load":
        note = ("Trace the lantern’s signal and its return through the resistor." if reading.lamp_source is None
                else "The lantern gets its signal from a different source. Follow its path back.")
        return note, "The 330 Ω resistor can sit on either side of the lantern in the same path."
    if state == "ready":
        return "Both conditions decide when the lantern lights.", "Open Task help for examples, or choose Check circuit."
    return "Trace which source reaches each stage and what drives the lantern.", check


def ferry_hint(game, number=1, *, task=False):
    actual = observe_ferry(game.circuit, game.live)
    lines = ferry_lines(game, actual, number)
    drawing = actual.state != "short" and not game.moving_wire and game.moving is None
    views = (actual,)
    if task:
        if pause := game.input_pause:
            lines = ("Choose Done. " + pause,)
            drawing = False
        else:
            lines = ("Try the examples here. Choose Done to return to your board and Check circuit.",)
            views += tuple(observe_ferry(game.circuit, game.circuit.rows[i]) for i in EXAMPLES)
    return FerryHint(lines, views, task, drawing)


@dataclass
class FerryHint:
    lines: tuple
    views: tuple
    task: bool
    drawing: bool
    selected: int = 0

    @property
    def reading(self):
        return self.views[self.selected]

    @property
    def state(self):
        return self.reading.state

    @property
    def interactive(self):
        return len(self.views) > 1

    def event(self, c, page, event):
        if not self.interactive or not self.drawing or page != 0:
            return False
        if (index := choose(event, CHOICES)) is None:
            return False
        self.selected = index
        c.press(CHOICES[index].center)
        return True

    def reply(self):
        if not self.selected:
            return Reaction("Your current switches. Choose Done, then Check circuit.")
        note = (
            "",
            "Dock A calls. The lantern stays dark without permission.",
            "Dock A calls and the captain gives permission. The lantern lights.",
            "Permission only. The lantern stays dark until a dock calls.",
        )[self.selected]
        return Reaction(note + " Your switches stay put.")

    def draw(self, c, page, age):
        if not self.drawing or page != (0 if self.task else 1):
            return False
        r = self.reading
        c.box((74, 63, 1132, 523), DEEP, MINT)
        c.box((82, 71, 1116, 507), SEA, EDGE)
        center(c, "Ferry bell", (640, 104), 33, SUN, True)
        if self.interactive:
            center(c, "Practice view" if self.selected else "Your board", (1046, 106), 22, MINT)
        for i, (pin, bit) in enumerate(zip("ABC", r.bits, strict=True)):
            rect = pg.Rect(104 + 365 * i, 146, 342, 88)
            c.box(rect, DEEP, EDGE)
            center(c, NAMES[pin], (rect.x + 100, rect.centery), 26, WHITE)
            center(c, "OPEN" if bit is None else f"{bit}   ({bit * 5} V)", (rect.x + 252, rect.centery), 27, TRACE[bit])
        calls, permit, lamp = (pg.Rect(x, 249, 342, 227) for x in (104, 469, 834))
        if r.custom:
            a, b, c_bit = r.bits
            call = a | b if a is not None and b is not None else None
            allowed = call & c_bit if call is not None and c_bit is not None else None
            draw_goal(c, calls, "Goal · A or B", "At least one dock calls", call)
            draw_goal(c, permit, "Goal · Call + permit", "Both must be 1", allowed)
        else:
            draw_gate(c, calls, "OR · Any dock", r.calls)
            draw_gate(c, permit, "AND · Needs both", r.permit)
        draw_lamp(c, lamp, r, age)
        if self.interactive:
            for i, (rect, label) in enumerate(zip(CHOICES, LABELS, strict=True)):
                if i == self.selected:
                    draw_choice(c, rect, i + 1, label, MINT)
                else:
                    draw_choice(c, rect, i + 1, label)
        return True


def draw_goal(c, rect, title, rule, bit):
    c.box(rect, DEEP, EDGE)
    center(c, title, (rect.centerx, rect.y + 30), 27, SUN)
    center(c, rule, (rect.centerx, rect.y + 89), 24, FOAM)
    center(c, "?" if bit is None else bit, (rect.centerx, rect.y + 157), 38, TRACE[bit], True)


def draw_gate(c, rect, title, gate):
    c.box(rect, DEEP, EDGE)
    center(c, title, (rect.centerx, rect.y + 30), 27, SUN)
    if gate is None:
        center(c, "Gate in Parts", rect.center, 25, FOAM)
        return
    for i, (source, bit) in enumerate(zip(gate.sources, gate.inputs, strict=True)):
        y = rect.y + 81 + i * 43
        c.box((rect.x + 20, y - 17, rect.w - 40, 36), SEA)
        label = NAMES.get(source, source) if source else "No source"
        c.text(label, rect.x + 36, y - 14, 24, WHITE)
        center(c, "?" if bit is None else bit, (rect.right - 49, y), 27, TRACE[bit])
    if not gate.supplied:
        status = "Needs power"
    elif gate.output is None:
        status = "Output open"
    else:
        status = f"Sends {gate.output}"
    center(c, status, (rect.centerx, rect.bottom - 44), 28, TRACE[gate.output])


def draw_lamp(c, rect, reading, age):
    c.box(rect, DEEP, EDGE)
    x, y = rect.centerx, rect.y + 129
    center(c, "Ferry lantern", (x, rect.y + 30), 27, SUN)
    if reading.state == "bypass":
        center(c, "Resistor bypass", (x, y), 27, GOLD)
        return
    if reading.lamp is None:
        center(c, "Lantern in Parts", (x, y), 25, FOAM)
        return
    center(c, "ON" if reading.lit else "OFF", (x, rect.y + 77), 29, MINT if reading.lit else FOAM)
    if reading.lamp_first is None:
        center(c, "Trace its path to 0 V", (x, rect.bottom - 48), 23, GOLD)
        return
    path = ((rect.x + 33, y), (rect.right - 33, y))
    pg.draw.line(c.screen, YELLOW if reading.lit else LOW_TRACE, *path, 5)
    if reading.lit:
        trace = (path[0], (rect.x + 81, y)) if c.reduced_motion else path
        pulse(c.screen, trace, (age % 1.8) / 1.65, steady=c.reduced_motion, radius=5)
    parts = (reading.lamp, reading.resistor) if reading.lamp_first else (reading.resistor, reading.lamp)
    for dx, part in zip((-63, 63), parts, strict=True):
        image = pg.transform.scale_by(miniature(part, True, reading.lit), 3 if part.led else 1.5)
        c.screen.blit(image, image.get_rect(center=(x + dx, y)))
    label = NAMES.get(reading.lamp_source, reading.lamp_source)
    center(c, f"{label} to 0 V  ·  330 Ω", (x, rect.bottom - 38), 22, FOAM)
