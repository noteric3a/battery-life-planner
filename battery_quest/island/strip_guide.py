"""Point out the exposed contacts sharing a marked strip on the frozen board."""

import pygame as pg

from battery_quest.common.console import MINT
from battery_quest.common.wiring import hole, strip
from battery_quest.island import island_board as board
from battery_quest.island.island_art import DEEP
from battery_quest.island.rail_closeup import ColumnDetail


class StripGuide:
    def __init__(self, game, target):
        group = strip(target)
        # Remember the frozen camera so the window can project these holes
        # into either the Wide or Docked layout.
        self.neighbors = []
        self.rings = []
        self.detail = None
        # Save the original board pixels before the camera cuts off a socket
        # at the edge of a zoomed view. Only this small region is retained.
        self.crop = pg.Rect(0, 0, 189, 148)
        self.crop.center = board.point(target)
        self.crop.clamp_ip(board.BOARD)
        self.photo = game.hint_board(crop=self.crop)
        for _, _, col, row in board.CONTACTS:
            h = hole(game.page, col, row)
            if h != target and strip(h) == group and game.view.crop.collidepoint(board.point(h)):
                self.neighbors.append(game.view.screen(board.point(h)))

    def reserve_strip(self, clearance):
        """Keep the guide clear of exposed holes on the actual, possibly zoomed strip."""
        bounds = clearance.bounds
        radius = max(6, round(clearance.radius * .64))
        self.rings.clear()
        for x, y in self.neighbors:
            pos = (bounds.x + round((x - board.BOARD.x) * bounds.w / board.BOARD.w),
                   bounds.y + round((y - board.BOARD.y) * bounds.h / board.BOARD.h))
            area = pg.Rect(pos, (1, 1)).inflate(2 * radius + 4, 2 * radius + 4)
            if (bounds.contains(area) and area.collidelist(clearance.occupied) < 0
                    and area.collidelist(clearance.traces) < 0):
                self.rings.append(area)
        area = clearance._replace(traces=clearance.traces + tuple(self.rings))
        return self.detail.reserve(area) if self.detail else area

    def show_strip(self, c, page):
        """Return from the independent practice board to the original marked hole."""
        if page != 2:
            if isinstance(self.detail, ColumnDetail):
                self.detail.opened = None
            return
        for ring in self.rings:
            radius = ring.w // 2
            pg.draw.circle(c.screen, DEEP, ring.center, radius, 5)
            pg.draw.circle(c.screen, MINT, ring.center, radius - 2, 3)
        if self.detail:
            self.detail.draw(c, c.animation_time)
