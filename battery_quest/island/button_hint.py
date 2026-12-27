"""Try a button's power and position separately while the checked board stays frozen."""

import pygame as pg

from battery_quest.common.console import GOLD, MINT, TILE, WHITE
from battery_quest.island.gate_display import TRACE, moving_bit
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_parts import switches
from battery_quest.island.practice_choice import choose, draw_choice

CONTROLS = (pg.Rect(165, 365, 250, 53), pg.Rect(515, 365, 250, 53))
CONTACTS = (pg.Rect(168, 213, 244, 135), pg.Rect(566, 209, 148, 144))
SUPPLY = "#ff9074"


def button_at(game, target):
    """Offer a copy of the actual bank only at its checked power fault."""
    circuit = game.circuit
    if (not target or not circuit.unpowered_buttons or game.marked_case
            or circuit.short or circuit.bare_leds or not game.live):
        return
    bank = circuit.unpowered_buttons[0]
    terminal = game.pins.get(bank.power)
    if (not terminal or circuit.net(target) != circuit.net(terminal)
            or (target != circuit.fault_hole and target not in (circuit.fault_wire or ()))):
        return
    # Prefer a latched cap. The question is why it still can't drive the output.
    pin = next((p for p in bank.pins if game.bits[p]), bank.pins[0])
    conflict = circuit.wrong_feed(bank.power, "+")
    return ButtonPractice(pin, bank.power, bool(game.bits[pin]), conflict, circuit.missing_feed)


class ButtonPractice:
    """Operate one isolated trainer button and record the four possible observations."""

    def __init__(self, pin, power, held, conflict=None, spare=None):
        self.pin, self.power = pin, power
        self.pressed = held
        self.powered = False
        self.seen = {self.state}
        self.changed = self.moved = None
        self.conflict = conflict
        cap = "held down" if held else "up"
        first = f"{pin} is {cap}. Without power at {power}, this button can't send a 0 or a 1."
        last = f"Find {power} at the marker. How can you tell which strip has power?"
        if conflict:
            first = f"Check the marked wire. {power} is on the wrong path. Don't add a second supply."
            last = f"Follow both ends. Which connection needs to come off before {power} gets power?"
        elif spare:
            first = f"{power} reaches the marked rail, but the rail has no supply."
            last = "A rail can have a sign and still be empty. Which label tells you it's powered?"
        self.lines = (first, "Try the button with power off and on. Can you find all four readings?", last)

    @property
    def state(self):
        return self.powered, self.pressed

    @property
    def bit(self):
        return int(self.pressed) if self.powered else None

    def reply(self):
        if len(self.seen) == 4:
            return Reaction("All four! With power you get 0 or 1. Without it, both readings are unknown.")
        if not self.powered:
            if self.pressed:
                return Reaction("The button is down, but there's no signal. What if you turn power on?", "?")
            return Reaction("That ? means no signal. Can you make the same button send a real 0?", "?")
        if self.pressed:
            return Reaction(f"Power on and button down. {self.pin} sends 1. Try lifting just the button.")
        return Reaction(f"Power on and button up. {self.pin} sends 0. A zero is a real signal.")

    def event(self, c, page, event):
        if page != 1 or (action := choose(event, CONTROLS, CONTACTS)) is None:
            return False
        if action == 0:
            self.powered = not self.powered
        else:
            self.pressed = not self.pressed
        self.moved = action
        self.changed = c.animation_time
        self.seen.add(self.state)
        c.press(CONTROLS[action].center)
        return True

    def draw(self, c, page, age):
        if page != 1:
            self.changed = None
            return False
        elapsed = None if c.reduced_motion or self.changed is None else c.animation_time - self.changed
        c.box((109, 75, 1062, 489), DEEP, MINT)
        c.box((117, 83, 1046, 473), SEA, EDGE)
        c.text(f"Can {self.pin} send a bit?", 147, 114, 22, SUN, True)
        c.text("Practice only  /  Your board stays put", 739, 114, 20, WHITE)
        c.box((141, 155, 999, 3), EDGE)
        for x, title in ((290, "Power"), (640, f"Button {self.pin}"), (990, "Signal")):
            c.box((x - 145, 174, 290, 260), DEEP, EDGE)
            center(c, title, (x, 197), 21, FOAM, True)
        self._source(c, elapsed)
        self._cap(c, elapsed)
        self._signal(c, elapsed)
        labels = ("Turn off" if self.powered else "Turn on", "Release" if self.pressed else "Press")
        for n, (rect, title) in enumerate(zip(CONTROLS, labels, strict=True)):
            picture = "bolt" if n == 0 else "up" if self.pressed else "down"
            draw_choice(c, rect, n + 1, title, GOLD if n == 0 else MINT, contact=CONTACTS[n], picture=picture)
        self._record(c)
        return True

    def _source(self, c, elapsed):
        # The visible break is between the +5 V source and the power pin.
        c.box((170, 255, 98, 62), "#742f42", SUPPLY)
        center(c, "+5 V", (219, 286), 20, WHITE, True)
        # Contact and output change together. Never show a driven bit across an open gap.
        tip = (394, 286) if self.powered else (377, 237)
        pg.draw.line(c.screen, SUPPLY, (268, 286), (305, 286), 7)
        pg.draw.line(c.screen, SUN, (305, 286), tip, 7)
        color = SUPPLY if self.powered else EDGE
        lead = ((394, 286), (584, 286))
        pg.draw.line(c.screen, color, *lead, 7)
        for x in (305, 394):
            pg.draw.circle(c.screen, DEEP, (x, 286), 11)
            pg.draw.circle(c.screen, WHITE, (x, 286), 8, 3)
        if self.moved == 0 and elapsed is not None and elapsed < .16:
            pg.draw.circle(c.screen, SUN, (394, 286), 13 + round(44 * elapsed), 2)
        if self.powered and self.moved == 0 and elapsed is not None and .16 <= elapsed < .39:
            moving_bit(c.screen, lead, 1, (elapsed - .16) / .23, inset=12, size=7)
        center(c, self.power, (465, 258), 21, WHITE, True)
        center(c, "ON" if self.powered else "OFF", (290, 338), 22, MINT if self.powered else GOLD, True)

    def _cap(self, c, elapsed):
        depth = 2 * int(self.pressed)
        if self.moved == 1 and elapsed is not None and elapsed < .14:
            depth = round(2 - depth + (2 * depth - 2) * elapsed / .14)
        cap = pg.Surface((54, 18), pg.SRCALPHA)
        switches(cap, (self.pressed,), self.powered, (depth,))
        face = pg.transform.scale_by(cap.subsurface((19, 0, 16, 18)), 7)
        c.screen.blit(face, (584, 207))
        center(c, "Down" if self.pressed else "Up", (640, 346), 24, WHITE)

    def _signal(self, c, elapsed):
        value = self.bit
        color = TRACE[value]
        path = ((696, 286), (921, 286))
        if value is None:
            for x in range(696, 918, 21):
                c.box((x, 283, 12, 6), EDGE)
        else:
            pg.draw.line(c.screen, color, *path, 6)
            start = .39 if self.moved == 0 else .14
            if elapsed is not None and start <= elapsed < start + .34:
                moving_bit(c.screen, path, value, (elapsed - start) / .34, size=8)
        center(c, self.pin, (815, 258), 22, WHITE, True)
        c.box((919, 226, 142, 119), SEA, color)
        center(c, "?" if value is None else str(value), (990, 286), 47, color, True)
        label = {None: "No signal", 0: "Low   ·   0 V", 1: "High   ·   5 V"}[value]
        center(c, label, (990, 390), 24, WHITE)

    def _record(self, c):
        center(c, "Try all four", (240, 475), 26, WHITE)
        center(c, f"{len(self.seen)} / 4", (240, 513), 20, SUN, True)
        for i in range(4):
            on, down = state = (bool(i // 2), bool(i % 2))
            x = 346 + i * 199
            c.box((x, 454, 185, 78), TILE if state == self.state else DEEP, SUN if state == self.state else EDGE)
            center(c, "Power on" if on else "Power off", (x + 68, 476), 24, FOAM)
            center(c, "Down" if down else "Up", (x + 68, 508), 25, WHITE)
            if state in self.seen:
                value = int(down) if on else None
                center(c, "?" if value is None else str(value), (x + 154, 494), 26, TRACE[value], True)
            else:
                c.box((x + 142, 492, 24, 4), EDGE)
