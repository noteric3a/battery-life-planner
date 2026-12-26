"""The selector lesson's two-position Mini datasheet."""

import pygame as pg

from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.island import selector_xray
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, center
from battery_quest.island.island_pinout import PAPER, PRINT, RUBY
from battery_quest.island.route_guide import symbol

BACK = pg.Rect(1031, 44, 150, 39)


def example(c, card, select):
    """Hold A at 1 and B at 0 so only the selected route changes."""
    x, y = card.centerx, card.y + 228
    c.box(card.move(4, 6), "#cbc2a7")
    c.box(card, DEEP, EDGE)
    c.box((card.x + 2, card.y + 2, card.w - 4, 70), SEA)
    center(c, f"C = {select} picks {'AB'[select]}", (x, card.y + 38), 26, GOLD, True)
    center(c, "Inputs", (card.x + 70, y - 83), 22, FOAM)
    for index, (pin, value) in enumerate((("A", 1), ("B", 0))):
        row_y = y - 40 + index * 80
        active = index == select
        ink = GOLD if active else "#7794a6"
        tag = pg.Rect(card.x + 24, row_y - 24, 92, 48)
        pg.draw.line(c.screen, ink, tag.midright, (x - 73, row_y), 5)
        c.box(tag, SEA, ink)
        center(c, f"{pin} = {value}", tag.center, 27, GOLD if active else FOAM)

    source = pg.Rect(x - 99, y + 113, 198, 49)
    pg.draw.line(c.screen, MINT, (x, y + 64), source.midtop, 4)
    c.box(source, SEA, MINT)
    center(c, f"Selector C = {select}", source.center, 24, MINT)

    out = pg.Rect(card.right - 118, y - 25, 94, 50)
    pg.draw.line(c.screen, GOLD, (x + 73, y), out.midleft, 5)
    pg.draw.polygon(c.screen, GOLD, ((out.left - 15, y - 8), out.midleft, (out.left - 15, y + 8)))
    c.box(out, SEA, GOLD)
    center(c, "Output", (out.centerx, y - 52), 22, FOAM)
    center(c, f"L = {1 - select}", out.center, 27, GOLD)
    scan = selector_xray.reveal(c, ("selector key", select), x, y)
    if scan is None:
        symbol(c, x, y, select)
    else:
        bits = (1, 0, select)
        selector_xray.draw(c, x, y, bits, selector_xray.example(*bits), scan, scan, paper=True)


def draw(game):
    c = game.c
    c.board_buttons = True
    c.box((65, 22, 1150, 740), PAPER)
    c.box((65, 22, 1150, 8), RUBY)
    c.button(BACK, "Back [Esc]", game.back, picture="back")
    c.text("Selector reference", 104, 87, 28, PRINT, True)
    c.text("A and B carry values. C chooses which one reaches L.", 105, 146, 26, PRINT)
    c.box((105, 193, 1070, 3), RUBY)
    example(c, pg.Rect(105, 225, 520, 443), 0)
    example(c, pg.Rect(655, 225, 520, 443), 1)
    center(c, "Hover over a selector to see its gates. Gold follows the chosen input, even at 0.",
           (640, 713), 23, PRINT)
