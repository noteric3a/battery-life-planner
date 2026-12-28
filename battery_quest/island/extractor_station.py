"""A powered extractor that responds to the player's protected driver signal."""

from functools import cache

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, RED, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, center


STATES = {"0": "Fan idle", "1": "Fan running", "?": "No signal", "!": "Check wiring"}
COLORS = {"0": FOAM, "1": MINT, "?": GOLD, "!": RED}


def command(g):
    """Observe the output reaching L, including a miswired or floating input."""
    if g.circuit.short or "L" in g.circuit.bare_leds:
        return "!"
    return g.live.actual if g.live and "L" in g.pins else "?"


@cache
def fan_art(signal, step=0):
    """Draw the impeller and outlet; air only follows a driven high signal."""
    image = pg.Surface((39, 19), pg.SRCALPHA)
    color = COLORS[signal]
    image.fill("#182839", (1, 1, 22, 17))
    image.fill("#658b9d", (2, 2, 20, 14))
    image.fill("#315163", (3, 3, 18, 13))
    for x, y in ((3, 3), (20, 3), (3, 14), (20, 14)):
        image.set_at((x, y), "#b4d0cf")
    image.fill("#7898a6", (22, 5, 6, 9))
    image.fill("#20394b", (23, 7, 5, 5))
    pg.draw.circle(image, DEEP, (12, 9), 7)
    if signal in ("?", "!"):
        if signal == "?":
            pg.draw.lines(image, color, False, ((9, 6), (9, 4), (14, 4), (15, 6), (12, 9), (12, 10)), 2)
        else:
            image.fill(color, (11, 4, 2, 6))
        image.fill(color, (11, 12, 2, 2))
    else:
        blades = (((0, -5), (3, -4)), ((4, -4), (5, -1)), ((5, 0), (4, 3)), ((4, 4), (1, 5)))
        tip, tail = blades[step]
        for a, b in ((1, 1), (-1, -1)):
            pg.draw.polygon(image, color, ((12, 9), (12 + a * tip[0], 9 + b * tip[1]),
                                            (12 + a * tail[0], 9 + b * tail[1])))
        pg.draw.circle(image, "#c6d5d8", (12, 9), 2)
        if signal == "1":
            for y, x in ((6, 27 + step), (12, 29 + step)):
                pg.draw.line(image, MINT, (x, y), (x + 6, y))
                pg.draw.lines(image, MINT, False, ((x + 4, y - 2), (x + 6, y), (x + 4, y + 2)))
    return image


def fan(c, signal, age, area):
    step = int(age * 8) % 4 if signal == "1" and age is not None and not c.reduced_motion else 0
    image = pg.transform.scale(fan_art(signal, step), area.size)
    c.screen.blit(image, area)


def request_badge(c, name, bit, pos):
    x, y = pos
    c.box((x - 14, y - 9, 28, 18), MINT if bit else DEEP, EDGE if bit != 1 else None)
    tint = GOLD if bit is None else INK if bit else WHITE
    center(c, f"{name}?" if bit is None else name, pos, 15, tint)


def draw_extractor(g, area):
    """Pair the three physical requests with the actual fan state."""
    c, signal = g.c, command(g)
    c.box(area, DEEP)
    compact = area.h <= 25
    if compact:
        for i, name in enumerate("ABC"):
            bit = g.live.levels.get(name) if g.live else None
            request_badge(c, name, bit, (area.x + 15 + i * 33, area.centery))
    blower = pg.Rect(area.x + 101, area.y + 1, 48, 22) if compact else pg.Rect(area.x + 33, area.y + 4, 104, 49)
    fan(c, signal, g.now, blower)
    center(c, STATES[signal], (area.x + (228 if compact else 210), area.centery), 19, COLORS[signal])
