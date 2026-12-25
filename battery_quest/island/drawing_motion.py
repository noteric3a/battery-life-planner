"""Mechanical cues for example circuits. Readings always come from the selected case."""

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.common.contact_motion import along, arc_lengths


def pose(c, item, target, duration=.36):
    """Allow a lead to return from its current position mid-move."""
    slide = c.menu.motion(c, ("drawing", item), float(target), duration)
    return slide.value(c.animation_time)


def corners(c, bounds, color, amount=0):
    rect = pg.Rect(bounds).inflate(2 * amount, 2 * amount)
    for x, dx in ((rect.left, 9), (rect.right, -9)):
        for y, dy in ((rect.top, 9), (rect.bottom, -9)):
            pg.draw.lines(c.screen, color, False, ((x + dx, y), (x, y), (x, y + dy)), 3)


def seat(c, item, target, bounds, color=GOLD):
    """Mark the exact component that just changed with two approaching pairs of brackets."""
    slide = c.menu.motion(c, ("fit", item), float(target), .35)
    if c.reduced_motion or slide.origin == slide.target:
        return
    phase = (c.animation_time - slide.start) / slide.duration
    if 0 <= phase < 1:
        corners(c, bounds, color if phase < .75 else MINT, round(12 * (1 - phase) ** 2))


def post(c, pos, color):
    pg.draw.circle(c.screen, INK, pos, 8)
    pg.draw.circle(c.screen, color, pos, 6)
    pg.draw.circle(c.screen, INK, pos, 3)
    c.box((pos[0] - 3, pos[1] - 4, 3, 2), WHITE)


def jumper(c, item, unplugged, route):
    """Slide the gold collar along a bent jumper. The conductor itself updates at once."""
    position = pose(c, item, unplugged)
    if position <= 0 or position >= 1:
        return
    lengths = arc_lengths(route)
    post(c, along(route, lengths, position * lengths[-1])[1], GOLD)


def sample_ring(c, item, state, pos, color):
    """Indicate the held sample without replacing its exact position with a tweened one."""
    slide = c.menu.motion(c, ("sample", item), float(state), .42)
    if not c.reduced_motion and slide.origin != slide.target:
        phase = (c.animation_time - slide.start) / slide.duration
        if 0 <= phase < 1:
            pg.draw.circle(c.screen, color, pos, 8 + round(10 * (1 - phase)), 2)
