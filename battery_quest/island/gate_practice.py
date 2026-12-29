"""Tap individual practice inputs, with the real target row kept separate."""

from functools import partial

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE, font
from battery_quest.island.clock_art import control
from battery_quest.island.gate_display import TRACE, moving_bit
from battery_quest.island.guide_buttons import keycap
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_parts import ENABLED, lab_symbol
from battery_quest.island.island_pinout import PRINT, RUBY
from battery_quest.island.island_sheet import flip_pin, gate_copy_setup, next_inputs


RULES = {
    "AND": "Two 1s give a 1. Otherwise, 0.",
    "OR": "One or both inputs at 1 give a 1.",
    "XOR": "Different inputs give a 1.",
    "NAND": "Two 1s give a 0. Otherwise, 1.",
    "NOR": "Only two zeros give a 1.",
}


def row_label(game):
    """The goal table uses puzzle inputs, even if the gate's two leads are swapped."""
    example = game.sheet_return == "lesson"
    bits = game.example.bits if example else game.bits
    source = "Example" if example else "Board"
    return source + "   " + "   ".join(f"{pin}={bits[pin]}" for pin in game.level.inputs.split())


def target_heading(game):
    """Match the row's colored margin and leave room for both stored bits."""
    c = game.c
    label = row_label(game)
    left = min(911, 1182 - font(16).size(label)[0] - 24)
    title = "3    Targets" if left < 906 else "3    Target table"
    c.text(title, 742, 145, 15, RUBY, True)
    c.box((left, 138, 1182 - left, 33), "#ffebc0")
    c.box((left, 138, 5, 33), RUBY)
    center(c, label, ((left + 1187) // 2, 155), 16, PRINT)


def copy_rect(top):
    return pg.Rect(318, top - 58, 212, 52)


def next_rect(top):
    return pg.Rect(538, top - 58, 174, 52)


def middle(top):
    """The last 42 pixels are reserved for the rule, even with ten parts above us."""
    return (top + 704) // 2


def input_rects(top, module):
    """Put Enable in the second switch position on the single-input NOT."""
    y = middle(top)
    height = min(99, y - top - 12)
    first = pg.Rect(110, y - height - 5, 182, height)
    return (first,) if module.enable else (first, first.move(0, height + 10))


def enable_rect(top, module):
    first, = input_rects(top, module)
    return first.move(0, first.height + 10)


def draw_switch(game, rect, pin, key, value, mask):
    c, module = game.c, game.sheet_module
    c.game_button(rect, "", partial(flip_pin, game, module, mask), TILE)
    pressed = not c.reduced_motion and c.press_point and rect.collidepoint(c.press_point)
    y = rect.y + rect.h // 4 + board_buttons.face_depth(c.press_age if pressed else None)
    cap = keycap(key)
    c.screen.blit(cap, cap.get_rect(midleft=(rect.x + 10, y + 1)))
    center(c, pin, (rect.x + 70, y + 1), 21, WHITE, True)
    center(c, "In" if mask else "Enable", (rect.x + 133, y), 21, FOAM)

    y += rect.h * 9 // 20
    if not mask:
        text = "0 V   •   On" if value else "5 V   •   Off" if game.pin_enable_level == 1 else "Off"
        center(c, text, (rect.centerx, y), 23, MINT if value else GOLD)
        return
    track = pg.Rect(rect.x + 21, y - 16, 139, 32)
    pg.draw.rect(c.screen, DEEP, track, border_radius=6)
    x = track.x + 26 + round(c.menu.slide(c, ("gate bit", module, key), value * 87))
    pg.draw.rect(c.screen, TRACE[value], (x - 23, y - 14, 46, 28), border_radius=4)
    center(c, value, (x, y), 20, INK, True)


def draw_controls(game, top, module, count):
    c = game.c
    center(c, f"Try {module.op}", (200, top - 32), 23, RUBY, True)
    setup = gate_copy_setup(game, module)
    if setup and setup != (game.pin_setting, game.pin_enabled):
        control(c, copy_rect(top), "Copy inputs", game.copy_gate, "B", MINT, 24)
    else:
        label = "Same inputs" if setup else "Practice only"
        center(c, label, copy_rect(top).center, 23, PRINT)
    label = "Flip input" if module.enable else "Next input"
    control(c, next_rect(top), label, partial(next_inputs, game, module, count), size=24)


def draw_output(c, case, pin, output, age):
    """A disconnected output is neither a low nor a high voltage."""
    y = case.centery
    card = pg.Rect(526, y - 72, 174, 144)
    c.box(card, SEA, TRACE[output])
    center(c, f"{pin} out", (card.centerx, y - 48), 22, WHITE, True)
    center(c, "?" if output is None else output, card.center, 36, TRACE[output], True)
    if output is None:
        for x in range(case.right, card.left - 6, 14):
            c.box((x, y - 2, 8, 4), TRACE[None])
        caption = "No signal"
    else:
        path = case.midright, card.midleft
        pg.draw.lines(c.screen, TRACE[output], False, path, 5)
        if age is not None and .82 <= age < 1.45:
            moving_bit(c.screen, path, output, (age - .82) / .63, size=8)
        caption = "High   5 V" if output else "Low   0 V"
    center(c, caption, (card.centerx, y + 49), 24, WHITE)


def draw_gate(game, top, module, bits, output):
    """Compare a powered practice copy with the mounted gate without touching the wires."""
    c = game.c
    draw_controls(game, top, module, len(bits))
    c.box((98, top, 614, 746 - top), DEEP, EDGE)
    y = middle(top)
    age = None if c.reduced_motion else (game.now - game.pin_started) % 2
    glyph = pg.transform.scale_by(lab_symbol(module.op, output is not None), .5)
    case = glyph.get_rect(center=(405, y))
    for i, (rect, bit) in enumerate(zip(input_rects(top, module), bits, strict=True)):
        mask = 1 << (len(bits) - i - 1)
        draw_switch(game, rect, module.pins[i], str(i + 1), bit, mask)
        entry = y if module.enable else y - 12 + 24 * i
        path = (rect.midright, (320, rect.centery), (320, entry), (case.left, entry))
        pg.draw.lines(c.screen, TRACE[bit], False, path, 5)
        if age is not None and age < .63:
            moving_bit(c.screen, path, bit, age / .63, size=8)

    c.box((330, y - 82, 150, 34), "#ac3040")
    center(c, f"{module.power}    +5 V", (405, y - 65), 23, WHITE)
    if module.enable:
        rect = enable_rect(top, module)
        draw_switch(game, rect, module.enable, "E", game.pin_enabled, 0)
        if game.pin_enabled:
            path = (rect.midright, (320, rect.centery), (320, y + 62), (405, y + 62), case.midbottom)
            pg.draw.lines(c.screen, TRACE[0], False, path, 4)
            pg.draw.rect(c.screen, ENABLED, case.inflate(16, 14), 4, border_radius=7)
            rule = "Enabled • 0 becomes 1, 1 becomes 0"
        else:
            rule = "Disabled • No signal at the output"
    else:
        c.box((330, y + 48, 150, 34), "#205383")
        center(c, f"{module.ground}    0 V", (405, y + 65), 23, WHITE)
        rule = RULES[module.op]
    c.screen.blit(glyph, case)
    if age is not None and .63 <= age < .82 and output is not None:
        pg.draw.rect(c.screen, TRACE[output], case.inflate(22, 20), 3, border_radius=6)
    draw_output(c, case, module.pins[-1], output, age)
    c.box((100, 704, 610, 40), SEA)
    center(c, rule, (405, 724), 25, SUN if output is None else MINT)
