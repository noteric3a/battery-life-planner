"""Show Echo station's real voltages, feedback and load path on demand."""

from dataclasses import dataclass
from functools import lru_cache
from math import isclose

import pygame as pg

from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.common.wiring import strip
from battery_quest.island.balance_hint import resistor_art, value_label
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_levels import Module
from battery_quest.island.island_meter import PROBES, Amplifier, lead_voltages, meter
from battery_quest.island.island_pulse import LOW_TRACE, YELLOW, pulse
from battery_quest.island.tide_hint import divider_midpoint


CHECK = "Choose Check circuit, then Explain, to find the connection to trace."
LEFT = pg.Rect(91, 123, 650, 446)
RIGHT = pg.Rect(757, 123, 431, 446)
RAILS = {"+": "+5 V", "-": "0 V", "Z": "−5 V", None: "No rail"}


@dataclass(frozen=True)
class EchoReading:
    state: str
    input_voltage: float | None = None
    output_voltage: float | None = None
    ground_voltage: float | None = None
    difference: float | None = None
    amp: Amplifier | None = None
    load: Module | None = None
    load_ends: tuple = (False, False)
    load_current: float | None = None
    meter_position: str = "In Parts"


@lru_cache(maxsize=4)
def observe_echo(circuit):
    """Fit the diagram to actual nets, even when the voltages happen to match."""
    if circuit.short:
        return EchoReading("short")
    nodes = circuit.nodes
    leads = lead_voltages(circuit, PROBES[25][1])
    output, signal = (lead[0] if lead is not None else None for lead in leads or (None, None))
    diff = output - signal if output is not None and signal is not None else None
    ground_reading = meter(circuit)
    ground_voltage = ground_reading[0] if ground_reading is not None else None
    if "6" not in nodes:
        return EchoReading("parts", ground_voltage=ground_voltage,
                           meter_position="Placed" if "M" in nodes else "In Parts")
    amp = Amplifier.observe(circuit, leads)
    ground, out, inp = (nodes[p] for p in ("-", "6", "3"))
    clamped = out in (ground, nodes["+"], nodes.get("Z"))
    load = next((part for part in circuit.parts if "U1" in part.pins), None)
    load_nodes = {nodes[pin] for pin in load.pins} if load else set()
    load_ends = (out in load_nodes, ground in load_nodes)
    driven = amp.following and not clamped
    current = 1000 * output / load.ohms if driven and all(load_ends) and output is not None else None
    sense = nodes.get("M")
    if sense == out:
        meter_position = "On output"
    elif sense == inp:
        meter_position = "On input"
    else:
        meter_position = "Off output" if sense is not None else "In Parts"
    if not all(amp.paths[:2]):
        state = "power"
    elif not amp.paths[2]:
        state = "feedback"
    elif clamped:
        state = "wiring"
    elif signal is None or inp != divider_midpoint(circuit) or not isclose(signal, 2.5, abs_tol=1e-6):
        state = "input"
    elif meter_position != "On output":
        state = "meter"
    elif not all(load_ends):
        state = "load"
    else:
        state = "wiring" if circuit.error else "correct"
    return EchoReading(state, signal, output, ground_voltage, diff, amp, load, load_ends, current, meter_position)


def echo_lines(reading, number, recorded):
    state = reading.state
    if state == "parts":
        return "The amplifier is still in Parts.", "Place it to see the supply, input and output connections here."
    if state == "power":
        if reading.amp.negative == "-":
            return ("The negative supply touches the blue 0 V rail.",
                    "Look for the separate −5 V source. The load still returns to 0 V.")
        return ("Check the amplifier’s two supplies.",
                "It needs both +5 V and −5 V to drive its output.")
    if state == "feedback":
        if "3" in reading.amp.feedback:
            return ("The output shares a wire with the + input.",
                    "Trace the feedback loop. The − input needs the output, and the + input needs the divider.")
        clue = ("The loop tells the amplifier how its output compares with the input." if number == 1
                else "Follow the output back to the − input to close the loop.")
        return "The feedback loop is open. The amplifier isn’t driving the output.", clue
    if state == "input":
        signal = reading.input_voltage
        first = "The + input is open." if signal is None else f"The + input reads {value_label(signal)}."
        return first, "Trace the two equal resistors between 5 V and ground. The middle should read 2.50 V."
    if state == "meter":
        first = "Place the lab meter from Parts." if reading.meter_position == "In Parts" else "M is off the output."
        return first, "The meter needs to sense the output, even when it matches the input voltage."
    if state == "load":
        first = f"The output matches at {value_label(reading.output_voltage)}."
        if reading.load is None:
            return first, "The 10 kΩ load is still in Parts. It needs a path from output back to 0 V."
        if number == 1:
            return first, "Follow the load’s two ends. Can current go from output through it to ground?"
        return first, "The 10 kΩ load needs both a connection to output and a return to 0 V."
    if state == "correct":
        action = "Reading recorded. Choose Finish level." if recorded else "Take the output minus input reading."
        return "Two separate signals read 2.50 V. The load carries 0.25 mA.", action
    return "Check which connections touch the output and which pins should stay free.", CHECK


def echo_hint(game, number=1, *, task=False):
    reading = observe_echo(game.circuit)
    across = game.probe_index == 1
    volts = reading.difference if across else reading.ground_voltage
    volts = None if volts is None else round(volts, 2) or 0.0
    if reading.state == "short":
        issue = ("The output is wired to a supply rail." if "6" in (game.circuit.short_drivers or ())
                 else "A wire joins the supplies.")
        lines = f"{issue} Clear the short before measuring.", CHECK
    elif game.moving_wire:
        lines = "Finish moving the wire to see which path works.", "On the board, Esc puts the wire end back."
    else:
        lines = echo_lines(reading, number, game.measured)
    return EchoHint(lines, reading, volts, across, game.tips is not None, task, bool(game.measured),
                    drawing=reading.state != "short" and not game.moving_wire)


def echo_probe_note(game):
    """An equal reading on the two signal nets needs a circuit check, not a tip swap."""
    if not PROBES[25][1].accepts(game.circuit, game.tips):
        return None
    reading = observe_echo(game.circuit)
    if reading.difference is None or not isclose(reading.difference, 0, abs_tol=1e-6):
        return None
    if reading.state == "correct":
        return "Input and output both read 2.50 V. Between them I measure 0.00 V."
    if reading.state == "load":
        return "Input and output match. Check whether current can pass through the load to ground."
    if reading.state == "input":
        return "Input and output match. Compare the input to ground to see its voltage."
    return "Either probe order reads 0.00 V. Choose Check circuit to trace the wiring."


def echo_hand_probe_status(game):
    """Describe the hand-probe contacts separately from the named meter preset."""
    task_pending = game.has_task_help and not game.ready
    if len(game.tips) == 2:
        red, black = game.tips
        if strip(red) == strip(black):
            note = "Both tips are on the same strip."
            return f"{note} Compare pins 6 and 3." if task_pending else note
        if game.has_task_help and PROBES[25][1].accepts(game.circuit, game.tips):
            return "Between pins 6 and 3."
    if task_pending:
        return "Compare pins 6 and 3 for this task."


def show_voltage(value):
    return value_label(value) if value is not None else "OPEN"


@dataclass(frozen=True)
class EchoHint:
    lines: tuple
    actual: EchoReading
    volts: float | None
    across: bool
    hand: bool
    task: bool
    recorded: bool
    drawing: bool

    @property
    def state(self):
        return self.actual.state

    @property
    def input_voltage(self):
        return self.actual.input_voltage

    @property
    def output_voltage(self):
        return self.actual.output_voltage

    @property
    def difference(self):
        return self.actual.difference

    @property
    def load_current(self):
        return self.actual.load_current

    @staticmethod
    def event(c, page, event):
        return False

    def draw(self, c, page, age):
        if not self.drawing or page != (0 if self.task else 1):
            return False
        c.box((74, 63, 1132, 520), DEEP, MINT)
        c.box((82, 71, 1116, 504), SEA, EDGE)
        center(c, "Echo station", (640, 97), 30, SUN, True)
        for rect in (LEFT, RIGHT):
            c.box(rect, DEEP, EDGE)
        center(c, "Your amplifier", (LEFT.centerx, LEFT.y + 34), 28, SUN, True)
        if self.actual.amp:
            draw_amplifier(c, self.actual, age)
        else:
            center(c, "Amplifier in Parts", LEFT.center, 27, FOAM)
        self.readings(c)
        return True

    def readings(self, c):
        x = RIGHT.centerx
        center(c, "Lab readings", (x, RIGHT.y + 34), 28, SUN, True)
        rows = (("M to 0 V", self.actual.ground_voltage, self.actual.meter_position),
                ("Output − input", self.difference, "Compare both signals"))
        for i, (label, value, caption) in enumerate(rows):
            y = RIGHT.y + 86 + i * 135
            active = i == int(self.across) and not self.hand
            c.box((RIGHT.x + 23, y, RIGHT.w - 46, 113), SEA, MINT if active else EDGE)
            center(c, label, (x, y + 23), 24, WHITE)
            display = "IN PARTS" if i == 0 and caption == "In Parts" else show_voltage(value)
            center(c, display, (x, y + 56), 30, MINT if active else FOAM)
            center(c, caption, (x, y + 91), 22, FOAM)
        if self.recorded:
            note = "Comparison recorded."
        elif self.hand:
            note = "Hand probes read separately."
        else:
            note = "Goal · Both signals at 2.50 V"
        center(c, note, (x, RIGHT.bottom - 47), 23, FOAM)


def draw_amplifier(c, reading, age):
    amp = reading.amp
    follows = amp.following and reading.difference is not None and isclose(reading.difference, 0, abs_tol=1e-6)
    for i, (name, rail, ok) in enumerate(zip(("+ supply", "− supply"), (amp.positive, amp.negative),
                                             amp.paths[:2], strict=True)):
        x = 128 + i * 303
        ink = MINT if ok else GOLD
        c.box((x, 183, 270, 43), SEA, ink)
        center(c, f"{name}  ·  {RAILS[rail]}", (x + 135, 204), 23, ink)

    body = ((320, 292), (320, 459), (506, 376))
    pg.draw.polygon(c.screen, SEA, body)
    pg.draw.polygon(c.screen, MINT if follows else EDGE, body, 4)
    center(c, "−", (339, 323), 28, WHITE)
    center(c, "+", (339, 429), 28, WHITE)
    center(c, "1×" if follows else "AMP", (384, 376), 28, FOAM)
    output = (570, 376)
    pg.draw.line(c.screen, LOW_TRACE, body[2], output, 5)
    pg.draw.circle(c.screen, MINT if follows else FOAM, output, 6)
    draw_feedback(c, amp.feedback, output)
    center(c, "Input", (190, 369), 23, WHITE)
    center(c, show_voltage(reading.input_voltage), (190, 400), 29, MINT)
    pg.draw.line(c.screen, LOW_TRACE, (209, 429), (320, 429), 5)
    pg.draw.circle(c.screen, FOAM, (209, 429), 6, 2)
    center(c, "Output", (603, 306), 23, WHITE)
    center(c, show_voltage(reading.output_voltage), (603, 338), 29, MINT)
    draw_load(c, reading, age, output)


def draw_feedback(c, feedback, output):
    y = output[1]
    branch = (output, (528, y), (528, 273))
    if "2" in feedback:
        pg.draw.lines(c.screen, MINT, False, (*branch, (279, 273), (279, 323), (320, 323)), 4)
    else:
        pg.draw.lines(c.screen, LOW_TRACE, False, ((320, 323), (279, 323), (279, 273), (398, 273)), 4)
        pg.draw.lines(c.screen, LOW_TRACE, False, (*branch, (455, 273)), 4)
        for x in (398, 455):
            pg.draw.circle(c.screen, GOLD, (x, 273), 5, 2)
    if "3" in feedback:
        pg.draw.lines(c.screen, GOLD, False, (output, (547, 376), (547, 485), (255, 485), (255, 429)), 4)
    label = {(): "Open feedback", ("2",): "Feedback to −", ("3",): "Feedback to +",
             ("2", "3"): "Feedback to both inputs"}[feedback]
    center(c, label, (424, 251), 23, MINT if feedback == ("2",) else GOLD)


def draw_load(c, reading, age, output):
    load = reading.load
    if load is None:
        center(c, "10 kΩ in Parts", (596, 465), 23, FOAM)
        return
    x, y = 662, 450
    to_output, to_ground = reading.load_ends
    current = reading.load_current
    flowing = current is not None and not isclose(current, 0, abs_tol=1e-6)
    ink = YELLOW if flowing else LOW_TRACE
    path = (output, (x, output[1]), (x, 513))
    if to_output:
        pg.draw.lines(c.screen, ink, False, (output, (x, output[1]), (x, y)), 5)
    else:
        pg.draw.line(c.screen, ink, (x, 403), (x, y), 4)
        pg.draw.circle(c.screen, GOLD, (x, 403), 5, 2)
    if to_ground:
        pg.draw.line(c.screen, ink, (x, y), (x, 513), 5)
        pg.draw.line(c.screen, "#5185bd", (x - 16, 513), (x + 16, 513), 4)
        center(c, "0 V", (x, 537), 22, WHITE)
    else:
        pg.draw.line(c.screen, ink, (x, y), (x, 497), 4)
        pg.draw.circle(c.screen, GOLD, (x, 497), 5, 2)
    if flowing:
        trace = path[:2] if c.reduced_motion else path
        if current < 0:
            trace = trace[::-1]
        pulse(c.screen, trace, (age % 1.8) / 1.6, steady=c.reduced_motion, radius=6)
    image = resistor_art(load, True)
    c.screen.blit(image, image.get_rect(center=(x, y)))
    center(c, "10 kΩ", (600, y), 23, WHITE)
    if current is not None:
        label = value_label(abs(current), "mA")
    else:
        label = "Waiting for drive" if all(reading.load_ends) else "Load path incomplete"
    center(c, label, (500, 537), 23, MINT if flowing else FOAM)
