"""Two T flip-flops on one rising edge drive the Signal Yard clock."""

from functools import cache
from math import cos, pi, sin
from typing import NamedTuple

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island.clock_art import control
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_pulse import clock_wave


T0 = pg.Rect(488, 313, 255, 64)
T1 = pg.Rect(488, 234, 255, 64)
TICK = pg.Rect(966, 483, 207, 70)
LAST = pg.Rect(474, 398, 714, 62)
SOURCES = ("0", "1", "Q0", "NOT Q0")
BRASS = "#eb9950"
NIGHT = "#132345"
DUSK = "#384376"
CREAM = "#ffedb0"


class Edge(NamedTuple):
    before: int
    inputs: int
    after: int

    @classmethod
    def sample(cls, before, t0, t1):
        # Both chips use the same old Q0, even through NOT. A 1 toggles its bit.
        low = before & 1
        inputs = ((0, 1, low, 1 - low)[t1] << 1) | t0
        return cls(before, inputs, before ^ inputs)


class Reading(NamedTuple):
    edge: Edge
    source: int
    upcoming: Edge
    next_source: int


class Tower:
    def __init__(self):
        self.t0 = self.t1 = self.q = 0
        self.route = [0]
        self.last = self.miss = None
        self.reading = None
        self.restarted = False
        self.done = False

    @property
    def upcoming(self):
        return Edge.sample(self.q, self.t0, self.t1)

    @property
    def inputs(self):
        return self.upcoming.inputs

    def edit(self):
        self.restarted = self.restarted or self.last is not None
        self.route = [self.q]
        self.last = self.miss = None
        if self.reading:
            # Preserve the actual Tick and rule. Only the practice inputs change.
            self.reading = self.reading._replace(upcoming=self.upcoming, next_source=self.t1)

    def low(self):
        self.t0 ^= 1
        self.edit()

    def high(self):
        self.t1 = (self.t1 + 1) % len(SOURCES)
        self.edit()

    def tick(self):
        self.last = self.upcoming
        before, self.q = self.last.before, self.last.after
        self.reading = Reading(self.last, self.t1, self.upcoming, self.t1)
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
        compare = "Read the pairs from 0 to 1 to 2. Which window changes every time?"
        sample = "Q0 is the right window. NOT Q0 gives the opposite bit."
        if self.miss:
            old, new = self.last.before, self.last.after
            if self.miss == "hold":
                return "oops", (
                    f"Still on {old}! Look at Last Tick. Did either window change?",
                    "Both windows held. What did each chip read at the arrow?",
                    "Tap Last Tick to replay it. What makes a window flip?",
                )
            if self.miss == "skip":
                return "oops", (
                    f"We jumped from {old} to {new}! Check the right window, Q0.",
                    f"Q1 flipped, but Q0 stayed at {old & 1}. Compare the two arrows.",
                    "Tap Last Tick. Which window changes on every single step?",
                )
            turn = "Both windows flipped." if self.last.inputs == 3 else "Only Q0 flipped."
            return "oops", (
                f"Back to {new}! We went from {new} to {old} and straight back.",
                f"{turn} Should Q1 always do the same thing?",
                "Tap Last Tick. Does Q1 need to flip at every mark?",
            )
        if len(self.route) == 5:
            return "cheer", ("One lap! Both chips read together, even when only one bit flips.",
                             "Try Replay. Can you predict the next mark?",
                             "Can you turn the clock the other way? Your badge is safe.")
        if self.last:
            return "think", ("One mark per Tick. Keep going in the same direction.", compare, sample)
        if self.restarted:
            return "think", (f"New rule, fresh lap from {self.q}. Both bits stay put until Tick.", compare, sample)
        return "hello", ("Tap a rule to change it. On Tick, 0 keeps a bit and 1 flips it.", compare, sample)

    def draw(self, c, age, bind=lambda action: action, *, clue=0, replay=None):
        motion = age if self.last and not c.reduced_motion else None
        c.box((75, 166, 1130, 412), DEEP, EDGE)
        draw_clock(c, self.q, self.last, motion)
        c.box((474, 182, 714, 208), SEA, EDGE)
        for title, x in (("Pick a rule", 614), ("Next Tick", 874), ("Saved now", 1092)):
            center(c, title, (x, 206), 26, FOAM)
        inputs = self.inputs
        for i, rect, key, action, source in (
            (1, T1, "B", self.high, SOURCES[self.t1]),
            (0, T0, "A", self.low, str(self.t0)),
        ):
            control(c, rect, f"T{i} = {source}", bind(action), key, size=27)
            chip(c, rect.centery, i, inputs >> i & 1, self.q >> i & 1)
        c.box(LAST, SEA, EDGE)
        if self.miss:
            last_tick(c, self.last, motion, replay, clue)
        elif self.reading and (clue != 1 or len(self.route) == 5):
            e = self.reading.edge
            center(c, "Last Tick", (553, 429), 25, SUN)
            result = ("Both held", "Q0 flipped", "Q1 flipped", "Both flipped")[e.inputs]
            center(c, result, (742, 429), 26, WHITE)
            center(c, f"{e.before:02b}", (900, 429), 27, WHITE, True)
            arrow(c.screen, 964, 429, MINT)
            if motion is not None and 0 <= motion < .32:
                c.box((943 + round(32 * motion / .32), 425, 8, 8), WHITE)
            center(c, f"{e.after:02b}", (1028, 429), 27, MINT, True)
            center(c, f"= {e.after}", (1122, 429), 27, SUN)
        else:
            center(c, "Windows", (545, 429), 24, SUN)
            for value in range(4):
                rect = pg.Rect(613 + value * 141, 405, 134, 48)
                selected = value == self.q
                c.box(rect, GOLD if selected else DEEP)
                center(c, f"{value:02b} = {value}", rect.center, 26, INK if selected else WHITE)
        c.box((474, 468, 714, 98), SEA, EDGE)
        center(c, f"Lap   {len(self.route) - 1} / 4", (662, 488), 24, FOAM)
        for i in range(5):
            x = 523 + 70 * i
            current = i == len(self.route) - 1
            if i:
                pg.draw.line(c.screen, MINT if i < len(self.route) else EDGE, (x - 44, 532), (x - 25, 532), 4)
            c.box((x - 26, 506, 52, 52), GOLD if current else DEEP, MINT if i < len(self.route) else EDGE)
            if i < len(self.route):
                center(c, self.route[i], (x, 532), 26, INK if current else WHITE, True)
        clock_wave(c.screen, (851, 502, 87, 32), motion)
        control(c, TICK, "Tick", bind(self.tick), "T", MINT, size=30)


def last_tick(c, edge, age, replay, clue):
    """Keep the actual sampled changes separate from the live next-Tick inputs."""
    y = LAST.centery
    if replay:
        c.game_button(LAST, "", replay, TILE)
        pressed = not c.reduced_motion and c.press_point and LAST.collidepoint(c.press_point)
        y += board_buttons.face_depth(c.press_age if pressed else None) - 2
    center(c, "Last Tick", (553, y), 26, SUN)
    # A skip leaves the right window in place. A reversal needs a look at the left.
    focus = {0: (1, 0), 2: (0,)}.get(edge.inputs, (1,))
    for bit, x in ((1, 759), (0, 1034)):
        flipped = edge.inputs >> bit & 1
        accent = GOLD if flipped else FOAM
        badge = pg.Rect(x - 132, y - 22, 262, 44)
        c.box(badge, NIGHT)
        if clue == 1 and bit in focus:
            pg.draw.rect(c.screen, SUN, badge, 3)
        center(c, f"Q{bit}", (x - 102, y), 26)
        center(c, edge.before >> bit & 1, (x - 55, y), 24, WHITE, True)
        arrow(c.screen, x - 18, y, accent)
        if age is not None and 0 <= age < .32:
            c.box((x - 39 + round(32 * age / .32), y - 4, 8, 8), WHITE)
        center(c, edge.after >> bit & 1, (x + 20, y), 24, MINT, True)
        center(c, "Flip" if flipped else "Hold", (x + 81, y), 26, accent)
    if clue == 2:
        pg.draw.rect(c.screen, SUN, LAST.inflate(4, 4), 3)


def arrow(screen, x, y, color):
    pg.draw.rect(screen, color, (x - 17, y - 2, 26, 5))
    pg.draw.polygon(screen, color, [(x + 16, y), (x + 4, y - 9), (x + 4, y + 9)])


def chip(c, y, i, t, q):
    color = GOLD if t else FOAM
    arrow(c.screen, 767, y, color)
    for x in range(817, 957, 32):
        pg.draw.rect(c.screen, FOAM, (x, y - 31, 12, 62))
    c.box((790, y - 26, 174, 52), NIGHT, color)
    center(c, f"{t}   {'Flip' if t else 'Hold'}", (877, y), 28, color)
    # The live window is still holding its bit, even if a flip is queued.
    c.box((988, y - 28, 4, 56), EDGE)
    c.box((1019, y - 29, 147, 58), GOLD if q else DEEP, BRASS if q else EDGE)
    center(c, f"Q{i} = {q}", (1092, y), 28, INK if q else WHITE)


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
        center(c, f"Q{index}", (x - 17, 521), 23, INK if bit else FOAM)
        center(c, bit, (x + 20, 521), 28, INK if bit else WHITE, True)
    pg.draw.rect(c.screen, EDGE, (90, 182, 369, 378), 2)
