"""Find one sampling edge that catches a distress pulse and rejects a test flash."""

from functools import partial
from random import randrange
from typing import NamedTuple

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, MINT, MUTED, TILE, WHITE
from battery_quest.island import island_dancer
from battery_quest.island.island_art import EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_choices import MODIFIERS
from battery_quest.island.island_parts import pixel_part
from battery_quest.island.island_trials import experiment_key, sample_memory


STOP = 40
WINDOWS = (
    ((0, 1, 1, 1, 0, 0), (0, 0, 0, 1, 1, 0)),
    ((0, 0, 1, 1, 1, 0), (0, 0, 0, 0, 1, 1)),
    ((0, 0, 0, 1, 1, 1), (0, 1, 1, 1, 0, 0)),
)
GOALS = ("1", "0")
START = 257
STEP = 102
SLOTS = tuple(pg.Rect(START + i * STEP + 5, 144, STEP - 10, 54) for i in range(6))
AFTER = START + len(SLOTS) * STEP
PASSES = (pg.Rect(29, 211, 1222, 181), pg.Rect(29, 406, 1222, 181))
ACTION = pg.Rect(936, 668, 315, 73)
BACK = pg.Rect(29, 695, 221, 56)
MAP = pg.Rect(263, 695, 156, 56)
HELP = pg.Rect(432, 695, 218, 56)


class Frame(NamedTuple):
    data: int | None
    stored: int
    lamp: str
    sampled: bool


def play_pass(rows, signal, edge):
    """Read a campaign truth table in A, Q0 order, changing Q on one edge."""
    stored = 0
    report = []
    for i, value in enumerate((*signal, 0)):
        before = rows[2 * value + stored]
        captured = sample_memory(before, ("Q0",)) if i == edge else None
        if captured is not None:
            stored = captured["Q0"]
        after = rows[2 * value + stored]
        report.append(Frame(before.levels.get("D0"), stored, after.actual[0], captured is not None))
    return tuple(report)


def valid_slot(value):
    return type(value) is int and 0 <= value < len(SLOTS)


class RescueClock:
    """Give both fresh runs the same clock time with the player's checked circuit."""

    def __init__(self, circuit, variant=None):
        self.key = experiment_key(circuit)
        self.rows = tuple(circuit.rows)
        self.lamp = next(part for part in circuit.lesson.modules if part.led)
        self.variant = randrange(len(WINDOWS)) if variant is None else variant
        self.slot = None
        self.tested = None
        self.report = None
        self.tested_at = None
        self.help = False
        self.confirmed = False
        self.painted = None

    @property
    def signals(self):
        return WINDOWS[self.variant]

    @property
    def phase(self):
        if self.tested is not None and self.slot == self.tested and self.passed:
            return "finish"
        return "test" if self.slot is not None else "choose"

    @property
    def passed(self):
        return bool(self.report and all(frames[self.tested].sampled and frames[-1].data == 0
                                        and frames[-1].lamp == target
                                        for frames, target in zip(self.report, GOALS, strict=True)))

    def same_board(self, circuit):
        return self.key is not None and self.key == experiment_key(circuit)

    def choose(self, slot):
        self.slot = slot

    def move(self, step):
        origin = self.slot if self.slot is not None else (-1 if step > 0 else len(SLOTS))
        self.choose((origin + step) % len(SLOTS))

    def test(self, game):
        """Never reuse a timing result on a circuit that no longer passed its checks."""
        if not self.slot_is_visible or not game.ready or not self.same_board(game.circuit):
            return
        if self.phase == "finish":
            self.confirmed = True
            game.complete()
            return
        if self.slot is not None:
            self.run(self.slot)
            self.tested_at = game.time

    @property
    def slot_is_visible(self):
        return self.painted == (self.phase, self.slot, self.tested)

    def run(self, slot):
        self.tested = slot
        self.report = tuple(play_pass(self.rows, signal, slot) for signal in self.signals)

    def capture(self, is_open):
        return {"case": self.variant, "slot": self.slot, "tested": self.tested, "open": is_open}

    @classmethod
    def restore(cls, circuit, data):
        if not isinstance(data, dict):
            return None
        variant = data.get("case")
        if type(variant) is not int or not 0 <= variant < len(WINDOWS):
            return None
        transfer = cls(circuit, variant)
        if valid_slot(data.get("slot")):
            transfer.slot = data["slot"]
        if valid_slot(data.get("tested")):
            transfer.run(data["tested"])
        return transfer

    def toggle_help(self):
        self.help = not self.help

    def event(self, game, event):
        if not self.slot_is_visible or not game.c.targets:
            return
        c = game.c
        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            c.hit(event.pos)
            return
        if event.type != pg.KEYDOWN or getattr(event, "repeat", False) or getattr(event, "mod", 0) & MODIFIERS:
            return
        key = event.key
        if key in (pg.K_LEFT, pg.K_RIGHT):
            self.move(1 if key == pg.K_RIGHT else -1)
            c.press(SLOTS[self.slot].center)
            return
        control = {
            **{key: rect for i, rect in enumerate(SLOTS) for key in (pg.K_1 + i, pg.K_KP1 + i)},
            pg.K_RETURN: ACTION, pg.K_KP_ENTER: ACTION, pg.K_ESCAPE: BACK, pg.K_m: MAP, pg.K_h: HELP,
        }.get(key)
        if control is not None:
            c.hit(control.center)

    def draw(self, game):
        c = game.c
        self.painted = self.phase, self.slot, self.tested
        c.box((0, 0, 1280, 128), SEA)
        c.text("RESCUE SIGNAL", 29, 26, 30, SUN, True)
        self.draw_goal(c)
        board_text.show(c, (29, 150, 210, 43), "Place one Tick", FOAM, 27)
        for i, rect in enumerate(SLOTS):
            c.game_button(rect, str(i + 1), partial(self.choose, i), active=self.slot == i)
        board_text.show(c, (AFTER + 7, 150, 131, 43), "After", FOAM, 24, centered=True)
        if self.tested is not None:
            board_text.show(c, (1015, 150, 229, 43), f"Last test · slot {self.tested + 1}", GOLD, 23, centered=True)
        for i, (rect, name) in enumerate(zip(PASSES, ("Distress pulse", "Test flash"), strict=True)):
            self.draw_pass(c, rect, name, i)
        c.box((29, 605, 896, 73), SEA, EDGE)
        self.draw_note(game)
        c.game_button(ACTION, "Finish level" if self.phase == "finish" else "Test timing",
                      partial(self.test, game), MINT, INK, primary=True, shortcut="Enter", muted=self.slot is None)
        c.game_button(BACK, "Back to board", game.back, TILE, shortcut="Esc", picture="back")
        c.game_button(MAP, "Map", game.show_map, TILE, shortcut="M", picture="map")
        c.game_button(HELP, "Hide clue" if self.help else "Ask the guide", self.toggle_help, shortcut="H", picture="book")

    def draw_goal(self, c):
        board_text.show(c, (29, 75, 1215, 41),
                        "Use the same Tick in both runs. Save the distress pulse and ignore the test flash.", WHITE, 28)

    def draw_pass(self, c, rect, name, index):
        c.box(rect, SEA, EDGE)
        c.box((AFTER, rect.y + 2, 138, rect.h - 4), "#153148")
        c.box((1007, rect.y + 11, 2, rect.h - 22), EDGE)
        board_text.show(c, (45, rect.y + 16, 193, 33), name, SUN, 25)
        center(c, "D0 · input", (127, rect.y + 73), 24, FOAM)
        center(c, "Q0 · saved", (127, rect.y + 138), 24, MINT)
        for i in range(len(SLOTS) + 1):
            c.box((START + i * STEP, rect.y + 14, 1, rect.h - 28), EDGE)
        if self.slot is not None:
            x = SLOTS[self.slot].centerx
            if self.slot == self.tested:
                c.box((x - 2, rect.y + 15, 4, rect.h - 28), "#71683b")
            else:
                for y in range(rect.y + 16, rect.bottom - 14, 14):
                    c.box((x - 2, y, 4, 7), "#6b8496")
        frames = self.report[index] if self.report else play_pass(self.rows, self.signals[index], None)
        self.draw_wave(c, rect.y + 55, (frame.data for frame in frames), FOAM)
        if self.report:
            self.draw_wave(c, rect.y + 120, (frame.stored for frame in frames), MINT, edge=self.tested)
            x = SLOTS[self.tested].centerx
            pg.draw.polygon(c.screen, GOLD, ((x, rect.y + 100), (x - 9, rect.y + 113), (x + 9, rect.y + 113)))
        else:
            board_text.show(c, (START + 16, rect.y + 120, 640, 38), "Ready for test", MUTED, 23)
        self.draw_lamp(c, rect, index, frames[-1].lamp if self.report else None)

    @staticmethod
    def draw_wave(c, y, values, color, *, edge=None):
        last = None
        for i, value in enumerate(values):
            x = START + i * STEP
            level = y + (28 if value == 0 else 0)
            end = x + (132 if i == len(SLOTS) else STEP)
            if value is None:
                center(c, "?", ((x + end) // 2, y + 16), 24, MUTED)
                last = None
                continue
            transition = x
            label_x = (x + end) // 2
            if i == edge and last is not None and last != level:
                transition = SLOTS[i].centerx
                pg.draw.line(c.screen, color, (x, last), (transition, last), 3)
                label_x = (transition + end) // 2
            if last is not None:
                pg.draw.line(c.screen, color, (transition, last), (transition, level), 3)
            pg.draw.line(c.screen, color, (transition, level), (end, level), 3)
            center(c, str(value), (label_x, level + (13 if value else -13)), 19, color)
            last = level

    def draw_lamp(self, c, rect, index, value):
        x = 1128
        expected = "ON" if GOALS[index] == "1" else "OFF"
        center(c, f"Goal: lamp {expected}", (x, rect.y + 33), 23, WHITE)
        image = pixel_part(self.lamp, (value == "1", 0, 0), 3)
        c.screen.blit(image, image.get_rect(center=(x, rect.y + 89)))
        actual = {"1": "Lit", "0": "Dark", "!": "Unsafe"}.get(value, "No signal" if value else "Untested")
        color = MINT if value == GOALS[index] else SUN if value else MUTED
        center(c, actual, (x, rect.y + 145), 27, color, True)

    def draw_note(self, game):
        c = game.c
        start = 48
        tested = f"Slot {self.tested + 1}. " if self.tested is not None else ""
        if self.help:
            island_dancer.portrait(c, 84, 676, 60, game.now, right=True)
            start = 144
            text = "Find a moment when the two signals differ. Which lamp should stay lit after the Tick?"
        elif self.report:
            readings = tuple(frames[-1].lamp for frames in self.report)
            text = tested + {
                ("0", "0"): "Neither lamp lit. That Tick missed the distress pulse.",
                ("1", "1"): "Both lamps lit. That Tick also caught the test flash.",
                ("0", "1"): "The test flash was saved. The distress lamp stayed dark.",
                ("1", "0"): "Both inputs ended at 0. Only the distress lamp stayed lit.",
            }.get(readings, "A lamp has no safe, driven result. Check the circuit.")
        else:
            text = "Both circuits start with Q0 = 0. Pick a slot and test the two runs."
        color = MINT if self.passed else FOAM
        board_text.show(c, (start, 613, 906 - start, 56), text, color, 26, rows=2)
        if self.tested_at is not None and not c.reduced_motion:
            t = (game.time - self.tested_at) / .46
            if 0 <= t < 1:
                rect = SLOTS[self.tested].inflate(round(6 + t * 17), round(6 + t * 17))
                pg.draw.rect(c.screen, GOLD, rect, 2, border_radius=3)
