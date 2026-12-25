"""A saved reading on the same voltage scale as the live scope, with labeled line styles."""

from dataclasses import dataclass
from functools import lru_cache
from math import hypot

import pygame as pg

from battery_quest.common.console import MINT
from battery_quest.island.island_art import DEEP, center
from battery_quest.meter_bay.bench_instruments import DIV, GRID, crowded_trace, scope_sample
from battery_quest.meter_bay.bench_meter import Reading


REFERENCE = pg.Rect(1161, 36, 81, 34)
KEY = pg.Rect(363, 383, 339, 24)
LILAC = "#dbacff"


def comparison(s, reading):
    """Use only the earlier accepted reading and the requested live probe pair."""
    if (s.saved_signal is None or s.mode != "Scope" or not reading or reading.error
            or not reading.amplitude or not s.matches(s.task.pair)
            or (s.task.hz and s.frequency != s.task.hz)):
        return None
    return ScopeComparison(s.saved_signal, reading, s.scale)


@lru_cache(maxsize=24)
def _dashes(signal, scale, zero):
    """Space the dashes along the curve so steep slopes still look dashed."""
    paths = []
    path = []
    length = 0
    for step in range(4 * GRID.width + 1):
        x = step / 4
        _, volts = scope_sample(signal, scale, x)
        y = zero - DIV * volts
        if step:
            length += hypot(.25, y - last)
        last = y
        if length % 12 < 7:
            pos = GRID.left + round(x), round(y)
            if not path or pos != path[-1]:
                path.append(pos)
        elif path:
            if len(path) > 1:
                paths.append(tuple(path))
            path = []
    if len(path) > 1:
        paths.append(tuple(path))
    return tuple(paths)


@dataclass(frozen=True)
class ScopeComparison:
    saved: Reading
    live: Reading
    scale: float

    @property
    def limits(self):
        """A second time scale would misalign peaks. Show the voltage range instead."""
        return bool(self.saved.amplitude and (
            self.saved.frequency != self.live.frequency or crowded_trace(self.live, self.scale)
        ))

    def draw_reference(self, screen, zero):
        if self.saved.amplitude and not self.limits:
            for dash in _dashes(self.saved, self.scale, zero):
                pg.draw.lines(screen, LILAC, False, dash, 2)
            return
        levels = (self.saved.value,)
        if self.limits:
            levels = (self.saved.value + self.saved.amplitude, self.saved.value - self.saved.amplitude)
        for volts in levels:
            row = zero - round(volts * DIV)
            for x in range(GRID.left, GRID.right - 5, 12):
                screen.fill(LILAC, (x, row, 7, 2))

    def labels(self, ms=None):
        """Show both voltages at the same instant only for the same signal frequency."""
        if self.live.frequency != self.saved.frequency and self.saved.frequency:
            return (f"{self.live.frequency / 1000:g} kHz  {2 * self.live.amplitude:.2f} Vpp",
                    f"{self.saved.frequency:g} Hz  {2 * self.saved.amplitude:.2f} Vpp")
        wave = self.saved.amplitude > 0
        here, prior = ("Tap B", "Input A") if wave else ("Wave", "DC")
        if ms is not None and not self.limits:
            x = ms * DIV / self.scale
            return (f"{here}  {scope_sample(self.live, self.scale, x)[1]:.2f} V",
                    f"{prior}  {scope_sample(self.saved, self.scale, x)[1]:.2f} V")
        saved = f"A  {2 * self.saved.amplitude:.2f} Vpp" if wave else f"DC  {self.saved.value:.2f} V"
        return f"{here}  {2 * self.live.amplitude:.2f} Vpp", saved

    def draw_key(self, c, ms):
        """Fit between the source and the widest possible contact label below the capacitor."""
        pg.draw.rect(c.screen, DEEP, KEY, border_radius=5)
        for i, label in enumerate(self.labels(ms)):
            left = KEY.left + 169 * i
            ink = LILAC if i else MINT
            for dx in ((0, 12) if i else (0,)):
                c.box((left + 7 + dx, KEY.centery - 1, 7 if i else 19, 3), ink)
            center(c, label, (left + 97, KEY.centery), 15, ink)

    def mark_sample(self, screen, x, ms, zero, live_y):
        """Align the saved sample with the cursor. Protect the live ring at crossings."""
        if self.limits:
            return
        volts = scope_sample(self.saved, self.scale, ms * DIV / self.scale)[1]
        y = zero - round(volts * DIV)
        if abs(y - live_y) >= 14:
            screen.fill(DEEP, (x - 5, y - 5, 11, 11))
            pg.draw.rect(screen, LILAC, (x - 4, y - 4, 9, 9), 2)

    def note(self):
        if not self.saved.amplitude:
            return "The dashed line is your DC average. Point to the wave to compare. R hides the line."
        if self.limits:
            return "The dashed lines mark the high and low voltages of the first reading. R hides them."
        return "The dashed wave is input A. Point to a peak to compare both voltages. R hides A."
