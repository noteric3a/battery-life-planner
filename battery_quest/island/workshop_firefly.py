"""Watch a JK flip-flop drive one light and collect its eight possible transitions."""

from functools import partial
from typing import NamedTuple

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island import firefly_art
from battery_quest.island.fpga_logic import jk_sample
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_pulse import clock_wave

J = pg.Rect(96, 484, 128, 69)
K = pg.Rect(236, 484, 128, 69)
TICK = pg.Rect(376, 484, 192, 69)
LIGHT = ("off", "on")
# Name a rule only after both results have been observed, in either order.
RULE = {(0, 0): "Always off", (1, 1): "Always on", (0, 1): "Keep", (1, 0): "Flip"}


class Sample(NamedTuple):
    inputs: int
    before: int
    after: int
    fresh: bool


class Firefly:
    def __init__(self):
        self.inputs = self.q = 0
        self.seen = {}
        self.last = None
        self.edited = None

    @property
    def done(self):
        return len(self.seen) == 8

    def rule(self, row):
        return RULE.get((self.seen.get((row, 0)), self.seen.get((row, 1))))

    def change(self, mask):
        self.inputs ^= mask
        self.edited = mask

    def tick(self):
        key = self.inputs, self.q
        self.q = jk_sample(*key)
        self.last = Sample(*key, self.q, key not in self.seen)
        self.seen[key] = self.q
        self.edited = None

    def controls(self):
        yield J, pg.K_j, partial(self.change, 2)
        yield K, pg.K_k, partial(self.change, 1)
        yield TICK, pg.K_t, self.tick

    def advice(self):
        if self.done:
            return "cheer", (
                "All eight tests! You found four ways a JK flip-flop can control one light.",
                "Compare Keep and Flip. What happens if you press Tick twice on each row?",
                "Can you make the firefly blink with just Tick? You can keep playing here.",
            )
        state = LIGHT[self.q]
        if (self.inputs, self.q) not in self.seen:
            clue = f"The light starts {state}. Guess what it will do, then press Tick."
        elif any((i, self.q) not in self.seen for i in range(4)):
            clue = f"Look for a question mark under Start {state}. Can you move the gold frame there?"
        else:
            clue = f"Start {state} is full! Find a result in this column that turns the light {LIGHT[1 - self.q]}."
        if self.edited is not None:
            return "think", (
                f"The switches moved. The light stays {state} until Tick. Gold marks the next test.",
                clue,
                "Read J first, then K. Each switch picks a 0 or a 1. Together they pick the row.",
            )
        if self.last is None:
            return "hello", (
                "Q is the firefly's light. Press Tick to test the gold box. Will the light change?",
                "J and K are switches. Try changing one. Watch the gold frame move.",
                "Test each pair twice. Once with the light off, once with it on. You can go in any order.",
            )
        s = self.last
        result = f"It stayed {state}." if s.before == s.after else f"It went from {LIGHT[s.before]} to {state}."
        if not s.fresh:
            return "oops", (
                f"{result} We already tried that pair starting {LIGHT[s.before]}.",
                clue,
                "J and K move you between rows. A Tick that changes the light moves you between columns.",
            )
        rule = self.rule(s.inputs)
        if rule:
            return "cheer", (
                f"{result} Both boxes are filled. You found the {rule} rule!",
                clue,
                "Read across that row. Does this pair always give the same result?",
            )
        action = ("Try changing J or K, then press Tick again." if s.before == s.after
                  else f"Now it starts {state}. Keep J and K the same and try another Tick.")
        return "think", (
            f"{result} {action}",
            clue,
            "Other switches can help you change the light. You can always come back to this pair.",
        )

    @staticmethod
    def row_y(row):
        return 291 + row * 76

    def draw(self, c, age, bind=lambda action: action):
        if c.reduced_motion:
            age = None
        tick_age = age if self.last and self.edited is None else None
        c.box((75, 166, 1130, 412), DEEP, EDGE)
        c.box((93, 182, 478, 285), SEA, EDGE)
        firefly_art.grove(c, 96, 185, self.q, tick_age, celebrate=self.done)
        center(c, "JK flip-flop", (188, 433), 22, FOAM)
        bulb(c, 301, 432, self.q)
        center(c, f"Q = {self.q}", (399, 433), 18, SUN if self.q else WHITE, True)
        center(c, LIGHT[self.q].upper(), (512, 433), 18, SUN if self.q else WHITE, True)
        for rect, key, action in self.controls():
            if rect == TICK:
                c.game_button(rect, "", bind(action), MINT, INK)
                face = c.button_face(rect)
                c.box((face.x + 11, face.y + 14, 60, 38), DEEP)
                clock_wave(c.screen, (face.x + 16, face.y + 22, 49, 20), tick_age)
                center(c, "Tick [T]", (face.x + 128, face.centery - 2), 24, INK)
            else:
                mask = 2 if key == pg.K_j else 1
                switch(c, rect, bind(action), mask, int(bool(mask & self.inputs)),
                       age if self.edited == mask else None)
        self.notes(c, tick_age)

    def notes(self, c, age):
        c.box((591, 182, 597, 376), SEA, EDGE)
        center(c, "After Tick", (697, 211), 17, FOAM, True)
        pointer(c, pg.Rect(800, 201, 23, 20), 2)
        center(c, "Next", (852, 211), 19, SUN)
        for i in range(8):
            c.box((894 + 22 * i, 202, 16, 18), MINT if i < len(self.seen) else DEEP, EDGE)
        center(c, f"{len(self.seen)} / 8", (1124, 211), 23, WHITE)
        for x, title in ((667, "J     K"), (811, "Start off"), (960, "Start on"), (1108, "Rule")):
            center(c, title, (x, 246), 21, FOAM)
        for row in range(4):
            y = self.row_y(row)
            for index, bit in enumerate(divmod(row, 2)):
                x = 641 + index * 52
                color = SUN if self.inputs == row else FOAM
                c.box((x - 20, y - 22, 40, 44), color if bit else DEEP, color)
                center(c, bit, (x, y), 18, INK if bit else color, True)
            for before, x in enumerate((811, 960)):
                match = self.last and (row, before) == self.last[:2]
                active = (row, before) == (self.inputs, self.q)
                cell(c, x, y, self.seen.get((row, before)), active, match, age)
            rule = self.rule(row)
            center(c, rule or "—", (1108, y), 21, MINT if rule else EDGE)


def switch(c, rect, action, mask, bit, age):
    """Slide the lever without delaying the actual input change."""
    c.game_button(rect, "", action, TILE)
    x, y = c.button_face(rect).move(0, -2).center
    center(c, "J" if mask == 2 else "K", (x - 39, y), 20, WHITE, True)
    c.box((x - 17, y - 20, 70, 40), DEEP, EDGE)
    pos = bit
    if age is not None and 0 <= age < .14:
        pos = bit + (1 - 2 * bit) * (1 - age / .14) ** 2
    thumb = x + 3 + round(30 * pos)
    c.box((thumb - 16, y - 16, 32, 32), GOLD if bit else FOAM)
    center(c, bit, (thumb, y), 16, INK, True)


def bulb(c, x, y, bit):
    glass = GOLD if bit else "#597490"
    c.box((x - 14, y - 10, 28, 18), glass)
    c.box((x - 9, y - 15, 18, 27), glass)
    c.box((x - 8, y + 14, 16, 4), FOAM)
    if bit:
        c.box((x - 8, y - 8, 6, 6), WHITE)
        for dx, dy in ((-21, -3), (18, -3), (-2, -23)):
            c.box((x + dx, y + dy, 5, 5), SUN)
    else:
        c.box((x - 6, y - 3, 12, 4), DEEP)


def pointer(c, box, width):
    pg.draw.rect(c.screen, GOLD, box, width)
    x, y = box.midleft
    pg.draw.polygon(c.screen, GOLD, [(x + 1, y - 8), (x + 11, y), (x + 1, y + 8)])


def cell(c, x, y, result, active, last, age):
    box = pg.Rect(x - 68, y - 30, 136, 60)
    c.box(box, DEEP if result is None else "#154751", EDGE)
    if result is None:
        center(c, "?", (x, y), 21, SUN if active else FOAM, True)
    else:
        bulb(c, x - 29, y, result)
        center(c, LIGHT[result].title(), (x + 23, y), 23, WHITE)
    if last and age is not None and 0 <= age < .42:
        grow = round(10 * age / .42)
        pg.draw.rect(c.screen, MINT, box.inflate(grow, grow), 3)
    if active:
        pointer(c, box, 4)
    if last:
        right, top = box.right, box.top
        c.box((right - 21, top - 3, 23, 21), MINT)
        pg.draw.lines(c.screen, INK, False, [(right - 17, top + 6), (right - 12, top + 11),
                                             (right - 4, top + 2)], 3)
