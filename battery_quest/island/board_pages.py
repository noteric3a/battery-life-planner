"""Board navigation shared by the campaign and the Logic board."""

from functools import partial

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.island.island_art import EDGE, center


PREVIOUS = pg.Rect(736, 625, 35, 35)
NEXT = pg.Rect(844, 625, 35, 35)
ADD = pg.Rect(886, 625, 36, 35)
COUNT = pg.Rect(774, 625, 68, 35)
STEPS = {pg.K_PAGEUP: (-1, PREVIOUS), pg.K_PAGEDOWN: (1, NEXT)}


def step(g, direction):
    """Never treat a press on the last arrow as a request for a new board."""
    page = g.page + direction
    if 0 <= page < g.pages:
        g.set_page(page)
    else:
        g.page_edge = (g.page, g.pages, direction, g.c.animation_time)


def draw(g, tool):
    c = g.c
    pos = c.contact_pointer if c.keyboard_contact else c.pointer
    if g.pages > 1:
        for direction, box in STEPS.values():
            available = 0 <= g.page + direction < g.pages
            tool(box, "<" if direction < 0 else ">", partial(step, g, direction), muted=not available)
    c.button(ADD, "", lambda: g.set_page(g.pages), picture="plus")
    label = f"B{g.page + 1}/{g.pages}"
    x = COUNT.centerx
    if g.pages > 1:
        progress = c.menu.slide(c, "breadboard page", g.page / (g.pages - 1))
    if g.page_edge:
        page, total, direction, since = g.page_edge
        if (page, total) == (g.page, g.pages) and 0 <= c.animation_time - since < 1.1:
            label = "First" if direction < 0 else "Last"
            board_text.show(c, (COUNT.x, 626, COUNT.w, 18), label, GOLD, 16, centered=True)
            board_text.show(c, (COUNT.x, 644, COUNT.w, 16), f"B{page + 1}/{total}", WHITE, 15, centered=True)
            return
        g.page_edge = None
    if g.pages == 1:
        center(c, "Add board" if ADD.collidepoint(pos) else "Board 1", (x, 643), 16)
        return
    # The number is live immediately. Only its pointer glides between stops.
    board_text.show(c, (COUNT.x, COUNT.y, COUNT.w, 23), label, WHITE, 18, centered=True)
    if g.pages <= 8:
        for i in range(g.pages):
            offset = round(52 * i / (g.pages - 1))
            c.box((x - 28 + offset, 652, 5, 4), EDGE)
    else:
        c.box((x - 28, 652, 57, 4), EDGE)
    point = x - 26 + round(progress * 52)
    c.box((point - 5, 651, 11, 5), MINT)
    c.box((point - 2, 648, 5, 3), WHITE)
