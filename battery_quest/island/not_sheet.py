"""Compare a driven zero with a disabled NOT on the Night Watch part sheet."""

from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, MINT, TILE, WHITE
from battery_quest.island.clock_art import control
from battery_quest.island.gate_display import TRACE, moving_bit
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, center
from battery_quest.island.island_circuit import FUNCTIONS
from battery_quest.island.island_parts import ENABLED, lab_symbol, ordered_lamps, pixel_part
from battery_quest.island.island_pinout import PAPER, PRINT, RUBY
from battery_quest.island.island_sheet import FULL_REFERENCE, flip_pin, set_enable


NIGHT_WATCH = 7
FLIP = pg.Rect(142, 508, 251, 70)
ENABLE = tuple(pg.Rect(x, 557, 134, 60) for x in (427, 573, 719))
LEVELS = (0, 1, None)


def focus_available(game):
    """Start with the isolated inverter only from Night Watch's lesson."""
    return game.number == NIGHT_WATCH and game.sheet_return == "lesson" and bool(game.sheet_module.enable)


def opposite_enable(level):
    """Use E to compare the two driven levels. O has its own open-contact action."""
    return 1 if level == 0 else 0


def key(game, code):
    if code not in (pg.K_e, pg.K_o):
        return False
    level = None if code == pg.K_o else opposite_enable(game.pin_enable_level)
    game.c.press(ENABLE[LEVELS.index(level)].center)
    set_enable(game, game.sheet_module, level)
    return True


def signal(c, x, label, value):
    c.box((x - 121, 297, 242, 164), SEA, TRACE[value])
    center(c, label, (x, 331), 31, WHITE)
    center(c, "?" if value is None else value, (x, 383), 48, TRACE[value], True)
    center(c, "No signal" if value is None else f"{value * 5} V", (x, 432), 29, TRACE[value])


def draw_enable(game, module, level, emphasis):
    c = game.c
    center(c, module.enable + " Enable", (640, 650), 29, WHITE)
    for value, rect, label in zip(LEVELS, ENABLE, ("0 V", "5 V", "Open"), strict=True):
        shortcut = "O" if value is None else "E" if value == opposite_enable(level) else None
        if value == level:
            if level is None:
                c.box((636, 451, 8, 18), EDGE)
                c.box((rect.centerx - 4, 534, 8, 19), EDGE)
            else:
                path = ((640, 451), (640, 484), (rect.centerx, 484), (rect.centerx, 553))
                pg.draw.lines(c.screen, TRACE[level], False, path, 4)
        fill = GOLD if value == level else MINT if emphasis and value is not None else TILE
        control(c, rect, label, partial(set_enable, game, module, value), shortcut, fill, 25)


def draw_focus(game):
    c, module = game.c, game.sheet_module
    bit, enable = game.pin_setting, game.pin_enable_level
    out = int(FUNCTIONS[module.op]((bit,))) if game.pin_enabled else None
    age = None if c.reduced_motion else game.now - game.pin_started
    c.board_buttons = True
    c.box((65, 22, 1150, 740), PAPER)
    c.box((65, 22, 1150, 8), RUBY)
    c.text("DATASHEET", 98, 49, 19, RUBY, True)
    c.text("NOT gate", 97, 86, 36, PRINT)
    control(c, FULL_REFERENCE, "Full datasheet", game.toggle_sheet_practice, "D", FOAM)
    control(c, pg.Rect(1031, 43, 150, 48), "Back", game.back, "Esc", TILE, 24)
    c.box((98, 157, 1084, 540), DEEP, EDGE)
    c.text("Practice", 132, 185, 25, MINT, True)
    center(c, "Enabled" if game.pin_enabled else "Disabled", (640, 189), 26,
           MINT if game.pin_enabled else FOAM)
    power = pg.Rect(518, 215, 245, 58)
    c.box(power, "#a83949")
    center(c, f"{module.power} Power 5 V", power.center, 27, WHITE)
    pg.draw.line(c.screen, "#b84b56", power.midbottom, (640, 294), 5)

    signal(c, 267, module.pins[0] + " input", bit)
    signal(c, 1013, module.pins[-1] + " output", out)
    shape = lab_symbol(module.op, out is not None)
    gate = shape.get_rect(center=(640, 370))
    c.box((511, 294, 258, 157), DEEP, ENABLED if game.pin_enabled else EDGE)
    incoming = (388, 370), gate.midleft
    outgoing = gate.midright, (892, 370)
    pg.draw.line(c.screen, TRACE[bit], *incoming, 5)
    if out is None:
        for x in range(gate.right, 884, 21):
            c.box((x, 367, 13, 6), TRACE[None])
    else:
        pg.draw.line(c.screen, TRACE[out], *outgoing, 5)
    c.screen.blit(shape, gate)
    if age is not None and 0 <= age < .45:
        moving_bit(c.screen, incoming, bit, age / .45, size=8)
    if out is not None and age is not None and .45 <= age < .9:
        moving_bit(c.screen, outgoing, out, (age - .45) / .45, size=8)

    choose_enable = enable is not None and bit != enable
    control(c, FLIP, f"Flip {module.pins[0]}", partial(flip_pin, game, module, 1), "1",
            TILE if choose_enable else MINT, 31)
    draw_enable(game, module, enable, choose_enable)
    lamp = pixel_part(ordered_lamps(game.level)[0], (bool(out),), scale=4)
    c.screen.blit(lamp, lamp.get_rect(center=(1013, 537)))
    center(c, "Moon lamp on" if out else "Moon lamp off", (1013, 601), 27, WHITE)
