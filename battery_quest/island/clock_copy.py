"""Try a different input from the same starting bit as a recorded rising edge."""

from functools import partial
from math import pi, sin

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.common.menu_motion import Panel, ease
from battery_quest.island.clock_art import control, dialogue, rule
from battery_quest.island.fpga_logic import sample_bit
from battery_quest.island.gate_display import TRACE, moving_bit
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_levels import diode
from battery_quest.island.island_parts import pixel_part
from battery_quest.island.island_pulse import clock_wave

OPEN = pg.Rect(335, 41, 245, 58)
BACK = pg.Rect(925, 41, 296, 58)
TICK = pg.Rect(938, 506, 282, 72)
COPY = pg.Rect(56, 317, 1166, 162)


def switches(kind, y):
    if kind == "JK":
        return (pg.Rect(420, y - 65, 201, 58), pg.Rect(420, y + 7, 201, 58))
    return (pg.Rect(420, y - 30, 201, 60),)


def choices(kind):
    """Space out both single-input and paired settings within the same area."""
    count = 1 << len(kind)
    return tuple(pg.Rect(187 + (i * 2 + 1) * (320 // count), 500, 144, 84) for i in range(count))


class Trial:
    """One repeatable Tick. Each trial reads the recording's old Q, never the last trial."""

    def __init__(self, kind, sample, now):
        self.kind = kind
        self.sample = sample
        self.inputs = sample.edge.inputs
        self.result = None
        self.seen = {self.inputs: sample.edge.after}
        self.opened = self.started = now
        self.revealed = False

    def reveal(self):
        self.revealed = True

    def flip(self, game, i):
        self.choose(game, self.inputs ^ (1 << (len(self.kind) - 1 - i)))

    def choose(self, game, inputs):
        if self.inputs == inputs:
            return
        self.inputs = inputs
        self.result = None
        self.started = game.time
        self.revealed = False

    def tick(self, game):
        self.result = sample_bit(self.kind, self.inputs, self.sample.edge.before)
        self.seen[self.inputs] = self.result
        self.started = game.time
        self.revealed = False

    def key(self, game, code, close):
        if code == pg.K_SPACE:
            self.reveal()
        elif code in (pg.K_ESCAPE, pg.K_c):
            game.c.press(BACK.center)
            close()
        elif code == pg.K_t:
            game.c.press(TICK.center)
            self.tick(game)
        else:
            for i, rect in enumerate(switches(self.kind, COPY.centery)):
                if code in (pg.K_1 + i, (pg.K_KP1, pg.K_KP2)[i]):
                    game.c.press(rect.center)
                    self.flip(game, i)

    def message(self):
        edge = self.sample.edge
        if self.result is None:
            if self.inputs == edge.inputs:
                action = "J or K" if self.kind == "JK" else self.kind
                return "think", (f"Change {action} in the copy. Then press Tick copy.",
                                 f"Each try starts at Q = {edge.before}. The recording stays put.")
            return "think", (f"Start at Q = {edge.before} again. Will the light change?",
                             "Press Tick copy to test your idea.")
        _, reason = rule(self.kind, self.inputs)
        if len(self.seen) == 1 << len(self.kind):
            if self.kind != "JK":
                return "warm", (reason, "Same start. You found both ON and OFF!")
            clue = "Q copied J." if edge.before == 0 else "Q became the opposite of K."
            return "warm", (reason, f"All four! From Q = {edge.before}, {clue}")
        if self.inputs == edge.inputs:
            return "think", (reason, "Same setting. Try a card with a question mark.")
        if self.result == edge.after:
            return "warm", (reason, "Same light, different switches! Try another pair.")
        if list(self.seen.values()).count(edge.after) > 1:
            return "think", (reason, "Different light! What will the last pair do?")
        return "think", (reason, "Different light! Can another pair match the first?")

    def draw(self, game, close):
        c, edge = game.c, self.sample.edge
        age = None if c.reduced_motion else game.time - self.started
        tick_age = age if self.result is not None else None
        c.text("What if?", 59, 55, 30, SUN, True)
        center(c, f"{self.kind} flip-flop    /    Tick {self.sample.number}", (617, 68), 31)
        control(c, BACK, "Back to replay", close, "Esc", FOAM, 27)
        for x, label in ((318, "Start Q"), (520, "Inputs"), (813, "On Tick"), (1096, "Saved Q")):
            center(c, label, (x, 128), 27, FOAM)

        self.row(game, 232, edge.inputs, edge.after, False, None)
        self.row(game, COPY.centery, self.inputs, self.result, True, tick_age)
        if not c.reduced_motion and game.time - self.opened < .18:
            Panel("clock copy", COPY, GOLD, self.opened).corners(c, 1 - ease(game.time - self.opened, .18))
        self.notebook(game)
        control(c, TICK, "Tick copy", partial(self.tick, game), "T", MINT, 32)
        mood, lines = self.message()
        lift = 0
        if mood == "warm" and tick_age is not None and 0 <= tick_age < .6:
            lift = round(12 * sin(pi * tick_age / .6))
        dialogue(game, lines, mood, None if self.revealed else age, self.reveal, lift)

    def row(self, game, y, inputs, result, editable, age):
        c = game.c
        tint = GOLD if editable else FOAM
        c.box((56, y - 81, 1166, 162), SEA if editable else INK, tint if editable else EDGE)
        c.box((56, y - 81, 7, 162), tint)
        center(c, "Your copy" if editable else "Recorded", (156, y), 29, tint)
        lamp(c, 318, y, self.sample.edge.before)
        for i, rect in enumerate(switches(self.kind, y)):
            bit = inputs >> (len(self.kind) - i - 1) & 1
            label = f"{self.kind[i]} = {bit}"
            pg.draw.line(c.screen, TRACE[bit], rect.midright, (714, rect.centery), 5)
            if editable:
                control(c, rect, label, partial(self.flip, game, i), str(i + 1), GOLD if bit else TILE, 31)
            else:
                c.box(rect, DEEP, EDGE)
                center(c, label, rect.center, 31, TRACE[bit])
        # Only a tested setting reveals its rule and output. No preview of the next answer.
        name = "?" if result is None else rule(self.kind, inputs)[0]
        c.box((714, y - 58, 198, 116), DEEP, MINT if result is not None else EDGE)
        center(c, name, (813, y - 23), 32, MINT if result is not None else FOAM)
        clock_wave(c.screen, (753, y + 11, 120, 28), age)
        path = ((912, y), (1025, y))
        if result is None:
            for x in range(913, 1020, 17):
                c.box((x, y - 2, 9, 5), EDGE)
        else:
            pg.draw.lines(c.screen, TRACE[result], False, path, 5)
            if age is not None and .17 <= age < .59:
                moving_bit(c.screen, path, result, (age - .17) / .42, size=8)
        lamp(c, 1096, y, result)

    def notebook(self, game):
        """Build the table from observed results only, including the recorded setting."""
        c = game.c
        buttons = choices(self.kind)
        center(c, "Tested", (153, 525), 28, MINT)
        center(c, f"{len(self.seen)} of {len(buttons)}", (153, 562), 27)
        for row, rect in enumerate(buttons):
            current = row == self.inputs
            c.game_button(rect, "", partial(self.choose, game, row), GOLD if current else TILE)
            pressed = not c.reduced_motion and c.press_point and rect.collidepoint(c.press_point)
            y = rect.centery - 2 + board_buttons.face_depth(c.press_age if pressed else None)
            label = f"J{row >> 1}  K{row & 1}" if self.kind == "JK" else f"{self.kind} = {row}"
            center(c, label, (rect.centerx, y - 17), 26, INK if current else WHITE)
            result = self.seen.get(row)
            color = INK if current else MINT if row in self.seen else FOAM
            center(c, f"Q = {result if result is not None else '?'}", (rect.centerx, y + 17), 26, color)


def lamp(c, x, y, bit):
    c.box((x - 78, y - 59, 156, 118), DEEP, EDGE)
    if bit is None:
        center(c, "?", (x, y), 43, FOAM, True)
        return
    light = pixel_part(diode, (bit,), 3)
    c.screen.blit(light, light.get_rect(center=(x, y - 19)))
    center(c, "1   ON" if bit else "0   OFF", (x, y + 32), 27, SUN if bit else WHITE)
