"""A switch model of the known practice bits, separate from the board wiring."""

import pygame as pg

from battery_quest.common.console import INK, MINT, WHITE
from battery_quest.common.contact_motion import along, arc_lengths
from battery_quest.island.gate_display import HIGH, LOW, SWITCHES, TRACE
from battery_quest.island.island_art import DEEP, EDGE, center


FACE = pg.Rect(288, 164, 378, 201)
LEFT, RIGHT = 347, 646
ONE, ZERO = (315, 250), (315, 338)


def paths(module, bits):
    """Contacts close at the named bit. A row is one series path to a high output."""
    return tuple(tuple(bits[i] == required for i, required in row) for row in SWITCHES[module.op])


def lever(c, x, y, closed, left, right):
    """Seat a closed contact at once. Only animate the extra lift above a real gap."""
    a, b = (x - 25, y), (x + 25, y)
    lift = c.menu.slide(c, ("gate lever", x, y), 0 if closed else 10)
    tip = b if closed else (x + 19, y - 14 - round(lift))
    pg.draw.line(c.screen, left, a, tip, 6)
    for point, ink in ((a, left), (b, right)):
        pg.draw.circle(c.screen, ink, point, 8)
        pg.draw.circle(c.screen, DEEP, point, 3)
    if not closed:
        pg.draw.circle(c.screen, WHITE, tip, 4)


def branch(c, module, row, states, y, output):
    """Color each segment from whichever end can reach it, including the far side of a gap."""
    centers = (491,) if len(row) == 1 else (419, 564)
    start = LEFT
    ink = HIGH
    for k, ((i, required), closed, x) in enumerate(zip(row, states, centers, strict=True)):
        pg.draw.line(c.screen, ink, (start, y), (x - 25, y), 5)
        after = ink
        if not closed:
            after = TRACE[output] if all(states[k + 1:]) else EDGE
        lever(c, x, y, closed, ink, after)
        pin = module.pins[i]
        label = f"{pin} = {required}" if closed else f"{pin} needs {required}"
        center(c, label, (x, y - 39), 21, MINT if closed else WHITE)
        start, ink = x + 25, after
    pg.draw.line(c.screen, ink, (start, y), (RIGHT, y), 5)


def marker(screen, route, bit, progress):
    """A hollow zero leaves the continuous blue line visible through its center."""
    lengths = arc_lengths(route)
    point = along(route, lengths, 20 + progress * (lengths[-1] - 30))[1]
    pg.draw.circle(screen, TRACE[bit], point, 10, 4)
    pg.draw.circle(screen, WHITE, point, 9, 2)
    if bit:
        pg.draw.circle(screen, WHITE, point, 6)


def draw(c, module, bits, output, end, phase):
    """Show a driven low return when none of the high paths is complete."""
    pg.draw.rect(c.screen, DEEP, FACE, border_radius=10)
    pg.draw.rect(c.screen, MINT, FACE, 3, border_radius=10)
    layout = SWITCHES[module.op]
    ys = (250,) if len(layout) == 1 else (222, 295)
    result = TRACE[output]
    pg.draw.line(c.screen, HIGH, ONE, (LEFT, ONE[1]), 5)
    pg.draw.line(c.screen, HIGH, (LEFT, ys[0]), (LEFT, ys[-1]), 5)
    pg.draw.line(c.screen, result, (RIGHT, ys[0]), (RIGHT, ZERO[1]), 5)
    pg.draw.line(c.screen, result, (RIGHT, end[1]), end, 6)
    routes = []
    for row, states, y in zip(layout, paths(module, bits), ys, strict=True):
        branch(c, module, row, states, y, output)
        if all(states):
            route = (ONE, (LEFT, ONE[1]), (LEFT, y), (RIGHT, y), (RIGHT, end[1]), end)
            routes.append(route if len(ys) > 1 else (ONE, *route[3:]))

    # One equivalent low-side switch stands in for the chip's output driver.
    pg.draw.line(c.screen, LOW, ZERO, (466, ZERO[1]), 5)
    pg.draw.line(c.screen, result, (516, ZERO[1]), (RIGHT, ZERO[1]), 5)
    lever(c, 491, ZERO[1], output == 0, LOW, result)
    if output == 0:
        routes.append((ZERO, (RIGHT, ZERO[1]), (RIGHT, end[1]), end))
    for x, y, color in ((LEFT, ONE[1], HIGH), (RIGHT, end[1], result)):
        pg.draw.circle(c.screen, color, (x, y), 6)
    if phase is not None and .18 <= phase < 1.80:
        for route in routes:
            marker(c.screen, route, output, (phase - .18) / 1.62)
    for bit, pos in enumerate((ZERO, ONE)):
        pg.draw.circle(c.screen, TRACE[bit], pos, 19)
        center(c, bit, pos, 21, INK, True)


def explain(module, bits, output):
    """Keep the model separate from the actual driven or missing signals below it."""
    out = module.pins[-1]
    if not output:
        return "Every gold path has a gap.", f"The blue path holds {out} at 0 V.", "?"
    count = sum(all(row) for row in paths(module, bits))
    which = "Both gold paths connect." if count == 2 else "A gold path connects."
    return which, f"{out} sends a 1 at 5 V. Try another row.", "bulb"
