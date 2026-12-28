"""Compare a lamp loop with a proposed fork on the guide's diagram card."""

import pygame as pg

from battery_quest.common.console import MINT, WHITE, font
from battery_quest.island.island_art import DEEP, EDGE, SUN, center
from battery_quest.island.island_branches import miniature
from battery_quest.island.island_polarity import supply
from battery_quest.island.island_pulse import LOW_TRACE, YELLOW, pulse


def draw_fork_row(c, title, diagram, y, age, *, currents=()):
    """Draw the real order of parts and the current split when there is one."""
    c.box((125, y - 87, 1030, 174), DEEP, EDGE)
    center(c, title, (236, y - 22), 24, WHITE)
    reading = diagram.caption(21)
    size = 31
    while size > 19 and font(size, True).size(reading)[0] > 192:
        size -= 2
    center(c, reading, (236, y + 22), size, MINT if age is not None else SUN, True)
    left, right = 389, 1102
    count = len(diagram.before) + max(map(len, diagram.lanes)) + len(diagram.after)
    pitch = (right - left - 90) / count
    start = left + 45 + round(pitch * len(diagram.before))
    end = right - 45 - round(pitch * len(diagram.after))
    heights = (y - 40, y + 40) if len(diagram.lanes) == 2 else (y,)
    paths = [((left, y), (start, y), (start, h), (end, h), (end, y), (right, y))
             if h != y else ((left, y), (right, y)) for h in heights]
    widest = max(currents, default=0)
    ink = YELLOW if age is not None else LOW_TRACE
    for i, path in enumerate(paths):
        flow = currents[i] / widest if widest else 0
        width = 3 + round(6 * flow) if widest else 5
        pg.draw.lines(c.screen, ink, False, path[1:-1] if widest else path, width)
        if age is not None and not (widest or c.reduced_motion):
            pulse(c.screen, path, (age % 2.8) / 2.6, radius=6)
    if widest:
        for a, b in ((left, start), (end, right)):
            # The common run carries the current from both paths.
            pg.draw.line(c.screen, ink, (a, y), (b, y), 11)
    lights = diagram.side_lights()
    for i, (lane, h) in enumerate(zip(diagram.lanes, heights, strict=True)):
        if age is not None:
            radius = 4 + round(4 * currents[i] / widest) if widest else 6
            if c.reduced_motion:
                pulse(c.screen, ((start + 6, h), (start + 43, h)), 0, steady=True, radius=radius)
            elif widest:
                pulse(c.screen, paths[i], (age % 2.8) / 2.6, radius=radius)
        draw_parts(c, lane, start, end, h, lights, current=currents[i] if widest else None)
    draw_parts(c, diagram.before, left + 45, start, y, lights)
    draw_parts(c, diagram.after, end, right - 45, y, lights)
    supply(c, left, y, True)
    supply(c, right, y, False)


def draw_parts(c, parts, left, right, y, lights, *, current=None):
    for i, part in enumerate(parts):
        x = left + round((right - left) * (i + .5) / len(parts))
        image = pg.transform.scale_by(miniature(part, True, True, lights if part.led else None), 2)
        c.screen.blit(image, image.get_rect(center=(x, y)))
        if part.ohms:
            caption = f"{part.ohms:g} Ω"
            if current is not None and len(parts) == 1:
                caption += f" · {current:.2f} mA"
                center(c, caption, (x, y + 26), 20, WHITE)
            else:
                center(c, caption, (x, y + 30), 22, WHITE)
