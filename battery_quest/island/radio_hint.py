"""Compare Radio mixer's real signal with the goal on a shared voltage scale."""

from dataclasses import dataclass
from functools import lru_cache
from math import isclose

import pygame as pg

from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_meter import PROBES, W_SIGNAL, meter, sample, volts


INPUTS = (("+", "5 V"), ("W", "Wave"), ("-", "0 V"))
TARGET = (5 / 3, W_SIGNAL[1] / 3)
CHECK = "Check circuit marks the issue. Explain gives free help at that spot."
LEFT = pg.Rect(92, 124, 529, 448)
RIGHT = LEFT.move(567, 0)


@lru_cache(maxsize=4)
def observed_signal(circuit):
    """Read M and find the sources that can reach it through resistive paths."""
    value = meter(circuit)
    if value is None or "M" not in circuit.nodes:
        return value, (), None
    sources = {circuit.nodes[pin]: pin for pin, _ in INPUTS if pin in circuit.nodes}
    start = circuit.nodes["M"]
    names = set()
    visited = {start}
    pending = [start]
    for end in pending:
        if end in sources:
            names.add(sources[end])
            continue
        for part, other in circuit.edges.get(end, ()):
            if part.ohms and other not in visited:
                visited.add(other)
                pending.append(other)
    return value, tuple(pin for pin, _ in INPUTS if pin in names), sources.get(start)


def voltage(value):
    """Use the meter's precision and a minus sign that reads clearly on the graph."""
    return f"{round(value, 2) or 0:.2f} V".replace("-", "−")


def radio_hint(game, number=1, *, task=False):
    """Describe the live wiring, or keep the displayed sampling state on a free visit."""
    circuit = game.circuit
    if circuit.short:
        return RadioHint(("A wire joins two sources directly. Fix the short before reading the scope.", CHECK))
    if game.moving_wire:
        return RadioHint(("Finish moving the wire to see how the signal changes.",
                          "On the board, Esc puts the wire end back."))
    signal, inputs, direct = observed_signal(circuit)
    probe = PROBES[23][game.probe_index]
    reading = sample(signal, 0, probe) if signal is not None else None
    state = "Live midpoint" if probe.phase is None else "Held crest" if probe.phase == 1 else "Held trough"
    label = "IN PARTS" if "M" not in circuit.nodes else "OPEN" if reading is None else voltage(reading)
    reading_note = f"{state} at M reads {label}."
    if game.tips is not None:
        reading_note = f"The scope’s {state.lower()} at M reads {label}. The board shows your hand probes."
    if "M" not in circuit.nodes:
        lines = ("Place the meter from Parts to see the mix at M.",
                 "Each source needs a resistor on its way to the point the meter reads.")
    elif direct:
        name = {"+": "the +5 V rail", "W": "the wave source", "-": "ground"}[direct]
        lines = (reading_note, f"M touches {name} directly. Look for a resistor between that source and M.")
    elif len(circuit.parts) < len(circuit.lesson.modules):
        lines = (reading_note, "Place the wave source and all three striped resistors to build the mix.")
    elif not circuit.error:
        if game.measured == 0:
            next_step = "Hold the crest first, where the wave is highest."
        elif game.measured == 1:
            next_step = "The crest is recorded. Hold the trough, where the wave is lowest."
        else:
            next_step = "Both readings are recorded. Choose Finish level."
        lines = (reading_note, next_step)
    elif signal is None:
        lines = (reading_note, "Follow the meter wire to the point where the source paths meet.")
    elif "W" not in inputs:
        cue = ("The trace is flat. Follow the wave source toward M." if number == 1
               else "Trace the wave branch. Where does its resistor’s path stop before M?")
        lines = (reading_note, cue)
    elif "-" not in inputs:
        low, high = signal[0] - abs(signal[1]), signal[0] + abs(signal[1])
        cue = ("Ground is the third input. Its resistor needs a path to M." if number == 1
               else "Trace the ground branch. Where does that path stop before the mix?")
        span = f"The scope trace runs from {voltage(low)} to {voltage(high)}."
        if game.tips is not None:
            span += " Your hand probes have their own trace."
        lines = (span, cue)
    elif "+" not in inputs:
        lines = (reading_note, "Trace the steady +5 V path. Its resistor lifts the wave above ground.")
    elif isclose(signal[0], TARGET[0]) and isclose(signal[1], TARGET[1]):
        lines = ("The waveform looks right. The connections still need checking.", CHECK)
    else:
        lines = (reading_note, "Trace each source to M. Each needs its own path through one resistor.")
    return RadioHint(lines, signal, inputs, direct, reading, probe.phase, label, game.now % 4,
                     game.measured, game.tips is not None, task, graph=True)


@dataclass(frozen=True)
class RadioHint:
    lines: tuple
    signal: tuple | None = None
    inputs: tuple = ()
    direct: str | None = None
    sample: float | None = None
    phase: int | None = None
    display: str = "OPEN"
    instant: float = 0
    measured: int = 0
    hand: bool = False
    task: bool = False
    graph: bool = False

    @staticmethod
    def event(c, page, event):
        return False

    def draw(self, c, page, age):
        if page != (0 if self.task else 1) or not self.graph:
            return False
        c.box((74, 65, 1132, 523), DEEP, MINT)
        c.box((82, 73, 1116, 507), SEA, EDGE)
        center(c, "Radio mixer", (640, 100), 31, SUN, True)
        for rect in (LEFT, RIGHT):
            c.box(rect, DEEP, EDGE)
        title = "Board trace at M" if self.hand else "Your trace at M"
        instant = self.phase
        if instant is None:
            instant = 0 if c.reduced_motion else (self.instant + age) % 4
        scope(c, LEFT, title, self.signal, instant=instant, held=self.phase is not None, blank=self.display)
        self.input_badges(c)
        if self.task:
            self.readings(c, RIGHT)
        else:
            scope(c, RIGHT, "Target trace", TARGET)
            center(c, "Three paths through equal resistors", (RIGHT.centerx, RIGHT.bottom - 39), 23, FOAM)
        return True

    def input_badges(self, c):
        for i, (pin, name) in enumerate(INPUTS):
            rect = pg.Rect(LEFT.x + 20 + i * 166, LEFT.bottom - 87, 155, 67)
            active = pin in self.inputs
            ink = MINT if active else FOAM
            c.box(rect, SEA, ink if active else EDGE)
            if self.direct:
                label = "Direct" if active else "No effect"
            else:
                label = "Reaches M" if active else "Open path"
            center(c, name, (rect.centerx, rect.y + 19), 22, WHITE)
            center(c, label, (rect.centerx, rect.y + 47), 21, ink)

    def readings(self, c, rect):
        center(c, "Scope readings", (rect.centerx, rect.y + 34), 27, SUN, True)
        for i, (name, phase) in enumerate((("Crest", 1), ("Trough", 3)), 1):
            y = rect.y + 104 + (i - 1) * 135
            held = self.phase == phase and not self.hand
            ink = MINT if held else FOAM
            c.box((rect.x + 28, y, rect.w - 56, 111), SEA, ink if held else EDGE)
            center(c, name, (rect.x + 130, y + 29), 27, WHITE)
            label = "Held" if held else "Recorded" if i <= self.measured else "Next reading" if i == self.measured + 1 else "After crest"
            center(c, label, (rect.x + 130, y + 77), 22, ink)
            value = voltage(volts(self.signal, phase)) if self.signal is not None else "OPEN"
            center(c, value, (rect.right - 168, y + 54), 31, ink, True)
        if self.hand:
            center(c, "Your hand probes have their own reading.", (rect.centerx, rect.bottom - 39), 22, FOAM)
        elif self.phase is None:
            center(c, "The trace shows one full cycle.", (rect.centerx, rect.bottom - 39), 22, FOAM)


def scope(c, rect, title, signal, *, instant=None, held=False, blank="OPEN"):
    """Use the same axes for every layout, including a wave that dips below ground."""
    center(c, title, (rect.centerx, rect.y + 34), 28, SUN, True)
    graph = pg.Rect(rect.x + 82, rect.y + 83, 410, 207)
    color = MINT if instant is not None else FOAM
    c.box(graph, "#0e2b39", EDGE)

    def point(t, value):
        return graph.x + round(graph.w * t / 4), graph.y + round(graph.h * (5.25 - value) / 7.5)

    for value in (5, 2, 0, -2):
        x, y = point(0, value)
        pg.draw.line(c.screen, FOAM if value == 0 else EDGE, (x, y), (graph.right, y))
        center(c, f"{value:g} V".replace("-", "−"), (x - 35, y), 21, FOAM)
    for t in range(1, 4):
        x, _ = point(t, 0)
        pg.draw.line(c.screen, EDGE, (x, graph.y), (x, graph.bottom))
    if signal is None:
        center(c, blank, graph.center, 29, GOLD)
        return
    pg.draw.lines(c.screen, color, False, [point(i / 40, volts(signal, i / 40)) for i in range(161)], 4)
    if instant is not None:
        x, y = point(instant, volts(signal, instant))
        pg.draw.line(c.screen, GOLD if held else EDGE, (x, graph.y), (x, graph.bottom), 2)
        pg.draw.circle(c.screen, DEEP, (x, y), 9)
        pg.draw.circle(c.screen, GOLD, (x, y), 7, 2 if held else 0)
    value = f"Midpoint · {voltage(signal[0])}"
    center(c, value, (rect.x + 149, rect.y + 322), 23, color)
    center(c, f"Top to bottom · {voltage(2 * abs(signal[1]))}", (rect.right - 143, rect.y + 322), 22, FOAM)
