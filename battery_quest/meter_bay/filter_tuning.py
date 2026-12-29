"""Tune a real RC output for two test signals after the worked scope readings."""

from dataclasses import dataclass
from functools import partial
from math import sin, tau
from random import randrange

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, MINT, MUTED, TILE, WHITE
from battery_quest.island.island_choices import MODIFIERS
from battery_quest.island.island_art import DEEP, FOAM, SUN, center
from battery_quest.meter_bay import triple_t
from battery_quest.meter_bay.bench_meter import measure
from battery_quest.meter_bay.rooftop import CYAN, EDGE, NIGHT, PANEL

LEVEL = 20
RESISTORS = (470, 1000, 2200, 4700)
CAPACITORS = (47, 100, 220, 470)  # nanofarads
START = (1, 1)
JOBS = ((100, 2000), (300, 4000))
SLOW_MIN, FAST_MAX = 3.60, 1.10  # peak-to-peak volts
WINDOW_SECONDS = .010
LIMIT = "#b1a3e5"

READINGS = pg.Rect(24, 22, 186, 51)
MAP = pg.Rect(1047, 22, 154, 51)
HELP = pg.Rect(24, 698, 211, 55)
TEST = pg.Rect(955, 696, 282, 58)
CARDS = tuple(pg.Rect(x, 156, 599, 248) for x in (29, 652))
PARTS = tuple(tuple(pg.Rect(x + 143 * i, 504, 129, 54) for i in range(4)) for x in (44, 667))
INPUT_KEYS = (
    (pg.K_1, pg.K_2, pg.K_3, pg.K_4, pg.K_5, pg.K_6, pg.K_7, pg.K_8),
    (pg.K_KP1, pg.K_KP2, pg.K_KP3, pg.K_KP4, pg.K_KP5, pg.K_KP6, pg.K_KP7, pg.K_KP8),
)


def signal(frequency, parts):
    """Use the scope's own complex network solver and an ideal 4 Vpp drive."""
    r, c = parts
    return measure("Scope", "B", "0", (("A", "B", RESISTORS[r]),), {"A": 2.5, "0": 0},
                   wave=("A", 2, frequency), capacitor=("B", "0", CAPACITORS[c] * 1e-9))


@dataclass(frozen=True)
class Result:
    slow: float
    fast: float

    @property
    def pass_signal(self):
        return self.slow >= SLOW_MIN

    @property
    def pass_noise(self):
        return self.fast <= FAST_MAX

    @property
    def ready(self):
        return self.pass_signal and self.pass_noise


def valid_parts(value):
    return (isinstance(value, (tuple, list)) and len(value) == 2
            and type(value[0]) is int and 0 <= value[0] < len(RESISTORS)
            and type(value[1]) is int and 0 <= value[1] < len(CAPACITORS))


class FilterTuning:
    """Keep installed component choices separate from the last measured pair."""

    def __init__(self, job=None):
        self.job = randrange(len(JOBS)) if job is None else job
        self.parts = START
        self.tested = None
        self.outputs = ()
        self.result = None
        self.help = False
        self.drawn = None
        self.tested_at = None

    @property
    def ready(self):
        return self.parts == self.tested and self.result is not None and self.result.ready

    @property
    def phase(self):
        return self.parts, self.tested, self.ready, self.help

    def select(self, group, index):
        self.parts = (index, self.parts[1]) if group == 0 else (self.parts[0], index)

    def read_parts(self, parts):
        self.tested = parts
        self.outputs = tuple(signal(frequency, parts) for frequency in JOBS[self.job])
        self.result = Result(*(2 * output.amplitude for output in self.outputs))

    def test(self, now):
        self.read_parts(self.parts)
        self.tested_at = now

    def capture(self):
        return {"job": self.job, "parts": self.parts, "tested": self.tested}

    @classmethod
    def from_record(cls, value):
        if not isinstance(value, dict):
            return None
        job, parts, tested = (value.get(key) for key in ("job", "parts", "tested"))
        if type(job) is not int or not 0 <= job < len(JOBS) or not valid_parts(parts):
            return None
        attempt = cls(job)
        attempt.parts = tuple(parts)
        if valid_parts(tested):
            attempt.read_parts(tuple(tested))
        return attempt

    def toggle_help(self):
        self.help = not self.help

    def note(self):
        if not self.result:
            return "Pick a resistor and capacitor. Test the filter on both signals."
        if self.parts != self.tested:
            return "Parts changed. The traces still show your last test."
        if self.ready:
            return "The signal gets through. The noise is small enough."
        if not self.result.pass_signal:
            return "The slow signal shrank too far. Try a weaker filter."
        return "Too much fast noise is getting through. Try a stronger filter."

    def hint(self):
        if self.result and not self.result.pass_signal:
            return "Try a smaller resistor or capacitor. Does the slow wave get taller?"
        if self.result and not self.result.pass_noise:
            return "Try a larger resistor or capacitor. What happens to the fast wave?"
        return "Watch the height of each wave. Changing either part can affect both readings."

    def event(self, bay, event):
        c = bay.c
        if event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN):
            bay.game.pointer = event.pos
        if bay.game.drawn_mode != "bay" or self.drawn != self.phase or not c.targets:
            return
        rect = None
        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            c.hit(event.pos)
            c.targets.clear()
            return
        if (event.type != pg.KEYDOWN or getattr(event, "repeat", False)
                or getattr(event, "mod", 0) & MODIFIERS):
            return
        key = event.key
        if key in (pg.K_RETURN, pg.K_KP_ENTER):
            rect = TEST
        else:
            rect = {pg.K_ESCAPE: READINGS, pg.K_m: MAP, pg.K_h: HELP}.get(key)
            for keys in INPUT_KEYS:
                if key in keys:
                    group, index = divmod(keys.index(key), 4)
                    rect = PARTS[group][index]
                    break
        if rect:
            c.hit(rect.center)
            c.targets.clear()

    def draw(self, bay):
        c = bay.c
        self.drawn = self.phase
        c.screen.fill(NIGHT)
        c.game_button(READINGS, "Readings", partial(bay.review, 0), TILE, shortcut="Esc", picture="back")
        c.game_button(MAP, "Map", bay.leave, TILE, shortcut="M", picture="map")
        c.text("TUNE THE FILTER", 237, 34, 25, SUN, True)
        c.box((29, 87, 1222, 54), PANEL, EDGE)
        board_text.show(c, (48, 91, 754, 45),
                        "Keep the slow signal tall. Make the fast noise small.", FOAM, 26)
        self.draw_circuit(c)
        age = (None if c.reduced_motion or self.tested_at is None else bay.c.animation_time - self.tested_at)
        for i, card in enumerate(CARDS):
            self.draw_scope(c, card, i, age)
        self.draw_parts(c)
        c.game_button(HELP, "Hide hint" if self.help else "Ask Triple T",
                      self.toggle_help, shortcut="H", picture="book")
        x = 261
        if self.help:
            triple_t.portrait(c, 278, 756, 62, bay.game.now, pointing=True)
            x = 321
        board_text.show(c, (x, 691, 920 - x, 68), self.hint() if self.help else self.note(),
                        SUN if self.help else FOAM, 24, rows=2)
        label, action = ("Finish level", bay.finish_filter) if self.ready else (
            "Test both signals", partial(self.test, c.animation_time))
        c.game_button(TEST, label, action, MINT, INK, shortcut="Enter", primary=True)

    def draw_circuit(self, c):
        y = 108
        center(c, "IN", (824, y), 19, FOAM)
        center(c, "OUT", (1199, y), 19, FOAM)
        pg.draw.lines(c.screen, FOAM, False, ((854, y), (939, y), (1021, y), (1160, y)), 3)
        c.box((922, 98, 79, 20), DEEP, SUN)
        center(c, "R", (962, y), 16, SUN)
        pg.draw.line(c.screen, FOAM, (1060, y), (1060, 117), 3)
        pg.draw.line(c.screen, SUN, (1048, 117), (1072, 117), 3)
        pg.draw.line(c.screen, SUN, (1048, 124), (1072, 124), 3)
        pg.draw.line(c.screen, FOAM, (1060, 124), (1060, 132), 3)
        pg.draw.line(c.screen, FOAM, (1052, 132), (1068, 132), 3)
        pg.draw.circle(c.screen, MINT, (1060, y), 4)
        center(c, "C", (1094, 124), 16, SUN)

    def draw_scope(self, c, card, index, age):
        slow = index == 0
        hz = JOBS[self.job][index]
        c.box(card, PANEL, EDGE)
        c.text("SLOW SIGNAL" if slow else "FAST NOISE", card.x + 16, card.y + 12, 22, CYAN, True)
        center(c, f"{hz:,} Hz", (card.right - 82, card.y + 25), 24, WHITE)
        graph = pg.Rect(card.x + 15, card.y + 50, card.w - 30, 132)
        c.box(graph, DEEP, EDGE)
        center(c, "Voltage swing  ·  10 ms across", (graph.centerx, graph.bottom + 14), 17, MUTED)
        for f in (1, 2, 3, 4):
            y = graph.bottom - graph.h * f // 5
            pg.draw.line(c.screen, EDGE, (graph.left + 1, y), (graph.right - 1, y))
        limit = SLOW_MIN if slow else FAST_MAX
        for volts in (2.5 - limit / 2, 2.5 + limit / 2):
            y = graph.bottom - round(volts * graph.h / 5)
            for x in range(graph.left + 5, graph.right - 9, 16):
                pg.draw.line(c.screen, LIMIT, (x, y), (x + 8, y), 2)
        goal = f"{'At least' if slow else 'At most'} {limit:.2f} Vpp"
        center(c, goal, (card.x + 137, card.bottom - 20), 22, LIMIT)
        if not self.result:
            center(c, "No test yet", graph.center, 24, MUTED)
            return
        reading = self.outputs[index]
        peak = self.result.slow if slow else self.result.fast
        passed = self.result.pass_signal if slow else self.result.pass_noise
        ink = MINT if passed else GOLD
        n = graph.w - 2
        points = [(graph.x + x + 1,
                   graph.bottom - round(graph.h / 5 * (
                       reading.value + reading.amplitude * sin(tau * hz * WINDOW_SECONDS * x / n + reading.phase))))
                  for x in range(n)]
        pg.draw.lines(c.screen, ink, False, points, 3)
        if age is not None and 0 <= age < .32:
            x = graph.left + round(n * age / .32)
            pg.draw.line(c.screen, FOAM, (x, graph.top + 2), (x, graph.bottom - 2), 2)
        label = "In range" if passed else "Too low" if slow else "Too high"
        center(c, f"{peak:.2f} Vpp  ·  {label}", (card.right - 144, card.bottom - 20), 22, ink)

    def draw_parts(self, c):
        for group, (card, rects, values, unit, label) in enumerate(
                zip(CARDS, PARTS, (RESISTORS, CAPACITORS), ("Ω", "nF"), ("RESISTOR", "CAPACITOR"), strict=True)):
            c.box((card.x, 423, card.w, 154), PANEL, EDGE)
            c.text(label, card.x + 17, 447, 22, SUN, True)
            for i, (rect, value) in enumerate(zip(rects, values, strict=True)):
                c.game_button(rect, f"{value:,} {unit}", partial(self.select, group, i),
                              active=self.parts[group] == i, shortcut=str(4 * group + i + 1))
        if self.tested:
            r, cap = self.tested
            center(c, f"Last test   {RESISTORS[r]:,} Ω  +  {CAPACITORS[cap]} nF", (640, 610), 24, FOAM)
        else:
            center(c, "Unfiltered input  ·  4.00 Vpp on both tests", (640, 610), 24, FOAM)
