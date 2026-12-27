"""Enlarge a real supply jumper or the metal beneath a marked socket."""

import math

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.button_art import icon
from battery_quest.common.console import GOLD, INK, WHITE
from battery_quest.common.wiring import LOWER_PLUS, ROWS, TOP_PLUS, hole, strip
from battery_quest.island import island_board as board
from battery_quest.island.island_art import DEEP, SEA, SUN, center
from battery_quest.island.strip_sockets import StripSockets, plug


def direct_wire(game, wire, target):
    """Use physical strips. A short merges electrical nodes even across several boards."""
    if not wire or wire not in game.wires or set(game.circuit.short_drivers) != {"+", "-"}:
        return
    ends = {strip(h): h for h in wire}
    plus, minus = (ends.get(strip(game.pins[p])) for p in ("+", "-"))
    if plus and minus:
        return RailCloseup(game, (plus, minus), target, board.wire_color(game, wire))


def placement(area, anchor, *, vertical=False, whole_row=False):
    """Use the empty Guide sidebar first. On Big board find room between real traces."""
    bounds = area.bounds
    if bounds.right <= board.BOARD.right:
        if whole_row:
            return pg.Rect(948, 252, 308, 252)
        return pg.Rect(948, 176, 308, 350) if vertical else pg.Rect(948, 270, 308, 216)
    obstacles = (*area.occupied, *area.traces)
    # Stay between the rails and leave room for the guide beside the marker.
    space = bounds.inflate(-30, -180)
    # Leave one clear socket pitch beside the pulsing ring, even in the
    # landscape version with the heading next to the holes.
    sizes = ((344, 350), (302, 326), (426, 216), (378, 216), (276, 252)) if vertical else (
        (462, 204), (356, 178))
    if whole_row:
        sizes = ((552, 250), (462, 230), (370, 216), *sizes)
    for width, height in sizes:
        for y in range(space.bottom - height, space.top - 1, -14):
            band = [r for r in obstacles if r.bottom > y and r.top < y + height]
            left = max(space.x, min(anchor - width // 2, space.right - width))
            xs = [left, space.x, space.right - width]
            xs.extend(edge for r in band for edge in (r.right, r.left - width))
            for x in sorted(xs, key=lambda edge: abs(edge - left)):
                box = pg.Rect(x, y, width, height)
                if space.contains(box) and box.collidelist(band) < 0:
                    return box


def frame(c, box, title=None, *, address=None):
    for pad, color in ((0, DEEP), (4, SUN), (7, SEA)):
        pg.draw.rect(c.screen, color, box.inflate(-2 * pad, -2 * pad), border_radius=11)
    face = box.inflate(-26, -24)
    if title:
        lens = pg.transform.scale_by(icon("lens"), 2)
        mid = box.centerx
        if address:
            badge = pg.Rect(box.right - 264, box.top + 12, 242, 40)
            pg.draw.rect(c.screen, DEEP, badge, border_radius=6)
            board_text.show(c, badge.inflate(-16, 0), address, maximum=30, centered=True)
            mid = (box.left + badge.left) // 2
        c.screen.blit(lens, (mid - 140 if address else mid - 130, box.y + 12))
        center(c, title, (mid + 28, box.y + 32), 24, SUN, True)
        face.top += 45
        face.h -= 45
    pg.draw.rect(c.screen, "#f2efe3", face, border_radius=6)
    return face


def marker(c, pos, elapsed, radius=24):
    # Match the guide's marker. No animated current flows through a short.
    amplitude = 0 if c.reduced_motion else round(2 * math.sin(8 * elapsed))
    for inset, ink in ((0, DEEP), (3, "#ff643d"), (6, GOLD)):
        pg.draw.circle(c.screen, ink, pos, radius - inset + amplitude, 3)


class StripDetail:
    """Reserve the diagram before the guide chooses where to stand."""

    vertical = False
    whole_row = False
    zoomed = False

    def __init__(self, game, target, *, open_probe=None):
        self.target = target
        self.open_probe = open_probe
        self.sockets = None if open_probe else StripSockets(game, target)
        self.point = game.view.screen(board.point(target))
        self.box = None
        self.opened = None

    def socket(self, c, col, row, x, y, radius, *, small=False):
        c.box((x - radius, y - radius, 2 * radius + 1, 2 * radius + 1), INK)
        if self.zoomed and self.sockets:
            self.sockets.draw(c.screen, hole(self.target[1], col, row), (x, y), small=small)

    def reveal(self, c, elapsed):
        """Expose the metal under every socket together, without simulating current."""
        if self.opened is None:
            self.opened = elapsed
        phase = 1 if c.reduced_motion else max(0, min(1, (elapsed - self.opened) / .42))
        return phase * phase * (3 - 2 * phase)

    def probe_badge(self, c, x, y, *, stacked):
        """Match the two practice leads, but show the reading on the actual board."""
        name, ink, sign = self.open_probe
        for offset, text, fill, color in (
            (-1, f"{name} {sign}", ink, WHITE),
            (1, "OPEN", "#093037", SUN),
        ):
            pos = (x, y + 19 * offset) if stacked else (x + 57 * offset, y)
            rect = pg.Rect(0, 0, 108, 34)
            rect.center = pos
            pg.draw.rect(c.screen, fill, rect, border_radius=5)
            center(c, text, pos, 25, color)

    def reserve(self, area):
        bounds = area.bounds
        x = bounds.x + round((self.point[0] - board.BOARD.x) * bounds.w / board.BOARD.w)
        y = bounds.y + round((self.point[1] - board.BOARD.y) * bounds.h / board.BOARD.h)
        pad = 2 * (area.radius + 12)
        ring = pg.Rect(x, y, 1, 1).inflate(pad, pad)
        self.box = placement(area._replace(traces=area.traces + (ring,)), x,
                             vertical=self.vertical, whole_row=self.whole_row)
        return area._replace(traces=area.traces + (self.box,)) if self.box else area


class ColumnDetail(StripDetail):
    """Show only the five holes on this side of the center gap, in board order."""

    vertical = True

    def __init__(self, game, target, *, open_probe=None):
        super().__init__(game, target, open_probe=open_probe)
        first = 5 * (target[3] // 5)
        self.rows = range(first, first + 5)

    @property
    def span(self):
        """Keep the spoken addresses and the five drawn contacts in sync."""
        col = self.target[2] + 1
        return f"{ROWS[self.rows[0]]}{col} to {ROWS[self.rows[-1]]}{col}"

    def draw(self, c, elapsed):
        if not self.box:
            return
        beside = self.box.w > self.box.h
        title = f"Column {self.target[2] + 1}"
        face = frame(c, self.box, None if beside else title)
        gap = pg.Rect(face.x, face.y, face.w, 35 if beside else 43)
        if self.rows.start == 0:
            gap.bottom = face.bottom
        band = face.copy()
        band.height -= gap.height
        if self.rows.start:
            band.top = gap.bottom
        for dy, color in ((0, "#968d81"), (5, "#ccc7bb")):
            c.box((gap.x, gap.y + dy, gap.w, gap.h - dy), color)
        center(c, "Center gap", gap.center, 25, INK)

        # Open the cutaway across all five holes together. No current animation
        # should run along a shorted strip.
        x = band.x + 79
        margin = 22 if beside else 30
        top, bottom = band.top + margin, band.bottom - margin
        reveal = round(22 * self.reveal(c, elapsed))
        for radius, color in ((22, "#87683d"), (18, "#efc47c")):
            width = min(radius, reveal)
            if width:
                c.box((x - width, top - 20, 2 * width + 1, bottom - top + 41), color)
        # Leave room for a pin even when a plug and the marker cover its base.
        edge = x + (68 if self.zoomed and self.sockets and self.sockets.pins else 51)
        bracket = ((edge - 12, top), (edge, top), (edge, bottom), (edge - 12, bottom))
        pg.draw.lines(c.screen, SEA, False, bracket, 4)
        label = (edge + band.right) // 2
        if beside:
            if self.box.w < 350:
                title = f"{ROWS[self.target[3]]}{self.target[2] + 1}"
            center(c, title, (label, band.centery - 43), 21, SEA, True)
        mid = band.centery + (20 if beside else 0)
        if self.open_probe:
            self.probe_badge(c, label, mid, stacked=True)
        else:
            center(c, "5 holes", (label, mid - 19), 28, INK)
            center(c, "1 strip", (label, mid + 19), 28, INK)
        r = 7 if beside else 10
        for i, row in enumerate(self.rows):
            y = top + round(i * (bottom - top) / 4)
            center(c, ROWS[row], (band.x + 26, y), 21 if beside else 24, INK, True)
            self.socket(c, self.target[2], row, x, y, r)
            if row == self.target[3]:
                marker(c, (x, y), elapsed, 18 if beside else 24)


class RowDetail(StripDetail):
    """Show continuous metal under the missing sockets between groups of five."""

    whole_row = True

    def __init__(self, game, target, *, open_probe=None):
        super().__init__(game, target, open_probe=open_probe)
        first = max(0, min(target[2] - 2, board.RAIL_COLUMNS[-1] - 4))
        self.columns = range(first, first + 5)

    def draw(self, c, elapsed):
        if not self.box:
            return
        # On the shortest card, give the heading's space to the diagram.
        face = frame(c, self.box, "Your row" if self.box.h >= 204 else None)
        plus = self.target[3] in (TOP_PLUS, LOWER_PLUS)
        ink = "#bf3939" if plus else "#2064ac"
        phase = self.reveal(c, elapsed)
        left, right = face.left + 70, face.right - 34
        y = min(face.centery + 2, face.bottom - 72)
        self.overview(c, face, phase, (left - 18, right + 18, y - 17))
        c.box((face.left + 14, y - 3, 29, 7), ink)
        if plus:
            c.box((face.left + 25, y - 14, 7, 29), ink)
        self.band(c, left - 18, right + 18, y, 17, phase)
        for i, col in enumerate(self.columns):
            if col not in board.RAIL_COLUMNS:
                continue
            x = left + round(i * (right - left) / 4)
            self.socket(c, col, self.target[3], x, y, 10)
            if col == self.target[2]:
                marker(c, (x, y), elapsed)
        if self.open_probe:
            self.probe_badge(c, face.centerx, face.bottom - 22, stacked=False)
        else:
            center(c, f"{len(board.RAIL_COLUMNS)} holes · 1 strip", (face.centerx, face.bottom - 23), 28, INK)

    @staticmethod
    def band(c, left, right, y, radius, phase):
        height = round(radius * phase)
        for r, color in ((height, "#87683d"), (height - 3, "#efc47c")):
            if r > 0:
                c.box((left, y - r, right - left, 2 * r + 1), color)

    def overview(self, c, face, phase, enlarged):
        """Keep the gaps at their board positions and frame the five pitches enlarged below."""
        first, last = board.RAIL_COLUMNS[0], board.RAIL_COLUMNS[-1]
        pitch = (face.w - 34) / (last - first + 1)
        y = face.top + 20
        start = face.left + 17
        x = start + round((self.columns.start - first) * pitch)
        window = pg.Rect(x, y - 13, round(len(self.columns) * pitch), 27)
        left, right, bottom = enlarged
        pg.draw.polygon(c.screen, "#cddcde", (window.bottomleft, window.bottomright,
                                             (right, bottom), (left, bottom)))
        self.band(c, start, face.right - 17, y, 10, phase)
        r = round(pitch * .28)
        for col in board.RAIL_COLUMNS:
            cx = start + round((col - first + .5) * pitch)
            self.socket(c, col, self.target[3], cx, y, r, small=True)
        # Keep the brackets off the holes, even on a half-size display.
        for sign in (-1, 1):
            inner, outer = y + sign * 8, y + sign * 14
            pg.draw.lines(c.screen, SEA, False, ((window.left, inner), (window.left, outer),
                                                 (window.right, outer), (window.right, inner)), 3)


class RailCloseup:
    """A schematic of the marked wire, preserving its color, row order and left/right orientation."""

    def __init__(self, game, ends, target, color):
        self.ends = ends
        self.focus = ends.index(target)
        self.color = color
        self.points = tuple(game.view.screen(board.point(h)) for h in ends)
        self.box = None
        self.marks = ()

    def reserve(self, area):
        bounds = area.bounds
        self.marks = tuple((bounds.x + round((x - board.BOARD.x) * bounds.w / board.BOARD.w),
                            bounds.y + round((y - board.BOARD.y) * bounds.h / board.BOARD.h))
                           for x, y in self.points)
        self.bounds = bounds
        self.box = placement(area, self.marks[self.focus][0])
        if self.box:
            return area._replace(traces=area.traces + (self.box,))
        return area

    def column(self, offset):
        return self.box.centerx + 17 + offset * ((self.box.w - 144) // 4)

    def contacts(self):
        """Show up to five holes. Compress only spans too long to fit."""
        top, bottom = self.ends
        delta = max(-4, min(4, bottom[2] - top[2]))
        start = -(delta // 2)
        return (self.column(start), self.box.y + 91), (self.column(start + delta), self.box.bottom - 45)

    def draw(self, c, elapsed):
        # Mark only visible plugs. A zoomed-out-of-view end belongs in the diagram alone.
        for i, (x, y) in enumerate(self.marks):
            dot = pg.Rect(x - 8, y - 8, 17, 17)
            if self.bounds.contains(dot):
                c.box(dot, DEEP)
                c.box((x - 6, y - 1, 13, 3), WHITE)
                if i == 0:
                    c.box((x - 1, y - 6, 3, 13), WHITE)
        if not self.box:
            return
        screen = c.screen
        face = frame(c, self.box, "Your wire")
        ends = self.contacts()
        for i, (_, y) in enumerate(ends):
            ink = "#bf3939" if i == 0 else "#2064ac"
            left = face.left + 31
            c.box((left - 15, y - 3, 31, 7), ink)
            if i == 0:
                c.box((left - 3, y - 15, 7, 31), ink)
            c.box((left + 27, y - 4, face.right - left - 43, 9), ink)
            for col in range(-2, 3):
                cx = self.column(col)
                c.box((cx - 10, y - 10, 21, 22), "#a59b8a")
                c.box((cx - 8, y - 8, 17, 17), INK)

        a, b = ends
        mid = (a[1] + b[1]) // 2
        path = (a, b) if a[0] == b[0] else (a, (a[0], mid), (b[0], mid), b)
        for width, ink in ((22, "#722331"), (16, "#ffec99"), (9, self.color)):
            pg.draw.lines(screen, ink, False, path, width)
            for bend in path[1:-1]:
                pg.draw.circle(screen, ink, bend, width // 2)
        for point in ends:
            plug(screen, point, self.color)
        marker(c, ends[self.focus], elapsed)
