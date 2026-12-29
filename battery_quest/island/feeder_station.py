"""Show the separate sample feeder motor controlled by the LED at L."""

from functools import cache

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, MINT, RED, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA


STOP = 12


def command(circuit, row):
    """Distinguish a known stop command from a disconnected or unsafe driver."""
    if circuit.short or "L" in circuit.bare_leds:
        return "!"
    return row.actual if row and "L" in circuit.pins else "?"


def status(drive, full):
    if drive == "1":
        return "Running full" if full == 1 else "Feeding"
    return {"0": "Stopped", "!": "Check wiring"}.get(drive, "No signal")


def tint(drive, full):
    if drive == "1":
        return RED if full == 1 else MINT
    return {"0": FOAM, "!": RED}.get(drive, GOLD)


@cache
def belt_art(drive, full, phase):
    """A spinning belt and a filled tray stay independent even during a fault."""
    art = pg.Surface((62, 22), pg.SRCALPHA)
    color = tint(drive, full)
    art.fill("#436981", (2, 9, 37, 8))
    art.fill("#99b2b8", (2, 9, 37, 2))
    for x in (5, 35):
        pg.draw.circle(art, DEEP, (x, 13), 3)
        art.set_at((x, 13), color)
        art.fill(EDGE, (x, 17, 2, 4))
    if drive == "1":
        for x in range(7, 32, 7):
            art.fill(color, (x + phase, 12, 3, 2))
        art.fill("#e9ad62", (16 + phase * 2, 3, 8, 6))
        art.fill(WHITE, (17 + phase * 2, 3, 6, 1))
    pg.draw.lines(art, "#9dc1cc", False, ((44, 10), (44, 18), (58, 18), (58, 10)), 2)
    if full == 1:
        art.fill("#b97853", (46, 5, 11, 12))
        art.fill(GOLD, (46, 5, 11, 2))
        art.fill(GOLD, (46, 10, 11, 1))
    elif full is None:
        pg.draw.lines(art, GOLD, False, ((49, 4), (54, 4), (54, 7), (51, 10)), 1)
        art.set_at((51, 13), GOLD)
    return art


def display(g, area):
    """Show the actual motor command and tray sensor on both board layouts."""
    c, row = g.c, g.live
    drive = command(g.circuit, row)
    levels = row.levels if row and not g.circuit.short else {}
    full = levels.get("C")
    phase = int(g.now * 9) % 4 if drive == "1" and not c.reduced_motion else 0
    compact = area.h <= 25
    c.box(area, DEEP)
    for i, pin in enumerate("AB"):
        bit = levels.get(pin)
        cell = pg.Rect(area.x + 4 + 29 * i, area.y + 3, 25, area.h - 6)
        c.box(cell, SEA, EDGE)
        board_text.show(c, cell, f"{pin}{bit if bit is not None else '?'}", MINT if bit else FOAM, 16, centered=True)
    sensor = "C Full" if full else "C Room" if full == 0 else "C ?"
    board_text.show(c, (area.x + 60, area.y, 59, area.h), sensor, GOLD if full != 0 else FOAM, 16, centered=True)
    sprite = belt_art(drive, full, phase)
    if not compact:
        sprite = pg.transform.scale(sprite, (92, 33))
    c.screen.blit(sprite, sprite.get_rect(midleft=(area.x + 123, area.centery)))
    x = area.x + (187 if compact else 219)
    board_text.show(c, (x, area.y, area.right - x - 2, area.h), status(drive, full), tint(drive, full),
                    20 if compact else 18, rows=1 if compact else 2, centered=True)
