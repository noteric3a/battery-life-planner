"""Meter Bay fixtures. A named test pad is an ordinary breadboard contact."""

from functools import cache

import pygame as pg

import island_board
from bench_view import component_image
from console import GOLD, INK, MINT, MUTED, WHITE, font
from island_art import DEEP, center
from island_board import BOARD, CONTACTS, arch, plastic, point
from island_parts import resistor
from wiring import TOP_MINUS, TOP_PLUS, hole, strip

PADS = {
    "+": (1, TOP_PLUS),
    "-": (27, TOP_MINUS),
    "A": (6, 1),
    "B": (15, 1),
    "C": (24, 1),
    "D": (6, 8),
    "E": (15, 8),
    "F": (24, 8),
}
POSITIVE, RETURN, JUMPER = "#c53f36", "#196bab", "#158467"


def pad(name):
    return hole(0, *PADS[name])


def contact(pos):
    return island_board.contact(pos, 0)


@cache
def _part(ohms, capacitance):
    if capacitance:
        sprite, _ = component_image("capacitor", False, capacitance_nf=round(capacitance * 1e9))
    else:
        sprite = pg.Surface((54, 18), pg.SRCALPHA)
        resistor(sprite, ohms)
    return pg.transform.scale_by(sprite, 2)


def _component(c, a, b, value, capacitor=False, hidden=False):
    # Stagger the legs on a shared strip so each part gets its own pair of holes.
    left, right = sorted((PADS[a][0], PADS[b][0]))
    row = 2 if left == PADS["A"][0] else 3
    if PADS[a][1] >= 5:
        row = 9 - row
    start = point(hole(0, left, row))
    end = point(hole(0, right, row))
    x, y = (start[0] + end[0]) // 2, start[1]
    span = 20 if capacitor else 46
    for color, width in (("#435663", 6), ("#c5d4db", 3)):
        pg.draw.line(c.screen, color, start, (x - span, y), width)
        pg.draw.line(c.screen, color, (x + span, y), end, width)
    for pos in (start, end):
        pg.draw.circle(c.screen, DEEP, pos, 6)
        pg.draw.circle(c.screen, "#c5d4db", pos, 4)
    if capacitor:
        image = _part(0, value)
        rect = image.get_rect(center=(x, y - 14))
        text = f"{value * 1e9:g} nF"
    else:
        image = _part(0 if hidden else value, 0)
        rect = image.get_rect(center=(x, y - 1))
        text = f"{value / 1000:g} kΩ" if value >= 1000 else f"{value:g} Ω"
        if hidden:
            text = "?"
    c.screen.blit(image, rect)
    label = font(15, True).render(text, True, GOLD if hidden else WHITE)
    name = label.get_rect(center=(x, y + (36 if capacitor or row > 4 else -35)))
    pg.draw.rect(c.screen, DEEP, name.inflate(16, 5), border_radius=5)
    c.screen.blit(label, name)


def _link(c, link, opened):
    a, b = link
    if a in "+-" or b in "+-":
        rail, other = (a, b) if a in "+-" else (b, a)
        col, row = PADS[other]
        rail_col = col - 2 if rail == "+" else col + 1
        start = point(hole(0, rail_col, PADS[rail][1]))
        end = point(hole(0, col, 0 if row < 5 else 9))
        color = POSITIVE if rail == "+" else RETURN
    else:
        start = point(hole(0, PADS[a][0], 4 if PADS[a][1] < 5 else 5))
        end = point(hole(0, PADS[b][0], 4 if PADS[b][1] < 5 else 5))
        color = JUMPER
    path = arch(start, end)
    if opened:
        for i in range(0, len(path) - 1, 5):
            pg.draw.lines(c.screen, DEEP, False, path[i : i + 3], 6)
            pg.draw.lines(c.screen, GOLD, False, path[i : i + 3], 3)
    else:
        pg.draw.lines(c.screen, "#495660", False, path, 8)
        pg.draw.lines(c.screen, color, False, path, 5)
    for pos in (start, end):
        pg.draw.circle(c.screen, DEEP, pos, 7)
        pg.draw.circle(c.screen, GOLD if opened else color, pos, 5)


def _supply(c, rig, powered, frequency):
    for rail, color in (("+", POSITIVE), ("-", RETURN)):
        y = point(pad(rail))[1]
        pg.draw.line(c.screen, color if powered else "#85878a", (18, y), (70, y), 5)
    source = f"{rig.volts:g} V DC"
    if rig.hz:
        source = f"Sine   {frequency:g} Hz   ·   2 V peak   ·   2.5 V offset"
    label = font(15).render(source, True, WHITE)
    pg.draw.rect(c.screen, DEEP, (38, 379, 92 + label.get_width(), 28), border_radius=5)
    pg.draw.circle(c.screen, MINT if powered else "#818b99", (53, 393), 5)
    center(c, "ON" if powered else "OFF", (83, 393), 14, MINT if powered else MUTED, True)
    c.screen.blit(label, label.get_rect(midleft=(116, 393)))


def _probe(screen, tip, red, marked):
    x, y = point(tip)
    dx = -1 if red else 1
    dy = 1 if y < 240 or 395 < y < 550 else -1
    body, shine = ("#e03534", "#ff9481") if red else ("#141b2a", "#657086")

    def along(n, offset=0):
        return x + round(n - 0.6 * offset) * dx, y + round(n * 0.6 + offset) * dy

    # The metal point touches the edge of the pad, leaving its letter readable.
    start = along(9 if marked else 0)
    pg.draw.line(screen, DEEP, start, along(30), 5)
    pg.draw.line(screen, "#d2e3ea", start, along(30), 2)
    shape = [(23, -2), (31, -7), (62, -7), (66, -4), (66, 4), (62, 7), (31, 7), (23, 2)]
    grip = [along(n, offset) for n, offset in shape]
    pg.draw.polygon(screen, body, grip)
    pg.draw.polygon(screen, INK, grip, 2)
    pg.draw.line(screen, shine, along(31, -3), along(60, -3), 3)
    for n in (32, 51, 56, 61):
        r = 10 if n == 32 else 5
        pg.draw.line(screen, INK, along(n, -r), along(n, r), 3)
    if not marked:
        pg.draw.circle(screen, DEEP, (x, y), 7)
        pg.draw.circle(screen, body, (x, y), 6)
        pg.draw.circle(screen, WHITE, (x, y), 2)


def draw_bench(c, rig, red, black, powered, linked, highlight, pointer, frequency):
    screen = c.screen
    screen.blit(plastic(), BOARD)
    hover = contact(pointer) if pointer else None
    pads = {pad(name): name for name in "+-" + rig.points}
    used = {strip(h) for h in pads if h[3] >= 0}
    for h in CONTACTS:
        if hover and strip(h) == strip(hover):
            pg.draw.circle(screen, "#00856c", point(h), 10, 3)
        elif strip(h) in used:
            pg.draw.circle(screen, "#518094", point(h), 9, 2)
    _supply(c, rig, powered, frequency)
    for link in rig.links:
        _link(c, link, False)
    if rig.gap:
        _link(c, rig.gap, not linked)
    for index, (a, b, value) in enumerate(rig.resistors):
        _component(c, a, b, value, hidden=rig.hidden and index == len(rig.resistors) - 1)
    if rig.capacitor:
        _component(c, *rig.capacitor, capacitor=True)
    if red:
        _probe(screen, red, True, red in pads)
    if black:
        _probe(screen, black, False, black in pads)
    for h, name in pads.items():
        pos = point(h)
        if name == highlight:
            pg.draw.circle(screen, "#975917", pos, 18)
            pg.draw.circle(screen, "#ffcb38", pos, 17)
        elif h == hover:
            pg.draw.circle(screen, "#00856c", pos, 15)
        face = {"+": POSITIVE, "-": RETURN}.get(name, "#a7e2ee")
        pg.draw.circle(screen, DEEP, pos, 12)
        pg.draw.circle(screen, face, pos, 10)
        center(c, "−" if name == "-" else name, pos, 15, WHITE if name in "+-" else INK, True)
