"""Compare each button's mechanical position with its independent signal."""

from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island.clock_art import control
from battery_quest.island.gate_display import TRACE, moving_bit
from battery_quest.island.guide_buttons import keycap
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_parts import practice_cap
from battery_quest.island.island_pinout import PRINT, RUBY, trainer_pins
from battery_quest.island.island_sheet import flip_pin, has_board_view, next_inputs, practice_setup


def power(top):
    return pg.Rect(314, top - 58, 222, 52)


def advance(top):
    return pg.Rect(546, top - 58, 166, 52)


def cards(top, module):
    count = len(module.pins)
    step = 624 // count
    return tuple(pg.Rect(98 + step * i, top, step - 10, 690 - top) for i in range(count))


def levels(rect):
    """Keep 5 V higher than 0 V. Each button has its own pair of readings."""
    w = min(144, max(86, rect.w // 3))
    h = min(65, (rect.h - 84) // 2)
    x = rect.right - w - max(12, rect.w // 12)
    y = rect.centery + 19
    return (pg.Rect(x, y + 5, w, h), pg.Rect(x, y - h - 5, w, h))


def draw_card(game, rect, index, mask):
    c, module = game.c, game.sheet_module
    pin = module.pins[index]
    held = int(bool(game.pin_setting & mask))
    value = held if game.pin_enabled else None
    c.game_button(rect, "", partial(flip_pin, game, module, mask), SEA)
    y = rect.y + 27
    cap = keycap(str(index + 1))
    c.screen.blit(cap, cap.get_rect(midleft=(rect.x + 14, y)))
    center(c, pin, (rect.x + 70, y), 24, WHITE, True)
    center(c, "Held" if held else "Up", (rect.right - 56, y), 25, MINT if held else FOAM)
    c.box((rect.x + 12, rect.top + 49, rect.w - 24, 2), EDGE)

    # Position is mechanical. Cutting power greys the cap without releasing it.
    depth = round(c.menu.slide(c, ("press", module, pin), 2 * held))
    scale = min(7, (rect.h - 70) // 18, rect.w // 48)
    sprite = pg.transform.scale(practice_cap(held, game.pin_enabled, depth), (16 * scale, 18 * scale))
    x, y = rect.left + rect.w // 4, rect.centery + 19
    body = sprite.get_rect(center=(x, y))
    c.screen.blit(sprite, body)
    start = (body.right, y)
    low, high = levels(rect)
    motion = c.menu.motion(c, ("output", module, pin), -1 if value is None else value)
    if value is None:
        for left in range(start[0], low.centerx - 28, 16):
            c.box((left, y - 2, 9, 5), TRACE[None])
        center(c, "?", (low.centerx, y), 35, SUN, True)
        return
    active = high if value else low
    mid = (start[0] + active.x) // 2
    path = (start, (mid, y), (mid, active.centery), active.midleft)
    pg.draw.lines(c.screen, DEEP, False, path, 9)
    pg.draw.lines(c.screen, TRACE[value], False, path, 5)
    age = c.animation_time - motion.start
    if motion.origin != motion.target and not c.reduced_motion and 0 <= age < .46:
        moving_bit(c.screen, path, value, age / .46, size=6)
    for bit, cell in enumerate((low, high)):
        selected = bit == value
        c.box(cell, TRACE[bit] if selected else DEEP, EDGE)
        ink = INK if selected else FOAM
        center(c, str(bit), (cell.x + cell.w // 4, cell.centery), 22, ink, True)
        center(c, f"{bit * 5} V", (cell.x + cell.w * 2 // 3, cell.centery), 22, ink)


def comparison(game, top, focus):
    """Keep real voltages out of practice and never guess a disconnected output."""
    c, module = game.c, game.sheet_module
    mounted = has_board_view(game, module)
    setup = practice_setup(game, module)
    c.box((742, top, 440, 744 - top), DEEP, EDGE)
    c.box((744, top + 2, 436, 54), FOAM)
    if mounted:
        page = game.pins[module.pins[0]][1] + 1
        center(c, f"Your board  B{page}", (866, top + 29), 26, INK)
        copy = pg.Rect(992, top + 5, 184, 47)
        if setup is None:
            center(c, "Conflict", copy.center, 23, RUBY)
        elif setup == (game.pin_setting, game.pin_enabled):
            center(c, "Same settings", copy.center, 22, INK)
        else:
            control(c, copy, "Copy board", partial(game.select_pin_demo, module), fill=MINT, size=23)
    else:
        center(c, "Pin guide", (962, top + 29), 25, INK, True)

    pins = trainer_pins(module)
    step = min(84, (692 - top - 85) // len(pins))
    y0 = (top + 85 + 692 - len(pins) * step) // 2
    for x, label in ((780, "Pin"), (858, "Name"), (950, "Pad"), (1087, "Board" if mounted else "Job")):
        center(c, label, (x, y0 - 15), 19, FOAM)
    powered = bool(setup and setup[1])
    for i, pin in enumerate(pins):
        y = y0 + i * step + step // 2
        row = pg.Rect(744, y0 + i * step, 436, step)
        if i % 2:
            c.box(row, SEA)
        if pin.board == focus:
            pg.draw.rect(c.screen, SUN, row, 2)
        center(c, str(pin.number), (780, y), 21, WHITE)
        center(c, pin.name, (858, y), 22, FOAM)
        center(c, pin.board, (950, y), 24, SUN if not i else MINT)
        if not mounted:
            center(c, pin.function, (1087, y), 23, WHITE)
            continue
        if i:
            held = game.bits[pin.board]
            center(c, "Held" if held else "Up", (1036, y), 22, WHITE)
            reading = f"{5 * held} V" if powered else "?"
            ink = TRACE[held] if powered else SUN
        else:
            # VIN can be tied to ground even though this bank cannot drive its outputs.
            supply = game.live.levels.get(module.power) if game.live and not game.circuit.short else None
            reading = f"{5 * supply} V" if supply is not None else "?"
            ink = WHITE if supply is not None else SUN
        center(c, reading, (1132, y), 24, ink)
    if not mounted:
        note = f"{module.power} goes to the red + row."
    elif not setup:
        note = "Check the wiring conflict."
    elif not powered:
        note = game.power_note(module.power, "+")
    else:
        note = "Practice keeps your board as it is."
    center(c, note, (962, 716), 22, WHITE)


def draw(game, top, comparison_top):
    c, module = game.c, game.sheet_module
    center(c, "Practice", (197, top - 46), 19, RUBY, True)
    state = "5 V" if game.pin_enabled else "off"
    center(c, f"{module.power}     {state}", (197, top - 17), 24, PRINT)
    control(c, power(top), "Cut power" if game.pin_enabled else "Power on",
            partial(flip_pin, game, module, 0), "P", TILE, 26)
    label = f"Flip {module.pins[0]}" if len(module.pins) == 1 else "Next set"
    control(c, advance(top), label, partial(next_inputs, game, module, len(module.pins)), fill=GOLD, size=26)
    focus = module.power if power(top).collidepoint(c.pointer) else None
    for i, rect in enumerate(cards(top, module)):
        draw_card(game, rect, i, 1 << (len(module.pins) - 1 - i))
        if rect.collidepoint(c.pointer):
            focus = module.pins[i]
    c.box((98, 695, 614, 49), DEEP)
    if game.pin_enabled:
        note = "Tap a button. Held sends 1. Up sends 0."
    else:
        note = "No signal. Even 0 V needs power here."
    center(c, note, (405, 719), 24, MINT if game.pin_enabled else SUN)
    comparison(game, comparison_top, focus)
