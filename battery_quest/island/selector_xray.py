"""A hover cutaway of the selector, shared by its exercise and reference cards."""

from typing import NamedTuple

import pygame as pg

from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.island.gate_display import TRACE, moving_bit
from battery_quest.island.island_art import center


class Signals(NamedTuple):
    inverted: int
    upper: int
    lower: int
    output: int


def example(a, b, select):
    """Practice and the two paper examples have no physical breadboard."""
    inverted = 1 - select
    upper, lower = a & inverted, b & select
    return Signals(inverted, upper, lower, upper | lower)


def live(game):
    """Group the physical ANDs by source, even if a player swapped the two chips."""
    circuit, row = game.circuit, game.live
    if not game.can_select:
        return
    branches = {}
    for gate in circuit.blocks:
        if gate.op == "AND":
            a, b, out = gate.pins
            sources = {circuit.signal_source(circuit.nodes[p]) for p in (a, b)}
            if sources == {"A", "N"}:
                branches["A"] = out
            elif sources == {"B", "C"}:
                branches["B"] = out
    if len(branches) != 2:
        return
    pins = ("N", branches["A"], branches["B"], "O")
    if all(row.levels.get(p) in (0, 1) for p in pins):
        return Signals(*(row.levels[p] for p in pins))


# All coordinates below are relative to the original symbol's center.
FACE = pg.Rect(-116, -90, 254, 180)
QUIET = "#7691aa"
GLASS = "#0b2436"
RIM = "#65ccca"


def reveal(c, key, x, y, pinned=False, *, allow_hover=True):
    """Enter on the sloping body. Keep it open while tracing the wider cutaway."""
    dx, dy = c.pointer[0] - x, c.pointer[1] - y
    inside = abs(dx) <= 75 and abs(dy) <= 66 - 38 * dx / 146
    tag = (key, "mux x-ray")
    previous = c.menu.last_slides.get(tag)
    tracing = previous and previous.target and FACE.collidepoint(dx, dy)
    active = pinned or (allow_hover and (inside or bool(tracing)))
    slide = c.menu.motion(c, tag, int(active), .28)
    if active:
        if c.reduced_motion or slide.target == slide.origin:
            return 1.
        return min(1., (c.animation_time - slide.start) / slide.duration)


def gate(c, x, y, name, bit, color):
    """Use a flat back on AND and a curved back on OR."""
    if name == "AND":
        shape = ((-28, -22), (8, -22), (18, -19), (25, -12), (29, -4),
                 (29, 4), (25, 12), (18, 19), (8, 22), (-28, 22))
    else:
        shape = ((-30, -24), (-9, -23), (8, -18), (22, -9), (29, 0), (22, 9),
                 (8, 18), (-9, 23), (-30, 24), (-23, 12), (-21, 0), (-23, -12))
    edge = [(x + u, y + v) for u, v in shape]
    pg.draw.polygon(c.screen, "#254052" if color == QUIET else "#28505a", edge)
    pg.draw.lines(c.screen, color, True, edge, 2)
    center(c, name, (x - 2, y - 9), 16, WHITE)
    center(c, bit, (x - 2, y + 9), 15, TRACE[bit], True)


def draw(c, x, y, bits, signals, scan, *, ages=None, paper=False):
    """Gold follows the selected data. Mint carries C and its inverse."""
    a, b, select = bits
    panel = FACE.move(x, y)
    c.box(panel, GLASS, RIM)
    for px in range(panel.left + 7, panel.right - 3, 12):
        for py in range(panel.top + 6, panel.bottom - 3, 12):
            c.box((px, py, 2, 2), "#183b4d")
    for cx, cy, dx, dy in ((panel.left, panel.top, 1, 1), (panel.right - 1, panel.top, -1, 1),
                           (panel.left, panel.bottom - 1, 1, -1), (panel.right - 1, panel.bottom - 1, -1, -1)):
        pg.draw.lines(c.screen, MINT, False, ((cx + 9 * dx, cy), (cx, cy), (cx, cy + 9 * dy)), 3)
    center(c, "X-RAY", (x - 65, y - 68), 16, MINT, True)
    if signals is None:
        center(c, "Check the wiring", (x + 9, y), 22, WHITE)
        return

    def wire(ink, *points):
        path = tuple((x + u, y + v) for u, v in points)
        pg.draw.lines(c.screen, ink, False, path, 3)
        return path

    # Leave a gap where C crosses B. Only the marked junction splits a signal.
    selector = wire(MINT, (0, 91), (0, 74), (-101, 74), (-101, 47))
    wire(MINT, (-101, 33), (-101, -20), (-83, -20))
    direct = wire(MINT, (-101, 22), (-15, 22))
    pg.draw.circle(c.screen, MINT, (x - 101, y + 22), 5)
    inverse = wire(MINT, (-35, -20), (-15, -20))
    # Reveal traces the whole diagram once. After that, only C can replay the control lines.
    inputs = tuple(min(scan, ages[pin]) for pin in "AB") if ages else (scan, scan)
    control = min(scan, ages["C"]) if ages else scan
    if control < .23:
        moving_bit(c.screen, selector, select, control / .23, size=4)
    elif control < .42:
        moving_bit(c.screen, direct, select, (control - .23) / .19, size=4)
        if control >= .33:
            moving_bit(c.screen, inverse, signals.inverted, (control - .33) / .09, size=4)
    triangle = ((x - 84, y - 35), (x - 43, y - 20), (x - 84, y - 5))
    pg.draw.polygon(c.screen, "#164f54", triangle)
    pg.draw.lines(c.screen, MINT, True, triangle, 2)
    pg.draw.circle(c.screen, GLASS, (x - 39, y - 20), 5)
    pg.draw.circle(c.screen, MINT, (x - 39, y - 20), 5, 2)
    center(c, "NOT", (x - 63, y + 8), 16, WHITE)
    center(c, signals.inverted, (x - 71, y - 20), 14, TRACE[signals.inverted], True)
    join = 97 if paper else 104
    # The selected route follows its input or a new choice. A change on the
    # other input reaches its own AND but cannot restart the trip to the lamp.
    travel = min(control, inputs[select])
    for index, direction in enumerate((-1, 1)):
        ink = GOLD if index == select else QUIET
        end = 31 * direction
        incoming = wire(ink, (-116, 40 * direction), (-14, 40 * direction))
        outgoing = wire(ink, (43, end), (60, end), (60, 11 * direction), (join - 22, 11 * direction))
        bit = (signals.upper, signals.lower)[index]
        gate(c, x + 14, y + end, "AND", bit, ink)
        approach = travel if index == select else inputs[index]
        if 0 <= approach < .42:
            moving_bit(c.screen, incoming, (a, b)[index], approach / .42, size=5)
        elif index == select and .42 <= travel < .8:
            moving_bit(c.screen, outgoing, bit, (travel - .42) / .38, size=5)
    gate(c, x + join, y, "OR", signals.output, GOLD)
    end = 142 if paper else 155
    result = wire(GOLD, (join + 29, 0), (end, 0))
    if paper:
        pg.draw.polygon(c.screen, GOLD, ((x + 130, y - 6), (x + end, y), (x + 130, y + 6)))
    if .8 <= travel < 1:
        moving_bit(c.screen, result, signals.output, (travel - .8) / .2, size=4)
    center(c, f"{'BA'[select]} stops", (x - 57, y + 60), 17, WHITE)
    center(c, f"{'AB'[select]} passes", (x + 84, y + 68), 17, GOLD)
    if scan < 1:
        px = panel.left + round((panel.w - 3) * scan)
        c.box((px, panel.y + 2, 2, panel.h - 4), MINT)
