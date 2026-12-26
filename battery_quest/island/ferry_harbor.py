"""A coastal map of the four actual ports in the Route counter."""

from functools import cache
from math import hypot, pi, sin

import pygame as pg

from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.island.island_art import DEEP, center


AREA = pg.Rect(620, 184, 567, 217)
ORIGIN = (621, 185)
ART_SIZE = (282, 107)
ARRIVAL = .46
BERTHS = ((81, 30), (200, 30), (81, 79), (200, 79))
LABELS = tuple(pg.Rect(ORIGIN[0] + x * 2, ORIGIN[1] + y * 2, 100, 31)
               for x, y in ((7, 38), (225, 38), (7, 89), (225, 89)))
NIGHT = "#182a40"
COAL = "#13273a"
SHINE = "#fff0bf"
CREAM = "#f7ce8b"
CORAL = "#ed8962"
MOSS = "#498879"
FOAM = "#8fced0"
BRASS = "#edb667"


def _shore(s, x, y, cliff=False):
    shadow, rim, top = ("#394a62", "#7c8581", "#b1a184") if cliff else ("#49867e", "#b59066", "#e9bc7d")
    pg.draw.polygon(s, "#347e88", ((x - 29, y - 4), (x - 17, y - 10), (x + 20, y - 8),
                                  (x + 30, y - 2), (x + 27, y + 3), (x + 10, y + 5),
                                  (x - 19, y + 4), (x - 28, y + 1)))
    pg.draw.polygon(s, shadow, ((x - 25, y - 4), (x - 14, y - 9), (x + 15, y - 8),
                               (x + 25, y - 3), (x + 24, y + 1), (x + 9, y + 3),
                               (x - 17, y + 2)))
    pg.draw.polygon(s, rim, ((x - 24, y - 4), (x - 13, y - 9), (x + 14, y - 8),
                            (x + 24, y - 4), (x + 9, y), (x - 14, y)))
    pg.draw.polygon(s, top, ((x - 19, y - 5), (x - 12, y - 9), (x + 12, y - 8),
                            (x + 17, y - 5), (x + 7, y - 2), (x - 12, y - 2)))
    s.fill(FOAM, (x - 23, y + 2, 7, 1))
    s.fill(FOAM, (x + 17, y + 1, 6, 1))


def _buoy(s, x, y):
    _shore(s, x - 3, y)
    for dx, dy, width, height in ((-22, -6, 8, 4), (13, -7, 7, 5), (19, -5, 4, 3)):
        s.fill("#577b74", (x + dx, y + dy, width, height))
        s.fill("#b6a57b", (x + dx + 1, y + dy, width - 2, 1))
    pg.draw.polygon(s, COAL, ((x - 13, y - 7), (x + 12, y - 7), (x + 10, y - 2), (x - 11, y - 2)))
    s.fill(CORAL, (x - 11, y - 7, 22, 3))
    s.fill(SHINE, (x - 8, y - 8, 16, 2))
    pg.draw.lines(s, COAL, False, ((x - 8, y - 8), (x - 4, y - 24), (x + 4, y - 24),
                                  (x + 8, y - 8)), 3)
    pg.draw.lines(s, "#b84e4f", False, ((x - 6, y - 9), (x - 3, y - 22), (x + 3, y - 22),
                                       (x + 6, y - 9)), 2)
    s.fill(CORAL, (x - 5, y - 17, 10, 3))
    s.fill(SHINE, (x - 4, y - 18, 8, 1))
    s.fill(COAL, (x - 5, y - 29, 10, 7))
    s.fill(BRASS, (x - 3, y - 28, 6, 4))
    s.fill(SHINE, (x - 1, y - 27, 3, 2))
    s.fill(COAL, (x - 2, y - 31, 5, 2))


def _lighthouse(s, x, y):
    _shore(s, x, y, cliff=True)
    pg.draw.polygon(s, COAL, ((x - 10, y - 5), (x - 7, y - 25), (x + 6, y - 25),
                            (x + 10, y - 5)))
    pg.draw.polygon(s, SHINE, ((x - 8, y - 6), (x - 5, y - 24), (x + 4, y - 24),
                             (x + 8, y - 6)))
    pg.draw.polygon(s, "#cda280", ((x + 1, y - 24), (x + 4, y - 24), (x + 7, y - 6),
                                  (x + 2, y - 6)))
    s.fill("#be5c5d", (x - 6, y - 19, 13, 4))
    s.fill(CORAL, (x - 5, y - 19, 10, 2))
    s.fill(COAL, (x - 8, y - 29, 16, 6))
    s.fill(BRASS, (x - 5, y - 28, 10, 4))
    s.fill(SHINE, (x - 4, y - 28, 3, 3))
    s.fill(COAL, (x, y - 29, 1, 6))
    pg.draw.polygon(s, COAL, ((x - 10, y - 29), (x, y - 35), (x + 10, y - 29)))
    pg.draw.polygon(s, "#d27668", ((x - 7, y - 30), (x, y - 34), (x + 6, y - 30)))
    s.fill(COAL, (x - 2, y - 11, 4, 6))


def _palm(s, x, y):
    _shore(s, x, y)
    s.fill(MOSS, (x - 12, y - 7, 24, 3))
    for dx, lift in ((-6, 26), (9, 20)):
        crown = (x + dx + 2, y - lift)
        pg.draw.lines(s, "#6f5146", False, ((x + dx - 4, y - 5), (x + dx - 2, y - 14), crown), 3)
        pg.draw.lines(s, "#d3a667", False, ((x + dx - 5, y - 5), (x + dx - 3, y - 14), crown))
        cx, cy = crown
        pg.draw.polygon(s, "#2d5e57", ((cx - 12, cy + 4), (cx - 9, cy - 2), (cx - 2, cy - 5),
                                      (cx + 3, cy - 5), (cx + 11, cy - 1), (cx + 14, cy + 4),
                                      (cx + 4, cy + 2), (cx + 2, cy + 6), (cx - 4, cy + 1)))
        pg.draw.lines(s, "#90bd79", False, ((cx - 10, cy + 1), (cx - 4, cy - 3), (cx + 2, cy - 4),
                                           (cx + 9, cy - 1)), 2)
        s.fill(CREAM, (cx - 1, cy, 2, 2))


def _boathouse(s, x, y):
    _shore(s, x, y, cliff=True)
    pg.draw.polygon(s, "#526b71", ((x - 23, y - 4), (x - 19, y - 12), (x - 13, y - 14),
                                   (x + 16, y - 12), (x + 22, y - 5), (x + 8, y - 1),
                                   (x - 9, y - 2)))
    s.fill("#a68d74", (x - 16, y - 8, 5, 4))
    s.fill("#a68d74", (x + 13, y - 9, 3, 5))
    s.fill(COAL, (x - 13, y - 24, 27, 15))
    s.fill("#8f785e", (x - 12, y - 23, 25, 13))
    s.fill("#e5b57c", (x - 11, y - 21, 22, 3))
    pg.draw.polygon(s, COAL, ((x - 18, y - 22), (x - 1, y - 35), (x + 17, y - 22)))
    pg.draw.polygon(s, "#aa5161", ((x - 15, y - 23), (x - 1, y - 33), (x + 14, y - 23)))
    pg.draw.line(s, CORAL, (x - 11, y - 25), (x - 1, y - 32), 2)
    s.fill(COAL, (x - 4, y - 18, 9, 9))
    s.fill("#39938e", (x - 2, y - 16, 5, 7))
    for dx in (-10, 7):
        s.fill(SHINE, (x + dx, y - 17, 4, 4))
    s.fill("#896b54", (x - 5, y - 8, 20, 2))
    s.fill(CORAL, (x - 4, y - 9, 7, 1))


def _piers(s):
    for i, (x, y) in enumerate(BERTHS):
        left = x - 26 if i % 2 == 0 else x + 7
        for post in (left + 3, left + 17):
            s.fill(COAL, (post, y - 6, 3, 13))
        s.fill(COAL, (left, y - 3, 20, 8))
        s.fill("#a26e58", (left, y - 3, 20, 5))
        s.fill(CREAM, (left, y - 3, 20, 1))
        for plank in range(4, 20, 4):
            s.fill("#73575a", (left + plank, y - 2, 1, 4))


@cache
def _coast():
    sea = pg.Surface(ART_SIZE)
    sea.fill("#20546c")
    for y, height, color in ((0, 14, "#274b65"), (14, 22, "#24596f"), (39, 34, "#22677d"),
                             (73, 34, "#215773"), (94, 13, "#214e68")):
        sea.fill(color, (0, y, ART_SIZE[0], height))
    for i in range(56):
        x, y = 3 + i * 37 % 266, 4 + i * 19 % 100
        sea.fill("#327184", (x, y, 5 + i % 7, 1))
        if i % 3 == 0:
            sea.fill("#478a95", (x + 2, y - 1, 3, 1))
    _piers(sea)
    _buoy(sea, 31, 34)
    _lighthouse(sea, 250, 36)
    _palm(sea, 31, 83)
    _boathouse(sea, 250, 86)
    return sea


@cache
def _hull(right):
    sprite = pg.Surface((28, 17), pg.SRCALPHA)
    pg.draw.polygon(sprite, COAL, ((0, 9), (27, 9), (25, 14), (21, 16), (5, 16), (2, 13)))
    pg.draw.polygon(sprite, "#b4585c", ((2, 10), (25, 10), (22, 14), (6, 14)))
    sprite.fill(CORAL, (3, 10, 20, 2))
    sprite.fill(SHINE, (4, 9, 20, 1))
    sprite.fill(COAL, (5, 4, 15, 6))
    sprite.fill(SHINE, (6, 4, 13, 5))
    sprite.fill("#458ba2", (7, 5, 4, 3))
    sprite.fill("#43879b", (13, 5, 4, 3))
    sprite.fill(CREAM, (4, 3, 17, 2))
    sprite.fill(COAL, (7, 1, 4, 3))
    sprite.fill(CORAL, (6, 0, 6, 1))
    sprite.set_at((23, 8), CREAM)
    return sprite if right else pg.transform.flip(sprite, True, False)


def _at(start, end, progress):
    x = round(start[0] + (end[0] - start[0]) * progress)
    y = round(start[1] + (end[1] - start[1]) * progress - 3 * sin(pi * progress))
    return x, y


def _ferry_position(current, leg, age):
    end = BERTHS[current]
    if leg is None or age is None or age >= ARRIVAL:
        return end, 1.0
    duration = max(0, age / ARRIVAL)
    progress = duration * duration * (3 - 2 * duration)
    return _at(BERTHS[leg[0]], end, progress), progress


def _last_leg(board):
    if board.action == "tick" and board.last_tick:
        old, new = board.last_tick
        if new == board.q and old != new:
            return old, new


def _wake(sea, start, end, progress, ferry):
    length = hypot(end[0] - start[0], end[1] - start[1])
    for distance in range(10, int(length * progress), 7):
        pos = _at(start, end, distance / length)
        sea.fill("#4e9ca8", (pos[0] - 1, pos[1] + 6, 3, 2))
        sea.set_at((pos[0], pos[1] + 6), FOAM)
    if 0 < progress < 1:
        x, y = ferry
        trail = -1 if end[0] >= start[0] else 1
        sea.fill(FOAM, (x + 10 * trail - 4, y + 5, 9, 1))
        sea.fill("#69acb8", (x + 13 * trail - 3, y + 8, 6, 1))


def _label(c, rect, port, current, visited):
    tint = GOLD if current else "#50768a"
    c.box(rect, NIGHT, tint)
    c.box((rect.left + 1, rect.bottom - 4, rect.width - 2, 3), "#243e52")
    center(c, f"{port:02b}", rect.center, 26, GOLD if current else WHITE, True)
    if current:
        x, y = rect.left + 12, rect.centery
        pg.draw.polygon(c.screen, GOLD, ((x, y - 6), (x + 6, y), (x, y + 6), (x - 6, y)))
    if visited:
        x, y = rect.right - 14, rect.centery
        pg.draw.lines(c.screen, MINT, False, ((x - 6, y), (x - 2, y + 4), (x + 5, y - 4)), 3)


def draw(c, board, age, visited):
    """Show the settled ports and replay only the crossing just clocked."""
    motion = None if c.reduced_motion else age
    sea = _coast().copy()
    if motion is not None:
        shift = round(3 * sin(motion * 4))
        for x, y in ((66, 15), (107, 15), (154, 23), (125, 49), (177, 59), (91, 61), (147, 93), (195, 99)):
            sea.fill("#4f8b9c", (x + shift, y, 6, 1))
            sea.fill("#41788c", (x + shift + 3, y + 1, 9, 1))
    leg = _last_leg(board)
    ferry, progress = _ferry_position(board.q, leg, motion)
    right = bool(board.q % 2)
    if leg:
        start, end = (BERTHS[i] for i in leg)
        _wake(sea, start, end, progress, ferry)
        if start[0] != end[0]:
            right = start[0] < end[0]
    sea.fill("#4e9ca8", (ferry[0] - 12, ferry[1] + 6, 25, 1))
    ship = _hull(right)
    sea.blit(ship, ship.get_rect(midbottom=(ferry[0], ferry[1] + 5)))

    c.box(AREA, DEEP, "#608793")
    c.screen.blit(pg.transform.scale_by(sea, 2), ORIGIN)
    for port, rect in enumerate(LABELS):
        _label(c, rect, port, port == board.q, port in visited)
