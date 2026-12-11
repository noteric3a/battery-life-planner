"""World scenery for the campaign maps, stories, transitions and lessons."""

from functools import cache
from typing import NamedTuple

import pygame as pg

from battery_quest.common.console import SIZE, brass_corners
from battery_quest.island.island_art import DEEP, SEA, region_image


class Coast(NamedTuple):
    """Select a region's palette and map crop for the lesson backdrop."""

    name: str
    accent: str
    shore: tuple


PIER = Coast("The Pier", "#78e7c3", (0, 336, 562, 345))
LAGOON = Coast("Logic Grove", "#a0efa1", (0, 0, 946, 714))
COVE = Coast("Clockwork Hall", "#ffb1bf", (0, 0, 946, 714))
POINT = Coast("Memory Stage", "#cfbaff", (0, 0, 564, 346))
BAY = Coast("Meter Bay", "#87d4ff", (0, 0, 946, 714))
WORLD_COASTS = (PIER, LAGOON, COVE, BAY)


def landscape(coast):
    """Keep maps, lessons and stories in the same world, including both theater chapters."""
    if coast == BAY:
        from battery_quest.meter_bay.rooftop import skyline

        return skyline((946, 714))
    return region_image(0 if coast == PIER else 1 if coast == LAGOON else 2)


@cache
def foreground(coast):
    """Give the guide a grassy ledge, a row of stage lights or the original dock."""
    if coast == PIER:
        return pier()
    if coast == BAY:
        # The rooftop image already has a floor.
        return pg.Surface((320, 196), pg.SRCALPHA)
    floor = pg.Surface((320, 196), pg.SRCALPHA)
    if coast == LAGOON:
        floor.fill("#382538", (0, 157, 320, 39))
        for x in range(0, 320, 4):
            edge = 155 + (x * 13 % 11) // 3
            floor.fill("#4d803b", (x, edge, 4, 12 + x % 5))
            floor.fill("#abce53", (x, edge, 4, 4))
            floor.fill("#24553b", (x, edge + 7, 4, 3 + x % 7))
            if x % 28 == 0:
                floor.fill("#82bd54", (x, edge - 6, 2, 7))
                floor.fill("#ff7984", (x - 2, edge - 8, 6, 4))
                floor.fill("#ffec9c", (x, edge - 8, 2, 3))
    else:
        floor.fill("#451c42", (0, 158, 320, 38))
        for y, ink in ((158, "#ffcb88"), (161, "#ab574c"), (169, "#d18864")):
            floor.fill(ink, (0, y, 320, 3))
        for x in range(0, 320, 20):
            floor.fill("#85294b", (x, 172, 15, 24))
            floor.fill("#ff9653", (x + 3, 165, 6, 4))
            floor.fill("#fff6aa", (x + 4, 164, 4, 4))
    return floor


@cache
def seascape(coast):
    """Keep the surrounding map dim so attention stays on the lesson."""
    image = pg.transform.scale(landscape(coast).subsurface(coast.shore), SIZE)
    image.fill("#476181", special_flags=pg.BLEND_RGB_MULT)
    return image


def lesson_frame(c, bounds, coast):
    """Inset the lesson in a dark blue panel with little brass corner fittings."""
    r = pg.Rect(bounds)
    c.box(r.move(0, 7).inflate(10, 10), "#081725")
    c.box(r.inflate(10, 10), DEEP)
    c.box(r, SEA, coast.accent)
    c.box((r.left + 1, r.top + 1, r.width - 2, 4), coast.accent)
    brass_corners(c.screen, r, 21)


@cache
def pier():
    """The wooden pier shared by the story and the smaller guide portraits."""
    pier = pg.Surface((320, 196), pg.SRCALPHA)
    for x in range(-10, 320, 60):
        pg.draw.lines(
            pier, "#503941", False, [(x + 4, 139), (x + 25, 147), (x + 38, 147), (x + 65, 139)], 3
        )
        pg.draw.lines(
            pier, "#dabe8a", False, [(x + 4, 138), (x + 25, 146), (x + 38, 146), (x + 65, 138)], 1
        )
        pier.fill("#342739", (x, 132, 10, 31))
        pier.fill("#835040", (x + 1, 134, 7, 29))
        pier.fill("#d88a54", (x + 2, 135, 2, 27))
        pier.fill("#efc581", (x + 1, 133, 8, 2))
        for y in (137, 140):
            pier.fill("#dabc8f", (x - 1, y, 12, 2))
    pier.fill("#392c3d", (0, 156, 320, 40))
    for row in range(3):
        y = 157 + row * 13
        for i in range(-1, 6):
            x = 65 * i + row * 26
            pier.fill(("#92523b", "#ac6642", "#945536")[(i + row) % 3], (x, y, 64, 12))
            pier.fill("#e4a063", (x, y, 64, 2))
            pier.fill("#743e30", (x + 11, y + 7, 24, 1))
            for d in (3, 58):
                pier.fill("#472f32", (x + d, y + 5, 2, 2))
                pier.fill("#cf996d", (x + d, y + 5, 1, 1))
    return pier
