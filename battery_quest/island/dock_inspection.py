"""Compare and repair a powered dock controller on an isolated lesson circuit."""

from dataclasses import replace
from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, MUTED, RED, TILE, WHITE
from battery_quest.common.menu_motion import ease
from battery_quest.common.wiring import normalized_wire
from battery_quest.island import lesson_zoom
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_choices import MODIFIERS
from battery_quest.island.island_circuit import Circuit, pin_holes
from battery_quest.island.island_parts import pixel_part


TWO_KEYS = 8
ENTRY = pg.Rect(310, 626, 238, 64)
LARGE_ENTRY = pg.Rect(478, 714, 238, 64)
SWITCHES = (pg.Rect(44, 124, 250, 66), pg.Rect(314, 124, 250, 66))
ACTION = pg.Rect(907, 124, 329, 66)
FITS = (pg.Rect(44, 619, 270, 64), pg.Rect(330, 619, 266, 64))
VIEW = pg.Rect(44, 700, 292, 64)
RETRY = pg.Rect(895, 700, 163, 64)
BACK = pg.Rect(1073, 700, 163, 64)
REFERENCE = pg.Rect(44, 211, 574, 349)
DOCK = pg.Rect(662, 211, 574, 349)
CONTROLLERS = ("AND", "OR")
HIGH, LOW = "#eebf5b", "#77b7eb"
DOOR_STATES = {"0": "Locked", "1": "Open", "?": "Unknown", "!": "Unsafe"}


def entry_rect(example):
    """Offer the inspection only on the regular lesson's final page."""
    if example.index == TWO_KEYS and example.step == example.last_step:
        return LARGE_ENTRY if example.controls is lesson_zoom.LARGE else ENTRY


class DockInspection:
    """Playable stand-alone circuit state and controls. The live board stays in the lesson."""

    def __init__(self, level):
        self.lamp = next(module for module in level.modules if module.led)
        self.resistor = next(module for module in level.modules if module.ohms)
        reference = next(module for module in level.modules if module.op == "AND")
        pins = pin_holes(level, range(len(level.modules)))
        links = (("A", "P1"), ("B", "P2"), ("P", "L"), ("K", "R1"), ("R2", "-"),
                 ("PWR", "+"), ("P+", "+"), ("P-", "-"))
        wires = tuple(normalized_wire(pins[a], pins[b]) for a, b in links)
        alternative = replace(reference, label="OR", op="OR")
        faulty = replace(level, modules=tuple(alternative if part is reference else part for part in level.modules))
        self.circuits = {"AND": Circuit(level, pins, wires), "OR": Circuit(faulty, pins, wires)}
        self.reset()

    def reset(self):
        self.bits = 0
        self.tests = set()
        self.difference = None
        self.fitted = None
        self.verified = ()
        self.show_results = False
        self.feedback = ""
        self.focus = None
        self.stage_drawn = None
        self.revealed_at = None

    @property
    def stage(self):
        if self.verified and all(row.passed for row in self.verified):
            return "complete"
        return "inspect" if self.difference is None else "repair"

    def switch(self, bit):
        self.bits ^= bit
        if self.stage == "inspect":
            self.feedback = ""

    def test(self, now):
        dock = self.circuits["OR"].rows[self.bits]
        if dock.inputs in self.tests:
            self.feedback = f"{inputs(dock.inputs)} was already tested."
            return
        self.tests.add(dock.inputs)
        expected = self.circuits["AND"].rows[self.bits]
        if dock.actual in ("0", "1") and expected.actual in ("0", "1"):
            if dock.actual != expected.actual:
                self.difference = dock, expected
                self.revealed_at = now
                self.feedback = ""
            else:
                self.feedback = f"{inputs(dock.inputs)} matched."
        else:
            self.feedback = f"{inputs(dock.inputs)} had no definite result."

    def fit(self, kind):
        if self.fitted != kind:
            self.fitted = kind
            self.verified = ()
            self.show_results = False

    def verify(self):
        self.verified = tuple(self.circuits[self.fitted].rows)
        self.show_results = True

    def toggle_view(self):
        if self.verified:
            self.show_results = not self.show_results

    def select_row(self, index):
        """Set the live switches from a visible verification row."""
        if self.show_results and self.verified:
            self.bits = index

    def event(self, game, event):
        """Only painted controls receive a shortcut, click or keyboard focus."""
        c = game.c
        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            if self.stage_drawn == self.stage or BACK.collidepoint(event.pos):
                self.focus = None
                c.hit(event.pos)
        if event.type != pg.KEYDOWN or getattr(event, "repeat", False):
            return
        mod = getattr(event, "mod", 0)
        if mod & (MODIFIERS & ~pg.KMOD_SHIFT):
            return
        if event.key == pg.K_ESCAPE and not mod & pg.KMOD_SHIFT:
            game.back()
            return
        if self.stage_drawn != self.stage or not c.targets:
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
        shortcuts = {pg.K_a: SWITCHES[0], pg.K_b: SWITCHES[1], pg.K_r: RETRY,
                     pg.K_v: VIEW,
                     pg.K_1: FITS[0], pg.K_KP1: FITS[0], pg.K_2: FITS[1], pg.K_KP2: FITS[1],
                     pg.K_RETURN: ACTION, pg.K_KP_ENTER: ACTION}
        rect = tuple(shortcuts.get(event.key, ()))
        if self.focus is not None and event.key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE):
            rect = self.focus
        if rect in targets:
            self.focus = None
            c.press(pg.Rect(rect).center)
            targets[rect]()

    def draw(self, game):
        c = game.c
        self.stage_drawn = self.stage
        c.box((0, 0, 1280, 103), SEA)
        c.text("DOCK INSPECTION", 44, 17, 27, SUN, True)
        c.text("The dock should open only when both keys are on.", 44, 60, 27)
        for rect, key, bit in zip(SWITCHES, "AB", (2, 1), strict=True):
            on = bool(self.bits & bit)
            c.game_button(rect, f"{key}  {'ON' if on else 'OFF'}", partial(self.switch, bit),
                          MINT if on else TILE, INK if on else WHITE, shortcut=key)
        if self.stage_drawn == "inspect":
            center(c, "Find a setting where", (736, 143), 24, FOAM)
            center(c, "the doors disagree.", (736, 169), 24, FOAM)
            c.game_button(ACTION, "Test", lambda: self.test(c.animation_time), MINT, INK, shortcut="Enter")
        elif self.stage_drawn == "complete":
            c.box(ACTION, SEA, EDGE)
            center(c, "4 / 4  VERIFIED", ACTION.center, 20, MINT, True)
        elif self.fitted:
            c.game_button(ACTION, "Verify all four", self.verify, MINT, INK, shortcut="Enter")
        else:
            c.box(ACTION, SEA, EDGE)
            center(c, "Verify all four", ACTION.center, 24, MUTED)

        if self.show_results:
            self.draw_results(c)
        else:
            self.draw_cabinet(c, REFERENCE, "Reference door", "AND", covered=True)
            self.draw_cabinet(c, DOCK, "Dock door", self.fitted or "OR", covered=self.difference is None)
        if self.difference is None:
            c.text(self.feedback, 44, 574, 25, FOAM)
        elif self.stage_drawn == "complete":
            c.text(f"Dock ready. {self.fitted} installed.", 44, 576, 26, MINT)
        else:
            dock, reference = self.difference
            text = (f"Recorded difference   {inputs(dock.inputs)}   ·   "
                    f"Reference {DOOR_STATES[reference.actual].lower()} / dock {DOOR_STATES[dock.actual].lower()}")
            c.text(text, 44, 574, 25, GOLD)
            for i, (rect, kind) in enumerate(zip(FITS, CONTROLLERS, strict=True), 1):
                c.game_button(rect, f"Fit {kind}", partial(self.fit, kind), TILE,
                              active=self.fitted == kind, shortcut=str(i))
            if self.verified:
                passed = sum(row.passed for row in self.verified)
                c.text(f"{passed} of 4 matched", 627, 638, 27, RED)
            elif self.fitted:
                c.text(f"{self.fitted} fitted", 627, 638, 27, MINT)
        if self.verified:
            view = "Live doors" if self.show_results else "Test results"
            c.game_button(VIEW, view, self.toggle_view, TILE, shortcut="V")
        c.game_button(RETRY, "Retry", self.reset, TILE, shortcut="R")
        c.game_button(BACK, "Back", game.back, TILE, shortcut="Esc")
        if self.focus is not None and any(tuple(rect) == self.focus for rect, _ in c.targets):
            pg.draw.rect(c.screen, GOLD, pg.Rect(self.focus).inflate(8, 8), 3)

    def draw_cabinet(self, c, rect, title, kind, *, covered):
        frame(c, rect, title)
        reading = self.circuits[kind].rows[self.bits]
        x, y = rect.topleft
        chip = pg.Rect(x + 132, y + 91, 216, 146)
        c.box(chip, "#30465e", "#7898ac")
        c.box((chip.x + 3, chip.y + 4, chip.width - 6, 29), "#3f556f")
        if rect == DOCK and self.revealed_at is not None and not c.reduced_motion:
            amount = 1 - ease(c.animation_time - self.revealed_at, .24)
            if amount > 0:
                pg.draw.rect(c.screen, GOLD, chip.inflate(round(12 * amount), round(12 * amount)), 3)
        center(c, "Covered" if covered else kind, (chip.centerx, chip.y + 53), 28)
        c.text("+ 5 V", chip.x + 16, chip.bottom - 36, 24, HIGH)
        c.text("− 0 V", chip.right - 88, chip.bottom - 36, 24, LOW)
        power = (chip.x + 47, chip.top)
        pg.draw.lines(c.screen, "#dd7c78", False, [(x + 68, y + 74), (power[0], y + 74), power], 4)
        pg.draw.circle(c.screen, "#dd7c78", power, 5)
        for i, (key, bit) in enumerate(zip("AB", (2, 1), strict=True)):
            row_y = y + 142 + 40 * i
            ink = HIGH if self.bits & bit else LOW
            pg.draw.line(c.screen, ink, (x + 59, row_y), (chip.left, row_y), 5)
            pg.draw.circle(c.screen, ink, (x + 57, row_y), 6)
            c.text(key, x + 24, row_y - 15, 26)
        lamp_x, lamp_y = x + 454, y + 159
        lit = self.lamp.pins[0] in reading.lit
        ink = HIGH if lit else LOW
        pg.draw.line(c.screen, ink, (chip.right, lamp_y), (lamp_x - 39, lamp_y), 5)
        pg.draw.circle(c.screen, ink, (chip.right, lamp_y), 6)
        ground, path_y = (chip.right - 54, chip.bottom), y + 246
        turn = x + 527
        pg.draw.lines(c.screen, LOW, False, [(lamp_x + 40, lamp_y), (turn, lamp_y), (turn, path_y),
                                            (ground[0], path_y), ground], 4)
        pg.draw.circle(c.screen, LOW, ground, 5)
        lamp = pixel_part(self.lamp, (lit,), 3)
        c.screen.blit(lamp, lamp.get_rect(center=(lamp_x, lamp_y - 3)))
        resistor = pixel_part(self.resistor, scale=2)
        c.screen.blit(resistor, resistor.get_rect(center=(lamp_x, path_y)))
        center(c, DOOR_STATES[reading.actual], (lamp_x, y + 300), 30, MINT if lit else WHITE)

    def draw_results(self, c):
        frame(c, REFERENCE.union(DOCK), "Verification")
        columns = ((129, "Keys"), (424, "Reference door"), (706, "Dock door"), (1001, "Result"))
        for x, label in columns:
            c.text(label, x, 278, 28, FOAM)
        for i, row in enumerate(self.verified):
            y = 320 + i * 51
            rect = pg.Rect(80, y, 1113, 46)
            border = WHITE if rect.collidepoint(c.pointer) else EDGE
            c.box(rect, TILE if i % 2 == 0 else SEA, GOLD if i == self.bits else border)
            c.targets.append((rect, partial(self.select_row, i)))
            labels = (inputs(row.inputs), DOOR_STATES[row.target], DOOR_STATES[row.actual])
            for (x, _), label in zip(columns[:3], labels, strict=True):
                c.text(label, x, y + 8, 26)
            c.text("Matches" if row.passed else "Different", columns[-1][0], y + 8, 26,
                   MINT if row.passed else RED)


def inputs(bits):
    return f"A {bits[0]}   B {bits[1]}"


def frame(c, rect, title):
    c.box(rect, DEEP, EDGE)
    c.box((rect.x + 1, rect.y + 1, rect.w - 2, 49), SEA)
    c.text(title, rect.x + 18, rect.y + 13, 22, SUN, True)
