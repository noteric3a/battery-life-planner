"""Read the inputs, clock and saved bits of a one- or two-chip practice circuit."""

import pygame as pg

from battery_quest.common.console import INK, MINT, WHITE
from battery_quest.island.bit_trace import draw_bit
from battery_quest.island.gate_display import GAP, TRACE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_pulse import clock_wave, paused_wave
from battery_quest.island.practice_choice import draw_choice


REVIEW = pg.Rect(1002, 25, 230, 64)
COLUMN = pg.Rect(232, 352, 166, 208)


def column_at(pos, count):
    """Only the visible moves are interactive. The key and empty chart are not."""
    i = int((pos[0] - COLUMN.x) // COLUMN.width)
    if 0 <= i < count and COLUMN.top <= pos[1] < COLUMN.bottom:
        return i


def panel(c, rect, fill, rim=EDGE):
    """Keep all four edges visible when the board is scaled to half size."""
    c.box(rect, fill)
    pg.draw.rect(c.screen, rim, rect, 3)


def frame(c, paired, review, count):
    c.screen.fill(DEEP)
    panel(c, (20, 12, 1240, 574), DEEP, MINT)
    panel(c, (28, 20, 1224, 558), SEA)
    title = "One clock, two bits" if paired else "Hold a bit"
    c.text(title, 48, 36, 26, SUN, True)
    center(c, "Practice copy" if review is None else "Practice now", (776, 48), 30, WHITE)
    label = "Review"
    if review is not None and count > 1:
        label = "Earlier" if review else "Latest"
    draw_choice(c, REVIEW, "R", label, FOAM)
    c.box((48, 76, 932, 3), EDGE)


def pin(c, x, y, name, bit):
    """Match the colored pin and separate value in the real-board close-up."""
    pad = x - 36, y
    pg.draw.circle(c.screen, "#9fdef7" if name.startswith("D") else "#ffbe56", pad, 34)
    center(c, name, pad, 32, INK)
    center(c, "?" if bit is None else bit, (x + 44, y + 2), 42, GAP if bit is None else TRACE[bit], True)


def history(c, cells, age, review=None, review_age=None):
    """A single clock row keeps both chips aligned, including after the sixth move."""
    first = cells[0]
    paired = len(cells) == 2
    count = len(first.history)
    width = COLUMN.width
    panel(c, (48, 348, 1184, 216), DEEP)
    left = "Moves" if first.previous is None else f"Last {count}"
    center(c, left if review is None else "Review", (140, 373), 29, SUN)
    for y, label in ((425, "D1   D0" if paired else first.d + " in"), (478, "Tick"),
                     (530, "Q1   Q0" if paired else first.q + " saved")):
        center(c, label, (140, y), 29, WHITE)
    if count <= 3:
        key(c, paired)

    before = first.previous
    for i, steps in enumerate(zip(*(cell.history for cell in cells), strict=True)):
        x = COLUMN.x + i * width
        last = i == count - 1
        step = steps[0]
        if last:
            panel(c, COLUMN.move(i * width, 0), SEA, MINT)
            c.box((x, 352, width, 42), MINT)
        else:
            c.box((x, 352, 2, 208), EDGE)
        center(c, step.action, (x + width // 2, 372), 28, INK if last else FOAM)
        if step.action in ("Tick", "Paused"):
            draw_wave = clock_wave if step.action == "Tick" else paused_wave
            draw_wave(c.screen, (x, 466, width, 24), age if last else None)
        else:
            c.box((x, 489, width, 3), EDGE)
        if paired:
            for j, lane in enumerate(steps):
                for y, bit in ((425, lane.data), (530, lane.saved)):
                    col = x + 51 + 64 * j
                    ink = GAP if bit is None else TRACE[bit]
                    panel(c, (col - 24, y - 22, 48, 44), DEEP, ink)
                    center(c, "?" if bit is None else bit, (col + 1, y + 2), 28, ink, True)
        else:
            draw_bit(c, x, 425, width, before.data if before else None, step.data, size=28)
            draw_bit(c, x, 530, width, before.saved if before else None, step.saved, size=28)
        before = step
    hover = column_at(c.pointer, count)
    if hover is not None and hover != review:
        pg.draw.rect(c.screen, WHITE, COLUMN.move(hover * width, 0), 3)
    if review is not None:
        follow(c, review, review_age)


def follow(c, index, age):
    """Read down the chosen move, leaving the new-move header and clock traces intact."""
    box = COLUMN.move(index * COLUMN.width, 0)
    pg.draw.rect(c.screen, SUN, box, 5)
    # These page markers sit beside the data, clock and saved result.
    for row, y in enumerate((425, 478, 530)):
        if age is None or age >= .81 or row == int(age / .27):
            x = box.left + 7
            pg.draw.polygon(c.screen, SUN, ((x, y - 9), (x + 12, y), (x, y + 9)))


def key(c, paired):
    """Use empty columns for a key until the student has made three moves."""
    panel(c, (760, 364, 448, 184), SEA)
    if paired:
        paused_wave(c.screen, (792, 397, 110, 28))
        clock_wave(c.screen, (792, 480, 110, 28))
        c.text("Wait for both", 936, 391, 32, FOAM)
        c.text("Copy together", 936, 474, 32, MINT)
    else:
        center(c, "Read the lines", (984, 388), 29, SUN)
        c.box((792, 465, 54, 4), TRACE[0])
        c.box((845, 428, 4, 41), FOAM)
        c.box((849, 428, 53, 4), TRACE[1])
        c.text("1   High", 936, 409, 30, TRACE[1])
        c.text("0   Low", 936, 446, 30, TRACE[0])
        clock_wave(c.screen, (792, 500, 110, 26))
        c.text("Copy now", 936, 493, 30, WHITE)
