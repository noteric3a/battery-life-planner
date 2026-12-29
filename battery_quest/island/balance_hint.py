"""Explain how a real balanced bridge differs from a misleading zero reading."""

from dataclasses import dataclass
from functools import lru_cache
from math import isclose

import pygame as pg

from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_gauges import instrument
from battery_quest.island.island_levels import Module
from battery_quest.island.island_meter import PROBES, meter, tip_to_ground
from battery_quest.island.island_parts import pixel_part
from battery_quest.island.island_pulse import LOW_TRACE, YELLOW, pulse


CHECK = "Check circuit marks the issue. Explain gives free help at that spot."
LEFT = pg.Rect(91, 123, 530, 446)
RIGHT = LEFT.move(567, 0)


def value_label(value, suffix="V"):
    return f"{round(value, 2) or 0:.2f} {suffix}".replace("-", "−")


@dataclass(frozen=True)
class Side:
    upper: Module
    lower: Module
    tap: tuple | None
    voltage: float


@dataclass(frozen=True)
class BridgeReading:
    state: str
    ground_voltage: float | None = None
    bridge_voltage: float | None = None
    sides: tuple = ()
    bridge: Module | None = None
    link: str = ""
    attached: tuple = (False, False)
    meter_side: int | None = None


def divider_sides(circuit):
    """Recognize all four resistive arms, regardless of their parts' orientation."""
    nodes = circuit.nodes
    high, low = nodes["+"], nodes["-"]
    arms = tuple(part for part in circuit.parts if part.ohms in (1000, 10000))
    if len(arms) != 4:
        return ()
    upper, lower = {}, {}
    for part in arms:
        a, b = (nodes[pin] for pin in part.pins)
        if b in (high, low):
            a, b = b, a
        if a not in (high, low) or b in (high, low):
            return ()
        (upper if a == high else lower).setdefault(b, []).append(part)
    if not upper or upper.keys() != lower.keys() or any(len(upper[n]) != len(lower[n]) for n in upper):
        return ()
    sides = []
    for node in upper:
        contact = next(h for pin, h in circuit.pins.items() if nodes[pin] == node)
        value = tip_to_ground(circuit, contact)[0]
        tops = sorted(upper[node], key=lambda p: p.ohms)
        bottoms = sorted(lower[node], key=lambda p: p.ohms)
        sides.extend(Side(a, b, node, value) for a, b in zip(tops, bottoms, strict=True))
    sides.sort(key=lambda side: side.upper.ohms)
    first, second = (nodes.get(pin) for pin in ("F1", "F2"))
    a, b = (side.tap for side in sides)
    if a != b and (first == b or (first != a and second == a)):
        sides.reverse()
    return tuple(sides)


@lru_cache(maxsize=4)
def observe_bridge(circuit):
    """A measured zero can come from a good bridge, a gap or a common node."""
    if circuit.short:
        return BridgeReading("short")
    nodes = circuit.nodes
    ground = meter(circuit)
    across = meter(circuit, PROBES[24][1])
    tap_voltage = ground[0] if ground is not None else None
    bridge_voltage = across[0] if across is not None else None
    bridge = next((p for p in circuit.parts if "F1" in p.pins), None)
    sides = divider_sides(circuit)
    sense = nodes.get("M")
    rails = (nodes["+"], nodes["-"])
    link = ""
    attached = (False, False)
    meter_side = None
    state = "wiring"
    if sides:
        taps = tuple(side.tap for side in sides)
        meter_side = taps.index(sense) if sense in taps else None
        ends = (nodes.get("F1"), nodes.get("F2"))
        attached = tuple(end is not None and end == tap for end, tap in zip(ends, taps, strict=True))
        if taps[0] == taps[1]:
            if all(end not in rails for end in ends):
                link, state = "wire", "bypass"
        elif all(attached):
            link = "resistor"
            if not circuit.error:
                state = "balanced"
            elif not isclose(bridge_voltage, 0, abs_tol=1e-6):
                state = "unbalanced"
            elif not isclose(sides[0].voltage, 2.5, abs_tol=1e-6):
                state = "wrong_level"
            else:
                state = "meter_open"
        elif ends[0] is not None and ends[0] == ends[1]:
            if ends[0] in taps:
                link, state = "same_tap", "same_tap"
        elif all(end not in rails for end in ends):
            link, state = "gap", "open"
    if sense in rails:
        state = "rail"
    return BridgeReading(state, tap_voltage, bridge_voltage, sides, bridge, link, attached, meter_side)


def balance_hint(game, number=1, *, task=False):
    """Explain the wiring without overwriting a selected lab or hand-probe reading."""
    circuit = game.circuit
    reading = observe_bridge(circuit)
    state = reading.state
    across = game.probe_index == 1
    value = reading.bridge_voltage if across else reading.ground_voltage
    volts = None if value is None else round(value, 2) or 0.0
    display = "IN PARTS" if "M" not in circuit.nodes else "OPEN" if volts is None else value_label(volts)
    if state == "short":
        return BalanceHint(("A wire joins the power rails. Fix the short before measuring.", CHECK),
                           reading, display="SHORT")
    if game.moving_wire:
        return BalanceHint(("Finish moving the wire to see which path works.",
                            "On the board, Esc puts the wire end back."), reading, volts=volts, display=display)
    if state == "rail":
        lines = (f"M touches the {value_label(reading.ground_voltage)} rail.",
                 "Look for a tap between two resistors. " + CHECK)
    elif state == "bypass":
        cue = ("Check circuit marks the wiring. Explain shows where to trace it." if number == 1
               else "Trace between the taps. Which path takes you around the 330 Ω resistor?")
        lines = ("The two taps share a wire. That skips the 330 Ω bridge.", cue)
    elif state == "same_tap":
        lines = ("Both ends of the bridge are on one tap.",
                 "Find the other divider’s tap so the bridge can connect the two sides.")
    elif state == "open":
        issue = "One bridge end is open." if any(reading.attached) else "The bridge still needs both taps."
        if reading.bridge is None:
            issue = "The 330 Ω bridge is in Parts."
        elif reading.bridge_voltage is not None and isclose(reading.bridge_voltage, 0, abs_tol=1e-6):
            issue += " The probes can still read 0.00 V."
        clue = ("Follow each end of the bridge. Where does its path stop?" if number == 1
                else "The 330 Ω resistor needs a different divider tap at each end.")
        lines = (issue, clue)
    elif state == "unbalanced":
        lines = (f"The tap voltages differ by {value_label(abs(reading.bridge_voltage))}. Current crosses the bridge.",
                 "Compare the resistor values above and below each tap.")
    elif state == "wrong_level":
        lines = (f"Both taps match at {value_label(reading.sides[0].voltage)}. The target is 2.50 V.",
                 "Use two equal-value resistors on each divider to split the voltage in half.")
    elif state in ("balanced", "meter_open"):
        if state == "meter_open":
            action = "Take the meter to either divider tap."
        elif game.measured:
            action = "The bridge reading is recorded. Choose Finish level."
        else:
            action = "Take the bridge reading to check it."
        lines = ("Both taps sit at 2.50 V. The bridge reads 0.00 V across two separate taps.", action)
    elif len(circuit.parts) < len(circuit.lesson.modules):
        lines = ("Place the four divider resistors, the 330 Ω bridge and the meter.",
                 "Use equal resistor values within each divider.")
    else:
        lines = (circuit.lesson.hints[number - 1], CHECK)
    r, t, u, s, bridge, _ = circuit.lesson.modules
    goal = BridgeReading("balanced", 2.5, 0.0, (Side(r, t, None, 2.5), Side(u, s, None, 2.5)), bridge, "resistor")
    return BalanceHint(lines, reading, goal, volts, display, across=across,
                       hand=game.tips is not None, task=task, recorded=bool(game.measured))


def bridge_probe_note(game):
    """Explain a measured zero only when the hand probes are on this bridge."""
    if not PROBES[24][1].accepts(game.circuit, game.tips):
        return None
    reading = observe_bridge(game.circuit)
    state = reading.state
    if state == "open":
        return "Both probe orders give 0.00 V here. The bridge still needs to reach both taps."
    if state == "balanced":
        return "Two separate taps read 2.50 V each. Between them I measure 0.00 V."
    if state == "wrong_level":
        return "The taps match. Compare each one to ground to see the voltage level."
    if reading.bridge_voltage is not None and isclose(reading.bridge_voltage, 0, abs_tol=1e-6):
        return "The bridge probes read 0.00 V in either order. Choose Check circuit to trace the wiring."


@lru_cache(maxsize=16)
def resistor_art(part, vertical):
    image = pixel_part(part, vertical=vertical)
    crop = image.subsurface(image.get_bounding_rect())
    return pg.transform.scale(crop, (28, 64) if vertical else (80, 26))


def part_value(part):
    return f"{part.ohms / 1000:g} kΩ" if part.ohms >= 1000 else f"{part.ohms:g} Ω"


@dataclass(frozen=True)
class BalanceHint:
    lines: tuple
    actual: BridgeReading
    goal: BridgeReading | None = None
    volts: float | None = None
    display: str = ""
    across: bool = False
    hand: bool = False
    task: bool = False
    recorded: bool = False

    @property
    def state(self):
        return self.actual.state

    @property
    def bridge_voltage(self):
        return self.actual.bridge_voltage

    @property
    def sides(self):
        return self.actual.sides

    @staticmethod
    def event(c, page, event):
        return False

    def draw(self, c, page, age):
        if page != (0 if self.task else 1) or self.goal is None:
            return False
        c.box((74, 63, 1132, 520), DEEP, MINT)
        c.box((82, 71, 1116, 504), SEA, EDGE)
        center(c, "Balance bridge", (640, 97), 30, SUN, True)
        for rect in (LEFT, RIGHT):
            c.box(rect, DEEP, EDGE)
        name = "Across 330 Ω" if self.across else "M to ground"
        if self.actual.link:
            draw_bridge(c, LEFT, self.actual, "Your bridge", age)
            center(c, f"Board meter · {name}   {self.display}", (LEFT.centerx, LEFT.bottom - 24), 22, MINT)
        else:
            center(c, "Your board meter", (LEFT.centerx, LEFT.top + 36), 28, SUN, True)
            instrument(c, pg.Rect(LEFT.centerx - 169, LEFT.top + 153, 338, 132), name, self.volts, self.display)
        if self.task:
            self.references(c)
        else:
            draw_bridge(c, RIGHT, self.goal, "Target bridge", None)
            center(c, "Equal tap voltages give 0 V across the bridge.", (RIGHT.centerx, RIGHT.bottom - 24), 21, FOAM)
        return True

    def references(self, c):
        rect = RIGHT
        x = rect.centerx
        center(c, "Meter readings", (x, rect.y + 36), 28, SUN, True)
        for i, (label, value) in enumerate((("M to 0 V", self.actual.ground_voltage),
                                             ("Across 330 Ω", self.bridge_voltage))):
            y = rect.y + 114 + i * 126
            ink = MINT if i == int(self.across) and not self.hand else FOAM
            c.box((rect.x + 30, y, rect.w - 60, 103), SEA, ink if ink == MINT else EDGE)
            center(c, label, (x - 112, y + 30), 24, WHITE)
            caption = "Tap and ground" if i == 0 else "Between the two taps"
            center(c, caption, (x - 112, y + 71), 21, FOAM)
            center(c, value_label(value) if value is not None else "OPEN", (x + 109, y + 51), 30, ink, True)
        if self.recorded:
            note = "Bridge reading recorded."
        elif self.hand:
            note = "Your hand probes have their own reading."
        else:
            note = "Choose Done to take a reading on the board."
        center(c, note, (x, rect.bottom - 44), 22, FOAM)


def draw_bridge(c, rect, reading, title, age):
    """Keep current visible on both divider sides even at zero across the link."""
    center(c, title, (rect.centerx, rect.top + 34), 28, SUN, True)
    left, right = rect.x + 132, rect.right - 132
    top, tap, low = (rect.y + n for n in (99, 226, 365))
    lit = age is not None
    ink = YELLOW if lit else LOW_TRACE
    pg.draw.line(c.screen, "#bb5b56", (left, top), (right, top), 5)
    pg.draw.line(c.screen, "#497ab0", (left, low), (right, low), 5)
    center(c, "5 V", (left - 61, top), 22, WHITE)
    center(c, "0 V", (left - 61, low), 22, WHITE)
    for i, (x, side) in enumerate(zip((left, right), reading.sides, strict=True)):
        path = ((x, top), (x, low))
        pg.draw.line(c.screen, ink, *path, 5)
        if lit:
            pulse(c.screen, ((x, top + 12), (x, top + 48)) if c.reduced_motion else path,
                  (age % 2.4) / 2.2, steady=c.reduced_motion, radius=5)
        for part, y in ((side.upper, (top + tap) // 2), (side.lower, (tap + low) // 2)):
            image = resistor_art(part, True)
            c.screen.blit(image, image.get_rect(center=(x, y)))
            center(c, part_value(part), (x + (-56 if i == 0 else 56), y), 20, FOAM)
        center(c, value_label(side.voltage), (x + (-63 if i == 0 else 63), tap + 31), 23, MINT)
    draw_link(c, reading, left, right, tap, age)
    for i, x in enumerate((left, right)):
        pg.draw.circle(c.screen, DEEP, (x, tap), 11)
        pg.draw.circle(c.screen, MINT, (x, tap), 9, 3)
        if i == reading.meter_side:
            center(c, "M", (x + (-36 if i == 0 else 36), tap), 19, MINT, True)


def draw_link(c, reading, left, right, y, age):
    x = (left + right) // 2
    link, part = reading.link, reading.bridge
    if link == "wire":
        pg.draw.line(c.screen, GOLD if age is not None else LOW_TRACE, (left, y), (right, y), 6)
        center(c, "Wire joins taps", (x, y - 33), 24, GOLD)
        return
    if link == "same_tap":
        center(c, "Bridge on one tap", (x, y - 33), 22, GOLD)
        return
    if part is None:
        center(c, "330 Ω in Parts", (x, y - 33), 22, FOAM)
        return
    center(c, "330 Ω", (x, y - 33), 23, WHITE)
    if link == "gap":
        for start, direction, attached in zip((left, right), (1, -1), reading.attached, strict=True):
            stop = x - direction * 40
            if attached:
                pg.draw.line(c.screen, LOW_TRACE, (start, y), (stop, y), 4)
            else:
                end = stop - direction * 27
                pg.draw.line(c.screen, LOW_TRACE, (start, y), (end, y), 3)
                pg.draw.circle(c.screen, GOLD, (end, y), 5, 2)
        center(c, "Open end", (x, y + 34), 22, GOLD)
    else:
        current = 1000 * (reading.bridge_voltage or 0) / part.ohms
        hot = age is not None and not isclose(current, 0, abs_tol=1e-6)
        path = ((left, y), (right, y))
        pg.draw.line(c.screen, YELLOW if hot else LOW_TRACE, *path, 5)
        if hot:
            # Keep the arrow outside the part so the sprite cannot hide the steady marker.
            steady = ((x + 43, y), (right - 12, y)) if current > 0 else ((x - 43, y), (left + 12, y))
            trace = path if current > 0 else path[::-1]
            pulse(c.screen, steady if c.reduced_motion else trace,
                  (age % 1.8) / 1.6, steady=c.reduced_motion, radius=6)
        center(c, value_label(abs(current), "mA"), (x, y + 35), 23, MINT if hot else FOAM)
    image = resistor_art(part, False)
    c.screen.blit(image, image.get_rect(center=(x, y)))
