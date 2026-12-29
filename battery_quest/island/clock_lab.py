"""A separate, ideal rising-edge trainer. Nothing here writes to the campaign circuit."""

from dataclasses import dataclass, field
from functools import partial
from itertools import chain
from math import pi, sin

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island import clock_art, clock_prediction, clock_trace
from battery_quest.island.clock_art import control
from battery_quest.island.fpga_logic import sample_bit
from battery_quest.island.gate_display import HIGH, LOW, capture_phase, storage_cell
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_levels import diode
from battery_quest.island.island_parts import pixel_part
from battery_quest.island.island_pulse import clock_wave

KINDS = ("D", "T", "JK")
TARGET = (1, 1, 0, 1)
OPEN = pg.Rect(772, 34, 228, 45)
FPGA = pg.Rect(774, 41, 224, 58)
BACK = pg.Rect(1009, 41, 213, 58)
TICK = pg.Rect(135, 411, 214, 52)
RESTART = pg.Rect(974, 411, 225, 52)
TABS = tuple(pg.Rect(57 + i * 395, 115, 375, 60) for i in range(3))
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
    samples: list[clock_trace.Sample] = field(default_factory=list)
    guess: int | None = None
    edge: clock_prediction.Edge | None = None

    @property
    def sampled(self):
        return sample_bit(self.kind, self.inputs, self.q)

    @property
    def done(self):
        return self.matched == len(TARGET)

    @property
    def history(self):
        return [(s.edge.inputs, s.edge.after, s.hit) for s in self.samples]

    def tick(self):
        self.edge = clock_prediction.Edge(self.inputs, self.q, self.sampled, self.guess)
        self.guess = None
        self.q = self.edge.after
        number = self.samples[-1].number + 1 if self.samples else 1
        sample = clock_trace.Sample(number, self.edge, None if self.done else TARGET[self.matched])
        self.matched += int(sample.hit)
        self.samples = [*self.samples[-4:], sample]


class ClockLab:
    """Three short, independent light patterns with a common clock and controls."""

    def __init__(self):
        self.chips = [Register(kind) for kind in KINDS]
        self.index = 0
        self.painted_index = None
        self.last_tick = None
        self.predicting = False
        self.prediction_painted = False
        self.replay = None
        self.switching = False
        self.last_line = self.speaking_since = None

    def toggle_replay(self, game, sample=None):
        if self.switching or not self.chip.samples or self.painted_index != self.index:
            return
        index = None
        if sample is not None:
            # Another Tick can arrive before repaint. Keep the result the player saw.
            index = next((i for i, seen in enumerate(self.chip.samples) if seen is sample), None)
            if index is None or self.replay:
                return
        self.replay = None if self.replay else clock_trace.Replay(self.chip, game.time, index=index)
        self.switching = True
        game.c.targets.clear()

    @property
    def chip(self):
        return self.chips[self.index]

    def clear_chip_controls(self, game):
        """Retire the painted controls when replacing or switching the chip."""
        stale = [rect for rect, _, _ in self.chip_controls(game)]
        stale.extend(clock_prediction.GUESSES)
        game.c.targets[:] = [(rect, action) for rect, action in game.c.targets if rect not in stale]
        self.painted_index = None

    def select(self, game, index):
        index %= len(KINDS)
        if index != self.index:
            self.clear_chip_controls(game)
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

    def restart(self, game):
        self.clear_chip_controls(game)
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
        yield RESTART, pg.K_r, partial(self.restart, game)

    def controls(self, game, *, keyboard=False):
        for i, tab in enumerate(TABS):
            direction = (i - self.index) % len(TABS)
            yield tab, (None, pg.K_RIGHT, pg.K_LEFT)[direction], partial(self.select, game, i)
        if not keyboard or self.painted_index == self.index:
            yield from self.chip_controls(game)
        yield BACK, pg.K_ESCAPE, game.back

    def key(self, game, code):
        if self.switching:
            return
        if self.replay:
            self.replay.key(game, code, partial(self.toggle_replay, game))
            return
        if code == pg.K_w:
            self.toggle_replay(game)
            return
        if code == pg.K_SPACE:
            self.reveal()
            return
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
        self.switching = False
        c.board_buttons = True
        c.box((27, 14, 1226, 756), DEEP, EDGE)
        if self.replay:
            self.replay.draw(game, partial(self.toggle_replay, game))
            return
        c.text("Clock practice", 57, 54, 27, SUN, True)
        center(c, "Left / Right", (411, 68), 25, FOAM)
        control(c, clock_prediction.PREDICT, "Predict ON" if self.predicting else "Predict Q",
                self.toggle_prediction, "P", GOLD if self.predicting else TILE)
        control(c, FPGA, "FPGA practice", game.open_deck, "F", FOAM, 23)
        age = None if c.reduced_motion or self.last_tick is None else game.time - self.last_tick
        c.box((56, 195, 1167, 282), SEA, EDGE)
        for caption, x in (("Inputs", 242), ("Memory", 580), ("Light", 850), ("On each Tick", 1086)):
            center(c, caption, (x, 222), 26)
        actions = list(self.controls(game))
        for i, (tab, _, action) in enumerate(actions[:3]):
            part = self.chips[i]
            name = f"{part.kind}   {RULES[part.kind][0]}"
            if part.done:
                name += "   *"
            control(c, tab, name, action, fill=MINT if part is chip else TILE, size=29)
        slide = round(c.menu.slide(c, "clock lab chip", TABS[self.index].centerx))
        c.box((slide - 58, 181, 116, 5), MINT)
        for i, (rect, _, action) in enumerate(actions[3:-3]):
            bit = chip.inputs >> (len(chip.kind) - i - 1) & 1
            control(c, rect, f"{chip.kind[i]} = {bit}", action, str(i + 1), GOLD if bit else TILE, 28)
            pg.draw.line(c.screen, HIGH if bit else LOW, rect.midright, (411, rect.centery), 5)
        control(c, TICK, "Tick", actions[-3][2], "T", MINT, 28)
        control(c, RESTART, "Reset", actions[-2][2], "R")
        control(c, BACK, "Back", actions[-1][2], "Esc")
        c.box((411, 251, 338, 147), INK, FOAM)
        center(c, f"{chip.kind}  flip-flop", (580, 277), 25, FOAM)
        phase = capture_phase(age)
        if phase is not None:
            incoming, caption = chip.edge.after, f"Saved {chip.edge.after}"
        elif self.predicting:
            incoming, caption = None, "Next ?"
        else:
            incoming, caption = chip.sampled, f"Next {chip.sampled}"
        storage_cell(c.screen, (580, 324), (438, 324), (722, 324), (incoming, chip.q), phase, large=True)
        center(c, caption, (498, 369), 25, FOAM)
        center(c, f"Q = {chip.q}", (670, 369), 25, FOAM)
        pg.draw.line(c.screen, HIGH if chip.q else LOW, (749, 321), (786, 321), 5)
        c.box((786, 255, 128, 129), DEEP, GOLD if chip.q else EDGE)
        lamp = pixel_part(diode, (chip.q,), 4)
        c.screen.blit(lamp, lamp.get_rect(center=(850, 321)))
        center(c, f"Q = {chip.q}   {'ON' if chip.q else 'OFF'}", (850, 428), 25, SUN if chip.q else WHITE)
        clock_wave(c.screen, (388, 425, 120, 27), age)
        center(c, "Clock rises", (623, 438), 25, MINT)
        highlighted = chip.inputs
        if self.predicting:
            highlighted = chip.edge.inputs if chip.edge is not None and chip.guess is None else None
        for i, text in enumerate(RULES[chip.kind][1]):
            y = 259 + 36 * i
            active = i == highlighted
            c.box((974, y, 225, 34), MINT if active else DEEP)
            value = f"{i:0{len(chip.kind)}b}"
            center(c, f"{value}     {text}", (1086, y + 16), 24, INK if active else WHITE)
        self.pattern(game, chip, age)
        self.coach(game, chip, age)
        self.painted_index = self.index
        self.prediction_painted = self.predicting

    def pattern(self, game, chip, age):
        c = game.c
        c.box((56, 487, 1167, 105), INK, EDGE)
        center(c, "Match lights", (183, 518), 27, SUN)
        center(c, f"{chip.matched} of 4 matched", (183, 558), 24, FOAM)
        for i, bit in enumerate(TARGET):
            x = 381 + i * 142
            active = i == chip.matched
            box = pg.Rect(x - 62, 505, 124, 70)
            c.box(box, SEA, MINT if i < chip.matched else GOLD if active else EDGE)
            if active:
                pg.draw.polygon(c.screen, GOLD, [(x - 11, 491), (x + 11, 491), (x, 503)])
            lamp = pixel_part(diode, (bit,), 2)
            c.screen.blit(lamp, lamp.get_rect(center=(x - 30, 540)))
            center(c, "ON" if bit else "OFF", (x + 29, 540), 23, SUN if bit else FOAM)
            if i < chip.matched:
                pg.draw.lines(c.screen, MINT, False, [(x + 38, 505), (x + 45, 513), (x + 61, 497)], 5)
        history = clock_trace.HISTORY_CELLS
        hits = list(zip(clock_trace.HISTORY_TARGETS, chip.samples))
        hovered = next((sample for target, sample in hits if target.collidepoint(c.pointer)), None)
        title = "Last five ticks"
        if hits:
            # Add the specific results before the whole-panel shortcut for the latest Tick.
            c.targets.extend((target, partial(self.toggle_replay, game, sample)) for target, sample in hits)
            c.game_button(clock_trace.OPEN, "", partial(self.toggle_replay, game),
                          hot=hovered is None and clock_trace.OPEN.collidepoint(c.pointer))
            title = "Replay ticks [W]" if hovered is None else f"Replay Tick {hovered.number}"
        center(c, title, (1056, 516), 24, FOAM)
        for i, cell in enumerate(history):
            x = cell.centerx
            c.box(cell, DEEP, EDGE)
            if i < len(chip.samples):
                sample = chip.samples[i]
                bit = sample.edge.after
                if sample is hovered:
                    pg.draw.rect(c.screen, GOLD, cell.inflate(4, 4), 2, border_radius=3)
                center(c, bit, (x, 553), 25, SUN if bit else WHITE, True)
                if sample.hit:
                    pg.draw.lines(c.screen, MINT, False, [(x + 9, 570), (x + 14, 575), (x + 25, 564)], 4)
                elif sample.target is not None:
                    for sign in (-1, 1):
                        pg.draw.line(c.screen, "#ff9874", (x + 10, 569 + sign * 6), (x + 22, 569 - sign * 6), 4)
                if age is not None and age < .32 and i == len(chip.samples) - 1:
                    pad = round(5 * (1 - age / .32))
                    pg.draw.rect(c.screen, MINT, (x - 22 - pad, 534 - pad, 44 + 2 * pad, 41 + 2 * pad), 2)

    def reveal(self):
        self.speaking_since = None

    def coach(self, game, chip, age):
        matched = chip.samples and chip.samples[-1].hit
        if self.predicting:
            matched = chip.edge and chip.edge.guess == chip.edge.after and chip.guess is None
        lift = round(11 * sin(pi * age / .65)) if matched and age is not None and age < .65 else 0
        if self.predicting:
            self.last_line = None
            clock_art.speaker(game, clock_prediction.mood(chip), lift=lift)
            clock_prediction.draw(game, chip, age, self.choose_guess)
            return
        mood, lines = self.message(chip)
        if lines != self.last_line:
            self.last_line = lines
            self.speaking_since = game.time
        elapsed = None if game.c.reduced_motion or self.speaking_since is None else game.time - self.speaking_since
        clock_art.dialogue(game, lines, mood, elapsed, self.reveal, lift)

    def message(self, chip):
        if chip.done:
            if all(part.done for part in self.chips):
                return "warm", ("You matched all three chips!", "Can you find another way with JK?")
            return "warm", ("Four lights matched! Try another chip.", "Can you make the same pattern?")
        if chip.edge is None:
            if chip.samples or chip.inputs:
                return "think", (f"Q is still {chip.q}. Only a Tick can update Q.",
                                 "What will happen when the clock rises?")
            return "think", {
                "D": ("Q is the saved bit. Try changing D.", "Press Tick to copy D into Q."),
                "T": ("Toggle means flip. Watch Q on each Tick.", "T = 1 flips Q. T = 0 keeps it."),
                "JK": ("Read J first, then K. Find that row.", "What does it tell Q to do on Tick?"),
            }[chip.kind]
        _, reason = clock_art.rule(chip.kind, chip.edge.inputs)
        if chip.samples[-1].hit:
            return "warm", (reason, "A match! Now aim for the next light.")
        return "alert", (reason, "Missed it? Replay shows what Q saved.")
