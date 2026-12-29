"""Interactive, single-chip D practice on the Mini datasheet."""

from functools import partial

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island import rescue_clock
from battery_quest.island.bit_trace import draw_bit
from battery_quest.island.clock_art import control
from battery_quest.island.gate_display import TRACE, capture_phase, moving_bit, storage_cell
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_parts import ordered_lamps, pixel_part
from battery_quest.island.island_pinout import PAPER, PRINT, RUBY
from battery_quest.island.island_pulse import CLOCK_RISE, LOW_TRACE, clock_wave
from battery_quest.island.island_sheet import FULL_REFERENCE, draw_memory_result, flip_pin, has_board_view, practice_setup
from battery_quest.island.island_sheet import PART_PRACTICE as PART_PRACTICE


BOTTOM = 693
WIDTH = 59
FOCUSED_FLIP = pg.Rect(142, 508, 251, 70)
FOCUSED_TICK = pg.Rect(520, 508, 240, 70)
FOCUSED_CLOCK = pg.Rect(922, 634, 245, 48)
PART_BOARD_PREVIEW = pg.Rect(98, 208, 310, 46)
PART_PREVIEW_COPY = pg.Rect(429, 208, 278, 46)
PART_PREVIEW_TOP = 310
PART_FLIP = pg.Rect(222, 545, 185, 64)
PART_TICK = pg.Rect(560, 545, 160, 64)
PART_COPY = pg.Rect(125, 640, 278, 55)


def focus_available(game):
    """Offer this introduction from Freeze Frame's lesson."""
    return (game.number == rescue_clock.STOP and game.sheet_return == "lesson"
            and game.sheet_module.label == "D flip-flop")


def part_focus_available(game):
    """Offer practice first for a mounted flip-flop in the illustrated reference."""
    module = game.sheet_module
    return (game.part_reference == "part" and module.label == "D flip-flop" and has_board_view(game, module))


def draw_part_focus(game):
    """Use the selected chip's practice copy without displaying a second clock."""
    c, module = game.c, game.sheet_module
    d, q = module.pins
    step = game.pin_steps[-1]
    y = 446
    age = None if c.reduced_motion else game.now - game.pin_started
    tick_age = None if c.reduced_motion or game.pin_tick_at is None else game.time - game.pin_tick_at
    c.box((98, 294, 1084, 450), DEEP, EDGE)
    c.text("Practice", 123, 311, 26, MINT, True)
    for x, label, bit in ((313, d + " input", step.data), (965, q + " stored", step.saved)):
        center(c, label, (x, y - 65), 28, WHITE)
        c.box((x - 49, y - 29, 98, 58), SEA, TRACE[bit])
        center(c, bit, (x, y), 38, TRACE[bit], True)
    storage_cell(c.screen, (640, y), (363, y), (915, y), (step.data, step.saved), capture_phase(tick_age),
                 large=True, inspector=True)
    if step.action == "Change" and age is not None and age < .28:
        moving_bit(c.screen, ((364, y), (607, y)), step.data, age / .28, size=5)
    pg.draw.lines(c.screen, FOAM, False, ((623, y + 23), (623, 504), (640, 504), (640, PART_TICK.top)), 3)
    clock_wave(c.screen, (654, 487, 64, 32), tick_age)
    draw_focus_actions(game, PART_FLIP, PART_TICK, 674, 27)
    setup = practice_setup(game, module)
    if setup and (setup[0], game.bits[q]) != (game.pin_setting, game.pin_stored):
        control(c, PART_COPY, "Copy board bits", game.copy_memory, "B", TILE, 24)


def draw_focus_actions(game, flip, tick, feedback_y, size):
    c, module = game.c, game.sheet_module
    d, q = module.pins
    step = game.pin_steps[-1]
    differs = step.data != step.saved
    control(c, flip, f"Flip {d}", partial(flip_pin, game, module, 1), "1", TILE if differs else MINT, size)
    control(c, tick, "Tick", partial(flip_pin, game, module, 0), "T", MINT if differs else TILE, size)
    if step.action == "Tick":
        center(c, f"Tick saved {step.saved}.", (640, feedback_y), 29, MINT)
    elif step.action == "Change":
        center(c, f"{q} holds {step.saved}.", (640, feedback_y), 29, WHITE)


def draw_focus(game):
    """Put the existing practice cell, two controls, and its lamp in one view."""
    c, module = game.c, game.sheet_module
    d, q = module.pins
    step = game.pin_steps[-1]
    age = None if c.reduced_motion else game.now - game.pin_started
    tick_age = None if c.reduced_motion or game.pin_tick_at is None else game.time - game.pin_tick_at
    c.board_buttons = True
    c.box((65, 22, 1150, 740), PAPER)
    c.box((65, 22, 1150, 8), RUBY)
    c.text("DATASHEET", 98, 49, 19, RUBY, True)
    c.text(module.label, 97, 86, 36, PRINT)
    control(c, FULL_REFERENCE, "Full datasheet", game.toggle_sheet_practice, "D", FOAM)
    control(c, pg.Rect(1031, 43, 150, 48), "Back", game.back, "Esc", TILE, 24)
    c.box((98, 157, 1084, 540), DEEP, EDGE)
    c.text("Practice", 132, 186, 25, MINT, True)

    for x, label, bit in ((267, d + " input", step.data), (1013, q + " stored", step.saved)):
        c.box((x - 121, 273, 242, 190), SEA, TRACE[bit])
        center(c, label, (x, 315), 34, WHITE)
        center(c, bit, (x, 388), 50, TRACE[bit], True)

    chip_graphic = pg.Surface((254, 88), pg.SRCALPHA)
    storage_cell(chip_graphic, (127, 44), (0, 44), (253, 44), (step.data, step.saved), capture_phase(tick_age),
                 large=True, inspector=True)
    if step.action == "Change" and age is not None and age < .28:
        moving_bit(chip_graphic, ((2, 44), (91, 44)), step.data, age / .28, size=5)
    c.screen.blit(pg.transform.scale_by(chip_graphic, 2), (386, 300))
    pg.draw.lines(c.screen, FOAM, False, ((604, 432), (604, 476), (640, 476), (640, 508)), 3)
    clock_wave(c.screen, (655, 440, 72, 38), tick_age)

    draw_focus_actions(game, FOCUSED_FLIP, FOCUSED_TICK, 615, 32)

    lamp = pixel_part(ordered_lamps(game.level)[0], (step.saved,), scale=4)
    c.screen.blit(lamp, lamp.get_rect(center=(1013, 537)))
    center(c, "Camera light on" if step.saved else "Camera light off", (1013, 591), 29, WHITE)
    control(c, FOCUSED_CLOCK, "Clock practice", game.compare_memory, "C", TILE)


def controls(top):
    """Keep the familiar button order and give all three shortcuts room."""
    return tuple(pg.Rect(x, top - 58, w, 52) for x, w in ((270, 158), (438, 121), (568, 144)))


def data_button(top):
    y = top + min(80, (BOTTOM - top - 36) // 2)
    return pg.Rect(110, y - 27, 92, 54)


def preview(c, step, d, q, top):
    """A lesson has no live wiring. Predict a single practice Tick instead."""
    c.box((742, top, 440, 744 - top), DEEP, EDGE)
    c.box((744, top + 2, 436, 43), FOAM)
    center(c, "Next practice Tick", (962, top + 23), 21, INK, True)
    y = (top + 707) // 2
    for x, label, bit in ((847, "Now", step.saved), (1077, "After Tick", step.data)):
        center(c, label, (x, y - 44), 25, WHITE)
        c.box((x - 78, y - 16, 156, 64), SEA, TRACE[bit])
        center(c, f"{q}={bit}", (x, y + 16), 28, TRACE[bit], True)
    clock_wave(c.screen, (935, y - 5, 54, 35), None)
    center(c, f"Pin 1     {d} has {step.data} ready.", (962, 678), 24, WHITE)
    center(c, f"Pin 2     {q} copies it on Tick.", (962, 718), 24, MINT)


def draw(game, top, comparison_top):
    c, module = game.c, game.sheet_module
    d, q = module.pins
    center(c, "Practice", (180, top - 45), 18, RUBY, True)
    center(c, d, (134, top - 17), 24, PRINT)
    center(c, q, (225, top - 17), 24, PRINT)
    c.box((160, top - 19, 28, 4), PRINT)
    pg.draw.polygon(c.screen, PRINT, ((187, top - 25), (199, top - 17), (187, top - 9)))
    copy, tick, toggle = controls(top)
    change = partial(flip_pin, game, module, 1)
    part_view = game.part_reference == "part"
    if has_board_view(game, module):
        draw_memory_result(game, module, comparison_top)
        setup = practice_setup(game, module)
        if setup is None:
            center(c, f"Sample {d}", copy.center, 23, PRINT)
        elif setup[0] == game.pin_setting and game.pin_stored == game.bits[q]:
            center(c, "Same bits", copy.center, 23, PRINT)
        elif part_focus_available(game):
            control(c, PART_PREVIEW_COPY, "Copy board bits", game.copy_memory, "B", TILE, 24)
        else:
            control(c, copy, "Copy", game.copy_memory, "B", TILE if part_view else MINT, 26)
    else:
        preview(c, game.pin_steps[-1], d, q, comparison_top)
    tick_fill, flip_fill = GOLD, TILE
    if part_view:
        tick_fill, flip_fill = (MINT, TILE) if game.pin_setting != game.pin_stored else (TILE, MINT)
    control(c, tick, "Tick", partial(flip_pin, game, module, 0), "T", tick_fill, 26)
    control(c, toggle, f"Flip {d}", change, "1", flip_fill, 24)

    steps = list(game.pin_steps)
    step = steps[-1]
    age = None if c.reduced_motion else game.now - game.pin_started
    tick_age = None if c.reduced_motion or game.pin_tick_at is None else game.time - game.pin_tick_at
    c.box((98, top, 614, BOTTOM - top), DEEP, EDGE)
    chip(c, top, d, q, step, change, age, tick_age)
    hover = moves(c, top, d, q, steps, age)
    c.box((98, BOTTOM, 614, 51), SEA)
    if hover is not None:
        past = steps[hover]
        action = f"Flip {d}" if past.action == "Change" else past.action
        text = f"Earlier    {action}     {d} = {past.data}     {q} = {past.saved}"
    elif step.action == "Start":
        if part_view and step.data != step.saved:
            text = f"Tick to save {d} in {q}."
        else:
            text = f"Flip {d}. Watch {q} wait for Tick."
    elif step.action == "Tick":
        text = (f"Tick copied {step.data}. {q} stayed at {step.saved}." if steps[-2].saved == step.saved
                else f"Tick copied {step.data}. {q} went from {steps[-2].saved} to {step.saved}.")
    else:
        text = f"{q} holds {step.saved}. Tick will copy {step.data}."
    center(c, text, (405, BOTTOM + 25), 27, SUN if hover is not None else MINT)


def chip(c, top, d, q, step, change, age, tick_age):
    """Data stops before the cell. Only the stored bit travels down the output."""
    face = data_button(top)
    y = face.centery
    room = y - top
    spread = min(55, room - 16)
    for x, name, value in ((face.centerx, d + " in", step.data), (342, q + " saved", step.saved)):
        center(c, name, (x, y - spread), 26, WHITE)
        center(c, f"{value * 5} V", (x, y + spread), 25, TRACE[value])
    left, right = (face.right, y), (296, y)
    phase = capture_phase(tick_age)
    storage_cell(c.screen, (253, y), left, right, (step.data, step.saved),
                 phase, large=True, inspector=True)
    if step.action == "Change" and age is not None and 0 <= age < .28:
        moving_bit(c.screen, (left, (220, y)), step.data, age / .28, size=6)
    c.game_button(face, "", change, GOLD if step.data else TILE)
    pressed = not c.reduced_motion and c.press_point and face.collidepoint(c.press_point)
    depth = board_buttons.face_depth(c.press_age if pressed else None)
    center(c, step.data, (face.centerx, y - 2 + depth), 29, INK if step.data else WHITE, True)
    c.box((296, y - 26, 92, 52), SEA, TRACE[step.saved])
    center(c, step.saved, (342, y), 29, TRACE[step.saved], True)
    middle = (y + spread + 13 + BOTTOM) // 2
    clock_wave(c.screen, (119, middle - 10, 90, 20), tick_age)
    # The clock reaches the triangle underneath the cell, separate from D.
    pg.draw.lines(c.screen, CLOCK_RISE if phase is not None else LOW_TRACE, False,
                  ((209, middle + 10), (235, middle + 10), (235, y + 25)), 3)
    center(c, "Save on rise", (320, middle), 23, MINT)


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
