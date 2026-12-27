"""A loose pair of markers on a power-off cutaway of the upper rows."""

import pygame as pg

from battery_quest.common.console import GOLD, INK, WHITE
from battery_quest.common.wiring import TOP_MINUS, TOP_PLUS, hole, strip
from battery_quest.island import island_board as board
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import center


# Pitches 5 and 7 straddle a missing socket, not a break in this board's metal.
FIXED = hole(0, 4, TOP_PLUS)
ENDS = tuple(hole(0, 6, row) for row in (TOP_PLUS, TOP_MINUS, 0))
AQUA = "#42cecc"
METAL = "#c4a87c"


def socket(h):
    _, _, col, row = h
    y = 220 + 66 * (row - TOP_PLUS) if row < 0 else 358 + 34 * row
    return 244 + 46 * col, y


CONTACTS = tuple(pg.Rect(socket(h), (1, 1)).inflate(58, 58) for h in ENDS)


def reply(choice, found):
    if choice == 0:
        return Reaction("See the blank? On this board the metal runs right under it.", "!")
    if choice == 1:
        line = "The + and − rows are separate. A wire can join them."
    else:
        line = "These five holes have their own strip."
    if len(found) == 2:
        return Reaction(f"{line} You found both spots!")
    return Reaction(f"{line} Find one more spot.", "?")


def star(c, pos):
    """Use the same fixed marker in the cutaway and in the result."""
    x, y = pos
    pg.draw.circle(c.screen, INK, pos, 25)
    pg.draw.circle(c.screen, AQUA, pos, 21)
    points = ((0, -16), (5, -5), (17, -5), (8, 3), (10, 15),
              (0, 9), (-10, 15), (-8, 3), (-17, -5), (-5, -5))
    pg.draw.polygon(c.screen, INK, [(x + dx, y + dy) for dx, dy in points])


def cutaway(c, active):
    """Trace continuous metal behind the missing rail sockets. No jumper or current."""
    for row, ink in ((TOP_PLUS, "#c53031"), (TOP_MINUS, "#1669ac")):
        start = hole(0, 0, row)
        _, y = socket(start)
        fill = AQUA if row == TOP_PLUS else GOLD if strip(start) == active else METAL
        c.box((168, y - 4, 31, 8), ink)
        if row == TOP_PLUS:
            c.box((180, y - 15, 8, 31), ink)
        c.box((218, y - 25, 511, 6), ink)
        c.box((218, y - 15, 511, 31), "#86745c")
        c.box((220, y - 13, 507, 27), fill)
        c.box((220, y - 13, 507, 4), WHITE)
        for col in board.RAIL_COLUMNS:
            if col < 11:
                pad(c, socket(hole(0, col, row)))
    c.box((154, 318, 584, 4), "#cfcabc")
    c.box((154, 322, 584, 4), WHITE)
    for row, name in enumerate("ABCDE"):
        center(c, name, (183, socket(hole(0, 0, row))[1]), 21, INK, True)
    for col in range(11):
        top = hole(0, col, 0)
        x, y = socket(top)
        c.box((x - 15, y - 15, 31, 167), "#86745c")
        c.box((x - 13, y - 13, 27, 163), GOLD if strip(top) == active else METAL)
        c.box((x - 13, y - 13, 4, 163), "#ffebb8")
        for row in range(5):
            pad(c, socket(hole(0, col, row)))
    star(c, socket(FIXED))
    if active == strip(FIXED):
        # Point at the continuous metal in the space between groups of five.
        x, y = socket(hole(0, 5, TOP_PLUS))
        for side in (-1, 1):
            pg.draw.polygon(c.screen, INK, ((x - 13, y + side * 35),
                                            (x + 13, y + side * 35),
                                            (x, y + side * 19)))


def pad(c, pos):
    x, y = pos
    c.box((x - 9, y - 8, 19, 19), "#ffeabe")
    c.box((x - 9, y - 9, 19, 17), "#796444")
    c.box((x - 7, y - 7, 15, 14), INK)
