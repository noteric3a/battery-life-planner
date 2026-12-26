"""Magnify the real scope demo trace and measure a repeat between two turning points."""

from math import isclose

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, FOAM, SUN, center
from battery_quest.meter_bay.bench_instruments import GRID, scope_marks, scope_sample
from battery_quest.meter_bay.rooftop import EDGE, NIGHT, PANEL


AREA = pg.Rect(18, 157, 905, 423)
GRAPH = pg.Rect(90, 213, 800, 210)
AQUA = "#7bd8f3"
PEACH = "#ffad88"
PAPER = "#092030"


def point_at(ms, volts, scale):
    return (GRAPH.left + round(ms * GRAPH.w / (10 * scale)),
            GRAPH.bottom - round(volts * GRAPH.h / 5))


class WaveRuler:
    """Page three uses two whole periods from the fixed-trigger A to ground example."""

    def __init__(self, reading, scale):
        self.period = 1000 / reading.frequency
        self.scale = scale
        # Use the exact peak times, not their rounded locations on the small display.
        peaks = scope_marks(reading, scale)
        self.points = tuple((mark.ms + cycle * self.period, mark.volts)
                            for cycle in (0, 1) for mark in peaks)
        self.picked = ()
        self.solved = set()

    @property
    def gap(self):
        if len(self.picked) == 2:
            a, b = self.picked
            return abs(self.points[b][0] - self.points[a][0])

    def markers(self):
        for i, (ms, volts) in enumerate(self.points):
            x, y = point_at(ms, volts, self.scale)
            key = pg.Rect(0, 0, 94, 42)
            key.center = x, GRAPH.top - 28 if i % 2 == 0 else GRAPH.bottom + 28
            yield i, key, (x, y)

    def pick(self, i):
        if len(self.picked) == 1:
            self.picked = () if i == self.picked[0] else (*self.picked, i)
        else:
            self.picked = (i,)
        if self.gap is not None and isclose(self.gap, self.period):
            self.solved.add(i % 2)

    def event(self, c, event):
        for i, button, point in self.markers():
            if event.type == pg.MOUSEBUTTONDOWN:
                if not button.union(pg.Rect(point[0] - 25, point[1] - 24, 50, 48)).collidepoint(event.pos):
                    continue
            elif event.key not in (pg.K_1 + i, getattr(pg, f"K_KP{i + 1}")):
                continue
            self.pick(i)
            c.press(button.center)
            return True
        # A near miss on the graph should not dismiss the entire walkthrough.
        return event.type == pg.MOUSEBUTTONDOWN and AREA.collidepoint(event.pos)

    def reply(self):
        if not self.picked:
            return None
        if self.gap is None:
            i, = self.picked
            kind = "high" if i % 2 == 0 else "low"
            return Reaction(f"You marked a {kind} point. Where does that shape repeat? Pick another point.", "?")
        if self.gap < self.period and not isclose(self.gap, self.period):
            return Reaction("Only half a cycle. Do the ends of your span have the same shape? Try a new pair.", "?")
        if not isclose(self.gap, self.period):
            return Reaction("You passed a whole cycle and kept going. Look for the first repeat of that shape.", "!")
        if len(self.solved) == 2:
            return Reaction("Both ways give the same period! Frequency counts how many cycles fit in a second.")
        return Reaction("One cycle! Its length in time is the period. Can you find another pair that works?")


def enlarged_wave(c, reading, scale, page, age, ruler=None, cursor=None):
    """Time runs left to right. Magnify voltage and time independently."""
    c.box(AREA, PANEL, EDGE)
    c.box(GRAPH, PAPER, EDGE)
    for n in range(11):
        x = GRAPH.x + n * GRAPH.w // 10
        pg.draw.line(c.screen, EDGE, (x, GRAPH.y), (x, GRAPH.bottom), 2)
    for n in range(6):
        y = GRAPH.bottom - n * GRAPH.h // 5
        pg.draw.line(c.screen, EDGE, (GRAPH.left, y), (GRAPH.right, y), 2)
        center(c, f"{n} V", (55, y), 19, FOAM)
    points = []
    for dx in range(GRAPH.w + 1):
        _, voltage = scope_sample(reading, scale, dx * GRID.w / GRAPH.w)
        points.append((GRAPH.left + dx, GRAPH.bottom - round(voltage * GRAPH.h / 5)))
    pg.draw.lines(c.screen, MINT, False, points, 4)
    if ruler is not None:
        measure_time(c, ruler, points, age)
    elif page == 1:
        center(c, f"1 square = {scale:g} ms", (GRAPH.centerx, 185), 21, SUN)
        for i in range(10):
            on = age is None or age >= i * .08
            box = pg.Rect(GRAPH.x + 80 * i + 2, 439, 76, 36)
            c.box(box, MINT if on else DEEP, EDGE)
            center(c, i + 1, box.center, 18, INK if on else FOAM)
        cycles = 10 * scale * reading.frequency / 1000
        count = "1 cycle" if isclose(cycles, 1) else f"{cycles:g} cycles"
        center(c, f"{10 * scale:g} ms across     ·     {count}", (GRAPH.centerx, 506), 24, WHITE)
        center(c, f"Signal stays at {reading.frequency:,g} Hz", (GRAPH.centerx, 549), 21, AQUA)
    else:
        measure_height(c, reading, scale, cursor)


def measure_time(c, ruler, points, age):
    selected = []
    for i, button, pos in ruler.markers():
        on = i in ruler.picked
        if on:
            selected.append(pos[0])
            for y in range(pos[1], 493, 9):
                c.box((pos[0] - 1, y, 3, 5), GOLD)
        pg.draw.line(c.screen, GOLD if on else FOAM, button.center, pos, 3)
        pg.draw.circle(c.screen, NIGHT, pos, 12)
        pg.draw.circle(c.screen, GOLD if on else WHITE, pos, 9, 4)
        board_buttons.draw(c, button, f"[{i + 1}]", GOLD if on else TILE, INK if on else WHITE)
    if len(selected) < 2:
        line = "Pick another point" if selected else "Tap two numbered points or press 1 to 4"
        center(c, line, (GRAPH.centerx, 504), 22, WHITE)
    else:
        left, right = selected
        matched = isclose(ruler.gap, ruler.period)
        color = MINT if matched else PEACH
        end = right if age is None else left + round((right - left) * min(1, age / .62))
        span = points[left - GRAPH.left:end - GRAPH.left + 1]
        if len(span) > 1:
            pg.draw.lines(c.screen, GOLD if matched else color, False, span, 5)
            if end < right:
                pg.draw.circle(c.screen, WHITE, span[-1], 7)
        pg.draw.lines(c.screen, color, False, ((left, 488), (left, 500), (right, 500), (right, 488)), 4)
        label = "1 cycle" if matched else "Half a cycle" if ruler.gap < ruler.period else "1.5 cycles"
        center(c, f"{ruler.gap:g} ms    ·    {label}", (GRAPH.centerx, 525), 22, color)
    for n, caption in enumerate(("High to high", "Low to low")):
        x, y = 338 + n * 280, 555
        c.box((x - 96, y - 11, 22, 22), DEEP, MINT if n in ruler.solved else FOAM)
        if n in ruler.solved:
            pg.draw.lines(c.screen, MINT, False, ((x - 93, y), (x - 86, y + 7), (x - 76, y - 8)), 4)
        center(c, caption if n in ruler.solved else f"Pair {n + 1}", (x + 14, y), 19, WHITE)


def measure_height(c, reading, scale, cursor):
    high, low = scope_marks(reading, scale)
    for mark, color, label_y in ((high, GOLD, 185), (low, AQUA, 455)):
        x, y = point_at(mark.ms, mark.volts, scale)
        for left in range(x, 845, 12):
            c.box((left, y - 1, 6, 3), color)
        pg.draw.circle(c.screen, NIGHT, (x, y), 12)
        pg.draw.circle(c.screen, color, (x, y), 9, 0 if cursor == mark.pos else 3)
        center(c, f"{mark.name}   {mark.volts:.2f} V", (x, label_y), 21, color)
    y1, y2 = (point_at(mark.ms, mark.volts, scale)[1] for mark in (high, low))
    pg.draw.line(c.screen, WHITE, (850, y1), (850, y2), 3)
    for y, dy in ((y1, 12), (y2, -12)):
        pg.draw.polygon(c.screen, WHITE, ((850, y), (842, y + dy), (858, y + dy)))
    center(c, "Peak to peak", (GRAPH.centerx, 495), 22, SUN)
    center(c, f"{high.volts:.2f} V  −  {low.volts:.2f} V  =  {high.volts - low.volts:.2f} V", (GRAPH.centerx, 539), 25, WHITE)
