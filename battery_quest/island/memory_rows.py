"""Explore one memory target at a time. This page never reads a wire or clocks a board."""

from functools import partial
from math import pi, sin

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island import tag_reader
from battery_quest.island.clock_art import control, dialogue
from battery_quest.island.fixtures import capture_frame
from battery_quest.island.gate_display import HIGH, LOW, moving_bit
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_parts import mounted_fixture, ordered_lamps
from battery_quest.island.island_pulse import clock_wave

OPEN = pg.Rect(288, 34, 241, 45)
PREV = pg.Rect(418, 41, 105, 56)
NEXT = pg.Rect(724, 41, 105, 56)
RESET = pg.Rect(851, 41, 170, 56)
BACK = pg.Rect(1039, 41, 183, 56)
SWITCHES = pg.Rect(76, 228, 184, 66), pg.Rect(76, 362, 184, 66)
TICK = pg.Rect(652, 489, 223, 72)
SWITCH_NAMES = {
    19: ("Blink",), 20: ("Count", "Pause"), 40: ("Pose",), 42: ("Scan", "Listen"),
    45: ("Count",), 46: ("Sky",), tag_reader.STOP: ("Pass",), 48: ("Call", "Clear"), 50: ("Launch", "Storm"),
}


def available(level):
    return "Q0" in level.inputs.split()


def current_row(game):
    bits = game.example.bits if game.sheet_return == "lesson" else game.bits
    return int("".join(str(bits[p]) for p in game.level.inputs.split()), 2)


def bits(values, pins):
    return "".join(str(values[p]) for p in pins)


class RowView:
    """Read both D pins from one row, then look up the lamps again with the new Q."""

    def __init__(self, level, row, now):
        self.level = level
        self.pins = level.inputs.split()
        self.buttons = [p for p in self.pins if not p.startswith("Q")]
        self.memory = [p for p in self.pins if p.startswith("Q")]
        self.data = ["D" + pin[1:] for pin in self.memory]
        self.lamps = ordered_lamps(level)
        self.start = row
        self.current = None
        self.choose(row, now, "open")

    def read(self, row):
        values = dict(zip(self.pins, map(int, f"{row:0{len(self.pins)}b}"), strict=True))
        values.update(zip(self.level.outputs, map(int, self.level.table[row]), strict=True))
        return values

    def choose(self, row, now, action):
        self.action = action
        self.started = now
        self.revealed = False
        self.previous = self.current
        self.row = row % len(self.level.table)
        self.current = self.read(self.row)
        pending = self.current.copy()
        for q, d in zip(self.memory, self.data, strict=True):
            pending[q] = self.current[d]
        self.following = int(bits(pending, self.pins), 2)
        self.future = self.read(self.following)

    def act(self, game, action):
        if action == "back":
            game.back()
            return
        if action == "tick":
            row = self.following
        elif action == "reset":
            row = self.start
        elif action in self.buttons:
            row = self.row ^ (1 << (len(self.pins) - self.pins.index(action) - 1))
        elif action in ("next", "prev"):
            row = self.row + (1 if action == "next" else -1)
        else:
            raise ValueError(action)
        self.choose(row, game.time, action)

    def reveal(self):
        self.revealed = True

    def controls(self):
        yield PREV, pg.K_LEFT, "prev", "<", None
        yield NEXT, pg.K_RIGHT, "next", ">", None
        yield RESET, pg.K_r, "reset", "Reset", "R"
        yield BACK, pg.K_ESCAPE, "back", "Back", "Esc"
        yield TICK, pg.K_t, "tick", "Tick", "T"
        for i, p in enumerate(self.buttons):
            yield SWITCHES[i], pg.K_1 + i, p, f"{p} = {self.current[p]}", str(i + 1)

    def key(self, game, key):
        if key == pg.K_SPACE:
            self.reveal()
            return
        key = {pg.K_KP1: pg.K_1, pg.K_KP2: pg.K_2, pg.K_z: pg.K_ESCAPE}.get(key, key)
        for rect, shortcut, action, _, _ in self.controls():
            if key == shortcut:
                game.c.press(rect.center)
                self.act(game, action)
                return

    def explain(self, number):
        stored = bits(self.current, self.memory)
        if self.action == "tick":
            old = bits(self.previous, self.memory)
            first = f"Q held at {stored}." if old == stored else f"Q changed from {old} to {stored}."
            if number == 44:
                return "warm", (first, f"Q1 copied the old Q0, which was {old[-1]}.")
            if number == 50 and (self.current["B"] or not self.current["A"]):
                return "warm", (first, "Without a clear launch, both lights reset.")
            if number in (49, 50):
                return "warm", (first, "My mittens match the lights under Now.")
            if number in (20, 45):
                return "warm", (first, f"The left bit counts twos. That's {int(stored, 2)}.")
            if len(self.memory) == 2:
                return "warm", (first, "Both bits read D at the same instant.")
            if number == tag_reader.STOP:
                before = tag_reader.STATES[str(self.previous["L"])]
                now = tag_reader.STATES[str(self.current["L"])]
                note = f"{before} before Tick and now." if before == now else f"{before} before Tick. {now} now."
                return "warm", (first, note)
            if number == 46:
                return "warm", (first, "Did saving the new sky end a flash?")
            if bits(self.current, self.data) != bits(self.previous, self.data):
                return "warm", (first, "Look at D now. It already changed again!")
            return "warm", (first, "What would another Tick save?")
        if self.action in self.buttons:
            pin = self.action
            change = "on" if self.current[pin] else "off"
            first = f"{pin} is {change}. Q still holds {stored}."
            if number == tag_reader.STOP:
                return "think", (first, "Compare the reader now and after Tick.")
            if number == 46:
                return "think", (first, "Compare the light before and after Tick.")
            return "think", (first, "Look at D. What will the clock save?")
        if self.action == "reset":
            if number == tag_reader.STOP:
                return "think", ("Back to the row you opened.", "Will the reader send a signal after Tick?")
            return "think", ("Back to the row you opened.", "Which light will change on Tick, if any?")
        if self.action != "open":
            return "think", ("Each row is a different starting point.", "Where will a Tick take us from here?")
        if number == 50:
            return "think", ("A requests launch. B warns of a storm.", "Try a Tick, then change the weather.")
        if number == 48:
            return "think", ("A sends a call. B clears it.", "What if both are on when the clock rises?")
        if number == tag_reader.STOP:
            return "think", ("A shows whether a pass is in the slot.", "Q remembers the last sample. Try changing A.")
        if number == 46:
            return "think", ("A is the sky now. Q is the last photo.", "Change A. Can the light flash before Tick?")
        if number in (20, 45):
            return "think", ("The left bit counts twos. The right counts ones.", "When do the lights count up?")
        if not self.buttons:
            return "think", ("No buttons here. The clock sets the pace.", "Try two ticks. Watch the lights.")
        if len(self.memory) == 2:
            return "think", ("Read Q1 first, then Q0.", "Can one Tick change both lights?")
        return "think", ("Q is the saved bit. D is waiting its turn.", "Try a Tick and watch what Q remembers.")

    def draw(self, game):
        c = game.c
        age = None if c.reduced_motion else game.time - self.started
        c.board_buttons = True
        c.box((27, 14, 1226, 756), DEEP, EDGE)
        c.text("Target row", 56, 44, 26, SUN, True)
        c.text("Practice only  /  " + self.level.title, 57, 80, 22, FOAM)
        center(c, f"{self.row + 1} / {len(self.level.table)}", (624, 63), 29, WHITE)
        center(c, "Left / Right", (624, 96), 21, FOAM)
        pitch = 400 / len(self.level.table)
        for i in range(len(self.level.table)):
            c.box((424 + round(pitch * i), 113, round(pitch) - 4, 5), EDGE)
        marker = c.menu.slide(c, "memory target row", round(self.row * pitch))
        c.box((424 + round(marker), 113, round(pitch) - 4, 5), GOLD)
        self.inputs(game, age)
        reader = game.number == tag_reader.STOP
        self.snapshot(c, self.current, 452, "Now", age, reader=reader)
        self.snapshot(c, self.future, 1071, "After Tick", None, reader=reader)
        self.transfer(c, age)
        for rect, _, action, label, key in self.controls():
            fill = MINT if action == "tick" else GOLD if self.current.get(action) else TILE
            control(c, rect, label, partial(self.act, game, action), key, fill, 29 if rect.w > 180 else 26)
        mood, lines = self.explain(game.number)
        lift = round(10 * sin(pi * age / .6)) if mood == "warm" and age is not None and age < .6 else 0
        pair = bits(self.current, ("L1", "L0")) if len(self.lamps) == 2 else None
        dialogue(game, lines, mood, None if self.revealed else age, self.reveal, lift, lights=pair)

    def inputs(self, game, age):
        c = game.c
        c.box((56, 128, 224, 456), SEA, EDGE)
        center(c, "Switches", (168, 164), 28, FOAM)
        names = SWITCH_NAMES.get(game.number)
        for i, pin in enumerate(self.buttons):
            y = SWITCHES[i].top - 24
            bit = self.current[pin]
            track = pg.Rect(76 if names else 118, y - 12, 80 if names else 100, 24)
            target = pg.Rect(SWITCHES[i].left, y - 20, SWITCHES[i].width, 44)
            c.targets.append((target, partial(self.act, game, pin)))
            c.box(track, INK, WHITE if target.collidepoint(c.pointer) else EDGE)
            x = track.right - 21 if bit else track.left + 21
            if self.action == pin and age is not None and age < .18:
                x += round((1 - age / .18) ** 2 * (track.w - 42) * (-1 if bit else 1))
            c.box((x - 17, y - 9, 34, 18), GOLD if bit else FOAM)
            if names:
                center(c, names[i], (211, y), 23, SUN if bit else FOAM)
        if not self.buttons:
            center(c, "No switches", (168, 245), 26)
            center(c, "in this row", (168, 281), 26)
        if self.action == "tick":
            center(c, "Last Tick", (168, 486), 25, MINT)
            center(c, bits(self.previous, self.memory), (111, 527), 26, WHITE, True)
            arrow(c, 146, 188, 526)
            if age is not None and 0 <= age < .46:
                for i, pin in enumerate(self.data):
                    y = 526 + (2 * i - len(self.data) + 1) * 14
                    moving_bit(c.screen, ((142, y), (192, y)), self.previous[pin], age / .46, size=6)
            center(c, bits(self.current, self.memory), (226, 527), 26, SUN, True)
        else:
            center(c, "Q holds until", (168, 490), 25)
            center(c, "the clock rises", (168, 526), 25)

    def snapshot(self, c, values, x, name, age, *, reader=False):
        actual = values is self.current
        ink = MINT if actual else FOAM
        c.box((x - 150, 128, 300, 456), SEA, ink)
        center(c, name, (x, 164), 29, ink)
        bank(c, x, values, self.memory)
        if actual and self.action == "tick" and age is not None and age < .48:
            # Only outline the bits just sampled. The new D can differ already.
            pad = round(9 * (1 - age / .48))
            for i, pin in enumerate(self.memory):
                px = x + (2 * i - len(self.memory) + 1) * 63
                rect = pg.Rect(px - 51, 199, 102, 118).inflate(2 * pad, 2 * pad)
                pg.draw.rect(c.screen, HIGH if values[pin] else LOW, rect, 4)
        c.box((x - 132, 335, 264, 2), EDGE)
        center(c, "Reader L" if reader else "Lights", (x, 369), 26, ink)
        for i, lamp in enumerate(self.lamps):
            px = x + (2 * i - len(self.lamps) + 1) * 72
            pin = lamp.pins[0]
            on = values[pin]
            frame = 0
            if actual and self.previous and self.action in (*self.buttons, "tick"):
                if on and not self.previous[pin]:
                    frame = capture_frame(age)
            size = (135, 90) if len(self.lamps) == 2 else (189, 126)
            image = mounted_fixture(lamp, (on, frame), size)
            c.screen.blit(image, image.get_rect(center=(px, 460)))
            label = f"{on} · {tag_reader.STATES[str(on)]}" if reader else f"{pin} = {on}"
            center(c, label, (px, 546), 26, SUN if on else WHITE)

    def transfer(self, c, age):
        """Keep the preview on the NEW row. Only Last Tick reports the previous edge."""
        center(c, "Ready to save", (762, 164), 27, SUN)
        bank(c, 762, self.current, self.data)
        arrow(c, 653, 870, 348)
        tick_age = age if self.action == "tick" else None
        clock_wave(c.screen, (683, 386, 158, 40), tick_age)
        center(c, "Clock rises", (763, 456), 24, MINT)


def arrow(c, left, right, y):
    pg.draw.line(c.screen, MINT, (left, y), (right - 8, y), 5)
    pg.draw.polygon(c.screen, MINT, ((right, y), (right - 15, y - 11), (right - 15, y + 11)))


def bank(c, x, values, pins):
    for i, pin in enumerate(pins):
        px = x + (2 * i - len(pins) + 1) * 63
        bit = values[pin]
        color = HIGH if bit else LOW
        c.box((px - 51, 199, 102, 118), INK, color)
        center(c, pin, (px, 226), 27, WHITE)
        c.box((px - 32, 249, 64, 58), color)
        center(c, bit, (px, 278), 34, INK, True)
