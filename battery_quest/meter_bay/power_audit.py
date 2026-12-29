
"""Measure a shared supply and two switched resistive trays."""

from dataclasses import dataclass
from functools import partial
from random import randrange

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, MINT, MUTED, TILE, WHITE
from battery_quest.island.island_art import DEEP, FOAM, SUN, center
from battery_quest.island.island_choices import MODIFIERS
from battery_quest.meter_bay import triple_t
from battery_quest.meter_bay.bench_meter import measure
from battery_quest.meter_bay.rooftop import CYAN, EDGE, NIGHT, PANEL

LEVEL = 15
LOAD_VALUES = (1000, 1500, 1800, 2000, 2200)
MIN_CURRENT = 2.5
SUPPLY = 5
TRAYS = ("A", "B")
LOCATIONS = ("feed", *TRAYS)
NAMES = ("Feed", "Tray A", "Tray B")
EPSILON = 1e-9
WIRE = "#8299a4"
HEAT = "#edac75"

READINGS = pg.Rect(24, 22, 186, 51)
MAP = pg.Rect(1047, 22, 154, 51)
HELP = pg.Rect(24, 698, 211, 55)
TEST = pg.Rect(955, 696, 282, 58)
GAPS = dict(zip(LOCATIONS, (pg.Rect(167, 253, 202, 50),
                           pg.Rect(523, 189, 215, 51), pg.Rect(523, 316, 215, 51)), strict=True))
SWITCHES = {"A": pg.Rect(956, 168, 168, 38), "B": pg.Rect(956, 295, 168, 38)}
LOADS = tuple(pg.Rect(375 + 171 * i, 452, 151, 52) for i in range(len(LOAD_VALUES)))
CARDS = tuple(pg.Rect(29 + 411 * i, 532, 400, 126) for i in range(len(LOCATIONS)))
STANDARD_KEYS = (pg.K_1, pg.K_2, pg.K_3, pg.K_4, pg.K_5, pg.K_6, pg.K_7, pg.K_8)
KEYPAD_KEYS = (pg.K_KP1, pg.K_KP2, pg.K_KP3, pg.K_KP4, pg.K_KP5, pg.K_KP6, pg.K_KP7, pg.K_KP8)


@dataclass(frozen=True)
class Job:
    adjustable: str
    fixed: int
    limit: float

    def loads(self, choice):
        return tuple(LOAD_VALUES[choice] if tray == self.adjustable else self.fixed for tray in TRAYS)


JOBS = (Job("A", 2000, 6.00), Job("B", 1500, 6.20))


def read_current(job, load, active, location):
    """Fit the ideal ammeter in the selected series gap and close the other two."""
    loads = tuple((tray, ohms) for tray, ohms, on in zip(TRAYS, job.loads(load), active, strict=True) if on)
    if not loads or (location in TRAYS and not active[TRAYS.index(location)]):
        return 0.0  # The selected supply path is an open switch.
    # For a feed check, both active loads sit past the meter. A branch check
    # leaves the other tray attached directly to the supply.
    resistors = tuple(("meter" if location in ("feed", tray) else "+", "0", ohms) for tray, ohms in loads)
    reading = measure("mA", "+", "meter", resistors, {"+": SUPPLY, "0": 0})
    return reading.value


class PowerAudit:
    """Three signed measurements belong to one installed load and switch setup."""

    def __init__(self, job=None):
        self.job = randrange(len(JOBS)) if job is None else job
        self.load = 0
        self.active = (True, True)
        self.location = None
        self.receipts = {}
        self.tested_at = None
        self.last_test = None
        self.changed = False
        self.help = False
        self.drawn = None

    @property
    def plan(self):
        return JOBS[self.job]

    def passes(self, location, reading):
        if reading is None:
            return False
        if location == "feed":
            return reading <= self.plan.limit + EPSILON
        return reading >= MIN_CURRENT - EPSILON

    @property
    def ready(self):
        return all(self.passes(location, self.receipts.get(location)) for location in LOCATIONS)

    @property
    def phase(self):
        return self.location, self.load, self.active, tuple(self.receipts), self.help

    def select_gap(self, location):
        self.location = location

    def clear_results(self):
        self.receipts.clear()
        self.last_test = None
        self.tested_at = None
        self.changed = True

    def select_load(self, index):
        if self.load != index:
            self.load = index
            self.clear_results()

    def toggle(self, tray):
        self.active = tuple(not on if name == tray else on for name, on in zip(TRAYS, self.active, strict=True))
        self.clear_results()

    def test(self, now):
        if self.location is not None:
            self.receipts[self.location] = read_current(self.plan, self.load, self.active, self.location)
            self.tested_at = now
            self.last_test = self.location
            self.changed = False

    def capture(self):
        return {"job": self.job, "load": self.load, "active": self.active, "gap": self.location,
                "measured": tuple(location for location in LOCATIONS if location in self.receipts)}

    @classmethod
    def from_record(cls, record):
        if not isinstance(record, dict):
            return None
        job, load, active = (record.get(key) for key in ("job", "load", "active"))
        if (type(job) is not int or not 0 <= job < len(JOBS) or type(load) is not int
                or not 0 <= load < len(LOAD_VALUES) or not isinstance(active, (tuple, list))
                or len(active) != 2 or any(type(on) is not bool for on in active)):
            return None
        attempt = cls(job)
        attempt.load, attempt.active = load, tuple(active)
        gap = record.get("gap")
        if gap in LOCATIONS:
            attempt.location = gap
        logged = record.get("measured")
        if isinstance(logged, (tuple, list)):
            for location in LOCATIONS:
                if location in logged:
                    attempt.receipts[location] = read_current(attempt.plan, load, attempt.active, location)
        return attempt

    def toggle_help(self):
        self.help = not self.help

    def note(self):
        if self.ready:
            return "Both trays draw enough current. The feed can carry them together."
        if self.changed:
            return "The circuit changed. Take new readings for this setup."
        if self.location is None:
            return "Pick a gap for the meter, then take a reading."
        if self.location not in self.receipts:
            return "The meter is in place. Take a reading at this gap."
        failed = [location for location, value in self.receipts.items() if not self.passes(location, value)]
        location = self.last_test if self.last_test in failed else next(iter(failed), None)
        if location == "feed":
            return "The feed draws too much. Try a load that draws less current."
        if location and self.receipts[location] == 0:
            return f"Tray {location} is off. A small feed reading can hide a cold tray."
        if location:
            return f"Tray {location} draws too little. Try a load that draws more current."
        return "Move the meter to a different gap to check what it carries."

    def hint(self):
        if not all(self.active):
            return "An open switch stops current through its tray. The feed only measures what is on."
        feed = self.receipts.get("feed")
        if feed is not None and not self.passes("feed", feed):
            return "Try a larger resistance. Check whether the tray still has enough current."
        return "The feed carries the sum of both tray currents. Every setup needs all three readings."

    def event(self, bay, event):
        c = bay.c
        if event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN):
            bay.game.pointer = event.pos
        if bay.game.drawn_mode != "bay" or self.drawn != self.phase or not c.targets:
            return
        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            c.hit(event.pos)
            c.targets.clear()
            return
        if (event.type != pg.KEYDOWN or getattr(event, "repeat", False)
                or getattr(event, "mod", 0) & MODIFIERS):
            return
        key = event.key
        rect = {pg.K_ESCAPE: READINGS, pg.K_m: MAP, pg.K_h: HELP, pg.K_RETURN: TEST,
                pg.K_KP_ENTER: TEST, pg.K_a: SWITCHES["A"], pg.K_b: SWITCHES["B"]}.get(key)
        for keys in (STANDARD_KEYS, KEYPAD_KEYS):
            if key in keys:
                i = keys.index(key)
                rect = GAPS[LOCATIONS[i]] if i < len(LOCATIONS) else LOADS[i - len(LOCATIONS)]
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
        c.text("AUDIT THE SUPPLY", 237, 34, 25, SUN, True)
        c.box((29, 87, 1222, 54), PANEL, EDGE)
        board_text.show(c, (48, 91, 1165, 45), "Keep both trays warm without overloading the feed.", FOAM, 26)
        age = None if c.reduced_motion or self.tested_at is None else c.animation_time - self.tested_at
        self.draw_circuit(c, age)
        self.draw_loads(c)
        self.draw_results(c)
        c.game_button(HELP, "Hide hint" if self.help else "Ask Triple T",
                      self.toggle_help, shortcut="H", picture="book")
        x = 261
        if self.help:
            triple_t.portrait(c, 280, 756, 62, bay.game.now, pointing=True)
            x = 322
        board_text.show(c, (x, 691, 917 - x, 68), self.hint() if self.help else self.note(),
                        SUN if self.help else FOAM, 24, rows=2)
        label, action = ("Finish level", bay.finish_power) if self.ready else (
            "Take reading", partial(self.test, c.animation_time))
        c.game_button(TEST, label, action, MINT, INK, shortcut="Enter", primary=True, muted=self.location is None)

    def draw_circuit(self, c, age):
        c.box((29, 155, 1222, 271), PANEL, EDGE)
        c.box((46, 248, 99, 62), DEEP, EDGE)
        center(c, "5 V", (95, 279), 29, MINT)
        pg.draw.lines(c.screen, WIRE, False, ((146, 278), (429, 278), (429, 214), (1125, 214)), 4)
        pg.draw.lines(c.screen, WIRE, False, ((429, 278), (429, 341), (1125, 341)), 4)
        pg.draw.lines(c.screen, WIRE, False, ((1125, 214), (1147, 214), (1147, 341), (1125, 341)), 4)
        pg.draw.line(c.screen, WIRE, (1147, 341), (1147, 374), 4)
        for offset, width in ((0, 36), (8, 23), (16, 12)):
            pg.draw.line(c.screen, FOAM, (1147 - width // 2, 374 + offset), (1147 + width // 2, 374 + offset), 3)
        center(c, "0 V", (1203, 382), 19, FOAM)
        pg.draw.circle(c.screen, CYAN, (429, 278), 6)

        for tray, y, ohms, on in zip(TRAYS, (214, 341), self.plan.loads(self.load), self.active, strict=True):
            switch = SWITCHES[tray]
            self.draw_switch(c, y, on)
            self.draw_tray(c, tray, y, ohms)
            c.game_button(switch, "Tray on" if on else "Tray off", partial(self.toggle, tray),
                          shortcut=tray, active=on)
        self.draw_gaps(c, age)

    def draw_switch(self, c, y, on):
        c.box((773, y - 20, 61, 40), PANEL)
        pg.draw.circle(c.screen, FOAM, (780, y), 5)
        pg.draw.circle(c.screen, FOAM, (828, y), 5)
        left = (782, y)
        right = (827, y if on else y - 15)
        pg.draw.line(c.screen, MINT if on else FOAM, left, right, 4)

    def draw_tray(self, c, tray, y, ohms):
        reading = self.receipts.get(tray)
        warm = self.passes(tray, reading)
        ink = HEAT if warm else FOAM
        c.box((855, y - 17, 91, 34), DEEP, ink)
        for x in (880, 899, 918):
            pg.draw.lines(c.screen, ink, False, ((x, y + 8), (x + 4, y), (x, y - 8)), 3)
        center(c, f"{ohms:,} Ω", (994, y + 32), 22, ink)

    def draw_gaps(self, c, age):
        for i, (location, name) in enumerate(zip(LOCATIONS, NAMES, strict=True)):
            rect = GAPS[location]
            active = self.location == location
            c.game_button(rect, name + " gap", partial(self.select_gap, location),
                          shortcut=str(i + 1), active=active, picture="probe")
            if active:
                x, y = rect.centerx, rect.bottom + 16
                pg.draw.lines(c.screen, CYAN, False, (
                    (x - 42, rect.bottom - 2), (x - 42, y), (x + 42, y), (x + 42, rect.bottom - 2)), 2)
                pg.draw.circle(c.screen, DEEP, (x, y), 14)
                pg.draw.circle(c.screen, CYAN, (x, y), 14, 2)
                center(c, "A", (x, y), 16, CYAN)
                if self.last_test == location and age is not None and 0 <= age < .35:
                    pg.draw.circle(c.screen, SUN, (x - 42 + round(84 * age / .35), y), 4)
        center(c, "Move the meter  ·  one series gap at a time", (634, 412), 20, FOAM)

    def draw_loads(self, c):
        c.box((29, 438, 1222, 80), PANEL, EDGE)
        board_text.show(c, (47, 446, 312, 66), f"Replacement load for tray {self.plan.adjustable}",
                        SUN, 25, rows=2)
        for i, (value, rect) in enumerate(zip(LOAD_VALUES, LOADS, strict=True)):
            c.game_button(rect, f"{value:,} Ω", partial(self.select_load, i),
                          shortcut=str(i + 4), active=self.load == i)

    def draw_results(self, c):
        for rect, location, title in zip(CARDS, LOCATIONS, NAMES, strict=True):
            c.box(rect, PANEL, EDGE)
            center(c, title, (rect.centerx, rect.y + 22), 25, CYAN)
            target = (f"At most {self.plan.limit:.2f} mA" if location == "feed"
                      else f"At least {MIN_CURRENT:.2f} mA")
            center(c, target, (rect.centerx, rect.y + 53), 22, FOAM)
            value = self.receipts.get(location)
            if value is None:
                center(c, "No reading yet", (rect.centerx, rect.y + 92), 22, MUTED)
                continue
            passed = self.passes(location, value)
            label = "In range" if passed else "Over limit" if location == "feed" else "Too low"
            center(c, f"{value:.2f} mA   ·   {label}", (rect.centerx, rect.y + 92), 25, MINT if passed else GOLD)
