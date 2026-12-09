"""Compare the trainer outputs with the goal, one input combination at a time."""

from functools import partial

import pygame as pg

from console import GOLD, MINT, MUTED, RED, TILE, WHITE
from island_art import DEEP, EDGE, FOAM, SEA, SUN, center, wrap


def _columns(x, pins):
    return [x + (2 * i - len(pins) + 1) * 22 for i in range(len(pins))]


def draw_table(g):
    c = g.c
    rows = g.circuit.rows
    memory = "Q0" in g.bits
    pitch = 30 if len(rows) > 8 else 43
    height = 224 + pitch * len(rows)
    top = (784 - height) // 2
    c.box((209, top + 6, 862, height), DEEP)
    c.box((209, top, 862, height), SEA, EDGE)
    c.box((209, top, 862, 5), MINT)
    c.text("TRUTH TABLE", 235, top + 26, 21, SUN, True)
    c.button((872, top + 18, 173, 38), "Back to board", g.back)
    if not rows:
        wrap(c, g.circuit.error, (237, top + 89, 805, 68), 18, RED)
        c.text("Separate the marked connections to test your inputs.", 237, top + 168, 16, FOAM)
        return

    if g.number == 13:
        note = "Choose a row to try it. Read L1 then L0. Binary 01 is one crate and 10 is two."
    elif g.number == 20:
        note = "Q1 Q0 is the count now. L1 L0 shows it. Tick copies the next count, D1 D0, into Q."
    elif memory:
        note = "Q holds the stored bits. Press Tick on the board to copy D into Q."
    else:
        note = "Choose a row to try those buttons on your board. 0 means off and 1 means on."
    c.text(note, 236, top + 66, 17)
    c.box((235, top + 101, 810, 52), DEEP)
    groups = (
        (394, "INPUTS" if not memory else "INPUTS + STATE", tuple(g.bits)),
        (615, "TARGET", g.level.outputs),
        (820, "YOUR BOARD", g.level.outputs),
    )
    for x, title, pins in groups:
        center(c, title, (x, top + 115), 14, FOAM)
        for col, pin in zip(_columns(x, pins), pins):
            center(c, pin, (col, top + 138), 15, WHITE, True)

    live = g.live
    for i, row in enumerate(rows):
        rect = pg.Rect(235, top + 155 + pitch * i, 810, pitch - 2)
        y = rect.centery
        c.box(rect, "#155756" if row is live else TILE if i % 2 else "#163c54")
        if row is live:
            center(c, "Live", (266, y), 15, MINT)
        if not memory:
            if rect.collidepoint(g.pointer):
                pg.draw.rect(c.screen, WHITE, rect, 1)
            c.targets.append((rect, partial(g.try_inputs, row.inputs)))
        for col, bit in zip(_columns(394, row.inputs), row.inputs):
            center(c, bit, (col, y), 17, SUN if bit == "1" else MUTED)
        for col, bit in zip(_columns(615, row.target), row.target):
            center(c, bit, (col, y), 17, WHITE)
        for col, actual, target in zip(_columns(820, row.actual), row.actual, row.target):
            center(c, actual, (col, y), 17, MINT if actual == target else RED)
        status = "Match" if row.passed else "Different"
        if "!" in row.actual:
            status = "Unsafe"
        elif "?" in row.actual:
            status = "Unknown"
        center(c, status, (979, y), 15, MINT if row.passed else RED)

    note = g.circuit.error
    if g.circuit.bare_leds:
        note = "! means the LED has no series resistor. Add one on either side of the LED."
    elif any("?" in row.actual for row in rows):
        note = "? means no signal. " + note
    elif not note:
        note = g.trial[1] if g.trial else "All combinations match. Run Check circuit to finish."
    wrap(c, note, (236, top + height - 53, 807, 48), 16, GOLD if g.circuit.error else FOAM, 3)
