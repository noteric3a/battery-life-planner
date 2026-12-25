"""Twenty tiny circuit illustrations for the meter map and the lab bench."""

from functools import cache
from math import sin, tau

import pygame as pg

from battery_quest.common.console import MINT, WHITE
from battery_quest.island.island_art import SUN
from battery_quest.meter_bay.rooftop import CYAN, NIGHT, PINK


@cache
def badge(number):
    """Use both diagram shape and chapter color to identify each measurement."""
    s = pg.Surface((20, 20))
    s.fill(NIGHT)
    accent = (MINT, SUN, PINK, CYAN)[(number - 1) // 5]
    pg.draw.rect(s, accent, s.get_rect(), 1)

    def line(*pts, color=WHITE):
        pg.draw.lines(s, color, False, pts)

    def node(x, y):
        s.fill(accent, (x-1, y-1, 3, 3))

    if number <= 2:
        for j, x in enumerate((5, 14)):
            ink = "#ff716a" if j == number - 1 else CYAN
            s.fill(ink, (x - 1, 9, 3, 7))
            s.fill(ink, (x - 2, 5, 5, 1))
            if ink != CYAN:
                s.fill(ink, (x, 3, 1, 5))
        if number == 2:
            line((5, 17), (14, 8))
            line((14, 17), (5, 8))
    elif number <= 5:
        line((7, 2), (7, 17))
        for y in (4, 11):
            s.fill(accent, (5, y, 5, 5))
            s.fill(NIGHT, (6, y + 1, 3, 3))
        if number == 3:
            line((7, 10), (15, 10))
        elif number == 4:
            line((7, 3), (14, 3), (14, 10), (7, 10))
        else:
            line((12, 3), (16, 7), (12, 11), color=PINK)
            line((10, 5), (12, 7), (10, 9), color=PINK)
    elif number == 6:
        pg.draw.circle(s, accent, (10, 10), 7, 2)
        s.fill(NIGHT, (7, 2, 6, 5))
        s.fill(WHITE, (9, 3, 2, 7))
        line((4, 16), (16, 4), color=PINK)
    elif number <= 10:
        if number in (8, 9):
            pg.draw.rect(s, WHITE, (5, 6, 10, 9), 1)
            for y in (6, 14):
                s.fill(accent, (7, y - 1, 6, 3))
            if number == 9:
                line((2, 10), (5, 10))
                node(3, 10)
        else:
            line((2, 10), (17, 10))
            for x in (3, 11):
                s.fill(accent, (x, 8, 6, 5))
                s.fill("#cc7754", (x+2, 8, 1, 5))
            if number == 10:
                line((8, 5), (8, 3), (12, 3), (12, 5), (10, 6), (10, 7))
                s.set_at((10, 9), WHITE)
    elif number <= 15:
        line((4, 5), (4, 15), (15, 15), (15, 5))
        if number in (11, 12):
            node(4, 5)
            node(15, 5)
            line((4, 5), (11, 2 if number == 12 else 5), color=CYAN)
        else:
            line((4, 5), (15, 5))
            if number >= 14:
                line((10, 5), (10, 15), color=accent)
        if number == 15:
            pg.draw.polygon(s, SUN, ((11, 2), (6, 10), (10, 10), (8, 17), (14, 8), (11, 8)))
        else:
            x = 10 if number == 14 else 4 if number == 13 else 15
            dy = -3 if number == 13 else 3
            line((x - 3, 10), (x, 10 + dy), (x + 3, 10), color=accent)
    else:
        for x in (5, 10, 15):
            line((x, 2), (x, 17), color="#34436a")
        line((2, 10), (17, 10), color="#536b93")
        cycles = (1, 2, 4, 1, 1)[number - 16]
        amplitude = (6, 5, 2, 6, 2)[number - 16]
        for gain in ([.5, 1] if number == 19 else [1]):
            points = [(x+2, 10 - round(amplitude*gain*sin(tau*x*cycles/15))) for x in range(16)]
            line(*points, color=accent if gain == 1 else PINK)
        if number == 20:
            line((3, 4), (9, 4), (15, 8), color=SUN)
    return pg.transform.scale_by(s, 2)
