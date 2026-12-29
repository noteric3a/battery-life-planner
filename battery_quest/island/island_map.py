"""Scrollable trail viewport shared by all five campaign maps."""

from contextlib import contextmanager
from functools import partial
from math import cos, pi, sin

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.button_art import icon
from battery_quest.common.console import GOLD, INK, LINE, MINT, MUTED, TILE, WHITE
from battery_quest.common.menu_motion import ease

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


def route_point(start, end, fraction, turn=False):
    """Share the exact dotted arc or Meter Bay hairpin with the moving light."""
    x, y = start
    u, v = end
    bend = sin(pi * fraction)
    dx, dy = 0, 12 * bend
    if turn:
        dx = (86 if x > VIEWPORT.centerx else -86) * bend
        fraction = (1 - cos(pi * fraction)) / 2
        dy = 0
    return round(x + (u - x) * fraction + dx), round(y + (v - y) * fraction + dy)


class MapView:
    """Translate a single world's positions and handle its scrolling controls."""

    def __init__(self, stops):
        """Reserve space for the last stop and its label below the visible trail."""
        self.stops = stops
        self.limit = max(0, max(y for _, y in stops.values()) + BOTTOM_MARGIN - VIEWPORT.bottom)
        self.offset = 0.0
        self.grab = None
        self.pressed = None
        self.pressed_at = -1
        self.edge = ""
        self.last_return = None

    def acknowledge_return(self, stop, detail):
        """Keep the return message with its destination until the player navigates."""
        self.last_return = stop, detail, None

    def draw_return(self, c, area, stop, *, saved, pending):
        """Acknowledge the saved setup without moving the Resume or route controls."""
        if not self.last_return or self.last_return[0] != stop:
            return
        _, detail, since = self.last_return
        status = "Save pending" if pending else "Saved" if saved else ""
        text = " · ".join(filter(None, (status, detail)))
        if not text:
            return
        if since is None:
            since = c.animation_time
            self.last_return = stop, detail, since
        box = pg.Rect(area)
        color = GOLD if pending else MINT if saved else WHITE
        badge = icon("warning" if pending else "save" if saved else "undo")
        c.screen.blit(badge, badge.get_rect(center=(box.left + 12, box.centery)))
        board_text.show(c, (box.x + 27, box.y, box.w - 27, box.h), text, color, 18)
        age = c.animation_time - since
        if not c.reduced_motion and age < .56:
            x = box.x + round((box.w - 16) * ease(age, .56))
            c.box((x, box.bottom - 2, 16, 2), color)

    def press(self, c, key, edge=""):
        """Acknowledge the action even when the map cannot move any farther."""
        self.pressed = key
        self.pressed_at = c.animation_time
        self.edge = edge

    def scroll_feedback(self, c, event, old_offset):
        if event.type == pg.KEYDOWN:
            up = event.key in (pg.K_UP, pg.K_PAGEUP, pg.K_HOME)
        elif event.type == pg.MOUSEWHEEL and (delta := getattr(event, "precise_y", event.y)):
            up = delta > 0
        else:
            return
        blocked = self.offset == old_offset and self.offset == (0 if up else self.limit)
        self.press(c, pg.K_UP if up else pg.K_DOWN, ("Top" if up else "Bottom") if blocked else "")

    def move(self, offset):
        """Clamp the viewing window to the first and last reaches of the trail."""
        self.offset = max(0.0, min(self.limit, offset))
        self.edge = ""

    def translate(self, point):
        """Convert a point on the expanded map to its current screen position."""
        return point[0], point[1] - round(self.offset)

    def point(self, index):
        """Return the current screen position of a stop's marker."""
        return self.translate(self.stops[index])

    def draw_cursor(self, c, focus, *, bay=False):
        """Light the path between stops without moving any click targets."""
        stops = tuple(self.stops)
        if focus not in self.stops or len(stops) < 2:
            return
        shift = c.menu.motion(c, self, stops.index(focus), .32)
        now = c.animation_time
        if shift.origin == shift.target or now - shift.start >= shift.duration:
            return
        for age, size, color in ((.052, 3, GOLD), (.026, 4, GOLD), (0, 6, WHITE)):
            index = shift.value(now - age)
            leg = min(int(index), len(stops) - 2)
            left, right = stops[leg:leg + 2]
            x, y = route_point(self.point(left), self.point(right), index - leg, bay and left % 5 == 0)
            c.box((x - size - 2, y - size - 2, 2 * size + 4, 2 * size + 4), INK)
            c.box((x - size, y - size, 2 * size, 2 * size), color)
            if not age:
                c.box((x - 2, y - 10, 4, 20), WHITE)
                c.box((x - 10, y - 2, 20, 4), WHITE)

    def reveal(self, index):
        """Bring the selected stop and its labels into view after navigation."""
        self.grab = None
        self.edge = ""
        self.last_return = None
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


TRAIL_KEYS = {
    pg.K_UP: (8, 40, "", "up"), pg.K_DOWN: (51, 40, "", "down"),
    pg.K_LEFT: (165, 40, "", "back"), pg.K_RIGHT: (208, 40, "", "forward"),
    pg.K_TAB: (374, 57, "Tab", None), pg.K_RETURN: (585, 76, "Enter", None),
    pg.K_ESCAPE: (818, 57, "Esc", None),
}


def use_key(g, key):
    """Map taps and physical keys take the same route, including locked stops."""
    if g.mode == "map" and not (g.travel or g.entry or g.star_book or g.confirm_restart or g.map_view.grab is not None):
        g.event(pg.event.Event(pg.KEYDOWN, key=key, mod=0))


def trail_keys(g, selection):
    """Show the current destination and keep tap targets outside the scrolling trail."""
    c, view = g.c, g.map_view
    y = VIEWPORT.bottom + 1
    if not selection:
        c.game_button((279, y, 64, 28), "Esc", g.back)
        board_text.show(c, (353, y, 580, 27), "Cancel restart and keep your build", WHITE,
                        19 if c.small_window else 16)
        return
    age = c.animation_time - view.pressed_at
    note = view.edge if 0 <= age < .9 else ""
    for key, (x, width, caption, icon) in TRAIL_KEYS.items():
        box = pg.Rect(x, y, width, 28)
        current = view.pressed == key
        fill = GOLD if current and note else TILE
        c.game_button(box, caption, partial(use_key, g, key), fill, picture=icon, age=age if current else -1)
    for x, width, title, controls in (
        (97, 64, "Scroll", (pg.K_UP, pg.K_DOWN)),
        (255, 115, "Choose level", (pg.K_LEFT, pg.K_RIGHT)),
        (438, 141, "Change world", (pg.K_TAB,)),
        (668, 146, selection, (pg.K_RETURN,)),
        (881, 60, "Home", (pg.K_ESCAPE,)),
    ):
        edge = note if view.pressed in controls else ""
        color = GOLD if edge else WHITE if pg.K_RETURN in controls else MUTED
        board_text.show(c, (x, y, width, 27), edge or title, color, 18 if c.small_window else 16)
