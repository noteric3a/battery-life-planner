"""Pixel frames for parts in a tray, library or catalog."""

from functools import lru_cache

import pygame as pg

from battery_quest.common.board_buttons import RIM, step
from battery_quest.common.console import GOLD, MINT


@lru_cache(maxsize=64)
def tile(size, bay, active, mounted, full):
    """Keep the silhouette, hardware and caption inside the original touch area."""
    image = pg.Surface(size, pg.SRCALPHA)
    box = image.get_rect()
    fill, recess, light, edge = ("#264864", "#172f48", "#83aac2", "#446985")
    if mounted:
        fill, recess, light, edge = ("#184955", "#103544", MINT, "#37887e")
    elif full:
        fill, recess, light, edge = ("#1a3047", "#11273b", "#647c90", "#334c67")
    if active:
        light, edge = "#fff3ab", GOLD
        fill, recess = ("#225b5e" if mounted else "#335472"), "#14293e"
    step(image, box, RIM, 4)
    step(image, box.inflate(-2, -2), edge, 3)
    step(image, box.inflate(-4, -5), fill, 3)
    image.fill(light, (6, 1, box.w - 12, 2 if active else 1))
    image.fill(light, (2, 5, 2, box.h - 11))
    image.fill(recess, (5, 4, bay - 7, box.h - 9))
    image.fill(edge, (bay - 2, 5, 1, box.h - 11))
    for x, w in ((8, 8), (18, 3)):
        image.fill(light, (x, 2, w, 1))
    return image


def part_tile(c, rect, bay, *, active=False, mounted=False, full=False, paused=False):
    """A glint follows focus. Only the sprite lifts, keeping every pin label still."""
    c.screen.blit(tile(rect.size, bay, active, mounted and not paused, full or paused), rect)
    phase = c.menu.slide(c, ("part", rect.topleft), int(active))
    if not c.reduced_motion and 0 < phase < 1:
        x = rect.x + 6 + round((rect.w - 28) * phase)
        c.box((x, rect.y + 1, 16, 2), "#fff9db")
        c.box((x + 6, rect.y, 4, 4), "#fff9db")
    if active:
        # Inset brackets distinguish focus from the check on a mounted part.
        inset = round(4 * (1 - phase))
        for y, dy in ((rect.y + 4, 1), (rect.bottom - 6, -1)):
            x = rect.right - 6 - inset
            c.box((x - 5, y, 7, 2), GOLD)
            c.box((x, min(y, y + 5 * dy), 2, 7), GOLD)
    if paused:
        # The card stays in the tray while a player holds a lead. A second
        # press only animates the rim, without shaking the board or its pins.
        if not c.reduced_motion and c.press_point and rect.collidepoint(c.press_point):
            t = min(1, c.press_age / .22)
            x = rect.x + 6 + round((rect.w - 28) * t)
            c.box((x, rect.bottom - 4, 16, 3), GOLD)
        return 0
    return 0 if c.reduced_motion else -round(2 * phase)


def pause_mark(c, rect):
    """Match the two yellow bars on a paused input button."""
    x, y = rect.left + 4, rect.top + 3
    c.box((x, y, 16, 14), RIM)
    for dx in (3, 9):
        c.box((x + dx, y + 2, 4, 10), GOLD)


def placed_tick(c, rect):
    """Show a tick even when an unpowered part and its mounted copy look identical."""
    x, y = rect.x + 4, rect.y + 3
    c.box((x, y, 14, 11), RIM)
    for dx, dy in ((1, 4), (3, 6), (5, 8), (7, 6), (9, 4), (11, 2)):
        c.box((x + dx, y + dy, 2, 2), MINT)
