"""Tap individual practice inputs, with the real target row kept separate."""

from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE, font
from battery_quest.island.gate_display import TRACE, moving_bit
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_parts import CHIP_COLORS, ENABLED, symbol
from battery_quest.island.island_pinout import PRINT, RUBY
from battery_quest.island.island_sheet import flip_pin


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


def height(top):
    return min(236, 699 - top)


def input_rects(top, module):
    """Leave room below the diagram for its rule even on the longest part lists."""
    h = height(top)
    middle = top + h // 2
    half = min(31, (h - 76) // 4)
    offsets = (0,) if module.enable else (-half - 5, half + 5)
    return tuple(pg.Rect(110, middle + offset - half, 110, 2 * half) for offset in offsets)


def draw_gate(game, top, module, bits, output):
    """Explain a powered, isolated part. Only practice state changes when tapped."""
    c = game.c
    h = height(top)
    y = top + h // 2
    name = module.op
    c.box((98, top, 355, h), DEEP, EDGE)
    c.box((99, top + 1, 353, 30), SEA)
    center(c, "Tap input", (165, top + 16), 17, WHITE)
    center(c, name, (286, top + 17), 16, CHIP_COLORS[name], True)
    center(c, "Output", (404, top + 16), 17, WHITE)
    age = None if c.reduced_motion else (game.now - game.pin_started) % 2
    glyph = pg.transform.scale_by(symbol(name), 5)
    case = glyph.get_rect(center=(286, y))
    for i, (rect, bit) in enumerate(zip(input_rects(top, module), bits, strict=True)):
        mask = 1 << (len(bits) - i - 1)
        c.button(rect, "", partial(flip_pin, game, module, mask), GOLD if bit else TILE)
        center(c, module.pins[i], (rect.x + 29, rect.centery), 18, INK if bit else WHITE)
        track = rect.move(55, 0)
        c.box((track.x, track.centery - 15, 46, 30), DEEP, EDGE)
        x = round(c.menu.slide(c, ("gate bit", module, i), track.x + 14 + 18 * bit))
        c.box((x - 11, track.centery - 12, 22, 24), TRACE[bit])
        center(c, bit, (x, track.centery + 1), 16, INK, True)
        entry = y if module.enable else y - 10 + 20 * i
        path = (rect.midright, (234, rect.centery), (234, entry), (case.left, entry))
        pg.draw.lines(c.screen, TRACE[bit], False, path, 4)
        if age is not None and age < .63:
            moving_bit(c.screen, path, bit, age / .63, size=5)
    if module.enable:
        # A low enable turns on this particular inverter. A disabled output is unknown.
        if game.pin_enabled:
            pg.draw.rect(c.screen, ENABLED, case.inflate(12, 10), 3, border_radius=6)
        else:
            glyph.set_alpha(100)
    c.screen.blit(glyph, case)
    if age is not None and .63 <= age < .82 and output is not None:
        pg.draw.rect(c.screen, TRACE[output], case.inflate(18, 16), 2, border_radius=6)
    color = TRACE[output]
    indicator = pg.Rect(360, y - 26, 81, 52)
    c.box(indicator, SEA, color)
    center(c, module.pins[-1], (indicator.centerx, y - 12), 17)
    center(c, "?" if output is None else output, (indicator.centerx, y + 12), 19, color, True)
    path = (case.midright, indicator.midleft)
    if output is None:
        for x in range(case.right, indicator.left - 4, 10):
            c.box((x, y - 2, 6, 4), color)
    else:
        pg.draw.line(c.screen, color, *path, 4)
        if age is not None and .82 <= age < 1.45:
            moving_bit(c.screen, path, output, (age - .82) / .63, size=5)
    if module.enable:
        rule = "Enabled • 0 becomes 1, 1 becomes 0" if game.pin_enabled else "Disabled • No signal at the output"
    else:
        rule = RULES[name]
    c.box((99, top + h - 30, 353, 29), SEA)
    center(c, rule, (276, top + h - 16), 16, SUN if output is None else MINT)
    # The introductory boards leave enough room to connect supply names to rail colors.
    if h >= 220:
        for i, (name, label) in enumerate(((module.power, "5 V"), (module.enable or module.ground, "0 V"))):
            x, cy = 526 + i * 126, top + 202
            ink = "#b63548" if not i else "#1e66a0"
            if i and module.enable and not game.pin_enabled:
                ink, label = TILE, "off"
            c.box((x - 59, cy - 18, 117, 36), ink)
            center(c, f"{name}   {label}", (x, cy), 17)
        if module.enable:
            center(c, "0 V at EN turns this gate on.", (589, top + 164), 16, PRINT)
