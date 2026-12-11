"""Animated signal paths for the isolated practice circuits in the island guide."""

from functools import partial
from math import cos, pi, sin

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, MUTED, TILE, WHITE
from battery_quest.common.led_flame import draw_led_flame
from battery_quest.common.logic import OPERATIONS
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_circuit import MCU_PROGRAMS
from battery_quest.island.island_levels import BOOT_CAMP
from battery_quest.island.island_nano import NANO_NAMES
from battery_quest.island.island_parts import draw_button_lock, draw_live_part, nano_image, nano_pad, pixel_part
from battery_quest.island.island_pulse import (
    CLOCK_CAPTURE,
    LOW_TRACE,
    PURPLE,
    YELLOW,
    clock_wave,
    pulse,
    resistor_body,
)

NOT_POWER = pg.Rect(761, 338, 166, 31)
SIGNAL_BUTTON = pg.Rect(627, 385, 48, 48)
SIGNAL_LEAD = pg.Rect(751, 465, 194, 38)


NANO_SUPPLY = pg.Rect(590, 466, 178, 35)


def lamp(c, x, y, on, flash, *, dim=False):
    """Show an output lamp's state and flash its rim when a high signal arrives."""
    if not on:
        pg.draw.circle(c.screen, LOW_TRACE, (x, y), 18)
        pg.draw.circle(c.screen, "#28323c", (x, y), 16)
        return
    draw_led_flame(c.screen, (x, y - 4), "led", c.motion_time)
    if flash and not c.reduced_motion:
        pg.draw.circle(c.screen, YELLOW, (x, y), 26, 3)
    glow = "#bf8e40" if dim else SUN
    pg.draw.circle(c.screen, "#264e58", (x, y), 24)
    pg.draw.circle(c.screen, glow, (x, y), 17)
    pg.draw.circle(c.screen, WHITE, (x - 5, y - 6), 4)


def combined_gates(c, demo, phase):
    """Follow one example through the gates. Dots are branches, gaps are crossings."""
    bits, result = demo.bits, demo.result
    a, b = bits["A"], bits.get("B", 0)

    lead = partial(signal_path, c, phase)

    def branch(x, y, bit):
        """Color a junction to match the logic value on its incoming wire."""
        pg.draw.circle(c.screen, YELLOW if bit else LOW_TRACE, (x, y), 5)

    def gate(name, x, y, w, h):
        """Draw a labeled operation block at the given schematic bounds."""
        c.box((x, y, w, h), SEA, FOAM)
        center(c, name, (x + w // 2, y + h // 2), 16, WHITE)

    def output(pin, x, y, role=""):
        """Show an output bit and its role beside the corresponding indicator."""
        value = result[pin]
        lamp(c, x, y, value, phase >= 0.93)
        location = (x, y + 44) if demo.index == 14 else (x + 69, y - 10 if role else y)
        center(c, f"{pin} = {value}", location, 17, bit_color(value))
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
            center(c, str(value), (867, row - 16), 16, bit_color(value))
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
            center(c, str(value), (928, row - 15), 16, bit_color(value))
        gate("OR", 951, 356, 52, 103)
        lead(result["L"], 0.73, 0.91, (1003, 407), (1030, 407))
        output("L", 1054, 407)
        channel = "B" if select else "A"
        note = f"C is {select}. Only {channel} gets through, so L copies {channel} = {bits[channel]}."
    center(c, note, (848, 519), 16, FOAM)


def digital_demo(c, demo, n, phase, *, tick_age=None):
    """Present input toggles and the interactive signal diagram for a digital lesson."""
    if n == 26:
        first_signal_demo(c, demo, phase)
        return
    if n == BOOT_CAMP:
        boot_camp_demo(c, demo, phase)
        return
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
    elif n == 7:
        inverter_demo(c, demo, phase)
    elif "V" in demo.level.pins:
        micro_demo(c, demo, phase)
    elif n in (27, 28, 29, 30, 31, 34):
        mission_gates(c, demo, n, phase)
    elif n in (12, 13, 14, 35, 36):
        combined_gates(c, demo, phase)
    else:
        gate_demo(c, demo, n, phase)
    if action := demo.next_input:
        pin, _ = action
        row = 518 if pin == "Tick" else 409 + (2 * buttons.index(pin) - len(buttons) + 1) * 26
        pg.draw.rect(c.screen, MINT, (589, row - 24, 124, 48), 2)


def signal_button(c, demo):
    """Show the practice button, its lock, and the keys used to operate it."""
    pressed = demo.bits["A"]
    module = demo.level.modules[0]
    art = pixel_part(module, (pressed,), 3)
    c.box((593, 382, 116, 54), SEA, MINT if demo.next_input else EDGE)
    c.screen.blit(art, art.get_rect(center=SIGNAL_BUTTON.center))
    center(c, "A", (610, 409), 18)
    center(c, pressed, (693, 409), 18, bit_color(pressed))
    if pressed:
        draw_button_lock(c.screen, SIGNAL_BUTTON)
    center(c, "Held" if pressed else "Released", (651, 449), 15, GOLD if pressed else FOAM)
    shift = pg.key.get_mods() & pg.KMOD_SHIFT
    c.box((590, 468, 55, 30), GOLD if shift else TILE, GOLD)
    center(c, "Shift", (618, 483), 16, INK if shift else SUN)
    center(c, "+", (652, 483), 15, FOAM)
    c.box((660, 468, 53, 30), TILE, EDGE)
    center(c, "Click", (687, 483), 16)
    c.targets.append((SIGNAL_BUTTON, demo.shift_click_button))


def first_signal_demo(c, demo, phase):
    """Trace the voltage from a held button and compare it with a floating lead."""
    signal_button(c, demo)
    y = 409
    led_x, resistor_x = 829, 960
    a = demo.bits["A"]
    floating = demo.alternate
    on = a and not floating
    rail, power = (651, 360), (651, 382)
    pg.draw.line(c.screen, GOLD, rail, power, 3)
    pg.draw.circle(c.screen, GOLD, rail, 4)
    center(c, "5 V into PWR", (651, 343), 15, GOLD)

    if floating:
        left, right = (729, y), (753, y)
        pg.draw.line(c.screen, YELLOW if a else LOW_TRACE, (710, y), left, 3)
        pg.draw.line(c.screen, LOW_TRACE, right, (1044, y), 3)
        for contact in (left, right):
            pg.draw.circle(c.screen, MUTED, contact, 4, 2)
    else:
        pg.draw.line(c.screen, YELLOW if on else LOW_TRACE, (710, y), (1044, y), 3)

    resistor = next(m for m in demo.level.modules if m.ohms)
    image = pixel_part(resistor, scale=2)
    c.screen.blit(image, image.get_rect(center=(resistor_x, y)))
    center(c, resistor.label, (resistor_x, y - 38), 16, WHITE)
    lamp(c, led_x, y, on, 0.45 < phase < 0.58)
    label = "L = ? · Floating" if floating else f"L = {a} · {5 * a} V"
    center(c, label, (led_x, y - 40), 17, bit_color(on))
    center(c, "Ground", (1054, y + 34), 16, FOAM)
    for row, width in enumerate((40, 26, 12)):
        c.box((1044 + 5 * row, y - width // 2, 3, width), FOAM)
    if on:
        pulse(c.screen, (rail, power), phase / 0.2, steady=c.reduced_motion)
        pulse(
            c.screen,
            ((710, y), *resistor_body(resistor_x, y), (1042, y)),
            (phase - 0.2) / 0.8,
            steady=c.reduced_motion,
            resistors=((1, 2),),
        )
    c.button(
        SIGNAL_LEAD,
        "Reconnect lead" if floating else "Disconnect lead",
        demo.toggle,
        MINT if floating else TILE,
        INK if floating else WHITE,
    )
    if floating:
        note = "The open lead leaves L with no defined voltage."
    elif on:
        note = "A supplies 5 V. Current flows through the LED."
    else:
        note = "The connected button holds L at 0 V."
    center(c, note, (848, 524), 17, FOAM)


def inverter_demo(c, demo, phase):
    """Show A controlling a switch between VCC and ground in a simplified inverter."""
    a = demo.bits["A"]
    powered = demo.powered
    high = powered and not a
    c.button(
        NOT_POWER,
        "Disconnect rails" if powered else "Connect rails",
        demo.toggle_power,
        TILE if powered else MINT,
        WHITE if powered else INK,
    )
    c.box((749, 377, 174, 115), SEA, FOAM)
    c.text("NOT", 761, 384, 15, WHITE, True)
    control = ((709, 409), (790, 409), (790, 431), (819, 431))
    control_color = PURPLE if a else "#77688e"
    pg.draw.lines(c.screen, control_color, False, control, 2)
    pg.draw.polygon(c.screen, control_color, [(813, 427), control[-1], (813, 435)])
    c.text("A selector", 754, 448, 14, PURPLE)
    if a:
        pulse(c.screen, control, phase, PURPLE, steady=c.reduced_motion, radius=5)

    vcc, ground, output = (844, 400), (844, 461), (886, 431)
    switch_to = ground if a else vcc
    supply = ((844, NOT_POWER.bottom + 2), vcc)
    return_path = (ground, (844, 503), (1092, 503), (1092, 431))
    led_at = (1048, 431)
    color = YELLOW if high else LOW_TRACE if powered else EDGE
    lead = supply if powered else ((844, 384), vcc)
    pg.draw.lines(c.screen, FOAM if powered else EDGE, False, lead, 3)
    return_color = FOAM if high else color
    pg.draw.lines(c.screen, return_color, False, return_path, 3)
    for i, half_width in enumerate((10, 7, 4)):
        y = 503 + 4 * i
        pg.draw.line(c.screen, return_color, (844 - half_width, y), (844 + half_width, y), 2)
    pg.draw.line(c.screen, color, output, switch_to, 3)
    pg.draw.line(c.screen, color, output, led_at, 3)
    pg.draw.line(c.screen, color, led_at, return_path[-1], 3)
    for pos in (vcc, ground, output):
        pg.draw.circle(c.screen, WHITE if powered else FOAM, pos, 4)
    c.text("VCC", 857, 379, 14, FOAM)
    c.text("GND", 857, 468, 14, FOAM)
    volts = 5 if high else 0
    output_label = f"Y = {volts} V" if powered else "Y = ?"
    c.text(output_label, 934, 387, 15, bit_color(high) if powered else FOAM)
    center(c, "LED L", (1048, 396), 15, WHITE)

    resistor = next(m for m in demo.level.modules if m.ohms)
    led = next(m for m in demo.level.modules if m.led)
    resistor_at = (970, 431)
    for module, pos, state in ((resistor, resistor_at, ()), (led, led_at, (high,))):
        draw_live_part(c, module, pos, state)
    if high:
        path = (*supply, output, *resistor_body(*resistor_at), led_at, *reversed(return_path))
        pulse(c.screen, path, phase, steady=c.reduced_motion, resistors=((3, 4),))

    note = "Y is floating. Connect the rails to power the gate."
    if powered:
        note = (
            "A selects VCC. Current flows through the resistor and LED."
            if high
            else "A selects ground. Y is 0 V and the LED goes dark."
        )
    center(c, note, (848, 528), 16, FOAM)
    if powered:
        gate_rows(c, demo, top=546)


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


def gate_rows(c, demo, *, top=485):
    """Offer each input pattern as a button with its own miniature output lamp."""
    def arrow(x, y):
        """Draw the input-to-lamp direction even when the UI font lacks an arrow."""
        pg.draw.line(c.screen, FOAM, (x - 6, y), (x + 3, y), 2)
        pg.draw.polygon(c.screen, FOAM, [(x + 2, y - 4), (x + 7, y), (x + 2, y + 4)])

    inputs = demo.buttons
    pattern = tuple(demo.bits[pin] for pin in inputs)
    count = len(demo.level.table)
    left = 848 - (100 + count * 105) // 2
    center(c, "Try a row", (left + 44, top + 9), 16, WHITE)
    center(c, "  ".join(inputs), (left + 26, top + 34), 15, FOAM)
    arrow(left + 50, top + 34)
    center(c, "L", (left + 69, top + 34), 15, FOAM)
    for i, result in enumerate(demo.level.table):
        values = tuple(map(int, format(i, f"0{len(inputs)}b")))
        selected = values == pattern
        rect = pg.Rect(left + 100 + 105 * i, top, 97, 45)
        c.button(rect, "", partial(demo.set_inputs, values), "#205663" if selected else TILE)
        face = c.button_face(rect)
        if selected:
            pg.draw.rect(c.screen, MINT, face, 2)
        x, y = face.center
        for j, bit in enumerate(values):
            cx = x - 20 + (2 * j + 1 - len(values)) * 12
            c.box((cx - 10, y - 11, 20, 22), YELLOW if bit else DEEP, bit_color(bit))
            center(c, bit, (cx, y), 16, INK if bit else MUTED)
        arrow(x + 10, y)
        output = int(result)
        pg.draw.circle(c.screen, bit_color(output), (x + 31, y), 12)
        if not output:
            pg.draw.circle(c.screen, DEEP, (x + 31, y), 10)
        center(c, output, (x + 31, y), 16, INK if output else MUTED)


def gate_demo(c, demo, n, phase):
    """Animate a gate example from input signals through to the resulting output."""
    def signal(x1, x2, row, bit, start, end):
        """Draw a horizontal connection, pulsing if the wire is high."""
        signal_path(c, phase, bit, start, end, (x1, row), (x2, row))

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
        center(c, str(middle), (821, top - 17), 16, bit_color(middle))
        if len(inputs) == 3:
            c.box((836, top - 15, 76, 111), SEA, FOAM)
            center(c, second, (874, top + 38), 17)
        else:
            c.box((836, top - 25, 76, 50), SEA, FOAM)
            center(c, second, (874, top), 17)
        signal(912, 959, y, data["L"], 0.61, 0.92)
        lamp(c, 983, y, data["L"], phase >= 0.92)
        c.text(f"L = {data['L']}", 1020, y - 11, 17, bit_color(data["L"]))
        center(
            c,
            f"{label} gives {middle}. Then {second} sends {data['L']} to L.",
            (848, 524),
            16,
            FOAM,
        )
        return
    on = data["L"]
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
    c.text("L = 1" if on else "L = 0 · Off", 1020, y - 11, 17, bit_color(on))


def bit_color(bit):
    """Keep logic labels legible while emphasizing the high state."""
    return YELLOW if bit else MUTED


def signal_path(c, phase, bit, start, end, *path):
    """Leave low paths still and animate high paths through their crossings."""
    pg.draw.lines(c.screen, DEEP, False, path, 8)
    pg.draw.lines(c.screen, YELLOW if bit else LOW_TRACE, False, path, 2)
    if bit:
        pulse(c.screen, path, (phase - start) / (end - start), steady=c.reduced_motion, radius=5)


def mission_gates(c, demo, n, phase):
    """Show intermediate signals and themed indicators for the new multi-gate missions."""
    lead = partial(signal_path, c, phase)
    parts = [m for m in demo.level.modules if m.op in OPERATIONS]
    inputs = tuple(demo.bits.values())
    first = int(OPERATIONS[parts[0].op](inputs[:len(parts[0].pins) - 1]))
    outputs = demo.result
    for j, bit in enumerate(inputs[:1] if n == 31 else inputs[:2]):
        y = 409 + (2 * j - len(inputs) + 1) * 26
        lead(bit, 0, 0.25, (709, y), (761, y))
    c.box((761, 344 if len(inputs) == 3 else 365, 73, 93), SEA, FOAM)
    center(c, parts[0].op, (798, 391 if len(inputs) == 3 else 411), 17)
    out = 391 if len(inputs) == 3 else 411
    left = 908
    if n == 34:
        lead(first, 0.26, 0.4, (834, out), (843, out))
        c.box((843, 368, 50, 44), SEA, FOAM)
        center(c, "NOT", (868, 390), 14)
        first = 1 - first
        start = 893
    else:
        start = 834
    lead(first, 0.28, 0.52, (start, out), (left, out))
    if len(inputs) == 3:
        lead(inputs[2], 0.15, 0.52, (709, 461), (left, 461))
    else:
        lead(first, 0.3, 0.8, (875, out), (875, 352), (1019, 352))
        pg.draw.circle(c.screen, bit_color(first), (875, out), 4)
    c.box((left, 373 if len(inputs) == 3 else 391, 69, 104 if len(inputs) == 3 else 55), SEA, FOAM)
    center(c, parts[-1].op, (left + 34, 424 if len(inputs) == 3 else 419), 17)
    final_pin = "L1" if n in (29, 31) else "L"
    lead(outputs[final_pin], 0.54, 0.9, (977, 420), (1019, 420))
    for m in demo.level.modules:
        if m.led:
            pin = m.pins[0]
            y = 352 if pin != final_pin else 420
            draw_live_part(c, m, (1051, y), (outputs[pin],))
            center(c, f"{pin} = {outputs[pin]}", (1100, y + 21), 15, bit_color(outputs[pin]))
    if len(inputs) == 3:
        upstream = "NOT" if n == 34 else parts[0].op
        note = f"{upstream} sends {first}. {parts[-1].op} combines it with C = {inputs[2]}."
    else:
        note = (
            "The warning signal also feeds the green light’s inverter."
            if n == 29
            else "The first flip drives L. The second flip restores A at L1."
        )
    center(c, note, (848, 528), 15, FOAM)


def boot_camp_demo(c, demo, phase):
    """Follow separate power and signal paths to the real Nano header."""
    a = demo.bits["A"]
    output = demo.result["L"]
    button = pg.Rect(593, 389, 116, 40)
    label = f"A     {a}"
    feed_label = "5 V feeds PWR" if "PWR" in demo.level.pins else "Button signal"
    center(c, feed_label, (651, 367), 15, FOAM)
    if demo.powered:
        c.button(button, label, partial(demo.toggle, "A"), MINT if a else TILE, INK if a else WHITE)
        if demo.next_input:
            pg.draw.rect(c.screen, MINT, button.inflate(8, 8), 2)
        c.box(NANO_SUPPLY, SEA, EDGE)
        center(c, "Nano supply on", NANO_SUPPLY.center, 16, MINT)
    else:
        c.box(button, TILE, EDGE)
        center(c, label, button.center, 16, MUTED)
        c.button(NANO_SUPPLY, "Connect Nano power", demo.connect_nano, GOLD, INK)
    center(c, "Pressed · 5 V" if a else "Released · 0 V", (651, 444), 15, bit_color(a))

    board = pg.Rect(768, 375, 164, 65)
    data_in, data_out = (nano_pad(board, pin) for pin in ("I", "E"))
    outgoing = (data_out, (data_out[0], 334), (975, 334), (975, 409), (994, 409))
    incoming = ((709, 409), (736, 409), (736, 351), (data_in[0], 351), data_in)
    if output is None:
        for path in (outgoing, incoming):
            pg.draw.lines(c.screen, EDGE, False, path, 2)
    else:
        signal_path(c, phase, output, 0.44, 0.92, *outgoing)
        signal_path(c, phase, a, 0, 0.40, *incoming)
    center(c, "D2 (I)", (810, 338), 14, bit_color(a) if demo.powered else MUTED)
    center(c, "D4 (E)", (941, 321), 14, bit_color(output) if demo.powered else MUTED)

    c.screen.blit(nano_image(board.size, demo.powered), board)
    for pin, row, color in (("V", 472, "#ff8375"), ("G", 494, "#83beff")):
        pad = nano_pad(board, pin)
        lead = ((NANO_SUPPLY.right, row), (pad[0], row), pad)
        ink = color if demo.powered else EDGE
        pg.draw.lines(c.screen, ink, False, lead, 2)
        pg.draw.circle(c.screen, ink, pad, 4)
        center(c, f"{NANO_NAMES[pin]} ({pin})", (805, row - 7), 13, color if demo.powered else FOAM)

    lamp(c, 1019, 409, output, phase >= 0.92)
    center(c, "E inactive" if output is None else f"E = {output}", (1082, 409), 15, FOAM)
    if output is None:
        note = "The program starts when both Nano supply leads are connected."
    else:
        note = f"Nano stays on. D2 reads {a * 5} V relative to GND, and D4 copies {output}."
    center(c, note, (848, 523), 15, FOAM)


def micro_demo(c, demo, phase):
    """A copy or mask program followed by an optional external gate."""
    lead = partial(signal_path, c, phase)
    a, b = demo.bits["A"], demo.bits.get("B", 0)
    mask, extra_input = "B" in demo.bits, "C" in demo.bits
    gate = next((m.op for m in demo.level.modules if m.op in OPERATIONS), None)
    enabled = a & (1 - b)
    light = demo.result["L"]
    if demo.level.programmable:
        enabled = light
    mid = 383 if extra_input else 409
    x, width = (746, 152) if gate else (756, 176)
    right, center_x = x + width, x + width // 2
    c.box((x, mid - 56, width, 112), SEA, FOAM)
    center(c, "Arduino Nano", (center_x, mid - 43), 15)
    art = nano_image((width - 10, round((width - 10) * 0.4)), True)
    c.screen.blit(art, art.get_rect(center=(center_x, mid)))
    center(c, "5V   ·   GND", (center_x, mid + 44), 14, FOAM)
    for j, name in enumerate(("I", "J") if mask else ("I",)):
        y = mid + (2 * j - 1) * 26 if mask else mid
        bit = (a, b)[j]
        lead(bit, 0, 0.25, (709, y), (x, y))
        center(c, NANO_NAMES[name], (x - 17, y - 12), 13, bit_color(bit))
    center(c, NANO_NAMES["E"], (right - 15, mid + 44), 13, bit_color(enabled))
    if demo.level.programmable:
        lead(light, 0.4, 0.89, (right, mid), (988, mid))
        sign = next(m for m in demo.level.modules if m.led)
        draw_live_part(c, sign, (1013, mid), (light,))
        center(c, f"E = {light}", (1058, 445), 16, bit_color(light))
        for i, program in enumerate(MCU_PROGRAMS):
            c.button(
                (714 + 128 * i, 493, 121, 32), program, partial(demo.set_program, program),
                MINT if program == demo.program else TILE,
                INK if program == demo.program else WHITE,
            )
        return
    if gate:
        lead(enabled, 0.3, 0.55, (right, mid), (915, mid))
        center(c, enabled, (907, mid - 13), 14, bit_color(enabled))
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
        note = f"Nano gives E = {enabled}.    {operation} gives L = {light}."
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
    center(c, "0", (733, 531), 15, MUTED)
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
    center(c, "0   Low", (1044, 557), 15, MUTED)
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
        center(c, "Nano", (767, 375), 13)
        c.screen.blit(nano_image((60, 24), True), (737, 385))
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
        pg.draw.circle(c.screen, YELLOW if q else LOW_TRACE, (branch, 409), 5)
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
        c.box((742, 357, 87, 104), SEA, FOAM)
        if demo.index == 45:
            center(c, action, (785, 379), 15)
            center(c, f"Carry  {carry}", (785, 420), 15, FOAM)
        else:
            center(c, "Nano", (785, 373), 14)
            c.screen.blit(nano_image((78, 31), True), (746, 385))
            center(c, f"E = {int(enabled)}", (785, 429), 14, bit_color(enabled))
            center(c, action, (785, 448), 14, FOAM)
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
            pg.draw.circle(c.screen, YELLOW if q else LOW_TRACE, (1019, y), 5)
        lamp(c, 1054, y, q, 0.56 <= phase <= 0.69)
        center(c, "L" + k, (1099, y), 15, bit_color(q))
