"""Pixel boats and the two beacons on the Battery Watch chart."""

from functools import lru_cache
from math import sin

import pygame as pg

from battery_quest.common.console import MINT, WHITE
from battery_quest.workbench.watch_plan import EAST, WEST


WATER = "#103550"
NIGHT = "#0a1931"
COLORS = {WEST: "#87deff", EAST: "#ffaf72"}


def signal(screen, center, shore, ink, radius):
    """Give each shore a symbol that's independent of the light's color."""
    x, y = center
    if shore == WEST:
        pg.draw.polygon(screen, ink, ((x, y - radius), (x + radius, y + radius - 1),
                                      (x - radius, y + radius - 1)))
    else:
        pg.draw.circle(screen, ink, center, radius)


@lru_cache(maxsize=8)
def boat(ink, scale):
    sprite = pg.Surface((18, 12), pg.SRCALPHA)
    sprite.fill(NIGHT, (3, 4, 10, 6))
    sprite.fill(ink, (5, 1, 2, 4))
    sprite.fill(WHITE, (4, 3, 8, 2))
    sprite.fill("#39789e", (5, 5, 6, 2))
    sprite.fill(WHITE, (8, 5, 1, 2))
    sprite.fill(NIGHT, (0, 7, 18, 2))
    sprite.fill(ink, (1, 8, 16, 1))
    sprite.fill(ink, (2, 9, 13, 1))
    sprite.fill(ink, (4, 10, 9, 1))
    sprite.fill("#4a829d", (3, 11, 11, 1))
    return pg.transform.scale_by(sprite, scale)


def tower(scene, x, shore, lit, span):
    tint = COLORS[shore]
    if lit:
        reach = x + (span if shore == WEST else -span)
        pg.draw.polygon(scene, "#497fa1" if shore == WEST else "#a56354",
                        ((x, 22), (reach, 15), (reach, 30)))
        pg.draw.line(scene, tint, (x, 22), (reach, 23))
    for i in range(4):
        scene.fill(NIGHT, (x - 4 - i, 26 + i * 4, 9 + i * 2, 5))
        scene.fill(tint if i % 2 else WHITE, (x - 3 - i, 26 + i * 4, 7 + i * 2, 4))
        scene.fill("#406482", (x + 2 + i, 26 + i * 4, 2, 4))
    scene.fill(NIGHT, (x - 6, 17, 13, 10))
    scene.fill(tint, (x - 7, 25, 15, 1))
    scene.fill(tint, (x - 4, 15, 9, 2))
    scene.fill(tint, (x - 1, 13, 3, 2))
    signal(scene, (x, 21), shore, WHITE if lit else tint, 4)
    if lit:
        for dx in (-9, 9):
            scene.fill(WHITE, (x + dx, 19, 2, 3))


def draw(c, pos, lit, dawn, age):
    """Only the simulated relay can light the towers. Leave the result visible."""
    scene = pg.Surface((112, 60))
    sky = ("#455688", "#af7588", "#ffb277") if dawn else ("#19264c", "#343265", "#754e78")
    for y, color in zip((0, 20, 30), sky, strict=True):
        scene.fill(color, (0, y, 112, 39 - y))
    if dawn:
        pg.draw.circle(scene, "#ffe8a0", (56, 34), 9)
    else:
        for x, y in ((9, 5), (26, 12), (41, 5), (70, 11), (84, 5), (107, 13)):
            scene.fill(WHITE, (x, y, 1, 1))
        pg.draw.circle(scene, "#fff2ba", (57, 11), 6)
        pg.draw.circle(scene, sky[0], (60, 9), 5)
    scene.fill(WATER, (0, 39, 112, 21))
    for i in range(6):
        scene.fill("#ffb879" if dawn else "#77a4ca", (51 + i % 3 * 2, 39 + i * 3, 11 - i, 1))
    for x, shore in ((16, WEST), (95, EAST)):
        scene.fill(NIGHT, (x - 16, 42, 33, 3))
        scene.fill(NIGHT, (x - 12, 40, 24, 3))
        tower(scene, x, shore, lit & shore, 16 + round(23 * min(1, age * 4)))
    drift = 0 if c.motion_time is None else c.motion_time
    for y in (46, 51, 57):
        for x in range(1, 110, 19):
            scene.fill("#35799b", (x + round(3 * sin(y + x + drift)), y, 8, 1))
    scene.blit(boat(MINT, 1), (47, 40 + round(sin(drift * 2))))
    c.screen.blit(pg.transform.scale_by(scene, 3), pos)
