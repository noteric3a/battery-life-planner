"""A short record of moves, with D and Q transitions aligned to their clock arrow."""

from typing import NamedTuple

import pygame as pg

from battery_quest.island.gate_display import TRACE
from battery_quest.island.island_art import DEEP, FOAM, center


class Step(NamedTuple):
    action: str
    data: int | None
    saved: int


def draw_bit(c, x, y, width, previous, bit, *, size=22):
    """Break the trace at unknown samples. Label both heights for color-independent reading."""
    edge = x + width // 4
    mark = x + width * 2 // 3
    if previous is not None:
        start = y + (9 if previous == 0 else -9)
        pg.draw.line(c.screen, TRACE[previous], (x, start), (edge, start), 3)
    if bit is None:
        center(c, "?", (mark, y), size, FOAM, True)
        return
    end = y + (9 if bit == 0 else -9)
    if previous is not None:
        pg.draw.line(c.screen, TRACE[bit], (edge, start), (edge, end), 3)
    pg.draw.line(c.screen, TRACE[bit], (edge, end), (x + width, end), 3)
    label = pg.Rect(0, 0, size + 12, size + 8)
    label.center = mark, end
    c.box(label, DEEP)
    center(c, bit, (mark, end), size, TRACE[bit], True)
