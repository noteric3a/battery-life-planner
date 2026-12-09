"""One-page illustrated field notes. Only the electrical junctions matter."""

import pygame as pg

from console import INK, MINT, WHITE
from island_art import DEEP, EDGE, FOAM, GUIDE, SEA, SUN, center, wrap
from island_labs import FIRST_LAB
from island_meter import volts

# Points are on a local grid so a dot always lands exactly on its branch.
# Each edge is a resistor, an LED or a plain conductor.
DRAWINGS = (
    (
        {"5 V": (0, 2), "a": (2, 2), "b": (4, 2), "0 V": (6, 2)},
        ("5 V/a/100 Ω", "a/b/470 Ω/-1", "a/b/1 kΩ/1", "b/0 V/LED"),
    ),
    (
        {"5 V": (0, 2), "a": (2, 2), "M": (4, 2), "0 V": (6, 2)},
        ("5 V/a/1 kΩ", "a/M/1 kΩ", "M/0 V/1 kΩ/-1", "M/0 V/1 kΩ/1"),
    ),
    (
        {"5 V": (0, 1), "M": (3, 1), "W": (6, 1), "0 V": (3, 4)},
        ("5 V/M/10 kΩ", "M/W/10 kΩ", "M/0 V/10 kΩ"),
    ),
    (
        {
            "5 V": (3, 0),
            "M": (1, 2),
            "b": (5, 2),
            "0 V": (3, 4),
            "c": (1, 0),
            "d": (5, 0),
            "e": (1, 4),
            "f": (5, 4),
        },
        ("5 V/c", "5 V/d", "c/M/1 kΩ", "M/e/1 kΩ", "d/b/10 kΩ", "b/f/10 kΩ", "M/b/330 Ω", "e/0 V", "f/0 V"),
    ),
    (
        {
            "5 V": (0, 0),
            "a": (0, 2),
            "0 V": (0, 4),
            "3": (2, 2),
            "6": (4, 2),
            "M": (6, 2),
            "g": (6, 4),
            "2": (2, 1),
            "i": (1.7, 1),
            "j": (1.7, 0),
            "h": (4, 0),
        },
        ("5 V/a/1 kΩ", "a/0 V/1 kΩ", "a/3", "6/M", "M/g/10 kΩ", "g/0 V", "2/i", "i/j", "j/h", "h/6"),
    ),
)

NOTES = (
    "The two branches rejoin before A. K faces the blue rail. The LED glows as soon as it has a forward path.",
    "The meter measures from M to 0 V. Use the ratio below the tap. Here 500 out of 2,500 gives one fifth of 5 V.",
    "W rises to +2 V at its crest and falls to −2 V at its trough. Use the meter to hold each point and see how far M moves.",
    "Each matching pair splits 5 V evenly. A 330 Ω resistor links the center dots. A wire across that resistor would bypass it.",
    "Pin 7 takes +5 V. Pin 4 takes −5 V from Z. Pin 3 senses the divider. Feed 6 back to 2. Leave pins 1, 5 and 8 free.",
)


def diagram(c, n):
    coords, edges = DRAWINGS[n]
    points = {k: (515 + 96 * x, 263 + 70 * y) for k, (x, y) in coords.items()}

    def wire(*pts):
        pg.draw.lines(c.screen, FOAM, False, pts, 3)

    for text in edges:
        left, right, *part = text.split("/")
        x, y = points[left]
        u, v = points[right]
        if not part:
            wire((x, y), (u, v))
            continue
        value = part[0]
        if len(part) > 1:
            row = y + int(part[1]) * 70
            wire((x, y), (x, row))
            wire((u, v), (u, row))
            y = v = row
        a, b = (x + u) // 2, (y + v) // 2
        if value == "LED":
            wire((x, y), (a - 14, y))
            wire((a + 14, y), (u, v))
            pg.draw.polygon(c.screen, SUN, [(a - 14, b - 15), (a - 14, b + 15), (a + 13, b)])
            wire((a + 14, b - 15), (a + 14, b + 15))
            center(c, "A   LED   K", (a, b - 31), 15, SUN)
            continue
        zig = [(-27, 0)] + [(k * 7, (-1) ** k * 8) for k in range(-3, 4)] + [(27, 0)]
        if y == v:
            wire((x, y), *((a + dx, b + dy) for dx, dy in zig), (u, v))
            center(c, value, (a, b - 26), 16, WHITE)
        else:
            wire((x, y), *((a + dy, b + dx) for dx, dy in zig), (u, v))
            c.text(value, a + 16, b - 10, 16, WHITE)
    if n == 4:
        pg.draw.polygon(c.screen, EDGE, [(707, 284), (707, 452), (872, 368)])
        pg.draw.lines(c.screen, FOAM, True, [(707, 284), (707, 452), (872, 368)], 3)
        center(c, "−", (733, 333), 20, SUN)
        center(c, "+", (733, 403), 20, SUN)
        wire((872, 368), (883, 368), (883, 403), (899, 403))
        center(c, "7   +5 V", (799, 307), 16, SUN)
        center(c, "4   −5 V", (796, 435), 16, SUN)
    for name, (x, y) in points.items():
        pg.draw.circle(c.screen, SUN, (x, y), 5)
        if not name.islower():
            offsets = {"6": 20, "2": -16, "3": -16, "M": -16 if n == 3 else 0}
            label_x = x + offsets.get(name, 0)
            center(c, name, (label_x, y - 24 if y < 540 else y + 23), 16, SUN)


def draw_scope(g):
    """One cycle of the measured signal with a live or held sampling dot."""
    c = g.c
    free = g.tips is not None
    reading = g.manual_reading if free else g.reading
    view = g.probes[g.probe_index]
    c.text("Scope · " + ("tips" if free else "M"), 956, 252, 16, MINT)
    c.box((955, 277, 292, 108), DEEP, EDGE)
    if reading is None:
        center(c, "Waiting for a signal", (1101, 331), 15, FOAM)
        return
    mid, swing = reading
    low, high = mid - abs(swing), mid + abs(swing)
    size = max(0.5, abs(swing))

    def sample(t):
        return round(1027 + 52 * t), round(331 - 39 * (volts(reading, t) - mid) / size)

    for i in range(5):
        x = 1027 + 52 * i
        pg.draw.line(c.screen, EDGE, (x, 292), (x, 370))
    for y in (292, 331, 370):
        pg.draw.line(c.screen, EDGE, (1027, y), (1235, y))
    for value, y in ((mid + size, 292), (mid - size, 370)):
        c.text(f"{value:.2f} V", 962, y - 8, 13, FOAM)
    pg.draw.lines(c.screen, MINT, False, [sample(i / 52) for i in range(209)], 3)
    t = g.now % 4 if free or view.phase is None else view.phase
    pg.draw.circle(c.screen, SUN, sample(t), 6)
    center(c, f"{high - low:.2f} V peak to peak", (1163, 262), 14, WHITE)


def draw_lab(g):
    c = g.c
    n = g.number - FIRST_LAB
    c.box((68, 43, 1144, 700), SEA, FOAM)
    c.text(f"PIER LAB {n + 1}", 102, 84, 19, MINT, True)
    c.text(g.level.title, 379, 80, 23, SUN)
    if g.can_repair:
        c.button((787, 71, 183, 42), "Repair a board", g.start_repair, MINT, INK)
        c.button((993, 71, 176, 42), "Start empty", g.back)
    else:
        c.button((993, 71, 176, 42), "Go to board   >", g.back, MINT, INK)
    c.text(GUIDE.upper(), 102, 159, 16, SUN, True)
    wrap(c, g.level.dialogue, (102, 202, 323, 180), 18, WHITE)
    wrap(c, NOTES[n], (102, 393, 323, 219), 17, FOAM)
    if g.can_repair:
        wrap(
            c,
            "Try a repair to find mistakes in a wired board, or start with empty holes.",
            (102, 532, 323, 85),
            16,
            MINT,
        )
    c.box((450, 147, 720, 474), DEEP, EDGE)
    center(c, "Dots join wires. Zigzags are resistors.", (810, 189), 17, MINT)
    diagram(c, n)
    wrap(c, g.level.goal, (103, 649, 1050, 72), 19, WHITE)
