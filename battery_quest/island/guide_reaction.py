"""Short replies to a student's choice in a free circuit demonstration."""

from functools import cache
from typing import NamedTuple

import pygame as pg

from battery_quest.island.island_art import DEEP, SUN


class Reaction(NamedTuple):
    line: str
    mark: str = "bulb"


GLYPHS = {
    "bulb": ("...www...", "..wgggw..", ".wgggggw.", ".wgwwggw.", ".wgggggw.",
             "..wgggw..", "...wgw...", "...ttt...", "....t...."),
    "?": ("..ttttt..", ".ttwwwtt.", ".tt...tt.", ".....ttt.", "....ttt..",
          "...ttt...", ".........", "...tt....", "...tt...."),
    "!": ("...rrr...", "...rwr...", "...rrr...", "...rrr...", "...rrr...",
          "....r....", ".........", "...rrr...", "...rrr..."),
}


@cache
def thought(mark):
    """Draw at a single pixel scale before enlarging the steps and outline."""
    image = pg.Surface((17, 17), pg.SRCALPHA)
    pg.draw.circle(image, DEEP, (8, 8), 8)
    pg.draw.circle(image, "#bedfea", (8, 8), 8, 1)
    inks = {"w": "#fffcec", "t": "#81e9ff", "g": SUN, "r": "#ff9477"}
    for y, row in enumerate(GLYPHS[mark]):
        for x, pixel in enumerate(row):
            if pixel in inks:
                image.set_at((x + 4, y + 4), inks[pixel])
    return pg.transform.scale_by(image, 3)


def show_thought(c, reaction, wide, age):
    """Keep the reply beside the guide, clear of the circuit drawing and controls."""
    x = 123 if wide else 231
    y = 648 if wide else 594
    if not c.reduced_motion and age < .36:
        y += round(6 * (1 - abs(age / .18 - 1)))
    for dx, dy, r in ((-25, 25, 5), (-36, 32, 3)):
        pg.draw.circle(c.screen, DEEP, (x + dx, y + dy), r + 2)
        pg.draw.circle(c.screen, "#bedfea", (x + dx, y + dy), r)
    image = thought(reaction.mark)
    c.screen.blit(image, image.get_rect(center=(x, y)))
