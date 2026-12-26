"""Two T flip-flops on one rising edge drive the Signal Yard clock."""

from functools import cache
from math import cos, pi, sin
from typing import NamedTuple

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_pulse import clock_wave


T0 = pg.Rect(496, 308, 232, 54)
T1 = pg.Rect(496, 232, 232, 54)
TICK = pg.Rect(958, 491, 205, 55)
SOURCES = ("0", "1", "Q0", "NOT Q0")
BRASS = "#eb9950"
NIGHT = "#132345"
DUSK = "#384376"
CREAM = "#ffedb0"


class Edge(NamedTuple):
    before: int
    inputs: int
    after: int


class Tower:
    def __init__(self):
        self.t0 = self.t1 = self.q = 0
        self.route = [0]
        self.last = self.miss = None
        self.restarted = False
        self.done = False

    @property
    def inputs(self):
        low = self.q & 1
        high_input = (0, 1, low, 1 - low)[self.t1]
        return (high_input << 1) | self.t0

    def edit(self):
        self.restarted = self.restarted or self.last is not None
        self.route = [self.q]
        self.last = self.miss = None

    def low(self):
        self.t0 ^= 1
        self.edit()

    def high(self):
        self.t1 = (self.t1 + 1) % len(SOURCES)
        self.edit()

    def tick(self):
        # Both T inputs sample the same old Q, including feedback through NOT.
        before, inputs = self.q, self.inputs
        self.q = before ^ inputs
        self.last = Edge(before, inputs, self.q)
        self.restarted = False
        step = (self.q - before) % 4
        if step in (0, 2):
            self.miss = "hold" if step == 0 else "skip"
            self.route = [self.q]
        elif len(self.route) > 1 and self.q == self.route[-2]:
            self.miss = "reverse"
            self.route = [before, self.q]
        else:
            self.miss = None
            self.route = [*self.route[-4:], self.q]
            self.done |= len(self.route) == 5

    def controls(self):
        yield T0, pg.K_a, self.low
        yield T1, pg.K_b, self.high
        yield TICK, pg.K_t, self.tick

    def advice(self):
        compare = "Read the pairs below the chips. Which window changes every step from 0 to 1 to 2?"
        sample = "Both chips read the old bits together. NOT Q0 means the opposite of the right window."
        if self.miss:
            why = {
                "hold": "The hand stayed still. Which chips had a 0 at Tick? A 0 tells a chip to hold.",
                "skip": "The hand jumped two marks. Compare the right window before and after that Tick.",
                "reverse": "Back where we started! Which chip should sometimes hold and sometimes flip?",
            }[self.miss]
            return "oops", (why, compare, sample)
        if len(self.route) == 5:
            return "cheer", ("One lap! Both chips shared a Tick, even when only one window changed.",
                             "Compare the last Tick with the next one. Which input follows a window?",
                             "Can you turn the clock the other way? Your badge is safe.")
        if self.last:
            return "think", ("One mark per Tick. Keep the same direction all the way around.", compare, sample)
        if self.restarted:
            return "think", (f"New rule, fresh lap from {self.q}. The windows keep their bits until you Tick.", compare, sample)
        return "hello", ("A picks from two rules and B from four. At Tick, 0 holds its bit and 1 flips it.",
                         compare, sample)

    def draw(self, c, age, bind=lambda action: action, *, show_key=False):
        motion = age if self.last and not c.reduced_motion else None
        c.box((75, 166, 1130, 412), DEEP, EDGE)
        draw_clock(c, self.q, self.last, motion)
        c.box((474, 182, 714, 198), SEA, EDGE)
        for title, x in (("Set a rule", 612), ("Next Tick", 875), ("Saved", 1084)):
            center(c, title, (x, 205), 20, FOAM)
        for i, rect, key, action, source in (
            (1, T1, "B", self.high, SOURCES[self.t1]),
            (0, T0, "A", self.low, str(self.t0)),
        ):
            c.button(rect, f"T{i} = {source}   [{key}]", bind(action), TILE, WHITE)
            chip(c, rect.centery, i, self.inputs >> i & 1, self.q >> i & 1)
        c.box((474, 391, 714, 54), SEA, EDGE)
        if self.last and not show_key:
            e = self.last
            center(c, "Last Tick", (554, 418), 21, SUN)
            center(c, f"T1 T0 = {e.inputs:02b}", (718, 418), 21, WHITE)
            center(c, f"{e.before:02b}", (893, 418), 23, WHITE, True)
            arrow(c.screen, 951, 418, MINT)
            if motion is not None and 0 <= motion < .32:
                c.box((930 + round(32 * motion / .32), 414, 8, 8), WHITE)
            center(c, f"{e.after:02b}", (1010, 418), 23, MINT, True)
            center(c, f"= {e.after}", (1100, 418), 24, SUN)
        else:
            center(c, "Windows", (550, 418), 20, SUN)
            for value in range(4):
                rect = pg.Rect(629 + value * 133, 397, 122, 41)
                selected = value == self.q
                c.box(rect, GOLD if selected else DEEP)
                center(c, f"{value:02b} = {value}", rect.center, 21, INK if selected else WHITE)
        c.box((474, 456, 714, 107), SEA, EDGE)
        center(c, f"Lap     {len(self.route) - 1} / 4", (662, 478), 19, FOAM)
        for i in range(5):
            x = 525 + 68 * i
            current = i == len(self.route) - 1
            if i:
                pg.draw.line(c.screen, MINT if i < len(self.route) else EDGE, (x - 44, 524), (x - 23, 524), 4)
            c.box((x - 23, 501, 46, 46), GOLD if current else DEEP, MINT if i < len(self.route) else EDGE)
            if i < len(self.route):
                center(c, self.route[i], (x, 524), 21, INK if current else WHITE, True)
        clock_wave(c.screen, (845, 502, 87, 32), motion)
        c.button(TICK, "Tick  [T]", bind(self.tick), MINT, INK)


def arrow(screen, x, y, color):
    pg.draw.rect(screen, color, (x - 17, y - 2, 26, 5))
    pg.draw.polygon(screen, color, [(x + 16, y), (x + 4, y - 9), (x + 4, y + 9)])


def chip(c, y, i, t, q):
    color = GOLD if t else FOAM
    arrow(c.screen, 760, y, color)
    for x in range(817, 957, 32):
        pg.draw.rect(c.screen, FOAM, (x, y - 31, 12, 62))
    c.box((790, y - 25, 174, 50), NIGHT, color)
    center(c, f"{t}   {'Flip' if t else 'Hold'}", (877, y), 22, color)
    arrow(c.screen, 994, y, MINT if q else FOAM)
    c.box((1023, y - 25, 132, 50), GOLD if q else DEEP, BRASS if q else EDGE)
    center(c, f"Q{i} = {q}", (1089, y), 22, INK if q else WHITE)


@cache
def coast():
    """Paint the dial at one third size so the clock hand shares the scenery's pixel grid."""
    s = pg.Surface((123, 126))
    for y, color in ((0, NIGHT), (24, "#243662"), (47, DUSK), (72, "#875881"),
                     (85, "#dd8079"), (99, "#ffc779"), (106, "#184967")):
        s.fill(color, (0, y, 123, 126 - y))
    for x, y in ((6, 41), (108, 11), (28, 9), (113, 55), (20, 24), (88, 6), (8, 78)):
        s.fill(CREAM, (x, y - 1, 1, 3))
        s.fill(CREAM, (x - 1, y, 3, 1))
    for x, y in ((0, 63), (102, 74), (16, 48), (90, 28)):
        s.fill("#b67790", (x, y, 21, 2))
        s.fill("#b67790", (x + 5, y - 2, 10, 2))
    for x in range(0, 124, 6):
        top = 104 - (x * 13 % 17)
        s.fill(NIGHT, (x, top, 6, 109 - top))
        s.fill(GOLD, (x + 2, top + 3, 2, 2))
        s.fill("#65bdc6", (x, 110 + x % 13, 4, 1))
    s.fill(NIGHT, (19, 35, 85, 91))
    s.fill("#8e4947", (22, 35, 79, 91))
    for x in (22, 96):
        s.fill(BRASS, (x, 35, 5, 91))
        s.fill(CREAM, (x, 35, 1, 91))
        for y in range(48, 126, 10):
            s.fill("#783441", (x, y, 5, 1))
    for i, color in ((0, NIGHT), (3, BRASS), (5, "#258e91"), (8, "#14667a")):
        pg.draw.polygon(s, color, [(9 + 2*i, 37), (61, 2 + i), (113 - 2*i, 37)])
    for x in (15, 101):
        s.fill(NIGHT, (x, 21, 7, 9))
        s.fill(BRASS, (x + 1, 23, 5, 6))
        s.fill(CREAM, (x + 2, 23, 2, 5))
    for y, h, color in ((29, 9, NIGHT), (30, 3, BRASS), (30, 1, CREAM),
                        (93, 10, NIGHT), (95, 4, BRASS), (95, 1, CREAM)):
        s.fill(color, (12, y, 99, h))
    for r, color in ((43, NIGHT), (41, BRASS), (39, CREAM), (37, NIGHT), (35, "#1c4060")):
        pg.draw.circle(s, color, (61, 59), r)
    for i in range(16):
        angle = i * pi / 8
        x, y = round(61 + 33 * sin(angle)), round(59 - 33 * cos(angle))
        s.fill(CREAM if i % 4 == 0 else "#7ba9b3", (x - 1, y - 1, 2, 2))
    return s


def draw_clock(c, q, last, age):
    s = coast().copy()
    position = q
    if last and age is not None and 0 <= age < .38:
        t = age / .38
        steps = (q - last.before) % 4
        position = last.before + (-1 if steps == 3 else steps) * t*t*(3 - 2*t)
    angle = position * pi / 2
    for radius, width, color in ((19, 5, NIGHT), (18, 3, MINT)):
        tip = (round(61 + radius * sin(angle)), round(59 - radius * cos(angle)))
        pg.draw.line(s, color, (61, 59), tip, width)
    pg.draw.circle(s, NIGHT, (61, 59), 5)
    pg.draw.circle(s, GOLD, (61, 59), 3)
    for i in (0, 1):
        x = 65 if i == 0 else 30
        s.fill(NIGHT, (x, 103, 28, 20))
        s.fill(GOLD if q & (1 << i) else DUSK, (x + 1, 104, 26, 18))
    c.screen.blit(pg.transform.scale_by(s, 3), (90, 182))
    for i, (dx, dy) in enumerate(((0, -78), (78, 0), (0, 78), (-78, 0))):
        center(c, i, (273 + dx, 359 + dy), 26, SUN if q == i else WHITE, True)
    for index, x in ((1, 222), (0, 327)):
        bit = q >> index & 1
        center(c, f"Q{index}", (x - 18, 521), 18, INK if bit else FOAM)
        center(c, bit, (x + 16, 521), 25, INK if bit else WHITE, True)
    pg.draw.rect(c.screen, EDGE, (90, 182, 369, 378), 2)
