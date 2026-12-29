"""One large, solved example and three actions for the selected practice instrument."""

from functools import cache

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.island.island_art import FOAM, center
from battery_quest.meter_bay.bench_demo import setup_example
from battery_quest.meter_bay.bench_instruments import DIV, LCD, LCD_INK, digits, scope_sample
from battery_quest.meter_bay.rooftop import CYAN, EDGE, NIGHT, PANEL


RED, RETURN = "#ff9b88", "#8dc8ee"
PREVIEW = pg.Rect(72, 270, 493, 275)
STEPS = tuple(pg.Rect(580, 270 + i * 95, 627, 85) for i in range(3))
BENCH = pg.Rect(72, 558, 1135, 101)
INSTRUCTIONS = {
    "V": (
        ("Keep the circuit connected", "Turn the power on. Select V."),
        ("Touch both ends of the part", "Put one probe on each side."),
        ("Red minus black", "Swap the tips and the sign flips."),
    ),
    "Ω": (
        ("Turn the power off", "Choose Ω. The meter sends a tiny current."),
        ("Touch both ends of the resistor", "Other paths can change the reading."),
        ("Look for a complete path", "OL means open. 1 kΩ equals 1,000 Ω."),
    ),
    "mA": (
        ("Start with the power off", "Choose mA. Open the link."),
        ("Put one tip on each side of the gap", "Never connect mA directly across + and −."),
        ("Power on to read", "Switch off before moving either tip."),
    ),
    "Scope": (
        ("See voltage over time", "Red on the signal. Black on 0 V."),
        ("Freeze the wave", "Up for High. M to mark. Down for Low."),
        ("Count squares across", "High to the next low is half a cycle."),
    ),
}


@cache
def sample(mode):
    """Only retain immutable results from page two of the separate demo board."""
    demo = setup_example(mode, 1)
    return demo.read(), demo.scale, demo.powered


def socket(c, x, y, color, age):
    if 0 <= age < .38:
        pg.draw.circle(c.screen, color, (x, y), 13 + round(24 * (1 - age / .38) ** 2), 3)
    pg.draw.circle(c.screen, color, (x, y), 12)
    pg.draw.circle(c.screen, NIGHT, (x, y), 7)
    c.box((x - 3, y - 3, 6, 6), WHITE)


def meter_path(c, mode, reading, age):
    """Keep a continuous path for V, isolate Ω, and route mA through the meter."""
    current = mode == "mA"
    left, right = (168, 352) if current else (166, 469)
    y = 462
    middle = (left + right) // 2
    rx = 437 if current else middle
    if current:
        c.box((105, y - 3, left - 105, 6), FOAM)
        c.box((right, y - 3, 530 - right, 6), FOAM)
        center(c, "Gap", (middle, y), 26, GOLD)
        center(c, f"{reading.value / 1000:g} A", (middle, 510), 26, WHITE)
    elif mode == "V":
        c.box((105, y - 3, 425, 6), FOAM)
    else:
        c.box((left, y - 3, right - left, 6), FOAM)
    # The demo resistor is 1 kΩ (brown, black, red, gold).
    c.box((rx - 48, y - 15, 96, 30), "#e5bd86", WHITE)
    for offset, ink in ((-33, "#7f3e22"), (-14, NIGHT), (4, "#d8342b"), (30, "#f8b526")):
        c.box((rx + offset, y - 13, 9, 26), ink)
    center(c, "1 kΩ", (rx, 510), 26, WHITE)
    if mode != "Ω":
        center(c, "+5 V", (123, 510), 26, RED)
        center(c, "0 V", (520, 510), 26, RETURN)
    for x, ink, delay in ((left, RED, 0), (right, RETURN, .25)):
        pg.draw.lines(c.screen, ink, False, ((x, y), (x, 367), (middle, 367)), 7)
        socket(c, x, y, ink, age - delay)
    c.box((middle - 106, 327, 212, 81), "#e79635", GOLD)
    c.box((middle - 99, 334, 198, 67), LCD, NIGHT)
    unit, value = ("kΩ", reading.value / 1000) if mode == "Ω" else (mode, reading.value)
    digits(c, f"{value:.2f}", right=middle + 25, top=347)
    center(c, unit, (middle + 61, 370), 28, LCD_INK)


def screen_trace(c, reading, scale, age):
    """Use the same ten divisions and sample function as the lab scope."""
    grid = pg.Rect(118, 330, 400, 144)
    c.box(grid, PANEL, EDGE)
    for i in range(1, 10):
        c.box((grid.left + i * 40, grid.top, 2, grid.height), EDGE)
    for i in range(1, 6):
        c.box((grid.left, grid.top + i * 24, grid.width, 2), EDGE)
    points = []
    for i in range(101):
        _, volts = scope_sample(reading, scale, DIV * i / 10)
        points.append((grid.left + 4 * i, grid.bottom - round(24 * volts)))
    pg.draw.lines(c.screen, MINT, False, points, 5)
    center(c, "V", (96, grid.centery), 24, WHITE)
    for index, name, dy in ((25, "High", -22), (75, "Low", -22)):
        x, y = points[index]
        pg.draw.circle(c.screen, GOLD, (x, y), 8)
        center(c, name, (x, y + dy), 22, GOLD)
    if 0 <= age < 1.6:
        x, y = points[round(100 * age / 1.6)]
        c.box((x - 6, y - 6, 13, 13), WHITE, NIGHT)
    center(c, f"10 × {scale:g} ms = {10 * scale:g} ms", (318, 510), 28, WHITE)


def preview(c, mode, age):
    reading, scale, powered = sample(mode)
    c.box(PREVIEW, NIGHT, EDGE)
    c.text("EXAMPLE", 100, 291, 20, CYAN, True)
    power = "Power on" if powered else "Power off"
    center(c, power, (448, 301), 25, MINT if powered else GOLD)
    if mode == "Scope":
        screen_trace(c, reading, scale, age)
    else:
        meter_path(c, mode, reading, age)
    for i, (box, (title, detail)) in enumerate(zip(STEPS, INSTRUCTIONS[mode], strict=True)):
        c.box(box, NIGHT, EDGE)
        c.box((box.x + 13, box.y + 17, 51, 51), PANEL, CYAN)
        center(c, str(i + 1), (box.x + 39, box.centery), 24, GOLD, True)
        c.text(title, box.x + 81, box.y + 8, 28, WHITE)
        c.text(detail, box.x + 81, box.y + 44, 24, FOAM)


def tab(c, rect, mode, label, selected):
    ink = INK if selected else WHITE
    x, y = rect.center
    if mode == "Scope":
        pg.draw.lines(c.screen, ink, False, [(x + dx, y + dy) for dx, dy in (
            (-34, -19), (-22, -19), (-12, -30), (12, -9), (22, -19), (34, -19)
        )], 4)
    else:
        center(c, mode, (x, y - 21), 31, ink)
    center(c, label, (x, y + 14), 26, ink)


def bench_note(bay):
    s = bay.displayed
    if s.logged:
        note = "Your reading is in the notebook."
        if len(bay.session.history) > 1:
            note = "Use the arrows on the bench to review."
        return f"Reading {s.index + 1} saved", note
    if s.frozen:
        return "Scope frozen", "Resume on the bench to move a probe."
    if bay.aim.target:
        return f"Aiming {s.next_tip}", "Arrows move. Tab finds pads. Enter places."
    if s.moving:
        return f"{s.moving.title()} selected", "Click to move. Esc cancels on the bench."
    if not s.probes_free:
        return "Current meter on", "Power off before moving a probe."
    if s.next_tip:
        return f"Place {s.next_tip} next   ·   W to aim", "Click a hole or type +, − or a pad letter."
    return "Both tips in place", "Tab selects a tip. Right-click to clear."


def bench(bay, contacts):
    """Preserve the real pad labels when the selected example uses another instrument."""
    c, s = bay.c, bay.displayed
    c.box(BENCH, NIGHT, EDGE)
    c.text("NOTEBOOK" if s.logged else "YOUR BENCH", 89, 581, 18, CYAN, True)
    center(c, f"Level {s.number}   ·   {s.mode}", (181, 629), 24, WHITE)
    for i, color in enumerate(("red", "black")):
        x = 298 + 185 * i
        picked = color == s.moving
        c.box((x, 569, 173, 79), PANEL, GOLD if picked else EDGE)
        bay.motion.guide_tip(c, color, x + 19, 591, picked)
        center(c, color.title(), (x + 123, 591), 24, RED if not i else RETURN)
        name = contacts[i]
        center(c, f"{name} rail" if name in ("+", "−") else name, (x + 86, 626), 26, WHITE)
    title, note = bench_note(bay)
    c.text(title, 681, 575, 27, GOLD if s.moving else MINT)
    c.text(note, 681, 612, 23, WHITE)
