"""Give the one actionable task a raised face and mark progress on the same row."""

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.island.island_art import DEEP, EDGE, SUN


def draw(g, rect, index, done, *, enabled=True):
    """Animate the cursor and check within the fixed target used by both board layouts."""
    c = g.c
    ready = enabled and index == done and g.mode == "play"
    key = g.number, index
    hot = c.menu.slide(c, ("task arrow", key), int(ready and rect.collidepoint(g.pointer)))
    checked = c.menu.motion(c, ("task clear", key), int(index < done), .25).value(c.animation_time)
    x, y = rect.left + 5, rect.centery - 8
    if ready:
        # The small tests share a 22-pixel row. Keep the lower lip inside the row.
        board_buttons.step(c.screen, rect, "#061626", 2)
        board_buttons.step(c.screen, rect.inflate(-2, -3).move(0, -1), "#346588" if hot else "#264f72", 2)
        c.box((rect.x + 3, rect.top, rect.w - 6, 1), SUN if hot else "#81b3cc")
        c.box((rect.x + 3, rect.bottom - 2, rect.w - 6, 2), "#0a213b")
        c.box((rect.x + 1, rect.top + 2, 2, rect.h - 5), "#689abd")
        c.box((rect.x + 4, rect.top + 1, 8, 2), "#c9f5ff")
        if 0 < hot < 1:
            c.box((x + round((rect.w - 24) * hot), rect.y + 1, 14, 2), WHITE)
        x += 1 + round(4 * hot)
        for j, span in enumerate((14, 10, 6, 2)):
            pos = (x + j * 3, rect.centery - span // 2)
            c.box((*pos, 3, span + 2), "#714326")
            c.box((*pos, 3, span), SUN if hot else GOLD)
        c.box((x, y + 1, 3, 3), WHITE)
        return
    cell = pg.Rect(x, y, 17, 17)
    if index >= done:
        board_buttons.step(c.screen, cell, SUN if index == done else EDGE, 2)
        board_buttons.step(c.screen, cell.inflate(-4, -4), DEEP, 2)
        return
    board_buttons.step(c.screen, cell, MINT, 2)
    ticks = ((3, 7), (5, 9), (7, 11), (9, 9), (11, 7), (13, 5))
    for dx, dy in ticks[:1 + round(5 * checked)]:
        c.box((x + dx - 1, y + dy - 1, 3, 3), INK)
    if checked < 1:
        c.box((x + round(14 * checked), y, 3, 2), WHITE)
