"""Identify a replacement cartridge with an isolated or differential resistance test."""

from dataclasses import dataclass
from functools import partial
from random import randrange

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, MINT, MUTED, WHITE
from battery_quest.island.island_art import FOAM, SUN, center
from battery_quest.island.island_choices import MODIFIERS
from battery_quest.meter_bay import triple_t
from battery_quest.meter_bay.bench_meter import measure
from battery_quest.meter_bay.rooftop import CYAN, EDGE, NIGHT, PANEL


LEVEL = 10
CONTACTS = "ABC"
PARTS = (0, 1, 2)
LEAD_TINT = ("#ff9a81", "#a6d2ff")
READINGS = pg.Rect(28, 22, 183, 48)
MAP = pg.Rect(1021, 22, 189, 48)
POINTS = tuple(pg.Rect(x, 290, 103, 63) for x in (72, 327, 582))
SLOTS = tuple(pg.Rect(31 + 235 * i, 545, 221, 62) for i in PARTS)
POWER = pg.Rect(974, 152, 258, 53)
RED = pg.Rect(38, 415, 222, 55)
BLACK = pg.Rect(268, 415, 222, 55)
CLEAR = pg.Rect(498, 415, 224, 55)
LOG = pg.Rect(32, 698, 261, 54)
INSTALL = pg.Rect(950, 545, 281, 60)
HELP = pg.Rect(320, 698, 223, 54)
FINISH = pg.Rect(950, 698, 281, 54)
KEYS = {
    pg.K_ESCAPE: READINGS, pg.K_m: MAP, pg.K_r: RED, pg.K_k: BLACK, pg.K_p: POWER,
    pg.K_BACKSPACE: CLEAR, pg.K_RETURN: LOG, pg.K_KP_ENTER: LOG, pg.K_i: INSTALL,
    pg.K_h: HELP, pg.K_f: FINISH,
    **dict(zip((pg.K_a, pg.K_b, pg.K_c), POINTS, strict=True)),
    **dict(zip((pg.K_1, pg.K_2, pg.K_3), SLOTS, strict=True)),
    **dict(zip((pg.K_KP1, pg.K_KP2, pg.K_KP3), SLOTS, strict=True)),
}


@dataclass(frozen=True)
class Job:
    reference: int
    target: int
    cartridges: tuple[int, int, int]


JOBS = (Job(1400, 4700, (3300, 4700, 5600)), Job(1100, 3300, (4700, 2200, 3300)),
        Job(1400, 4700, (4700, 5600, 3300)))


def kohms(value):
    return f"{value / 1000:.2f} kΩ"


def resistance(job, slot, red, black, *, powered=False):
    plan = JOBS[job]
    branches = (("A", "B", plan.reference), ("B", "C", plan.cartridges[slot]))
    return measure("Ω", red, black, branches, {"A": 5, "C": 0}, powered=powered)


class SensorCartridge:
    """Test candidate spares with the same permanent resistor and two meter leads."""

    def __init__(self, job=None):
        self.job = randrange(len(JOBS)) if job is None else job
        self.slot = 0
        self.powered = False
        self.leads = [None, None]
        self.active_lead = 0
        self.spans = [set() for _ in PARTS]
        self.reference_logged = False
        self.installed = None
        self.logged_at = None
        self.message = ""
        self.help = False
        self.drawn = None

    @property
    def plan(self):
        return JOBS[self.job]

    @property
    def phase(self):
        return (self.slot, self.powered, tuple(self.leads), self.active_lead, self.installed,
                self.reference_logged, tuple(map(frozenset, self.spans)), self.help)

    def recorded(self, slot, span):
        has_read = self.reference_logged if span == "AB" else span in self.spans[slot]
        if has_read:
            return round(resistance(self.job, slot, *span).value)

    def inferred(self, slot):
        value = self.recorded(slot, "BC")
        if value is not None:
            return value
        total = self.recorded(slot, "AC")
        reference = self.recorded(slot, "AB")
        if total is not None and reference is not None:
            return total - reference

    @property
    def ready(self):
        return not self.powered and self.installed is not None and self.inferred(self.installed) == self.plan.target

    @property
    def accepted_readings(self):
        if self.installed is None:
            return 0
        return len(self.spans[self.installed]) + self.reference_logged

    def select(self, slot):
        self.slot = slot
        self.message = ""

    def select_lead(self, lead):
        self.active_lead = lead

    def probe(self, contact):
        self.leads[self.active_lead] = contact
        self.active_lead = 1 - self.active_lead
        self.message = ""

    def clear(self):
        self.leads[:] = [None, None]
        self.active_lead = 0
        self.message = ""

    def toggle_power(self):
        self.powered = not self.powered
        self.message = ""

    def log(self, now):
        if self.powered:
            self.message = "Turn the supply off before measuring resistance."
            return
        reading = resistance(self.job, self.slot, *self.leads, powered=self.powered)
        if reading.error:
            self.message = reading.error
            return
        if self.leads[0] == self.leads[1]:
            self.message = "The leads touch the same contact. Choose a span across a part."
            return
        pair = "".join(sorted(self.leads))
        if pair == "AB":
            self.reference_logged = True
        else:
            self.spans[self.slot].add(pair)
        self.logged_at = now
        self.message = f"{pair[0]} to {pair[1]} recorded."

    def install(self):
        value = self.inferred(self.slot)
        if self.powered:
            self.message = "Switch the supply off before installing the spare."
        elif value is None:
            self.message = "Find the spare's own resistance. A reading can include the fixed resistor."
        elif value != self.plan.target:
            self.message = f"This spare is {kohms(value)}. Try another cartridge."
        else:
            self.installed = self.slot
            self.message = "Matching cartridge installed."

    def next_step(self):
        if self.ready:
            return "Choose Finish level to sign off."
        if self.powered:
            return "Switch off the supply to use the resistance meter."
        if self.inferred(self.slot) == self.plan.target:
            return "This spare matches. Install it to restore the sensor."
        if self.inferred(self.slot) is not None:
            return "Compare the spare's resistance with the service tag."
        if "AC" in self.spans[self.slot]:
            return "The whole span includes the fixed resistor. Find the spare's own value."
        return "Choose a spare and place the two meter leads."

    def toggle_help(self):
        self.help = not self.help

    def capture(self):
        return {"job": self.job, "slot": self.slot, "powered": self.powered, "leads": tuple(self.leads),
                "active_lead": self.active_lead, "spans": tuple(tuple(sorted(pairs)) for pairs in self.spans),
                "reference_logged": self.reference_logged, "installed": self.installed}

    @classmethod
    def from_record(cls, data):
        if not isinstance(data, dict):
            return None
        job, slot = data.get("job"), data.get("slot")
        if type(job) is not int or not 0 <= job < len(JOBS) or type(slot) is not int or slot not in PARTS:
            return None
        task = cls(job)
        task.slot, task.powered = slot, data.get("powered") is True
        leads, active = data.get("leads"), data.get("active_lead")
        if (isinstance(leads, (tuple, list)) and len(leads) == 2
                and all(lead is None or lead in tuple(CONTACTS) for lead in leads)):
            task.leads = list(leads)
        if type(active) is int and active in (0, 1):
            task.active_lead = active
        spans = data.get("spans")
        if isinstance(spans, (tuple, list)) and len(spans) == len(PARTS):
            for i, pairs in enumerate(spans):
                if isinstance(pairs, (tuple, list)) and all(pair in ("AC", "BC") for pair in pairs):
                    task.spans[i].update(pairs)
        task.reference_logged = data.get("reference_logged") is True
        installed = data.get("installed")
        if type(installed) is int and installed in PARTS and task.inferred(installed) == task.plan.target:
            task.installed = installed
        return task

    def event(self, bay, event):
        c = bay.c
        if event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN):
            bay.game.pointer = event.pos
        if bay.game.drawn_mode != "bay" or self.drawn != self.phase or not c.targets:
            return
        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            c.hit(event.pos)
            c.targets.clear()
        elif (event.type == pg.KEYDOWN and not getattr(event, "repeat", False)
              and not getattr(event, "mod", 0) & MODIFIERS):
            if event.key == pg.K_TAB:
                self.select_lead(1 - self.active_lead)
            elif rect := KEYS.get(event.key):
                c.hit(rect.center)
            else:
                return
            c.targets.clear()

    def draw(self, bay):
        c = bay.c
        self.drawn = self.phase
        c.screen.fill(NIGHT)
        c.game_button(READINGS, "Readings", partial(bay.review, 0), shortcut="Esc", picture="back")
        c.game_button(MAP, "Map", bay.leave, shortcut="M", picture="map")
        c.text("MATCH THE SENSOR CARTRIDGE", 237, 31, 27, SUN, True)
        board_text.show(c, (33, 87, 1211, 47),
                        "A reading can include the fixed resistor. Find the spare's own resistance.", FOAM, 25)
        c.box((30, 144, 700, 382), PANEL, EDGE)
        c.box((751, 144, 497, 382), PANEL, EDGE)
        c.box((751, 543, 497, 106), PANEL, EDGE)
        reading = resistance(self.job, self.slot, *self.leads, powered=self.powered)
        self.draw_paths(c, reading)
        self.draw_meter(c, reading)
        for i, rect in enumerate(SLOTS):
            c.game_button(rect, f"Spare {i + 1}", partial(self.select, i), active=i == self.slot, shortcut=str(i + 1))
        installed = "Socket empty" if self.installed is None else f"Installed spare {self.installed + 1}"
        center(c, installed, (853, 575), 21, FOAM if self.installed is None else MINT)
        center(c, f"Target spare   {kohms(self.plan.target)}", (997, 628), 25, GOLD)
        c.game_button(INSTALL, "Install spare", self.install, shortcut="I")
        c.game_button(LOG, "Log reading", partial(self.log, c.animation_time), MINT, INK,
                      shortcut="Enter", picture="log")
        c.game_button(HELP, "Hide hint" if self.help else "Ask Triple T", self.toggle_help,
                      shortcut="H", picture="book")
        board_text.show(c, (34, 636, 711, 55), self.message or self.next_step(), FOAM, 24, rows=2)
        if self.help:
            triple_t.portrait(c, 585, 753, 56, bay.game.now, pointing=True)
            board_text.show(c, (624, 692, 307, 61),
                            "Follow the highlighted path. Which part is between your leads?", SUN, 21, rows=2)
        if self.ready:
            c.game_button(FINISH, "Finish level", bay.finish_cartridge, MINT, INK, shortcut="F", primary=True)

    def draw_paths(self, c, reading):
        y = 238
        for i in (0, 1):
            start, end = POINTS[i].centerx, POINTS[i + 1].centerx
            x = (start + end) // 2
            active = bool(reading.test_flow and reading.test_flow[i])
            ink = MINT if active else FOAM
            pg.draw.line(c.screen, ink, (start, y), (end, y), 4)
            c.box((x - 53, y - 14, 106, 29), NIGHT, ink)
            for band in (-32, -11, 10):
                c.box((x + band, y - 10, 5, 20), SUN if i == 0 else EDGE)
            label = "Fixed resistor" if i == 0 else f"Spare {self.slot + 1}"
            center(c, label, (x, y - 41), 24, FOAM)
            if i == 0:
                center(c, kohms(self.plan.reference), (x, y + 30), 23, FOAM)
        for i, target in enumerate(POINTS):
            letter = CONTACTS[i]
            x = target.centerx
            pg.draw.line(c.screen, FOAM, (x, y), (x, target.top), 3)
            pg.draw.circle(c.screen, CYAN, (x, y), 6)
            c.game_button(target, letter, partial(self.probe, letter), shortcut=letter)
            for lead, tint in enumerate(LEAD_TINT):
                if self.leads[lead] == letter:
                    c.box((x - 44 + 46 * lead, target.bottom + 5, 43, 24), tint)
                    center(c, "RED" if lead == 0 else "BLK", (x - 22 + 46 * lead, target.bottom + 17), 17, INK)
        c.game_button(RED, "Red lead", partial(self.select_lead, 0), active=self.active_lead == 0, shortcut="R")
        c.game_button(BLACK, "Black lead", partial(self.select_lead, 1), active=self.active_lead == 1, shortcut="K")
        c.game_button(CLEAR, "Clear tips", self.clear, picture="tips")

    def draw_meter(self, c, reading):
        c.text("Ω  METER", 770, 163, 26, CYAN)
        c.game_button(POWER, "Supply on" if self.powered else "Supply off", self.toggle_power,
                      GOLD if self.powered else PANEL, INK if self.powered else WHITE, shortcut="P")
        value = kohms(reading.value) if reading.value is not None else "— Ω"
        center(c, value, (995, 242), 37, MINT if reading.value is not None else MUTED)
        center(c, f"Spare {self.slot + 1} readings", (998, 289), 25, FOAM)
        for i, span in enumerate(("AB", "BC", "AC")):
            value = self.recorded(self.slot, span)
            text = "—" if value is None else kohms(value)
            center(c, f"{span[0]}–{span[1]}", (879, 335 + i * 43), 24, CYAN)
            center(c, text, (1082, 335 + i * 43), 25, WHITE if value is not None else MUTED)
        inferred = self.inferred(self.slot)
        if inferred is not None:
            ink = MINT if inferred == self.plan.target else GOLD
            center(c, f"Spare alone   {kohms(inferred)}", (996, 479), 25, ink)
        if self.logged_at is not None and not c.reduced_motion:
            age = c.animation_time - self.logged_at
            if 0 <= age < .43:
                c.box((763, 511, round(473 * age / .43), 4), CYAN)
