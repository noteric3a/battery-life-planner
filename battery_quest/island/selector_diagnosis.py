"""Test and repair an isolated copy of the selector before signing off the relay."""

from functools import partial
from random import choice
from typing import NamedTuple

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, MINT, MUTED, TILE, WHITE
from battery_quest.island import selector_board
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_choices import MODIFIERS
from battery_quest.island.island_parts import pixel_part


SWITCHES = tuple(pg.Rect(44 + index * 233, 151, 211, 63) for index in range(3))
ACTION = pg.Rect(908, 151, 328, 63)
LAMPS = (pg.Rect(44, 268, 574, 252), pg.Rect(662, 268, 574, 252))
REPAIRS = (pg.Rect(44, 626, 276, 62), pg.Rect(336, 626, 276, 62))
HELP = pg.Rect(44, 707, 219, 53)
BACK = pg.Rect(1010, 707, 226, 53)
VALUES = {"0": "0 · Off", "1": "1 · On"}


class Reading(NamedTuple):
    inputs: str
    reference: str
    relay: str


class SelectorDiagnosis:
    """Let an informative experiment unlock a real supply-safe repair."""

    def __init__(self, level):
        self.reference = selector_board.service_circuit(level)
        self.faults = {pin: selector_board.service_circuit(level, pin) for pin in "AB"}
        self.fault = choice(tuple(self.faults))
        self.lamp = next(part for part in level.modules if part.led)
        self.inputs = 0
        self.last = None
        self.informative = False
        self.fitted = None
        self.verified = None
        self.note = ""
        self.help = False
        self.sampled_at = None
        self.drawn = None
        self.focus = None

    @property
    def done(self):
        return self.verified == len(self.reference.rows)

    @property
    def phase(self):
        if self.done:
            return "finish"
        if self.fitted is not None:
            return "verify"
        return "repair" if self.informative else "test"

    @property
    def relay(self):
        return self.reference if self.fitted == self.fault else self.faults[self.fault]

    def switch(self, index):
        self.inputs ^= 4 >> index

    def record(self, index, now):
        expected, actual = self.reference.rows[index], self.relay.rows[index]
        self.last = Reading(expected.inputs, expected.actual, actual.actual)
        self.sampled_at = now

    def test(self, now):
        self.record(self.inputs, now)
        a, b = (self.faults[pin].rows[self.inputs].actual for pin in "AB")
        if a in VALUES and b in VALUES and a != b:
            self.informative = True
            self.note = (
                "Both lamps lit. The selected lead carried its signal."
                if self.last.reference == self.last.relay
                else "The reference lit. The relay stayed dark on that setting."
            )
        else:
            self.note = "Both faults give the same reading here. Try another setting."

    def fit(self, pin):
        if self.informative and not self.done and self.fitted != pin:
            self.fitted = pin
            self.verified = None
            self.note = f"{pin} reconnected. Verify every setting."

    def verify(self, now):
        if self.fitted is None:
            return
        expected, actual = self.reference.rows, self.relay.rows
        mismatches = [index for index, (a, b) in enumerate(zip(expected, actual, strict=True))
                      if a.actual not in VALUES or a.actual != b.actual or not b.passed]
        self.verified = len(expected) - len(mismatches)
        if mismatches:
            self.inputs = mismatches[0]
            self.record(self.inputs, now)
            self.note = f"{self.verified} of {len(expected)} matched. The lamps still disagree on the setting shown."
        else:
            self.record(self.inputs, now)
            self.note = f"All {len(expected)} settings match. The relay is ready."

    def key_help(self):
        self.help = not self.help

    def event(self, game, event):
        """Keep Check, Verify and Finish on the controls that were actually painted."""
        c = game.c
        if self.drawn != self.phase or not c.targets:
            return
        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            self.focus = None
            c.hit(event.pos)
            return
        if event.type != pg.KEYDOWN or getattr(event, "repeat", False):
            return
        mod = getattr(event, "mod", 0)
        if mod & (MODIFIERS & ~pg.KMOD_SHIFT):
            return
        targets = {tuple(rect): action for rect, action in c.targets}
        if event.key == pg.K_TAB:
            order = tuple(targets)
            direction = -1 if mod & pg.KMOD_SHIFT else 1
            current = order.index(self.focus) if self.focus in order else (-1 if direction == 1 else 0)
            self.focus = order[(current + direction) % len(order)]
            return
        if mod & pg.KMOD_SHIFT:
            return
        code = {pg.K_KP1: pg.K_1, pg.K_KP2: pg.K_2, pg.K_KP3: pg.K_3,
                pg.K_KP4: pg.K_4, pg.K_KP5: pg.K_5, pg.K_KP_ENTER: pg.K_RETURN}.get(event.key, event.key)
        shortcut = {pg.K_1: SWITCHES[0], pg.K_2: SWITCHES[1], pg.K_3: SWITCHES[2],
                    pg.K_4: REPAIRS[0], pg.K_5: REPAIRS[1], pg.K_h: HELP,
                    pg.K_ESCAPE: BACK, pg.K_RETURN: ACTION}.get(code)
        target = self.focus if self.focus and code in (pg.K_RETURN, pg.K_SPACE) else tuple(shortcut or ())
        if target in targets:
            self.focus = None
            c.press(pg.Rect(target).center)
            targets[target]()

    def draw(self, game):
        c = game.c
        self.drawn = self.phase
        c.box((0, 0, 1280, 115), SEA)
        c.text("SELECTOR REPAIR", 44, 23, 27, SUN, True)
        board_text.show(c, (44, 66, 1175, 32),
                        "One input lead is stuck at 0. Test the relay to find which one.", FOAM, 28)
        for index, (rect, name) in enumerate(zip(SWITCHES, ("Input A", "Input B", "Selector C"), strict=True)):
            high = bool(self.inputs & (4 >> index))
            c.game_button(rect, f"{name} = {int(high)}", partial(self.switch, index),
                          MINT if high else TILE, INK if high else WHITE, shortcut=str(index + 1))
        name, action = {
            "test": ("Test", partial(self.test, c.animation_time)),
            "repair": ("Test again", partial(self.test, c.animation_time)),
            "verify": ("Verify all eight", partial(self.verify, c.animation_time)),
            "finish": ("Finish level", game.complete),
        }[self.phase]
        c.game_button(ACTION, name, action, MINT, INK, shortcut="Enter", primary=True)
        setup = "Last test" if self.last else "Choose a switch setting, then Test."
        if self.last:
            setup += "  ·  " + "   ".join(f"{pin}={bit}" for pin, bit in zip("ABC", self.last.inputs, strict=True))
        center(c, setup, (640, 242), 24, FOAM)
        for rect, title, value in zip(LAMPS, ("Reference lamp", "Relay lamp"),
                                      self.last[1:] if self.last else (None, None), strict=True):
            self.draw_lamp(c, rect, title, value)
        color = MINT if self.done else GOLD if self.informative else FOAM
        board_text.show(c, (44, 535, 1192, 65), self.note, color, 28, rows=2)
        if self.informative and not self.done:
            for index, (rect, pin) in enumerate(zip(REPAIRS, "AB", strict=True), 4):
                c.game_button(rect, f"Reconnect {pin}", partial(self.fit, pin), TILE,
                              active=self.fitted == pin, shortcut=str(index), picture="tools")
        c.game_button(HELP, "Hide selector key" if self.help else "Selector key", self.key_help,
                      TILE, shortcut="H", picture="book")
        if self.help:
            board_text.show(c, (285, 704, 704, 56),
                            "C = 0 copies A.     C = 1 copies B.", MINT, 28)
        c.game_button(BACK, "Back to selector", game.back, TILE, shortcut="Esc", picture="back")
        if self.focus is not None and any(tuple(rect) == self.focus for rect, _ in c.targets):
            pg.draw.rect(c.screen, GOLD, pg.Rect(self.focus).inflate(8, 8), 3)

    def draw_lamp(self, c, rect, title, value):
        c.box(rect, SEA, EDGE)
        center(c, title, (rect.centerx, rect.y + 38), 28, WHITE)
        on = value == "1"
        select = int(self.last.inputs[-1]) if self.last else 0
        image = pixel_part(self.lamp, (on, 0, select), 4)
        sprite = image.get_rect(center=(rect.centerx, rect.y + 125))
        if self.sampled_at is not None and not c.reduced_motion:
            age = (c.animation_time - self.sampled_at) / .35
            if 0 <= age < 1:
                pg.draw.rect(c.screen, GOLD, sprite.inflate(round(12 + 20 * age), round(12 + 20 * age)), 2)
        c.screen.blit(image, sprite)
        tint = MINT if on else FOAM if value in VALUES else MUTED
        label = "Untested" if value is None else VALUES.get(value, "No signal")
        center(c, label, (rect.centerx, rect.bottom - 36), 29, tint)
