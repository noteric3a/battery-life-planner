"""A separate, ideal rising-edge trainer. Nothing here writes to the campaign circuit."""

from dataclasses import dataclass, field
from functools import partial
from itertools import chain
from math import pi, sin

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island import clock_prediction, island_dancer, six_seven
from battery_quest.island.fpga_logic import jk_sample
from battery_quest.island.gate_display import HIGH, LOW, capture_phase, storage_cell
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, wrap
from battery_quest.island.island_levels import diode
from battery_quest.island.island_parts import pixel_part
from battery_quest.island.island_pulse import clock_wave

KINDS = ("D", "T", "JK")
TARGET = (1, 1, 0, 1)
OPEN = pg.Rect(805, 43, 195, 39)
FPGA = pg.Rect(767, 62, 196, 46)
BACK = pg.Rect(981, 62, 194, 46)
TICK = pg.Rect(135, 411, 214, 52)
RESTART = pg.Rect(984, 426, 167, 39)
TABS = tuple(pg.Rect(111 + i * 361, 135, 335, 54) for i in range(3))
RULES = {
    "D": ("Copy", ("Save 0", "Save 1")),
    "T": ("Toggle", ("Keep", "Flip")),
    "JK": ("Set or reset", ("Keep", "Save 0", "Save 1", "Flip")),
}


@dataclass
class Register:
    """A bit changes only at a Tick. A missed target still clocks the real result."""

    kind: str
    inputs: int = 0
    q: int = 0
    matched: int = 0
    history: list[tuple[int, int, bool]] = field(default_factory=list)
    guess: int | None = None
    edge: clock_prediction.Edge | None = None

    @property
    def sampled(self):
        if self.kind == "D":
            return self.inputs
        if self.kind == "T":
            return self.q ^ self.inputs
        return jk_sample(self.inputs, self.q)

    @property
    def done(self):
        return self.matched == len(TARGET)

    def tick(self):
        self.edge = clock_prediction.Edge(self.inputs, self.q, self.sampled, self.guess)
        self.guess = None
        self.q = self.edge.after
        hit = not self.done and self.q == TARGET[self.matched]
        self.matched += int(hit)
        self.history.append((self.inputs, self.q, hit))
        self.history = self.history[-5:]


class ClockLab:
    """Three short, independent light patterns with a common clock and controls."""

    def __init__(self):
        self.chips = [Register(kind) for kind in KINDS]
        self.index = 0
        self.painted_index = None
        self.last_tick = None
        self.predicting = False
        self.prediction_painted = False

    @property
    def chip(self):
        return self.chips[self.index]

    def select(self, game, index):
        index %= len(KINDS)
        if index != self.index:
            # The old chip's controls can still be under the pointer until draw.
            stale = [rect for rect, _, _ in self.chip_controls(game)]
            stale.extend(clock_prediction.GUESSES)
            game.c.targets[:] = [(rect, action) for rect, action in game.c.targets if rect not in stale]
            self.painted_index = None
        self.index = index
        self.last_tick = None
        self.prediction_painted = False

    def toggle(self, index):
        if index < len(self.chip.kind):
            self.chip.inputs ^= 1 << (len(self.chip.kind) - 1 - index)
            self.chip.guess = self.chip.edge = None
            self.last_tick = None

    def tick(self, game):
        self.chip.tick()
        self.last_tick = game.time

    def restart(self):
        self.chips[self.index] = Register(self.chip.kind)
        self.last_tick = None
        self.prediction_painted = False

    def toggle_prediction(self):
        self.predicting = not self.predicting
        self.prediction_painted = False
        if not self.predicting:
            for chip in self.chips:
                chip.guess = None

    def choose_guess(self, bit):
        if self.predicting and self.prediction_painted:
            self.chip.guess = bit

    def prediction_controls(self):
        yield clock_prediction.PREDICT, pg.K_p, self.toggle_prediction
        if self.predicting and self.prediction_painted:
            for bit, rect in enumerate(clock_prediction.GUESSES):
                yield rect, pg.K_3 + bit, partial(self.choose_guess, bit)

    def chip_controls(self, game):
        for i in range(len(self.chip.kind)):
            y = 304 if len(self.chip.kind) == 1 else 268 + i * 74
            yield pg.Rect(135, y, 214, 51), (pg.K_1, pg.K_2)[i], partial(self.toggle, i)
        yield TICK, pg.K_t, partial(self.tick, game)
        yield RESTART, pg.K_r, self.restart

    def controls(self, game, *, keyboard=False):
        for i, tab in enumerate(TABS):
            direction = (i - self.index) % len(TABS)
            yield tab, (None, pg.K_RIGHT, pg.K_LEFT)[direction], partial(self.select, game, i)
        if not keyboard or self.painted_index == self.index:
            yield from self.chip_controls(game)
        yield BACK, pg.K_ESCAPE, game.back

    def key(self, game, code):
        if code == pg.K_f:
            game.c.press(FPGA.center)
            game.open_deck()
            return
        code = {pg.K_KP1: pg.K_1, pg.K_KP2: pg.K_2, pg.K_KP3: pg.K_3, pg.K_KP4: pg.K_4}.get(code, code)
        for rect, key, action in chain(self.controls(game, keyboard=True), self.prediction_controls()):
            if code == key:
                game.c.press(rect.center)
                action()
                return

    def draw(self, game):
        c, chip = game.c, self.chip
        c.board_buttons = True
        c.box((75, 34, 1130, 716), DEEP, EDGE)
        c.text("Clock lab", 111, 70, 26, SUN, True)
        c.text("Left / Right", 370, 75, 19, FOAM)
        c.button(clock_prediction.PREDICT, "Predict [P]   ON" if self.predicting else "Predict next Q  [P]",
                 self.toggle_prediction, GOLD if self.predicting else TILE, INK if self.predicting else WHITE)
        c.game_button(FPGA, "FPGA practice [F]", game.open_deck, FOAM, INK, picture="play")
        age = None if c.reduced_motion or self.last_tick is None else game.time - self.last_tick
        c.box((111, 208, 1060, 278), SEA, EDGE)
        center(c, "Inputs", (242, 235), 21)
        center(c, "Memory", (580, 235), 21)
        center(c, "Status light", (870, 235), 21)
        center(c, "On each Tick", (1065, 235), 20)
        actions = list(self.controls(game))
        for i, (tab, _, action) in enumerate(actions[:3]):
            part = self.chips[i]
            name = f"{part.kind}   {RULES[part.kind][0]}"
            if part.done:
                name += "   *"
            c.button(tab, name, action, MINT if part is chip else TILE, INK if part is chip else WHITE)
        slide = round(c.menu.slide(c, "clock lab chip", TABS[self.index].centerx))
        c.box((slide - 58, 194, 116, 4), MINT)
        for i, (rect, _, action) in enumerate(actions[3:-3]):
            bit = chip.inputs >> (len(chip.kind) - i - 1) & 1
            label = f"[{i + 1}]   {chip.kind[i]}   {bit}"
            c.button(rect, label, action, GOLD if bit else TILE, INK if bit else WHITE,
                     picture="high" if bit else "low")
            pg.draw.line(c.screen, HIGH if bit else LOW, rect.midright, (426, rect.centery), 5)
        for (rect, _, action), name in zip(actions[-3:], ("Tick  [T]", "Reset  [R]", "Back  [Esc]"), strict=True):
            c.button(rect, name, action, MINT if rect == TICK else TILE, INK if rect == TICK else WHITE)
        c.box((426, 263, 308, 132), INK, FOAM)
        center(c, f"{chip.kind}  flip-flop", (580, 284), 18, FOAM)
        phase = capture_phase(age)
        if phase is not None:
            incoming, caption = chip.edge.after, f"Sampled  {chip.edge.after}"
        elif self.predicting:
            incoming, caption = None, "Next Q hidden"
        else:
            incoming, caption = chip.sampled, f"Next  {chip.sampled}"
        storage_cell(c.screen, (580, 333), (460, 333), (700, 333), (incoming, chip.q), phase, large=True)
        center(c, caption, (500, 367), 17, FOAM)
        center(c, f"Stored  {chip.q}", (672, 367), 17, FOAM)
        pg.draw.line(c.screen, HIGH if chip.q else LOW, (734, 333), (806, 333), 5)
        c.box((806, 266, 128, 129), DEEP, GOLD if chip.q else EDGE)
        lamp = pixel_part(diode, (chip.q,), 4)
        c.screen.blit(lamp, lamp.get_rect(center=(870, 333)))
        center(c, f"Q = {chip.q}   {'ON' if chip.q else 'OFF'}", (870, 407), 19, SUN if chip.q else WHITE)
        clock_wave(c.screen, (382, 424, 120, 27), age)
        center(c, "Clock rises", (610, 438), 20, MINT)
        highlighted = chip.inputs
        if self.predicting:
            highlighted = chip.edge.inputs if chip.edge is not None and chip.guess is None else None
        for i, text in enumerate(RULES[chip.kind][1]):
            y = 266 + 36 * i
            active = i == highlighted
            c.box((977, y, 177, 33), MINT if active else DEEP)
            value = f"{i:0{len(chip.kind)}b}"
            center(c, f"{value}     {text}", (1065, y + 16), 18, INK if active else WHITE)
        self.pattern(c, chip, age)
        self.coach(game, chip, age)
        self.painted_index = self.index
        self.prediction_painted = self.predicting

    def pattern(self, c, chip, age):
        c.box((111, 502, 1060, 85), INK, EDGE)
        c.text("Match the lights", 137, 523, 20, SUN)
        c.text(f"{chip.matched} of 4 matched", 137, 551, 17, FOAM)
        for i, bit in enumerate(TARGET):
            x = 410 + i * 126
            active = i == chip.matched
            box = pg.Rect(x - 53, 516, 106, 57)
            c.box(box, SEA, MINT if i < chip.matched else GOLD if active else EDGE)
            if active:
                pg.draw.polygon(c.screen, GOLD, [(x - 8, 505), (x + 8, 505), (x, 514)])
            lamp = pixel_part(diode, (bit,), 2)
            c.screen.blit(lamp, lamp.get_rect(center=(x - 20, 544)))
            center(c, "ON" if bit else "OFF", (x + 28, 544), 16, SUN if bit else FOAM)
            if i < chip.matched:
                pg.draw.lines(c.screen, MINT, False, [(x + 39, 518), (x + 45, 524), (x + 56, 511)], 4)
        center(c, "Last five ticks", (1020, 524), 17, FOAM)
        for i in range(5):
            c.box((912 + 45 * i, 540, 34, 33), DEEP, EDGE)
        for i, (_, bit, _) in enumerate(chip.history):
            x = 929 + 45 * i
            c.box((x - 17, 540, 34, 33), GOLD if bit else SEA, EDGE)
            center(c, bit, (x, 556), 20, INK if bit else WHITE)
            if age is not None and age < .32 and i == len(chip.history) - 1:
                pad = round(6 * (1 - age / .32))
                pg.draw.rect(c.screen, MINT, (x - 18 - pad, 539 - pad, 36 + 2 * pad, 35 + 2 * pad), 2)

    def coach(self, game, chip, age):
        c = game.c
        matched = chip.history and chip.history[-1][2]
        if self.predicting:
            matched = chip.edge and chip.edge.guess == chip.edge.after
        celebrate = age is not None and age < .65 and matched
        height = 108
        lift = round(15 * sin(pi * age / .65)) if celebrate else 0
        if game.guide == six_seven.NAME:
            image = six_seven.sprite(six_seven.CHEER if celebrate else six_seven.IDLE, height, True)
        else:
            image = island_dancer.sprite(island_dancer.LEAP if celebrate else island_dancer.POINT, height)
        c.screen.blit(image, image.get_rect(midbottom=(199, 726 - lift)))
        if self.predicting:
            c.box((297, 603, 873, 130), "#fff5d7", SUN)
            c.text(game.guide.upper(), 319, 619, 18, SEA)
            clock_prediction.draw(c, chip, age, self.choose_guess)
            return
        c.box((297, 606, 873, 117), "#fff5d7", SUN)
        c.text(game.guide.upper(), 319, 621, 16, SEA, True)
        if chip.done:
            text = ("You matched all three chips! Try a different way to make the same pattern."
                    if all(part.done for part in self.chips) else
                    "Four lights matched! Try the next chip. Will the same buttons still work?")
        elif not chip.history:
            text = {
                "D": "Q is the saved bit. Change D, then press Tick. Q copies D as the clock rises.",
                "T": "Toggle means flip. On Tick, T = 1 flips Q. T = 0 keeps it. Can you match the lights?",
                "JK": "Read J first, then K. Two zeros keep Q. Two ones flip Q. Try the middle rows too.",
            }[chip.kind]
        elif matched:
            text = "That matches! The gold arrow moved to the next light. Can you make Q match it on Tick?"
        else:
            text = f"Q stored {chip.q}. The arrow stayed put. Compare the highlighted rule with the light you need."
        wrap(c, text, (319, 657, 825, 58), 20, INK)
