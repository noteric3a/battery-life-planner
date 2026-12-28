"""Guide the first logic puzzle using the player's own lamp path and button state."""

from dataclasses import dataclass
from functools import lru_cache

import pygame as pg

from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.common.wiring import normalized_wire
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_branches import miniature, series_links
from battery_quest.island.island_circuit import Circuit
from battery_quest.island.island_levels import Module
from battery_quest.island.island_pulse import LOW_TRACE, YELLOW, pulse


# The resistor can face either way and sit on either side of the lamp.
LAYOUTS = tuple(
    (("+", "PWR"), *path)
    for path in (
        (("A", "R1"), ("R2", "L"), ("K", "-")),
        (("A", "R2"), ("R1", "L"), ("K", "-")),
        (("A", "L"), ("K", "R1"), ("R2", "-")),
        (("A", "L"), ("K", "R2"), ("R1", "-")),
    )
)
CHECK = "Choose Check circuit, then Explain, to see where to trace."
PANEL = pg.Rect(74, 69, 1132, 511)
PATH = pg.Rect(110, 298, 1060, 251)


@dataclass(frozen=True)
class SignalReading:
    state: str
    supply: str = "In Parts"
    bit: int | None = None
    lamp: Module | None = None
    resistor: Module | None = None
    lit: bool = False
    joined: int | None = None
    lamp_first: bool = False


@lru_cache(maxsize=4)
def unsafe_with_power(circuit):
    """Preview the missing supply in the same model that checks the real board."""
    wire = normalized_wire(circuit.pins["+"], circuit.pins["PWR"])
    test = Circuit(circuit.lesson, circuit.pins, (*circuit.wires, wire))
    return bool(test.bare_leds)


def observe_signal(circuit, row):
    """Read the current bit and the compatible series links without proposing a wire."""
    if circuit.short:
        return SignalReading("short")
    nodes = circuit.nodes
    lamp = next((part for part in circuit.parts if part.led), None)
    resistor = next((part for part in circuit.parts if part.ohms), None)
    bit = row.levels.get("A") if row else None
    lit = bool(row and "L" in row.lit and "L" not in row.unprotected)
    powered = "PWR" in nodes and nodes["PWR"] == nodes["+"]
    wrong_feed = circuit.wrong_feed("PWR", "+")
    supply = "In Parts"
    if "PWR" in nodes:
        if powered:
            supply = "5 V"
        elif wrong_feed == "-":
            supply = "0 V"
        else:
            supply = "Wrong feed" if wrong_feed else "OPEN"
    links = series_links(circuit, LAYOUTS) if lamp and resistor and "A" in nodes else None
    joined = sum(links.joined[1:]) if links else None
    signal = nodes.get("A")
    clamped = signal is not None and signal in (nodes["+"], nodes["-"], nodes.get("PWR"))
    bypass = lamp and signal is not None and not (clamped or powered or wrong_feed) and unsafe_with_power(circuit)
    if circuit.bare_leds or bypass:
        state = "bypass"
    elif clamped:
        state = "clamped"
    elif "A" not in nodes:
        state = "parts"
    elif not powered:
        state = "power"
    elif not lamp or not resistor:
        state = "parts"
    elif not circuit.error and joined == 3:
        state = "lit" if lit else "off"
    elif joined is not None and joined < 3:
        state = "gap"
    else:
        state = "wiring"
    lamp_first = bool(links and links.pairs[1][1] == "L")
    return SignalReading(state, supply, bit, lamp, resistor, lit, joined, lamp_first)


def signal_lines(game, reading, number):
    state = reading.state
    if state == "short":
        return "Two sources share one strip. Clear the conflict before testing.", CHECK
    if game.moving_wire or game.moving is not None:
        return "Finish the move to see what changed.", "On the board, Esc puts it back."
    if state == "power":
        if game.power_clue:
            return game.power_clue.question, game.power_clue.follow_up
        return "The button needs its own 5 V supply.", "Trace the power contact before you try the lamp."
    if state == "parts":
        return ("Look for the button, berry lamp and striped 330 Ω resistor in Parts.",
                "Place all three so the button can send a signal through a protected path.")
    if state == "bypass":
        return ("The berry lamp has a path that skips the 330 Ω resistor.",
                "Trace from the lamp toward its source and back to ground. Which path goes around the resistor?")
    if state == "clamped":
        return "A shares a strip with a power connection.", "Trace A separately before adding power to the button."
    if state == "gap":
        gaps = 3 - reading.joined
        count = f"{gaps} {'gap' if gaps == 1 else 'gaps'} left in the lamp path."
        clue = ("Trace from A toward the two parts. Where does the path stop?" if number == 1
                else "Current needs to pass through both parts on its way to ground. Check their loose ends.")
        return count, clue
    if state in ("lit", "off"):
        note = "A sends 1 (5 V). The berry lights through the resistor." if reading.lit else (
            "A sends 0 (0 V). The full path is still wired and the berry is dark."
        )
        return note, game.trial[1] if game.trial else "Choose Finish level when you’re ready."
    if game.circuit.reversed_led:
        return "Current enters the berry lamp through its + leg.", CHECK
    if all("L" in row.lit for row in game.circuit.rows):
        return "Both button settings light the berry. Trace which source feeds it.", CHECK
    return "Trace which source reaches the lamp and which path returns to 0 V.", CHECK


def first_signal_hint(game, number=1, *, task=False):
    reading = observe_signal(game.circuit, game.live)
    drawing = reading.state != "short" and not game.moving_wire and game.moving is None
    lines = signal_lines(game, reading, number)
    if task:
        if pause := game.input_pause:
            task_line = "Choose Done. " + pause
            drawing = False
        elif game.ready:
            task_line = "Choose Done, then Finish level."
        elif game.can_record:
            task_line = "Choose Done, then Check task."
        else:
            setting = "on" if game.trial[0] == "1" else "off"
            task_line = f"Choose Done, then press 1 or Shift-click A to turn it {setting}."
        lines = (task_line,)
    return SignalHint(lines, reading, task, drawing)


@dataclass(frozen=True)
class SignalHint:
    lines: tuple
    reading: SignalReading
    task: bool
    drawing: bool

    @property
    def state(self):
        return self.reading.state

    @staticmethod
    def event(c, page, event):
        return False

    def draw(self, c, page, age):
        if not self.drawing or page != (0 if self.task else 1):
            return False
        c.box(PANEL, DEEP, MINT)
        c.box(PANEL.inflate(-16, -16), SEA, EDGE)
        center(c, "First signal", (640, 108), 32, SUN, True)
        c.box(PATH, DEEP, EDGE)
        self.status(c)
        if self.state in ("lit", "off"):
            draw_path(c, self.reading, age)
        elif self.state == "gap":
            draw_gaps(c, self.reading.joined)
        else:
            self.fault(c)
        return True

    def status(self, c):
        r = self.reading
        lamp = "In Parts" if r.lamp is None else "ON" if r.lit else "OFF"
        if self.state == "bypass":
            lamp = "BYPASS"
        signal = ("In Parts" if r.supply == "In Parts" else "OPEN") if r.bit is None else f"{r.bit}   ({5 * r.bit} V)"
        rows = (("Button power", r.supply, MINT if r.supply == "5 V" else GOLD),
                ("Signal A", signal, MINT if r.bit == 1 else FOAM),
                ("Berry lamp", lamp, GOLD if lamp == "BYPASS" else MINT if r.lit else FOAM))
        for i, (label, value, ink) in enumerate(rows):
            rect = pg.Rect(110 + i * 360, 149, 340, 127)
            c.box(rect, DEEP, EDGE)
            center(c, label, (rect.centerx, rect.y + 30), 27, WHITE)
            center(c, value, (rect.centerx, rect.y + 80), 34, ink)

    def fault(self, c):
        title, note = {
            "power": ("Check button power", "A needs a supply before it can send a signal."),
            "parts": ("Find the missing parts", "Button  •  Berry lamp  •  330 Ω resistor"),
            "bypass": ("Resistor bypass", "A wire gives the lamp a route around 330 Ω."),
            "clamped": ("Check signal A", "The signal should have its own connection."),
            "wiring": ("Check the lamp path", "Trace the source, both parts and the return."),
        }[self.state]
        center(c, title, (640, 381), 34, GOLD, True)
        center(c, note, (640, 453), 28, FOAM)


def draw_gaps(c, joined):
    center(c, f"{joined} of 3 lamp links connected", (640, 339), 30, SUN, True)
    for i, x in enumerate((372, 640, 908)):
        y = 418
        connected = i < joined
        ink = MINT if connected else GOLD
        c.box((x - 114, 378, 228, 140), SEA, EDGE)
        path = ((x - 52, y), (x + 52, y))
        if connected:
            pg.draw.line(c.screen, ink, *path, 6)
        else:
            for first, last in ((-52, -22), (22, 52)):
                pg.draw.line(c.screen, LOW_TRACE, (x + first, y), (x + last, y), 5)
        for contact in path:
            pg.draw.circle(c.screen, ink, contact, 8, 0 if connected else 3)
        center(c, "Connected" if connected else "Gap", (x, 484), 26, ink)


def draw_path(c, reading, age):
    center(c, "Your connected path", (640, 339), 30, SUN, True)
    y = 412
    path = ((223, y), (1057, y))
    pg.draw.line(c.screen, YELLOW if reading.lit else LOW_TRACE, *path, 6)
    if reading.lit:
        trace = ((223, y), (402, y)) if c.reduced_motion else path
        pulse(c.screen, trace, (age % 1.8) / 1.65, steady=c.reduced_motion, radius=7)
    for x, sign, label, ink in ((223, "A", "Signal", MINT), (1057, "0 V", "Ground", "#7fc8fb")):
        c.box((x - 57, y - 30, 114, 60), SEA, ink)
        center(c, sign, (x, y), 31, ink)
        center(c, label, (x, 483), 24, FOAM)
    parts = (reading.lamp, reading.resistor) if reading.lamp_first else (reading.resistor, reading.lamp)
    for x, part in zip((501, 779), parts, strict=True):
        image = pg.transform.scale_by(miniature(part, True, reading.lit), 3)
        c.screen.blit(image, image.get_rect(center=(x, y)))
        label = "+ Berry lamp −" if part.led else f"{part.ohms:g} Ω"
        center(c, label, (x, 483), 25, WHITE)
