"""An operable switch with the same travel as the slider on the board."""

from math import cos, sin

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.console import GOLD, MINT, WHITE


BRIDGE = pg.Rect(950, 508, 302, 39)
FIND_SWITCH = pg.Rect(956, 568, 290, 38)
LOGIC = pg.Rect(950, 600, 302, 39)
METER = pg.Rect(950, 600, 148, 39)
DARK = "#091d32"
DIM = "#a4bccf"


def contact(c, x, y, position, muted, compact):
    """Swing the blade around its left contact on a two-pixel grid."""
    length = 9 if compact else 14
    angle = (.91 if compact else .58) * position
    span = round(length * cos(angle))
    rise = round(length * sin(angle))
    color = DIM if muted else GOLD if position else MINT
    steps = [(x + 2 * i, y - 2 * round(rise * i / span)) for i in range(span + 1)]
    for size, ink in ((6, DARK), (4, color)):
        for a, b in steps:
            c.box((a - size // 2, b - size // 2, size, size), ink)
    for i in (0, length):
        a = x + 2 * i
        c.box((a - 5, y - 5, 10, 10), DARK)
        c.box((a - 3, y - 3, 6, 6), color if not i or not rise else DIM)
        c.box((a - 1, y - 1, 2, 2), WHITE)


def draw(g, rect, *, compact=False, hot=None):
    """Show the switch and its next action, with a compact face for projected tools."""
    c = g.c
    compact = compact or rect == METER
    muted = bool(g.switch_pause)
    action = "Paused" if muted else "Close" if g.switch_open else "Open"
    label = action if compact else ("Switch paused" if muted else f"{action} switch")
    age = None if c.reduced_motion else g.motion.input_age(g, "S1")
    if hot is None:
        c.game_button(rect, label, g.flip_switch, muted=muted, age=age)
    else:
        board_buttons.draw(c, rect, label, hot=hot, muted=muted, age=age)
    y = rect.centery - 1 + board_buttons.face_depth(age, muted=muted)
    x = rect.left + (13 if compact else 20)
    contact(c, x, y + 5, g.motion.position(g, None, g.switch_open), muted, compact)
    if c.wire_keys and not muted:
        return
    x = rect.right - (20 if compact else 29)
    c.box((x - 11, y - 11, 22, 22), DARK)
    if muted:
        for dx in (-5, 2):
            c.box((x + dx, y - 6, 4, 12), GOLD)
    else:
        c.box((x - 9, y - 9, 18, 18), WHITE)
        key = board_buttons.caption("1", DARK, 18, 28, False)
        c.screen.blit(key, key.get_rect(center=(x, y)))
