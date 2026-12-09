"""Animated signal paths for the isolated practice circuits in the island guide."""

from functools import partial
from math import cos, pi, sin

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, MUTED, TILE, WHITE
from battery_quest.common.logic import OPERATIONS
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_parts import pixel_part
from battery_quest.island.island_pulse import CLOCK_CAPTURE, CYAN, YELLOW, clock_wave, pulse, resistor_body


def lamp(c, x, y, on, flash, *, dim=False):
    """Show an output lamp's state and flash its rim when a high signal arrives."""
    if on and flash and not c.reduced_motion:
        pg.draw.circle(c.screen, YELLOW, (x, y), 26, 3)
    glow = "#bf8e40" if dim else SUN
    pg.draw.circle(c.screen, "#264e58" if on else TILE, (x, y), 24)
    pg.draw.circle(c.screen, glow if on else EDGE, (x, y), 17)
    pg.draw.circle(c.screen, WHITE if on else MUTED, (x - 5, y - 6), 4)


def combined_gates(c, demo, phase):
    """Follow one example through the gates. Dots are branches, gaps are crossings."""
    bits, result = demo.bits, demo.result
    a, b = bits["A"], bits.get("B", 0)

    lead = partial(signal_path, c, phase)

    def branch(x, y, bit):
        """Color a junction to match the logic value on its incoming wire."""
        pg.draw.circle(c.screen, YELLOW if bit else CYAN, (x, y), 5)

    def gate(name, x, y, w, h):
        """Draw a labeled operation block at the given schematic bounds."""
        c.box((x, y, w, h), SEA, FOAM)
        center(c, name, (x + w // 2, y + h // 2), 16, WHITE)

    def output(pin, x, y, role=""):
        """Show an output bit and its role beside the corresponding indicator."""
        value = result[pin]
        lamp(c, x, y, value, phase >= 0.93)
        color = YELLOW if value else CYAN
        location = (x, y + 44) if demo.index == 14 else (x + 69, y - 10 if role else y)
        center(c, f"{pin} = {value}", location, 17, color)
        if role:
            center(c, role, (x + 69, y + 12), 15, FOAM)

    if demo.index == 35:
        lead(a, 0, 0.15, (709, 409), (761, 409))
        lead(a, 0.15, 0.9, (761, 409), (761, 365), (963, 365))
        lead(a, 0.15, 0.45, (761, 409), (761, 453), (819, 453))
        gate("NOT", 819, 430, 76, 46)
        lead(result["L0"], 0.5, 0.9, (895, 453), (963, 453))
        branch(761, 409, a)
        output("L1", 987, 365, "Direct")
        output("L0", 987, 453, "Inverted")
        note = "The dot splits A. Only the lower branch flips it."
    elif demo.index == 36:
        lead(a, 0, 0.1, (709, 383), (748, 383))
        lead(a, 0.1, 0.57, (748, 383), (748, 354), (884, 354))
        lead(a, 0.1, 0.57, (748, 383), (748, 432), (884, 432))
        lead(b, 0, 0.16, (709, 435), (728, 435), (728, 464), (779, 464))
        lead(b, 0.16, 0.57, (779, 464), (779, 386), (884, 386))
        lead(b, 0.16, 0.28, (779, 464), (802, 464))
        gate("NOT", 802, 447, 54, 34)
        lead(1 - b, 0.32, 0.57, (856, 464), (884, 464))
        branch(748, 383, a)
        branch(779, 464, b)
        for pin, row in (("L1", 370), ("L0", 448)):
            gate("AND", 884, row - 29, 65, 58)
            lead(result[pin], 0.62, 0.91, (949, row), (985, row))
            output(pin, 1009, row)
        note = f"B selects L{b}. " + ("The call gets through." if a else "There’s no call to send.")
    elif demo.index == 13:
        # Each button fans out to both gates, with no join where B crosses A.
        lead(a, 0, 0.16, (709, 383), (750, 383))
        lead(a, 0.16, 0.46, (750, 383), (750, 352), (835, 352))
        lead(a, 0.16, 0.46, (750, 383), (750, 407), (812, 407), (812, 429), (835, 429))
        lead(b, 0, 0.16, (709, 435), (786, 435))
        lead(b, 0.16, 0.46, (786, 435), (786, 386), (835, 386))
        lead(b, 0.16, 0.46, (786, 435), (786, 466), (835, 466))
        branch(750, 383, a)
        branch(786, 435, b)
        for name, pin, role, row in (("AND", "L1", "Carry", 369), ("XOR", "L0", "Ones", 448)):
            gate(name, 835, row - 30, 79, 60)
            lead(result[pin], 0.51, 0.91, (914, row), (960, row))
            output(pin, 984, row, role)
        hi, lo = result["L1"], result["L0"]
        note = f"Binary {hi}{lo}    •    {hi} × 2 + {lo} × 1 = {hi * 2 + lo}"
    elif demo.index == 12:
        storm = bits["C"]
        request, safe = a | b, 1 - storm
        lead(a, 0, 0.26, (709, 357), (758, 357))
        lead(b, 0, 0.26, (709, 409), (758, 409))
        lead(storm, 0, 0.26, (709, 461), (758, 461))
        gate("OR", 758, 344, 74, 78)
        gate("NOT", 758, 439, 74, 44)
        for value, row in ((request, 383), (safe, 461)):
            lead(value, 0.31, 0.59, (832, row), (902, row))
            center(c, str(value), (867, row - 16), 16, YELLOW if value else CYAN)
        gate("AND", 902, 365, 70, 111)
        lead(result["L"], 0.65, 0.91, (972, 420), (1006, 420))
        output("L", 1030, 420)
        note = f"Request {request}    •    Safe weather {safe}    •    " + (
            "Launch!" if result["L"] else "Stay docked"
        )
    else:
        select = bits["C"]
        lead(a, 0, 0.42, (709, 357), (845, 357))
        lead(b, 0, 0.42, (709, 409), (778, 409), (778, 426), (845, 426))
        lead(select, 0, 0.08, (709, 461), (730, 461))
        lead(select, 0.08, 0.42, (730, 461), (845, 461))
        lead(select, 0.08, 0.26, (730, 461), (730, 383), (753, 383))
        branch(730, 461, select)
        gate("NOT", 753, 366, 58, 34)
        lead(1 - select, 0.29, 0.42, (811, 383), (845, 383))
        for value, row in ((a & (1 - select), 370), (b & select, 444)):
            gate("AND", 845, row - 30, 60, 60)
            lead(value, 0.48, 0.68, (905, row), (951, row))
            center(c, str(value), (928, row - 15), 16, YELLOW if value else CYAN)
        gate("OR", 951, 356, 52, 103)
        lead(result["L"], 0.73, 0.91, (1003, 407), (1030, 407))
        output("L", 1054, 407)
        channel = "B" if select else "A"
        note = f"C is {select}. Only {channel} gets through, so L copies {channel} = {bits[channel]}."
    center(c, note, (848, 519), 16, FOAM)


def digital_demo(c, demo, n, phase, *, tick_age=None):
    """Present input toggles and the interactive signal diagram for a digital lesson."""
    buttons = demo.buttons
    for j, pin in enumerate(buttons):
        value = demo.bits[pin]
        row = 409 + (2 * j - len(buttons) + 1) * 26
        c.button(
            (593, row - 20, 116, 40),
            f"{pin}     {value}",
            partial(demo.toggle, pin),
            MINT if value else TILE,
            INK if value else WHITE,
        )
    if "Q0" in demo.bits:
        memory_demo(c, demo, phase, tick_age)
    elif "V" in demo.level.pins:
        micro_demo(c, demo, phase)
    elif n in (12, 13, 14, 35, 36):
        combined_gates(c, demo, phase)
    else:
        gate_demo(c, demo, n, phase)
    if action := demo.next_input:
        pin, _ = action
        row = 518 if pin == "Tick" else 409 + (2 * buttons.index(pin) - len(buttons) + 1) * 26
        pg.draw.rect(c.screen, MINT, (589, row - 24, 124, 48), 2)


def single_gate(c, name, y):
    """Draw the gate's standard silhouette and return the ends of its signal leads."""
    left, tip = 786, 902
    text_x = 843
    if name == "NOT":
        outline = [(left, y - 55), (tip, y), (left, y + 55)]
        text_x = 826
    elif name in ("AND", "NAND"):
        # The right semicircle meets straight walls at its top and bottom.
        angles = (pi * i / 40 for i in range(-20, 21))
        arc = [(850 + round(52 * cos(a)), y + round(52 * sin(a))) for a in angles]
        outline = [(left, y - 52), *arc, (left, y + 52)]
    else:
        # OR's concave back meets both input wires. XOR has a second arc.
        back = [(792 - round(24 * (dy / 52) ** 2), y + dy) for dy in range(-52, 53, 2)]
        top = [(768 + round(134 * i / 32), y - 52 + round(52 * (i / 32) ** 3)) for i in range(33)]
        outline = [*top, *((x, 2 * y - row) for x, row in reversed(top[:-1])), *reversed(back)]
        if name == "XOR":
            pg.draw.lines(c.screen, FOAM, False, [(x - 11, row) for x, row in back], 3)
    pg.draw.polygon(c.screen, SEA, outline)
    pg.draw.lines(c.screen, FOAM, True, outline, 4)
    center(c, name, (text_x, y), 18)
    if name in ("NOT", "NAND", "NOR"):
        pg.draw.circle(c.screen, FOAM, (tip + 8, y), 9)
        pg.draw.circle(c.screen, DEEP, (tip + 8, y), 6)
        tip += 16
    return left, tip


def try_gate_row(demo, values):
    """Apply both inputs together so an intermediate combination cannot count as a step."""
    demo.bits.update(zip(demo.buttons, values, strict=True))
    demo.changed = True
    demo.started = None
    demo.advance()


def gate_rows(c, demo):
    """Offer each input pattern as a button with its own miniature output lamp."""
    def arrow(x, y):
        """Draw the input-to-lamp direction even when the UI font lacks an arrow."""
        pg.draw.line(c.screen, FOAM, (x - 6, y), (x + 3, y), 2)
        pg.draw.polygon(c.screen, FOAM, [(x + 2, y - 4), (x + 7, y), (x + 2, y + 4)])

    inputs = demo.buttons
    pattern = tuple(demo.bits[pin] for pin in inputs)
    count = len(demo.level.table)
    left = 848 - (100 + count * 105) // 2
    center(c, "Try a row", (left + 44, 494), 16, WHITE)
    center(c, "  ".join(inputs), (left + 26, 519), 15, FOAM)
    arrow(left + 50, 519)
    center(c, "L", (left + 69, 519), 15, FOAM)
    for i, result in enumerate(demo.level.table):
        values = tuple(map(int, format(i, f"0{len(inputs)}b")))
        selected = values == pattern
        rect = pg.Rect(left + 100 + 105 * i, 485, 97, 45)
        c.button(rect, "", partial(try_gate_row, demo, values), "#205663" if selected else TILE)
        face = c.button_face(rect)
        if selected:
            pg.draw.rect(c.screen, MINT, face, 2)
        x, y = face.center
        for j, bit in enumerate(values):
            cx = x - 20 + (2 * j + 1 - len(values)) * 12
            c.box((cx - 10, y - 11, 20, 22), YELLOW if bit else DEEP, bit_color(bit))
            center(c, bit, (cx, y), 16, INK if bit else CYAN)
        arrow(x + 10, y)
        output = int(result)
        pg.draw.circle(c.screen, bit_color(output), (x + 31, y), 12)
        if not output:
            pg.draw.circle(c.screen, DEEP, (x + 31, y), 10)
        center(c, output, (x + 31, y), 16, INK if output else CYAN)


def gate_demo(c, demo, n, phase):
    """Animate a gate example from input signals through to the resulting output."""
    def signal(x1, x2, row, bit, start, end):
        """Carry a bit across a horizontal trace during its assigned time interval."""
        color = YELLOW if bit else CYAN
        pg.draw.line(c.screen, color, (x1, row), (x2, row), 2)
        progress = (phase - start) / (end - start)
        pulse(c.screen, ((x1, row), (x2, row)), progress, color, steady=c.reduced_motion)

    data = demo.result
    inputs = demo.buttons
    y = 409
    gates = [m.op for m in demo.level.modules if m.op]
    if n in (9, 10, 11, 31, 32, 34):
        # The first gate's value is visible between the two stages. A third
        # button, where present, goes directly to the second gate.
        label, second = gates
        middle = int(OPERATIONS[label]([demo.bits[p] for p in inputs[:2]]))
        for j, p in enumerate(inputs):
            y0 = y + (2 * j - len(inputs) + 1) * 26
            on = demo.bits[p]
            if j == 2:
                signal(709, 836, y0, on, 0, 0.56)
            else:
                signal(709, 742, y0, on, 0, 0.25)
        top = 383 if len(inputs) == 3 else y
        c.box((742, top - 36, 66, 72), SEA, FOAM)
        center(c, label, (775, top), 17)
        signal(808, 836, top, middle, 0.30, 0.56)
        center(c, str(middle), (821, top - 17), 16, YELLOW if middle else CYAN)
        if len(inputs) == 3:
            c.box((836, top - 15, 76, 111), SEA, FOAM)
            center(c, second, (874, top + 38), 17)
        else:
            c.box((836, top - 25, 76, 50), SEA, FOAM)
            center(c, second, (874, top), 17)
        signal(912, 959, y, data["L"], 0.61, 0.92)
        lamp(c, 983, y, data["L"], phase >= 0.92)
        c.text(f"L = {data['L']}", 1020, y - 11, 17, YELLOW if data["L"] else CYAN)
        center(
            c,
            f"{label} gives {middle}. Then {second} sends {data['L']} to L.",
            (848, 524),
            16,
            FOAM,
        )
        return
    on = data["L"]
    if n == 26:
        # First signal lesson. Show the current-limiting component and return.
        c.box((710, y - 1, 334, 3), bit_color(on))
        resistor = next(m for m in demo.level.modules if m.ohms)
        image = pixel_part(resistor, scale=2)
        c.screen.blit(image, image.get_rect(center=(807, y)))
        center(c, resistor.label, (807, y - 38), 16, WHITE)
        lamp(c, 947, y, on, 0.68 < phase < 0.8)
        center(c, f"L = {on}", (947, y - 40), 17, bit_color(on))
        center(c, "Ground", (1054, y + 34), 16, FOAM)
        for row, width in enumerate((40, 26, 12)):
            c.box((1044 + 5 * row, y - width // 2, 3, width), FOAM)
        if on:
            pulse(
                c.screen,
                ((710, y), *resistor_body(807, y), (1042, y)),
                phase,
                steady=c.reduced_motion,
                resistors=((1, 2),),
            )
        note = (
            "A supplies 5 V. Current flows to ground."
            if on
            else "A and ground are both at 0 V. No current flows."
        )
        center(c, note, (848, 520), 17, FOAM)
        return
    if n == 33:
        signal(709, 882, 383, demo.bits["A"], 0, 0.58)
        signal(709, 753, 435, demo.bits["B"], 0, 0.26)
        c.box((753, 413, 67, 44), SEA, FOAM)
        center(c, "NOT", (786, 435), 17)
        safe = 1 - demo.bits["B"]
        signal(820, 882, 435, safe, 0.31, 0.58)
        center(c, str(safe), (851, 420), 16, bit_color(safe))
        c.box((882, 362, 69, 94), SEA, FOAM)
        center(c, "AND", (916, y), 17)
        signal(951, 991, y, on, 0.62, 0.90)
        lamp(c, 1015, y, on, phase >= 0.90)
        center(c, f"L = {on}", (1080, y), 17, bit_color(on))
        center(
            c,
            f"Request = {demo.bits['A']}    •    Safe = {safe}    •    Passage = {on}",
            (848, 520),
            16,
            FOAM,
        )
        return
    if n == 37:
        # Let the player discover the majority rule without giving away
        # the four-gate wiring solution.
        count = sum(demo.bits.values())
        for j, p in enumerate(inputs):
            signal(709, 765, 357 + 52 * j, demo.bits[p], 0, 0.42)
        c.box((765, 340, 156, 138), SEA, FOAM)
        center(c, f"{count} of 3", (843, 369), 18)
        for i in range(3):
            c.box((793 + 36 * i, 394, 28, 30), YELLOW if i < count else TILE, EDGE)
        center(c, "Need 2 votes", (843, 451), 16, FOAM)
        output_x = 921
        note = "The crew voted yes." if on else "The crew needs more votes."
        center(c, note, (848, 520), 17, FOAM)
    else:
        input_x, output_x = single_gate(c, gates[0], y)
        for i, p in enumerate(inputs):
            row = y + (2 * i - len(inputs) + 1) * 26
            signal(709, input_x, row, demo.bits[p], 0, 0.42)
        gate_rows(c, demo)
    signal(output_x, 959, y, on, 0.50, 0.90)
    lamp(c, 983, y, on, phase >= 0.90)
    c.text(f"L = {on}", 1020, y - 11, 17, YELLOW if on else CYAN)


def bit_color(bit):
    """Distinguish high and low signal paths with yellow and cyan."""
    return YELLOW if bit else CYAN


def signal_path(c, phase, bit, start, end, *path):
    """Leave a small break where independent paths cross."""
    color = bit_color(bit)
    pg.draw.lines(c.screen, DEEP, False, path, 8)
    pg.draw.lines(c.screen, color, False, path, 2)
    pulse(c.screen, path, (phase - start) / (end - start), color, steady=c.reduced_motion, radius=5)


def micro_demo(c, demo, phase):
    """A copy or mask program followed by an optional external gate."""
    lead = partial(signal_path, c, phase)
    a, b = demo.bits["A"], demo.bits.get("B", 0)
    mask, extra_input = "B" in demo.bits, "C" in demo.bits
    gate = next((m.op for m in demo.level.modules if m.op in OPERATIONS), None)
    enabled = a & (1 - b)
    light = demo.result["L"]
    mid = 383 if extra_input else 409
    x = 750 if gate else 786
    right = x + 113
    c.box((x, mid - 49, 113, 98), SEA, FOAM)
    center(c, "MCU", (x + 56, mid), 18)
    center(c, "V   +5 V", (x + 56, mid - 32), 15, SUN)
    center(c, "G    0 V", (x + 56, mid + 32), 15, FOAM)
    for j, name in enumerate(("I", "J") if mask else ("I",)):
        y = mid + (2 * j - 1) * 26 if mask else mid
        bit = (a, b)[j]
        lead(bit, 0, 0.25, (709, y), (x, y))
        center(c, name, (x + 12, y), 16, bit_color(bit))
    center(c, "E", (right - 13, mid), 16, bit_color(enabled))
    if gate:
        lead(enabled, 0.3, 0.55, (right, mid), (915, mid))
        center(c, enabled, (888, mid - 16), 16, bit_color(enabled))
        if extra_input:
            lead(demo.bits["C"], 0, 0.55, (709, 461), (915, 461))
            c.box((915, 366, 63, 112), SEA, FOAM)
            row, operation = 422, f"E {gate} C"
        else:
            c.box((915, 377, 63, 64), SEA, FOAM)
            row, operation = 409, "NOT E"
        center(c, gate, (946, row), 17)
        lead(light, 0.60, 0.91, (978, row), (1007, row))
        lamp(c, 1031, row, light, phase >= 0.91)
        center(c, f"L = {light}", (1084, row), 16, bit_color(light))
        note = f"MCU gives E = {enabled}.    {operation} gives L = {light}."
    else:
        lead(enabled, 0.32, 0.90, (right, mid), (971, mid))
        lamp(c, 995, mid, light, phase >= 0.90)
        center(c, f"L = {light}", (1067, mid), 17, bit_color(light))
        if not mask:
            note = f"The chip copies I = {a} to E. The light follows A."
        elif b:
            note = "J is high. The chip blocks I and sends 0 to E."
        else:
            note = f"J is low. The chip lets I = {a} through to E."
    center(c, note, (848, 518), 16, FOAM)


def memory_demo(c, demo, phase, tick_age):
    """The next bit can change freely. The stored bit alone drives the lamp."""
    c.button((593, 497, 116, 42), "Tick", demo.tick, GOLD, INK)
    clock_wave(c.screen, (750, 506, 106, 24), tick_age)
    center(c, "1", (733, 505), 15, YELLOW)
    center(c, "0", (733, 531), 15, CYAN)
    center(c, "Clock  ·  rising edge", (793, 555), 15, MINT)
    capture = tick_age is not None and 0 <= tick_age < CLOCK_CAPTURE

    # Q already holds the sampled D. Feedback may have changed D again.
    def display(values, prefix):
        """Format one or two stored bits, including the decimal value for a pair."""
        low = values[prefix + "0"]
        if prefix + "1" not in values:
            return str(low)
        high = values[prefix + "1"]
        return f"{high}{low} ({2 * high + low})"

    stored = display(demo.bits, "Q")
    pending = display(demo.result, "D")
    saved = f"Q stored {stored}" if demo.clocked else f"Q holds {stored}"
    next_step = "keeps" if pending == stored else "saves"
    center(c, saved, (999, 508), 16, MINT if demo.clocked else WHITE)
    center(c, f"Next Tick {next_step} {pending}", (999, 534), 16, FOAM)
    center(c, "1   High", (951, 557), 15, YELLOW)
    center(c, "0   Low", (1044, 557), 15, CYAN)
    if "Q1" in demo.bits:
        counter_demo(c, demo, phase, capture)
        return
    lead = partial(signal_path, c, phase)
    q, d = demo.bits["Q0"], demo.result["D0"]
    gate = next((m.op for m in demo.level.modules if m.op in OPERATIONS), None)
    # Feedback starts at the current Q, before the clock captures the next D.
    feedback = demo.index in (19, 41, 42)
    store_x = 924 if demo.index == 42 else 862
    start = 744
    if demo.index == 42:
        enabled = demo.bits["A"] & (1 - demo.bits["B"])
        for pin, row in (("A", 383), ("B", 435)):
            lead(demo.bits[pin], 0, 0.1, (709, row), (734, row))
        c.box((734, 364, 66, 90), SEA, FOAM)
        center(c, "MCU", (767, 392), 16)
        center(c, f"E = {enabled}", (767, 424), 16, bit_color(enabled))
        lead(enabled, 0.14, 0.35, (800, 409), (835, 409))
        start = 835
    elif demo.buttons:
        lead(demo.bits["A"], 0, 0.36, (709, 409), (start, 409))
    else:
        center(c, "Clock only", (651, 409), 16, FOAM)
    branch = store_x + 106
    if feedback:
        other_y = 435 if demo.buttons else 409
        lead(
            q,
            0,
            0.36,
            (branch, 409),
            (branch, 346),
            (start - 18, 346),
            (start - 18, other_y),
            (start, other_y),
        )
    if gate:
        y = 422 if gate == "XOR" else 409
        c.box((start, y - 32, 66, 64), SEA, FOAM)
        center(c, gate, (start + 33, y), 17)
        start += 66
    else:
        y = 409
    lead(d, 0.39, 0.85, (start, y), (store_x - 10, y), (store_x - 10, 409), (store_x, 409))
    center(c, f"D0={d}", (store_x - 26, 379), 15, bit_color(d))
    c.box((store_x, 371, 86, 76), "#165e5b" if capture else SEA, MINT if capture else FOAM)
    center(c, "Stored", (store_x + 43, 392), 15, FOAM)
    center(c, f"Q0 = {q}", (store_x + 43, 424), 17, bit_color(q))
    lead(q, 0, 0.42, (store_x + 86, 409), (1040, 409))
    if feedback:
        pg.draw.circle(c.screen, bit_color(q), (branch, 409), 5)
    lamp(c, 1064, 409, q, 0.42 <= phase <= 0.55)
    center(c, f"L = {q}", (1064, 455), 16, bit_color(q))


def counter_demo(c, demo, phase, capture):
    """Show both pending bits beside the corresponding stored bits and lights."""
    lead = partial(signal_path, c, phase)
    enabled = demo.bits["A"] and not demo.bits.get("B", 0)
    result = demo.result
    if demo.index == 43:
        # B is the twos bit. Where the traces cross, a gap indicates no joint.
        lead(demo.bits["A"], 0, 0.66, (709, 383), (750, 383), (750, 439), (848, 439))
        lead(
            demo.bits["B"], 0, 0.66, (709, 435), (728, 435), (728, 408), (796, 408), (796, 380), (848, 380)
        )
        center(c, "From B", (798, 359), 15, FOAM)
        center(c, "From A", (798, 459), 15, FOAM)
    elif demo.index == 44:
        for pin, row in (("A", 383), ("B", 435)):
            lead(demo.bits[pin], 0, 0.27, (709, row), (740, row))
        c.box((740, 366, 68, 90), SEA, FOAM)
        center(c, "XOR", (774, 411), 16)
        lead(result["D0"], 0.32, 0.67, (808, 439), (848, 439))
        q = demo.bits["Q0"]
        lead(q, 0, 0.67, (1019, 439), (1019, 478), (829, 478), (829, 380), (848, 380))
        center(c, "Old Q0", (783, 478), 15, bit_color(q))
    else:
        for j, pin in enumerate(demo.buttons):
            y = 409 + (2 * j - len(demo.buttons) + 1) * 26
            lead(demo.bits[pin], 0, 0.3, (709, y), (742, y))
        action = "Count" if enabled else "Hold"
        carry = int(enabled and demo.bits["Q0"])
        labels = (
            (action, "Carry", str(carry)) if demo.index == 45 else ("MCU", f"E = {int(enabled)}", action)
        )
        c.box((742, 357, 87, 104), SEA, FOAM)
        for row, text in zip((379, 407, 437), labels):
            center(c, text, (785, row), 15, WHITE if row == 379 else FOAM)
        for pin, y in (("D1", 380), ("D0", 439)):
            lead(result[pin], 0.33, 0.67, (829, y), (848, y))
    center(c, "Next", (883, 342), 15, FOAM)
    center(c, "Stored", (973, 342), 15, FOAM)
    center(c, "Lights", (1065, 342), 15, FOAM)
    for j, k in enumerate(("1", "0")):
        y = 380 + 59 * j
        d, q = result["D" + k], demo.bits["Q" + k]
        pg.draw.lines(c.screen, MINT if capture else FOAM, False, [(924, y - 5), (930, y), (924, y + 5)], 2)
        for x, letter, value in ((883, "D", d), (973, "Q", q)):
            active = capture and letter == "Q"
            c.box((x - 35, y - 20, 70, 40), "#165e5b" if active else SEA, MINT if active else EDGE)
            center(c, f"{letter}{k} = {value}", (x, y), 16, bit_color(value))
        lead(q, 0, 0.56, (1008, y), (1030, y))
        if demo.index == 44 and k == "0":
            pg.draw.circle(c.screen, bit_color(q), (1019, y), 5)
        lamp(c, 1054, y, q, 0.56 <= phase <= 0.69)
        center(c, "L" + k, (1099, y), 15, bit_color(q))
