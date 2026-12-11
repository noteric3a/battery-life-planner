"""Pixel-art bench instruments for Signal Island. Controls use logical screen coordinates."""

from functools import partial
from math import ceil, cos, sin, tau

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.island.island_art import FOAM, center

PANEL = pg.Rect(938, 18, 324, 561)
POWER_SWITCH = pg.Rect(959, 94, 46, 34)
SCOPE_SELECT = pg.Rect(1160, 95, 80, 32)
SCOPE_FREEZE = pg.Rect(1110, 436, 130, 39)
DARK, FACE, GRIP = "#08182b", "#1b334a", "#34526b"
LCD, LCD_INK = "#c6e5b5", "#18392f"
MODES = {"V": "DC voltage", "Ω": "Resistance", "mA": "DC current"}
DIV = 26
GRID = pg.Rect(970, 173, 10 * DIV, 6 * DIV)


def shell(c, scope, unlocked, select_mode):
    """Stepped rubber bumper, recessed faceplate and tool switch."""
    trim, shadow = ("#79ced1", "#25758a") if scope else ("#ffc355", "#b86324")
    for inset, color in ((0, DARK), (3, shadow), (6, trim), (13, DARK), (16, FACE)):
        r = PANEL.inflate(-2 * inset, -2 * inset)
        edge = 10 if inset < 13 else 5
        c.box(r.inflate(-2 * edge, 0), color)
        c.box(r.inflate(0, -2 * edge), color)
        c.box(r.inflate(-edge, -edge), color)
    for x in (941, 1249):
        for y in (42, 508):
            c.box((x, y, 10, 48), shadow)
            for i in range(5):
                c.box((x, y + 4 + i * 9, 10, 4), trim)
    c.text("OSCILLOSCOPE" if scope else "MULTIMETER", 959, 49, 16, WHITE, True)
    c.box((959, 77, 281, 2), GRIP)
    if unlocked:
        c.button(
            SCOPE_SELECT,
            "Meter" if scope else "Scope",
            partial(select_mode, "V" if scope else "Scope"),
            FOAM,
            INK,
        )
    else:
        for i in range(5):
            c.box((1168 + 14 * i, 106, 8, 12), DARK)


def power_switch(c, powered, action, pointer):
    """Draw an icon-only supply switch with a readable hover state."""
    face = POWER_SWITCH
    fill, ink = (MINT, INK) if powered else (GRIP, WHITE)
    if action is None:
        fill, ink = DARK, MINT if powered else FOAM
        c.box(face, fill, GRIP)
    else:
        c.button(face, "", action, fill)
        face = c.button_face(face)
    x, y = face.center
    pg.draw.circle(c.screen, ink, (x, y + 2), 9, 2)
    c.box((x - 4, y - 10, 9, 7), fill)
    c.box((x - 1, y - 11, 3, 12), ink)
    if POWER_SWITCH.collidepoint(pointer):
        state = "on" if powered else "off"
        label = f"Supply {state}" + (" · locked" if action is None else "")
        c.box((1011, 95, 143, 32), DARK)
        center(c, label, (1082, 111), 15, FOAM)


# Seven segment LCD. Segment letters start at the top edge and go clockwise, then across.
DIGITS = dict(
    zip(
        "0123456789-OL",
        [
            "abcdef",
            "bc",
            "abdeg",
            "abcdg",
            "bcfg",
            "acdfg",
            "acdefg",
            "abc",
            "abcdefg",
            "abcdfg",
            "g",
            "abcdef",
            "def",
        ],
        strict=True,
    )
)
SEGMENT = [(6, 0), (21, 0), (24, 2), (21, 5), (6, 5), (3, 2)]


def digits(c, text):
    """Decimal points occupy only the gap between digits."""
    width = sum(11 if ch == "." else 34 for ch in text)
    factor = min(1, 198 / width)
    x, y = 1174 - width * factor, 181
    for ch in text:
        if ch == ".":
            c.box((round(x - 1), y + 40, round(7 * factor), 7), LCD_INK)
            x += 11 * factor
            continue
        for key, dx, dy in (
            ("a", 0, 0),
            ("b", 22, 0),
            ("c", 22, 21),
            ("d", 0, 42),
            ("e", 0, 21),
            ("f", 0, 0),
            ("g", 0, 21),
        ):
            bar = SEGMENT if key in "adg" else [(v, u) for u, v in SEGMENT]
            color = LCD_INK if key in DIGITS[ch] else "#bbdbae"
            pg.draw.polygon(c.screen, color, [(round(x + (dx + u) * factor), y + dy + v) for u, v in bar])
        x += 34 * factor


def socket(c, x, y, label, cable):
    """Draw a labeled instrument jack with an optional plugged-in lead."""
    center(c, label, (x, y - 34), 15, WHITE, True)
    for r, col in ((21, DARK), (18, "#738899"), (15, "#102134"), (8, DARK)):
        pg.draw.circle(c.screen, col, (x, y), r)
    if cable is None:
        return
    body, highlight = ("#cc3836", "#ff8169") if cable == "red" else ("#111525", "#586174")
    c.box((x - 6, y, 12, PANEL.bottom - y), DARK)
    c.box((x - 4, y, 8, PANEL.bottom - y), body)
    pg.draw.circle(c.screen, body, (x, y), 15)
    c.box((x - 10, y, 20, 24), body)
    c.box((x - 7, y - 6, 5, 22), highlight)
    for n in range(3):
        c.box((x - 8, y + 21 + n * 5, 16, 2), DARK)


def dial(c, mode, select_mode):
    """The three keys and the corresponding dial positions are both clickable."""
    origin = (1100, 385)
    for r, color in ((54, DARK), (50, "#5f788d"), (47, "#162435"), (39, GRIP)):
        pg.draw.circle(c.screen, color, origin, r)
    for i in range(24):
        angle = i * tau / 24
        x, y = int(1100 + 44 * cos(angle)), int(385 + 44 * sin(angle))
        c.box((x - 2, y - 2, 4, 4), "#7891a5")
    for i, key in enumerate(MODES):
        selected = mode == key
        color = GOLD if selected else "#506e87"
        x = 1005 + 95 * i
        if select_mode:
            action = partial(select_mode, key)
            c.button((x - 43, 258, 86, 42), key, action, color, INK if selected else WHITE)
            c.targets.append((pg.Rect(1040 + 40 * i, 312, 40, 126), action))
        else:
            center(c, key, (x, 279), 20, GOLD if selected else FOAM, True)
        dx, dy = (i - 1) * 52, -39 if i != 1 else -65
        tip = (1100 + dx, 385 + dy)
        pg.draw.lines(c.screen, color, False, [(x, 305), (x, tip[1]), tip], 3)
        pg.draw.circle(c.screen, color, tip, 5)
        if selected:
            end = (1100 + dx // 2, 385 + dy // 2)
            pg.draw.line(c.screen, DARK, origin, end, 19)
            pg.draw.line(c.screen, GOLD, origin, end, 10)
    pg.draw.circle(c.screen, DARK, origin, 15)
    pg.draw.circle(c.screen, "#7090a7", origin, 10)
    pg.draw.circle(c.screen, GRIP, origin, 7)
    for x in (973, 1185):
        for i in range(5):
            c.box((x, 388 + 9 * i, 42, 4), DARK)


def multimeter(c, mode, reading, select_mode, powered):
    """Draw the meter reading, selectable modes and lead sockets for the active mode."""
    c.box((960, 139, 280, 105), DARK)
    c.box((965, 144, 270, 95), LCD)
    c.box((965, 144, 270, 4), "#8eb18d")
    c.text(MODES[mode], 976, 152, 15, LCD_INK)
    c.text("AUTO", 1179, 152, 14, LCD_INK)
    c.box((975, 173, 250, 1), "#8eb18d")
    unit = mode
    if not powered and mode != "Ω":
        center(c, "SUPPLY OFF", (1075, 205), 19, LCD_INK, True)
    elif reading is None:
        digits(c, "---")
    elif reading.error or reading.value is None:
        if mode == "Ω" and reading.error.startswith("OL"):
            digits(c, "OL")
        else:
            center(c, "CHECK", (1075, 205), 25, LCD_INK, True)
    else:
        value = reading.value
        if mode == "Ω" and round(value, 2) >= 1000:
            unit, value = "kΩ", value / 1000
        digits(c, f"{round(value, 2) or 0:.2f}")
    center(c, unit, (1200, 211), 25, LCD_INK)
    dial(c, mode, select_mode)
    c.box((966, 448, 268, 2), GRIP)
    socket(c, 1005, 506, "mA", "red" if mode == "mA" else None)
    socket(c, 1100, 506, "COM", "black")
    socket(c, 1195, 506, "V Ω", None if mode == "mA" else "red")


def scope_sample(reading, scale, x):
    """Read the trace at a horizontal distance in pixels from the left grid edge."""
    ms = x * scale / DIV
    voltage = reading.value + reading.amplitude * sin(tau * reading.frequency * ms / 1000 + reading.phase)
    return ms, voltage


def plot(c, reading, t, scale, frozen, pointer):
    """Keep a fixed trigger. Animate the scan, never the signal's frequency."""
    grid = GRID
    c.box((960, 139, 280, 200), DARK)
    valid = reading is not None and not reading.error and reading.value is not None
    # All the bay's signals fit between 0 and 5 V. Keep the same vertical
    # scale at both tips so a divider really does halve the trace height.
    zero = grid.bottom - DIV
    cursor = (
        valid
        and pointer
        and grid.left <= pointer[0] <= grid.right
        and grid.top <= pointer[1] <= grid.bottom
    )
    if cursor:
        ms, volts = scope_sample(reading, scale, pointer[0] - grid.left)
        c.text("Cursor", 969, 146, 15, GOLD, True)
        center(c, f"{ms:.3f} ms", (1085, 155), 15, WHITE)
        center(c, f"{volts:.2f} V", (1191, 155), 15, MINT, True)
    else:
        c.text("CH1", 969, 146, 15, MINT, True)
        center(c, "1 V/div", (1082, 155), 15, WHITE)
        center(c, f"{scale:g} ms/div", (1183, 155), 15, WHITE)
    for x in range(grid.left, grid.right + 1, DIV):
        pg.draw.line(c.screen, "#214455", (x, grid.top), (x, grid.bottom))
    for y in range(grid.top, grid.bottom + 1, DIV):
        color = "#608da0" if y == zero else "#214455"
        pg.draw.line(c.screen, color, (grid.left, y), (grid.right, y))
    pg.draw.polygon(c.screen, GOLD, [(963, zero - 5), (973, zero), (963, zero + 5)])
    c.text("0 V", grid.left + 4, zero + 4, 14, GOLD)
    if not valid:
        c.box((989, 232, 222, 38), DARK)
        center(c, "Connect both probes" if reading is None else "No trace", (1100, 251), 17, FOAM)
        return
    # Sample densely enough to keep the peaks visible at the widest time setting.
    cycles_per_pixel = reading.frequency * scale / (1000 * DIV)
    samples = max(1, ceil(20 * cycles_per_pixel))
    points = []
    for i in range(grid.width * samples + 1):
        x = i / samples
        _, voltage = scope_sample(reading, scale, x)
        points.append((grid.x + round(x), zero - round(DIV * voltage)))
    pg.draw.lines(c.screen, MINT, False, points, 2)
    if cursor:
        x, y = pointer[0], zero - round(DIV * volts)
        pg.draw.line(c.screen, GOLD, (x, grid.top), (x, grid.bottom))
        pg.draw.circle(c.screen, DARK, (x, y), 6)
        pg.draw.circle(c.screen, GOLD, (x, y), 4)
    elif not frozen and not c.reduced_motion:
        pg.draw.circle(c.screen, WHITE, points[round((t / 2 % 1) * (len(points) - 1))], 4)
    if not cursor and cycles_per_pixel > 0.18 and reading.amplitude:
        c.box((1007, 237, 186, 28), DARK)
        center(c, "Try fewer ms/div", grid.center, 15, GOLD, True)


def oscilloscope(c, reading, t, scale, frozen, cycle_scale, toggle_freeze, logged, pointer):
    """Draw the trace, time base, freeze controls and probe connections."""
    plot(c, reading, t, scale, frozen or logged, pointer)
    valid = reading is not None and not reading.error and reading.value is not None
    c.box((960, 348, 280, 82), DARK)
    for i, label in enumerate(("Peak to peak", "Frequency", "Period")):
        c.text(label, 971, 352 + 25 * i, 15, FOAM)
    values = ["—", "—", "—"]
    if valid:
        values[0] = f"{2 * reading.amplitude:.2f} V"
        if reading.frequency and reading.amplitude:
            values[1] = f"{reading.frequency:g} Hz"
            values[2] = f"{1000 / reading.frequency:.2f} ms"
        else:
            values[1] = "DC"
    for i, value in enumerate(values):
        center(c, value, (1179, 362 + 25 * i), 15, WHITE, True)
    if logged:
        center(c, "Recorded trace", (1100, 455), 16, MINT, True)
    elif cycle_scale:
        c.button((960, 436, 38, 39), "<", partial(cycle_scale, -1), FOAM, INK)
        c.button((1002, 436, 100, 39), f"{scale:g} ms/div >", cycle_scale, FOAM, INK)
        c.button(
            SCOPE_FREEZE,
            "Resume" if frozen else "Freeze",
            toggle_freeze,
            GOLD if frozen else MINT,
            INK,
        )
    else:
        center(c, "Frozen trace" if frozen else "Live trace", (1100, 455), 16, MINT, True)
    duration_ms = GRID.width / DIV * scale
    span = f"{duration_ms:g} ms across"
    if valid and reading.amplitude:
        cycles = reading.frequency * duration_ms / 1000
        span += f"   ·   {cycles:g} {'cycle' if cycles == 1 else 'cycles'}"
    center(c, span, (1100, 492), 15, FOAM)
    socket(c, 1030, 549, "Ground", "black")
    socket(c, 1170, 549, "Signal", "red")


def draw_instrument(
    c,
    mode,
    reading,
    t,
    *,
    powered,
    scope_unlocked,
    scale,
    frozen,
    select_mode,
    toggle_power,
    cycle_scale,
    toggle_freeze,
    logged,
    pointer,
):
    """Render one tool. The bench owns probe positions, power and the measured value."""
    scope = mode == "Scope"
    shell(c, scope, scope_unlocked and not logged, select_mode)
    power_switch(c, powered, None if logged else toggle_power, pointer)
    if scope:
        oscilloscope(c, reading, t, scale, frozen, cycle_scale, toggle_freeze, logged, pointer)
    else:
        multimeter(c, mode, reading, None if logged else select_mode, powered)
