"""Short replies to a student's choice in a free circuit demonstration."""

from functools import cache
from math import pi, sin
from typing import NamedTuple

import pygame as pg

from battery_quest.common.console import MINT, WHITE
from battery_quest.island import island_elephant as elephant
from battery_quest.island.island_art import DEEP, EDGE, SEA, SUN, center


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


def show_thought(c, reaction, wide, age, *, bench=False):
    """Keep the reply beside the guide, clear of the circuit drawing and controls."""
    x, y = (185, 650) if wide else (231, 619)
    if bench:
        x, y = 163, 640
    if not c.reduced_motion and age < .36:
        y += round(6 * (1 - abs(age / .18 - 1)))
    for dx, dy, r in ((-25, 25, 5), (-36, 32, 3)):
        pg.draw.circle(c.screen, DEEP, (x + dx, y + dy), r + 2)
        pg.draw.circle(c.screen, "#bedfea", (x + dx, y + dy), r)
    image = thought(reaction.mark)
    c.screen.blit(image, image.get_rect(center=(x, y)))


def elephant_pose(c, demo, phase, caption, mark, large, *, point=False):
    """Use the same gestures and reserved space throughout the grove lessons."""
    x, floor, height = (559, 776, 54) if large else (313, 369, 138)
    motion = c.menu.motion(c, (demo, "elephant"), phase)
    age = c.animation_time - motion.start
    active = motion.origin != motion.target and not c.reduced_motion
    solved = mark == "bulb"
    lift = 0
    if mark == "?":
        speaking = active and age < .87 and int(age * 8) % 2 == 0
        pose = elephant.story_sprite(elephant.POINT, True, True, speaking)
        image = pg.transform.scale(pose, (round(pose.get_width() * height / pose.get_height()), height))
    elif solved and active and age < .56:
        lift = round(height * .14 * sin(pi * age / .56))
        image = elephant.sprite(elephant.LEAP, height)
    else:
        pose = elephant.POINT if solved or point else elephant.IDLE
        image = elephant.sprite(pose, height)
        if not c.reduced_motion:
            lift = round(2 * sin(4 * age))
    width = image.get_width() * 2 // 3
    pg.draw.ellipse(c.screen, "#071c32", (x - width // 2, floor - 4, width, 9))
    c.screen.blit(image, image.get_rect(midbottom=(x, floor - lift)))
    if large:
        badge = pg.Rect(640, 720, 227, 50)
        c.box(badge, SEA, MINT if solved else EDGE)
        center(c, caption, badge.center, 20, MINT if solved else WHITE)
    if mark:
        icon = thought(mark)
        if large:
            icon = pg.transform.scale(icon, (34, 34))
        at = (615, 735) if large else (470, 241)
        c.screen.blit(icon, icon.get_rect(center=at))
