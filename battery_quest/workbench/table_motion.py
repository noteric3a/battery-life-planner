"""A brief pair of travelling lights between the test table and the circuit."""

import pygame as pg

from battery_quest.common.contact_motion import along, arc_lengths


TIME = .38
INK = "#061d30"
GLOW = "#86ffdd"
GOLD = "#ffce61"


def draw_border(screen, box, opening, progress):
    """Meet at the foot of the table, or run back up the board on return."""
    x, top, bottom = box.centerx, box.top - 5, box.bottom + 4
    clip = screen.get_clip()
    if not opening:
        # Explain ends three pixels above the large board. Keep the returning
        # lights on the board lip, away from both the caption and the holes.
        top, bottom = box.top - 2, box.bottom + 2
        screen.set_clip(clip.clip(box.inflate(24, 6)))
    # A straight trace on the board stays in the narrow gutter around the sockets.
    for side, edge in ((-1, box.left - 5), (1, box.right + 4)):
        path = [(x, top)]
        if opening:
            path.extend(((x + side * 64, top), (x + side * 64, top - 13),
                         (x + side * 110, top - 13), (x + side * 110, top)))
        path.extend(((edge, top), (edge, bottom), (x, bottom)))
        if not opening:
            path.reverse()
        path = tuple(path)
        lengths = arc_lengths(path)
        # The tail leaves the frame too. No old text, controls or circuit pixels
        # are ever blitted over the screen that now owns the input.
        head = (lengths[-1] + 240) * progress
        j, tip = along(path, lengths, min(head, lengths[-1]))
        for length, width, color in ((240, 8, INK), (237, 5, "#168e99"), (141, 4, GLOW), (48, 4, "#fffbcc")):
            if head - length >= lengths[-1]:
                continue
            i, start = along(path, lengths, head - length)
            pg.draw.lines(screen, color, False, (start, *path[i:j], tip), width)
        if head <= lengths[-1]:
            dot = pg.Rect(0, 0, 10, 10)
            dot.center = tip
            screen.fill(INK, dot.inflate(4, 4))
            screen.fill(GOLD, dot)
            screen.fill("#fffce7", dot.inflate(-4, -4))
    screen.set_clip(clip)
