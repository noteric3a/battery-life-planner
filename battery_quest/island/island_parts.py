"""Pixel sprites shared by the inventory, drag preview and live breadboard."""

from functools import cache

import pygame as pg

from battery_quest.common.console import font
from battery_quest.common.led_flame import draw_led_flame
from battery_quest.workbench.bench_view import BAND_COLORS, resistor_bands

DARK, STEEL, SHINE, BRASS = "#101d30", "#8496aa", "#e1ebef", "#f7c36c"
CHIP_COLORS = {
    "NOT": "#ffa380",
    "AND": "#5be2cb",
    "OR": "#74bdff",
    "XOR": "#f9d669",
    "NAND": "#ce9aff",
    "NOR": "#ff92be",
    "DFF": "#c997f5",
    "AMP": "#ffaa71",
}
MARKS = {
    "A": (2, 5, 7, 5, 5),
    "C": (7, 4, 4, 4, 7),
    "D": (6, 5, 5, 5, 6),
    "F": (7, 4, 6, 4, 4),
    "I": (7, 2, 2, 2, 7),
    "K": (5, 5, 6, 5, 5),
    "M": (5, 7, 7, 5, 5),
    "N": (5, 7, 7, 7, 5),
    "O": (7, 5, 5, 5, 7),
    "P": (6, 5, 6, 4, 4),
    "R": (6, 5, 6, 5, 5),
    "S": (7, 4, 7, 1, 7),
    "T": (7, 2, 2, 2, 2),
    "U": (5, 5, 5, 5, 7),
    "V": (5, 5, 5, 5, 2),
    "X": (5, 5, 2, 5, 5),
    "-": (0, 0, 7, 0, 0),
    "5": (7, 4, 7, 1, 7),
    "Y": (5, 5, 2, 2, 2),
}


def stamp(s, label, x, y, ink=SHINE):
    """Paint each glyph directly onto the component's pixel grid."""
    for i, char in enumerate(label):
        for j, row in enumerate(MARKS[char]):
            for k in range(3):
                if row & (4 >> k):
                    s.set_at((x + 4 * i + k, y + j), ink)


def chip(s, label, tint, power, pins=14):
    """Draw a pin package with a stamped device name and a power indicator."""
    contacts = (7, 19, 32, 44) if pins == 8 else range(9, 48, 6)
    for x in contacts:
        s.fill(STEEL, (x, 0, 4, 18))
        s.fill(SHINE, (x, 1, 2, 16))
    s.fill(DARK, (5, 3, 44, 13))
    s.fill("#3d5268", (6, 3, 42, 11))
    s.fill("#222d42", (6, 5, 42, 9))
    pg.draw.circle(s, DARK, (6, 9), 3)
    s.fill(tint, (11, 6, 3, 6))
    stamp(s, label, 28 - len(label) * 2, 7)
    s.fill("#79ffc5" if power else "#54677b", (42, 7, 3, 3))


def chip_label(m):
    """Choose the short marking that fits on this chip package."""
    if m.op in ("COPY", "MASK"):
        return "MCU"
    return m.op or {"D flip-flop": "DFF", "Op-amp": "AMP"}[m.label]


@cache
def chip_face(label, op, active, size):
    """The package only. Mounted legs are drawn at the board's actual contacts."""
    face = pg.Surface(size, pg.SRCALPHA)
    box = face.get_rect()
    x, y = box.center
    pg.draw.rect(face, DARK, box, border_radius=4)
    if label == "MCU":
        pg.draw.rect(face, "#148078" if op == "COPY" else "#3564aa", box.inflate(-4, -4))
        face.fill(STEEL, (0, y - 8, 14, 16))
        face.fill(SHINE, (1, y - 6, 10, 12))
        face.fill(DARK, (x - 26, y - 10, 52, 20))
        face.fill(BRASS, (box.w - 19, y + 3, 12, 4))
    else:
        pg.draw.rect(face, "#435870", box.inflate(-4, -4), border_radius=2)
        face.fill("#222d42", (2, 5, box.w - 4, box.h - 9))
        pg.draw.circle(face, DARK, (1, y), 5)
        face.fill(CHIP_COLORS[label], (10, y - 6, 5, 12))
        if label == "AMP":
            pg.draw.circle(face, BRASS, (10, box.h - 10), 3)
    light = "#79ffc5" if active else "#54677b"
    face.fill(light, (box.w - 15, y - (7 if label == "MCU" else 3), 6, 6))
    text = font(16, True).render(label, False, SHINE)
    face.blit(text, text.get_rect(center=box.center))
    return face


def draw_chip(screen, module, contacts, rect, active):
    """Each silver leg meets one labeled hole, with no extra inventory-icon pins."""
    for x, y in contacts:
        end = (x, rect.centery)
        for width, color in ((9, DARK), (7, STEEL), (3, SHINE)):
            pg.draw.line(screen, color, (x, y), end, width)
    screen.blit(chip_face(chip_label(module), module.op, active, rect.size), rect)
    if module.op in ("COPY", "MASK"):
        for x, y in contacts:
            edge = rect.top + 1 if y < rect.top else rect.bottom - 5
            screen.fill(BRASS, (x - 3, edge, 7, 4))
            screen.fill(DARK, (x - 1, edge + 1, 3, 2))


def lamp(s, art, lit):
    """Shade the LED lens and add highlights appropriate to its color and state."""
    edge, glass, high = {
        "green_led": ("#0a573d", "#209862", "#72ff99"),
        "blue_led": ("#173b85", "#2879ce", "#82e9ff"),
    }.get(art, ("#792b36", "#bd4747", "#ff7558"))
    for x in (14, 32):
        s.fill(STEEL, (x, 8, 8, 3))
        s.fill(SHINE, (x, 8, 8, 1))
    pg.draw.circle(s, edge, (27, 9), 9)
    pg.draw.circle(s, high if lit else glass, (27, 8), 7)
    pg.draw.circle(s, "#ffffb4" if lit else edge, (28, 9), 5)
    s.fill("#ffffff" if lit else high, (23, 4, 4, 3))
    s.fill(SHINE, (24, 4, 2, 2))
    s.fill(edge, (19, 14, 16, 2))
    if lit:
        for x in (11, 40):
            for y in (2, 13):
                s.fill("#fff180", (x, y, 4, 2))


def resistor(s, value):
    """Draw the axial leads, resistor body and value-specific bands."""
    s.fill(STEEL, (1, 8, 52, 3))
    s.fill(SHINE, (1, 8, 52, 1))
    for box, color in (
        ((8, 4, 38, 11), DARK),
        ((10, 3, 34, 13), DARK),
        ((9, 5, 36, 9), "#80aaba"),
        ((11, 4, 32, 10), "#aad5df"),
    ):
        s.fill(color, box)
    for x, name in zip((12, 18, 24, 30, 38), resistor_bands(value)):
        s.fill(BAND_COLORS[name], (x, 4, 3, 10))
    s.fill((255, 255, 255, 65), (10, 6, 34, 1), pg.BLEND_RGB_ADD)


def button_offset(i, count):
    """Horizontal offset from the sprite center, in unscaled pixels."""
    return (2 * i - count + 1) * 9


def switches(s, bits):
    """Place each button face at the height corresponding to its pressed state."""
    for i, value in enumerate(bits):
        x = 27 + button_offset(i, len(bits))
        s.fill(DARK, (x - 8, 1, 16, 16))
        s.fill(STEEL, (x - 7, 2, 14, 13))
        for dx in (-6, 5):
            for y in (3, 12):
                s.fill(SHINE, (x + dx, y, 2, 2))
        pg.draw.circle(s, DARK, (x, 9), 6)
        pg.draw.circle(s, "#34ed9c" if value else "#d8533c", (x, 9 if value else 7), 5)
        s.fill("#fff2ce", (x - 2, 6 if value else 4, 4, 1))


@cache
def pixel_part(m, state=(), scale=1):
    """Render a component in the specified state and scale its pixel artwork."""
    if scale != 1:
        return pg.transform.scale_by(pixel_part(m, state), scale)
    s = pg.Surface((54, 18), pg.SRCALPHA)
    active = bool(state and state[0])
    if m.led:
        lamp(s, m.profile.art, active)
    elif m.ohms:
        resistor(s, m.ohms)
    elif m.label.startswith("Button"):
        switches(s, state or (0,) * len(m.pins))
    elif m.label == "Closed switch":
        s.fill(DARK, (9, 2, 36, 15))
        s.fill(STEEL, (10, 3, 34, 12))
        s.fill(DARK, (13, 4, 28, 10))
        s.fill("#ed796a" if active else "#5aedb2", (15, 6, 24, 6))
        x = 14 if active else 27
        s.fill(SHINE, (x, 3, 13, 12))
        for d in (2, 6, 10):
            s.fill(STEEL, (x + d, 5, 1, 8))
    elif m.op in ("MASK", "COPY"):
        s.fill(DARK, (2, 0, 50, 18))
        s.fill("#148078" if m.op == "COPY" else "#3564aa", (3, 1, 48, 16))
        for x in range(5, 50, 5):
            for y in (1, 15):
                s.fill(BRASS, (x, y, 3, 2))
                s.fill(DARK, (x + 1, y, 1, 1))
        s.fill(STEEL, (0, 5, 9, 9))
        s.fill(SHINE, (1, 6, 7, 6))
        s.fill(DARK, (13, 4, 22, 10))
        stamp(s, "MCU", 18, 6)
        s.fill("#97fab7" if active else "#666f72", (39, 5, 4, 3))
        s.fill(BRASS, (39, 10, 7, 2))
    elif m.label in ("Meter", "Wave source", "−5 V supply"):
        s.fill(DARK, (6, 0, 42, 18))
        s.fill("#f1ad40", (7, 1, 40, 16))
        s.fill("#173e47", (9, 3, 27, 12))
        if m.label == "Wave source":
            pg.draw.lines(s, "#5cffe0", False, [(10, 9), (13, 5), (17, 5), (24, 13), (28, 13), (34, 5)], 2)
        elif m.label == "Meter":
            pg.draw.line(s, SHINE, (12, 5), (33, 5))
            pg.draw.line(s, "#ff8d62", (23, 13), (29 if active else 13, 6), 2)
        else:
            stamp(s, "-5V", 17, 7)
        for y, col in ((5, "#bc3931"), (12, DARK)):
            pg.draw.circle(s, col, (41, y), 3)
    else:
        label = chip_label(m)
        chip(s, label, CHIP_COLORS[label], active, 8 if label == "AMP" else 14)
    return s


def icon_state(g, m):
    """Collect the live pin or switch values that affect the component's appearance."""
    if m.led:
        state = (g.is_lit(m.pins[0]),)
    elif m.label.startswith("Button"):
        state = tuple(g.bits[p] for p in m.pins)
    elif m.label == "Closed switch":
        state = (g.switch_open,)
    elif g.live:
        state = (g.live.levels.get(m.pins[-1], 0),)
    else:
        state = (not g.circuit.error,)
    return state


def icon(g, m, scale=1):
    """Return the scaled component sprite for the current board state."""
    return pixel_part(m, icon_state(g, m), scale)


def draw_live_part(c, module, center, state=()):
    """Draw a live demonstration sprite with a small flame for a lit LED."""
    if module.led and state and state[0]:
        x, y = center
        draw_led_flame(c.screen, (x, y - 9), module.profile.art, c.motion_time, scale=1)
    image = pixel_part(module, state, 2)
    c.screen.blit(image, image.get_rect(center=center))
