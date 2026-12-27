"""Visual polarity key shared by the dock, Mini datasheet and Logic Sandbox."""

from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.island.fixtures import capture_frame
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_branches import series_reading
from battery_quest.island.island_levels import resistor
from battery_quest.island.island_parts import pixel_part
from battery_quest.island.island_pulse import LOW_TRACE, YELLOW, pulse, resistor_body
from battery_quest.island.island_sheet import flip_pin


PRACTICE_SPACING = 108
PIN_RED, PIN_BLUE = "#b63548", "#1e66a0"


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
    if head is not None and face.left <= head < face.right:
        # Follow the marker along the rim while it passes under the pin name.
        pg.draw.rect(c.screen, YELLOW, face.inflate(6, 6), 4, border_radius=9)
        x = round(head)
        c.box((x - 5, face.bottom - 3, 10, 10), YELLOW)
        c.box((x - 3, face.bottom - 1, 6, 6), WHITE)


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


def led_practice(game, module, top):
    """Try both orders of the same protected series loop, independent of the build."""
    c = game.c
    closed = not game.pin_setting
    before = game.pin_enabled
    move = partial(flip_pin, game, module, 0)
    toggle = partial(flip_pin, game, module, 1)
    c.button((411, top - 51, 136, 33), "Move resistor", move, GOLD, INK)
    c.button((558, top - 51, 151, 33), "Open switch" if closed else "Close switch", toggle, SEA)
    c.box((98, top, 614, 158), DEEP, EDGE)
    y = top + 61
    rx = 279 if before else 601
    ink = YELLOW if closed else LOW_TRACE
    pg.draw.line(c.screen, ink, (128, y), (179, y), 3)
    pg.draw.line(c.screen, ink, (217, y), (680, y), 3)
    lift = c.menu.slide(c, ("practice switch", module), 0 if closed else 20)
    # On closing, show contact immediately. The current must never cross a visible gap.
    pg.draw.line(c.screen, WHITE, (179, y), (217, y if closed else y - 6 - round(lift)), 4)
    for x in (179, 217):
        pg.draw.circle(c.screen, WHITE, (x, y), 6)
        pg.draw.circle(c.screen, DEEP, (x, y), 3)
    for x, label in ((128, "5 V"), (680, "0 V")):
        pg.draw.circle(c.screen, SEA, (x, y), 21)
        center(c, label, (x, y), 16)
    center(c, "Closed" if closed else "Open", (198, y + 39), 16, MINT if closed else SUN)
    c.targets.append((pg.Rect(164, y - 30, 68, 80), toggle))
    position = c.menu.slide(c, ("practice resistor", module), rx)
    if abs(position - rx) > 1:
        pad = round(abs(position - rx) / 42)
        pg.draw.rect(c.screen, GOLD, (rx - 29 - pad, y - 12 - pad, 58 + 2 * pad, 24 + 2 * pad), 2, 4)
    part = pixel_part(resistor)
    c.screen.blit(part, part.get_rect(center=(rx, y)))
    center(c, f"{resistor.ohms} Ω", (rx, y + 39), 16, FOAM)
    c.targets.append((pg.Rect(rx - 37, y - 22, 74, 71), move))
    for x, text in ((352, "In"), (528, "Out")):
        center(c, text, (x, y - 37), 17)
    center(c, "Anode", (352, y + 39), 16, FOAM)
    center(c, "Cathode", (528, y + 39), 16, FOAM)
    age = game.now - game.pin_started
    if closed:
        phase = (age / 2.4) % 1
        if c.reduced_motion:
            pulse(c.screen, [(222, y), (246, y)], 0, steady=True)
            pulse(c.screen, [(632, y), (656, y)], 0, steady=True)
        else:
            path = [(150, y), *resistor_body(rx, y, 18), (657, y)]
            pulse(c.screen, path, phase, radius=6, resistors=((1, 2),))
    frame = capture_frame(age) if closed and not c.reduced_motion else 0
    polarity_key(c, module, (440, y), closed, large=True, frame=frame)
    ma = series_reading(module, resistor.ohms)[1] if closed else 0
    c.box((100, top + 120, 610, 36), SEA)
    center(c, f"{ma:.1f} mA", (172, top + 138), 18, MINT if closed else WHITE)
    if not closed:
        note = "The gap stops current through the whole loop."
    elif before:
        note = "Move the resistor. Does the current change?"
    else:
        note = "Same current! Both parts share one path."
    center(c, note, (467, top + 138), 16)
