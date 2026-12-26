"""Predict the word captured by two cross-connected flip-flops."""

from dataclasses import dataclass
from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, RED, TILE, WHITE
from battery_quest.island.deck_board import DARK, METAL, PCB, SILK, TRACK
from battery_quest.island.gate_display import TRACE, moving_bit
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_pulse import CLOCK_RISE, clock_wave


PREDICTIONS = tuple(pg.Rect(337 + 137 * i, 490, 120, 52) for i in range(4))
TICK = pg.Rect(926, 490, 227, 52)
CHIPS = (pg.Rect(123, 232, 185, 153), pg.Rect(662, 232, 185, 153))
FEEDBACK = (
    ((308, 272), (381, 272), (589, 341), (662, 341)),
    ((662, 272), (589, 272), (381, 341), (308, 341)),
)
COPPER, AQUA, PURPLE = "#db9654", "#70c6d6", "#bbacf1"
CLOCK_WIRE = "#608d95"
START_WORDS = (0b01, 0b10)
REACH, EDGE_END, REPLAY_END = .38, .63, .92


@dataclass(frozen=True)
class Capture:
    """Keep the actual old word and sampled inputs of one completed Tick."""

    old: int
    sampled: int
    guess: int

    @property
    def matched(self):
        return self.guess == self.sampled


class Swap:
    """Both data pins sample the same earlier word before either output changes."""

    def __init__(self):
        self.saved = START_WORDS[0]
        self.prediction = None
        self.last = None
        self.correct_starts = set()
        self.action = None

    @property
    def done(self):
        return self.correct_starts.issuperset(START_WORDS)

    def predict(self, word):
        self.prediction = word
        self.action = "predict"

    def tick(self):
        if self.prediction is None:
            self.action = "wait"
            return
        old = self.saved
        # D1 receives old Q0 and D0 receives old Q1. Commit the pair once.
        sampled = (old & 1) << 1 | old >> 1
        self.last = Capture(old, sampled, self.prediction)
        self.saved = sampled
        if self.last.matched:
            self.correct_starts.add(old)
        self.prediction = None
        self.action = "tick"

    def controls(self):
        for word, rect in enumerate(PREDICTIONS):
            yield rect, pg.K_1 + word, partial(self.predict, word)
        yield TICK, pg.K_t, self.tick

    def advice(self):
        if self.done and self.action == "tick" and self.last.matched:
            return "cheer", (
                "Both starts matched! Each chip read the old bits at the same instant.",
                "With one shared clock, both chips read their D pins before either Q changes.",
                "Try another prediction, or head to the counter to put both bits to work.",
            )
        if self.prediction is not None:
            return "think", (
                "Prediction ready. Press Tick and compare your choice with what both chips saved.",
                "The crossed lines pass over each other. Each goes to its own D pin.",
                "Follow Q1 and Q0 to their destinations. Both D pins sample on the same edge.",
            )
        follow = "Q is the bit a chip remembers. D is the bit it will read. Trace one line from Q to D."
        try_both = "Read Q1 first, then Q0. Watch both chips read D together when the clock rises."
        if self.action == "wait":
            return "think", ("Choose a two-bit prediction before pressing Tick.", follow, try_both)
        if self.last and self.last.matched:
            return "think", ("That start matched. Now try predicting from the other saved word.", follow, try_both)
        if self.last:
            return "oops", ("Let's replay that Tick [V]. Which wire carried the 1?", follow, try_both)
        return "hello", ("Which two bits will the chips remember next? Follow the wires and pick a pair.", follow, try_both)

    def draw(self, c, age, bind=lambda action: action):
        """Show one live word and a separately labeled replay of the last edge."""
        _base(c)
        replay = age if (not c.reduced_motion and self.action == "tick" and age is not None
                         and 0 <= age < REPLAY_END) else None
        _circuit(c, self.saved, self.last, replay)
        self._receipt(c, replay)
        self._inputs(c, bind)

    def _receipt(self, c, replay):
        c.box((884, 188, 299, 271), DARK, TRACK)
        c.box((888, 192, 291, 36), SEA)
        c.text("SAMPLE LOG", 907, 202, 17, SUN, True)
        before, sampled = (self.last.old, self.last.sampled) if self.last else (None, None)
        rows = (("Before Tick", before, FOAM), ("Sampled D", sampled, GOLD), ("Saved Q", self.saved, MINT))
        active = None if replay is None else 0 if replay < REACH else 1 if replay < EDGE_END else 2
        for i, (title, word, ink) in enumerate(rows):
            box = pg.Rect(900, 236 + i * 40, 269, 35)
            c.box(box, SEA, ink if i == active else EDGE)
            c.text(title, box.x + 12, box.y + 6, 20, ink)
            _word(c, box.right - 44, box.centery, word, ink)
        if self.last:
            detail = "Matched" if self.last.matched else "Try again"
            ink = MINT if self.last.matched else RED
            c.text(f"Guess {self.last.guess:02b}", 906, 366, 19, WHITE)
            center(c, detail, (1110, 378), 19, ink)
        else:
            center(c, "Tick records both inputs.", (1036, 378), 19, FOAM)
        c.box((900, 401, 269, 1), TRACK)
        c.text("Matched starts", 906, 419, 16, SILK)
        for i, word in enumerate(START_WORDS):
            box = pg.Rect(1043 + i * 66, 413, 61, 31)
            hit = word in self.correct_starts
            c.box(box, MINT if hit else SEA, MINT if hit else EDGE)
            center(c, f"{word:02b}", (box.x + 23, box.centery), 16, INK if hit else WHITE, True)
            x, y = box.right - 10, box.centery
            if hit:
                pg.draw.lines(c.screen, INK, False, ((x - 6, y), (x - 3, y + 3), (x + 3, y - 4)), 2)
            else:
                c.box((x - 4, y, 8, 2), EDGE)

    def _inputs(self, c, bind):
        c.box((97, 473, 1086, 85), DARK, TRACK)
        c.text("PREDICT Q1 Q0", 117, 489, 15, SUN, True)
        message = "Choose a word first" if self.action == "wait" else "Choose, then Tick"
        c.text(message, 117, 520, 18, GOLD if self.action == "wait" else FOAM)
        for word, (rect, _, action) in enumerate(self.controls()):
            if rect == TICK:
                ready = self.prediction is not None
                c.button(rect, "Tick  [T]", bind(action), MINT if ready else TILE,
                         INK if ready else WHITE, muted=not ready)
            else:
                chosen = word == self.prediction
                c.button(rect, f"[{word + 1}]  {word:02b}", bind(action), GOLD if chosen else TILE,
                         INK if chosen else WHITE, active=chosen)


def _base(c):
    c.box((75, 166, 1130, 412), PCB, MINT)
    c.box((79, 170, 1122, 404), PCB, TRACK)
    for x in (87, 1192):
        for y in (180, 564):
            c.box((x - 8, y - 8, 17, 17), DARK)
            c.box((x - 5, y - 5, 11, 11), METAL)
            c.box((x - 4, y - 1, 9, 2), SEA)
    c.box((97, 188, 773, 271), "#0b363f", TRACK)
    for y in (218, 439):
        c.box((111, y, 108, 2), TRACK)
        c.box((751, y, 104, 2), TRACK)


def _word(c, x, y, word, ink):
    for i, shift in enumerate((1, 0)):
        box = pg.Rect(x - 28 + 29 * i, y - 13, 27, 27)
        mark = "-" if word is None else str(word >> shift & 1)
        c.box(box, DARK, ink if word is not None else EDGE)
        center(c, mark, box.center, 17, ink, True)


def _chip(c, rect, index, bit, edge):
    facing = 1 if index else -1
    inside = rect.right - 27 if facing > 0 else rect.left + 27
    screen_x = rect.centerx - 24 * facing
    for x in range(rect.x + 18, rect.right - 12, 25):
        for y in (rect.top - 6, rect.bottom - 2):
            c.box((x, y, 12, 8), METAL, DARK)
            c.box((x + 1, y + 1, 10, 2), WHITE)
    c.box(rect.move(0, 5), DARK)
    c.box(rect, "#253546", CLOCK_RISE if edge else "#6d6596")
    c.box(rect.inflate(-9, -9), DARK, "#414269")
    c.box((rect.x + 9, rect.y + 9, rect.w - 18, 25), "#3d3c61")
    center(c, f"Flip-flop {index}", (rect.centerx, rect.y + 22), 17, WHITE)
    for y, label, ink in ((272, f"Q{index}", COPPER if index else AQUA),
                           (341, f"D{index}", AQUA if index else COPPER)):
        c.box((inside - 20, y - 13, 40, 26), DEEP, ink)
        center(c, label, (inside, y), 16, WHITE)
        side = rect.right if facing > 0 else rect.left
        c.box((side - 5, y - 5, 10, 11), ink, DARK)
    readout = pg.Rect(screen_x - 36, rect.y + 50, 72, 61)
    c.box(readout, "#09212c", PURPLE)
    center(c, bit, (screen_x, readout.centery + 1), 30, TRACE[bit], True)
    center(c, "Stored bit", (screen_x, rect.bottom - 22), 16, SILK)
    x, y = rect.centerx, rect.bottom
    pg.draw.polygon(c.screen, CLOCK_RISE if edge else METAL, ((x - 8, y), (x, y - 10), (x + 8, y)))


def _circuit(c, saved, capture, replay):
    sampling = replay is not None and REACH <= replay < EDGE_END
    # Freeze the old Q values for the shared snapshot, then publish the pair.
    word = capture.old if replay is not None and replay < EDGE_END else saved
    if replay is not None:
        label = "Trace the old word" if replay < REACH else "One rising edge" if sampling else "Both saved together"
    else:
        label = "Crossed feedback"
    c.box((315, 206, 340, 31), DEEP, TRACK)
    center(c, label, (485, 222), 17, MINT if sampling else SILK, True)

    left, right = (rect.centerx for rect in CHIPS)
    clock = ((left, 385), (left, 415), (right, 415), (right, 385))
    ink = CLOCK_RISE if sampling else CLOCK_WIRE
    pg.draw.lines(c.screen, DARK, False, clock, 9)
    pg.draw.lines(c.screen, ink, False, clock, 4)
    pg.draw.rect(c.screen, ink, (481, 411, 9, 8))

    for path, ink in zip(FEEDBACK, (COPPER, AQUA), strict=True):
        # The upper wire has a dark outline where it passes over the other net.
        pg.draw.lines(c.screen, DARK, False, path, 14)
        pg.draw.lines(c.screen, ink, False, path, 6)
        sign = 1 if path[-1][0] > path[0][0] else -1
        x, y = path[-1]
        tip = x - 15 * sign
        pg.draw.polygon(c.screen, ink, ((tip, y), (tip - 13 * sign, y - 8), (tip - 13 * sign, y + 8)))
    if replay is not None and replay < REACH:
        for path, shift in zip(FEEDBACK, (1, 0), strict=True):
            moving_bit(c.screen, path, capture.old >> shift & 1, replay / REACH, inset=9, stop=9, size=7)

    for rect, shift in zip(CHIPS, (1, 0), strict=True):
        _chip(c, rect, shift, word >> shift & 1, sampling)
    c.box((396, 386, 178, 62), "#143643", TRACK)
    elapsed = replay - REACH if replay is not None and replay >= REACH else None
    clock_wave(c.screen, (417, 396, 137, 20), elapsed)
    center(c, "Shared clock", (485, 435), 17, MINT if sampling else SILK)
