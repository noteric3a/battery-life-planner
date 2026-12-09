"""Shared slow-motion markers for the breadboard and its teaching diagrams."""

from bisect import bisect_left
from functools import cache, lru_cache
from itertools import accumulate, pairwise
from math import dist

import pygame as pg

YELLOW, CYAN, PURPLE = "#ffce29", "#40e9ff", "#ce8aff"
OUTLINE = {YELLOW: "#924808", CYAN: "#075383", PURPLE: "#59238c"}


@lru_cache(maxsize=512)
def arc_lengths(path):
    return tuple(accumulate((dist(a, b) for a, b in pairwise(path)), initial=0))


def along(path, lengths, distance):
    """Locate a point by distance so bends and resistor symbols don't change speed."""
    if distance <= 0:
        return 0, path[0]
    i = bisect_left(lengths, distance)
    f = (distance - lengths[i - 1]) / (lengths[i] - lengths[i - 1])
    pos = pg.Vector2(path[i - 1]).lerp(path[i], f)
    return i, (round(pos.x), round(pos.y))


@cache
def spark(color, radius=10):
    image = pg.Surface((39, 39), pg.SRCALPHA)
    rgb = pg.Color(color)[:3]
    for scale, alpha in ((1.9, 45), (1.5, 90), (1.2, 155)):
        pg.draw.circle(image, (*rgb, alpha), (19, 19), round(scale * radius))
    for r, ink in ((radius, OUTLINE[color]), (radius - 2, color), (radius // 2, "white")):
        pg.draw.circle(image, ink, (19, 19), r)
    return image


def pulse(screen, path, phase, color=YELLOW, *, steady=False, radius=7):
    """Trace a path once, or use a still direction marker for reduced motion."""
    if not steady and not 0 <= phase <= 1:
        return
    path = tuple(path)
    lengths = arc_lengths(path)
    if not lengths[-1]:
        return
    distance = lengths[-1] * (0.5 if steady else phase)
    i, head = along(path, lengths, distance)
    if steady:
        forward = (pg.Vector2(path[i]) - path[i - 1]).normalize()
        side = pg.Vector2(-forward.y, forward.x)
        for r, ink in ((radius + 2, OUTLINE[color]), (radius, color)):
            base = head - forward * r
            pg.draw.polygon(screen, ink, [head + forward * r, base + side * r, base - side * r])
        return
    for lag, size in ((4.4, 2), (2.9, 3), (1.5, 4)):
        if distance > lag * radius:
            _, pt = along(path, lengths, distance - lag * radius)
            pg.draw.circle(screen, color, pt, size)
            pg.draw.circle(screen, "white", pt, size - 1)
    image = spark(color, radius)
    screen.blit(image, image.get_rect(center=head))
