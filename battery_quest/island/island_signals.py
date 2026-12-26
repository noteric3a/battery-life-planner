"""Animated signal paths for the isolated practice circuits in the island guide."""

from functools import partial
from math import cos, pi, sin

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, MUTED, TILE, WHITE
from battery_quest.common.logic import OPERATIONS
from battery_quest.island.aurora import flight_icon
from battery_quest.island.aurora_levels import ORBIT
from battery_quest.island.fixtures import FLASH_ART, capture_frame, voter, watch_icon
from battery_quest.island.gate_display import TRACE, gate_frame, inverter_frame, moving_bit
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_circuit import MCU_PROGRAMS, PROGRAM_RULES
from battery_quest.island.island_levels import BOOT_CAMP
from battery_quest.island.island_monitor import draw_conditions, input_strip
from battery_quest.island.island_nano import NANO_NAMES
from battery_quest.island.island_parts import draw_button_lock, draw_live_part, nano_image, nano_pad, pixel_part, switches
from battery_quest.island.island_route import AURORA, COVE, DUAL_LAMPS, INVERTER_PAIRS
from battery_quest.island.island_trials import dock_result, harbor_conditions
from battery_quest.island.island_pulse import (
    CLOCK_CAPTURE,
    LOW_TRACE,
    YELLOW,
    clock_wave,
    pulse,
    resistor_body,
)

NOT_POWER = pg.Rect(823, 332, 143, 35)
NOT_INPUT = pg.Rect(581, 406, 94, 50)
RELAY_ENABLE = pg.Rect(837, 463, 201, 37)
PAIR_ENABLE = pg.Rect(808, 473, 194, 36)
STORM_ENABLE = pg.Rect(823, 494, 176, 36)
BEACON_ENABLE = pg.Rect(859, 494, 149, 36)
CHANNEL_ENABLE = STORM_ENABLE.move(0, 7)
ROUTE_ENABLE = pg.Rect(804, 504, 149, 35)
ENABLE_CONTROLS = {
    7: NOT_POWER, 31: RELAY_ENABLE, 12: STORM_ENABLE, 35: BEACON_ENABLE, 36: CHANNEL_ENABLE,
    14: ROUTE_ENABLE,
    **dict.fromkeys(INVERTER_PAIRS, PAIR_ENABLE),
}
SIGNAL_BUTTON = pg.Rect(627, 385, 48, 48)
SIGNAL_LATCH = pg.Rect(577, 465, 148, 38)
SIGNAL_LEAD = pg.Rect(751, 465, 194, 38)
MOORING_JUMPER = pg.Rect(735, 495, 226, 37)


NANO_SUPPLY = pg.Rect(590, 466, 178, 35)
PROGRAM_BUTTONS = tuple(pg.Rect(714 + 128 * i, 493, 121, 32) for i in range(len(MCU_PROGRAMS)))


def signal_lamp(c, demo, x, y, on, flash, pin="L", *, dim=False, frame=0, paths=None):
    """Show the actual lamp from this level beside its logic output."""
    m = next(part for part in demo.level.modules if part.led and part.pins[0] == pin)
    if flash and on and not c.reduced_motion:
        pg.draw.circle(c.screen, YELLOW, (x, y), 28, 2)
    state = (on, frame, demo.bits["C"] if m.fixture == "signpost" else paths)
    image = pixel_part(m, state, 2)
    if dim:
        image = image.copy()
        image.fill("#beae91", special_flags=pg.BLEND_RGB_MULT)
    c.screen.blit(image, image.get_rect(center=(x, y)))


def route_demo(c, demo, phase, age):
    """C drives one AND directly and the other through the enabled four-pin NOT."""
    a, b, select = (demo.bits[pin] for pin in "ABC")
    inv = 1 - select if demo.powered else None
    p = a & inv if inv is not None else None
    t, output = select & b, demo.result["L"]
    gates = {m.pins[-1]: m for m in demo.level.modules if m.op}
    send = partial(lesson_trace, c, phase)
    send(a, 0, .36, (709, 357), (727, 357), (727, 385), (858, 385), (858, 375))
    send(b, 0, .36, (709, 409), (908, 409), (908, 438))
    send(select, 0, .05, (709, 461), (720, 461))
    send(select, .05, .36, (720, 461), (720, 423), (858, 423), (858, 438))
    send(select, .05, .1, (720, 461), (729, 461))
    pg.draw.circle(c.screen, TRACE[select], (720, 461), 4)
    pg.draw.line(c.screen, DEEP, (842, 452), (842, 396), 9)
    send(inv, .23, .36, (836, 461), (842, 461), (842, 396), (908, 396), (908, 375))
    send(p, .58, .74, (958, 375), (958, 386), (979, 386), (979, 449), (1003, 449), (1003, 435))
    send(t, .58, .74, (958, 438), (958, 426), (969, 426), (969, 462), (1053, 462), (1053, 435))
    send(output, .9, .99, (1103, 435), (1103, 498), (1083, 498))
    practice_inverter(c, demo, ROUTE_ENABLE, 729, 447, (select, inv), (phase - .1) / .13, state_x=992)
    stage = (phase - .36) / .22
    practice_chip(c, gates["P"], 846, 333, (a, inv, p), stage)
    practice_chip(c, gates["T"], 846, 438, (select, b, t), stage, pins_above=True)
    practice_chip(c, gates["O"], 991, 393, (p, t, output), (phase - .74) / .16)
    center(c, "Select", (650, 501), 15, FOAM)
    center(c, "N = NOT C", (782, 434), 14, WHITE)
    center(c, "P = A AND N", (908, 320), 15, MINT if not select else WHITE)
    center(c, "T = C AND B", (908, 490), 15, MINT if select else WHITE)
    center(c, "O = P OR T", (1053, 377), 15, WHITE)
    choice = "B" if select else "A"
    center(c, f"C picks {choice}", (1053, 338), 15, MINT, True)
    signal_lamp(c, demo, 1056, 498, output == 1, False, dim=output is None,
                frame=capture_frame(age) if output else 0)
    center(c, f"L = {output if output is not None else '?'}", (1056, 528), 16, TRACE[output])


def practice_button(buttons, pin):
    """Share the lesson's live hit areas with its keyboard shortcuts and highlights."""
    if pin == "Tick":
        return pg.Rect(593, 497, 116, 42)
    row = 409 + (2 * buttons.index(pin) - len(buttons) + 1) * 26
    return pg.Rect(593, row - 20, 116, 40)


def prompt_ring(c, demo, rect, visible, color=MINT):
    """Split a brief glint toward the corners of the suggested control."""
    cue = c.menu.motion(c, (demo, "prompt", rect.topleft), int(visible), .6)
    if not visible:
        return
    rim = rect.inflate(6, 6)
    pg.draw.rect(c.screen, color, rim, 2)
    if c.reduced_motion or cue.origin == cue.target:
        return
    age = (c.animation_time - cue.start) / cue.duration
    if 0 <= age < 1:
        run = round((rim.w // 2 - 10) * age)
        for x in (rim.centerx - run - 9, rim.centerx + run):
            for y in (rim.top, rim.bottom - 2):
                c.box((x, y - 1, 9, 4), WHITE)


def digital_demo(c, demo, n, phase, *, age=None):
    """Present input toggles and the interactive signal diagram for a digital lesson."""
    if n == 26:
        first_signal_demo(c, demo, phase, age)
        return
    if n == 7:
        inverter_demo(c, demo, phase, age)
        return
    buttons = demo.buttons
    for j, pin in enumerate(buttons):
        value = demo.bits[pin]
        if n == BOOT_CAMP and not demo.powered:
            rect = practice_button(buttons, pin)
            c.box(rect, TILE, EDGE)
            center(c, "A = 0", rect.center, 16, MUTED)
            continue
        c.button(
            practice_button(buttons, pin),
            f"{pin} = {value}   [{j + 1}]",
            partial(demo.toggle, pin),
            MINT if value else TILE,
            INK if value else WHITE,
            picture="high" if value else "low",
        )
    if "Q0" in demo.bits:
        memory_demo(c, demo, phase, age)
    elif n in COVE:
        nano_demo(c, demo, phase, age)
    elif n == 31:
        relay_demo(c, demo, phase, age)
    elif n in INVERTER_PAIRS:
        inverter_pair(c, demo, n, phase, age)
    elif n in (9, 10, 27, 28, 30, 34):
        three_inputs(c, demo, n, phase, age)
    elif n == 29:
        mooring_demo(c, demo, phase, age)
    elif n == 12:
        storm_demo(c, demo, phase, age)
    elif n in DUAL_LAMPS:
        dual_demo(c, demo, n, phase, age)
    elif n == 14:
        route_demo(c, demo, phase, age)
    elif n == 37:
        vote_demo(c, demo, phase, age)
    else:
        gate_demo(c, demo, phase, age)
    action = demo.next_input
    for pin in buttons + (["Tick"] if "Q0" in demo.bits else []):
        prompt_ring(c, demo, practice_button(buttons, pin), bool(action and action[0] == pin))


def signal_button(c, demo):
    """Show the practice button, its lock, and the keys used to operate it."""
    pressed = demo.bits["A"]
    module = demo.level.modules[0]
    travel = round(2 * c.menu.motion(c, (demo, "cap"), pressed, .22).value(c.animation_time))
    if travel == 2 * pressed:
        art = pixel_part(module, (pressed,), 3)
    else:
        face = pg.Surface((54, 18), pg.SRCALPHA)
        switches(face, (pressed,), travel=(travel,))
        art = pg.transform.scale_by(face, 3)
    shift = pg.key.get_mods() & pg.KMOD_SHIFT
    c.box((593, 382, 116, 54), SEA, GOLD if shift else MINT if demo.next_input and not demo.signal_tip else EDGE)
    c.screen.blit(art, art.get_rect(center=SIGNAL_BUTTON.center))
    center(c, "A", (610, 409), 18)
    center(c, pressed, (693, 409), 18, bit_color(pressed))
    if pressed:
        draw_button_lock(c.screen, SIGNAL_BUTTON)
    center(c, "Held" if pressed else "Released", (651, 449), 15, GOLD if pressed else FOAM)
    c.button(SIGNAL_LATCH, "Release A  [1]" if pressed else "Hold A  [1]", partial(demo.toggle, "A"),
             MINT if pressed else TILE, INK if pressed else WHITE, picture="high" if pressed else "low")
    prompt_ring(c, demo, SIGNAL_LATCH, demo.signal_tip, GOLD)
    c.targets.append((SIGNAL_BUTTON, demo.shift_click_button))


def jumper_clip(c, demo, x, y, width):
    """Lift the actual jumper away from the break. The circuit updates on the press."""
    travel = c.menu.motion(c, (demo, "lead"), int(demo.alternate), .29).value(c.animation_time)
    if not demo.alternate and travel == 0:
        return
    top = y - 15 - round(17 * travel)
    for pin in (x, x + width):
        c.box((pin - 2, top + 3, 5, 10), FOAM)
        c.box((pin - 3, top, 7, 8), "#b96246")
        c.box((pin - 3, top, 5, 4), GOLD)
    c.box((x, top, width, 5), GOLD)
    c.box((x + 3, top, width - 6, 2), "#fff4ba")


def first_signal_demo(c, demo, phase, age=None):
    """Trace the voltage from a held button and compare it with a floating lead."""
    signal_button(c, demo)
    y = 409
    led_x, resistor_x = 829, 960
    a = demo.bits["A"]
    floating = demo.alternate
    on = demo.result["L"] == 1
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
    jumper_clip(c, demo, 729, y, 24)

    resistor = next(m for m in demo.level.modules if m.ohms)
    image = pixel_part(resistor, scale=2)
    c.screen.blit(image, image.get_rect(center=(resistor_x, y)))
    center(c, resistor.label, (resistor_x, y - 38), 16, WHITE)
    signal_lamp(c, demo, led_x, y, on, 0.45 < phase < 0.58, frame=capture_frame(age) if on else 0)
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
        "Reconnect lead  [J]" if floating else "Disconnect lead  [J]",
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


def inverter_demo(c, demo, phase, age=None):
    """Practice the same four contacts as the mounted gate, independently of the player's wiring."""
    a = demo.bits["A"]
    enabled = demo.powered
    output = demo.result["L"]
    high = output == 1
    center(c, "Power  N+", (743, 349), 16, WHITE)
    pg.draw.line(c.screen, "#ff9589", (772, 364), (772, 383), 4)
    c.button(
        NOT_POWER,
        "Disable N−  [E]" if enabled else "Enable N−  [E]",
        demo.toggle_power,
        TILE if enabled else MINT,
        WHITE if enabled else INK,
    )
    if enabled:
        pg.draw.line(c.screen, TRACE[0], (872, NOT_POWER.bottom), (872, 383), 4)
    c.button(NOT_INPUT, f"A = {a}  [1]", partial(demo.toggle, "A"), MINT if a else TILE, INK if a else WHITE)
    prompt_ring(c, demo, NOT_INPUT, bool(demo.next_input))
    center(c, "Input N1", (628, 388), 16, WHITE)
    pg.draw.line(c.screen, YELLOW if a else LOW_TRACE, (675, 431), (690, 431), 3)
    image = inverter_frame(107, True, (16, 66, 41, 91), (a, output), (True, enabled),
                           None if c.reduced_motion else phase)
    c.screen.blit(pg.transform.scale_by(image, 2), (690, 377))
    center(c, "Enabled" if enabled else "Disabled", (797, 481), 16, MINT if enabled else FOAM)
    color = YELLOW if high else LOW_TRACE if enabled else EDGE
    pg.draw.lines(c.screen, color, False, ((904, 431), (1092, 431), (1092, 462)), 3)
    pg.draw.circle(c.screen, "#2973b3", (1092, 473), 12)
    center(c, "−", (1092, 473), 17, WHITE)
    center(c, "Output N", (957, 396), 15, WHITE)
    center(c, "LED L", (1048, 396), 15, WHITE)

    resistor = next(m for m in demo.level.modules if m.ohms)
    led = next(m for m in demo.level.modules if m.led)
    resistor_at, led_at = (965, 431), (1048, 431)
    draw_live_part(c, resistor, resistor_at)
    draw_live_part(c, led, led_at, (high, capture_frame(age) if high else 0))
    if high and phase > .55 and not c.reduced_motion:
        path = ((904, 431), *resistor_body(*resistor_at), led_at)
        pulse(c.screen, path, (phase - .55) / .45, resistors=((1, 2),))
    note = "Enable connects N− to blue −. Until then, OUT has no signal."
    if enabled:
        note = f"Input {a} flips to output {output}. The lamp is {'on' if high else 'off'}."
        gate_rows(c, demo)
    center(c, note, (848, 518), 16, FOAM)


def lesson_trace(c, phase, value, start, end, *path):
    """Carry hollow zeroes and solid ones between real chip faces."""
    pg.draw.lines(c.screen, TRACE[value] if value is not None else EDGE, False, path, 3)
    if not c.reduced_motion and value is not None and start <= phase <= end:
        moving_bit(c.screen, path, value, (phase - start) / (end - start), size=5)


def practice_chip(c, part, x, y, values, phase, *, pins_above=False):
    """Show the same pins and supply contacts as the two breadboard banks."""
    rect = pg.Rect(x, y, 124, 42)
    row = y - 1 if pins_above else rect.bottom
    contacts = [(x + col, row) for col in (12, 62, 112, 37, 87)]
    image = gate_frame(part, rect, contacts, values, (True, True), None if c.reduced_motion else phase)
    c.screen.blit(image, rect)


def practice_inverter(c, demo, control, x, y, values, phase, *, state_x=1061):
    """The red P+ lead stays live. E only lifts or restores the blue wire to EN."""
    enabled = demo.powered
    face = inverter_frame(107, False, (16, 66, 41, 91), values, (True, enabled),
                          None if c.reduced_motion else phase)
    c.screen.blit(face, (x, y))
    pg.draw.line(c.screen, "#ff9589", (x + 41, y + 42), (x + 41, y + 53), 4)
    center(c, "+5 V", (x + 41, y + 64), 14, WHITE)
    if enabled:
        pg.draw.line(c.screen, TRACE[0], (x + 91, y + 42), (x + 91, control.top), 4)
    label = "Disable N−   [E]" if enabled else "Enable N−   [E]"
    c.button(control, label, demo.toggle_power, TILE if enabled else MINT, WHITE if enabled else INK)
    center(c, "Enabled" if enabled else "EN open", (state_x, control.centery), 15, MINT if enabled else GOLD)


def dual_demo(c, demo, n, phase, age):
    """Trace both lamp paths. A dot is a junction and a gap is a crossing."""
    a, b = demo.bits["A"], demo.bits.get("B")
    high, low = demo.result["L1"], demo.result["L0"]
    send = partial(lesson_trace, c, phase)

    def output(pin, bit, x, y, caption, ty):
        signal_lamp(c, demo, x, y, bit == 1, phase >= .97, pin, dim=bit is None,
                    frame=capture_frame(age) if bit else 0)
        state = "?" if bit is None else bit
        center(c, f"{caption}  {pin} = {state}", (x, ty), 15, TRACE[bit])

    if n == 35:
        send(a, 0, .12, (709, 409), (748, 409))
        send(a, .12, .85, (748, 409), (748, 364), (1002, 364))
        send(a, .12, .35, (748, 409), (748, 449), (792, 449))
        send(low, .65, .93, (899, 449), (1002, 449))
        pg.draw.circle(c.screen, TRACE[a], (748, 409), 5)
        center(c, "A goes straight to L1", (861, 343), 16, WHITE)
        center(c, "N = NOT A", (845, 415), 16, WHITE)
        center(c, "One input", (650, 368), 15, FOAM)
        center(c, "Two paths", (650, 450), 15, FOAM)
        practice_inverter(c, demo, BEACON_ENABLE, 792, 435, (a, low), (phase - .35) / .3)
        output("L1", high, 1029, 364, "Green", 330)
        output("L0", low, 1029, 449, "Red", 415)
        return

    # Both inputs split at Cargo count. At Split channel B reaches only one AND directly.
    cargo = n == 13
    gates = {m.pins[-1]: m for m in demo.level.modules if m.op}
    left = 837 if cargo else 881
    first, second, end = left + 12, left + 62, left + 112
    send(b, 0, .12, (709, 435), (736, 435))
    if cargo:
        send(b, .12, .36, (736, 435), (736, 409), (second, 409))
        send(b, .36, .5, (second, 409), (second, 375))
        send(b, .36, .5, (second, 409), (second, 437))
        pg.draw.circle(c.screen, TRACE[b], (second, 409), 5)
        top, bottom, other = "P", "X", b
        upper, lower = "P = A AND B", "X = A XOR B"
    else:
        other = 1 - b if demo.powered else None
        send(b, .12, .5, (736, 435), (736, 400), (second, 400), (second, 375))
        send(b, .12, .18, (736, 435), (736, 451), (753, 451))
        send(other, .38, .5, (860, 451), (869, 451), (869, 418), (second, 418), (second, 437))
        pg.draw.circle(c.screen, TRACE[b], (736, 435), 5)
        practice_inverter(c, demo, CHANNEL_ENABLE, 753, 437, (b, other), (phase - .18) / .2)
        center(c, "N = NOT B", (806, 418), 15, WHITE)
        center(c, "Call" if a else "No call", (650, 343), 15, TRACE[a])
        center(c, f"B picks L{b}", (650, 477), 15, FOAM)
        top, bottom = "T", "P"
        upper, lower = "T = A AND B", "P = A AND N"

    send(a, 0, .34, (709, 383), (first, 383))
    pg.draw.line(c.screen, DEEP, (first, 383), (first, 437), 11)
    send(a, .34, .5, (first, 383), (first, 375))
    send(a, .34, .5, (first, 383), (first, 437))
    pg.draw.circle(c.screen, TRACE[a], (first, 383), 5)
    send(high, .78, .97, (end, 375), (end, 386), (1017, 386), (1017, 375), (1029, 375))
    send(low, .78, .97, (end, 437), (end, 426), (1017, 426), (1017, 437), (1029, 437))
    practice_chip(c, gates[top], left, 333, (a, b, high), (phase - .5) / .28)
    practice_chip(c, gates[bottom], left, 437, (a, other, low), (phase - .5) / .28, pins_above=True)
    center(c, upper, (left + 62, 320), 15, WHITE)
    center(c, lower, (left + 62, 487), 15, WHITE)
    output("L1", high, 1056, 375, "Twos" if cargo else "Dock", 338)
    output("L0", low, 1056, 437, "Ones" if cargo else "Dock", 474)


def storm_demo(c, demo, phase, age):
    """Trace independent request and weather paths up to the same AND gate."""
    a, b, storm = (demo.bits[p] for p in "ABC")
    request, safe = a | b, 1 - storm if demo.powered else None
    output = demo.result["L"]
    either, both = (m for m in demo.level.modules if m.op and not m.enable)
    send = partial(lesson_trace, c, phase)
    send(a, 0, .15, (709, 357), (733, 357), (733, 393), (765, 393), (765, 384))
    send(b, 0, .15, (709, 409), (815, 409), (815, 384))
    send(storm, 0, .15, (709, 461), (753, 461))
    send(request, .41, .58, (865, 384), (865, 397), (911, 397), (911, 384))
    send(safe, .41, .58, (860, 461), (961, 461), (961, 384))
    send(output, .84, .99, (1011, 384), (1011, 414), (1051, 414))
    practice_chip(c, either, 753, 342, (a, b, request), (phase - .15) / .26)
    practice_chip(c, both, 899, 342, (request, safe, output), (phase - .58) / .26)
    practice_inverter(c, demo, STORM_ENABLE, 753, 447, (storm, safe), (phase - .15) / .26)
    center(c, "O = A OR B", (815, 325), 15, WHITE)
    center(c, "P = O AND N", (961, 325), 15, WHITE)
    center(c, "N = NOT C", (806, 428), 15, WHITE)
    center(c, f"Call {request}", (889, 415), 15, TRACE[request])
    center(c, f"Safe {safe if safe is not None else '?'}", (914, 445), 15, TRACE[safe])
    weather, label = watch_icon(12, "C", storm)
    c.screen.blit(weather, weather.get_rect(center=(626, 511)))
    center(c, label, (679, 511), 15, GOLD if storm else FOAM)
    center(c, f"L = {output if output is not None else '?'}", (1078, 375), 17, TRACE[output])
    signal_lamp(c, demo, 1078, 414, output == 1, phase >= .99, dim=not demo.powered,
                frame=capture_frame(age) if output else 0)
    status = "Launch!" if output else "Docked" if output == 0 else "No signal"
    center(c, status, (1078, 455), 16, TRACE[output])


def inverter_pair(c, demo, n, phase, age):
    """Place NOT after the two reports for NAND and NOR, or on B alone at Tide lock."""
    a, b = demo.bits["A"], demo.bits["B"]
    enabled, output = demo.powered, demo.result["L"]
    other = next(m for m in demo.level.modules if m.op and not m.enable)
    send = partial(lesson_trace, c, phase)
    if n == 33:
        # The request bypasses NOT. B alone goes through the enable-controlled path.
        x, y, start = 743, 421, .10
        incoming, outgoing = b, 1 - b if enabled else None
        send(a, 0, .53, (709, 383), (870, 383), (870, 422), (899, 422), (899, 410))
        send(b, 0, .10, (709, 435), (743, 435))
        send(outgoing, .36, .53, (850, 435), (949, 435), (949, 410))
        send(output, .79, .98, (999, 410), (999, 435), (1080, 435), (1080, 408))
        practice_chip(c, other, 887, 368, (a, outgoing, output), (phase - .53) / .26)
        center(c, "P = A AND N", (949, 346), 16, WHITE)
        center(c, "N = NOT B", (796, 404), 16, WHITE)
        lamp_pos = 1080, 390
    else:
        x, y, start = 890, 392, .54
        incoming, outgoing = int(OPERATIONS[other.op]((a, b))), output
        send(a, 0, .14, (709, 383), (731, 383), (731, 415), (756, 415), (756, 398))
        send(b, 0, .14, (709, 435), (806, 435), (806, 398))
        send(incoming, .40, .54, (856, 398), (856, 406), (890, 406))
        send(output, .80, .97, (997, 406), (1053, 406))
        practice_chip(c, other, 744, 356, (a, b, incoming), (phase - .14) / .26)
        pin = other.pins[-1]
        center(c, f"{pin} = A {other.op} B", (806, 335), 16, WHITE)
        center(c, f"N = NOT {pin}", (944, 371), 16, WHITE)
        lamp_pos = 1080, 406

    practice_inverter(c, demo, PAIR_ENABLE, x, y, (incoming, outgoing), (phase - start) / .26)
    draw_conditions(c, n, demo.bits, 578, 466)
    lx, ly = lamp_pos
    center(c, f"L = {output if enabled else '?'}", (lx, ly - 41), 17, TRACE[output])
    signal_lamp(c, demo, lx, ly, output == 1, phase >= .97, dim=not enabled,
                frame=capture_frame(age) if output else 0)
    note = harbor_conditions(n, demo.bits) if enabled else "N has no signal. The question mark means floating."
    center(c, note, (848, 528), 16, WHITE if enabled else GOLD)


def three_inputs(c, demo, n, phase, age):
    """Follow the first gate's decision into the gate controlled by C."""
    a, b, third = (demo.bits[p] for p in "ABC")
    first, *inverter, second = (m for m in demo.level.modules if m.op)
    middle = int(OPERATIONS[first.op]([a, b]))
    result = demo.result["L"]
    send = partial(lesson_trace, c, phase)
    send(a, 0, .14, (709, 357), (735, 357), (735, 415), (756, 415), (756, 393))
    send(b, 0, .14, (709, 409), (722, 409), (722, 437), (806, 437), (806, 393))
    practice_chip(c, first, 744, 351, (a, b, middle), (phase - .14) / .26)
    center(c, f"{first.pins[-1]} = A {first.op} B", (806, 335), 16, WHITE)
    pin = first.pins[-1]
    if inverter:
        # Flag match inserts one enabled NOT between XOR and AND.
        send(middle, .40, .45, (856, 393), (856, 435), (876, 435))
        face = inverter_frame(107, True, (16, 66, 41, 91), (middle, 1 - middle), (True, True),
                              None if c.reduced_motion else (phase - .45) / .14)
        c.screen.blit(face, (876, 408))
        middle, pin = 1 - middle, inverter[0].pins[-1]
        send(middle, .59, .65, (983, 435), (994, 435), (994, 393))
        x, bottom, start = 982, 393, .65
    else:
        send(middle, .40, .54, (856, 393), (856, 435), (916, 435), (916, 424))
        x, bottom, start = 904, 424, .54
    send(third, 0, start, (709, 461), (x + 62, 461), (x + 62, bottom))
    practice_chip(c, second, x, bottom - 42, (middle, third, result), (phase - start) / .24)
    center(c, f"{second.pins[-1]} = {pin} {second.op} C", (x + 62, bottom - 58), 16, WHITE)
    if inverter:
        send(result, start + .24, .98, (1094, bottom), (1094, 476))
        signal_lamp(c, demo, 1094, 495, result, phase >= .98, frame=capture_frame(age) if result else 0)
        center(c, f"L = {result}", (1025, 495), 16, TRACE[result])
        center(c, f"X = {1 - middle}     N = {middle}     C = {third}", (808, 502), 16, WHITE)
        return
    send(result, start + .24, .98, (1016, bottom), (1016, 445), (1080, 445), (1080, 405))
    center(c, f"L = {result}", (1080, 352), 17, bit_color(result))
    signal_lamp(c, demo, 1080, 387, result, phase >= .98, frame=capture_frame(age) if result else 0)
    if n in (27, 28, 30):
        for j, switch in enumerate("ABC"):
            bit = demo.bits[switch]
            art, label = watch_icon(n, switch, bit)
            x = 745 + j * 125
            c.screen.blit(art, art.get_rect(center=(x, 490)))
            center(c, f"{switch}  {label}", (x + 59, 490), 16, TRACE[bit])
        center(c, dock_result(n, demo.bits), (848, 524), 16, MINT if result else FOAM)
        return
    input_strip(c, n, demo.bits, 591, 514)
    count = a + b + third
    if n == 9:
        tip = ("No calls. The boat waits.", "Just one call lights L.", "OR stays on for two.", "All three get help.")[count]
    else:
        tip = ("Zero is even. L is off.", "One is odd. L is on.", "OR would light L here.", "Three is odd. L is on.")[count]
    center(c, tip, (1001, 514), 16, MINT if result else FOAM)


def relay_demo(c, demo, phase, age):
    """Use the mounted four-pin cases. Only the second gate loses its enable lead."""
    a, outputs = demo.bits["A"], demo.result
    first, last = outputs["L"], outputs["L1"]
    still = c.reduced_motion

    send = partial(lesson_trace, c, phase)
    send(a, 0, .08, (709, 409), (735, 409))
    send(first, .34, .48, (842, 409), (886, 409))
    send(first, .4, .81, (864, 409), (864, 348), (1028, 348))
    pg.draw.circle(c.screen, TRACE[first], (864, 409), 5)
    send(last, .74, .88, (993, 409), (1028, 409))
    for x, pair, enabled, start, label in (
        (735, (a, first), True, .08, "N1  to  N"),
        (886, (first, last), demo.powered, .48, "F1  to  F"),
    ):
        face = inverter_frame(107, True, (16, 66, 41, 91), pair, (True, enabled),
                              None if still else (phase - start) / .26)
        c.screen.blit(face, (x, 382))
        center(c, label, (x + 53, 441), 15, MINT if enabled else MUTED)
    center(c, "First flip", (789, 349), 16, FOAM)
    for lamp in demo.level.modules:
        if not lamp.led:
            continue
        pin = lamp.pins[0]
        value = outputs[pin]
        y = 348 if pin == "L" else 409
        art = (True, capture_frame(age)) if value and not still else (value == 1,)
        draw_live_part(c, lamp, (1055, y), art)
        center(c, f"{pin} = {value if value is not None else '?'}", (1100, y + 18), 15, TRACE[value])
    label = "Disable F−   [E]" if demo.powered else "Enable F−   [E]"
    c.button(RELAY_ENABLE, label, demo.toggle_power, TILE if demo.powered else MINT, WHITE if demo.powered else INK)
    center(c, "Second gate", (764, 482), 16, FOAM)
    note = (f"A = {a}    ·    Boat L and F1 = {first}    ·    Dock L1 = {last}" if demo.powered
            else f"Boat L = {first}    ·    Dock L1 has no signal while F− is open.")
    center(c, note, (848, 524), 16, WHITE)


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


def gate_row_rect(count, index):
    """Horizontal input rows below the AND or the taller NOT."""
    left = 848 - (100 + count * 105) // 2
    return pg.Rect(left + 100 + 105 * index, 546 if count == 2 else 485, 97, 45)


def gate_rows(c, demo):
    """Offer each input pattern as a button with its own miniature output lamp."""
    def arrow(x, y):
        """Draw the input-to-lamp direction even when the UI font lacks an arrow."""
        pg.draw.line(c.screen, FOAM, (x - 6, y), (x + 3, y), 2)
        pg.draw.polygon(c.screen, FOAM, [(x + 2, y - 4), (x + 7, y), (x + 2, y + 4)])

    inputs = demo.buttons
    pattern = tuple(demo.bits[pin] for pin in inputs)
    count = len(demo.level.table)
    initial = gate_row_rect(count, 0)
    left, top = initial.x - 100, initial.y
    center(c, "Try a row", (left + 44, top + 9), 16, WHITE)
    center(c, "  ".join(inputs), (left + 26, top + 34), 15, FOAM)
    arrow(left + 50, top + 34)
    center(c, "L", (left + 69, top + 34), 15, FOAM)
    for i, result in enumerate(demo.level.table):
        values = tuple(map(int, format(i, f"0{len(inputs)}b")))
        selected = values == pattern
        rect = gate_row_rect(count, i)
        c.button(rect, "", partial(demo.set_inputs, values), "#205663" if selected else TILE)
        face = c.button_face(rect)
        if selected:
            marker = round(c.menu.slide(c, (demo, "gate row"), rect.centerx))
            c.box((marker - 17, rect.y - 4, 34, 4), MINT)
            c.box((marker - 9, rect.y - 6, 18, 2), WHITE)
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


def vote_demo(c, demo, phase, age):
    """Let the player try each majority without disclosing a four-gate solution."""
    count = sum(demo.bits.values())
    for j, pin in enumerate("ABC"):
        y = 357 + 52 * j
        bit = demo.bits[pin]
        lesson_trace(c, phase, bit, 0, .3, (709, y), (740, y))
        pad = pg.Rect(740, y - 25, 110, 50)
        c.targets.append((pad, partial(demo.toggle, pin)))
        if pad.collidepoint(c.pointer):
            c.box(pad, SEA, MINT)
        swing = c.menu.motion(c, (demo, "wing", pin), bit, .26)
        lift = swing.value(c.animation_time)
        bird = pg.transform.scale_by(voter(pin, lift >= .5, tip=13 - round(11 * lift)), 3)
        c.screen.blit(bird, bird.get_rect(center=(769, y)))
        center(c, "YES" if bit else "NO", (824, y), 15, TRACE[bit], True)
        lesson_trace(c, phase, bit, .33, .55, (850, y), (873, y))
    on = demo.result["L"]
    c.box((873, 337, 116, 145), SEA, GOLD if on else FOAM)
    center(c, "Yes votes", (931, 359), 16, WHITE)
    center(c, f"{count} of 3", (931, 398), 16, TRACE[on], True)
    center(c, ("Need 2", "Need 1", "Passed", "Passed")[count], (931, 454), 16, TRACE[on])
    lesson_trace(c, phase, on, .56, .95, (989, 409), (1032, 409))
    signal_lamp(c, demo, 1059, 409, on, phase >= .95, frame=capture_frame(age) if on else 0)
    center(c, f"L = {on}", (1059, 454), 17, TRACE[on])


def gate_demo(c, demo, phase, age=None):
    """Animate a single gate example from inputs through to the resulting output."""
    inputs = demo.buttons
    y = 409
    gate = next(m.op for m in demo.level.modules if m.op)
    on = demo.result["L"]
    input_x, output_x = single_gate(c, gate, y)
    for i, pin in enumerate(inputs):
        row = y + (2 * i - len(inputs) + 1) * 26
        signal_path(c, phase, demo.bits[pin], 0, .42, (709, row), (input_x, row))
    gate_rows(c, demo)
    signal_path(c, phase, on, .5, .9, (output_x, y), (959, y))
    signal_lamp(c, demo, 983, y, on, phase >= .9, frame=capture_frame(age) if on else 0)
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


def mooring_demo(c, demo, phase, age):
    """Disconnect just the branch feeding N1. The warning and enable stay live."""
    a, b = demo.bits["A"], demo.bits["B"]
    warning, green = demo.result["L"], demo.result["L1"]
    value = None if demo.alternate else warning
    send = partial(lesson_trace, c, phase)
    send(a, 0, .14, (709, 383), (730, 383), (730, 410), (755, 410), (755, 390))
    send(b, 0, .14, (709, 435), (805, 435), (805, 390))
    send(warning, .4, .5, (855, 390), (855, 418), (889, 418))
    send(warning, .5, .86, (889, 418), (889, 348), (1021, 348))
    if demo.alternate:
        for d in (-5, 5):
            pg.draw.line(c.screen, "#ff9075", (896, 418 + d), (906, 418 - d), 3)
    else:
        send(value, .50, .56, (889, 418), (911, 418))
    jumper_clip(c, demo, 890, 418, 19)
    pg.draw.circle(c.screen, TRACE[warning], (889, 418), 5)
    send(green, .83, .98, (1018, 418), (1037, 418))
    nand = next(m for m in demo.level.modules if m.op == "NAND")
    practice_chip(c, nand, 743, 348, (a, b, warning), (phase - .14) / .26)
    face = inverter_frame(107, True, (16, 66, 41, 91), (value, green), (True, True),
                          None if c.reduced_motion else (phase - .56) / .27)
    c.screen.blit(face, (911, 391))
    center(c, "P = A NAND B", (805, 332), 15, WHITE)
    center(c, f"P = {warning}", (854, 446), 16, TRACE[warning])
    center(c, f"N1 = {value if value is not None else '?'}", (960, 446), 16, TRACE[value])
    for pin, x, y, bit in (("L", 1050, 348, warning), ("L1", 1066, 418, green)):
        signal_lamp(c, demo, x, y, bit == 1, phase >= .98, pin, dim=bit is None,
                    frame=capture_frame(age) if bit else 0)
        center(c, f"{pin} = {bit if bit is not None else '?'}", (x + 31, y + 29), 15, TRACE[bit])
    label = "Connect P to N1   [J]" if demo.alternate else "Lift P to N1 wire   [J]"
    c.button(MOORING_JUMPER, label, demo.toggle, MINT if demo.alternate else TILE, INK if demo.alternate else WHITE)
    note = f"Red gets {warning} from P. N1 is floating." if demo.alternate else dock_result(29, demo.bits)
    center(c, note, (848, 476), 16, WHITE)


def nano_demo(c, demo, phase, age):
    """Carry the bits through the same top header and processor as the mounted Nano."""
    boot = demo.index == BOOT_CAMP
    program = demo.level.programmable
    gate = next((m for m in demo.level.modules if m.op in OPERATIONS), None)
    a, b = demo.bits["A"], demo.bits.get("B", 0)
    light = demo.result["L"]
    result = a & (1 - b) if gate else light
    bits = {"I": a, "E": result}
    if "B" in demo.bits:
        bits["J"] = b
    if not demo.powered:
        bits["I"] = None
    board = pg.Rect(746, 373, 195, 78)
    pads = {pin: nano_pad(board, pin) for pin in (*bits, "V", "G")}
    send = partial(lesson_trace, c, phase)

    # Read the real header from right to left. The jump at D4 separates
    # its outgoing trace from the two wires entering D2 and D3.
    for j, pin in enumerate(("I", "J")):
        if pin not in bits:
            continue
        y = practice_button(demo.buttons, "AB"[j]).centery
        row = 342 + j * 25
        x = 723 + 13 * j
        pad = pads[pin]
        send(bits[pin], 0, .22, (709, y), (x, y), (x, row), (pad[0], row), pad)
        bit = bits[pin] if bits[pin] is not None else "?"
        center(c, f"{NANO_NAMES[pin]} ({pin}) = {bit}", (791, row - 13), 14, TRACE[bits[pin]])
    x, y = pads["E"]
    pg.draw.line(c.screen, DEEP, (x, 324), (x, y), 10)
    if gate:
        outgoing = ((963, 324), (963, 442), (986, 442), (986, 428))
    else:
        outgoing = ((991, 324), (991, 409), (1029, 409))
    send(result, .53, .69 if gate else .96, (x, y), (x, 324), *outgoing)
    value = result if result is not None else "?"
    center(c, f"D4 (E) = {value}", (921, 342), 14, TRACE[result])

    c.screen.blit(nano_image(board.size, demo.powered), board)
    paths = {
        "I": (pads["I"], (pads["I"][0], 430), (848, 430), (829, 419)),
        "E": ((830, 406), (842, 395), (x, 395), (x, y)),
    }
    if "J" in bits:
        paths["J"] = (pads["J"], (pads["J"][0], 418), (848, 418), (834, 412))
    for pin, path in paths.items():
        pg.draw.lines(c.screen, DEEP, False, path, 5)
        first, last = (.4, .53) if pin == "E" else (.22, .37)
        send(bits[pin], first, last, *path)
        pg.draw.circle(c.screen, INK, pads[pin], 5)
        pg.draw.circle(c.screen, TRACE[bits[pin]], pads[pin], 3)

    if boot:
        center(c, "5 V feeds PWR" if demo.powered else "PWR needs +", (651, 367), 15, FOAM)
        if demo.powered:
            center(c, "Pressed · 5 V" if a else "Released · 0 V", (651, 444), 15, TRACE[a])
            c.box(NANO_SUPPLY, SEA, EDGE)
            center(c, "Nano supply on", NANO_SUPPLY.center, 16, MINT)
        else:
            c.button(NANO_SUPPLY, "Power   [Enter]", demo.connect_nano, GOLD, INK)
    for pin, row, color in (("V", 475, "#ff9589"), ("G", 498, "#84caff")):
        pad = pads[pin]
        ink = color if demo.powered else EDGE
        if boot:
            pg.draw.lines(c.screen, ink, False, ((NANO_SUPPLY.right, row), (pad[0], row), pad), 3)
            center(c, f"{NANO_NAMES[pin]} ({pin})", (812, row - 11), 14, color if demo.powered else FOAM)
        pg.draw.circle(c.screen, INK, pad, 5)
        pg.draw.circle(c.screen, ink, pad, 3)

    if gate:
        third = demo.bits["C"]
        send(third, 0, .69, (709, 461), (1036, 461), (1036, 428))
        send(light, .89, .99, (1086, 428), (1086, 442), (1117, 442), (1117, 361), (1083, 361))
        practice_chip(c, gate, 974, 386, (result, third, light), (phase - .69) / .20)
        center(c, f"E {gate.op} C", (1036, 481), 15, WHITE)
        center(c, "Crew ready" if gate.op == "AND" else "Rescue", (651, 501), 15, TRACE[third])
        center(c, "E = I AND NOT J", (846, 485), 16, WHITE)
        lamp_y = 361
        center(c, f"L = {light}", (998, lamp_y), 16, TRACE[light])
    else:
        lamp_y = 409
        center(c, "No signal" if light is None else f"L = {light}", (1056, 452), 16, TRACE[light])
    signal_lamp(c, demo, 1056, lamp_y, light == 1, False, dim=light is None,
                frame=capture_frame(age) if light else 0)

    if program:
        center(c, f"{demo.program}    ·    {PROGRAM_RULES[demo.program]}", (851, 473), 16, WHITE)
        center(c, "Cycle   [P]", (642, 509), 16, FOAM)
        for name, cell in zip(MCU_PROGRAMS, PROGRAM_BUTTONS, strict=True):
            c.button(cell, name, partial(demo.set_program, name), MINT if name == demo.program else TILE,
                     INK if name == demo.program else WHITE)
        return
    if boot:
        note = ("Power also connects the button’s PWR pin to red +." if light is None else
                f"Button A sends {5 * a} V to D2. The supply stays at 5 V.")
    elif gate:
        if gate.op == "AND":
            note = f"AND needs two high inputs. E = {result} and C = {third} give L = {light}."
        else:
            note = f"OR needs at least one high input. E = {result} and C = {third} give L = {light}."
    else:
        center(c, "E = I AND NOT J", (848, 476), 17, WHITE)
        note = f"I = {a}    ·    NOT J = {1 - b}    ·    {a} AND {1 - b} = {result}"
    center(c, note, (848, 523), 16, FOAM)


def orbit_preview(c, demo, tick_age):
    """Follow the four stored pairs clockwise, one step per actual practice Tick."""
    step = ORBIT.index(demo.stored)
    planet = pg.transform.scale_by(flight_icon("orbit", step), 2)
    c.screen.blit(planet, planet.get_rect(center=(646, 402)))
    places = ((605, 353), (687, 353), (687, 451), (605, 451))
    for j, (pair, pos) in enumerate(zip(ORBIT, places, strict=True)):
        x, y = pos
        dx, dy = ((1, 0), (0, 1), (-1, 0), (0, -1))[j]
        tip = places[(j + 1) % 4]
        a = x + 24 * dx, y + 18 * dy
        b = tip[0] - 24 * dx, tip[1] - 18 * dy
        ink = YELLOW if j == step else FOAM
        pg.draw.line(c.screen, ink, a, b, 2)
        for side in (-1, 1):
            end = b[0] - 6 * dx + side * 5 * dy, b[1] - 6 * dy + side * 5 * dx
            pg.draw.line(c.screen, ink, b, end, 2)
        if tick_age is not None and (j + 1) % 4 == step and tick_age < CLOCK_CAPTURE:
            pulse(c.screen, (a, b), tick_age / CLOCK_CAPTURE, YELLOW, radius=4)
        c.box((x - 21, y - 15, 42, 30), MINT if j == step else SEA, MINT if j == step else EDGE)
        center(c, pair, pos, 16, INK if j == step else WHITE, True)


def forecast(c, demo, capture, age):
    """Compare the actual current and next lamps without mutating the practice board."""
    bits = demo.bits.copy()
    lamps = {m.pins[0]: m for m in demo.level.modules if m.led}
    for j, title in enumerate(("NOW", "AFTER TICK")):
        x = 813 + 195 * j
        index = int("".join(str(v) for v in bits.values()), 2)
        result = dict(zip(demo.level.outputs, map(int, demo.level.table[index]), strict=True))
        c.box((x - 81, 328, 162, 146), SEA, MINT if capture and j == 0 else EDGE)
        center(c, title, (x, 347), 15, MINT if not j else SUN, True)
        state = "".join(str(v) for k, v in bits.items() if k.startswith("Q"))
        names = "Q1 Q0" if len(state) == 2 else "Q0"
        center(c, f"{names} = {state}", (x, 372), 16, WHITE)
        order = [p for p in result if p in lamps]
        for k, pin in enumerate(order):
            px = x + (2 * k + 1 - len(order)) * 39
            # Only the current lamp reacts. The prediction stays a still picture.
            frame = 0
            if not j and result[pin]:
                if lamps[pin].fixture in FLASH_ART:
                    frame = capture_frame(age)
                elif demo.clocked and demo.before_tick and demo.before_tick[-1 - int(pin[1:] or "0")] == "0":
                    frame = capture_frame(age)
            draw_live_part(c, lamps[pin], (px, 416), (result[pin], frame))
            label = f"{pin} = {result[pin]}" if len(order) > 1 else "L ON" if result[pin] else "L OFF"
            center(c, label, (px, 453), 15, YELLOW if result[pin] else FOAM)
        bits.update({"Q" + p[1:]: v for p, v in result.items() if p.startswith("D")})
    pg.draw.polygon(c.screen, SUN, ((901, 392), (919, 403), (901, 414)))


def forecast_memory(c, demo, tick_age):
    """Use the board's flip-flops to separate the next D values from the saved Q values."""
    result = demo.result
    cells = {m.pins[0]: m for m in demo.level.modules if m.label == "D flip-flop"}
    capture = tick_age is not None and 0 <= tick_age < CLOCK_CAPTURE
    progress = .56 + .44 * tick_age / CLOCK_CAPTURE if capture else None
    pending = ""
    for j, d in enumerate(sorted(cells, reverse=True)):
        cell = cells[d]
        q = cell.pins[1]
        pending += str(result[d])
        x = 999 + (2 * j + 1 - len(cells)) * 63
        rect = pg.Rect(x - 53, 504, 106, 42)
        contacts = ((x - 38, 503), (x + 38, 503))
        # Just after a Tick, feedback may already be presenting a different D.
        values = result[d], demo.bits[q]
        c.screen.blit(gate_frame(cell, rect, contacts, values, (), progress), rect)
        for offset, pin, value in zip((-34, 34), (d, q), values, strict=True):
            center(c, f"{pin}={value}", (x + offset, 491), 15, TRACE[value])
        if len(cells) == 1:
            center(c, "Next", (909, 524), 16, FOAM)
            center(c, "Saved", (1089, 524), 16, MINT)
    action = "keeps" if demo.stored == pending else "saves"
    center(c, f"Next Tick {action} {pending}", (999, 560), 16, FOAM)
    center(c, "1 High", (612, 557), 15, YELLOW)
    center(c, "0 Low", (678, 557), 15, MUTED)


def clock_lamp(c, demo, x, y, tick_age, pin="L"):
    """Only the lamp whose bit rose should react, even when both bits are now high."""
    bit = pin[1:] or "0"
    on = demo.bits["Q" + bit]
    frame = 0
    if on and demo.before_tick and demo.before_tick[-1 - int(bit)] == "0" and not c.reduced_motion:
        frame = capture_frame(tick_age)
    signal_lamp(c, demo, x, y, on, False, pin, frame=frame)


def memory_demo(c, demo, phase, age):
    """The next bit can change freely. The stored bit alone drives the lamp."""
    tick_age = age if demo.clocked else None
    c.button(practice_button(demo.buttons, "Tick"), "Tick  [T]", demo.tick, GOLD, INK, picture="scope")
    capture = tick_age is not None and 0 <= tick_age < CLOCK_CAPTURE
    if demo.index == 44:
        counter_demo(c, demo, phase, capture, tick_age)
        echo_transfer(c, demo, tick_age)
        return

    clock_wave(c.screen, (750, 506, 106, 24), tick_age)
    center(c, "1", (733, 505), 15, YELLOW)
    center(c, "0", (733, 531), 15, MUTED)
    center(c, "Clock  ·  rising edge", (793, 555), 15, MINT)
    if demo.index in AURORA:
        if demo.index == 49:
            orbit_preview(c, demo, tick_age)
        elif demo.index == 50:
            scene = "storm" if demo.bits["B"] else "launch" if demo.bits["A"] else "idle"
            icon = flight_icon(scene, ORBIT.index(demo.stored))
            c.screen.blit(icon, (588, 329))
            action = "Advance" if scene == "launch" else "Hold 00" if demo.stored == "00" else "Reset"
            center(c, action, (669, 341), 16, MINT if scene == "launch" else GOLD)
        forecast(c, demo, capture, age)
        forecast_memory(c, demo, tick_age)
        return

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
        counter_demo(c, demo, phase, capture, tick_age)
        return
    single_register(c, demo, phase, tick_age)


def echo_transfer(c, demo, tick_age):
    """Follow the earlier Q0 across the clock edge, separate from the new D1."""
    sampled = demo.clocked
    q0 = int(demo.before_tick[-1]) if sampled else demo.bits["Q0"]
    q1 = demo.bits["Q1"]
    d1 = demo.result["D1"]
    c.box((746, 500, 384, 73), SEA, EDGE)
    for x, label, bit in (
        (811, "Q0 before" if sampled else "Q0 now", q0),
        (1065, "Q1 saved" if sampled else "Q1 holds", q1),
    ):
        c.box((x - 55, 505, 110, 48), DEEP, TRACE[bit])
        center(c, label, (x, 516), 17, WHITE)
        center(c, bit, (x, 539), 20, TRACE[bit], True)

    center(c, "Rising edge" if sampled else "Waiting for Tick", (938, 515), 16, MINT if sampled else FOAM)
    clock_wave(c.screen, (902, 527, 72, 12), tick_age)
    trace = ((867, 545), (1009, 545))
    if sampled:
        pg.draw.line(c.screen, TRACE[q0], *trace, 3)
        pg.draw.polygon(c.screen, TRACE[q0], ((1009, 545), (1002, 540), (1002, 550)))
        if tick_age is not None and .10 <= tick_age < CLOCK_CAPTURE:
            moving_bit(c.screen, trace, q0, (tick_age - .10) / (CLOCK_CAPTURE - .10), size=5)
        message = f"D1 now = {d1} for the next Tick."
    else:
        pg.draw.line(c.screen, LOW_TRACE, trace[0], (996, 545), 3)
        pg.draw.line(c.screen, LOW_TRACE, (998, 541), (998, 549), 2)
        message = f"D1 ready = {d1}. Q1 waits for Tick."
    center(c, message, (938, 563), 16, FOAM)


def single_register(c, demo, phase, tick_age):
    """Keep D outside the storage cell until Tick. Only the captured Q reaches the lamp."""
    send = partial(lesson_trace, c, phase)
    q, d = demo.bits["Q0"], demo.result["D0"]
    module = next(m for m in demo.level.modules if m.label == "D flip-flop")
    gate = next((m for m in demo.level.modules if m.op in OPERATIONS), None)
    pause = demo.index == 42
    mid = 992 if pause else 938
    first, last = mid - 38, mid + 38
    branch = mid + 65
    lamp = 1096 if pause else 1069
    # Q drives both the lamp and the feedback path, including between ticks.
    send(q, 0, .31, (last, 386), (last, 366), (branch, 366), (branch, 409), (lamp - 25, 409))
    feedback = demo.index in (19, 41, 42)
    if feedback:
        x = {19: 806, 41: 760, 42: 874}[demo.index]
        send(q, 0, .39, (branch, 366), (branch, 321), (x, 321), (x, 386))
        pg.draw.circle(c.screen, TRACE[q], (branch, 366), 5)
        center(c, "Q0 feeds back", (x - 76, 336), 15, TRACE[q])
        pg.draw.polygon(c.screen, TRACE[q], ((x + 8, 321), (x + 16, 315), (x + 16, 327)))

    if not gate:
        send(d, 0, .82, (709, 409), (805, 409), (805, 366), (first, 366), (first, 386))
        center(c, "A feeds D0", (794, 443), 16, TRACE[d])
    elif gate.enable:
        if demo.buttons:
            source = demo.bits["A"]
            send(source, 0, .39, (709, 409), (725, 409), (725, 366), (760, 366), (760, 386))
        else:
            source = q
            center(c, "Clock only", (651, 409), 16, FOAM)
        send(d, .64, .89, (810, 386), (810, 366), (first, 366), (first, 386))
        face = inverter_frame(112, True, (16, 66, 41, 91), (source, d), (True, True),
                              None if c.reduced_motion else (phase - .39) / .25)
        c.screen.blit(face, (744, 386))
        center(c, "NOT enabled", (800, 445), 15, MINT)
    else:
        x = 812 if pause else 744
        a = demo.bits["A"]
        if pause:
            b = demo.bits["B"]
            enable = a & (1 - b)
            send(a, 0, .17, (709, 383), (718, 383), (718, 396), (725, 396))
            send(b, 0, .17, (709, 435), (718, 435), (718, 411), (725, 411))
            center(c, "Nano", (761, 370), 15, WHITE)
            c.screen.blit(nano_image((79, 32), True), (722, 387))
            center(c, f"E = {enable}", (761, 441), 16, TRACE[enable])
            send(enable, .22, .39, (799, 404), (805, 404), (805, 366), (x + 12, 366), (x + 12, 386))
        else:
            enable = a
            send(a, 0, .39, (709, 409), (725, 409), (725, 366), (x + 12, 366), (x + 12, 386))
        send(d, .64, .89, (x + 112, 386), (x + 112, 366), (first, 366), (first, 386))
        practice_chip(c, gate, x, 386, (enable, q, d), (phase - .39) / .25, pins_above=True)
        center(c, "E XOR Q0" if pause else "A XOR Q0", (x + 62, 445), 15, WHITE)

    # Feedback already shows the newly computed D. The one-shot pulse must carry Q.
    rect = pg.Rect(mid - 53, 386, 106, 42)
    capture = tick_age is not None and 0 <= tick_age < CLOCK_CAPTURE
    progress = .56 + .44 * tick_age / CLOCK_CAPTURE if capture else None
    chip = gate_frame(module, rect, ((first, 385), (last, 385)), (d, q), (), progress)
    c.screen.blit(chip, rect)
    center(c, f"D0 = {d}", (first - 7, 348), 15, TRACE[d])
    center(c, f"Q0 = {q}", (last - 9, 348), 15, TRACE[q])
    center(c, "D flip-flop", (mid, 445), 15, MINT if capture else WHITE)
    clock_lamp(c, demo, lamp, 409, tick_age)
    center(c, f"L = {q}", (lamp, 445), 15, TRACE[q])
    if demo.index == 40:
        message = "A prepares the picture. Tick saves it in Q0."
    elif demo.index == 18:
        message = f"NOT prepares {d}. The heart follows Q0, the saved bit."
    elif demo.index == 41:
        message = f"NOT flips Q0’s {q} to {d} for the next beat."
    else:
        action = "the opposite bit" if enable else "the same bit"
        message = f"{'E' if pause else 'A'} = {enable}. XOR prepares {action} for the next Tick."
    center(c, message, (848, 477), 16, FOAM)


def carry_demo(c, demo, phase, send):
    """Q0 feeds both XOR and AND. The carry toggles Q1 on the next edge only."""
    a, hi, lo = (demo.bits[pin] for pin in ("A", "Q1", "Q0"))
    carry = a & lo
    gates = {m.pins[-1]: m for m in demo.level.modules if m.op in OPERATIONS}
    d = demo.result
    # Return Q1 across the top, Q0 around the bottom. Each dot is a real split.
    send(hi, .06, .53, (1019, 348), (1019, 318), (809, 318), (809, 359))
    send(lo, .06, .16, (1019, 469), (1019, 493), (809, 493))
    send(lo, .16, .23, (809, 493), (809, 460))
    send(lo, .16, .28, (809, 493), (738, 493), (738, 484), (573, 484), (573, 379), (597, 379), (597, 370))
    send(a, 0, .05, (709, 409), (724, 409))
    send(a, .05, .23, (724, 409), (724, 469), (759, 469), (759, 460))
    send(a, .05, .28, (724, 409), (724, 384), (647, 384), (647, 370))
    for pos, bit in (((1019, 348), hi), ((1019, 469), lo), ((809, 493), lo), ((724, 409), a)):
        pg.draw.circle(c.screen, TRACE[bit], pos, 5)
    send(carry, .45, .53, (697, 370), (697, 375), (735, 375), (735, 348), (759, 348), (759, 359))
    send(d["D1"], .78, .95, (859, 359), (859, 348), (912, 348), (912, 359))
    send(d["D0"], .48, .65, (859, 460), (859, 469), (912, 469), (912, 460))
    practice_chip(c, gates["P"], 585, 328, (lo, a, carry), (phase - .28) / .17)
    practice_chip(c, gates["Y"], 747, 359, (carry, hi, d["D1"]), (phase - .53) / .25, pins_above=True)
    practice_chip(c, gates["X"], 747, 418, (a, lo, d["D0"]), (phase - .23) / .25)
    center(c, f"Carry = {carry}", (754, 332), 15, TRACE[carry])
    center(c, "Q1", (833, 333), 14, TRACE[hi])
    center(c, "Q0", (833, 482), 14, TRACE[lo])
    center(c, "A AND Q0", (648, 446), 16, WHITE)
    center(c, "Flip Q1" if carry else "Keep Q1", (648, 465), 16, TRACE[carry])


def counter_demo(c, demo, phase, capture, tick_age):
    """Route both inputs to a shared clock edge and keep the newly computed D outside each chip."""
    send = partial(lesson_trace, c, phase)
    a, b = demo.bits["A"], demo.bits.get("B")
    result = demo.result
    if demo.index == 43:
        send(a, 0, .72, (709, 383), (748, 383), (748, 469), (912, 469), (912, 460))
        # Leave a gap at the one crossing. A and B never join.
        path = ((709, 435), (728, 435), (728, 409), (786, 409), (786, 348), (912, 348), (912, 359))
        pg.draw.lines(c.screen, DEEP, False, path, 10)
        send(b, 0, .72, *path)
        center(c, "B feeds D1", (839, 379), 16, TRACE[b])
        center(c, "A feeds D0", (839, 439), 16, TRACE[a])
        center(c, "Two chips, one Tick", (676, 344), 16, WHITE)
    elif demo.index == 44:
        # Q0 branches to the lamp and D1. Neither line intersects the XOR output.
        q = demo.bits["Q0"]
        send(q, .11, .85, (1019, 439), (1019, 409), (787, 409), (787, 348), (912, 348), (912, 359))
        pg.draw.circle(c.screen, TRACE[q], (1019, 439), 5)
        pg.draw.polygon(c.screen, TRACE[q], ((819, 348), (810, 342), (810, 354)))
        center(c, "Q0 feeds D1", (715, 347), 16, TRACE[q])
        center(c, "A XOR B", (668, 472), 16, WHITE)
        send(a, 0, .31, (709, 383), (737, 383), (737, 469), (759, 469), (759, 460))
        send(b, 0, .31, (709, 435), (722, 435), (722, 481), (809, 481), (809, 460))
        send(result["D0"], .61, .85, (859, 460), (859, 469), (912, 469), (912, 460))
        xor = next(m for m in demo.level.modules if m.op == "XOR")
        practice_chip(c, xor, 747, 418, (a, b, result["D0"]), (phase - .31) / .30)
    elif demo.index == 45:
        carry_demo(c, demo, phase, send)
    else:
        # Independent design challenges show target values without giving away a solution.
        center(c, "Count" if a and not b else "Hold", (805, 409), 16, WHITE)
        for pin, y, end in (("D1", 348, 359), ("D0", 469, 460)):
            send(result[pin], .33, .67, (765, y), (912, y), (912, end))

    modules = {m.pins[0]: m for m in demo.level.modules if m.label == "D flip-flop"}
    progress = .56 + .44 * tick_age / CLOCK_CAPTURE if capture else None
    for k, y, pad, rail, label in (("1", 380, 359, 348, 333), ("0", 439, 460, 469, 482)):
        d, q = result["D" + k], demo.bits["Q" + k]
        send(q, 0, .14, (988, pad), (988, rail), (1019, rail), (1019, y), (1026, y))
        rect = pg.Rect(897, y - 21, 106, 42)
        contacts = ((912, pad - 1), (988, pad - 1))
        chip = gate_frame(modules["D" + k], rect, contacts, (d, q), (), progress)
        c.screen.blit(chip, rect)
        center(c, f"D{k} = {d}", (910, label), 15, TRACE[d])
        center(c, f"Q{k} = {q}", (984, label), 15, TRACE[q])
        clock_lamp(c, demo, 1054, y, tick_age, "L" + k)
        center(c, "L" + k, (1107, y - 10), 15, WHITE)
        center(c, "ON" if q else "OFF", (1107, y + 10), 15, TRACE[q])
