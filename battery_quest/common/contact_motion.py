"""Draw short, two-ended edit marks shared by the two breadboard editors."""

from bisect import bisect_left
from functools import lru_cache
from itertools import accumulate, pairwise
from math import dist

import pygame as pg

from battery_quest.common.console import GOLD, WHITE

DEEP = "#0b2136"


@lru_cache(maxsize=512)
def arc_lengths(path):
    """Accumulate distance at each bend so charge moves uniformly along a path."""
    return tuple(accumulate((dist(a, b) for a, b in pairwise(path)), initial=0))


def along(path, lengths, distance):
    """Locate a point by distance so bends and resistor symbols don't change speed."""
    if distance <= 0:
        return 0, path[0]
    i = bisect_left(lengths, distance)
    f = (distance - lengths[i - 1]) / (lengths[i] - lengths[i - 1])
    pos = pg.Vector2(path[i - 1]).lerp(path[i], f)
    return i, (round(pos.x), round(pos.y))


def draw_retraction(screen, path, phase):
    """Pull the two copper tips inward along the old bends, behind any live wires."""
    lengths = arc_lengths(path)
    distance = lengths[-1]
    if distance < 2:
        return
    inset = distance * (.06 + .44 * (1 - (1 - phase) ** 2))
    i, a = along(path, lengths, inset)
    j, b = along(path, lengths, distance - inset)
    # Leave every socket visibly disconnected from the first frame.
    points = (a, *path[i:j], b)
    pg.draw.lines(screen, "#807767", False, points, 5)
    pg.draw.lines(screen, "#e6c18b", False, points, 3)
    radius = 3 if phase < .68 else 2
    for x, y in (a, b):
        plug = pg.Rect(x - radius, y - radius, 2 * radius + 1, 2 * radius + 1)
        pg.draw.rect(screen, DEEP, plug.inflate(2, 2))
        pg.draw.rect(screen, GOLD, plug)


def draw_contacts(screen, phase, frames, paths):
    """Draw corners and glints in the caller's coordinate space."""
    for path in paths:
        # Move from the middle to BOTH ends. This is an edit, not current.
        lengths = arc_lengths(path)
        for side in (-1, 1):
            _, pos = along(path, lengths, lengths[-1] * (.5 + side * phase / 2))
            pg.draw.rect(screen, WHITE, (pos[0] - 2, pos[1] - 2, 5, 5))
    for rect, ink, lift in frames:
        pad = 2 + round(10 * (phase if lift else (1 - phase) ** 2))
        box = rect.inflate(2 * pad, 2 * pad)
        length = 2 + round(5 * min(1, (1 - phase) * 3))
        for x, dx in ((box.left, length), (box.right, -length)):
            for y, dy in ((box.top, length), (box.bottom, -length)):
                points = ((x + dx, y), (x, y), (x, y + dy))
                pg.draw.lines(screen, WHITE if ink == DEEP else DEEP, False, points, 4)
                pg.draw.lines(screen, ink, False, points, 2)
