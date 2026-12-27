"""Compare a marked socket on the frozen board with its strip or component."""

from copy import copy

import pygame as pg

from battery_quest.common.console import MINT, WHITE
from battery_quest.island import island_board as board
from battery_quest.island.island_art import DEEP, center
from battery_quest.island.rail_closeup import ColumnDetail, RailCloseup, StripDetail, frame, marker


PHOTO_SIZE = (567, 444)


class ContactZoom:
    """Enlarge the displayed wiring without moving the editor camera or the original inset."""

    def __init__(self, visit):
        self.part_map = visit.part_map
        self.original = self.part_map or visit.illustration
        self.other_end = None if self.part_map else visit.illustration.other_end
        self.swapped = False
        self.show(self.original, visit.target, visit.age)

    def swap(self, age):
        self.swapped = not self.swapped
        source = self.other_end if self.swapped else self.original
        self.show(source, source.target, age)

    def show(self, source, target, age):
        self.since = age
        self.address = board.address(target)
        self.photo = pg.transform.scale(source.photo, PHOTO_SIZE)
        self.focus = project(source.crop, board.point(target))
        self.strip_end = None
        if point := getattr(source, "strip_end", None):
            self.strip_end = project(source.crop, point)[1]
        if self.part_map:
            return
        self.detail = copy(source.detail)
        if isinstance(self.detail, StripDetail):
            self.detail.opened = 0
            self.detail.zoomed = True
        if isinstance(self.detail, ColumnDetail):
            self.detail.box = pg.Rect(0, 0, 340, 350)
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
        x, y = photo.x + self.focus[0], photo.y + self.focus[1]
        if self.strip_end is not None:
            outline_strip(c, x, y, photo.y + self.strip_end, elapsed)
        marker(c, (x, y), elapsed, 41)
        c.screen.set_clip(clip)
        if self.part_map:
            self.part_map.draw(c, elapsed, lift)
            return
        canvas = copy(c)
        canvas.screen = self.diagram
        self.detail.draw(canvas, elapsed)
        diagram = pg.transform.scale_by(self.diagram, 1.5 if isinstance(self.detail, ColumnDetail) else 1.65)
        c.screen.blit(diagram, diagram.get_rect(center=(939, 277 + lift)))
        mid = 457 if self.other_end else 640
        if isinstance(self.detail, StripDetail) and self.detail.sockets:
            self.detail.sockets.legend(c, mid, 593 + lift // 2)
        else:
            center(c, "Both rings mark the same hole.", (mid, 579 + lift), 33, WHITE)


def project(crop, point):
    """Aim at the center of the source pixel even when the lamp needs a wider view."""
    x, y = point
    width, height = PHOTO_SIZE
    return int((x - crop.x + .5) * width / crop.w), int((y - crop.y + .5) * height / crop.h)


def outline_strip(c, x, start, end, elapsed):
    """Reveal the shared column without touching the holes on either side."""
    progress = 1 if c.reduced_motion else min(1, max(0, (elapsed - .15) / .38))
    stop = round(start + (end - start) * progress)
    box = pg.Rect(x - 43, min(start, stop) - 43, 87, abs(stop - start) + 87)
    pg.draw.rect(c.screen, DEEP, box, 8, border_radius=14)
    pg.draw.rect(c.screen, MINT, box.inflate(-4, -4), 4, border_radius=12)
