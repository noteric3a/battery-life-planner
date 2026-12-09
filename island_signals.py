"""Animated signal paths for the isolated practice circuits in the island guide."""

from functools import partial

import pygame as pg

from console import GOLD, INK, MINT, MUTED, TILE, WHITE
from island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from island_pulse import CYAN, YELLOW, pulse


def lamp(c, x, y, on, flash, *, dim=False):
    if on and flash and not c.reduced_motion:
        pg.draw.circle(c.screen, YELLOW, (x, y), 26, 3)
    glow = "#bf8e40" if dim else SUN
    pg.draw.circle(c.screen, "#264e58" if on else TILE, (x, y), 24)
    pg.draw.circle(c.screen, glow if on else EDGE, (x, y), 17)
    pg.draw.circle(c.screen, WHITE if on else MUTED, (x - 5, y - 6), 4)


def combined_gates(c, demo, phase):
    """Follow one example through the gates. Dots are branches, gaps are crossings."""
    bits, result = demo.bits, demo.result
    a, b = bits["A"], bits["B"]

    lead = partial(signal_path, c, phase)

    def branch(x, y, bit):
        pg.draw.circle(c.screen, YELLOW if bit else CYAN, (x, y), 5)

    def gate(name, x, y, w, h):
        c.box((x, y, w, h), SEA, FOAM)
        center(c, name, (x + w // 2, y + h // 2), 16, WHITE)

    def output(pin, x, y, role=""):
        value = result[pin]
        lamp(c, x, y, value, phase >= 0.93)
        color = YELLOW if value else CYAN
        location = (x, y + 44) if demo.index == 14 else (x + 69, y - 10 if role else y)
        center(c, f"{pin} = {value}", location, 17, color)
        if role:
            center(c, role, (x + 69, y + 12), 15, FOAM)

    if demo.index == 13:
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


def digital_demo(c, demo, n, phase, *, capture=False):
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
    if n >= 18:
        memory_demo(c, demo, phase, capture)
        if demo.clock_step:
            pin, _ = demo.clock_step
            row = 518 if pin == "Tick" else 409 + (2 * buttons.index(pin) - len(buttons) + 1) * 26
            pg.draw.rect(c.screen, MINT, (589, row - 24, 124, 48), 2)
    elif n >= 15:
        micro_demo(c, demo, phase)
    elif n >= 12:
        combined_gates(c, demo, phase)
    else:
        gate_demo(c, demo, n, phase)


def gate_demo(c, demo, n, phase):
    def signal(x1, x2, row, bit, start, end):
        color = YELLOW if bit else CYAN
        pg.draw.line(c.screen, color, (x1, row), (x2, row), 2)
        progress = (phase - start) / (end - start)
        pulse(c.screen, ((x1, row), (x2, row)), progress, color, steady=c.reduced_motion)

    data = demo.result
    inputs = demo.buttons
    y = 409
    if n in (9, 10, 11):
        # Show two real stages and the intermediate result for three-input gates.
        a, b = demo.bits["A"], demo.bits["B"]
        middle = {9: a | b, 10: a ^ b, 11: a & b}[n]
        label = {9: "OR", 10: "XOR", 11: "AND"}[n]
        for j, p in enumerate(inputs):
            y0 = y + (2 * j - len(inputs) + 1) * 26
            on = demo.bits[p]
            if j == 2:
                signal(709, 836, y0, on, 0, 0.56)
            else:
                signal(709, 742, y0, on, 0, 0.25)
        top = 383 if n != 11 else y
        c.box((742, top - 36, 66, 72), SEA, FOAM)
        center(c, label, (775, top), 17)
        signal(808, 836, top, middle, 0.30, 0.56)
        center(c, str(middle), (821, top - 17), 16, YELLOW if middle else CYAN)
        c.box((836, top - 15, 76, 111 if n != 11 else 45), SEA, FOAM)
        second = "NOT" if n == 11 else label
        center(c, second, (874, top + 38 if n != 11 else top + 7), 17)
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
    if n == 8:
        # The AND silhouette shows two distinct inputs and one output.
        pg.draw.circle(c.screen, FOAM, (850, y), 52)
        c.box((786, y - 52, 64, 105), FOAM)
        c.box((790, y - 48, 60, 97), DEEP)
        pg.draw.circle(c.screen, DEEP, (850, y), 48)
    else:
        c.box((786, 350, 119, 118), SEA, FOAM)
    center(c, "AND" if n == 8 else "NOT", (844, y), 18, WHITE)
    for i, p in enumerate(inputs):
        row = y + (2 * i - len(inputs) + 1) * 26
        signal(709, 786, row, demo.bits[p], 0, 0.42)
    on = data["L"]
    signal(900 if n == 8 else 905, 959, y, on, 0.50, 0.90)
    lamp(c, 983, y, on, phase >= 0.90)
    c.text(f"L = {on}", 1020, y - 11, 17, YELLOW if on else CYAN)
    if n == 7:
        note = f"A is {demo.bits['A']}. NOT flips it, so L is {data['L']}."
    else:
        note = (
            "Both inputs are 1. The output is on."
            if data["L"]
            else "At least one input is 0. The output stays off."
        )
    center(c, note, (848, 520), 17, FOAM)


def bit_color(bit):
    return YELLOW if bit else CYAN


def signal_path(c, phase, bit, start, end, *path):
    """Leave a small break where independent paths cross."""
    color = bit_color(bit)
    pg.draw.lines(c.screen, DEEP, False, path, 8)
    pg.draw.lines(c.screen, color, False, path, 2)
    pulse(c.screen, path, (phase - start) / (end - start), color, steady=c.reduced_motion, radius=5)


def micro_demo(c, demo, phase):
    """A powered copy or mask program with an optional external override."""
    lead = partial(signal_path, c, phase)
    a, b = demo.bits["A"], demo.bits.get("B", 0)
    mask, override = "B" in demo.bits, "C" in demo.bits
    enabled = a & (1 - b)
    light = demo.result["L"]
    mid = 383 if override else 409
    x = 750 if override else 786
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
    if override:
        lead(enabled, 0.3, 0.55, (right, mid), (915, mid))
        center(c, enabled, (888, mid - 16), 16, bit_color(enabled))
        lead(demo.bits["C"], 0, 0.55, (709, 461), (915, 461))
        c.box((915, 366, 63, 112), SEA, FOAM)
        center(c, "OR", (946, 422), 17)
        lead(light, 0.60, 0.91, (978, 422), (1007, 422))
        lamp(c, 1031, 422, light, phase >= 0.91)
        center(c, f"L = {light}", (1084, 422), 16, bit_color(light))
        note = f"MCU gives E = {enabled}.    E OR C gives L = {light}."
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


def memory_demo(c, demo, phase, capture):
    """The next bit can change freely. The stored bit alone drives the lamp."""
    c.button((593, 497, 116, 42), "Tick", demo.tick, GOLD, INK)
    if "Q1" in demo.bits:
        counter_demo(c, demo, phase, capture)
        return
    lead = partial(signal_path, c, phase)
    feedback = demo.index == 19
    a, q, d = demo.bits["A"], demo.bits["Q0"], demo.result["D0"]
    y = 422 if feedback else 409
    lead(a, 0, 0.36, (709, 409), (744, 409))
    if feedback:
        lead(q, 0, 0.36, (975, 409), (975, 346), (726, 346), (726, 435), (744, 435))
    c.box((744, y - 32, 66, 64), SEA, FOAM)
    center(c, "XOR" if feedback else "NOT", (777, y), 17)
    lead(d, 0.39, 0.85, (810, y), (836, y), (836, 409), (862, 409))
    center(c, f"D0={d}", (836, 388), 15, bit_color(d))
    c.box((862, 371, 86, 76), "#165e5b" if capture else SEA, MINT if capture else FOAM)
    center(c, "Stored", (905, 392), 15, FOAM)
    center(c, f"Q0 = {q}", (905, 424), 17, bit_color(q))
    lead(q, 0, 0.42, (948, 409), (1004, 409))
    if feedback:
        pg.draw.circle(c.screen, bit_color(q), (975, 409), 5)
    lamp(c, 1028, 409, q, 0.42 <= phase <= 0.55)
    center(c, f"L = {q}", (1083, 409), 16, bit_color(q))
    note = f"Tick will change Q0 from {q} to {d}." if d != q else f"Tick will keep Q0 at {q}."
    center(c, note, (918, 518), 16, FOAM)


def counter_demo(c, demo, phase, capture):
    """Show both pending bits beside the corresponding stored bits and lights."""
    lead = partial(signal_path, c, phase)
    enabled = demo.bits["A"] and not demo.bits["B"]
    result = demo.result
    now = 2 * demo.bits["Q1"] + demo.bits["Q0"]
    after = 2 * result["D1"] + result["D0"]
    for j, pin in enumerate(("A", "B")):
        y = 383 + j * 52
        lead(demo.bits[pin], 0, 0.3, (709, y), (742, y))
    c.box((742, 357, 94, 104), SEA, FOAM)
    center(c, "MCU", (789, 379), 16)
    center(c, f"E = {int(enabled)}", (789, 407), 16, bit_color(enabled))
    center(c, "Count" if enabled else "Hold", (789, 437), 15, FOAM)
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
        lamp(c, 1054, y, q, 0.56 <= phase <= 0.69)
        center(c, "L" + k, (1099, y), 15, bit_color(q))
    center(c, f"Count now  {now:02b} = {now}     After Tick  {after:02b} = {after}", (919, 518), 16, FOAM)
