"""A true three-times crop of the live board for keyboard probe placement."""

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.console import GOLD, MINT, RED, WHITE
from battery_quest.common.menu_motion import ease
from battery_quest.island.island_art import DEEP, FOAM, SEA, center
from battery_quest.island.island_board import BOARD, address, point
from battery_quest.meter_bay.bench_board import connected_pads
from battery_quest.workbench.lab_help import clear_space


def connection(s, target):
    """Use the actual copper network. Never consult the solution or charge for a hint."""
    for color in ("red", "black"):
        if target == getattr(s, color):
            if s.next_tip == color:
                return "Already here", color.title() + " tip", FOAM
            return "Occupied", color.title() + " tip", RED
    pads = connected_pads(s, target)
    if pads:
        return "Connected to", " = ".join(pads).replace("-", "−"), MINT
    return "Unused strip", "No test point", GOLD


class ProbeLens:
    def __init__(self):
        self.enabled = True
        self.bounds = None
        self.started = -1

    def draw(self, c, bay, frame, original):
        target, s = bay.aim.target, bay.session
        rect = pg.Rect(frame.right - 436, frame.bottom - 248, 392, 159)
        clear = clear_space(bay, frame, rect)
        if not clear:
            # When the lower bank is crowded, show just the enlargement.
            rect.w = 207
            clear = clear_space(bay, frame, rect)
        if not clear:
            upper = rect.move(0, frame.y + 97 - rect.y)
            clear = clear_space(bay, frame, upper) or clear_space(bay, frame, rect, keep_parts=False)
        if not clear:
            self.bounds = None
            return
        if not self.bounds:
            self.started = c.animation_time
        phase = 1 if c.reduced_motion else ease(c.animation_time - self.started)
        self.bounds = clear.move(0, round(8 * (1 - phase)))
        x, y = self.bounds.topleft
        label, detail, color = connection(s, target)
        board_buttons.step(c.screen, self.bounds.move(4, 5), DEEP, 6)
        board_buttons.step(c.screen, self.bounds, color, 6)
        board_buttons.step(c.screen, self.bounds.inflate(-4, -4), SEA, 4)
        # The same rendered socket, probes and gold corners as on the board.
        # Never sample notes or controls when the cursor reaches an outer rail.
        source = pg.Rect(0, 0, 61, 45)
        source.center = point(target)
        source.clamp_ip(BOARD)
        view = pg.Rect(x + 12, y + 12, source.w * 3, source.h * 3)
        c.box(view.inflate(6, 6), DEEP)
        c.screen.blit(pg.transform.scale(original.subsurface(source), view.size), view)
        if clear.w == 207:
            return
        mid = x + 293
        center(c, "3×   " + s.next_tip.title() + " probe", (mid, y + 24), 16, FOAM)
        where = address(target).split(" / ")[-1].replace("−", "-")
        center(c, where, (mid, y + 54), 16, WHITE, True)
        c.box((x + 211, y + 76, 164, 2), DEEP)
        if not c.reduced_motion:
            progress = bay.motion.progress("aim", .2)
            if progress < 1:
                c.box((x + 211 + round(144 * progress), y + 76, 20, 2), color)
        center(c, label, (mid, y + 101), 16, color)
        center(c, detail, (mid, y + 130), 18, WHITE)
