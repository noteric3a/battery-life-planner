"""A two-rail sketch for the power step in a guide's example wiring plan."""

from functools import lru_cache

import pygame as pg

from battery_quest.common.console import INK, WHITE, font
from battery_quest.island.island_art import center


RAILS = (("+", "5 V", "#ac3430"), ("−", "0 V", "#175d94"))


def supply_rows(lesson):
    """Use the plan's own modules. Extra parts in a player's solution are not required."""
    parts = tuple(m for m in lesson.modules if m.power)
    if not any(m.ground or m.enable for m in parts):
        return ()
    columns = []
    for part in parts:
        power, low = part.power, part.ground or part.enable
        if part.enable:
            # Keep the round contact ID distinct from the role printed on the chip.
            power += "  Power (P+)"
            low += "  Enable (EN)"
        columns.append((power, low.replace("-", "−")))
    return tuple(zip(*columns, strict=True))


@lru_cache(maxsize=128)
def layout(rows, width):
    """Align a chip's two contacts vertically and leave visible wire between badges."""
    available = width - 110
    for size in range(29, 15, -1):
        face = font(size)
        widths = [max(face.size(label)[0] for label in pair) + 22 for pair in zip(*rows, strict=True)]
        if sum(widths) + len(widths) * 17 <= available:
            break
    gap = min(45, (available - sum(widths)) // len(widths))
    offset = (width - 110 - sum(widths) - len(widths) * gap) // 2
    columns = []
    right = offset + 110
    for w in widths:
        columns.append((right + gap, w))
        right += gap + w
    return size, offset, columns


def draw(c, rows, box, age):
    """Trace one rail, then the other. Every pin stays readable throughout."""
    size, offset, columns = layout(rows, box.w)
    for i, ((sign, volts, color), row) in enumerate(zip(RAILS, rows, strict=True)):
        y = box.y + 19 + i * 46
        x = box.x + offset
        last = max(j for j, label in enumerate(row) if label)
        c.box((x, y - 19, 110, 38), color)
        pg.draw.circle(c.screen, WHITE, (x + 23, y), 15)
        c.box((x + 14, y - 2, 18, 4), color)
        if sign == "+":
            c.box((x + 21, y - 9, 4, 18), color)
        center(c, volts, (x + 70, y), 29)
        c.box((x + 110, y - 4, columns[last][0] - offset - 108, 8), color)
        for j, (label, (left, width)) in enumerate(zip(row, columns, strict=True)):
            if not label:
                continue
            pad = pg.Rect(box.x + left, y - 19, width, 38)
            flash = age - .52 * i - .085 * j
            lit = not c.reduced_motion and 0 <= flash < .21
            c.box(pad, color)
            c.box(pad.inflate(-6, -6), WHITE if not lit else "#ffe08a")
            center(c, label, pad.center, size, INK)
