"""Interactive, single-chip D practice on the Mini datasheet."""

from functools import partial

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island.bit_trace import draw_bit
from battery_quest.island.clock_art import control
from battery_quest.island.gate_display import TRACE, capture_phase, moving_bit, storage_cell
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_pinout import PRINT
from battery_quest.island.island_pulse import clock_wave
from battery_quest.island.island_sheet import flip_pin, has_board_view, practice_setup


BOTTOM = 654
WIDTH = 59


def controls(top):
    """Keep the familiar button order and give all three shortcuts room."""
    return tuple(pg.Rect(x, top - 58, w, 52) for x, w in ((270, 158), (438, 121), (568, 144)))


def data_button(top):
    y = top + min(80, (BOTTOM - top) // 2)
    return pg.Rect(110, y - 27, 92, 54)


def draw(game, top):
    c, module = game.c, game.sheet_module
    d, q = module.pins
    copy, tick, toggle = controls(top)
    change = partial(flip_pin, game, module, 1)
    if has_board_view(game, module):
        setup = practice_setup(game, module)
        if setup is None:
            center(c, f"Sample {d}", copy.center, 23, PRINT)
        elif setup[0] == game.pin_setting and game.pin_stored == game.bits[q]:
            center(c, "Same as board", copy.center, 20, PRINT)
        else:
            control(c, copy, "Copy", game.copy_memory, "B", MINT, 26)
    control(c, tick, "Tick", partial(flip_pin, game, module, 0), "T", GOLD, 26)
    control(c, toggle, f"Flip {d}", change, "1", TILE, 24)

    steps = list(game.pin_steps)
    step = steps[-1]
    age = None if c.reduced_motion else game.now - game.pin_started
    tick_age = None if c.reduced_motion or game.pin_tick_at is None else game.time - game.pin_tick_at
    c.box((98, top, 614, BOTTOM - top), DEEP, EDGE)
    chip(c, top, d, q, step, change, age, tick_age)
    hover = moves(c, top, d, q, steps, age)
    c.box((98, BOTTOM, 614, 42), SEA)
    if hover is not None:
        past = steps[hover]
        action = f"Flip {d}" if past.action == "Change" else past.action
        text = f"Earlier    {action}     {d} = {past.data}     {q} = {past.saved}"
    elif step.action == "Start":
        text = f"Flip {d}. Watch {q} wait for Tick."
    elif step.action == "Tick":
        text = (f"Tick copied {step.data}. {q} stayed at {step.saved}." if steps[-2].saved == step.saved
                else f"Tick copied {step.data}. {q} went from {steps[-2].saved} to {step.saved}.")
    else:
        text = f"{q} holds {step.saved}. Tick will copy {step.data}."
    center(c, text, (405, BOTTOM + 21), 25, SUN if hover is not None else MINT)


def chip(c, top, d, q, step, change, age, tick_age):
    """Data stops before the cell. Only the stored bit travels down the output."""
    face = data_button(top)
    y = face.centery
    room = y - top
    spread = min(55, room - 16)
    for x, name, value in ((face.centerx, d + " in", step.data), (342, q + " saved", step.saved)):
        center(c, name, (x, y - spread), 24, WHITE)
        center(c, f"{value * 5} V", (x, y + spread), 24, TRACE[value])
    left, right = (face.right, y), (296, y)
    storage_cell(c.screen, (253, y), left, right, (step.data, step.saved),
                 capture_phase(tick_age), large=True)
    if step.action == "Change" and age is not None and 0 <= age < .28:
        moving_bit(c.screen, (left, (224, y)), step.data, age / .28, size=6)
    c.game_button(face, "", change, GOLD if step.data else TILE)
    pressed = not c.reduced_motion and c.press_point and face.collidepoint(c.press_point)
    depth = board_buttons.face_depth(c.press_age if pressed else None)
    center(c, step.data, (face.centerx, y - 2 + depth), 29, INK if step.data else WHITE, True)
    c.box((296, y - 26, 92, 52), SEA, TRACE[step.saved])
    center(c, step.saved, (342, y), 29, TRACE[step.saved], True)
    if BOTTOM - top >= 180:
        middle = (y + spread + 16 + BOTTOM) // 2
        clock_wave(c.screen, (119, middle - 10, 90, 20), tick_age)
        center(c, "Save on rise", (311, middle), 24, MINT)


def moves(c, top, d, q, steps, age):
    """One column per action, newest on the right. Keep the last four moves."""
    start = max(0, len(steps) - 4)
    high = top
    if BOTTOM - top >= 155:
        center(c, "Your moves", (559, top + 17), 25, FOAM)
        high += 33
    height = BOTTOM - high
    rows = high + 25, high + height // 2, BOTTOM - 25
    c.box((405, top, 2, BOTTOM - top), EDGE)
    for label, y in zip((d, "Tick", q), rows, strict=True):
        center(c, label, (441, y), 23, MINT if label == "Tick" else WHITE)
    hovered = None
    # Empty columns have no bits yet. Leave short guides so the next move has a place.
    for column in range(len(steps), 4):
        x = 473 + column * WIDTH
        for y in rows:
            c.box((x + WIDTH // 2 - 2, y - 2, 5, 5), EDGE)
    for i, step in enumerate(steps[start:], start):
        x = 473 + (i - start) * WIDTH
        box = pg.Rect(x, high + 1, WIDTH, height - 2)
        latest = i == len(steps) - 1
        if latest:
            c.box(box, SEA, MINT)
        if not latest and box.collidepoint(c.pointer):
            pg.draw.rect(c.screen, SUN, box, 3)
            hovered = i
        before = steps[i - 1] if i else step
        if step.action == "Tick":
            # Line up D and Q with the rising edge, even after the chart scrolls.
            for y in range(rows[0] + 12, rows[2] - 12, 10):
                c.box((x + WIDTH // 4 - 1, y, 3, 4), EDGE)
        draw_bit(c, x, rows[0], WIDTH, before.data, step.data)
        draw_bit(c, x, rows[2], WIDTH, before.saved, step.saved)
        if step.action == "Tick":
            clock_wave(c.screen, (x, rows[1] - 9, WIDTH, 18), age if latest else None)
        else:
            c.box((x, rows[1] + 8, WIDTH, 3), EDGE)
    return hovered
