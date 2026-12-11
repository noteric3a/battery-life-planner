"""Night skyline, robotic grippers and instrument panels for Triple T's rooftop lab."""

from functools import cache
from math import sin
from random import Random

import pygame as pg

from battery_quest.common.console import font

NIGHT, PANEL, EDGE = "#111333", "#202449", "#505786"
CYAN, PINK = "#75e8f6", "#ff87cc"


def _towers(city, rng, horizon, width, color, lights):
    """Build a row of towers with recessed windows, roof units and radio masts."""
    x = -7
    while x < city.get_width():
        w = rng.randrange(width, 2 * width)
        y = horizon + rng.randrange(-32, 35)
        city.fill(color, (x, y, w, 300))
        city.fill(color, (x + 4, y - 5, w // 2, 5))
        if rng.random() < 0.45:
            mast = rng.randrange(13, 38)
            city.fill(color, (x + 7, y - mast, 2, mast))
            city.fill(PINK, (x + 7, y - mast, 2, 2))
        if lights:
            accent = rng.choice(lights)
            city.fill(accent, (x + 1, y, w - 1, 1))
            city.fill("#171937", (x + w - 4, y + 1, 4, 300))
            for row in range(y + 5, 240, 6):
                for col in range(x + 3, x + w - 6, 5):
                    if rng.random() < 0.54:
                        city.fill(rng.choice(lights), (col, row, 3, 2))
        x += w + rng.randrange(1, 5)


def _gripper(city, x, direction):
    """Mount an articulated arm with a two-fingered claw on the roof."""
    y = 239
    base = (x, y)
    elbow = (x - direction * 16, y - 29)
    wrist = (x + direction * 13, y - 46)
    tip = (x + direction * 21, y - 38)
    for color, width in ((NIGHT, 13), ("#544983", 9), ("#a394d8", 3)):
        pg.draw.lines(city, color, False, (base, elbow, wrist, tip), width)
    for joint in (base, elbow, wrist):
        for radius, color in ((7, NIGHT), (5, "#675b96"), (3, CYAN), (2, "#224664")):
            pg.draw.circle(city, color, joint, radius)
    for side in (-1, 1):
        a, b = tip
        claw = (tip, (a + side * 6, b + 5), (a + side * 3, b + 12))
        pg.draw.lines(city, NIGHT, False, claw, 5)
        pg.draw.lines(city, "#dbabe4", False, claw, 2)
    city.fill(NIGHT, (x - 14, y + 2, 29, 7))
    city.fill("#786598", (x - 11, y + 3, 23, 2))
    for dx in (-8, -4, 0):
        city.fill(PINK, (x + dx, y + 6, 2, 1))


@cache
def _city(aspect=1.6):
    """Paint the lab at a fixed pixel pitch, keeping the lights stable across frames."""
    city = pg.Surface((480, 300))
    rng = Random(405)
    for y in range(0, 151, 3):
        sky = pg.Color("#111643").lerp("#ba548c", y / 150)
        city.fill(sky, (0, y, 480, 3))
    for _ in range(110):
        x, y = rng.randrange(480), rng.randrange(95)
        city.fill("#baafff", (x, y, 1, 1))
    for x, y in ((28, 25), (126, 44), (235, 11), (344, 48), (450, 26)):
        city.fill(CYAN, (x - 2, y, 5, 1))
        city.fill("#efddfc", (x, y - 2, 1, 5))
    # Compensate for the narrower route map when painting the striped sun.
    for radius, color in ((32, "#644889"), (27, "#975ba4"), (23, "#ffb5c8"), (21, "#ffe4bd")):
        ry = round(radius * aspect / 1.6)
        pg.draw.ellipse(city, color, (189 - radius, 43 - ry, 2 * radius, 2 * ry))
    for y in range(43, 43 + round(21 * aspect / 1.6), 5):
        city.fill("#f499b3", (166, y, 46, 2))
    for x, y, w in ((112, 56, 65), (203, 31, 35), (281, 62, 76), (28, 74, 49)):
        city.fill("#ad6ba6", (x, y, w, 2))
        city.fill("#825a97", (x + 7, y - 2, w // 2, 2))
    _towers(city, rng, 111, 12, "#604380", ())
    _towers(city, rng, 133, 19, "#382f63", ("#58497f", "#7763ad", "#b46699"))
    _towers(city, rng, 172, 25, "#202044", ("#414677", "#357386", "#ae5792"))
    # An illuminated observation tower rises above the dense rows of windows.
    for y, width, color in ((43, 2, PINK), (58, 6, "#505989"), (81, 13, NIGHT), (112, 22, NIGHT)):
        city.fill(color, (385 - width // 2, y, width, 150))
    for y, width, color in ((72, 25, NIGHT), (76, 33, CYAN), (79, 30, NIGHT), (85, 23, PINK)):
        city.fill(color, (385 - width // 2, y, width, 4))
    for y in range(119, 214, 7):
        city.fill("#5473a7", (378, y, 14, 2))
    city.fill("#191936", (0, 231, 480, 69))
    for y in (218, 225, 231):
        city.fill(NIGHT, (0, y, 480, 3))
    for x in range(0, 480, 32):
        city.fill(NIGHT, (x, 216, 3, 16))
    for x in range(-240, 721, 40):
        pg.draw.line(city, "#34335f", ((240 + x) // 2, 234), (x, 300))
    for y in (235, 241, 251, 267, 292):
        city.fill("#42396d", (0, y, 480, 1))
    for x in range(0, 480, 32):
        city.fill("#458798", (x + 2, 232, 28, 1))
    _gripper(city, 98, 1)
    _gripper(city, 382, -1)
    return city


@cache
def skyline(size):
    """Scale the complete rooftop to the map or lesson background."""
    width, height = size
    return pg.transform.scale(_city(width / height), size)


@cache
def _view(size):
    """Keep the same close view behind the guide as each portrait animates."""
    city = _city().subsurface((108, 0, 335, 252))
    return pg.transform.scale(city, size)


def window(c, bounds, t):
    """Frame the guide against a close view of the city with a blinking mast light."""
    rect = pg.Rect(bounds)
    c.box(rect.inflate(4, 4), NIGHT, EDGE)
    c.screen.blit(_view(rect.size), rect)
    if c.reduced_motion or sin(3 * t) > 0:
        x, y = rect.left + round(rect.w * 277 / 335), rect.top + round(rect.h * 43 / 252)
        c.box((x - 2, y - 2, 5, 5), PINK)
        c.box((x - 1, y - 1, 3, 3), "#fff6ec")


def frame(c, bounds, right, y):
    """Set the lab sheet in a two-tone enclosure with a waveform beside its title."""
    c.screen.blit(skyline(c.screen.get_size()), (0, 0))
    rect = pg.Rect(bounds)
    c.box(rect.inflate(10, 10), NIGHT)
    c.box(rect, PANEL, EDGE)
    c.box((rect.left, rect.top, rect.w, 3), CYAN)
    for x in (rect.left, rect.right - 30):
        c.box((x, rect.bottom - 3, 30, 3), PINK)
    title = font(15, True).render("Meter Bay", True, CYAN)
    label = title.get_rect(midright=(right, y))
    c.screen.blit(title, label)
    x = label.left - 58
    wave = [
        (x + dx, y + dy)
        for dx, dy in ((0, 0), (9, 0), (9, -8), (23, -8), (23, 8), (36, 8), (36, 0), (46, 0))
    ]
    pg.draw.lines(c.screen, PINK, False, wave, 3)
