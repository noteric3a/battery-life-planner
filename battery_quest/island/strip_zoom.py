"""Compare a marked socket on the frozen board with its strip or gate."""

from copy import copy

import pygame as pg

from battery_quest.common.console import WHITE
from battery_quest.island import island_board as board
from battery_quest.island.island_art import DEEP, center
from battery_quest.island.rail_closeup import ColumnDetail, RailCloseup, frame, marker


class ContactZoom:
    """Enlarge the displayed wiring without moving the editor camera or the original inset."""

    def __init__(self, visit):
        self.since = visit.age
        self.address = board.address(visit.target)
        self.gate_map = visit.gate_map
        source = self.gate_map or visit.illustration
        x, y = board.point(visit.target)
        self.photo = pg.transform.scale_by(source.photo, 3)
        self.focus = ((x - source.crop.left) * 3 + 1, (y - source.crop.top) * 3 + 1)
        if self.gate_map:
            return
        self.detail = copy(visit.illustration.detail)
        if isinstance(self.detail, ColumnDetail):
            self.detail.box = pg.Rect(0, 0, 340, 350)
            self.detail.opened = 0
        else:
            self.detail.box = pg.Rect(0, 0, 356, 232)
            if isinstance(self.detail, RailCloseup):
                self.detail.marks = ()  # Their coordinates belong to the full board.
        self.diagram = pg.Surface(self.detail.box.size)
        self.diagram.fill(DEEP)

    def draw(self, c, age):
        elapsed = age - self.since
        lift = 0 if c.reduced_motion else round(24 * max(0, 1 - elapsed / .20) ** 2)
        c.box((0, 0, 1280, 630), DEEP)
        face = frame(c, pg.Rect(32, 20 + lift, 594, 514), "Your board", address=self.address)
        photo = self.photo.get_rect(center=face.center)
        c.screen.blit(self.photo, photo)
        clip = c.screen.get_clip()
        c.screen.set_clip(clip.clip(face))
        marker(c, (photo.x + self.focus[0], photo.y + self.focus[1]), elapsed, 41)
        c.screen.set_clip(clip)
        if self.gate_map:
            self.gate_map.draw(c, elapsed, lift)
            return
        canvas = copy(c)
        canvas.screen = self.diagram
        self.detail.draw(canvas, elapsed)
        diagram = pg.transform.scale_by(self.diagram, 1.5 if isinstance(self.detail, ColumnDetail) else 1.65)
        c.screen.blit(diagram, diagram.get_rect(center=(939, 277 + lift)))
        center(c, "Both rings mark the same hole.", (640, 579 + lift), 33, WHITE)
