"""Render the event history from the Signal Deck's timing mission."""

import pygame as pg

from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center


CARD = (350, 182, 832, 310)
PLOT_X = 542
CELL = 103
WINDOW = 6
RISE, FALL = 32, 72
ROWS = (("Now (D)", 304, GOLD), ("Clock", 371, FOAM), ("Saved (Q)", 438, MINT))
DARK, GRID, GUIDE = "#071928", "#193d4c", "#35616a"
SWEEP_TIME = .44


def _level(y, bit):
    return y + (12 if not bit else -12)


def _trace_line(c, points, ink):
    """Give each printed signal a dark border against the grid."""
    pg.draw.lines(c.screen, DARK, False, points, 8)
    pg.draw.lines(c.screen, ink, False, points, 4)


def draw_pair(c, trial, age):
    """One edge per sketch. Spacing shows order, not the player's elapsed time."""
    c.box(CARD, DARK, EDGE)
    for x, title, edge in ((358, "Caught", trial.caught), (770, "Missed", trial.missed)):
        c.box((x, 190, 404, 294), DEEP, GUIDE)
        c.box((x + 5, 195, 394, 49), SEA)
        c.text(title, x + 15, 210, 18, SUN, True)
        center(c, f"At Tick    A {edge.inputs >> 1}   B {edge.inputs & 1}", (x + 282, 219), 19, WHITE)
        # The leading and trailing edges are the observed pulse enclosing the
        # catch, or the pulse that finished before the winning Tick.
        left, start, stop, right = x + 103, x + 144, x + 249, x + 345
        rise = x + (194 if edge.live else 284)
        for row, (label, _, ink) in enumerate(ROWS):
            y = 282 + row * 64
            c.box((x + 7, y - 28, 390, 56), DARK, GRID)
            center(c, label.split()[0], (x + 52, y), 21, ink)
            for bit in (0, 1):
                c.box((left, _level(y, bit), right - left, 2), GRID)
            if row == 0:
                changes, value = ((start, 1), (stop, 0)), 0
            elif row == 1:
                changes, value = ((rise, 1), (rise + 38, 0)), 0
            else:
                changes, value = ((rise, edge.saved),), edge.before
            points = [(left, _level(y, value))]
            for at, value in changes:
                points.extend(((at, points[-1][1]), (at, _level(y, value))))
            _trace_line(c, [*points, (right, points[-1][1])], ink)
        for y in range(253, 436, 10):
            c.box((rise - 1, y, 3, 6), WHITE)
        for y, bit, ink in ((282, edge.live, GOLD), (410, edge.saved, MINT)):
            c.box((rise - 6, _level(y, bit) - 6, 13, 13), ink, DARK)
            c.box((x + 357, y - 17, 32, 34), GRID, ink)
            center(c, bit, (x + 373, y), 18, ink, True)
        if age is not None and 0 <= age < .65 and not c.reduced_motion:
            y = round(_level(282, edge.live) + 128 * age / .65)
            c.box((rise - 6, y - 6, 13, 13), WHITE, DEEP)
        center(c, f"Tick read {edge.live}    Saved {edge.saved}", (x + 202, 460), 21, WHITE)


def _data_step(c, x, y, old, new, ink):
    edge = x + RISE
    before, after = _level(y, old), _level(y, new)
    _trace_line(c, ((x, before), (edge, before), (edge, after), (x + CELL, after)), ink)


def _guides(c, samples, last_tick):
    """Draw the shared scale and mark the clock edges before drawing the data."""
    right = PLOT_X + CELL * WINDOW
    for i, (title, y, ink) in enumerate(ROWS):
        c.box((367, y - 30, 797, 62), DARK, GRID)
        c.text(title, 377, y - 12, 19, ink)
        if i != 1:
            bit = samples[-1][1 if i == 0 else 2]
            c.box((486, y - 14, 25, 28), GRID, ink)
            center(c, bit, (498, y), 17, ink, True)
        for bit in (0, 1):
            py = _level(y, bit)
            center(c, bit, (527, py), 15, FOAM)
            c.box((PLOT_X, py, right - PLOT_X, 1), GRID)
    if len(samples) > 1:
        active = PLOT_X + CELL * (len(samples) - 2)
        c.box((active, 272, CELL, 198), "#112e3a")
    for i, (action, _, _) in enumerate(samples[1:]):
        x = PLOT_X + i * CELL
        tick = action == "Tick"
        newest = i == len(samples) - 2
        ink = MINT if tick else GOLD
        c.box((x + 3, 239, CELL - 7, 26), SEA, ink if newest else EDGE)
        center(c, "Tick" if tick else f"Switch {action}", (x + CELL // 2, 252), 18, ink if newest else WHITE)
        if tick:
            ink = "#65a59a" if i == last_tick else GUIDE
            edge = x + RISE
            for y in range(271, 465, 9):
                c.box((edge - 1, y, 3, 5), ink)
            pg.draw.polygon(c.screen, ink, ((edge, 266), (edge - 5, 273), (edge + 5, 273)))


def _sweep(c, x, old, new, age):
    """Follow the newest event without hiding its values during the animation."""
    clock = new[0] == "Tick"
    delta = 8 + round((CELL - 16) * age / SWEEP_TIME)
    rows = (1, 2) if clock else (0,)
    for i in rows:
        _, y, ink = ROWS[i]
        if i == 1:
            bit = RISE <= delta < FALL
        else:
            bit = (old if delta < RISE else new)[1 if i == 0 else 2]
        py = _level(y, bit)
        c.box((x + delta - 6, py - 6, 13, 13), DARK)
        c.box((x + delta - 4, py - 4, 9, 9), ink)
        c.box((x + delta - 2, py - 2, 5, 5), WHITE)


def draw_trace(c, samples, age):
    """Paint six actions and carry their predecessor's state into the left edge."""
    samples = samples[-(WINDOW + 1):]
    events = samples[1:]
    last_tick = max((i for i, (action, _, _) in enumerate(events) if action == "Tick"), default=-1)

    c.box(CARD, DARK, EDGE)
    c.box((354, 186, 824, 302), DEEP, GUIDE)
    c.box((359, 191, 814, 42), SEA)
    c.text("Timing trace", 375, 202, 19, SUN, True)
    center(c, "Action order", (783, 212), 18, FOAM)
    c.box((844, 211, 16, 3), FOAM)
    pg.draw.polygon(c.screen, FOAM, ((861, 207), (868, 212), (861, 217)))
    c.box((942, 198, 220, 28), DARK, GUIDE)
    status = f"Last Tick saved {events[last_tick][2]}" if last_tick >= 0 else f"Saved holds {samples[-1][2]}"
    center(c, status, (1052, 212), 18, MINT)

    _guides(c, samples, last_tick)
    now, clock, saved = ROWS
    if not events:
        for row, bit in zip(ROWS, (samples[0][1], 0, samples[0][2]), strict=True):
            y = _level(row[1], bit)
            _trace_line(c, ((PLOT_X, y), (PLOT_X + RISE, y)), row[2])
        return

    for i, (old, current) in enumerate(zip(samples[:-1], events, strict=True)):
        x = PLOT_X + i * CELL
        _data_step(c, x, now[1], old[1], current[1], now[2])
        low, high = _level(clock[1], 0), _level(clock[1], 1)
        points = ((x, low), (x + CELL, low))
        if current[0] == "Tick":
            points = ((x, low), (x + RISE, low), (x + RISE, high),
                      (x + FALL, high), (x + FALL, low), (x + CELL, low))
        _trace_line(c, points, clock[2])
        _data_step(c, x, saved[1], old[2], current[2], saved[2])
    if not c.reduced_motion and age is not None and 0 <= age < SWEEP_TIME:
        _sweep(c, PLOT_X + (len(events) - 1) * CELL, samples[-2], samples[-1], age)
