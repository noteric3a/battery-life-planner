"""Compare Tide sensor's actual voltage divider and meter references."""

from dataclasses import dataclass
from functools import lru_cache
from math import isclose

import pygame as pg

from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_gauges import instrument
from battery_quest.island.island_meter import divider_drops, meter
from battery_quest.island.island_pulse import LOW_TRACE, YELLOW, pulse
from battery_quest.island.tide_hint import resistor_sprite


CHECK = "Check circuit marks the issue. Explain gives free help at that spot."
LEFT = pg.Rect(91, 121, 531, 446)
RIGHT = LEFT.move(567, 0)


def resistor_runs(circuit, start, end, blocked):
    """Follow each resistor route without using the opposite rail as a shortcut."""
    pending = [(start, (), {start, blocked})]
    found = []
    while pending:
        node, parts, visited = pending.pop()
        if node == end:
            found.append(parts)
            continue
        pending.extend((other, (*parts, part), visited | {other})
                       for part, other in reversed(circuit.edges.get(node, ()))
                       if part.ohms and other not in visited)
    return tuple(found)


@dataclass(frozen=True)
class Divider:
    upper: tuple
    lower: tuple
    tap: tuple | None = None

    @property
    def upper_ohms(self):
        return sum(part.ohms for part in self.upper)

    @property
    def lower_ohms(self):
        return 1 / sum(1 / sum(part.ohms for part in lane) for lane in self.lower)

    @property
    def voltage(self):
        return 5 * self.lower_ohms / (self.upper_ohms + self.lower_ohms)


@lru_cache(maxsize=4)
def working_divider(circuit):
    """Draw only a series feed and independent returns that account for every live resistor."""
    nodes = circuit.nodes
    high, low, sense = nodes["+"], nodes["-"], nodes.get("M")
    drops = divider_drops(circuit)
    live = {part for part in circuit.parts if (drops.get(part.pins) or 0) > 1e-6}
    if not live:
        return None
    candidates = []
    for tap in dict.fromkeys(nodes.values()):
        if tap in (high, low):
            continue
        upper = resistor_runs(circuit, high, tap, low)
        lower = resistor_runs(circuit, tap, low, high)
        if len(upper) != 1 or not lower:
            continue
        parts = upper[0] + sum(lower, ())
        if set(parts) != live or len(parts) != len(live):
            continue
        divider = Divider(upper[0], lower, tap)
        if tap == sense:
            return divider
        if len(upper[0]) == 2 and all(len(lane) == 1 for lane in lower):
            candidates.append(divider)
    return candidates[0] if len(candidates) == 1 else None


def tide_sensor_hint(game, number=1, *, task=False):
    """Keep the lab's selected reference separate from any hand probes."""
    circuit = game.circuit
    reference = 5 if game.probes[game.probe_index].black == "+" else 0
    hand = game.tips is not None
    if circuit.short:
        note = "A wire joins the power rails. Fix the short before measuring."
        if "M" in circuit.nodes and not hand:
            note = "The board meter reads SHORT. A wire joins the power rails."
        return TideSensorHint((note, CHECK),
                              reference, hand=hand, display="SHORT")

    sense = circuit.nodes.get("M")
    signal = meter(circuit)
    ground = signal[0] if signal is not None else None
    value = None if ground is None else ground - reference
    display = "IN PARTS" if sense is None else "OPEN" if value is None else f"{value:.2f} V"
    if game.moving_wire:
        return TideSensorHint(("Finish moving the wire to see the new reading.",
                               "On the board, Esc puts the wire end back."),
                              reference, value, ground, display=display, hand=hand)

    r, t, u, s, _ = circuit.lesson.modules
    goal = Divider((r, t), ((u,), (s,)))
    actual = working_divider(circuit)
    attached = actual is not None and sense == actual.tap
    reading = f"M to {reference} V reads {display} on the board meter."
    if hand:
        reading += " The board shows your hand probes."
    if sense is None:
        lines = ("Place the meter from Parts to read M.", "The target is 1.00 V above the blue rail.")
    elif sense in (circuit.nodes["+"], circuit.nodes["-"]):
        rail = "+5 V" if sense == circuit.nodes["+"] else "0 V"
        lines = (reading, f"The meter touches the {rail} rail. Follow the divider to its junction.")
    elif not circuit.error:
        clue = ("Use the 0 V and 5 V references to compare the same point."
                if reference == 0 else "M sits below +5 V. Subtract that reference to get a negative reading.")
        lines = (reading, clue)
    elif len(circuit.parts) < len(circuit.lesson.modules):
        lines = (reading, "Place the four striped resistors. The upper path uses two and each return uses one.")
    elif actual and not attached:
        lines = (reading, "Trace the meter wire. Can it reach the junction between the upper path and the returns?")
    elif actual and len(actual.upper) == 2 and len(actual.lower) == 1 and len(actual.lower[0]) == 1:
        clue = ("Trace the other return. Where does it stop on its way to the blue rail?" if number == 1
                else "The other return must run between M and ground too. What keeps it from carrying current?")
        lines = (f"One return carries current. {reading}", clue)
    elif actual and len(actual.upper) != 2:
        lines = (reading, "Follow the path above M. Two resistors need to sit end to end on the way from +5 V.")
    elif actual and len(actual.lower) == 1:
        lines = (reading, "Both lower resistors sit on one path. Look for a split and a join below M.")
    elif ground is not None and isclose(ground, goal.voltage):
        lines = (f"{reading} The wiring still needs attention.", CHECK)
    else:
        lines = (reading, CHECK)
    return TideSensorHint(lines, reference, value, ground, actual, goal, attached, hand, display, task)


@lru_cache(maxsize=10)
def resistor_at(height):
    """Fit the existing 1 kΩ pixel resistor on even the shorter divider legs."""
    sprite = resistor_sprite()
    return pg.transform.scale(sprite.subsurface(sprite.get_bounding_rect()), (32, height))


def mark_resistors(c, parts, start, end, x):
    pitch = (end - start) / len(parts)
    art = resistor_at(min(58, round(pitch) - 10))
    for i in range(len(parts)):
        y = start + round((i + .5) * pitch)
        c.screen.blit(art, art.get_rect(center=(x, y)))


def resistance(ohms):
    return f"{ohms / 1000:g} kΩ" if ohms >= 1000 else f"{round(ohms, 2):g} Ω"


@dataclass(frozen=True)
class TideSensorHint:
    lines: tuple
    reference: int
    volts: float | None = None
    ground: float | None = None
    actual: Divider | None = None
    goal: Divider | None = None
    attached: bool = False
    hand: bool = False
    display: str = ""
    task: bool = False

    @property
    def upper(self):
        return self.actual.upper if self.actual else ()

    @property
    def returns(self):
        return sum(self.actual.lower, ()) if self.actual else ()

    @staticmethod
    def event(c, page, event):
        return False

    def draw(self, c, page, age):
        if page != (0 if self.task else 1) or self.goal is None:
            return False
        c.box((74, 63, 1132, 519), DEEP, MINT)
        c.box((82, 71, 1116, 503), SEA, EDGE)
        center(c, "Tide sensor", (640, 97), 30, SUN, True)
        for rect in (LEFT, RIGHT):
            c.box(rect, DEEP, EDGE)
        if self.actual:
            self.divider(c, LEFT, self.actual, "Your divider", self.attached, age)
            label = f"Board meter · M to {self.reference} V   {self.display}"
            center(c, label, (LEFT.centerx, LEFT.bottom - 22), 22, MINT)
        else:
            center(c, "Your board meter", (LEFT.centerx, LEFT.top + 36), 28, SUN, True)
            instrument(c, pg.Rect(LEFT.centerx - 169, LEFT.top + 153, 338, 132),
                       f"M to {self.reference} V", self.volts, self.display)
            if self.hand:
                center(c, "The board shows your hand probes.", (LEFT.centerx, LEFT.bottom - 68), 23, FOAM)
        if self.task:
            self.references(c)
        else:
            self.divider(c, RIGHT, self.goal, "Target divider", True, None)
            center(c, "Two lower paths lead back to ground.", (RIGHT.centerx, RIGHT.bottom - 22), 22, FOAM)
        return True

    @staticmethod
    def divider(c, rect, divider, title, attached, age):
        """Mark M at the real junction and animate only the established divider."""
        center(c, title, (rect.centerx, rect.top + 35), 28, SUN, True)
        x = rect.x + 174
        top, tap, bottom = (rect.y + n for n in (90, 226, 366))
        color = LOW_TRACE if age is None else YELLOW
        pg.draw.line(c.screen, color, (x, top), (x, tap), 5)
        for i, lane in enumerate(divider.lower):
            branch_x = x + 118 * i - 59 * (len(divider.lower) - 1)
            if len(divider.lower) == 3:
                branch_x = x + 87 * (i - 1)
            path = ((x, tap), (branch_x, tap), (branch_x, bottom), (x, bottom))
            if branch_x == x:
                path = ((x, tap), (x, bottom))
            pg.draw.lines(c.screen, color, False, path, 4)
            if age is not None:
                trace = ((branch_x, tap + 10), (branch_x, tap + 52))
                pulse(c.screen, trace if c.reduced_motion else path, (age % 2) / 1.8,
                      steady=c.reduced_motion, radius=5)
            mark_resistors(c, lane, tap + 8, bottom - 7, branch_x)
        if age is not None:
            pulse(c.screen, ((x, top + 12), (x, top + 46)) if c.reduced_motion else ((x, top), (x, tap)),
                  (age % 2) / 1.8, steady=c.reduced_motion, radius=5)
        mark_resistors(c, divider.upper, top + 4, tap - 4, x)
        for y, sign, ink in ((top, "+", "#bd5552"), (tap, "M" if attached else "•", "#157e6d"),
                             (bottom, "−", "#3e75ad")):
            pg.draw.circle(c.screen, WHITE, (x, y), 17)
            pg.draw.circle(c.screen, ink, (x, y), 14)
            center(c, sign, (x, y), 20, WHITE)
        center(c, "5 V", (x - 55, top), 23, WHITE)
        center(c, "0 V", (x, bottom + 30), 23, WHITE)
        label_x = rect.right - 129
        center(c, f"Upper · {resistance(divider.upper_ohms)}", (label_x, (top + tap) // 2), 22, FOAM)
        center(c, f"{'M' if attached else 'Tap'} · {divider.voltage:.2f} V", (label_x, tap), 26, MINT)
        center(c, f"Return · {resistance(divider.lower_ohms)}", (label_x, (tap + bottom) // 2), 22, FOAM)

    def references(self, c):
        """Keep the red contact fixed in both equations, even while the real lab uses hand probes."""
        rect = RIGHT
        center(c, "Meter references", (rect.centerx, rect.top + 37), 24, SUN, True)
        if self.hand:
            center(c, "Your hand probes have their own reading.", (rect.centerx, rect.top + 76), 22, FOAM)
        x = rect.centerx
        for i, reference in enumerate((0, 5)):
            y = rect.top + 161 + i * 129
            active = not self.hand and reference == self.reference
            color = MINT if active else FOAM
            c.box((rect.x + 22, y - 49, rect.w - 44, 106), SEA, MINT if active else EDGE)
            center(c, "Red at M", (x - 132, y - 22), 21, "#ff9b89")
            center(c, f"Black at {reference} V", (x + 91, y - 22), 21, FOAM)
            value = self.ground - reference
            equation = f"{self.ground:.2f} V − {reference} V = {value:.2f} V"
            center(c, equation.replace("-", "−"), (x, y + 17), 30, color)
        center(c, "The red contact stays at M.", (x, rect.bottom - 32), 23, FOAM)
