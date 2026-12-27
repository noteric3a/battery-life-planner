"""Predict the word captured by two cross-connected flip-flops."""

from dataclasses import dataclass
from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, RED, TILE, WHITE
from battery_quest.island import deck_guide, guide_buttons
from battery_quest.island.clock_art import control
from battery_quest.island.deck_board import DARK, METAL, PCB, SILK, TRACK
from battery_quest.island.gate_display import TRACE, moving_bit
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_pulse import CLOCK_RISE, along, arc_lengths, clock_wave


PREDICTIONS = tuple(pg.Rect(320 + 154 * i, 482, 139, 66) for i in range(4))
TICK = pg.Rect(947, 482, 218, 66)
CHIPS = (pg.Rect(108, 189, 215, 206), pg.Rect(647, 189, 215, 206))
BOTH = pg.Rect(370, 189, 230, 45)
FEEDBACK = (
    ((323, 290), (385, 290), (585, 356), (647, 356)),
    ((647, 290), (585, 290), (385, 356), (323, 356)),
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
        self.focus = None

    @property
    def done(self):
        return self.correct_starts.issuperset(START_WORDS)

    def predict(self, word):
        self.prediction = word
        self.action = "predict"

    def follow(self, source):
        """Inspect the live connection without changing either chip or submitting a guess."""
        self.focus = source
        self.action = "trace"

    def tick(self):
        self.focus = None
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
        yield CHIPS[0], pg.K_a, partial(self.follow, 1)
        yield CHIPS[1], pg.K_b, partial(self.follow, 0)
        yield BOTH, pg.K_c, partial(self.follow, None)

    def advice(self):
        if self.focus is not None:
            q = self.focus
            bit = self.saved >> q & 1
            if self.action == "predict":
                return "trace", (
                    "Your guess is ready. Trace the other wire or press Tick to test the pair.",
                    "Read the left chip first. Then read the right chip.",
                    "Both chips copy their inputs at once. Neither goes first.",
                )
            return "trace", (
                f"Q{q} holds {bit}. Follow my wire. Which D pin does it reach?",
                "The wires cross like a bridge. Stay on the same wire all the way across.",
                "D is the input. Each chip copies its D into Q when the clock rises.",
            )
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
            return "think", ("Pick a pair before pressing Tick. Tap a chip to trace its wire.", follow, try_both)
        if self.last and self.last.matched:
            return "think", ("That start matched. Now try predicting from the other saved word.", follow, try_both)
        if self.last:
            return "oops", ("Let's replay that Tick [V]. Which wire carried the 1?", follow, try_both)
        return "hello", ("Tap a chip and I'll follow its wire. Which pair will the chips save on Tick?", follow, try_both)

    def draw(self, c, age, bind=lambda action: action):
        """Show one live word and a separately labeled replay of the last edge."""
        _base(c)
        replay = age if (not c.reduced_motion and self.action == "tick" and age is not None
                         and 0 <= age < REPLAY_END) else None
        actions = {tuple(rect): bind(action) for rect, _, action in self.controls()}
        trace_age = None if c.reduced_motion or self.action != "trace" else age
        _circuit(c, self.saved, self.last, replay, self.focus, trace_age, actions)
        self._receipt(c, replay)
        self._inputs(c, actions)

    def _receipt(self, c, replay):
        c.box((881, 181, 306, 281), DARK, TRACK)
        c.box((887, 187, 294, 40), SEA)
        center(c, "Last Tick", (1034, 207), 21, SUN, True)
        before, sampled = (self.last.old, self.last.sampled) if self.last else (None, None)
        rows = (("Before", before, FOAM), ("D read", sampled, GOLD), ("Q saved", self.saved, MINT))
        active = None if replay is None else 0 if replay < REACH else 1 if replay < EDGE_END else 2
        for i, (title, word, ink) in enumerate(rows):
            box = pg.Rect(893, 231 + i * 44, 282, 40)
            c.box(box, SEA, ink if i == active else EDGE)
            c.text(title, box.x + 11, box.y + 4, 25, ink)
            for shift, x in ((1, 1103), (0, 1146)):
                mark = "-" if word is None else str(word >> shift & 1)
                c.box((x - 18, box.centery - 17, 36, 34), DARK, ink if word is not None else EDGE)
                center(c, mark, (x, box.centery), 22, ink, True)
        if self.last:
            detail = "Matched" if self.last.matched else "Try again"
            ink = MINT if self.last.matched else RED
            c.text(f"Guess {self.last.guess:02b}", 898, 367, 22, WHITE)
            center(c, detail, (1106, 380), 22, ink)
        else:
            center(c, "Q holds the starting pair.", (1034, 381), 21, FOAM)
        c.box((893, 402, 282, 2), TRACK)
        c.text("Matched", 894, 416, 23, SILK)
        for i, word in enumerate(START_WORDS):
            box = pg.Rect(1015 + i * 83, 411, 77, 39)
            hit = word in self.correct_starts
            c.box(box, MINT if hit else SEA, MINT if hit else EDGE)
            center(c, f"{word:02b}", (box.x + 28, box.centery), 20, INK if hit else WHITE, True)
            x, y = box.right - 14, box.centery
            if hit:
                pg.draw.lines(c.screen, INK, False, ((x - 8, y), (x - 4, y + 5), (x + 5, y - 6)), 4)
            else:
                c.box((x - 6, y - 1, 12, 3), EDGE)

    def _inputs(self, c, actions):
        c.box((97, 472, 1086, 86), DARK, TRACK)
        center(c, "Next Q1 Q0", (208, 497), 18, SUN, True)
        waiting = self.action == "wait"
        center(c, "Pick a pair first!" if waiting else "Pick a pair", (208, 531), 22, GOLD if waiting else FOAM)
        for word, rect in enumerate(PREDICTIONS):
            chosen = word == self.prediction
            control(c, rect, f"{word:02b}", actions[tuple(rect)], str(word + 1), GOLD if chosen else TILE, size=33)
            if chosen or waiting:
                pg.draw.rect(c.screen, SUN, rect.inflate(6, 6), 2)
        ready = self.prediction is not None
        control(c, TICK, "Tick", actions[tuple(TICK)], "T", MINT if ready else TILE, size=30)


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


def _chip(c, rect, index, bit, edge, focus, action):
    """The entire package selects its outgoing wire, including the edge of its trace button."""
    selected = focus == index
    rim = (COPPER if index else AQUA) if selected else PURPLE
    if edge:
        rim = CLOCK_RISE
    c.game_button(rect, "", action, GOLD if selected else TILE)
    key = guide_buttons.keycap("A" if index else "B")
    title = c.button_face(rect).top + 24
    c.screen.blit(key, key.get_rect(center=(rect.right - 36, title)))
    center(c, f"Trace Q{index}", (rect.centerx - 22, title), 25, INK if selected else WHITE)
    case = pg.Rect(rect.x + 3, rect.y + 48, rect.w - 6, rect.h - 49)
    c.box(case, "#383355", rim)
    c.box(case.inflate(-9, -9), DARK, "#736ba9")
    for x in range(case.x + 18, case.right - 8, 29):
        c.box((x, case.bottom - 4, 14, 8), METAL, DARK)
    center(c, "D flip-flop", (case.centerx, 257), 22, SILK)
    side = rect.right if index else rect.left
    inside = side + (-38 if index else 38)
    for y, label, ink, source in ((290, f"Q{index}", COPPER if index else AQUA, index),
                                  (356, f"D{index}", AQUA if index else COPPER, 1 - index)):
        lit = focus == source
        port = pg.Rect(inside - 29, y - 18, 58, 36)
        c.box(port, ink if lit else DEEP, ink)
        center(c, label, port.center, 23, INK if lit else WHITE)
        c.box((side - 6, y - 7, 13, 14), ink, DARK)
    x = rect.centerx + (-30 if index else 30)
    c.box((x - 40, 279, 80, 68), DEEP, rim)
    center(c, bit, (x, 314), 37, TRACE[bit], True)
    center(c, "Saved", (x, 364), 22, SILK)
    x, y = rect.midbottom
    pg.draw.polygon(c.screen, CLOCK_RISE if edge else METAL, ((x - 9, y), (x, y - 11), (x + 9, y)))


def _wires(c, focus, age, replay, word):
    """Trace one live route without publishing a future D or changing either Q."""
    for source in ((0, 1) if focus == 1 else (1, 0)):
        path = FEEDBACK[1 - source]
        bright = focus is None or source == focus
        ink = (COPPER if source else AQUA) if bright else TRACK
        pg.draw.lines(c.screen, DARK, False, path, 18)
        pg.draw.lines(c.screen, ink, False, path, 9 if bright else 4)
        x, y = path[-1]
        sign = 1 if source else -1
        tip = x - 14 * sign
        pg.draw.polygon(c.screen, ink, ((tip, y), (tip - 18 * sign, y - 12), (tip - 18 * sign, y + 12)))
    if focus is not None:
        path = FEEDBACK[1 - focus]
        lengths = arc_lengths(path)
        phase = 1 if age is None else min(1, age / .98)
        x, y = along(path, lengths, 39 + (lengths[-1] - 87) * phase)[1]
        # Pip travels above the wires. A ring stays on the wire itself.
        pg.draw.circle(c.screen, DARK, (x, y), 13)
        pg.draw.circle(c.screen, SUN, (x, y), 10, 4)
        deck_guide.hover(c, 260, 0 if age is None else age, x=x, point="right" if focus else "left",
                         scale=.43, mood="compare")
    elif replay is not None and replay < REACH:
        # Stagger the tracers at the crossing. Both D pins still sample on the same edge.
        phase = replay / REACH
        for path, shift in zip(FEEDBACK, (1, 0), strict=True):
            progress = phase + (1 if shift else -1) * phase * (1 - phase) * .52
            moving_bit(c.screen, path, word >> shift & 1, progress, inset=9, stop=9, size=8)


def _circuit(c, saved, capture, replay, focus, trace_age, actions):
    sampling = replay is not None and REACH <= replay < EDGE_END
    word = capture.old if replay is not None and replay < EDGE_END else saved
    control(c, BOTH, "Both wires", actions[tuple(BOTH)], "C", MINT if focus is None else TILE, size=25)
    if replay is not None:
        label = "Before Tick" if replay < REACH else "Read both D pins" if sampling else "Both saved"
        center(c, label, (485, 260), 23, MINT if sampling else SILK)

    left, right = (rect.centerx for rect in CHIPS)
    clock = ((left, 395), (left, 425), (right, 425), (right, 395))
    ink = CLOCK_RISE if sampling else CLOCK_WIRE
    pg.draw.lines(c.screen, DARK, False, clock, 10)
    pg.draw.lines(c.screen, ink, False, clock, 5)
    _wires(c, focus, trace_age, replay, word)
    for rect, shift in zip(CHIPS, (1, 0), strict=True):
        _chip(c, rect, shift, word >> shift & 1, sampling, focus, actions[tuple(rect)])
    c.box((337, 397, 296, 56), "#143643", TRACK)
    elapsed = replay - REACH if replay is not None and replay >= REACH else None
    clock_wave(c.screen, (505, 412, 110, 26), elapsed)
    center(c, "Shared clock", (417, 425), 22, MINT if sampling else SILK)
