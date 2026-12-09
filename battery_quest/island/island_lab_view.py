"""One-page illustrated field notes. Only the electrical junctions matter."""

import pygame as pg

from battery_quest.common.console import INK, MINT, TILE, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, GUIDE, SEA, SUN, center, shark, wrap
from battery_quest.island.island_labs import FIRST_LAB
from battery_quest.island.island_meter import LIVE, volts
from battery_quest.island.island_pulse import PURPLE, YELLOW, pulse, spark
from battery_quest.island.island_scenery import PIER, dock_view, lesson_frame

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
    "In this example the paths rejoin at A. The lower resistance lets more current through the 470 Ω branch.",
    "The 500 Ω section gets one fifth of the 5 V. Keep red at M and move black. What changes when black is higher?",
    "Hold the crest and trough. W swings by 4 V in all. Watch how M moves only a third as far and stays above 0 V.",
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


def mixer_preview(c, instant):
    """Use identical voltage axes to compare one cycle of W with the smaller wave at M."""
    t = instant % 4
    for left, reading, name, tint in (
        (523, (0, 2), "W input", SUN),
        (934, (5 / 3, 2 / 3), "M output", MINT),
    ):

        def sample(s, left=left, reading=reading):
            """Map a time sample to the scope trace using the display's voltage scale."""
            return left + round(45 * s), 478 - round(21 * volts(reading, s))

        center(c, f"{name}   {volts(reading, t):.2f} V", (left + 90, 392), 16, tint)
        for value in (2, 0, -2):
            y = 478 - 21 * value
            center(c, f"{value} V", (left - 25, y), 14, FOAM)
            pg.draw.line(c.screen, FOAM if value == 0 else EDGE, (left, y), (left + 180, y))
        x, y = sample(t)
        pg.draw.line(c.screen, EDGE, (x, 418), (x, 534), 2)
        pg.draw.lines(c.screen, tint, False, [sample(i / 45) for i in range(181)], 3)
        pg.draw.circle(c.screen, WHITE, (x, y), 5)


def divider_preview(c, points, probe):
    """Move the reference lead without changing the divider or its current."""
    high = probe.black == "+"
    contact = "5 V" if high else "0 V"
    for pin, direction, color, sign in (("M", -1, "#c33731", "+"), (contact, 1, "#111927", "−")):
        x, y = points[pin]
        end = x + 32 * direction, y + 32
        pg.draw.line(c.screen, WHITE, (x, y), end, 8)
        pg.draw.line(c.screen, color, (x, y), end, 5)
        pg.draw.circle(c.screen, WHITE, end, 14)
        pg.draw.circle(c.screen, color, end, 12)
        center(c, sign, end, 17, WHITE)
    result = "1 V − 5 V = −4 V" if high else "1 V − 0 V = 1 V"
    center(c, f"Red minus black      {result}", (810, 547), 18, MINT)


def diagram(c, n, elapsed, preview=LIVE):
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
            spans = ((2, len(path) - 3),) if part and not led else ()
            traces.append((still if c.reduced_motion else path, phase - stage, spans))
    for name, (x, y) in points.items():
        pg.draw.circle(c.screen, SUN, (x, y), 5)
        if not name.islower():
            # Keep the labels clear of the vertical forks at the parallel resistors.
            offset = {(1, "M"): -19, (1, "0 V"): 28, (3, "M"): -20}.get((n, name), 0)
            center(c, name, (x + offset, y - 24 if y < 540 else y + 23), 16, SUN)
    for path, progress, spans in traces:
        pulse(c.screen, path, progress, steady=c.reduced_motion, resistors=spans)
    instant = elapsed if preview.phase is None else preview.phase
    if n == 1:
        divider_preview(c, points, preview)
    if n == 2:
        mixer_preview(c, instant)
    if n == 3:
        for x in (553, 1053):
            center(c, "2.50 V", (x, 403), 16, MINT)
    wave = volts((0, 2), instant)
    caption = (
        "About 68% of the current takes the 470 Ω path and 32% takes the 1 kΩ path.",
        "The voltage at M stays 1 V above ground. Only the meter’s reference moves.",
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

    def draw(path, color, t, *, arrow=None, resistive=False):
        """Overlay a moving pulse on a circuit path, marking any resistor span."""
        pg.draw.lines(screen, color, False, path, 3)
        # A resistor_path ends in a nine-point symbol and a straight lead.
        spans = ((len(path) - 10, len(path) - 2),) if resistive else ()
        pulse(screen, arrow if steady and arrow else path, t, color, steady=steady, resistors=spans)

    # Input divider, sense lead and load return.
    tap = (520, 411)
    draw(resistor_path((520, 285), tap), YELLOW, phase, arrow=((520, 285), (520, 318)), resistive=True)
    draw(resistor_path(tap, (520, 540)), YELLOW, phase - 1, arrow=((520, 504), (520, 540)), resistive=True)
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
    draw([output, *path], PURPLE, branch / 1.8, arrow=(output, top), resistive=gain_demo)
    draw([feedback, (673, 343), (734, 343)], PURPLE, (branch - 1.8) / 0.9, arrow=(feedback, (673, 343)))
    if gain_demo:
        draw(
            resistor_path(feedback, (562, 255)),
            PURPLE,
            (branch - 1.8) / 0.9,
            arrow=((589, 255), (562, 255)),
            resistive=True,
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
    draw(
        resistor_path((1094, 377), (1094, 540)),
        PURPLE,
        branch - 1,
        arrow=((1094, 488), (1094, 540)),
        resistive=True,
    )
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
    for y, edge in ((305, 321), (448, 433)):
        pg.draw.line(screen, SUN, (793, y), (793, edge), 3)
        pg.draw.circle(screen, SUN, (793, y), 4)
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
    center(c, "Colors trace voltages. The ideal inputs draw no current.", (830, 562), 15, FOAM)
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
        """Project the voltage onto the small waveform display around its midpoint."""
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
    if not free and not g.circuit.error and not g.ready:
        # Use the identical steps as the lab meter. Probing W or a free strip
        # must never earn credit for sampling the actual output at M.
        target = sample(g.probes[g.next_probe_index].phase)
        hit = pg.Rect(0, 0, 36, 34)
        hit.center = target
        pg.draw.circle(c.screen, SUN, target, 11, 3)
        c.targets.append((hit, g.move_probes))
    caption = f"{high - low:.2f} V peak to peak"
    if pg.Rect(1027, 280, 209, 103).collidepoint(g.pointer):
        # The cursor inspects the waveform without changing the held sample.
        instant = (g.pointer[0] - 1027) / 52
        x, y = sample(instant)
        pg.draw.line(c.screen, FOAM, (x, 288), (x, 374))
        pg.draw.circle(c.screen, WHITE, (x, y), 4)
        caption = f"Cursor   {round(volts(reading, instant), 2) or 0:.2f} V"
    center(c, caption, (1163, 262), 14, WHITE)


def draw_lab(g):
    """Present the current lab's illustration, controls and measurement goal."""
    c = g.c
    n = g.number - FIRST_LAB

    def compare_gain():
        """Switch gain examples and restart the animated signal comparison."""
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
        if n in (1, 2):
            # These held samples belong to the drawing, never the scored board meter.
            labels = (
                ("Black on 0 V", "Black on +5 V")
                if n == 1
                else ("Midpoint" if c.reduced_motion else "Live wave", "Hold crest", "Hold trough")
            )
            start = 815 - 171 * len(labels) // 2
            for i, (label, view) in enumerate(zip(labels, g.probes, strict=True)):
                active = g.lesson_probe == view
                c.button(
                    (start + i * 171, 222, 160, 40),
                    label,
                    lambda t=view: setattr(g, "lesson_probe", t),
                    MINT if active else TILE,
                    INK if active else WHITE,
                )
        diagram(c, n, elapsed, g.lesson_probe)
    goal = g.level.goal
    if g.gain_demo:
        goal = "Compare the two voltages. Choose Show lab circuit to see the wiring for Echo Station."
    wrap(c, goal, (103, 649, 1050, 72), 19, WHITE)
