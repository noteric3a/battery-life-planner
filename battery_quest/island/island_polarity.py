"""Polarity keys and isolated practice loops for lamps and resistors."""

from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.island.clock_art import control
from battery_quest.island.fixtures import capture_frame, fixture_name
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_branches import series_reading
from battery_quest.island.island_levels import resistor
from battery_quest.island.island_parts import pixel_part
from battery_quest.island.island_pinout import trainer_pins
from battery_quest.island.island_pulse import LOW_TRACE, YELLOW, pulse, resistor_body
from battery_quest.island.island_sheet import flip_pin


PRACTICE_SPACING = 108
PIN_RED, PIN_BLUE = "#b63548", "#1e66a0"
MOVE_RESISTOR = pg.Rect(543, 672, 278, 64)
VOLTAGE = pg.Rect(430, 672, 214, 64)
FLIP = pg.Rect(659, 672, 162, 64)
SWITCH = pg.Rect(836, 672, 328, 64)


def practice_button(module, mask):
    """Keyboard feedback lands on the same control as a pointer press."""
    return (MOVE_RESISTOR if module.led else FLIP, SWITCH, VOLTAGE)[mask]


def pin_marker(c, face, head):
    """Follow the current along the rim as it passes under a pin name."""
    if head is not None and face.left <= head < face.right:
        pg.draw.rect(c.screen, YELLOW, face.inflate(6, 6), 4, border_radius=9)
        x = round(head)
        c.box((x - 5, face.bottom - 3, 10, 10), YELLOW)
        c.box((x - 3, face.bottom - 1, 6, 6), WHITE)


def practice_pin(c, pos, name, positive, head):
    """Square LED legs stay fixed when the round supply contacts trade places."""
    x, y = pos
    face = pg.Rect(x - 46, y - 24, 92, 48)
    pg.draw.rect(c.screen, DEEP, face.move(0, 4), border_radius=7)
    pg.draw.rect(c.screen, PIN_RED if positive else PIN_BLUE, face, border_radius=7)
    pg.draw.rect(c.screen, WHITE, face, 3, border_radius=7)
    c.box((x - 38, y - 3, 24, 6), WHITE)
    if positive:
        c.box((x - 29, y - 12, 6, 24), WHITE)
    center(c, name, (x + 16, y + 1), 22, WHITE, True)
    pin_marker(c, face, head)


def polarity_key(c, module, pos, lit, *, large=False, frame=0, practice=False, head=None):
    """Keep each board name with its sign, including numbered lamps such as L0 and K0."""
    x, y = pos
    if practice:
        spacing, scale = PRACTICE_SPACING, 4
    elif large:
        spacing, scale = 88, 4
    else:
        spacing, scale = 84, 3
        pg.draw.line(c.screen, YELLOW if lit else FOAM, (x - spacing, y), (x + spacing, y), 3)
    art = pixel_part(module, (lit, frame), scale)
    c.screen.blit(art, art.get_rect(center=pos))
    for i, name in enumerate(module.pins):
        cx = x + (spacing if i else -spacing)
        if practice:
            practice_pin(c, (cx, y), name, not i, head if lit else None)
            continue
        color = PIN_BLUE if i else PIN_RED
        face = pg.Rect(cx - 30, y - 16, 60, 32)
        pg.draw.rect(c.screen, DEEP, face.move(0, 3), border_radius=6)
        pg.draw.rect(c.screen, color, face, border_radius=6)
        pg.draw.rect(c.screen, WHITE, face, 2, border_radius=6)
        # Solid strokes survive downscaling, even when a font lacks a minus sign.
        c.box((cx - 22, y - 2, 14, 4), WHITE)
        if not i:
            c.box((cx - 17, y - 7, 4, 14), WHITE)
        center(c, name, (cx + 10, y), 18, WHITE)


def supply(c, x, y, positive, volts=5):
    """Round supply contacts stay distinct from rectangular lamp legs."""
    pg.draw.circle(c.screen, WHITE, (x, y), 28)
    pg.draw.circle(c.screen, PIN_RED if positive else PIN_BLUE, (x, y), 25)
    c.box((x - 14, y - 3, 28, 6), WHITE)
    if positive:
        c.box((x - 3, y - 14, 6, 28), WHITE)
    center(c, f"{volts:g} V" if positive else "0 V", (x, y + 43), 24, WHITE)


def practice_loop(game, module, top, closed, volts, reading):
    """Draw the shared practice supply, switch, current reading and footer."""
    c = game.c
    toggle = partial(flip_pin, game, module, 1)
    panel = pg.Rect(98, top, 1084, 750 - top)
    c.box(panel, DEEP)
    c.box((98, top, 1084, 54), SEA)
    name = fixture_name(module) if module.led else module.label
    kind = "LED" if module.led else "Resistor"
    status = ("Lamp on" if closed else "Lamp off") if module.led else "Current"
    c.text("2  " + name, 120, top + 16, 21, SUN, True)
    center(c, f"{kind} practice   •   Board unchanged", (600 if module.led else 548, top + 27), 21, WHITE)
    center(c, status, (876, top + 27), 26, MINT if closed else FOAM)
    c.box((965, top + 5, 196, 44), DEEP)
    center(c, reading, (1063, top + 27), 31, MINT if closed else WHITE)

    y = (top + 54 + 654) // 2
    left, right = 145, 1135
    ink = YELLOW if closed else LOW_TRACE
    pg.draw.line(c.screen, ink, (left, y), (201, y), 5)
    pg.draw.line(c.screen, ink, (259, y), (right, y), 5)
    lift = c.menu.slide(c, ("practice switch", module), 0 if closed else 23)
    # The loop conducts only once the switch visibly touches both contacts.
    tip = (259, y) if closed else (250, y - 16 - round(lift))
    pg.draw.line(c.screen, WHITE, (201, y), tip, 6)
    for x in (201, 259):
        pg.draw.circle(c.screen, WHITE, (x, y), 9)
        pg.draw.circle(c.screen, DEEP, (x, y), 4)
    supply(c, left, y, True, volts)
    supply(c, right, y, False)
    center(c, "Closed" if closed else "Open", (230, y + 43), 23, MINT if closed else SUN)
    lever = pg.Rect(181, y - 63, 96, 126)
    c.targets.append((lever, toggle))
    if lever.collidepoint(c.pointer) or SWITCH.collidepoint(c.pointer):
        pg.draw.rect(c.screen, MINT, (184, y - 50, 92, 70), 3, 5)

    c.box((98, 658, 1084, 92), SEA)
    control(c, SWITCH, "Open switch" if closed else "Close switch", toggle, "Space", MINT, 25)
    pg.draw.rect(c.screen, EDGE, panel, 2)
    return y


def loop_current(c, y, rx, half_width, phase, arrows):
    """Place the current marker on the same path as the resistor and named ends."""
    if c.reduced_motion:
        for x in arrows:
            pulse(c.screen, [(x - 14, y), (x + 14, y)], 0, steady=True)
        return None
    path = [(273, y), *resistor_body(rx, y, half_width), (1099, y)]
    pulse(c.screen, path, phase, resistors=((1, 2),))
    return path[0][0] + (path[-1][0] - path[0][0]) * phase


def led_practice(game, module, top):
    """Compare the resistor on either side of a lamp."""
    c = game.c
    closed, before = not game.pin_setting, game.pin_enabled
    move = partial(flip_pin, game, module, 0)
    ma = series_reading(module, resistor.ohms)[1] if closed else 0
    y = practice_loop(game, module, top, closed, 5, f"{ma:.1f} mA")
    lamp = 651
    rx = 361 if before else 936
    part = pixel_part(resistor, (), 3)
    c.screen.blit(part, part.get_rect(center=(rx, y)))
    center(c, f"{resistor.ohms} Ω", (rx, y + 43), 24, FOAM)
    component = pg.Rect(rx - 83, y - 63, 166, 126)
    c.targets.append((component, move))
    # Seat the resistor immediately. Only the frame travels with the move.
    position = c.menu.slide(c, ("practice resistor", module), rx)
    if abs(position - rx) > 1 or component.collidepoint(c.pointer) or MOVE_RESISTOR.collidepoint(c.pointer):
        pad = round(abs(position - rx) / 52)
        rim = pg.Rect(rx - 65, y - 22, 130, 44).inflate(2 * pad, 2 * pad)
        pg.draw.rect(c.screen, GOLD, rim, 3, 5)
    age = game.now - game.pin_started
    head = loop_current(c, y, rx, 55, (age / 2.4) % 1, (469, 1057)) if closed else None
    frame = capture_frame(age) if closed and not c.reduced_motion else 0
    polarity_key(c, module, (lamp, y), closed, frame=frame, practice=True, head=head)
    for dx, name, direction in ((-PRACTICE_SPACING, "Anode", "In"), (PRACTICE_SPACING, "Cathode", "Out")):
        center(c, name, (lamp + dx, y + 45), 24, FOAM)
        if closed:
            center(c, direction, (lamp + dx, y - 43), 23, MINT)

    if not closed:
        lines = "The switch is open.", "The gap stops the current."
    elif before:
        lines = "Try moving the resistor.", "Does the current change?"
    else:
        lines = "Same current!", "Both parts share one path."
    c.text(lines[0], 120, 671, 26, WHITE)
    c.text(lines[1], 120, 707, 24, FOAM)
    control(c, MOVE_RESISTOR, "Move resistor", move, "R", GOLD, 25)


def resistor_practice(game, module, top):
    """Flip a nonpolar resistor or halve the supply in a separate, ideal loop."""
    c = game.c
    closed = not (game.pin_setting & 1)
    volts = 2.5 if game.pin_setting & 2 else 5
    ma = 1000 * volts / module.ohms if closed else 0
    y = practice_loop(game, module, top, closed, volts, f"{ma:.2f} mA")
    flip = partial(flip_pin, game, module, 0)
    change = partial(flip_pin, game, module, 2)
    source = pg.Rect(109, y - 60, 71, 120)
    c.targets.append((source, change))
    dial = c.menu.slide(c, ("practice volts", module), volts)
    if abs(dial - volts) > .01 or source.collidepoint(c.pointer) or VOLTAGE.collidepoint(c.pointer):
        pg.draw.circle(c.screen, FOAM, (145, y), 32 + round(abs(dial - volts) * 3), 3)

    rx = 670
    component = pg.Rect(rx - 245, y - 60, 490, 120)
    c.targets.append((component, flip))
    part = pixel_part(module, (), 6)
    pins = trainer_pins(module)
    if not game.pin_enabled:
        part = pg.transform.rotate(part, 180)
        pins = pins[::-1]
    c.screen.blit(part, part.get_rect(center=(rx, y)))
    turn = c.menu.slide(c, ("practice ends", module), int(game.pin_enabled))
    pad = round(12 * abs(turn - game.pin_enabled))
    if pad or component.collidepoint(c.pointer) or FLIP.collidepoint(c.pointer):
        rim = pg.Rect(rx - 120, y - 44, 240, 88).inflate(2 * pad, 2 * pad)
        pg.draw.rect(c.screen, GOLD, rim, 3, 5)

    # Twice the current sends twice as many markers in the same time.
    phase = ((game.now - game.pin_started) * ma / 36) % 1
    head = loop_current(c, y, rx, 114, phase, (350, 1005)) if closed else None
    for x, pin in zip((470, 870), pins, strict=True):
        face = pg.Rect(x - 44, y - 24, 88, 48)
        pg.draw.rect(c.screen, SEA, face, border_radius=6)
        pg.draw.rect(c.screen, WHITE, face, 3, border_radius=6)
        center(c, pin.board, (x, y), 25, WHITE, True)
        center(c, f"End {pin.number}", (x, y + 44), 24, FOAM)
        pin_marker(c, face, head)

    if not closed:
        lines = "See the gap?", "No current can flow."
    elif volts == 2.5:
        lines = "Half the voltage.", "Half the current."
    elif game.pin_enabled:
        lines = "Flip the resistor.", "Watch the current."
    else:
        lines = "Either end works.", "Same current!"
    c.text(lines[0], 120, 671, 26, WHITE)
    c.text(lines[1], 120, 707, 24, FOAM)
    control(c, VOLTAGE, "Set 2.5 V" if volts == 5 else "Set 5 V", change, "1", FOAM, 25)
    control(c, FLIP, "Flip", flip, "R", GOLD, 25)
