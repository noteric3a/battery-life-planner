"""One-page illustrated field notes. Only the electrical junctions matter."""

import pygame as pg

from console import INK, MINT, WHITE
from island_art import DEEP, EDGE, FOAM, GUIDE, SEA, SUN, center, shark, wrap
from island_labs import FIRST_LAB
from island_meter import volts
from island_pulse import PURPLE, YELLOW, pulse, spark
from island_scenery import PIER, dock_view, lesson_frame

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
)

NOTES = (
    "The two branches rejoin before A. K faces the blue rail. The LED glows as soon as it has a forward path.",
    "The meter measures from M to 0 V. Use the ratio below the tap. Here 500 out of 2,500 gives one fifth of 5 V.",
    "W rises to +2 V at its crest and falls to −2 V at its trough. Use the meter to hold each point and see how far M moves.",
    "Each matching pair splits 5 V evenly. A 330 Ω resistor links the center dots. A wire across that resistor would bypass it.",
    "Pin 7 takes +5 V. Pin 4 takes −5 V from Z. Pin 3 senses the divider. Feed 6 back to 2. Leave pins 1, 5 and 8 free.",
)


def resistor_path(a, b):
    """Use the same path for the visible symbol and the moving marker."""
    x, y = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    dx = (b[0] > a[0]) - (b[0] < a[0])
    dy = (b[1] > a[1]) - (b[1] < a[1])
    zig = [(-27, 0)] + [(i * 7, (-1) ** i * 8) for i in range(-3, 4)] + [(27, 0)]
    return [a, *((x + dx * u + dy * v, y + dy * u + dx * v) for u, v in zig), b]


def diagram(c, n, elapsed):
    """Animate the example circuit, independent of the player's current wiring."""
    coords, edges = DRAWINGS[n]
    points = {k: (515 + 96 * x, 263 + 70 * y) for k, (x, y) in coords.items()}
    # Branches in one stage light together. In the bridge the center taps
    # are equipotential, so the middle 330 ohm resistor carries no current.
    stages = (
        (0, 1, 1, 2),
        (0, 1, 2, 2),
        (0, 1, 1),
        (0, 0, 1, 2, 1, 2, None, 3, 3),
    )[n]
    count = 1 + max(s for s in stages if s is not None)
    phase = elapsed / 1.22 % (count + 0.35)
    traces = []
    for text, stage in zip(edges, stages, strict=True):
        left, right, *part = text.split("/")
        start, end = points[left], points[right]
        a, b = start, end
        if len(part) > 1:
            row = a[1] + int(part[1]) * 70
            a, b = (a[0], row), (b[0], row)
        mid = ((a[0] + b[0]) // 2, (a[1] + b[1]) // 2)
        led = part and part[0] == "LED"
        route = [a, b]
        if part and not led:
            route = resistor_path(a, b)
            if a[1] == b[1]:
                center(c, part[0], (mid[0], mid[1] - 26), 16, WHITE)
            else:
                c.text(part[0], mid[0] + 16, mid[1] - 10, 16, WHITE)
        path = [start, *route, end]
        pg.draw.lines(c.screen, FOAM if stage is not None else EDGE, False, path, 3)
        if led:
            x, y = mid
            lit = c.reduced_motion or phase >= stage + 0.5
            if lit:
                c.screen.blit(spark(YELLOW), (x - 19, y - 19))
            pg.draw.polygon(
                c.screen, "#ff886b" if lit else EDGE, [(x - 14, y - 15), (x - 14, y + 15), (x + 13, y)]
            )
            pg.draw.line(c.screen, FOAM, (x + 14, y - 15), (x + 14, y + 15), 3)
            center(c, "A   LED   K", (x, y - 31), 15, SUN)
        if stage is not None:
            still = (route[-2], b) if len(route) > 2 else (a, b)
            if led:
                still = ((mid[0] + 18, mid[1]), b)
            traces.append((still if c.reduced_motion else path, phase - stage))
    for name, (x, y) in points.items():
        pg.draw.circle(c.screen, SUN, (x, y), 5)
        if not name.islower():
            center(
                c, name, (x - 16 if name == "M" and n == 3 else x, y - 24 if y < 540 else y + 23), 16, SUN
            )
    for path, progress in traces:
        pulse(c.screen, path, progress, steady=c.reduced_motion)
    wave = volts((0, 2), elapsed)
    caption = (
        "Current splits, rejoins, then lights the LED.",
        "The two lower paths share the current. M reads 1.00 V.",
        f"W = {wave:+.2f} V      M = (5 V + W) / 3 = {(5 + wave) / 3:.2f} V",
        "Both taps are at 2.50 V. No current crosses the 330 Ω link.",
    )[n]
    center(c, caption, (810, 597), 16, SUN)


def amplifier(c, elapsed, gain_demo):
    """Yellow and purple trace voltages. The ideal inputs draw no load current."""
    gain = 1.5 if gain_demo else 1.0
    phase = elapsed % 6.3
    screen = c.screen
    steady = c.reduced_motion
    center(c, "Input 2.50 V", (572, 181), 16, YELLOW, True)
    center(c, f"Output {2.5 * gain:.2f} V", (808, 181), 16, PURPLE, True)

    def draw(path, color, t, *, arrow=None):
        pg.draw.lines(screen, color, False, path, 3)
        pulse(screen, arrow if steady and arrow else path, t, color, steady=steady)

    # Input divider, sense lead and load return.
    tap = (520, 411)
    draw(resistor_path((520, 285), tap), YELLOW, phase, arrow=((520, 285), (520, 318)))
    draw(resistor_path(tap, (520, 540)), YELLOW, phase - 1, arrow=((520, 504), (520, 540)))
    draw([tap, (734, 411)], YELLOW, phase - 1)
    for y in (348, 476):
        c.text("1 kΩ", 538, y - 10, 16)
    center(c, "+5 V", (520, 263), 16, SUN)
    center(c, "0 V", (520, 562), 16, FOAM)
    pg.draw.line(screen, FOAM, (520, 540), (1094, 540), 3)

    # Feedback is a direct connection in the actual lab. The optional
    # comparison uses a non-inverting 1 + Rf/Rg circuit with the same input.
    output = (942, 377)
    top = (942, 255)
    feedback = (673, 255)
    path = resistor_path(top, feedback) if gain_demo else [top, feedback]
    # Let the input reach the triangle and the gain respond before the
    # output branches toward the load and the feedback network.
    branch = phase - 3.2
    draw([output, *path], PURPLE, branch / 1.8, arrow=(output, top))
    draw([feedback, (673, 343), (734, 343)], PURPLE, (branch - 1.8) / 0.9, arrow=(feedback, (673, 343)))
    if gain_demo:
        draw(
            resistor_path(feedback, (562, 255)),
            PURPLE,
            (branch - 1.8) / 0.9,
            arrow=((589, 255), (562, 255)),
        )
        pg.draw.line(screen, FOAM, (562, 255), (562, 271), 3)
        for j, w in enumerate((12, 8, 4)):
            pg.draw.line(screen, FOAM, (562 - w, 271 + j * 5), (562 + w, 271 + j * 5), 2)
        center(c, "2 kΩ", (618, 232), 16)
        center(c, "1 kΩ", (808, 232), 16)
        pg.draw.circle(screen, PURPLE, feedback, 5)
    else:
        center(c, "Feedback", (808, 232), 16, PURPLE)
    draw([(905, 377), output], PURPLE, (phase - 2.8) / 0.4)
    draw([output, (1094, 377)], PURPLE, branch)
    draw(resistor_path((1094, 377), (1094, 540)), PURPLE, branch - 1, arrow=((1094, 488), (1094, 540)))
    center(c, "10 kΩ", (1046, 459), 16)
    center(c, "Load", (1046, 483), 15, FOAM)

    triangle = [(734, 292), (734, 462), (905, 377)]
    pg.draw.polygon(screen, SEA, triangle)
    border = FOAM
    if not steady and 2 <= phase < 2.8:
        border = YELLOW if phase < 2.4 else PURPLE
    pg.draw.lines(screen, border, True, triangle, 3)
    for y, sign in ((343, "−"), (411, "+")):
        center(c, sign, (755, y), 22, WHITE)
    center(c, f"{gain:g}×", (801, 377), 20, PURPLE if gain_demo else WHITE, True)
    center(c, "7   +5 V", (844, 305), 16, SUN)
    center(c, "4   −5 V", (844, 448), 16, SUN)
    for pt, color in (
        (tap, YELLOW),
        ((734, 411), YELLOW),
        ((734, 343), PURPLE),
        (output, PURPLE),
        ((1094, 377), PURPLE),
        ((520, 540), FOAM),
    ):
        pg.draw.circle(screen, color, pt, 5)
    for label, x, y in (("3", 715, 389), ("2", 715, 321), ("6", 962, 355), ("M", 1094, 355)):
        center(c, label, (x, y), 16, WHITE)
    caption = (
        "Gain demo   •   2.50 V × 1.5 = 3.75 V"
        if gain_demo
        else "Lab circuit   •   The follower copies 2.50 V and drives the load."
    )
    center(c, caption, (810, 591), 17, WHITE)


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

    def compare_gain():
        g.gain_demo = not g.gain_demo
        g.lab_started = g.now

    lesson_frame(c, (68, 43, 1144, 700), PIER)
    c.text(f"PIER LAB {n + 1}", 102, 84, 19, MINT, True)
    c.text(g.level.title, 379, 80, 23, SUN)
    if g.can_repair:
        c.button((787, 71, 183, 42), "Repair a board", g.start_repair, MINT, INK)
        c.button((993, 71, 176, 42), "Start empty", g.back)
    else:
        c.button((993, 71, 176, 42), "Go to board   >", g.back, MINT, INK)
    dock_view(c, PIER, (102, 147, 323, 131), g.now)
    shark(c, 263, 266, 148, g.now)
    c.text(GUIDE.upper(), 102, 296, 16, SUN, True)
    dialogue, note = g.level.dialogue, NOTES[n]
    if g.gain_demo:
        dialogue = "Gain tells us how much the voltage grows. Two resistors now feed part of the purple output back to pin 2. The yellow input stays at 2.50 V."
        note = "The gain is 1 + 1 kΩ / 2 kΩ, or 1.5. That makes the output 3.75 V. The power supplies provide the extra energy."
    y = wrap(c, dialogue, (102, 326, 323, 122), 17, WHITE, 3)
    y = wrap(c, note, (102, y + 10, 323, 100), 16, FOAM, 3)
    if g.gain_demo:
        wrap(
            c,
            "This is a comparison only. The board still uses the 1× follower.",
            (102, y + 10, 323, 66),
            16,
            MINT,
            2,
        )
    elif g.can_repair:
        wrap(
            c,
            "Try a repair to find mistakes in a wired board, or start with empty holes.",
            (102, y + 10, 323, 66),
            16,
            MINT,
            2,
        )
    c.box((450, 147, 720, 474), DEEP, EDGE)
    elapsed = g.now - g.lab_started
    if n == 4:
        amplifier(c, elapsed, g.gain_demo)
        c.button(
            (949, 160, 203, 42),
            "Show lab circuit" if g.gain_demo else "Try 1.5× gain",
            compare_gain,
            PURPLE,
            INK,
        )
    else:
        center(c, "Yellow follows current. Zigzags are resistors.", (810, 186), 17, YELLOW)
        diagram(c, n, elapsed)
    goal = g.level.goal
    if g.gain_demo:
        goal = "Compare the two voltages. Choose Show lab circuit to see the wiring for Echo Station."
    wrap(c, goal, (103, 649, 1050, 72), 19, WHITE)
