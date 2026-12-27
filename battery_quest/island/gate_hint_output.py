"""Read a practice gate's output immediately, then follow the arriving bit."""

import pygame as pg

from battery_quest.common.board_text import show
from battery_quest.common.console import WHITE
from battery_quest.island.gate_display import TRACE
from battery_quest.island.island_art import DEEP, center


CARD = pg.Rect(963, 237, 156, 166)


def draw_output(c, pin, bit, cause, elapsed, *, arrival, y=320):
    """Keep the value steady. Only a driven signal can reach the readout."""
    box = CARD.move(0, y - CARD.centery)
    tint = TRACE[bit]
    c.box(box.move(4, 5), "#092430")
    c.box(box, DEEP, tint)
    heading = pg.Rect(box.x + 3, box.y + 3, box.w - 6, 34)
    c.box(heading, "#174052")
    show(c, heading.inflate(-8, 0), f"Output {pin}", WHITE, 25, centered=True)
    center(c, "?" if bit is None else bit, box.center, 52, tint, True)
    c.box((box.x + 11, box.bottom - 44, box.w - 22, 2), "#36516a")
    status = cause if bit is None else ("0 V · Low" if bit == 0 else "5 V · High")
    show(c, (box.x + 7, box.bottom - 40, box.w - 14, 34), status, WHITE, 25, centered=True)

    if bit is not None and elapsed is not None and arrival <= elapsed < arrival + .28:
        phase = (elapsed - arrival) / .28
        # Separate corner glints keep the bit readable, especially a lone 1.
        length = round(9 * (1 - phase))
        for side in (-1, 1):
            x = box.centerx + side * round(40 + 21 * phase)
            for direction in (-1, 1):
                py = y + direction * round(12 + 15 * phase)
                end = (x + side * length, py + direction * length)
                pg.draw.line(c.screen, tint, (x, py), end, 5)
