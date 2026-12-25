"""Starter choices for an empty battery workbench."""

import pygame as pg

from battery_quest.common.button_art import icon
from battery_quest.common.console import BG, GOLD, INK, LINE, MINT, MUTED, PANEL, TILE, WHITE, font
from battery_quest.common.menu_motion import ease


def center(c, title, x, y, size, ink, *, pixel=False):
    c.text(title, x - font(size, pixel).size(title)[0] // 2, y, size, ink, pixel)


def miniature(c, center_x, top, powered, phase):
    """Seat two jumpers from the supply while keeping both rail colors readable."""
    left = center_x - (54 if powered else 80)
    y = top + round(9 * (1 - phase))
    c.box((left - 4, y - 4, 168, 100), INK)
    c.box((left, y, 160, 88), "#eae8dd")
    c.box((left, y, 160, 4), WHITE)
    c.box((left, y + 88, 160, 4), "#8e9997")
    c.box((left, y + 41, 160, 7), "#acb4b1")
    for row in (18, 30, 53, 65):
        for col in range(12):
            x = left + 10 + 12 * col
            c.box((x, y + row, 7, 7), "#bcbbaf")
            c.box((x, y + row, 5, 5), INK)
    if powered:
        cell = pg.transform.scale_by(icon("battery"), 2)
        c.screen.blit(cell, cell.get_rect(center=(left - 50, y + 44)))
    for row, color, direction in ((8, "#e65949", 1), (76, "#367db7", -1)):
        cy = y + row
        c.box((left + 8, cy, 144, 4), color)
        if powered:
            plug = left - 22 + round(34 * phase)
            path = ((left - 50, cy + 15 * direction), (left - 50, cy + 1), (plug, cy + 1))
            pg.draw.lines(c.screen, INK, False, path, 9)
            pg.draw.lines(c.screen, color, False, path, 5)
            c.box((plug - 5, cy - 4, 11, 11), INK)
            c.box((plug - 2, cy - 1, 5, 5), GOLD)


def draw(c, bench, center_point):
    """Stay inside the common area of the large and docked board."""
    x, y = center_point
    c.box(bench.viewport, BG)
    phase = 1 if c.reduced_motion else ease(c.animation_time - bench.motion.started, .32)
    center(c, "Choose a breadboard", x, y-155, 19, WHITE, pixel=True)
    app = bench.app
    picking = app.planner and app.planner.panels and app.planner.library.index is not None
    searching = app.search.is_focused
    for powered, label, hint, action in (
        (True, "Powered" if picking or searching else "Powered [Enter]",
         "Top rails connected to power", bench.starter_board),
        (False, "Blank" if searching else "Blank [+]", "Connect the power leads yourself", bench.add_board),
    ):
        mid = x - 160 if powered else x + 160
        key = pg.Rect(mid - 131, y + 40, 262, 44)
        c.box((mid - 151, y - 108, 302, 215), PANEL, GOLD if key.collidepoint(c.pointer) else LINE)
        miniature(c, mid, y - 90, powered, phase)
        center(c, hint, mid, y + 13, 15, WHITE)
        c.button(key, label, action, MINT if powered else TILE, INK if powered else WHITE,
                 picture="bolt" if powered else "board")
    hint = ("Choose a board, then place your part. Esc puts the part away." if bench.armed else
            "Ctrl+Z restores the removed board." if bench.app.edits.past else
            "You can add more boards while you build.")
    center(c, hint, x, y + 126, 15, MUTED)
