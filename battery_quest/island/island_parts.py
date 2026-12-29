"""Pixel sprites shared by the inventory, drag preview and live breadboard."""

from functools import cache, lru_cache

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.common.led_flame import draw_led_flame
from battery_quest.island import inspection_belt
from battery_quest.island.fixtures import FIXTURE_SPRITE, SIGNAL_ART, clock_frame, draw_fixture
from battery_quest.island.island_art import DEEP
from battery_quest.island.island_gauges import live_face, transmitter_face
from battery_quest.island.island_nano import NANO, NANO_HEADER
from battery_quest.island.pier_instruments import wave_generator
from battery_quest.workbench.artwork import HEIGHT, board_art, pin_positions
from battery_quest.workbench.bench_view import BAND_COLORS, resistor_bands

DARK, STEEL, SHINE, BRASS = "#101d30", "#8496aa", "#e1ebef", "#f7c36c"
ENABLED = "#77ffb2"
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
    "B": (6, 5, 6, 5, 6),
    "C": (7, 4, 4, 4, 7),
    "D": (6, 5, 5, 5, 6),
    "E": (7, 4, 6, 4, 7),
    "F": (7, 4, 6, 4, 4),
    "I": (7, 2, 2, 2, 7),
    "J": (7, 1, 1, 5, 7),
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
    "+": (0, 2, 7, 2, 0),
    "-": (0, 0, 7, 0, 0),
    "0": (7, 5, 5, 5, 7),
    "1": (2, 6, 2, 2, 7),
    "5": (7, 4, 7, 1, 7),
    "?": (7, 1, 2, 0, 2),
    "Y": (5, 5, 2, 2, 2),
}


def ordered_lamps(level):
    """Match the order in the truth table, keeping physical order for passive circuits."""
    lamps = [m for m in level.modules if m.led]
    if len(lamps) == 2 and "L1" in level.outputs and "L0" in level.outputs:
        lamps.sort(key=lambda m: level.outputs.index(m.pins[0]))
    return lamps


def scene_lamps(level, number):
    """Place Lighthouse's named fixtures west to east without changing bit order."""
    lamps = ordered_lamps(level)
    if number == 20:
        lamps.sort(key=lambda lamp: lamp.fixture != "west")
    return lamps


def stamp(s, label, x, y, ink=SHINE):
    """Paint each glyph directly onto the component's pixel grid."""
    for i, char in enumerate(label):
        for j, row in enumerate(MARKS[char]):
            for k in range(3):
                if row & (4 >> k):
                    s.set_at((x + 4 * i + k, y + j), ink)


def inverter_icon(s, state):
    """Repeat the gate's four pins and enable light on the smaller library sprite."""
    for x in (9, 21, 33, 45):
        s.fill(STEEL, (x - 2, 0, 5, 6))
        s.fill(SHINE, (x - 1, 0, 2, 6))
    s.fill(DARK, (3, 3, 48, 15))
    output = state[0] if state else None
    if len(state) == 3:
        _, incoming, enabled = state
    else:
        enabled = output is not None
        incoming = 1 - output if enabled else None
    pg.draw.rect(s, ENABLED if enabled else STEEL, (4, 4, 46, 13), 1)
    s.fill(ENABLED if enabled else "#384865", (18, 6, 18, 9))
    stamp(s, "NOT", 22, 8, DARK if enabled else SHINE)
    for x, bit in ((10, incoming), (41, output)):
        stamp(s, "?" if bit is None else str(int(bit)), x, 8, SHINE if enabled else STEEL)


def chip(s, label, tint, output, pins=14):
    """Draw a pin package with a stamped name and its live output."""
    contacts = (7, 19, 32, 44) if pins == 8 else range(9, 48, 6)
    for x in contacts:
        s.fill(STEEL, (x, 0, 4, 18))
        s.fill(SHINE, (x, 1, 2, 16))
    s.fill(DARK, (5, 3, 44, 13))
    s.fill("#3d5268", (6, 3, 42, 11))
    s.fill("#222d42", (6, 5, 42, 9))
    s.fill(tint, (8, 3, 38, 1))
    pg.draw.circle(s, DARK, (6, 9), 3)
    s.blit(symbol(label), (6, 4))
    stamp(s, label, 30 - len(label) * 2, 7)
    s.fill(DARK, (40, 6, 6, 7))
    if output is None:
        stamp(s, "?", 42, 7, BRASS)
    elif output:
        s.fill("#79ffc5", (41, 7, 4, 5))
    else:
        pg.draw.rect(s, STEEL, (41, 7, 4, 5), 1)


@cache
def symbol(label):
    """Give each logical symbol the right number of leads and a distinct silhouette."""
    s = pg.Surface((15, 11), pg.SRCALPHA)
    col = CHIP_COLORS[label]
    s.fill(col, (9, 5, 6, 1))
    if label == "DFF":
        s.fill(col, (0, 5, 3, 1))
        s.fill(col, (2, 0, 11, 11))
        s.fill(DARK, (3, 1, 9, 9))
        pg.draw.lines(s, col, False, [(2, 3), (5, 5), (2, 7)])
        stamp(s, "D", 7, 3, col)
        return s
    for row in ((5,) if label == "NOT" else (3, 7)):
        s.fill(col, (0, row, 7, 1))
    if label in ("AMP", "NOT"):
        pg.draw.polygon(s, col, [(3, 0), (10, 5), (3, 10)])
    elif label in ("AND", "NAND"):
        s.fill(col, (3, 1, 5, 9))
        s.fill(col, (8, 2, 2, 7))
        s.fill(col, (10, 4, 1, 3))
    else:
        x = 5 if label == "XOR" else 2
        pg.draw.polygon(s, col, [(x, 1), (8, 2), (11, 5), (8, 8), (x, 9), (x + 2, 5)])
        if label == "XOR":
            pg.draw.lines(s, col, False, [(2, 1), (4, 5), (2, 9)])
    if label in ("NOT", "NAND", "NOR"):
        pg.draw.circle(s, col, (12, 5), 2)
        s.fill(DARK, (11, 4, 2, 2))
    return s


@cache
def lab_symbol(label, enabled):
    """Larger pixel gates with separate XOR arcs and centered inversion bubbles."""
    art = pg.Surface((45, 33), pg.SRCALPHA)
    ink = pg.Color(CHIP_COLORS[label])
    light, shade = ink.lerp(WHITE, .6), ink.lerp(DEEP, .5)
    for y in ((16,) if label == "NOT" else (10, 22)):
        art.fill(ink, (0, y - 1, 17, 3))
    art.fill(ink, (27, 15, 18, 3))
    if label == "NOT":
        top = [(8, 1), (31, 16)]
    elif label in ("AND", "NAND"):
        top = [(8, 3), (20, 3), (25, 5), (29, 9), (31, 14), (31, 16)]
    else:
        x = 11 if label == "XOR" else 6
        top = [(x + 5, 16), (x + 4, 10), (x, 3), (15, 4), (22, 6), (27, 10), (31, 16)]
        if label == "XOR":
            pg.draw.lines(art, ink, False, [(4, 3), (8, 10), (9, 16), (8, 22), (4, 29)], 2)
    bottom = [(x, 32 - y) for x, y in reversed(top)]
    pg.draw.polygon(art, ink, top + bottom)
    pg.draw.lines(art, light, False, top, 2)
    pg.draw.lines(art, shade, False, bottom, 2)
    if label in ("NOT", "NAND", "NOR"):
        for r, color in ((5, ink), (3, DEEP)):
            pg.draw.polygon(art, color, [(35 + dx, 16 + dy) for dx, dy in (
                (-r, -1), (-1, -r), (1, -r), (r, -1), (r, 1), (1, r), (-1, r), (-r, 1))])
        art.fill(light, (34, 11, 3, 2))
    if not enabled:
        art.set_alpha(95)
    return pg.transform.scale_by(art, 4)


def chip_label(m):
    """Choose the short marking that fits on this chip package."""
    return m.op or {"D flip-flop": "DFF", "Op-amp": "AMP"}[m.label]


def lettering(face, name, pos, ink, space):
    """Scale the tiny printed lettering by whole pixels so every stroke survives."""
    text = pg.Surface((len(name) * 4 - 1, 5), pg.SRCALPHA)
    stamp(text, name, 0, 0, ink)
    scale = min(3, max(1, space // text.get_width()))
    text = pg.transform.scale_by(text, (scale, 2))
    # The middle column of a 3x5 N becomes a solid block when enlarged.
    if scale >= 2:
        for i, char in enumerate(name):
            if char == "N":
                x = i * 4 * scale
                text.fill((0, 0, 0, 0), (x + scale, 0, scale, 10))
                pg.draw.line(text, ink, (x + scale - 1, 1), (x + 2 * scale, 8), 2)
    face.blit(text, text.get_rect(center=pos))


def draw_amplifier(face, amp, phase):
    """The triangle points to pin 6. Only external feedback lights the minus lead."""
    y = face.get_height() // 2
    power, bias, loop = amp.paths if amp else (False, False, False)
    sensing = amp and amp.sensing
    driving = amp and amp.following
    off = "#4c647d"
    # The top row runs from 8 to 5 and the bottom row from 1 to 4.
    pg.draw.lines(face, BRASS if power else off, False, ((34, 20), (34, 25), (14, 25), (14, y), (36, y)), 3)
    pg.draw.lines(face, BRASS if bias else off, False, ((84, face.get_height() - 21), (84, y), (56, y)), 3)
    for x, on, color in ((34, loop, "#ce8aff"), (59, sensing, "#ffce29")):
        pg.draw.line(face, color if on else off, (x, face.get_height() - 21), (x, y + 13), 3)
    pg.draw.lines(face, "#ce8aff" if driving else off, False, ((46, y - 15), (46, 23), (59, 23), (59, 20)), 3)
    triangle = ((46, y - 17), (22, y + 14), (71, y + 14))
    pg.draw.polygon(face, "#125046" if driving else "#293859", triangle)
    pg.draw.polygon(face, ENABLED if driving else CHIP_COLORS["AMP"], triangle, 3)
    lettering(face, "-", (38, y + 6), SHINE, 9)
    lettering(face, "+", (55, y + 6), SHINE, 9)
    if driving:
        # Direction of the signal only. The inputs of the ideal amplifier draw no current.
        if phase is None:
            pg.draw.polygon(face, MINT, ((46, y - 9), (41, y - 2), (51, y - 2)))
        else:
            path = ((59, y + 20), (59, y + 16), (47, y + 10), (47, y + 5), (46, y),
                    (46, y - 5), (46, y - 10), (46, y - 15), (46, 23), (52, 23), (59, 23))
            if phase < len(path):
                px, py = path[phase]
                face.fill("#ffce29" if phase < 4 else "#e6bfff", (px - 2, py - 2, 5, 5))


@cache
def chip_face(label, active, size, *, amp=None, phase=None):
    """The package only. Mounted legs are drawn at the board's actual contacts."""
    face = pg.Surface(size, pg.SRCALPHA)
    box = face.get_rect()
    y = box.centery
    tint = CHIP_COLORS[label]
    face.fill(DARK)
    face.fill("#3c4c67", (2, 2, box.w - 4, box.h - 5))
    face.fill("#18223a", (3, 5, box.w - 6, box.h - 10))
    face.fill(tint, (6, 2, box.w - 12, 2))
    for x in (1, box.w - 4):
        face.fill(STEEL, (x, 3, 3, 3))
        face.fill(STEEL, (x, box.h - 6, 3, 3))
    # The amplifier straddles the gap. Its two rows read in opposite directions.
    if label == "AMP":
        for row, groups in ((14, ("NC", "+5", "OUT", "NC")), (box.h - 14, ("NC", "-", "+", "-5"))):
            for i, tag in enumerate(groups):
                ink = STEEL if tag == "NC" else BRASS if "5" in tag else "#88e2ff"
                lettering(face, tag, (9 + 25 * i, row), ink, 22 if tag == "OUT" else 20)
        face.fill(tint, (5, box.h - 7, 7, 2))
        draw_amplifier(face, amp, phase)
        return face
    scale = 2 if box.w >= 90 else 1
    mark = pg.transform.scale_by(symbol(label), scale)
    face.blit(mark, mark.get_rect(midleft=(6, y)))
    lamp = pg.Rect(box.w - 23, y - 8, 17, 16)
    pg.draw.rect(face, DARK, lamp)
    pg.draw.rect(face, "#82ffe0" if active else STEEL, lamp, 1)
    if active is None:
        lettering(face, "?", lamp.center, BRASS, 8)
    elif active:
        face.fill("#82ffe0", lamp.inflate(-2, -2))
        face.fill(DARK, (lamp.centerx - 1, y - 5, 3, 10))
    else:
        pg.draw.rect(face, SHINE, (lamp.centerx - 4, y - 5, 8, 10), 2)
    left = 6 + mark.get_width()
    lettering(face, label, ((left + lamp.left) // 2, y), SHINE, lamp.left - left - 4)
    return face


@cache
def nano_face(powered):
    """Render the same Nano board used by the hardware workbench, with USB at the left."""
    return pg.transform.rotate(board_art(NANO, powered), 90)


@cache
def nano_image(size, powered):
    return pg.transform.scale(nano_face(powered), size)


def nano_pad(rect, alias):
    """Locate the pad on the rotated illustration using its native header positions."""
    pin = NANO_HEADER[alias]
    width = board_art(NANO, False).get_width()
    x = pin_positions(NANO)[pin.column]
    y = width - 10 if pin.pitch else 9
    return rect.x + round(x * rect.w / HEIGHT), rect.y + round(y * rect.h / width)


def draw_chip(screen, module, contacts, rect, active, *, face=None):
    """Fit the physical board or chip package to its breadboard contacts."""
    if module.is_controller:
        screen.blit(nano_image(rect.size, active), rect)
        return
    for x, y in contacts:
        end = (x, rect.centery)
        for width, color in ((9, DARK), (7, STEEL), (3, SHINE)):
            pg.draw.line(screen, color, (x, y), end, width)
    screen.blit(face if face is not None else chip_face(chip_label(module), active, rect.size), rect)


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


def draw_button_lock(screen, face):
    """Mark the corner of a held button on the board or in a practice circuit."""
    x, y = face.right - 12, face.top
    pg.draw.rect(screen, DEEP, (x + 2, y, 8, 9), border_radius=3)
    pg.draw.rect(screen, GOLD, (x + 4, y + 2, 4, 6), 1, border_radius=2)
    screen.fill(DEEP, (x, y + 5, 12, 10))
    screen.fill(GOLD, (x + 2, y + 7, 8, 6))
    screen.fill(DEEP, (x + 5, y + 8, 2, 3))


def button_control(circuit, pin, value, key=None, paused=False):
    """A button can be held mechanically without driving a high signal."""
    if paused:
        bit = "?" if pin in circuit.undriven_buttons or circuit.short else value
        return f"{pin}   {bit}", TILE, GOLD, "pause"
    if pin in circuit.undriven_buttons or circuit.short:
        return (f"{pin} held" if value else f"{pin} up", TILE, GOLD, None)
    lamp = "high" if value else "low"
    return f"{pin}   {value}", MINT if value else TILE, INK if value else WHITE, f"{lamp}-{key}" if key else lamp


def switches(s, bits, powered=True, travel=()):
    """Recessed arcade buttons. The cap moves while its collar and terminals stay put."""
    for i, value in enumerate(bits):
        x = 27 + button_offset(i, len(bits))
        s.fill(DARK, (x - 7, 1, 14, 16))
        s.fill(DARK, (x - 8, 2, 16, 14))
        s.fill("#374766", (x - 7, 2, 14, 13))
        s.fill(STEEL, (x - 6, 2, 12, 1))
        for dx in (-6, 5):
            for row in (3, 12):
                s.fill(STEEL, (x + dx, row, 2, 2))
                s.fill(SHINE, (x + dx, row, 1, 1))
        pg.draw.circle(s, DARK, (x, 9), 7)
        pg.draw.circle(s, "#70869e", (x, 10), 6)
        pg.draw.circle(s, DARK, (x, 9), 6)
        y = 7 + (travel[i] if travel else 2 * int(value))
        face, wall, gleam = ("#34ed9c", "#00846a", "#caffdc") if value else ("#ff8068", "#b42e45", "#ffebae")
        if not powered:
            face, wall, gleam = "#384357", "#182a42", STEEL
        pg.draw.circle(s, wall, (x, 10), 5)
        pg.draw.circle(s, face, (x, y), 5)
        s.fill(gleam, (x - 2, y - 4, 4, 1))
        s.fill(gleam, (x - 4, y - 2, 1, 2))
        s.fill(gleam, (x - 3, y - 3, 1, 1))
        s.fill(wall, (x + 4, y - 1, 1, 3))
        s.fill(wall, (x - 2, y + 4, 4, 1))
        stamp(s, str(int(value)) if powered else "?", x - 1, y - 2, DARK if powered else GOLD)


@lru_cache(maxsize=16)
def practice_cap(value, powered, depth):
    """Enlarge the same button face and collar used on the board."""
    cap = pg.Surface((54, 18), pg.SRCALPHA)
    switches(cap, (value,), powered, (depth,))
    return pg.transform.scale_by(cap.subsurface((19, 0, 16, 18)), 7)


def slider(s, opened, offset, pressed=False):
    """The track changes color immediately while the ridged handle slides."""
    s.fill(DARK, (9, 2, 36, 15))
    s.fill(STEEL, (10, 3, 34, 12))
    s.fill(DARK, (13, 4, 28, 10))
    s.fill("#ed796a" if opened else "#5aedb2", (15, 6, 24, 6))
    x = 27 - offset
    s.fill(GOLD if pressed else SHINE, (x, 3 + int(pressed), 13, 12 - int(pressed)))
    for d in (2, 6, 10):
        s.fill(DARK if pressed else STEEL, (x + d, 5 + int(pressed), 1, 8))


def mounted_control(g, i):
    """Draw only intermediate frames here. Keep cached sprites for settled parts."""
    m = g.level.modules[i]
    if m.label == "Closed switch":
        offset = round(13 * g.motion.position(g, None, g.switch_open))
        if offset != 13 * g.switch_open or g.switch_press == i:
            s = pg.Surface((54, 18), pg.SRCALPHA)
            slider(s, g.switch_open, offset, g.switch_press == i)
            return pg.transform.scale_by(s, 2)
    elif m.is_button:
        bits = icon_state(g, m)
        travel = tuple(round(2 * g.motion.position(g, p, g.bits[p])) for p in m.pins)
        if any(y != 2 * b for y, b in zip(travel, bits, strict=True)):
            s = pg.Surface((54, 18), pg.SRCALPHA)
            switches(s, bits, not (g.circuit.short or m in g.circuit.unpowered_buttons), travel)
            return pg.transform.scale_by(s, 2)


@cache
def pixel_part(m, state=(), scale=1, *, vertical=False, powered=True):
    """Render a component in the specified state, scale and orientation."""
    if vertical:
        return pg.transform.rotate(pixel_part(m, state, scale, powered=powered), -90)
    if scale != 1:
        return pg.transform.scale_by(pixel_part(m, state, powered=powered), scale)
    s = pg.Surface((54, 18), pg.SRCALPHA)
    active = bool(state and state[0])
    if m.led:
        if m.fixture:
            frame = state[1] if len(state) > 1 else 0
            route = state[2] if len(state) > 2 else None
            unknown = len(state) > 3 and state[3]
            draw_fixture(s, m.fixture, active, m.profile.art == "green_led", frame, route, unknown=unknown)
        else:
            lamp(s, m.profile.art, active)
    elif m.ohms:
        resistor(s, m.ohms)
    elif m.label.startswith("Button"):
        switches(s, state or (0,) * len(m.pins), powered)
    elif m.label == "Closed switch":
        slider(s, active, 13 if active else 0)
    elif m.is_controller:
        return nano_image((52, 20), active)
    elif m.enable:
        inverter_icon(s, state)
    elif m.label == "Wave source":
        return wave_generator()
    elif m.label in ("Meter", "−5 V supply"):
        s.fill(DARK, (6, 0, 42, 18))
        s.fill("#f1ad40", (7, 1, 40, 16))
        s.fill("#173e47", (9, 3, 27, 12))
        if m.label == "Meter":
            pg.draw.line(s, SHINE, (12, 5), (33, 5))
            # A guide can sweep the needle through the 16 pixels between stops.
            offset = state[1] if len(state) > 1 else (16 if active else 0)
            pg.draw.line(s, "#ff8d62", (23, 13), (13 + offset, 6), 2)
        else:
            stamp(s, "-5V", 17, 7)
        for y, col in ((5, "#bc3931"), (12, DARK)):
            pg.draw.circle(s, col, (41, y), 3)
    else:
        label = chip_label(m)
        chip(s, label, CHIP_COLORS[label], state[0] if state else None, 8 if label == "AMP" else 14)
    return s


def icon_state(g, m, *, show_unknown=True):
    """Collect the live pin or switch values that affect the component's appearance."""
    if m.led:
        pin = m.pins[0]
        state = (g.is_lit(pin),)
        frame = clock_frame(g, m) if state[0] else 0
        if m.fixture in inspection_belt.FIXTURES.values() and getattr(g, "mode", None) == "play":
            value = inspection_belt.output(g.circuit, g.live, pin)
            return inspection_belt.art_state(value, frame, show_unknown=show_unknown)
        if (show_unknown and m.fixture in SIGNAL_ART and not state[0] and g.mode == "play" and pin in g.pins
                and g.live and pin in g.level.outputs and g.live.actual[g.level.outputs.index(pin)] == "?"):
            state += (0, None, True)
        elif m.fixture == "signpost" and g.live and not g.circuit.error:
            state += (frame, g.live.levels.get("C"))
        elif m.fixture in ("reef", "coral") and state[0]:
            picture = getattr(g, "branch_picture", None)
            state += (frame, picture[0].side_lights() if picture else ())
        elif frame:
            state += (frame,)
    elif m.label.startswith("Button"):
        state = tuple(g.bits[p] for p in m.pins)
    elif m.label == "Closed switch":
        state = (g.switch_open,)
    elif m.is_controller:
        nodes = g.circuit.nodes
        state = (not g.circuit.short and nodes.get("V") == nodes["+"] and nodes.get("G") == nodes["-"],)
    elif m.enable:
        levels = g.live.levels if g.live else {}
        enabled = m not in g.circuit.gate_supply_faults and levels.get(m.enable) == 0
        state = (levels.get(m.pins[-1]) if enabled else None, levels.get(m.pins[0]), enabled)
    elif (m.op or m.label == "D flip-flop") and (
        not g.live or m not in g.circuit.parts or m in g.circuit.gate_supply_faults
    ):
        state = (None,)
    elif g.live:
        state = (g.live.levels.get(m.pins[-1]),)
    else:
        state = (not g.circuit.error,)
    return state


def icon(g, m, scale=1, *, vertical=False):
    """Return the oriented component sprite for the current board state."""
    powered = not m.is_button or not (g.circuit.short or m in g.circuit.unpowered_buttons)
    image = pixel_part(m, icon_state(g, m), scale, vertical=vertical, powered=powered)
    if m.label == "Wave source" and scale == 2 and "W" in g.pins:
        return transmitter_face(g, image)
    return live_face(g, image) if m.label == "Meter" and scale == 2 else image


@lru_cache(maxsize=128)
def mounted_fixture(module, state, size):
    """Enlarge the fixture artwork without also scaling its transparent lead margins."""
    return pg.transform.scale(pixel_part(module, state).subsurface(FIXTURE_SPRITE), size)


def draw_live_part(c, module, center, state=(), *, powered=True):
    """Draw a live demonstration sprite with a small flame for a lit LED."""
    if module.led and not module.fixture and state and state[0]:
        x, y = center
        draw_led_flame(c.screen, (x, y - 9), module.profile.art, c.motion_time, scale=1)
    image = pixel_part(module, state, 2, powered=powered)
    c.screen.blit(image, image.get_rect(center=center))
