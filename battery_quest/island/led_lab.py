"""A protected practice loop for comparing LED current with one or more resistors."""

from functools import partial
from math import pi, sin

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island.fixture_names import fixture_name
from battery_quest.island.fixtures import capture_frame
from battery_quest.island.guide_reaction import thought
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, wrap
from battery_quest.island.island_branches import series_reading
from battery_quest.island.island_levels import resistance
from battery_quest.island.island_parts import pixel_part
from battery_quest.island.island_polarity import polarity_key
from battery_quest.island.island_pulse import YELLOW, pulse, resistor_body

PARTS = tuple(resistance("R1 R2", value) for value in (330, 470, 680))
LOW, HIGH = 3.5, 5.0
OPEN = pg.Rect(762, 42, 236, 41)
BACK = pg.Rect(1004, 48, 185, 50)
RESET = pg.Rect(815, 48, 172, 50)
SWAP = pg.Rect(556, 48, 240, 50)
SWITCH = pg.Rect(173, 347, 161, 50)
SLOTS = tuple(pg.Rect(356 + 157 * i, 347, 143, 50) for i in range(3))
CLUE = pg.Rect(977, 645, 208, 64)
BUBBLE = pg.Rect(275, 609, 677, 135)
DARK, BLUE, RED = "#081923", "#6dc5f2", "#ff9581"
SUPPLY = pg.Rect(98, 261, 60, 68)
GAP = pg.Rect(212, 250, 86, 65)
LAMP = pg.Rect(904, 261, 116, 68)
TOTAL = pg.Rect(127, 451, 222, 124)
METER = pg.Rect(379, 452, 574, 120)
READING = pg.Rect(979, 451, 180, 124)


def available(game):
    """First lessons have no digital pin sheet. Give them the same experiment."""
    if not any(m.led for m in game.level.modules):
        return False
    if game.mode == "sheet":
        return bool(game.sheet_module.led or game.sheet_module.ohms)
    return game.mode == "lesson" and not game.example.bits


def focus_corners(c, area, age):
    """Settle a light frame around the evidence without covering it."""
    pad = round(7 * max(0, 1 - age / .32))
    rim = area.inflate(2 * pad, 2 * pad)
    for x, dx in ((rim.left, 14), (rim.right, -14)):
        for y, dy in ((rim.top, 12), (rim.bottom, -12)):
            points = ((x + dx, y), (x, y), (x, y + dy))
            pg.draw.lines(c.screen, DARK, False, points, 6)
            pg.draw.lines(c.screen, SUN, False, points, 3)


class CurrentLab:
    """A 5 V training supply. Empty slots have links. No resistor opens the switch."""

    def __init__(self, game):
        self.origin = game.mode
        self.lamps = tuple(m for m in game.level.modules if m.led)
        self.initial = game.sheet_module if self.origin == "sheet" and game.sheet_module.led else self.lamps[0]
        self.reset(game)

    def reset(self, game):
        self.lamp = self.initial
        self.inserted = [True, False, False]
        self.closed = True
        self.previous = self.ma
        self.solutions = set()
        self.reacted = self.changed = game.time
        self.revealed = self.celebrate = False
        self.hint = 0
        self.message = "Tap a value to swap a wire for a resistor. The meter shows current in milliamps (mA)."

    @property
    def ohms(self):
        return sum(part.ohms for part, on in zip(PARTS, self.inserted, strict=True) if on)

    @property
    def ma(self):
        return series_reading(self.lamp, self.ohms)[1] if self.closed and self.ohms else 0

    @property
    def in_zone(self):
        return LOW <= self.ma <= HIGH

    def change(self, game, action):
        self.previous = self.ma
        was_closed = self.closed
        self.reacted = self.changed = game.time
        self.hint = 0
        self.revealed = self.celebrate = False
        if action == "switch":
            self.closed = not self.closed
        elif action == "lamp":
            self.lamp = self.lamps[(self.lamps.index(self.lamp) + 1) % len(self.lamps)]
        else:
            self.inserted[action] = not self.inserted[action]

        if not self.ohms:
            self.closed = False
            self.message = ("I opened the switch. A wire alone lets too much current through. Add a resistor first."
                            if was_closed else "The switch stays open. Add a resistor to limit current before closing it.")
        elif not self.closed:
            self.message = "The switch is open. Current needs a complete loop. Close it to test your parts."
        elif self.in_zone:
            count = sum(self.inserted)
            self.celebrate = count not in self.solutions
            self.solutions.add(count)
            if len(self.solutions) == 2:
                self.message = "Both ways worked! Two resistors in a row add up. Can you get the same result again?"
            elif count == 1:
                self.message = "One part worked! Can you land in the green band with two resistors together?"
            else:
                self.message = "Two parts worked! Which single resistor might get close to that total?"
        elif action == "lamp" and self.ma != self.previous:
            self.message = "Different lights use different voltages. Even with the same resistors, current can change."
        elif self.ma > HIGH:
            self.message = "Above the band. Try adding resistance. Which way does the meter move?"
        else:
            self.message = "Below the band. Can you let more current through while keeping a resistor in the loop?"

    def explain(self, game):
        self.celebrate = self.revealed = False
        self.reacted = game.time
        if not self.closed:
            lines = ("0 mA means no current is flowing. Find the gap by the switch.",
                     "A wire replaces each empty slot. Keep a resistor in the loop before closing the switch.")
        else:
            drop, _ = series_reading(self.lamp, self.ohms)
            lines = (
                "mA means milliamps. It measures current. The same current flows through every part in this loop.",
                "Ω means ohms. Add the ohms in this one path. More ohms means less current with this light.",
                f"The supply gives 5 V. This LED uses about {self.lamp.profile.forward_v:g} V, leaving {drop:g} V for the resistors.",
                f"{drop:g} V ÷ {self.ohms} Ω gives amps. Multiply by 1,000 for milliamps. Here we get {self.ma:.1f} mA.",
            )
        self.message = lines[self.hint % len(lines)]
        self.hint = self.hint % len(lines) + 1

    def _focus(self, c, age):
        """Match the clue to the real parts, readouts and switch state."""
        values = [p.ohms for p, on in zip(PARTS, self.inserted, strict=True) if on]
        slots = tuple(pg.Rect(rect.centerx - 64, 270, 128, 50) for rect, on in zip(SLOTS, self.inserted, strict=True)
                      if on or not values)
        if self.closed:
            volts, _ = series_reading(self.lamp, self.ohms)
            total = (" + ".join(map(str, values)) + f" = {self.ohms} Ω" if len(values) > 1
                     else f"{self.ohms} Ω in the loop")
            lesson = (
                ("Read the meter", f"{self.ma:.1f} mA through the whole loop", (METER, READING)),
                ("Add the resistors", total, (*slots, TOTAL)),
                ("Split the supply", f"5 V = {self.lamp.profile.forward_v:g} V at LED + {volts:g} V at resistors",
                 (SUPPLY, LAMP, *slots)),
                ("Calculate current", f"{volts:g} V ÷ {self.ohms} Ω × 1,000 = {self.ma:.1f} mA", (TOTAL, READING)),
            )
        else:
            note = f"{self.ohms} Ω in the loop. Close the switch to test." if values else "No resistor. The switch stays open."
            lesson = (
                ("Find the gap", "Open loop · 0.0 mA", (GAP, READING)),
                ("Check the resistor slots", note, (*slots, TOTAL)),
            )
        title, reading, targets = lesson[self.hint - 1]
        c.text(f"{self.hint}/{len(lesson)}   {title}", 110, 130, 21, SUN)
        c.text(reading, 110, 159, 21, WHITE)
        c.text(f"Goal {LOW:.1f} – {HIGH:.1f} mA", 566, 130, 18, MINT)
        for area in targets:
            focus_corners(c, area, .32 if c.reduced_motion else age)

    def controls(self, game):
        yield BACK, pg.K_ESCAPE, game.back
        yield RESET, pg.K_r, partial(self.reset, game)
        yield CLUE, pg.K_h, partial(self.explain, game)
        yield SWITCH, pg.K_s, partial(self.change, game, "switch")
        if len(self.lamps) > 1:
            yield SWAP, pg.K_TAB, partial(self.change, game, "lamp")
        for index, rect in enumerate(SLOTS):
            yield rect, pg.K_1 + index, partial(self.change, game, index)

    def reveal(self):
        self.revealed = True

    def key(self, game, key):
        if key == pg.K_SPACE:
            self.reveal()
            return
        key = {pg.K_KP1: pg.K_1, pg.K_KP2: pg.K_2, pg.K_KP3: pg.K_3}.get(key, key)
        for rect, code, action in self.controls(game):
            if code == key:
                game.c.press(rect.center)
                action()
                return

    def draw(self, game):
        c = game.c
        actions = {tuple(rect): action for rect, _, action in self.controls(game)}
        c.board_buttons = True
        c.box((54, 24, 1172, 736), DEEP, EDGE)
        c.text("Current practice", 92, 60, 25, SUN, True)
        c.text("5 V circuit", 399, 62, 20, FOAM)
        c.button(BACK, "Back  [Esc]", game.back, picture="back")
        c.button(RESET, "Reset  [R]", actions[tuple(RESET)], picture="replay")
        if len(self.lamps) > 1:
            c.button(SWAP, "Swap light  [Tab]", actions[tuple(SWAP)], TILE)
        c.box((89, 120, 1102, 76), SEA, EDGE)
        if not self.hint:
            c.text(f"Bring the current into the green band     {LOW:.1f} – {HIGH:.1f} mA", 110, 143, 22, WHITE)
        age = 0 if c.reduced_motion else game.time - self.changed
        for n, text in enumerate(("One part", "Two parts"), 1):
            done = n in self.solutions
            x = 574 + n * 204
            c.box((x, 136, 184, 44), MINT if done else DEEP, EDGE)
            c.box((x + 12, 147, 22, 22), DEEP, MINT if done else FOAM)
            if done:
                pg.draw.lines(c.screen, MINT, False, ((x + 16, 157), (x + 22, 164), (x + 31, 151)), 4)
            center(c, text, (x + 108, 158), 21, INK if done else WHITE)
        self._loop(c, actions, age)
        self._meter(c, age)
        if self.hint:
            self._focus(c, game.time - self.reacted)
        self._guide(game, actions)

    def _loop(self, c, actions, age):
        c.box((89, 211, 1102, 207), DARK, EDGE)
        y = 295
        ink = YELLOW if self.closed else FOAM
        for start, end in ((128, 228), (281, 1148)):
            pg.draw.line(c.screen, ink, (start, y), (end, y), 6)
        for x, label, sign, color in ((128, "5 V", "+", RED), (1148, "0 V", "−", BLUE)):
            pg.draw.circle(c.screen, color, (x, y), 26)
            center(c, sign, (x, y - 2), 35, INK)
            center(c, label, (x, y + 51), 21, WHITE)

        center(c, "Switch", (255, 240), 20, WHITE)
        lift = c.menu.slide(c, "current switch", 0 if self.closed else 26)
        pg.draw.line(c.screen, ink, (228, y), (281, y if self.closed else y - 7 - round(lift)), 6)
        for x in (228, 281):
            pg.draw.circle(c.screen, WHITE, (x, y), 9)
            pg.draw.circle(c.screen, SEA, (x, y), 4)
        c.button(SWITCH, "Open  [S]" if self.closed else "Close  [S]", actions[tuple(SWITCH)])
        c.targets.append((pg.Rect(176, 220, 160, 120), actions[tuple(SWITCH)]))

        path, spans = [(298, y)], []
        for i, (part, on, rect) in enumerate(zip(PARTS, self.inserted, SLOTS, strict=True)):
            x = rect.centerx
            color = MINT if on else TILE
            center(c, "In loop" if on else "Wire", (x, 240), 20, MINT if on else FOAM)
            if on:
                spans.append((len(path), len(path) + 1))
                path.extend(resistor_body(x, y, 55))
                art = pixel_part(part, (), 3)
                c.screen.blit(art, art.get_rect(center=(x, y)))
            else:
                for end in (x - 55, x + 55):
                    pg.draw.circle(c.screen, ink, (end, y), 8)
                    pg.draw.circle(c.screen, DARK, (end, y), 4)
            c.targets.append((pg.Rect(x - 72, 220, 144, 117), actions[tuple(rect)]))
            c.button(rect, "", actions[tuple(rect)], color)
            center(c, f"[{i + 1}]  {part.ohms} Ω", c.button_face(rect).center, 21, INK if on else WHITE)
        name = fixture_name(self.lamp) if self.lamp.fixture else self.lamp.label
        center(c, name, (962, 240), 20, WHITE)
        if self.closed:
            path.append((1114, y))
            if c.reduced_motion:
                for x in (323, 816):
                    pulse(c.screen, ((x - 12, y), (x + 12, y)), 0, steady=True)
            else:
                pulse(c.screen, path, age % 2.8 / 2.8, resistors=spans)
        polarity_key(c, self.lamp, (962, y), self.closed, large=True,
                     frame=capture_frame(age) if self.closed else 0)
        center(c, "Light on" if self.closed else "Light off", (962, 372), 22, MINT if self.closed else FOAM)

    def _meter(self, c, age):
        c.box((89, 434, 1102, 155), SEA, EDGE)
        center(c, "Total resistance", (238, 469), 20, FOAM)
        center(c, f"{self.ohms} Ω", (238, 516), 32, WHITE)
        pieces = [str(p.ohms) for p, on in zip(PARTS, self.inserted, strict=True) if on]
        caption = " + ".join(pieces) if len(pieces) > 1 else "One resistor" if pieces else "No resistor"
        center(c, caption, (238, 559), 18, FOAM)
        x, y = 396, 507
        scale = 54
        c.box(METER, DARK, EDGE)
        c.box((x, y - 10, 540, 20), TILE)
        c.box((x + round(LOW * scale), y - 10, round((HIGH - LOW) * scale), 20), MINT)
        for n in range(11):
            line = x + n * scale
            c.box((line - 1, y + 13, 2, 10 if n % 2 == 0 else 5), WHITE)
            if n % 2 == 0:
                center(c, n, (line, y + 43), 18, WHITE)
        at = x + round(self.ma * scale)
        # Keep the gold marker at the actual reading while tracing the change above it.
        if self.previous != self.ma and not c.reduced_motion and age < .85:
            old = x + round(self.previous * scale)
            head = round(old + (at - old) * min(age / .48, 1))
            pg.draw.line(c.screen, FOAM, (old, y - 40), (head, y - 40), 3)
            c.box((head - 4, y - 44, 9, 9), WHITE)
        pg.draw.polygon(c.screen, GOLD, ((at - 11, y - 27), (at + 11, y - 27), (at, y - 13)))
        c.box((at - 2, y - 12, 5, 24), GOLD)
        color = MINT if self.in_zone else SUN if self.closed else FOAM
        status = ("Inside" if self.in_zone else "Above" if self.ma > HIGH else "Below") + " band"
        center(c, "Current", (1069, 468), 20, FOAM)
        center(c, f"{self.ma:.1f} mA", (1069, 512), 30, WHITE)
        center(c, status if self.closed else "Switch open", (1069, 556), 19, color)

    def _guide(self, game, actions):
        c = game.c
        age = game.time - self.reacted
        lift = round(13 * sin(pi * age / .5)) if self.celebrate and age < .5 and not c.reduced_motion else 0
        game.portrait(145, 752 - lift)
        mark = thought("bulb" if self.in_zone else "!" if not self.ohms else "?")
        c.screen.blit(mark, mark.get_rect(center=(232, 632 - lift)))
        c.box(BUBBLE, "#fff6dc", SUN)
        pg.draw.polygon(c.screen, "#fff6dc", [(249, 691), (286, 664), (286, 698)])
        c.text(game.guide, 297, 626, 16, INK, True)
        count = len(self.message) if c.reduced_motion or self.revealed else 5 + int(age * 60)
        if count < len(self.message):
            c.text("Space to reveal", 765, 623, 18, SEA)
            c.targets.append((BUBBLE, self.reveal))
        wrap(c, self.message, (297, 660, 633, 74), 21, INK, characters=count, dialogue=True)
        c.button(CLUE, "Explain  [H]" if not self.hint else "More  [H]", actions[tuple(CLUE)], MINT, INK)
