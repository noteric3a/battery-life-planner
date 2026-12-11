"""Scrollable trail viewport shared by all four campaign maps."""

from contextlib import contextmanager

import pygame as pg

from battery_quest.common.console import INK, LINE, MINT, MUTED, TILE

MAP = pg.Rect(0, 70, 946, 714)
VIEWPORT = pg.Rect(MAP.left, MAP.top, MAP.width - 20, MAP.height - 30)
SCENERY_SIZE = (VIEWPORT.width, VIEWPORT.height + 194)
TRACK = pg.Rect(VIEWPORT.right + 3, MAP.top + 12, 14, VIEWPORT.height - 24)
TOP_MARGIN, BOTTOM_MARGIN = 94, 66
WHEEL_STEP = 76


def extend_trail(positions):
    """Space the original winding trail vertically, with its first stops at the top."""
    bottom = max(y for _, y in positions)
    return tuple((x, VIEWPORT.top + TOP_MARGIN + round((bottom - y) * 1.8)) for x, y in positions)


@contextmanager
def map_clip(screen):
    """Keep scenery, markers and connectors within the map while they scroll."""
    clip = screen.get_clip()
    screen.set_clip(clip.clip(VIEWPORT))
    try:
        yield
    finally:
        screen.set_clip(clip)


def map_target(c, rect, action):
    """Make only the portion of a stop inside the viewport clickable."""
    visible = rect.clip(VIEWPORT)
    if visible:
        c.targets.append((visible, action))
    return visible


class MapView:
    """Translate a single world's positions and handle its scrolling controls."""

    def __init__(self, stops):
        """Reserve space for the last stop and its label below the visible trail."""
        self.stops = stops
        self.limit = max(0, max(y for _, y in stops.values()) + BOTTOM_MARGIN - VIEWPORT.bottom)
        self.offset = 0.0
        self.grab = None

    def move(self, offset):
        """Clamp the viewing window to the first and last reaches of the trail."""
        self.offset = max(0.0, min(self.limit, offset))

    def translate(self, point):
        """Convert a point on the expanded map to its current screen position."""
        return point[0], point[1] - round(self.offset)

    def point(self, index):
        """Return the current screen position of a stop's marker."""
        return self.translate(self.stops[index])

    def reveal(self, index):
        """Bring the selected stop and its labels into view after navigation."""
        self.grab = None
        _, y = self.point(index)
        if not VIEWPORT.top + TOP_MARGIN <= y <= VIEWPORT.bottom - BOTTOM_MARGIN:
            self.move(self.stops[index][1] - VIEWPORT.centery)

    def backdrop(self, screen, art):
        """Pan the world artwork slowly behind the moving route."""
        travel = art.get_height() - VIEWPORT.height
        top = round(travel * self.offset / self.limit) if self.limit else 0
        screen.blit(art, VIEWPORT.topleft, (0, top, VIEWPORT.width, VIEWPORT.height))

    @property
    def thumb(self):
        """Represent the visible fraction of the map on the scrollbar."""
        height = round(TRACK.height * VIEWPORT.height / (VIEWPORT.height + self.limit))
        position = round((TRACK.height - height) * self.offset / self.limit) if self.limit else 0
        return pg.Rect(TRACK.left + 2, TRACK.top + position, TRACK.width - 4, height)

    def drag_thumb(self, y):
        """Move the viewport to match the pointer within the scrollbar track."""
        thumb = self.thumb
        top = y - self.grab - thumb.height / 2 - TRACK.top
        span = TRACK.height - thumb.height
        if span:
            self.move(self.limit * top / span)

    def event(self, event):
        """Scroll by wheel, keyboard or the draggable scrollbar, consuming those inputs."""
        if event.type in (pg.WINDOWFOCUSLOST, pg.WINDOWLEAVE):
            self.grab = None
        if event.type == pg.MOUSEWHEEL:
            self.move(self.offset - WHEEL_STEP * getattr(event, "precise_y", event.y))
            return True
        if event.type == pg.KEYDOWN:
            destinations = {
                pg.K_UP: self.offset - WHEEL_STEP,
                pg.K_DOWN: self.offset + WHEEL_STEP,
                pg.K_PAGEUP: self.offset - VIEWPORT.height * 0.8,
                pg.K_PAGEDOWN: self.offset + VIEWPORT.height * 0.8,
                pg.K_HOME: 0,
                pg.K_END: self.limit,
            }
            if event.key in destinations:
                self.move(destinations[event.key])
                return True
        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1 and TRACK.collidepoint(event.pos):
            thumb = self.thumb
            if thumb.collidepoint(event.pos):
                self.grab = event.pos[1] - thumb.centery
            else:
                self.grab = 0
                self.drag_thumb(event.pos[1])
            return True
        if self.grab is None:
            return False
        if event.type == pg.MOUSEMOTION and getattr(event, "buttons", (0,))[0]:
            self.drag_thumb(event.pos[1])
            return True
        if event.type == pg.MOUSEMOTION or (event.type == pg.MOUSEBUTTONUP and event.button == 1):
            self.grab = None
            return True
        return False

    def draw_controls(self, c):
        """Keep the scrollbar and its cue fixed beside and below the trail."""
        c.box((VIEWPORT.right, MAP.top, MAP.right - VIEWPORT.right, VIEWPORT.height), INK)
        c.box(TRACK, TILE, LINE)
        c.box(self.thumb, MINT)
        c.box((MAP.left, VIEWPORT.bottom, MAP.width, MAP.bottom - VIEWPORT.bottom), INK)
        c.box((MAP.left, VIEWPORT.bottom, MAP.width, 1), LINE)
        c.text("Scroll to explore the trail", MAP.left + 18, VIEWPORT.bottom + 5, 15, MUTED)
