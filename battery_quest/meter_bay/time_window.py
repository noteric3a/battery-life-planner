"""Compare the span of the student's scope with the requested number of cycles."""

from dataclasses import dataclass

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.island.island_art import DEEP, FOAM, center
from battery_quest.meter_bay.bench_instruments import GRID, scope_sample
from battery_quest.meter_bay.bench_meter import Reading
from battery_quest.meter_bay.rooftop import EDGE, NIGHT, PANEL
from battery_quest.meter_bay.scope_note import DOCKED, WIDE


def cycles(count):
    return f"{count:g} cycle" if count <= 1 else f"{count:g} cycles"


@dataclass(frozen=True)
class TimeWindow:
    """The trigger and the input signal stay fixed when the time scale changes."""

    reading: Reading
    scale: float
    target: float
    frozen: bool

    @classmethod
    def current(cls, s, reading):
        if s.scaling_trace(reading):
            return cls(reading, s.scale, s.task.scale, s.frozen)

    @property
    def period(self):
        return 1000 / self.reading.frequency

    @property
    def action(self):
        if self.scale == self.target:
            return "Log" if self.frozen else "Freeze"
        if self.frozen:
            return "Resume"
        return "More time" if self.scale < self.target else "Less time"

    @property
    def clue(self):
        key, amount = ("Right", "more") if self.scale < self.target else ("Left", "less")
        if self.frozen:
            return f"Back at the bench, resume with Space. Then try the {key} arrow to see {amount} time."
        return f"Try the {key} arrow to see {amount} time. The wave stays at {self.reading.frequency:,g} Hz."

    @property
    def shortcut(self):
        """The wide view has a Scope button, with the time arrows one click away."""
        key = "Right arrow or click >" if self.scale < self.target else "Left arrow or click <"
        if self.frozen:
            return f"Press Space or open Scope [F2] and choose Resume. Then use {key} on Scope."
        return f"Use {key} on Scope [F2]."

    def header(self, c, box, motion):
        """Compare lengths on one time axis. Separate cycles where they fit."""
        x, y, w, h = box
        fits = self.scale == self.target
        ink = MINT if fits else GOLD
        width = w - 424
        start = x + 166
        longest = 10 * max(self.scale, self.target)
        step = width * self.period / longest
        # Briefly trace the new extent without interpolating the measured value.
        phase = 1 if c.reduced_motion else min(motion.progress(k, .44) for k in
                                               ("scale", "frequency", "mode", "red", "black", "warning"))
        for i, (name, span, color) in enumerate((("Now", 10 * self.scale, ink), ("Goal", 10 * self.target, FOAM))):
            row = y + (2 * i + 1) * h // 4
            center(c, name, (x + 34, row), 25, color)
            center(c, f"{span:g} ms", (x + 115, row), 25, WHITE)
            center(c, cycles(span / self.period), (start + width + 72, row), 24, color)
            length = round(width * span / longest)
            c.box((start, row - 9, width, 18), NIGHT)
            c.box((start, row - 8, length, 16), color)
            # At high counts stop drawing dividers before they merge into a solid block.
            if step >= 8:
                for j in range(1, int(span / self.period) + 1):
                    offset = round(step * j)
                    if offset < length:
                        c.box((start + offset - 1, row - 8, 3, 16), DEEP)
            if i == 0 and phase < 1:
                c.box((start + round((length - 4) * phase), row - 9, 4, 18), WHITE)

        cx, cy = x + w - 57, y + h // 4
        c.box((cx - 59, y + 6, 2, h - 12), EDGE)
        if fits:
            pg.draw.lines(c.screen, MINT, False, ((cx - 13, cy), (cx - 4, cy + 8), (cx + 13, cy - 9)), 5)
        elif self.frozen:
            pg.draw.polygon(c.screen, ink, ((cx - 8, cy - 10), (cx + 10, cy), (cx - 8, cy + 10)))
        else:
            sign = 1 if self.scale < self.target else -1
            for offset in (-7, 7):
                left = cx + offset - 5 * sign
                pg.draw.lines(c.screen, ink, False, ((left, cy - 9), (left + 10 * sign, cy), (left, cy + 9)), 4)
        center(c, self.action, (cx, y + 3 * h // 4), 21, ink)

    def draw(self, c, page, wide, age):
        """Walk from the actual screen time to the shape the student is looking for."""
        box = WIDE if wide else DOCKED
        c.box(box, NIGHT)
        c.box(box.inflate(-6, -6), PANEL, EDGE)
        area = pg.Rect(box.x + 18, box.y + 16, box.w * 57 // 100, box.h - 32)
        age = 2 if c.reduced_motion else max(0, age - .17)
        size = 32 if wide else 26
        if not page:
            self.squares(c, area, age, size)
            pairs = (("1 square", f"{self.scale:g} ms"), ("10 squares", f"{self.scale * 10:g} ms"))
        else:
            self.wave(c, area, age)
            span = 10 * self.target
            pairs = (("1 cycle", f"{self.period:g} ms"), ("Goal", cycles(span / self.period)))
        for i, (label, value) in enumerate(pairs):
            y = box.centery + (2 * i - 1) * box.h // 6
            center(c, label, (area.right + box.w // 9, y), size, FOAM)
            center(c, value, (box.right - box.w // 9, y), size + 4, GOLD if not i else MINT)

    @staticmethod
    def squares(c, area, age, size):
        """Light a square for every horizontal division of the time base."""
        step = area.w // 10
        for i in range(10):
            square = pg.Rect(area.x + step * i, area.centery - step // 2, step - 4, step - 4)
            on = age >= i * .12
            c.box(square, (GOLD if not i else MINT) if on else DEEP, EDGE)
            center(c, i + 1, square.center, size, INK if on else WHITE)

    def wave(self, c, area, age):
        """Preview the requested span at the measured phase, with a bracket for one period."""
        c.box(area, NIGHT, EDGE)
        grid = area.inflate(-14, -8)
        grid.h -= 13
        c.box((grid.x, grid.centery, grid.w, 2), EDGE)
        points = []
        for dx in range(grid.w + 1):
            _, volts = scope_sample(self.reading, self.target, GRID.w * dx / grid.w)
            points.append((grid.x + dx, grid.bottom - round(volts * grid.h / 5)))
        pg.draw.lines(c.screen, MINT, False, points, 4)
        one = round(grid.w * self.period / (10 * self.target))
        end = round(one * min(1, age / 1.15))
        if end:
            pg.draw.lines(c.screen, GOLD, False, points[:end + 1], 5)
        if end < one:
            pg.draw.circle(c.screen, WHITE, points[end], 6)
        x, y = grid.x, grid.bottom + 9
        pg.draw.lines(c.screen, GOLD, False, [(x, y - 8), (x, y), (x + one, y), (x + one, y - 8)], 4)
