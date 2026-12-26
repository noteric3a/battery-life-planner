"""Small moving shop signs drawn at the native pixel scale of Signal Yard."""

from math import pi, sin

import pygame as pg

from battery_quest.meter_bay.bench_instruments import DIGITS


SIZE = (27, 29)
NIGHT = "#181f36"
GLASS = "#20344a"
SHINE = "#fff2bc"
BRASS = "#ffc067"
MINT = "#8bf0c6"
TURQUOISE = "#6edbdc"
FRAMES = (
    ("#de8a55", "#a14e4b"),
    ("#7bd9ad", "#297d86"),
    ("#c494dd", "#765a95"),
    ("#ecca87", "#9f6953"),
)


def _case(sign, index):
    light, edge = FRAMES[index]
    pg.draw.polygon(sign, NIGHT, ((2, 0), (24, 0), (26, 2), (26, 26), (24, 28),
                                 (2, 28), (0, 26), (0, 2)))
    sign.fill(edge, (1, 3, 25, 23))
    sign.fill(light, (3, 1, 21, 25))
    sign.fill(GLASS, (3, 4, 21, 21))
    sign.fill("#182b41", (3, 4, 21, 2))
    sign.fill(edge, (3, 26, 21, 1))
    sign.fill(SHINE, (4, 2, 5, 1))
    sign.fill(SHINE, (19, 25, 3, 1))


def _swap(sign, age):
    drift = 0 if age is None else round(3 * sin(age * 2 * pi / 1.7))
    for y, direction, color in ((9, 1, MINT), (19, -1, BRASS)):
        middle = 13 + direction * drift
        tail, tip = middle - 7 * direction, middle + 7 * direction
        shoulder = tip - 5 * direction
        sign.fill(color, (min(tail, shoulder), y - 1, abs(tail - shoulder) + 1, 3))
        pg.draw.polygon(sign, color, ((tip, y), (shoulder, y - 3), (shoulder, y + 3)))
        sign.set_at((tail, y - 1), SHINE)


def _route(sign, age):
    # Four unnumbered docks frame the point. It only glides along the near
    # waterline, so the sign never demonstrates an order for the puzzle.
    pg.draw.rect(sign, "#528c91", (6, 8, 15, 13), 1)
    for x in (6, 20):
        for y in (8, 20):
            sign.fill("#152937", (x - 2, y - 2, 5, 5))
            sign.fill(TURQUOISE, (x - 1, y - 1, 3, 3))
            sign.set_at((x, y), SHINE)
    x = 13 if age is None else 13 + round(2 * sin(age * 2 * pi / 1.8))
    sign.fill("#477a96", (x - 3, 22, 7, 1))
    pg.draw.polygon(sign, BRASS, ((x - 3, 19), (x + 3, 19), (x + 2, 21), (x - 2, 21)))
    sign.fill(SHINE, (x - 1, 17, 3, 2))


SEGMENTS = {
    "a": ((8, 6), (18, 6), (19, 7), (18, 8), (8, 8), (7, 7)),
    "b": ((19, 8), (20, 9), (20, 12), (19, 13), (18, 12), (18, 9)),
    "c": ((19, 15), (20, 16), (20, 19), (19, 20), (18, 19), (18, 16)),
    "d": ((8, 20), (18, 20), (19, 21), (18, 22), (8, 22), (7, 21)),
    "e": ((7, 15), (8, 16), (8, 19), (7, 20), (6, 19), (6, 16)),
    "f": ((7, 8), (8, 9), (8, 12), (7, 13), (6, 12), (6, 9)),
    "g": ((8, 13), (18, 13), (19, 14), (18, 15), (8, 15), (7, 14)),
}


def _display(sign, age):
    digit = 0 if age is None else int(max(0, age) / .58) % 4
    for segment, shape in SEGMENTS.items():
        active = segment in DIGITS[str(digit)]
        pg.draw.polygon(sign, BRASS if active else "#4a3d58", shape)
        if active:
            x, y = shape[0]
            sign.set_at((x, y), SHINE)


def _ferry(sign, age):
    phase = 0 if age is None else age * 2 * pi / 1.8
    bob = round(sin(phase))
    wake = round(2 * sin(phase))
    sign.fill("#477a96", (5 + wake, 22, 7, 1))
    sign.fill(TURQUOISE, (13 - wake, 23, 7, 1))
    pg.draw.polygon(sign, "#9d5566", ((4, 15 + bob), (22, 15 + bob),
                                      (19, 20 + bob), (8, 20 + bob)))
    sign.fill(BRASS, (5, 15 + bob, 16, 2))
    sign.fill(SHINE, (7, 15 + bob, 10, 1))
    for x, y, color in ((7, 10, MINT), (11, 7, "#e6a67d"), (15, 10, "#d7a8dd")):
        sign.fill("#132939", (x - 1, y - 1 + bob, 6, 6))
        sign.fill(color, (x, y + bob, 4, 4))
        sign.set_at((x, y + bob), SHINE)


ICONS = (_swap, _route, _display, _ferry)


def shop_sign(scene, x, index, age):
    """Paint one facade sign above its doors. Use None for a still pose."""
    face = pg.Surface(SIZE, pg.SRCALPHA)
    _case(face, index)
    ICONS[index](face, age)
    scene.blit(face, (x - SIZE[0] // 2, 29))
