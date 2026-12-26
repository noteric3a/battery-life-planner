"""Pip's pocket demonstrations. All examples are independent of the player's boards."""

import pygame as pg

from battery_quest.common.console import INK, MINT, WHITE
from battery_quest.common.menu_motion import ease
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, wrap
from battery_quest.island.workshop_digit import MINI_BARS, SEGMENTS
from battery_quest.meter_bay.bench_instruments import DIGITS


BUBBLE = pg.Rect(209, 588, 752, 161)
PANEL = pg.Rect(220, 599, 196, 139)
BODY = pg.Rect(433, 638, 514, 104)
PAPER = "#fff6dc"


def _tile(c, x, y, value, color=FOAM, width=42):
    c.box((x - width // 2, y - 19, width, 38), color, WHITE)
    center(c, value, (x, y + 1), 21, WHITE if color == EDGE else INK, True)


def _path(c, start, end, color, progress):
    """A static arrow always shows direction, even without the moving bead."""
    tip = pg.Vector2(end)
    direction = (tip - start).normalize()
    base = tip - direction * 12
    wing = direction.rotate(90) * 8
    pg.draw.line(c.screen, DEEP, start, end, 12)
    pg.draw.line(c.screen, color, start, base, 5)
    pg.draw.polygon(c.screen, color, (tip, base + wing, base - wing))
    if 0 < progress < 1:
        point = pg.Vector2(start).lerp(end, progress)
        pg.draw.circle(c.screen, DEEP, point, 8)
        pg.draw.circle(c.screen, WHITE, point, 5)


def _swap(c, page, progress):
    for y, target, color in ((636, 702, MINT), (702, 636, SUN)):
        if page == 1 and y == 702:
            color = EDGE
        _tile(c, 255, y, "Q", color)
        _tile(c, 381, target, "D", color)
        _path(c, (277, y), (357, target), color, progress if color != EDGE else 1)


def _route(c, page, progress):
    for n, (x, y) in enumerate(((262, 635), (374, 635), (262, 703), (374, 703))):
        lit = page == 1 and n in (1, 2) or page == 2 and n == 0
        _tile(c, x, y, f"{n:02b}", SUN if lit else FOAM, 58)
    if page == 2:
        _path(c, (291, 635), (312, 662), SUN, progress)
        center(c, "?", (323, 674), 24, SUN, True)
    elif page == 0:
        # A tiny ferry between the four docks, without a suggested route.
        x = 308 + round(progress * 20)
        c.box((x - 7, 661, 14, 8), WHITE)
        pg.draw.polygon(c.screen, SUN, [(x - 18, 668), (x + 18, 668), (x + 9, 678), (x - 10, 678)])
        c.box((x - 17, 679, 34, 3), MINT)


def _display(c, page, progress):
    # Six and eight are outside the four numbers the player will be asked to repair.
    copying = page == 2
    for x, digit in ((233, "8" if copying else "6"), (348, "8")):
        for bar, (dx, dy, w, h) in zip(SEGMENTS, MINI_BARS, strict=True):
            color = MINT if bar in DIGITS[digit] else EDGE
            highlight = page == 1 and digit == "8" and bar == "b" and progress >= .5
            if (copying and x == 233) or highlight:
                color = SUN
            c.box((x + 2 * dx, (641 if copying else 624) + 3 * dy, 2 * w, 3 * h), color)
    if copying:
        center(c, "Draft", (257, 622), 21, SUN)
        center(c, "Live", (373, 622), 21, MINT)
    y = 683 if copying else 669
    _path(c, (294, y), (340, y), SUN, progress)


def _parcel(c, page, progress):
    # Feed a zero into 010. All berths read the old row on the same edge.
    for i, value in enumerate((0, 0, 1, 0)):
        x = 250 + 45 * i
        color = MINT if not i else SUN if value else FOAM
        _tile(c, x, 629, value, color, 35)
        if i < 3:
            ink = color if page == 0 or (page == 1 and i == 0) or (page == 2 and i == 2) else EDGE
            _path(c, (x, 651), (x + 43, 686), ink, progress if ink != EDGE else 1)
            _tile(c, x + 45, 708, value, color, 35)
    center(c, "Tick", (248, 708), 21, WHITE)


def _clock(c, page, progress):
    if page == 0:
        pg.draw.circle(c.screen, SEA, PANEL.center, 62)
        pg.draw.circle(c.screen, SUN, PANEL.center, 62, 3)
        for n, (dx, dy) in enumerate(((0, -44), (44, 0), (0, 44), (-44, 0))):
            center(c, n, (318 + dx, 669 + dy), 21, WHITE, True)
        tip = pg.Vector2(0, -29).rotate(90 * progress) + PANEL.center
        pg.draw.line(c.screen, MINT, PANEL.center, tip, 7)
        pg.draw.circle(c.screen, SUN, PANEL.center, 7)
        return
    for toggle, y in enumerate((636, 702)):
        color = SUN if toggle else MINT
        center(c, f"T={toggle}", (256, y), 24, color)
        before = int(page == 2)
        _tile(c, 309, y, before)
        _path(c, (331, y), (356, y), color, progress)
        _tile(c, 380, y, before ^ toggle, color)


def _firefly(c, page, progress):
    if page == 1:
        for y, name in ((641, "J"), (697, "K")):
            _tile(c, 251, y, name)
            _path(c, (273, y), (301, y), MINT, progress)
        c.box((303, 619, 99, 100), SEA, EDGE)
        center(c, "Tick", (352, 643), 23, WHITE)
        _tile(c, 352, 687, "?", SUN)
        return
    center(c, "Start", (273, 623), 21, FOAM)
    center(c, "Tick", (369, 623), 21, WHITE)
    for lit, y in enumerate((660, 707)):
        color = SUN if lit else FOAM
        pg.draw.circle(c.screen, color, (248, y), 13, 0 if lit else 4)
        center(c, "On" if lit else "Off", (286, y), 23, color)
        _path(c, (312, y), (355, y), color, progress)
        _tile(c, 381, y, "?", color)


PICTURES = (_swap, _route, _display, _parcel, _clock, _firefly)


def draw(c, focus, title, page, line, age, revealed, reveal):
    c.box(BUBBLE, PAPER, SUN)
    pg.draw.polygon(c.screen, PAPER, [(192, 669), (212, 654), (212, 684)])
    c.box(PANEL, DEEP, EDGE)
    progress = 1 if c.reduced_motion else ease(age - .18, 1.35)
    PICTURES[focus](c, page, progress)
    c.text("PIP", 433, 607, 18, SEA, True)
    c.text(title, 508, 601, 23, SEA)
    center(c, f"{page + 1} / 3", (899, 615), 21, SEA)
    visible = len(line) if revealed or c.reduced_motion else 6 + int(age * 70)
    wrap(c, line, BODY, 26, INK, 2, characters=visible, dialogue=True)
    if visible < len(line):
        center(c, "Tap / Space", (774, 615), 19, SEA)
        c.targets.append((BUBBLE, reveal))
