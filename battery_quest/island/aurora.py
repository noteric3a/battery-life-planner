"""A low-resolution northern sky, icy harbor and elevated launch platform."""

from functools import cache
from math import sin
from random import Random

import pygame as pg


@cache
def flight_icon(scene, step):
    """A tiny clock-driven orbit, launch pad or storm for the forecast."""
    image = pg.Surface((18, 12), pg.SRCALPHA)
    navy, sky, ice, sun = "#253361", "#68d4ef", "#d4ffff", "#ffe382"

    def r(x, y, w, h, color):
        image.fill(color, (x, y, w, h))

    if scene == "orbit":
        pg.draw.ellipse(image, "#859ad7", (0, 3, 18, 7), 1)
        pg.draw.circle(image, "#445abb", (9, 6), 5)
        pg.draw.circle(image, sky, (8, 5), 4)
        r(5, 4, 4, 2, "#159572")
        r(7, 6, 2, 3, "#159572")
        r(9, 3, 3, 2, "#159572")
        r(7, 1, 4, 1, ice)
        x, y = ((3, 2), (14, 2), (14, 9), (3, 9))[step]
        r(x - 3, y - 1, 7, 3, navy)
        r(x - 3, y, 7, 1, sky)
        r(x - 1, y - 2, 3, 5, sun)
        r(x, y - 1, 1, 2, ice)
    elif scene == "storm":
        for x, y, radius in ((5, 5, 3), (9, 4, 4), (13, 5, 3)):
            pg.draw.circle(image, "#7775b7", (x, y), radius)
            pg.draw.circle(image, "#b5b4ed", (x - 1, y - 1), radius - 1)
        r(4, 6, 10, 2, "#7775b7")
        r(8, 5, 3, 2, sun)
        r(7, 7, 5, 2, sun)
        r(9, 9, 2, 2, sun)
        r(8, 11, 2, 1, sun)
        for x in (3, 13):
            r(x, 9, 1, 2, sky)
    else:
        r(1, 11, 16, 1, "#7587a8")
        r(3, 10, 12, 1, sky)
        y = 3 - step
        if scene == "launch":
            r(7, y + 7, 4, 2, "#ff8240")
            r(8, y + 7, 2, 3, sun)
        r(5, y + 5, 8, 2, "#fa696d")
        r(6, y + 2, 6, 4, ice)
        r(7, y + 6, 4, 1, "#a2b1e5")
        r(7, y + 1, 4, 1, "#fa696d")
        r(8, y, 2, 1, "#ffb372")
        r(8, y + 3, 2, 2, navy)
    return pg.transform.scale_by(image, 2)


@cache
def skyline(size):
    """Paint at a fixed pixel pitch before scaling to map or story proportions."""
    w, h = 320, round(320 * size[1] / size[0])
    s = pg.Surface((w, h))
    rng = Random(67)
    water = h * 2 // 3
    sky = ("#151431", "#1d1c49", "#242357", "#2c306d", "#393783", "#554695", "#9659ac", "#f598ae")
    for y in range(water):
        s.fill(sky[y * len(sky) // water], (0, y, w, 1))
    # Broken curtains of turquoise and violet light.
    for offset, colors in ((22, ("#33366f", "#464996", "#7562b9", "#bb7ae6")),
                           (52, ("#1b416c", "#166783", "#159a9e", "#47d1b4", "#95ffd4"))):
        for x in range(0, w, 2):
            y = int((offset + 14 * sin(x / 41) + 5 * sin(x / 19)) * h / 230)
            length = rng.randint(10, 31)
            for i, ink in enumerate(colors):
                s.fill(ink, (x, y - length, 2, length))
                length = max(1, int(length * .54))
    for j in range(172):
        x, y = rng.randrange(w), rng.randrange(water)
        if j % 16 == 0:
            s.fill("#7ac3e8", (x - 2, y, 5, 1))
            s.fill("#7ac3e8", (x, y - 2, 1, 5))
        s.fill("#fffbcc", (x, y, 1, 1))
    for r, col in ((25, "#484181"), (21, "#7362b1"), (17, "#ffda9b"), (15, "#fff4c6")):
        pg.draw.circle(s, col, (254, 39), r)
    for x, y, r in ((246, 37, 4), (250, 31, 2), (261, 44, 3)):
        pg.draw.circle(s, "#ffdfa6", (x, y), r)
    # Stars falling across the launch path.
    for x, y in ((91, 43), (175, 22), (213, 65)):
        pg.draw.line(s, "#7979cf", (x, y), (x + 24, y - 12), 2)
        pg.draw.line(s, "#fff6bd", (x, y), (x + 9, y - 4))
        s.fill("#fff6bd", (x - 1, y - 1, 3, 3))
    poly = lambda color, pts: pg.draw.polygon(s, color, pts)
    for base, color, shade, snow in ((water - 11, "#515c9f", "#373775", "#93a6db"),
                                     (water + 1, "#274576", "#17295b", "#6ecddd")):
        for x in range(-8, w + 26, 31):
            y = base - rng.randrange(17, 52)
            poly(color, [(x - 48, base), (x, y), (x + 45, base)])
            poly(shade, [(x, y), (x + 45, base), (x + 5, base), (x - 3, y + 14)])
            poly(snow, [(x - 15, y + (base - y) // 3), (x, y), (x + 13, y + (base - y) // 3),
                        (x + 5, y + 5), (x + 1, y + 10), (x - 3, y + 6)])
    s.fill("#16345b", (0, water, w, h - water))
    for y in range(water, h):
        for _ in range(7):
            s.fill(rng.choice(("#255b82", "#338aa4", "#193467", "#131e48")), (rng.randrange(w), y, rng.randint(5, 23), 1))
        s.fill(rng.choice(("#4897b9", "#69b6cd", "#f9b29c")), (rng.randrange(234, 262), y, rng.randint(4, 24), 1))
    for x, y, width in ((38, water + 24, 80), (157, water + 7, 76), (280, h - 18, 96)):
        for dy, col, inset in ((6, "#091735", 4), (3, "#205280", 0), (0, "#60b7cd", 0), (-2, "#c7f9ff", 5)):
            s.fill(col, (x - width // 2 + inset, y + dy, width - inset * 2, 6))
        for j in range(6):
            px = x - width // 2 + rng.randrange(width - 4)
            s.fill("#73d9e9", (px, y, 3, rng.randint(5, 10)))
        # Observatory domes with a striped telescope and illuminated windows.
        s.fill("#0e193d", (x - 17, y - 13, 34, 12))
        s.fill("#425180", (x - 15, y - 12, 29, 10))
        for dx in (-12, -4, 4):
            s.fill("#ffac6d", (x + dx, y - 9, 5, 4))
        for r, col in ((18, "#112043"), (16, "#5aa6cc"), (12, "#9ee1ef")):
            pg.draw.circle(s, col, (x, y - 13), r, draw_top_left=True, draw_top_right=True)
        for thick, col in ((9, "#112043"), (5, "#7899cc"), (2, "#c0eff1")):
            pg.draw.line(s, col, (x + 3, y - 23), (x + 20, y - 38), thick)
        s.fill("#fa645b", (x + 17, y - 40, 7, 5))
        s.fill("#ffef81", (x + 20, y - 41, 4, 3))
        s.fill("#14234b", (x - 19, y - 14, 38, 3))
    return pg.transform.scale(s, size)


def landing():
    s = pg.Surface((320, 196), pg.SRCALPHA)
    s.fill("#110f2d", (0, 158, 320, 38))
    for x in range(0, 320, 20):
        s.fill("#2e5373", (x, 160, 19, 29))
        s.fill("#26325d", (x, 170, 19, 24))
        s.fill("#6794b7", (x + 2, 168, 16, 2))
        s.fill("#143053", (x + 3, 174, 12, 13))
        s.fill("#1da3b2", (x + 7, 177, 4, 8))
        s.fill("#98ffed", (x + 7, 177, 4, 3))
        s.fill("#89c9ed", (x, 155, 20, 4 + (x % 3)))
        s.fill("#dcfffc", (x, 154 + (x % 2), 20, 3))
        if x % 80 == 0:
            s.fill("#13233b", (x + 4, 142, 7, 13))
            s.fill("#fa7068", (x + 5, 144, 5, 7))
            s.fill("#ffe084", (x + 6, 144, 3, 4))
    return s
