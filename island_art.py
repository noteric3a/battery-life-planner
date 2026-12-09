"""Pixel artwork and HUD elements for Signal Island."""

from functools import cache
from itertools import pairwise
from math import cos, pi, sin
from pathlib import Path

import pygame as pg

from console import GOLD, MUTED, WHITE, font

ASSETS = Path(__file__).parent / "assets"
SEA, DEEP, EDGE, FOAM = "#113349", "#0b2136", "#376481", "#98dce5"
SUN = "#ffe094"
MAP = pg.Rect(0, 70, 946, 714)
# From the dock up to the lighthouse, in play order.
STOPS = (
    (99, 705),
    (258, 656),
    (413, 703),
    (559, 639),
    (703, 683),
    (847, 628),
    (782, 506),
    (628, 532),
    (496, 466),
    (345, 525),
    (179, 501),
    (85, 390),
    (235, 356),
    (390, 393),
    (533, 318),
    (688, 380),
    (837, 315),
    (742, 188),
    (566, 166),
    (378, 235),
    (172, 175),
)


def center(c, label, pos, size=16, color=WHITE, bold=False):
    image = font(size, bold).render(str(label), True, color)
    c.screen.blit(image, image.get_rect(center=pos))


def wrap(c, text, box, size=17, color=WHITE, gap=5):
    x, y, w, h = box
    face = font(size)
    lines = []
    for word in text.split():
        if not lines or face.size(lines[-1] + " " + word)[0] > w:
            lines.append(word)
        else:
            lines[-1] += " " + word
    if len(lines) * (face.get_height() + gap) - gap > h and size > 14:
        return wrap(c, text, box, size - 1, color, gap - 1)
    for line in lines:
        c.text(line, x, y, size, color)
        y += face.get_height() + gap
    return y


@cache
def map_image():
    return pg.transform.smoothscale(pg.image.load(ASSETS / "island.png").convert(), MAP.size)


@cache
def sprite(width, jumping):
    original = pg.image.load(ASSETS / ("finn-jump.png" if jumping else "finn.png")).convert_alpha()
    small = pg.transform.smoothscale(original, (100, 72))
    return pg.transform.scale(small, (width, round(width * 0.72)))


def finn(c, x, floor, width, time, excited=False):
    t = 0 if c.reduced_motion else time
    lift = round(3 + 3 * sin(4 * t)) if not excited else round(16 * abs(sin(5 * t)))
    if c.reduced_motion:
        lift = 0
    shadow = pg.Rect(0, 0, round(width * 0.8) - lift, 9)
    shadow.center = (x, floor)
    pg.draw.ellipse(c.screen, "#071c32", shadow)
    image = sprite(width, excited and lift > 8)
    c.screen.blit(image, image.get_rect(midbottom=(x, floor - lift)))
    for i in range(4):
        f = (t * 0.38 + i / 4) % 1
        side = 1 if i % 2 else -1
        pos = (round(x + side * (width * 0.52 + 6 * sin(f * 7))), round(floor - f * width * 0.77))
        pg.draw.circle(c.screen, EDGE, pos, 3 + i, 1)
        pg.draw.circle(c.screen, FOAM, (pos[0] - 1, pos[1] - 2), 1)


def star(surface, x, y, r, fraction):
    points = [
        (
            x + round(r * (1 if i % 2 == 0 else 0.49) * sin(i * pi / 5)),
            y - round(r * (1 if i % 2 == 0 else 0.49) * cos(i * pi / 5)),
        )
        for i in range(10)
    ]
    pg.draw.polygon(surface, "#8294a1", points)
    clip = surface.get_clip()
    if fraction > 0:
        surface.set_clip(clip.clip(pg.Rect(x - r, y - r, round((r * 2 + 1) * min(1, fraction)), 2 * r + 1)))
        pg.draw.polygon(surface, "#ffce43", points)
        surface.set_clip(clip)
    pg.draw.polygon(surface, "#132438", points, max(2, r // 10))


def stars(c, x, y, r, amount):
    for i in range(3):
        star(c.screen, x + (i - 1) * (2 * r + 2), y + abs(i - 1) * 3, r, amount - i)


def trail(c, lessons, current, best, focus, t):
    c.screen.blit(map_image(), MAP)
    for i, ((x, y), (u, v)) in enumerate(pairwise(STOPS)):
        for j in range(1, 10):
            f = j / 10
            dot = (round(x + (u - x) * f), round(y + (v - y) * f + sin(pi * f) * 12))
            pg.draw.circle(c.screen, DEEP, dot, 5)
            pg.draw.circle(c.screen, SUN if i < current else WHITE, dot, 3)
    for i, (x, y) in enumerate(STOPS):
        open_level = i <= current
        fill = "#e2732e" if open_level else "#405773"
        if i in best:
            fill = "#168477"
        if i == focus:
            pg.draw.circle(c.screen, WHITE, (x, y), 30 + round(2 * sin(t * 4)), 3)
        for dy, rad, col in (
            (4, 25, DEEP),
            (0, 25, DEEP),
            (0, 22, SUN if open_level else MUTED),
            (0, 19, fill),
        ):
            pg.draw.circle(c.screen, col, (x, y + dy), rad)
        pg.draw.line(c.screen, WHITE, (x - 9, y - 14), (x + 5, y - 14), 2)
        center(c, str(i) if i else "GO", (x, y + 1), 15, WHITE, True)
        if i:
            stars(c, x, y - 37, 10, best.get(i, 0))
        label = lessons[i].title if i else "Tutorial"
        img = font(14).render(label, True, WHITE if open_level else MUTED)
        rect = img.get_rect(center=(x, y + 40))
        pg.draw.rect(c.screen, DEEP, rect.inflate(14, 6), border_radius=5)
        c.screen.blit(img, rect)


def schematic(c, lesson, back):
    """Draw one valid topology from the passive lesson's actual junctions."""
    c.box((230, 140, 820, 510), SEA, FOAM)
    c.text("Finn's schematic", 263, 175, 20, SUN, True)
    c.button((882, 161, 130, 41), "Back", back)
    c.text("A solid line joins one net. You can use any holes on the same strip.", 265, 225, 16, MUTED)
    # Unpolarized parts are drawn in the order of one valid series/parallel plan.
    groups = lesson.networks[0]
    nodes = {p: i for i, group in enumerate(groups) for p in group}
    step = 610 // (len(groups) - 1)
    y = 408

    def line(*points):
        pg.draw.lines(c.screen, FOAM, False, points, 3)

    def junction(x):
        pg.draw.circle(c.screen, SUN, (x, y), 6)

    for i, sign in ((0, "+"), (len(groups) - 1, "−")):
        x = 335 + step * i
        pg.draw.circle(c.screen, DEEP, (x, y), 23)
        center(c, sign, (x, y), 22, SUN)
    lanes = {}
    for m in lesson.modules:
        if len(m.pins) == 2:
            key = tuple(nodes[p] for p in m.pins)
            lanes.setdefault(key, []).append(m)
    for (a, b), parts in lanes.items():
        left, right = 335 + step * a, 335 + step * b
        mid = (left + right) // 2
        start = left + 23 if a == 0 else left
        end = right - 23 if b == len(groups) - 1 else right
        for j, m in enumerate(parts):
            row = y + int(132 * (j - (len(parts) - 1) / 2))
            line((start, y), (start + 26, y), (start + 26, row), (mid - 40, row))
            line((mid + 40, row), (end - 26, row), (end - 26, y), (end, y))
            if len(parts) > 1:
                junction(start + 26)
                junction(end - 26)
            if "ohm" in m.label:
                line(
                    (mid - 40, row),
                    *((mid - 30 + 10 * k, row + 12 * (-1) ** k) for k in range(7)),
                    (mid + 40, row),
                )
            elif "switch" in m.label:
                line((mid - 40, row), (mid + 40, row))
                for dx in (-25, 25):
                    pg.draw.circle(c.screen, GOLD, (mid + dx, row), 6)
            else:
                line((mid - 40, row), (mid - 17, row))
                pg.draw.polygon(
                    c.screen, GOLD, [(mid - 17, row - 16), (mid - 17, row + 16), (mid + 14, row)]
                )
                line((mid + 14, row - 17), (mid + 14, row + 17))
                line((mid + 14, row), (mid + 40, row))
                for dx in (-8, 5):
                    line((mid + dx, row - 16), (mid + dx + 10, row - 26), (mid + dx + 10, row - 21))
            center(c, m.label, (mid, row + 35), 15, WHITE)
            for dx, pin in zip((-45, 45), m.pins):
                center(c, pin, (mid + dx, row - 25), 15, SUN)
            if a:
                junction(left)
    if "M" in nodes:
        x = 335 + step * nodes["M"]
        line((x, y), (x, y + 65))
        pg.draw.circle(c.screen, DEEP, (x, y + 84), 20)
        center(c, "M", (x, y + 84), 17, GOLD)
        junction(x)
    wrap(c, lesson.hints[1], (265, 552, 745, 70), 17, WHITE)
