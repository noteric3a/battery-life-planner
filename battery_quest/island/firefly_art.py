"""The moonlit firefly grove for the JK memory lesson."""

from functools import cache
from math import pi, sin
from random import Random

import pygame as pg


_PIXELS = (236, 108)
_DISPLAY = (472, 216)
_INK = "#101824"
_WATER = ((11, 90), (36, 83), (70, 78), (108, 76), (155, 76), (192, 79),
          (219, 86), (235, 94), (235, 107), (4, 107))
_STARS = ((37, 15), (56, 9), (81, 19), (101, 10), (113, 24), (134, 11), (151, 22), (195, 11), (207, 28))


def _scales(surface, tracks):
    """Stamp the jagged seams of bark, stone or water in small pixel steps."""
    for ink, rect in tracks:
        surface.fill(ink, rect)


def _bough(surface, ink, tip, stem, width):
    """A pointed leaf with one sharp edge and a softly stepped edge."""
    x, y = stem
    u, v = tip
    dx, dy = u - x, v - y
    flip = -1 if dx < 0 else 1
    pg.draw.polygon(surface, ink, ((x, y), (x + dx // 4, y + dy // 4 - width),
                                  (x + 3 * dx // 5, y + 3 * dy // 5 - width),
                                  (u, v), (u - flip * 2, v + 2),
                                  (x + 3 * dx // 5, y + 3 * dy // 5 + width),
                                  (x + dx // 4, y + dy // 4 + width)))


def _fern(surface, root, height, lean, colors):
    """Fan alternating fronds outward from a curved stem."""
    x, y = root
    dark, light = colors
    path = ((x, y), (x + lean // 5, y - height // 3),
            (x + lean // 2, y - 2 * height // 3), (x + lean, y - height))
    pg.draw.lines(surface, dark, False, path, 2)
    for i in range(5):
        k = i + 1
        sx, sy = x + lean * k * k // 36, y - height * k // 6
        spread = (height * (7 - k)) // 12
        for direction in (-1, 1):
            tip = (sx + direction * spread + lean // 3, sy - (spread // 2 + 2))
            _bough(surface, dark, tip, (sx, sy), 2)
            if (i + direction) % 2 == 0:
                shine = (tip[0] - direction * 2, tip[1] + 1)
                pg.draw.line(surface, light, (sx, sy - 1), shine)
    _bough(surface, light, path[-1], path[-2], 2)


def _tree(surface, x, far, height, ink):
    """Build a layered silhouette with an uneven crown and angled branches."""
    foot = far + height
    pg.draw.polygon(surface, ink, ((x - 3, foot), (x - 1, far + 14), (x + 2, far),
                                  (x + 4, far + 27), (x + 6, foot)))
    for i in range(4):
        y = far + 7 + i * max(3, height // 10)
        reach = 5 + i * 3
        pg.draw.polygon(surface, ink, ((x + 2, y - 6), (x - reach, y + 7), (x - reach + 4, y + 8),
                                      (x + 1, y + 6), (x + reach, y + 9), (x + reach - 2, y + 5)))


@cache
def _pool_shape():
    alpha = pg.Surface(_PIXELS, pg.SRCALPHA)
    pg.draw.polygon(alpha, "#ffffff", _WATER)
    return alpha


@cache
def _glade():
    """Keep the layered sky, roots and pond out of the animation loop."""
    scene = pg.Surface(_PIXELS)
    rng = Random(191)
    bands = ("#14243a", "#192e46", "#20374b", "#24404f", "#254952", "#275054")
    for index, color in enumerate(bands):
        height = index * 11
        scene.fill(color, (0, height, 236, 15 if index + 1 < len(bands) else 53))
        if index:
            for col in range(index % 2, 236, 3):
                if rng.randrange(4):
                    scene.set_at((col, height - 1), color)
    # A cool crescent leaves the firefly's warm light as the only golden source.
    pg.draw.circle(scene, "#a3c9c7", (177, 19), 13)
    pg.draw.circle(scene, "#c3ded3", (175, 18), 11)
    pg.draw.circle(scene, "#1b3046", (181, 15), 11)
    _scales(scene, (("#536d81", (174, 5, 8, 1)), ("#617c88", (187, 19, 11, 1)),
                    ("#617c88", (182, 22, 19, 1)), ("#395764", (67, 35, 59, 1))))
    for idx, (x, y) in enumerate(_STARS):
        scene.set_at((x, y), "#98c4c7" if idx % 2 else "#668da0")
    for count, bottom, ink in ((26, 75, "#264856"), (18, 79, "#20404c"), (12, 84, "#173746")):
        for i in range(count):
            x = i * 236 // count + rng.randint(-4, 5)
            center = 62 <= x <= 179
            height = rng.randint(12, 23) if center else rng.randint(22, 35)
            _tree(scene, x, bottom - height, height, ink)

    # The fern bank curls around a calm clearing, beyond the reflective pool.
    pg.draw.polygon(scene, "#123338", ((0, 63), (20, 64), (35, 72), (58, 74), (77, 71),
                                      (103, 76), (154, 72), (177, 75), (202, 66),
                                      (220, 64), (235, 67), (235, 107), (0, 107)))
    for _ in range(100):
        x, y = rng.randrange(236), rng.randrange(69, 104)
        shade = rng.choice(("#173d40", "#1a4845", "#28604e", "#224b48"))
        scene.fill(shade, (x, y, rng.choice((1, 2, 3, 4)), 1))
    for x, y, height, lean in ((36, 79, 18, -4), (65, 78, 16, 6), (192, 79, 18, 4), (210, 74, 19, -5)):
        _fern(scene, (x, y), height, lean, ("#194349", "#326054"))
    pond = pg.Surface(_PIXELS, pg.SRCALPHA)
    for y, color in ((76, "#285159"), (81, "#305d64"), (87, "#396c71"), (92, "#2f596a"), (98, "#244858")):
        pond.fill(color, (0, y, 236, 108 - y))
    for _ in range(105):
        x, y = rng.randrange(236), rng.randrange(76, 108)
        width = rng.randrange(2, 4 + (y - 74) // 2)
        pond.fill(rng.choice(("#3e6c74", "#255162", "#477a7d", "#527f87", "#295865")), (x, y, width, 1))
    for y, x, width in ((83, 170, 11), (86, 167, 21), (90, 172, 15), (94, 164, 29), (99, 174, 12), (104, 169, 25)):
        pond.fill("#729794", (x, y, width, 1))
        pond.fill("#93aaa1", (x + width // 3, y, width // 4, 1))
    pond.blit(_pool_shape(), (0, 0), special_flags=pg.BLEND_RGBA_MULT)
    scene.blit(pond, (0, 0))
    pg.draw.lines(scene, "#53857c", False, _WATER[:9])
    return scene


@cache
def _canopy():
    """Paint the nearer leaves and the mossy roots as a transparent frame."""
    front = pg.Surface(_PIXELS, pg.SRCALPHA)
    rng = Random(207)
    bark = "#122634"
    pg.draw.polygon(front, bark, ((0, 0), (16, 0), (13, 18), (20, 26), (17, 31), (9, 27),
                                 (13, 57), (9, 78), (23, 92), (7, 89), (0, 99)))
    pg.draw.polygon(front, bark, ((218, 0), (235, 0), (235, 105), (222, 94), (207, 97), (218, 87),
                                 (220, 58), (224, 36), (217, 29), (211, 18), (219, 23)))
    pg.draw.lines(front, "#29443e", False, ((6, 4), (5, 30), (9, 53), (6, 73), (13, 86)), 3)
    pg.draw.lines(front, "#2b4341", False, ((230, 9), (231, 29), (226, 47), (224, 66), (225, 84)), 3)
    _scales(front, (("#37544b", (6, 32, 2, 6)), ("#36594b", (7, 53, 2, 10)),
                    ("#466657", (9, 56, 1, 4)), ("#3b554b", (228, 40, 2, 6)),
                    ("#456354", (225, 66, 2, 9)), ("#36594b", (224, 81, 2, 4))))
    for offset, reach, color in ((1, 53, "#152f38"), (2, 47, "#1a3e40"), (6, 35, "#245148")):
        for side in (-1, 1):
            x = 0 if side == 1 else 235
            for i in range(8):
                tip = (x + side * (i * reach // 8 + 13), max(1, 21 - i * 3 + rng.randint(-3, 2)))
                stem = (x + side * (i * reach // 14 + 5), offset)
                _bough(front, color, tip, stem, rng.randrange(2, 5))
    for x, side in ((12, 1), (222, -1)):
        twig = ((x, 7), (x + side * 11, 15), (x + side * 22, 17), (x + side * 34, 14))
        pg.draw.lines(front, "#2d5a4d", False, twig)
        for index, (u, v) in enumerate(twig[1:]):
            _bough(front, "#356a55", (u + side * (8 - index), v + 7 - index), (u, v), 2)
            _bough(front, "#294f48", (u + side * 5, v - 7), (u, v), 2)
    pg.draw.polygon(front, "#102b33", ((0, 91), (20, 87), (29, 95), (47, 94), (58, 99), (91, 107), (0, 107)))
    pg.draw.polygon(front, "#102b33", ((160, 107), (188, 102), (199, 96), (212, 94), (220, 87), (235, 88), (235, 107)))
    for x, y, w, h in ((12, 91, 25, 9), (36, 97, 24, 8), (199, 96, 28, 9), (217, 91, 17, 7)):
        pg.draw.ellipse(front, "#333f50", (x, y, w, h))
        pg.draw.line(front, "#597465", (x + w // 4, y + 2), (x + 3 * w // 4, y + 2))
        pg.draw.line(front, "#244e46", (x + 2, y + 2), (x + w // 3, y + 1), 2)
    for x, y, h, lean, dark, light in (
        (12, 101, 24, 3, "#20594d", "#438d6c"), (26, 101, 36, -7, "#2b725a", "#629b77"),
        (45, 106, 31, 12, "#28725c", "#61a281"), (61, 108, 18, 8, "#246259", "#408378"),
        (218, 101, 36, 7, "#2b725a", "#699e79"), (205, 106, 31, -11, "#2e765e", "#649f79"),
        (185, 107, 18, -8, "#246259", "#408977"), (230, 107, 22, -1, "#215c57", "#4b8a71"),
    ):
        _fern(front, (x, y), h, lean, (dark, light))
    for x, y in ((38, 90), (50, 93), (191, 91), (198, 90), (213, 98)):
        front.fill("#9cb8a6", (x, y, 1, 5))
        pg.draw.polygon(front, "#a09eae", ((x - 3, y), (x - 1, y - 3), (x + 2, y - 3), (x + 4, y)))
        front.set_at((x, y - 2), "#c3b6c1")
    for x, y in ((80, 95), (151, 89), (165, 97)):
        pg.draw.ellipse(front, "#286052", (x - 5, y, 12, 4))
        pg.draw.line(front, "#6a9679", (x - 2, y + 1), (x + 3, y + 1))
        pg.draw.line(front, "#315e67", (x, y + 2), (x + 5, y))
    return front


@cache
def _radiance():
    """Layer a dithered, warm halo so low-frequency motion stays gentle."""
    halo = pg.Surface((74, 74), pg.SRCALPHA)
    for y in range(74):
        for x in range(74):
            radius = ((x - 37) ** 2 + (y - 37) ** 2) ** .5
            if radius < 36:
                strength = (1 - radius / 36) ** 1.55
                alpha = int(strength * 112) + ((x * 11 + y * 7) % 9 - 4)
                halo.set_at((x, y), (243, 163, 72, max(0, alpha)))
    return halo


def _wing(image, points, vein, body, edge):
    pg.draw.polygon(image, _INK, points)
    pg.draw.polygon(image, body, points[1:-1] + (points[0],))
    pg.draw.lines(image, edge, False, vein)
    pg.draw.line(image, edge, vein[0], (vein[1][0] + 4, vein[1][1] + 7))


@cache
def _firefly(lit, feather, blink, cheering):
    """A big round face, soft mint wings and a visibly separate light organ."""
    image = pg.Surface((78, 60), pg.SRCALPHA)
    y = (0, 4, 8, 4)[feather]
    # The smaller far wing and the nearer, veined wing flap asynchronously.
    _wing(image, ((38, 32), (40, 21), (49, 6 + y), (59, 4 + y), (62, 9 + y), (52, 24), (44, 34)),
          ((43, 29), (54, 10 + y), (58, 9 + y)), "#376776", "#6fa0a4")
    _wing(image, ((38, 33), (27, 23), (18, 13 + y), (19, 7 + y), (26, 6 + y),
                  (38, 12 + y), (47, 23), (47, 32)),
          ((42, 29), (28, 12 + y), (22, 9 + y)), "#82b3ab", "#d0dfc3")
    image.fill("#e3edd4", (23, 10 + y, 3, 1))

    # Six tucked legs and two antennae behind the silhouette of the body.
    for path in (((24, 43), (21, 50), (17, 50)), ((36, 45), (34, 52), (31, 54)),
                 ((47, 45), (48, 50), (52, 51)), ((20, 30), (12, 21), (10, 21)),
                 ((30, 27), (28, 17), (31, 15))):
        pg.draw.lines(image, _INK, False, path, 3)
        pg.draw.lines(image, "#5e9582", False, path)
    pg.draw.circle(image, "#bdd6a5", (9, 21), 2)
    pg.draw.circle(image, "#9cbd8b", (31, 15), 2)

    pg.draw.ellipse(image, _INK, (32, 27, 41, 25))
    tail = ("#b7642a", "#f3a839", "#ffd46b", "#fff4bd") if lit else ("#263b46", "#364e56", "#52706a", "#698279")
    pg.draw.ellipse(image, tail[0], (40, 29, 31, 21))
    pg.draw.ellipse(image, tail[1], (43, 30, 27, 18))
    pg.draw.ellipse(image, tail[2], (47, 31, 21, 13))
    image.fill(tail[3], (52, 32, 9, 2))
    image.fill(tail[3], (64, 35, 2, 2))
    pg.draw.lines(image, tail[0], False, ((57, 30), (60, 37), (59, 44), (56, 48)), 2)
    pg.draw.line(image, tail[1], (60, 36), (60, 42))

    pg.draw.polygon(image, _INK, ((30, 30), (43, 27), (49, 30), (52, 38), (47, 47), (39, 51), (31, 45)))
    pg.draw.polygon(image, "#2b5c59", ((33, 31), (43, 29), (48, 33), (49, 38), (44, 45), (37, 47), (32, 42)))
    pg.draw.line(image, "#7b9e84", (40, 30), (46, 32), 2)
    pg.draw.ellipse(image, _INK, (9, 24, 29, 26))
    pg.draw.ellipse(image, "#3c6b63", (11, 25, 25, 23))
    pg.draw.ellipse(image, "#5b9375", (14, 26, 19, 10))
    pg.draw.line(image, "#9cc199", (16, 28), (24, 27), 2)
    if blink:
        pg.draw.lines(image, _INK, False, ((13, 36), (16, 38), (19, 36)), 2)
        pg.draw.lines(image, _INK, False, ((23, 36), (26, 38), (30, 35)), 2)
    else:
        for x, y, w, h in ((12, 32, 7, 8), (22, 30, 9, 10)):
            pg.draw.ellipse(image, _INK, (x, y, w, h))
            image.fill("#eaf1d1", (x + 1, y + 1, 2, 2))
            image.set_at((x + w - 2, y + h - 2), "#75ac9a")
    image.fill("#d58e86", (12, 40, 3, 2))
    image.fill("#d58e86", (27, 41, 4, 2))
    smile = ((18, 41), (20, 43 + int(cheering)), (23, 43 + int(cheering)), (25, 41))
    pg.draw.lines(image, _INK, False, smile)
    return image


def specimen(c, x, y, lit, age):
    """Draw a recorded start or result in the field book, with one flap on replay."""
    motion = not c.reduced_motion and age is not None and .51 <= age < 1.11
    progress = (age - .51) / .60 if motion else 0
    lift = round(10 * sin(pi * progress))
    wing = (1 + int(8 * progress)) % 4
    if lit:
        halo = pg.transform.scale_by(_radiance(), 1.8)
        c.screen.blit(halo, halo.get_rect(center=(x + 36, y + 11 - lift)))
    sprite = pg.transform.scale_by(_firefly(bool(lit), wing, .3 < progress < .5, motion), 2)
    c.screen.blit(sprite, sprite.get_rect(center=(x, y - lift)))


def _spark(surface, x, y, ink):
    surface.fill(ink, (x - 2, y, 5, 1))
    surface.fill(ink, (x, y - 2, 1, 5))


def _reaction(scene, tail_x, tick, lit, celebrate, time, moving):
    """Reflections and ripples follow the current state, never the previous sample."""
    if lit:
        flicker = round(sin(time * 3.5) * 2) if moving else 0
        for i, (y, width) in enumerate(((83, 10), (87, 17), (91, 13), (97, 24), (102, 14))):
            x = tail_x - width // 2 + (flicker if i % 2 else -flicker)
            scene.fill("#a88369" if i % 2 else "#d1a676", (x, y, width, 1))
            scene.fill("#f1c987", (x + width // 3, y, width // 3, 1))
    if tick < 1:
        wave = pg.Surface((76, 22), pg.SRCALPHA)
        for n in range(2):
            spread = round(15 + (tick + n * .17) * 31)
            shade = pg.Color("#d5a570" if lit else "#76b5b9")
            shade.a = round((1 - tick) * (156 if n == 0 else 92))
            pg.draw.ellipse(wave, shade, (38 - spread // 2, 9 - spread // 10, spread, spread // 5 + 1), 1)
        scene.blit(wave, (tail_x - 38, 78))
    if moving and celebrate and lit and tick < 1:
        for i, (dx, dy) in enumerate(((-15, -16), (7, -28), (20, -13), (25, 2))):
            if tick > i * .08:
                _spark(scene, tail_x + dx + round(tick * 4), 48 + dy - round(6 * tick), "#f9d690")


def _reeds(scene, tick):
    sway = round(4 * sin(pi * tick))
    for x, y, rise, lean in ((68, 99, 7, 4), (72, 102, 11, 5), (180, 104, 11, -5), (184, 103, 8, -4)):
        middle = (x + lean // 3, y - rise // 2)
        tip = (x + lean + sway, y - rise)
        pg.draw.lines(scene, "#37766b", False, ((x, y), middle, tip))
        scene.set_at(tip, "#7ba699")


def grove(c, x, y, lit, age, *, celebrate=False):
    """Draw a 472×216 scene whose firefly tail displays the current stored Q."""
    moving = not c.reduced_motion
    time = c.animation_time if moving else 0.0
    tick = max(0.0, min(1.0, age / .52)) if moving and age is not None else 1.0
    hop = round(11 * sin(pi * tick)) if tick < 1 else 0
    drift = round(4 * sin(time * 1.27))
    hover = round(3 * sin(time * 2.45 + .12))
    left, top = 76 + drift, 14 + hover - hop
    tail_x, tail_y = left + 58, top + 36

    scene = _glade().copy()
    if moving:
        for i in (0, 3, 6):
            sx, sy = _STARS[i]
            if sin(time * 1.55 + i) > .77:
                _spark(scene, sx, sy, "#8eb5bc")
    _reaction(scene, tail_x, tick, lit, celebrate, time, moving)
    if lit:
        scene.blit(_radiance(), (tail_x - 37, tail_y - 37))
    feather = int(time * 11) % 4 if moving else 1
    blink = moving and 3.72 < time % 3.9 < 3.84
    scene.blit(_firefly(bool(lit), feather, blink, bool(celebrate)), (left, top))
    scene.blit(_canopy(), (0, 0))
    _reeds(scene, tick)
    c.screen.blit(pg.transform.scale(scene, _DISPLAY), (x, y))
