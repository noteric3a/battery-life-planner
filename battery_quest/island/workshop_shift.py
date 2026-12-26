"""Parcel ferry, a three-stage serial register on a shared rising edge."""

from functools import cache, partial
from typing import NamedTuple

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, RED, TILE, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_pulse import clock_wave


INPUTS = tuple(pg.Rect(109 + 113 * bit, 504, 104, 49) for bit in (0, 1))
TICK = pg.Rect(596, 504, 216, 49)
FERRIES = tuple(pg.Rect(859, 240 + 67 * i, 309, 51) for i in range(2))
SEND = pg.Rect(859, 497, 309, 56)
TARGETS = (0b101, 0b110)
NAMES = ("Pier ferry", "Reef ferry")
SCENE = pg.Rect(90, 182, 738, 288)
BERTHS = (24, 78, 132, 186, 232)
TRAVEL = .48
INK_BLUE = "#172842"
WOOD = "#a96949"
BRASS = "#ffcd76"
GLASS = "#a9eacb"
WAKE = "#67bfba"
BIT_INK = ("#c7e0fa", "#ffdf91")


class Transfer(NamedTuple):
    serial: int
    before: int
    after: int


class Dispatch(NamedTuple):
    ferry: int
    word: int
    result: str


class Shift:
    """A local training board clears storage when opened or Reset is chosen."""

    def __init__(self):
        self.serial = self.saved = self.ferry = 0
        self.sent = set()
        self.last_tick = self.last_send = self.action = None

    @property
    def done(self):
        return len(self.sent) == len(TARGETS)

    def set_input(self, bit):
        self.serial = bit
        self.action = "input"

    def select(self, ferry):
        self.ferry = ferry
        self.action = "select"

    def tick(self):
        before = self.saved
        # Each berth samples its upstream value from before the same rising edge.
        self.saved = self.serial << 2 | before >> 1
        self.last_tick = Transfer(self.serial, before, self.saved)
        self.action = "tick"

    def send(self):
        if self.ferry in self.sent:
            result = "already"
        elif self.saved == TARGETS[self.ferry]:
            self.sent.add(self.ferry)
            result = "sent"
        else:
            result = "mismatch"
        self.last_send = Dispatch(self.ferry, self.saved, result)
        self.action = "send"

    def controls(self):
        for bit, rect in enumerate(INPUTS):
            yield rect, pg.K_0 + bit, partial(self.set_input, bit)
        for i, rect in enumerate(FERRIES):
            yield rect, (pg.K_a, pg.K_b)[i], partial(self.select, i)
        yield TICK, pg.K_t, self.tick
        yield SEND, pg.K_p, self.send

    def advice(self):
        direction = "D enters Q2 on Tick. Where do the old Q2 and Q1 go on that same edge?"
        prediction = "Which bit in the target has to travel farthest? Work from the bits already on the dock."
        if self.action == "send" and self.last_send.result == "mismatch":
            return "oops", ("That ferry needs a different code. The saved parcels stay put. Try another Tick.", direction, prediction)
        if self.done:
            return "cheer", ("Both ferries sailed. One shared edge moved every parcel by exactly one berth.",
                             "The serial input changes one at a time. All three saved bits update together.",
                             "Reset and send the ferries in the other order. Can you use fewer Ticks?")
        if self.action == "send" and self.last_send.result != "mismatch":
            return "think", ("That ferry is sent. Choose the other ferry and keep working from the current code.", direction, prediction)
        if self.action == "tick":
            return "think", ("Compare the saved code with the selected ferry. If it matches, choose Send.", direction, prediction)
        return "hello", ("Choose a parcel for D. It waits until Tick. Match all three saved bits to a ferry's code.", direction, prediction)

    def draw(self, c, age, bind=lambda action: action):
        c.box((75, 166, 1130, 412), DEEP, EDGE)
        motion = age if not c.reduced_motion and age is not None and age >= 0 else None
        self.draw_deck(c, motion)
        self.draw_manifest(c, motion, bind)
        c.box((90, 482, 738, 81), SEA, EDGE)
        c.text("Set serial input D", 109, 486, 15, FOAM)
        for bit, rect in enumerate(INPUTS):
            selected = bit == self.serial
            c.button(rect, f"{bit}  [{bit}]", bind(partial(self.set_input, bit)), GOLD if selected else TILE, INK if selected else WHITE)
        clock_wave(c.screen, (372, 510, 163, 35), motion if self.action == "tick" else None)
        c.button(TICK, "Tick  [T]", bind(self.tick), MINT, INK)

    def draw_deck(self, c, motion):
        scene = harbor().copy()
        for x in BERTHS[:4]:
            deck(scene, x)
        sailing = self.action == "tick" and motion is not None and motion < TRAVEL
        if sailing:
            t = motion / TRAVEL
            progress = t * t * (3 - 2 * t)
            before = self.last_tick.before
            for i, bit in enumerate((self.last_tick.serial, *bits(before))):
                a, b = BERTHS[i:i + 2]
                x = a + round((b - a) * progress)
                y = 49 - round(25 * t * (1 - t))
                parcel(scene, x, y, bit)
        else:
            for x, bit in zip(BERTHS[:4], (self.serial, *bits(self.saved)), strict=True):
                parcel(scene, x, 49, bit)
        c.screen.blit(pg.transform.scale_by(scene, 3), SCENE)
        pg.draw.rect(c.screen, EDGE, SCENE, 2)
        c.text("Serial parcel lane", 107, 192, 17, SUN, True)
        for x, label in zip(BERTHS[:4], ("Input D", "Q2", "Q1", "Q0"), strict=True):
            center(c, label, (SCENE.x + x * 3, 248), 17 if x == BERTHS[0] else 22, WHITE, True)
        center(c, "Exit", (SCENE.x + BERTHS[-1] * 3, 248), 17, FOAM)
        for x, bit in zip(BERTHS[1:4], bits(self.saved), strict=True):
            label = pg.Rect(0, 0, 77, 41)
            label.center = (SCENE.x + x * 3, 397)
            c.box(label, DEEP, MINT if sailing else EDGE)
            center(c, bit, label.center, 27, BIT_INK[bit], True)
        center(c, f"D = {self.serial}", (SCENE.x + BERTHS[0] * 3, 397), 19, WHITE)
        edge = self.last_tick
        receipt = ("Board reset to 000. Setting D leaves the saved bits as they are." if edge is None
                   else f"Last rising edge   ·   D = {edge.serial}   ·   {edge.before:03b} to {edge.after:03b}")
        center(c, receipt, (SCENE.centerx, 448), 21, WHITE)

    def draw_manifest(self, c, motion, bind):
        c.box((843, 182, 342, 381), SEA, EDGE)
        c.text("Ferry codes", 859, 198, 19, SUN, True)
        c.text(f"{len(self.sent)}/{len(TARGETS)} sent", 1094, 200, 21, MINT)
        for i, (rect, name, target) in enumerate(zip(FERRIES, NAMES, TARGETS, strict=True)):
            active = i == self.ferry
            c.button(rect, f"{name} [{chr(65 + i)}]    {target:03b}", bind(partial(self.select, i)),
                     GOLD if active else TILE, INK if active else WHITE)
            if i in self.sent:
                c.box((rect.right - 37, rect.centery - 10, 18, 18), DEEP)
                pg.draw.lines(c.screen, MINT, False, [(rect.right - 33, rect.centery),
                              (rect.right - 29, rect.centery + 4), (rect.right - 23, rect.centery - 4)], 3)
        message, ink = "Send compares the saved code.", FOAM
        if self.action == "send":
            if self.last_send.result == "mismatch":
                message, ink = "Code mismatch. Saved bits kept.", RED
            elif self.last_send.result == "already":
                message, ink = f"{NAMES[self.ferry]} already sent.", MINT
            else:
                message, ink = f"{NAMES[self.ferry]} sent!", MINT
        c.box((859, 377, 309, 104), DEEP, ink if self.action == "send" else EDGE)
        center(c, f"Saved {self.saved:03b}   ·   Target {TARGETS[self.ferry]:03b}", (1013, 402), 22, WHITE)
        center(c, message, (1013, 430), 19, ink)
        self.draw_dispatch(c, motion)
        c.button(SEND, "Send saved code  [P]", bind(self.send))

    def draw_dispatch(self, c, motion):
        """The selected ferry either sails or waits at a visible stop marker."""
        lane = pg.Rect(875, 446, 277, 26)
        c.box(lane, "#274a60")
        for x in range(lane.x + 6, lane.right - 12, 19):
            c.box((x, lane.bottom - 6, 11, 2), "#4b8190")
        left, right, water = lane.x + 24, lane.right - 43, lane.y + 19
        sent = self.ferry in self.sent
        failed = self.action == "send" and self.last_send.result == "mismatch"
        if sent:
            fraction = 1.0
            if self.action == "send" and self.last_send.result == "sent" and motion is not None:
                fraction = min(1, motion / .65)
            boat = left + round((right - left) * fraction)
            for i in range(1, 4):
                x = boat - 17 - (7 + round(8 * fraction)) * i
                if x >= lane.left + 3:
                    c.box((x, water + i % 2, 8, 2), WAKE)
        elif failed and motion is not None and motion < .18:
            boat = left + (3 if int(motion * 24) % 2 else -3)
        else:
            boat = left
        hull = ("#ffb76c", "#e9a9c5")[self.ferry]
        pg.draw.polygon(c.screen, INK_BLUE, [(boat - 18, water - 9), (boat + 18, water - 9),
                                            (boat + 12, water + 2), (boat - 12, water + 2)])
        pg.draw.polygon(c.screen, hull, [(boat - 16, water - 7), (boat + 16, water - 7),
                                       (boat + 11, water), (boat - 10, water)])
        c.box((boat - 7, water - 17, 12, 10), hull)
        c.box((boat - 5, water - 15, 7, 4), DEEP)
        mark = lane.right - 15
        if sent:
            pg.draw.lines(c.screen, MINT, False, [(mark - 5, water - 9), (mark - 1, water - 5),
                                                 (mark + 6, water - 13)], 3)
        elif failed:
            for dy in (-5, 5):
                pg.draw.line(c.screen, RED, (mark - 5, water - 9 + dy), (mark + 5, water - 9 - dy), 3)
        else:
            c.box((mark - 1, water - 15, 3, 13), FOAM)


def bits(word):
    return (word >> 2, word >> 1 & 1, word & 1)


@cache
def harbor():
    """Paint a small, layered waterfront for sharp 3× scaling."""
    s = pg.Surface((246, 96))
    for y, h, color in ((0, 9, "#314667"), (9, 9, "#385775"), (18, 7, "#496981"),
                        (25, 5, "#6e7f89"), (30, 51, "#285468"), (81, 15, INK_BLUE)):
        s.fill(color, (0, y, 246, h))
    pg.draw.circle(s, "#e8b78a", (212, 18), 13)
    pg.draw.circle(s, "#ffe7ad", (212, 18), 10)
    for x, y, w in ((7, 26, 28), (36, 19, 15), (54, 23, 31), (161, 25, 23), (192, 27, 40)):
        s.fill("#40597a", (x, y, w, 31 - y))
        s.fill("#7d829b", (x + 2, y - 1, w - 4, 2))
    for i in range(88):
        x, y = i * 29 % 245, 33 + i * 13 % 46
        s.fill("#438694" if i % 3 else WAKE, (x, y, 4 + i % 6, 1))
    s.fill(INK_BLUE, (2, 60, 207, 8))
    s.fill(WOOD, (3, 61, 206, 5))
    s.fill(BRASS, (3, 61, 205, 1))
    for x in range(9, 206, 8):
        s.fill("#714838", (x, 63, 1, 3))
    for x in (53, 107, 161, 214):
        pg.draw.line(s, GLASS, (x - 5, 49), (x + 5, 49), 2)
        pg.draw.polygon(s, GLASS, [(x + 4, 45), (x + 9, 49), (x + 4, 53)])
    pg.draw.polygon(s, INK_BLUE, [(215, 59), (244, 59), (239, 70), (220, 70)])
    pg.draw.polygon(s, "#be6565", [(216, 60), (243, 60), (239, 65), (220, 65)])
    s.fill(BRASS, (217, 60, 26, 2))
    return s


def deck(s, x):
    s.fill(INK_BLUE, (x - 16, 38, 32, 28))
    s.fill("#547b88", (x - 14, 39, 28, 20))
    s.fill("#315e76", (x - 12, 41, 24, 17))
    for dx in (-16, 13):
        s.fill(WOOD, (x + dx, 38, 3, 30))
        s.fill(BRASS, (x + dx, 38, 3, 2))
    s.fill("#d98d56", (x - 14, 58, 28, 5))
    s.fill(BRASS, (x - 13, 58, 26, 1))


def parcel(s, x, y, bit):
    side, cover = ("#426b91", "#7daacb") if bit == 0 else ("#c97946", "#ebad61")
    s.fill(INK_BLUE, (x - 11, y - 8, 22, 17))
    s.fill(side, (x - 10, y - 6, 20, 14))
    s.fill(cover, (x - 9, y - 7, 18, 4))
    s.fill(INK_BLUE, (x - 5, y - 4, 10, 10))
    ink = BIT_INK[bit]
    if bit == 0:
        pg.draw.rect(s, ink, (x - 3, y - 3, 7, 8), 2)
    else:
        s.fill(ink, (x, y - 3, 2, 8))
        s.fill(ink, (x - 2, y - 2, 2, 2))
        s.fill(ink, (x - 2, y + 3, 6, 2))
