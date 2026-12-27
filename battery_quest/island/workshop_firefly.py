"""Watch a JK flip-flop drive one light and collect its eight possible transitions."""

from functools import partial
from typing import NamedTuple

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island import deck_guide, firefly_art, guide_buttons
from battery_quest.island.fpga_logic import jk_sample
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_pulse import clock_wave

J = pg.Rect(96, 484, 128, 69)
K = pg.Rect(236, 484, 128, 69)
TICK = pg.Rect(376, 484, 192, 69)
LIGHT = ("off", "on")
# Name a rule only after both results have been observed, in either order.
RULE = {(0, 0): "Always off", (1, 1): "Always on", (0, 1): "Keep", (1, 0): "Flip"}
FLAG = "#ffacf0"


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
        self.flag = None
        self.found = False

    @property
    def done(self):
        return len(self.seen) == 8

    def rule(self, row):
        return RULE.get((self.seen.get((row, 0)), self.seen.get((row, 1))))

    def change(self, mask):
        self.inputs ^= mask
        self.edited = mask
        self.found = False

    def mark(self, key):
        """One optional goal. Marking a test changes neither switch nor light."""
        if key not in self.seen:
            self.flag = None if self.flag == key else key
            self.found = False

    def tick(self):
        key = self.inputs, self.q
        self.q = jk_sample(*key)
        self.last = Sample(*key, self.q, key not in self.seen)
        self.seen[key] = self.q
        self.edited = None
        self.found = key == self.flag
        if self.found:
            self.flag = None

    def controls(self):
        yield J, pg.K_j, partial(self.change, 2)
        yield K, pg.K_k, partial(self.change, 1)
        yield TICK, pg.K_t, self.tick

    def crossing_clue(self):
        state, other = LIGHT[self.q], LIGHT[1 - self.q]
        if any(self.seen.get((row, self.q)) == 1 - self.q for row in range(4)):
            return f"Look under Start {state}. Can a result you found turn the light {other}?"
        return f"Try a ? under Start {state}. Can you get the light to turn {other}?"

    def flag_clues(self):
        row, start = self.flag
        if start != self.q:
            return (
                f"Your flag is in Start {LIGHT[start]}. The light is {LIGHT[self.q]}. Can you change it?",
                self.crossing_clue(),
                "A repeat can help. The light after Tick sets your next start.",
            )
        if self.inputs != row:
            return (
                "The light is ready. Can you move the gold frame to your flag?",
                "Check the two switches against the flagged row. Read J first.",
                "Changing J or K moves between rows. The light waits for Tick.",
            )
        return (
            "Your flag is in the gold box! Guess what will happen, then Tick.",
            f"The light starts {LIGHT[start]}. Tick fills that exact box.",
            "The other box on this row is for the opposite starting light.",
        )

    def advice(self):
        state = LIGHT[self.q]
        if self.done:
            if self.edited is not None:
                return "think", (
                    f"New switches, same light. It stays {state} until Tick.",
                    "What will this rule do with the light as it is now?",
                    "Open Field book to replay any test. Your badge is safe.",
                )
            if not self.last.fresh:
                return "lantern", (
                    f"{self.rule(self.inputs)}. The light went from {LIGHT[self.last.before]} to {state}."
                    if self.last.before != self.q else f"{self.rule(self.inputs)}. The light stayed {state}.",
                    "Try two Ticks on the same row. Does it change each time?",
                    "Your badge is safe. Can you make a blinking light?",
                )
            return "cheer", (
                "All eight tests! You found four ways to control one light.",
                "Open Field book. How do Keep and Flip treat each start?",
                "Can you make the firefly blink with just Tick?",
            )
        if self.flag is not None:
            return "flag", self.flag_clues()
        open_column = any((row, self.q) not in self.seen for row in range(4))
        if (self.inputs, self.q) not in self.seen:
            clue = f"The light starts {state}. Guess what it will do, then Tick."
        elif open_column:
            clue = f"Can you move the gold frame to a ? under Start {state}?"
        else:
            clue = f"Start {state} is full! Which result turns the light {LIGHT[1 - self.q]}?"
        book = "Open Field book. You can flag a test to try next."
        if self.edited is not None:
            return "think", (
                f"The switches moved. The light stays {state} until Tick." if open_column else clue,
                clue if open_column else self.crossing_clue(),
                "Read J first, then K. The two switches pick a row.",
            )
        if self.last is None:
            return "hello", (
                "Q is the firefly's light. Tick fills the gold box with the result.",
                "J and K pick a row. The light picks the starting column.",
                book,
            )
        s = self.last
        result = f"It stayed {state}." if s.before == s.after else f"The light turned {state}."
        if not s.fresh:
            if s.before != s.after and open_column:
                return "lantern", (
                    f"{result} That repeat lets you try more tests starting {state}!",
                    clue,
                    "A repeat can move you to a new column without filling a box.",
                )
            return "oops", (
                f"{result} We tried this start. What else can we test?" if open_column
                else f"{result} Start {state} is full. A repeat can help us cross.",
                clue,
                book if open_column else "A known test can help you switch columns. Try a repeat.",
            )
        rule = self.rule(s.inputs)
        if self.found or rule:
            discovery = f"You found {rule}!" if rule else "One more box filled."
            news = f"Flag reached! {discovery}" if self.found else f"{result} {discovery}"
            if not open_column:
                news = ("Flag reached! " if self.found else f"{discovery} ") + clue
            return "cheer", (
                news,
                clue if open_column else self.crossing_clue(),
                "Open Field book to compare both starts on this row." if rule else book,
            )
        if not open_column:
            return "think", (clue, self.crossing_clue(), book)
        action = ("Try changing J or K." if s.before == s.after
                  else "Same row, new start! Try another Tick.")
        return "think", (f"{result} {action}", clue, book)

    @staticmethod
    def row_y(row):
        return 291 + row * 76

    def show_flag(self, c, clue, age):
        row, start = self.flag
        y = self.row_y(row)
        if clue == 1 and start != self.q:
            y = 244
        deck_guide.hover(c, y, age, x=1215, point="left", scale=.76, mood="think")
        c.box((79, 614, 126, 101), SEA, EDGE)
        flag(c, 104, 642)
        center(c, f"{row:02b}", (159, 643), 23, FLAG, True)
        center(c, f"Start {LIGHT[start]}", (142, 687), 23, WHITE)

    def draw(self, c, age, bind=lambda action: action):
        if c.reduced_motion:
            age = None
        tick_age = age if self.last and self.edited is None else None
        c.box((75, 166, 1130, 412), DEEP, EDGE)
        c.box((93, 182, 478, 285), SEA, EDGE)
        firefly_art.grove(c, 96, 185, self.q, tick_age, celebrate=self.done)
        center(c, "JK flip-flop", (191, 434), 27, FOAM)
        bulb(c, 314, 434, self.q)
        center(c, f"Q = {self.q}", (404, 434), 29, WHITE)
        center(c, LIGHT[self.q].upper(), (510, 434), 23, SUN if self.q else WHITE, True)
        for rect, key, action in self.controls():
            if rect == TICK:
                c.game_button(rect, "", bind(action), MINT, INK)
                face = c.button_face(rect)
                c.box((face.x + 11, face.y + 14, 60, 38), DEEP)
                clock_wave(c.screen, (face.x + 16, face.y + 22, 49, 20), tick_age)
                center(c, "Tick", (face.x + 111, face.centery - 2), 29, INK)
                cap = guide_buttons.keycap("T")
                c.screen.blit(cap, cap.get_rect(center=(face.x + 164, face.centery - 2)))
            else:
                mask = 2 if key == pg.K_j else 1
                switch(c, rect, bind(action), mask, int(bool(mask & self.inputs)),
                       age if self.edited == mask else None)
        self.notes(c, tick_age)

    def notes(self, c, age):
        c.box((591, 182, 597, 376), SEA, EDGE)
        check(c, 634, 198)
        center(c, "Last test", (698, 209), 25, WHITE)
        pointer(c, pg.Rect(771, 197, 28, 24), 3)
        center(c, "Next", (845, 209), 25, SUN)
        for i in range(8):
            c.box((894 + 22 * i, 202, 16, 18), MINT if i < len(self.seen) else DEEP, EDGE)
        center(c, f"{len(self.seen)} / 8", (1124, 210), 27, WHITE)
        for x, title in ((633, "J"), (688, "K"), (800, "Start off"), (946, "Start on"), (1104, "Rule")):
            active = x == (946 if self.q else 800)
            center(c, title, (x, 248), 25, SUN if active else FOAM)
        for row in range(4):
            y = self.row_y(row)
            for index, bit in enumerate(divmod(row, 2)):
                x = 633 + index * 55
                color = SUN if self.inputs == row else FOAM
                c.box((x - 23, y - 24, 46, 49), color if bit else DEEP, color)
                center(c, bit, (x, y), 23, INK if bit else color, True)
            for before, x in enumerate((800, 946)):
                match = self.last and (row, before) == self.last[:2]
                active = (row, before) == (self.inputs, self.q)
                cell(c, x, y, self.seen.get((row, before)), active, match, age)
                if self.flag == (row, before):
                    flag(c, x + 33, y)
            rule = self.rule(row)
            center(c, rule or "—", (1103, y), 25, MINT if rule else EDGE)


def flag(c, x, y):
    c.box((x - 6, y - 16, 4, 35), WHITE)
    pg.draw.polygon(c.screen, FLAG, [(x - 2, y - 16), (x + 19, y - 7), (x - 2, y + 3)])


def switch(c, rect, action, mask, bit, age):
    """Slide the lever without delaying the actual input change."""
    c.game_button(rect, "", action, TILE)
    x, y = c.button_face(rect).move(0, -2).center
    center(c, "J" if mask == 2 else "K", (x - 40, y), 24, WHITE, True)
    c.box((x - 20, y - 24, 74, 48), DEEP, EDGE)
    pos = bit
    if age is not None and 0 <= age < .14:
        pos = bit + (1 - 2 * bit) * (1 - age / .14) ** 2
    thumb = x + 3 + round(28 * pos)
    c.box((thumb - 20, y - 20, 40, 40), GOLD if bit else FOAM)
    center(c, bit, (thumb, y), 22, INK, True)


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


def check(c, right, top):
    c.box((right - 21, top - 3, 23, 21), MINT)
    pg.draw.lines(c.screen, INK, False, [(right - 17, top + 6), (right - 12, top + 11),
                                         (right - 4, top + 2)], 3)


def cell(c, x, y, result, active, last, age):
    box = pg.Rect(x - 68, y - 30, 136, 60)
    c.box(box, DEEP if result is None else "#154751", EDGE)
    if result is None:
        center(c, "?", (x, y), 25, SUN if active else FOAM, True)
    else:
        bulb(c, x - 29, y, result)
        center(c, LIGHT[result].title(), (x + 23, y), 26, WHITE)
    if last and age is not None and 0 <= age < .42:
        grow = round(10 * age / .42)
        pg.draw.rect(c.screen, MINT, box.inflate(grow, grow), 3)
    if active:
        pointer(c, box, 4)
    if last:
        check(c, box.right, box.top)
