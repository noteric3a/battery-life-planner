"""Synchronize an ideal edge-counted camera trigger with a dock inspection clock."""

from dataclasses import dataclass
from functools import partial
from random import randrange

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, MINT, MUTED, WHITE
from battery_quest.island.island_art import FOAM, SUN, center
from battery_quest.island.island_choices import MODIFIERS
from battery_quest.meter_bay import triple_t
from battery_quest.meter_bay.rooftop import CYAN, EDGE, NIGHT, PANEL

LEVEL = 17
SLOTS = 12
RATES = (1, 2, 3, 4)
X0, GRID_STEP = 337, 72
ROW_INPUT, ROW_TARGET, ROW_PHOTOS = 236, 335, 446
TARGET = pg.Rect(X0 - 30, 290, SLOTS * GRID_STEP + 60, 87)
READINGS = pg.Rect(28, 22, 183, 48)
MAP = pg.Rect(1021, 22, 189, 48)
DIAL = tuple(pg.Rect(41 + i * 193, 572, 175, 53) for i in range(4))
TEST = pg.Rect(858, 572, 374, 53)
RESET = pg.Rect(41, 699, 228, 52)
HELP = pg.Rect(291, 699, 228, 52)
FINISH = pg.Rect(958, 699, 274, 52)
KEYS = {pg.K_ESCAPE: READINGS, pg.K_m: MAP, pg.K_h: HELP, pg.K_r: RESET,
        pg.K_KP_ENTER: TEST, pg.K_RETURN: TEST, pg.K_f: FINISH,
        **dict(zip((pg.K_1, pg.K_2, pg.K_3, pg.K_4), DIAL, strict=True)),
        **dict(zip((pg.K_KP1, pg.K_KP2, pg.K_KP3, pg.K_KP4), DIAL, strict=True))}


@dataclass(frozen=True)
class Job:
    tick_ms: float
    first_edge: int
    interval: int

    @property
    def edges(self):
        return tuple(range(self.first_edge, SLOTS + 1))

    @property
    def target(self):
        return self.edges[::self.interval]


JOBS = (Job(1.0, 1, 3), Job(.5, 2, 4), Job(.5, 0, 2))


def valid_slot(value):
    return type(value) is int and 0 <= value <= SLOTS


class CargoCamera:
    """Compare a recorded output pulse train with the marked target flashes."""

    def __init__(self, job=None):
        self.job = randrange(len(JOBS)) if job is None else job
        self.ratio = 1
        self.cursor = 0
        self.marks = ()
        self.last_test = None
        self.tested_at = None
        self.help = False
        self.drawn = None

    @property
    def plan(self):
        return JOBS[self.job]

    @property
    def phase(self):
        return self.ratio, self.marks, self.last_test, self.help

    @property
    def measured(self):
        if len(self.marks) != 2:
            return False
        left, right = sorted(self.marks)
        return left in self.plan.target and right in self.plan.target and right - left == self.plan.interval

    @property
    def last_capture(self):
        # The first edge triggers one photo. The counter then waits N input edges.
        return () if self.last_test is None else self.plan.edges[::self.last_test]

    @property
    def ready(self):
        return self.measured and self.last_test == self.ratio and self.last_capture == self.plan.target

    def mark(self, slot):
        self.cursor = slot
        if len(self.marks) != 1:
            self.marks = (slot,)
        elif self.marks != (slot,):
            self.marks = (*self.marks, slot)

    def clear(self):
        self.marks = ()

    def select(self, ratio):
        self.ratio = ratio

    def test(self, now):
        self.last_test = self.ratio
        self.tested_at = now

    def toggle_help(self):
        self.help = not self.help

    def capture(self):
        return {"job": self.job, "ratio": self.ratio, "cursor": self.cursor,
                "marks": self.marks, "last_test": self.last_test}

    @classmethod
    def from_record(cls, value):
        if not isinstance(value, dict):
            return None
        job, ratio, cursor, marks, tested = (value.get(key) for key in (
            "job", "ratio", "cursor", "marks", "last_test",
        ))
        if type(job) is not int or not 0 <= job < len(JOBS) or type(ratio) is not int or ratio not in RATES:
            return None
        camera = cls(job)
        camera.ratio = ratio
        if valid_slot(cursor):
            camera.cursor = cursor
        if (isinstance(marks, (tuple, list)) and len(marks) <= 2 and all(map(valid_slot, marks))
                and len(set(marks)) == len(marks)):
            camera.marks = tuple(marks)
        if type(tested) is int and tested in RATES:
            camera.last_test = tested
        return camera

    def next_step(self):
        if self.ready:
            return "Choose Finish level to sign off."
        if len(self.marks) == 2 and not self.measured:
            if not all(mark in self.plan.target for mark in self.marks):
                return "A mark is between flashes. Try two marks on the target flashes."
            return "A target flash falls between those marks. Try a shorter span."
        if self.last_test is not None and self.last_test != self.ratio:
            return "Rate changed. Test this setting."
        if self.last_capture and self.last_capture != self.plan.target:
            return "Matching one flash can hide extra or missed photos."
        if self.measured:
            return "One repeat measured. Set how many sensor ticks the camera waits."
        return "Mark one repeat on the target row. Then match the camera to that timing."

    def event(self, bay, event):
        c = bay.c
        if event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN):
            bay.game.pointer = event.pos
        if bay.game.drawn_mode != "bay" or self.drawn != self.phase or not c.targets:
            return
        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            if TARGET.collidepoint(event.pos):
                self.mark(min(SLOTS, max(0, round((event.pos[0] - X0) / GRID_STEP))))
            else:
                c.hit(event.pos)
            c.targets.clear()
        elif (event.type == pg.KEYDOWN and not getattr(event, "repeat", False)
              and not getattr(event, "mod", 0) & MODIFIERS):
            key = event.key
            if key in (pg.K_LEFT, pg.K_RIGHT):
                self.cursor = max(0, min(SLOTS, self.cursor + (-1 if key == pg.K_LEFT else 1)))
            elif key == pg.K_SPACE:
                self.mark(self.cursor)
            elif rect := KEYS.get(key):
                c.hit(rect.center)
            else:
                return
            c.targets.clear()

    def draw(self, bay):
        c = bay.c
        self.drawn = self.phase
        c.screen.fill(NIGHT)
        c.game_button(READINGS, "Readings", bay.review, shortcut="Esc", picture="back")
        c.game_button(MAP, "Map", bay.leave, shortcut="M", picture="map")
        c.text("TIME THE CARGO CAMERA", 238, 30, 29, SUN, True)
        self.draw_camera(c)
        board_text.show(c, (41, 88, 1135, 43),
                        "Measure the gap between target flashes. Then set the camera to match.", FOAM, 25)
        self.draw_timeline(c)
        for box, ratio in zip(DIAL, RATES, strict=True):
            label = "Every tick" if ratio == 1 else f"Every {ratio} ticks"
            c.game_button(box, label, partial(self.select, ratio), active=ratio == self.ratio, shortcut=str(ratio))
        c.game_button(TEST, "Test camera", partial(self.test, c.animation_time),
                      MINT, INK, picture="bolt", shortcut="Enter")
        c.game_button(RESET, "Clear marks", self.clear, shortcut="R")
        c.game_button(HELP, "Hide hint" if self.help else "Ask Triple T", self.toggle_help,
                      picture="book", shortcut="H")
        board_text.show(c, (41, 645, 1190, 43), self.next_step(), FOAM, 25)
        if self.help:
            triple_t.portrait(c, 551, 757, 55, bay.game.now, pointing=True)
            board_text.show(c, (588, 694, 348, 59),
                            "Look for the very next flash. Does the camera also fire between flashes?", SUN, 21, rows=2)
        if self.ready:
            c.game_button(FINISH, "Finish level", bay.finish_camera, MINT, INK, shortcut="F", primary=True)

    @staticmethod
    def x(slot):
        return X0 + slot * GRID_STEP

    def draw_camera(self, c):
        x, y = 861, 22
        c.box((x + 9, y + 7, 110, 43), "#0b182e")
        c.box((x, y + 4, 110, 40), "#36577c", CYAN)
        c.box((x + 10, y, 38, 9), "#476f94")
        c.box((x + 13, y + 12, 21, 12), "#142b4b", EDGE)
        c.box((x + 17, y + 15, 8, 4), MINT if self.ready else CYAN)
        c.box((x + 62, y + 8, 48, 31), "#112139", "#7faecc")
        c.box((x + 70, y + 12, 26, 23), "#192b48", EDGE)
        c.box((x + 75, y + 16, 13, 10), "#4c7ba2")
        c.box((x + 77, y + 17, 5, 4), FOAM)
        if self.ready:
            c.box((x + 44, y + 20, 9, 9), MINT)

    def draw_timeline(self, c):
        c.box((31, 144, 1219, 411), PANEL, EDGE)
        center(c, "Time (ms)", (159, 169), 23, FOAM)
        for slot in range(SLOTS + 1):
            x = self.x(slot)
            center(c, f"{slot * self.plan.tick_ms:g}", (x, 169), 21, FOAM)
            pg.draw.line(c.screen, EDGE, (x, 194), (x, 497))
        c.text("Sensor ticks", 56, 214, 28, CYAN)
        c.text("Target flashes", 56, 302, 28, GOLD)
        c.text("Camera photos", 56, 415, 28, MINT)
        c.text("Click, or Left / Right", 56, 340, 21, FOAM)
        c.text("Space marks", 56, 366, 21, FOAM)
        if self.last_test is not None:
            wording = "Tested every tick" if self.last_test == 1 else f"Tested every {self.last_test} ticks"
            c.text(wording, 56, 454, 22, FOAM)
        for edges, row, ink in ((self.plan.edges, ROW_INPUT, CYAN), (self.plan.target, ROW_TARGET, GOLD),
                                (self.last_capture, ROW_PHOTOS, MINT)):
            pg.draw.line(c.screen, EDGE, (self.x(0), row), (self.x(SLOTS), row), 2)
            for slot in edges:
                c.box((self.x(slot) - 4, row - 14, 8, 29), ink)
        self.draw_marks(c)
        if self.last_capture:
            self.draw_photo_results(c)

    def draw_marks(self, c):
        x = self.x(self.cursor)
        pg.draw.line(c.screen, WHITE, (x, ROW_TARGET - 31), (x, ROW_TARGET - 18), 2)
        for slot in self.marks:
            pg.draw.circle(c.screen, WHITE, (self.x(slot), ROW_TARGET), 16, 3)
        if len(self.marks) == 2:
            first, last = sorted(self.marks)
            x, end = self.x(first), self.x(last)
            ink = MINT if self.measured else GOLD
            pg.draw.lines(c.screen, ink, False, ((x, 359), (x, 369), (end, 369), (end, 359)), 4)
            center(c, f"{(last - first) * self.plan.tick_ms:g} ms", ((x + end) // 2, 392), 26, ink)

    def draw_photo_results(self, c):
        actual, target = set(self.last_capture), set(self.plan.target)
        extra, missed = actual - target, target - actual
        for slot in extra:
            x = self.x(slot)
            pg.draw.line(c.screen, GOLD, (x - 10, 469), (x + 10, 489), 3)
            pg.draw.line(c.screen, GOLD, (x + 10, 469), (x - 10, 489), 3)
        for slot in missed:
            pg.draw.circle(c.screen, WHITE, (self.x(slot), 479), 9, 3)
        ink = MINT if actual == target else WHITE
        center(c, f"{len(actual & target)} matched    ·    {len(extra)} extra    ·    {len(missed)} missed",
               (758, 524), 25, MUTED if self.last_test != self.ratio else ink)
        if c.reduced_motion or self.tested_at is None or self.last_test != self.ratio:
            return
        age = c.animation_time - self.tested_at
        if 0 <= age < .65:
            slot = SLOTS * age / .65
            x = round(self.x(slot))
            pg.draw.line(c.screen, CYAN, (x, ROW_TARGET + 15), (x, ROW_PHOTOS + 16), 2)
            for pulse in self.last_capture:
                if 0 <= slot - pulse < .7:
                    pg.draw.circle(c.screen, MINT, (self.x(pulse), ROW_PHOTOS), 12, 2)
