"""Short pixel movements for navigation. The live controls keep their final hit areas."""

from dataclasses import dataclass

import pygame as pg


def ease(age, duration=.16):
    return 1 - (1 - min(1, max(0, age / duration))) ** 3


@dataclass
class Slide:
    origin: float
    target: float
    start: float
    duration: float = .16

    def value(self, now):
        return self.origin + (self.target - self.origin) * ease(now - self.start, self.duration)


@dataclass
class Panel:
    key: str
    bounds: pg.Rect
    color: str
    start: float

    def corners(self, c, amount):
        """Seat the corners around the panel, or lift them away on dismissal."""
        if amount <= 0:
            return
        pad = 4 + round(11 * amount)
        length = round(5 + 20 * (1 - amount))
        bounds = self.bounds.inflate(2 * pad, 2 * pad)
        for x, dx in ((bounds.left, length), (bounds.right, -length)):
            for y, dy in ((bounds.top, length), (bounds.bottom, -length)):
                points = ((x + dx, y), (x, y), (x, y + dy))
                pg.draw.lines(c.screen, "#071e32", False, points, 6)
                pg.draw.lines(c.screen, self.color, False, points, 3)


class MenuMotion:
    """Draw real panel content immediately. Only the shade, frame and markers move."""

    def __init__(self):
        self.slides = {}
        self.last_slides = {}
        self.visible = {}
        self.previous = {}
        self.departing = None
        self.shade = None

    def begin(self):
        self.previous, self.visible = self.visible, {}
        self.last_slides, self.slides = self.slides, {}

    def motion(self, c, key, target, duration=.16):
        """Start a reversal from the visible position instead of the last destination."""
        now = c.animation_time
        old = self.slides.get(key, self.last_slides.get(key))
        if c.reduced_motion or old is None:
            old = Slide(target, target, now)
        elif old.target != target:
            old = Slide(old.value(now), target, now, duration)
        self.slides[key] = old
        return old

    def slide(self, c, key, target):
        return self.motion(c, key, target).value(c.animation_time)

    def panel(self, c, key, bounds, color, tint):
        """Dim the current screen, retaining independent times for nested panels."""
        panel = self.previous.get(key)
        if panel is None or panel.bounds != bounds:
            panel = Panel(key, pg.Rect(bounds), color, c.animation_time)
        self.visible[key] = panel
        if c.reduced_motion:
            panel.start = c.animation_time - .16
        phase = ease(c.animation_time - panel.start)
        if self.shade is None or self.shade.get_size() != c.screen.get_size():
            self.shade = pg.Surface(c.screen.get_size(), depth=c.screen)
        self.shade.fill(tint[:3])
        self.shade.set_alpha(round(tint[3] * (.6 + .4 * phase)))
        c.screen.blit(self.shade, (0, 0))
        if phase < 1:
            panel.corners(c, 1 - phase)
        return phase

    def finish(self, c, *, skip=False):
        """Leave a short, empty outline on return, never a stale button or text."""
        if skip or c.reduced_motion:
            self.departing = None
            return
        if self.visible.keys() - self.previous.keys():
            self.departing = None
        elif self.previous and (key := next(reversed(self.previous))) not in self.visible:
            self.departing = self.previous[key], c.animation_time
        if self.departing:
            panel, since = self.departing
            elapsed = c.animation_time - since
            if elapsed >= .12:
                self.departing = None
            else:
                panel.corners(c, .1 + .9 * ease(elapsed, .12))
