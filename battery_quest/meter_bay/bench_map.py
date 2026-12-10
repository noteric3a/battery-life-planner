"""The four measurement routes around Meter Bay."""

from functools import cache, partial
from itertools import pairwise
from math import cos, pi, sin

import pygame as pg

from battery_quest.common.console import INK, MINT, MUTED, WHITE, font
from battery_quest.island.island_art import (
    ASSETS,
    DEEP,
    EDGE,
    FOAM,
    MAP,
    SEA,
    SUN,
    center,
    stars,
    wrap,
)
from battery_quest.meter_bay import triple_t

# Start at the dock. The three outside turns bend away from the stop names.
STOPS = {
    1: (105, 700),
    2: (286, 659),
    3: (472, 707),
    4: (666, 665),
    5: (831, 696),
    6: (832, 520),
    7: (660, 488),
    8: (479, 538),
    9: (289, 484),
    10: (111, 526),
    11: (111, 350),
    12: (294, 309),
    13: (478, 359),
    14: (667, 307),
    15: (830, 343),
    16: (832, 169),
    17: (659, 136),
    18: (466, 182),
    19: (289, 137),
    20: (107, 173),
}
CHAPTERS = (
    ("Voltage", "V", MINT),
    ("Resistance", "Ω", SUN),
    ("Current", "mA", FOAM),
    ("Oscilloscope", "", "#d3c3ff"),
)


@cache
def _bay():
    """Crop and tint the island artwork to fit the Meter Bay map."""
    island = pg.image.load(ASSETS / "island.png").convert()
    bay = pg.transform.scale(island.subsurface((22, 31, 1290, 974)), MAP.size)
    bay.fill("#b0c3f2", special_flags=pg.BLEND_RGB_MULT)
    return bay


def _route(screen, best):
    """Draw dotted paths and highlight routes from completed labs."""
    for index, following in pairwise(STOPS):
        x, y = STOPS[index]
        u, v = STOPS[following]
        turn = index % 5 == 0
        steps = 17 if turn else 11
        for step in range(1, steps):
            fraction = step / steps
            bend = sin(pi * fraction)
            dx, dy = 0, 12 * bend
            if turn:
                # A half-ellipse leaves each marker sideways, clear of its label.
                dx = (86 if x > MAP.centerx else -86) * bend
                fraction = (1 - cos(pi * fraction)) / 2
                dy = 0
            dot = (round(x + (u - x) * fraction + dx), round(y + (v - y) * fraction + dy))
            pg.draw.circle(screen, DEEP, dot, 5)
            pg.draw.circle(screen, SUN if index in best else WHITE, dot, 3)


def _sign(c, chapter, start):
    """Place a chapter sign beside its first lab."""
    title, unit, color = chapter
    x, y = STOPS[start]
    width = font(15, True).size(title)[0] + 56
    sign = pg.Rect(0, y - 88, width, 30)
    sign.centerx = x
    pg.draw.rect(c.screen, DEEP, sign, border_radius=5)
    pg.draw.rect(c.screen, color, sign, 2, border_radius=5)
    c.box((sign.left + 3, sign.top + 3, 33, 24), color)
    if unit:
        center(c, unit, (sign.left + 19, sign.centery), 15, INK, True)
    else:
        trace = [(sign.left + 7 + n, sign.centery - round(7 * sin(n * pi / 12))) for n in range(25)]
        pg.draw.lines(c.screen, INK, False, trace, 2)
    center(c, title, (sign.centerx + 16, sign.centery), 15, color, True)


def _resume_badge(screen, x, y):
    """Mark an unfinished lab with a small play symbol."""
    pg.draw.circle(screen, DEEP, (x, y), 10)
    pg.draw.polygon(screen, MINT, ((x - 3, y - 5), (x - 3, y + 5), (x + 5, y)))


def _stop(c, index, title, best, current, focus, choose, t):
    """Draw a lab marker and make it selectable when unlocked."""
    x, y = STOPS[index]
    unlocked = index <= current or index in best
    fill = "#d85b1e" if unlocked else "#405773"
    if index in best:
        fill = "#168477"
    label = font(14).render(title, True, WHITE if unlocked else MUTED)
    plaque = label.get_rect(center=(x, y + 43)).inflate(16, 7)
    target = plaque.union(pg.Rect(x - 32, y - 51, 64, 82))
    c.targets.append((target, partial(choose, index)))
    selected = index == focus or target.collidepoint(pg.mouse.get_pos())
    if selected:
        radius = 31 if c.reduced_motion else 31 + round(2 * sin(t * 4))
        pg.draw.circle(c.screen, DEEP, (x, y), radius + 1, 5)
        pg.draw.circle(c.screen, WHITE, (x, y), radius, 3)
    pg.draw.circle(c.screen, DEEP, (x, y + 3), 25)
    pg.draw.circle(c.screen, DEEP, (x, y), 25)
    pg.draw.circle(c.screen, SUN if unlocked else MUTED, (x, y), 22)
    pg.draw.circle(c.screen, fill, (x, y), 19)
    pg.draw.line(c.screen, WHITE, (x - 7, y - 14), (x + 6, y - 14), 2)
    center(c, index, (x, y + 1), 15, WHITE, True)
    stars(c, x, y - 41, 10, best.get(index, 0))
    pg.draw.rect(c.screen, DEEP, plaque, border_radius=5)
    if selected:
        pg.draw.rect(c.screen, WHITE, plaque, 1, border_radius=5)
    c.screen.blit(label, label.get_rect(center=plaque.center))


def draw_bay_map(c, lessons, best, focus, current, resume, choose, t, draw_destination):
    """Render the lab trail, saved attempts and selected destination."""
    c.screen.blit(_bay(), MAP)
    _route(c.screen, best)
    for row, chapter in enumerate(CHAPTERS):
        _sign(c, chapter, row * 5 + 1)
    for index, lesson in enumerate(lessons, 1):
        _stop(c, index, lesson.title, best, current, focus, choose, t)
        if index in resume and (index <= current or index in best):
            x, y = STOPS[index]
            _resume_badge(c.screen, x + 19, y + 17)

    c.box((946, 70, 334, 714), SEA, EDGE)
    triple_t.portrait(c, 1113, 247, 154, t, right=False)
    center(c, triple_t.NAME.upper(), (1113, 277), 16, SUN, True)
    if focus == len(lessons) and focus in best and focus not in resume:
        draw_destination(f"Replay lab {focus}", partial(choose, focus))
        return
    lesson = lessons[focus - 1]
    chapter, _, color = CHAPTERS[(focus - 1) // 5]
    c.box((967, 309, 292, 270), DEEP, EDGE)
    c.text(f"Lab {focus:02}   /   {chapter}", 983, 325, 16, color)
    c.text(lesson.title, 983, 361, 16, WHITE, True)
    wrap(c, lesson.intro, (983, 400, 259, 163), 17, MUTED)

    if focus > current and focus not in best:
        center(c, f"Finish lab {focus - 1} to unlock this one.", (1113, 616), 16, SUN)
    else:
        action = "Replay" if focus in best else "Start"
        if focus in resume:
            action = "Resume"
        c.button((969, 599, 288, 47), f"{action} lab {focus}  >", partial(choose, focus), MINT, INK)
    other = max((n for n in resume if n != focus and n <= current), default=None)
    if focus != current:
        label = f"Resume lab {current}" if current in resume else f"Go to current lab  ·  {current}"
        c.button((969, 661, 288, 41), label, partial(choose, current))
    elif other:
        c.button((969, 661, 288, 41), f"Resume lab {other}", partial(choose, other))
    elif current < len(lessons):
        center(c, "Select a gray lab to preview it.", (1113, 681), 15, MUTED)

    if resume:
        center(c, f"{len(best)} / {len(lessons)} complete", (1043, 732), 15, FOAM)
        _resume_badge(c.screen, 1146, 732)
        c.text("Saved lab", 1163, 722, 15, FOAM)
    else:
        center(c, f"{len(best)} of {len(lessons)} labs complete", (1113, 732), 15, FOAM)
    for index in STOPS:
        x = 970 + (index - 1) * 14 + (index - 1) // 5 * 3
        color = CHAPTERS[(index - 1) // 5][2] if index in best else EDGE
        c.box((x, 754, 11, 8), color)
