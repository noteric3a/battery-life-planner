"""Read back actual rising edges in Clock Lab without running the chip again."""

from functools import partial
from typing import NamedTuple

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.island import clock_copy
from battery_quest.island.clock_art import control, dialogue, rule
from battery_quest.island.clock_prediction import Edge
from battery_quest.island.gate_display import HIGH, LOW, moving_bit
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_levels import diode
from battery_quest.island.island_parts import pixel_part

OPEN = pg.Rect(909, 495, 295, 88)
HISTORY_CELLS = tuple(pg.Rect(925 + 55 * i, 535, 42, 38) for i in range(5))
HISTORY_TARGETS = tuple(cell.inflate(12, 10) for cell in HISTORY_CELLS)
BACK = pg.Rect(1009, 41, 213, 58)
PREV = pg.Rect(597, 41, 188, 58)
NEXT = pg.Rect(801, 41, 192, 58)
COLUMNS = tuple(pg.Rect(239 + 196 * i, 123, 196, 338) for i in range(5))


class Sample(NamedTuple):
    number: int
    edge: Edge
    target: int | None

    @property
    def hit(self):
        return self.target == self.edge.after


def lesson(sample):
    edge = sample.edge
    if edge.guess is not None:
        right = edge.guess == edge.after
        if sample.target is not None:
            outcome = "Goal hit!" if sample.hit else "Goal missed."
            if right:
                return "warm", f"You predicted Q correctly. {outcome}"
            return "alert", f"Your guess was {edge.guess}. Q became {edge.after}. {outcome}"
        if not right:
            return "alert", f"Your guess was {edge.guess}. The clock saved {edge.after}."
    if sample.target is None:
        return "think", "The pattern is complete. Compare two ticks."
    if sample.hit:
        if edge.before == edge.after:
            return "warm", "A match! See how Q stayed flat at the arrow?"
        return "warm", "A match! See Q change at the up arrow?"
    return "alert", "Compare the saved light with the goal."


class Replay:
    """Show switch snapshots only at the edge. Q holds between edges."""

    def __init__(self, chip, now, *, index=None):
        self.kind = chip.kind
        self.samples = tuple(chip.samples)
        self.trial = None
        self.switching = False
        self.painted = None
        self.select(now, len(self.samples) - 1 if index is None else index)

    def select(self, now, index):
        self.index = index
        self.started = now
        self.revealed = False

    def reveal(self):
        self.revealed = True

    def toggle_copy(self, game):
        if self.switching or self.painted != self.index:
            return
        if self.trial:
            self.trial = None
            self.select(game.time, self.index)
        else:
            self.trial = clock_copy.Trial(self.kind, self.samples[self.index], game.time)
        game.c.targets.clear()
        self.switching = True

    def key(self, game, key, close):
        if self.switching:
            return
        if self.trial:
            self.trial.key(game, key, partial(self.toggle_copy, game))
        elif key == pg.K_c:
            game.c.press(clock_copy.OPEN.center)
            self.toggle_copy(game)
        elif key in (pg.K_ESCAPE, pg.K_w):
            game.c.press(BACK.center)
            close()
        elif key in (pg.K_LEFT, pg.K_RIGHT):
            index = self.index + (1 if key == pg.K_RIGHT else -1)
            if 0 <= index < len(self.samples):
                game.c.press((NEXT if key == pg.K_RIGHT else PREV).center)
                self.select(game.time, index)
        elif key == pg.K_SPACE:
            self.reveal()

    def draw(self, game, close):
        c = game.c
        self.switching = False
        self.painted = self.index
        toggle = partial(self.toggle_copy, game)
        if self.trial:
            self.trial.draw(game, toggle)
            return
        age = None if c.reduced_motion else game.time - self.started
        c.text(f"{self.kind} replay", 59, 57, 26, SUN, True)
        control(c, clock_copy.OPEN, "What if?", toggle, "C", GOLD, 28)
        for button, text, index in ((PREV, "< Earlier", self.index - 1), (NEXT, "Later >", self.index + 1)):
            action = partial(self.select, game.time, index) if 0 <= index < len(self.samples) else None
            control(c, button, text, action)
        control(c, BACK, "Back", close, "Esc")
        c.box((56, 123, 183, 338), SEA)
        center(c, "Left / Right", (147, 151), 23, FOAM)
        rows = (229,) if len(self.kind) == 1 else (198, 260)
        for name, y in zip(self.kind, rows, strict=True):
            center(c, f"Input {name}", (147, y), 26)
        center(c, "Clock", (147, 328), 26, MINT)
        center(c, "Saved Q", (147, 414), 26, SUN)
        for i, col in enumerate(COLUMNS[:len(self.samples)]):
            c.box(col, DEEP if i % 2 else INK, EDGE)
            self.column(c, i, rows, age)
            c.targets.append((col, partial(self.select, game.time, i)))
        if len(self.samples) <= 3:
            self.clock_key(c, COLUMNS[len(self.samples)].left, age)
        sample = self.samples[self.index]
        name, reason = rule(self.kind, sample.edge.inputs)
        self.summary(c, sample, name)
        mood, response = lesson(sample)
        dialogue(game, (reason, response), mood, None if self.revealed else age, self.reveal)

    @staticmethod
    def clock_key(c, left, age):
        """Use the empty part of a short recording to show how to read the arrows."""
        x = (left + COLUMNS[-1].right) // 2
        c.box((x - 182, 123, 364, 338), SEA, EDGE)
        center(c, "Read the clock", (x, 166), 28, SUN)
        for i, (title, label, color) in enumerate((("Rises", "Save Q", MINT), ("Falls", "Hold Q", FOAM))):
            y = 257 + i * 114
            low, high = y + 27, y - 27
            start, end = (high, low) if i else (low, high)
            path = ((x - 146, start), (x - 90, start), (x - 90, end), (x - 34, end))
            pg.draw.lines(c.screen, color, False, path, 5)
            if not i:
                pg.draw.polygon(c.screen, MINT, ((x - 103, end + 10), (x - 90, end - 9), (x - 77, end + 10)))
                if age is not None and 0 <= age < .3:
                    moving_bit(c.screen, path[1:3], 1, age / .3, size=7)
            center(c, title, (x + 73, y - 19), 26, color)
            center(c, label, (x + 73, y + 19), 28)

    def column(self, c, i, rows, age):
        col, sample = COLUMNS[i], self.samples[i]
        x, edge = col.centerx, sample.edge
        chosen = i == self.index
        if chosen:
            c.box(col, "#163f52", MINT)
            c.box((col.left, col.top, col.width, 5), MINT)
        elif col.collidepoint(c.pointer):
            pg.draw.rect(c.screen, FOAM, col, 3)
        center(c, f"Tick {sample.number}", (x, 151), 26, MINT if chosen else WHITE)
        for y in range(177, 430, 12):
            c.box((x - 1, y, 3, 6), FOAM if chosen else EDGE)
        for digit, y in zip(f"{edge.inputs:0{len(rows)}b}", rows, strict=True):
            c.box((x - 25, y - 23, 50, 46), GOLD if digit == "1" else SEA, FOAM)
            center(c, digit, (x, y), 27, INK if digit == "1" else WHITE, True)
        pulse = ((col.left, 349), (x, 349), (x, 307), (x + 55, 307), (x + 55, 349), (col.right, 349))
        pg.draw.lines(c.screen, FOAM, False, pulse, 4)
        pg.draw.line(c.screen, MINT, pulse[1], pulse[2], 6)
        pg.draw.polygon(c.screen, MINT, ((x - 12, 314), (x, 298), (x + 12, 314)))
        old, new = (433 - 42 * bit for bit in (edge.before, edge.after))
        path = ((x, old), (x, new), (col.right, new))
        pg.draw.line(c.screen, HIGH if edge.before else LOW, (col.left, old), (x, old), 5)
        pg.draw.lines(c.screen, HIGH if edge.after else LOW, False, path, 5)
        if chosen and age is not None and 0 <= age < .9:
            if age < .3:
                moving_bit(c.screen, pulse[1:3], 1, age / .3, size=7)
            else:
                moving_bit(c.screen, path, edge.after, (age - .3) / .6, size=7)
        center(c, edge.after, (x + 52, 412), 23, WHITE, True)

    @staticmethod
    def summary(c, sample, name):
        edge = sample.edge
        c.box((56, 482, 1165, 108), SEA, EDGE)
        center(c, f"Tick {sample.number}", (151, 514), 26, MINT)
        center(c, name, (151, 556), 28, WHITE)
        for x, label, bit in ((405, "Old Q", edge.before), (655, "Saved Q", edge.after),
                              (879, "Goal", sample.target), (1092, "Guess", edge.guess)):
            center(c, label, (x, 509), 24, FOAM)
            if bit is not None:
                lamp = pixel_part(diode, (bit,), 2)
                c.screen.blit(lamp, lamp.get_rect(center=(x - 22, 554)))
            center(c, "-" if bit is None else bit, (x if bit is None else x + 36, 554), 26, SUN, True)
        pg.draw.line(c.screen, MINT, (486, 552), (554, 552), 5)
        pg.draw.polygon(c.screen, MINT, ((566, 552), (548, 540), (548, 564)))
