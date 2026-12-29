"""Measure a selected pedal resistor without including its parallel neighbor."""

from functools import cache, partial
from random import randrange

import pygame as pg

from battery_quest.common import board_buttons, board_text
from battery_quest.common.console import GOLD, INK, MINT, MUTED, RED, TILE, WHITE
from battery_quest.island.island_art import FOAM, SUN, center
from battery_quest.island.island_choices import MODIFIERS
from battery_quest.island.island_parts import resistor
from battery_quest.meter_bay import triple_t
from battery_quest.meter_bay.bench_meter import measure
from battery_quest.meter_bay.rooftop import CYAN, EDGE, NIGHT, PANEL


LEVEL = 8
SCREEN = "pedal_resistors"
ACTION = "Test one pedal resistor"
PEDALS = ("Upper pedal", "Lower pedal")
PADS = {
    "L": pg.Rect(126, 322, 104, 49),
    "A": pg.Rect(370, 228, 94, 50),
    "B": pg.Rect(865, 228, 94, 50),
    "D": pg.Rect(370, 416, 94, 50),
    "E": pg.Rect(865, 416, 94, 50),
}
LINKS = (pg.Rect(235, 284, 215, 43), pg.Rect(235, 471, 215, 43))
READINGS = pg.Rect(52, 19, 183, 49)
MAP = pg.Rect(1045, 19, 181, 49)
RED_TIP = pg.Rect(52, 566, 158, 51)
BLACK_TIP = pg.Rect(221, 566, 183, 51)
CLEAR = pg.Rect(413, 566, 166, 51)
HELP = pg.Rect(52, 699, 220, 54)
LOG = pg.Rect(733, 699, 238, 54)
FINISH = pg.Rect(992, 699, 234, 54)
KEYS = {
    pg.K_l: PADS["L"], pg.K_a: PADS["A"], pg.K_b: PADS["B"], pg.K_d: PADS["D"], pg.K_e: PADS["E"],
    pg.K_1: LINKS[0], pg.K_2: LINKS[1], pg.K_r: RED_TIP, pg.K_k: BLACK_TIP, pg.K_BACKSPACE: CLEAR,
    pg.K_ESCAPE: READINGS, pg.K_m: MAP, pg.K_h: HELP, pg.K_RETURN: LOG, pg.K_KP_ENTER: LOG, pg.K_f: FINISH,
}


@cache
def read(links, red, black):
    """Collapse the two reversible links and read the unpowered pedal harness."""
    nets = {"L": "L", "A": "L" if links[0] else "A", "D": "L" if links[1] else "D",
            "B": "R", "E": "R", None: None}
    resistors = ((nets["A"], "R", 1000), (nets["D"], "R", 1000))
    return measure("Ω", nets[red], nets[black], resistors, {}, powered=False)


def ohms(reading):
    value = reading.value
    if value is None:
        return "OL" if reading.error.startswith("OL") else "—"
    if value >= 1000:
        return f"{value / 1000:.2f} kΩ"
    return f"{value:.0f} Ω"


def measured_parts(reading):
    return tuple(i for i, share in enumerate(reading.test_flow) if share)


@cache
def resistor_art():
    part = pg.Surface((54, 18), pg.SRCALPHA)
    resistor(part, 1000)
    return pg.transform.scale_by(part, 3)


class PedalResistors:
    def __init__(self, job=None):
        self.job = randrange(len(PEDALS)) if job is None else job
        self.links = (True, True)
        self.tips = ["A", "B"]
        self.active = 0
        self.checked = None
        self.help = False
        self.message = ""
        self.changed = None
        self.drawn = None

    @property
    def phase(self):
        return self.links, tuple(self.tips), self.active, self.checked, self.help, self.message

    @property
    def ready(self):
        return self.checked is not None

    def select(self, lead):
        self.active = lead

    def place(self, pad):
        self.tips[self.active] = pad
        self.active = 1 - self.active
        self.message = ""

    def clear(self):
        self.tips[:] = None, None
        self.active = 0
        self.message = ""

    def toggle(self, branch, now=None):
        self.links = tuple(not closed if branch == i else closed for i, closed in enumerate(self.links))
        self.checked = None
        self.changed = (branch, now) if now is not None else None
        self.message = ""

    def log(self):
        result = read(self.links, *self.tips)
        active = measured_parts(result)
        if active == (self.job,):
            self.checked = tuple(self.tips)
            self.message = ""
        elif len(active) == 2:
            self.message = "The meter tests both resistors together."
        elif active:
            self.message = "That reading belongs to the other pedal."
        elif result.value == 0:
            self.message = "These two contacts touch the same wire."
        elif None in self.tips:
            self.message = "Place both probes before logging a reading."
        else:
            self.message = "OL. There is no path between the probes."

    def toggle_help(self):
        self.help = not self.help

    def capture(self):
        return {"job": self.job, "links": list(self.links), "tips": self.tips.copy(), "active": self.active,
                "log": list(self.checked) if self.checked else None}

    @classmethod
    def from_record(cls, data):
        if not isinstance(data, dict) or type(job := data.get("job")) is not int or job not in (0, 1):
            return None
        result = cls(job)
        links, tips, active = data.get("links"), data.get("tips"), data.get("active")
        if isinstance(links, list) and len(links) == 2 and all(type(link) is bool for link in links):
            result.links = tuple(links)
        if (isinstance(tips, list) and len(tips) == 2
                and all(tip is None or (isinstance(tip, str) and tip in PADS) for tip in tips)):
            result.tips[:] = tips
        if type(active) is int and active in (0, 1):
            result.active = active
        log = data.get("log")
        if (isinstance(log, list) and len(log) == 2 and all(isinstance(pad, str) and pad in PADS for pad in log)
                and measured_parts(read(result.links, *log)) == (job,)):
            result.checked = tuple(log)
        return result

    def event(self, bay, event):
        c = bay.c
        if event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN):
            bay.game.pointer = event.pos
        if bay.game.drawn_mode != "bay" or self.drawn != self.phase or not c.targets:
            return
        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            c.hit(event.pos)
        elif (event.type == pg.KEYDOWN and not getattr(event, "repeat", False)
              and not getattr(event, "mod", 0) & MODIFIERS and (rect := KEYS.get(event.key))):
            c.hit(rect.center)
        else:
            return
        c.targets.clear()

    def draw(self, bay):
        c = bay.c
        self.drawn = self.phase
        c.screen.fill(NIGHT)
        c.game_button(READINGS, "Readings", partial(bay.review, 0), TILE, shortcut="Esc", picture="back")
        c.game_button(MAP, "Map", bay.leave, TILE, shortcut="M", picture="map")
        c.text(ACTION.upper(), 263, 33, 24, SUN, True)
        c.box((52, 80, 1174, 465), PANEL, EDGE)
        c.box((880, 98, 324, 62), INK, GOLD)
        self.draw_pedal(c, 907, 108)
        center(c, PEDALS[self.job], (1080, 129), 22, GOLD, True)
        c.text("Ω   Supply off", 76, 106, 23, MINT, True)
        c.text("The other pedal can change the reading.", 76, 157, 21, FOAM)
        result = read(self.links, *self.tips)
        self.draw_circuit(c, result)

        c.game_button(RED_TIP, "Red probe", partial(self.select, 0), TILE, active=self.active == 0, shortcut="R")
        c.game_button(BLACK_TIP, "Black probe", partial(self.select, 1), TILE, active=self.active == 1, shortcut="K")
        c.game_button(CLEAR, "Clear tips", self.clear, TILE)
        c.box((824, 562, 402, 57), INK, EDGE)
        center(c, f"Meter   {ohms(result)}", (1025, 590), 26, CYAN, True)
        x = 52
        if self.help:
            triple_t.portrait(c, 91, 653, 48, bay.game.now, pointing=True)
            x = 144
        if self.message:
            note = self.message
        elif self.ready:
            note = "Choose Finish level when you're ready."
        elif self.help:
            note = "Can the meter's blue path pass through just the requested part?"
        else:
            note = "Log a reading for the requested part on its own."
        board_text.show(c, (x, 636, 1173 - x, 49), note, GOLD if self.message else FOAM, 23, rows=2)
        c.game_button(HELP, "Hide clue" if self.help else "Ask Triple T", self.toggle_help,
                      TILE, shortcut="H", picture="book")
        c.game_button(LOG, "Log reading", self.log, TILE, shortcut="Enter")
        if self.ready:
            c.box((299, 699, 399, 54), INK, MINT)
            center(c, f"Verified  {ohms(read(self.links, *self.checked))}", (498, 725), 23, MINT, True)
            c.game_button(FINISH, "Finish level", bay.finish_pedal_resistors, MINT, INK, shortcut="F", primary=True)
        else:
            board_buttons.draw(c, FINISH, "Finish level", TILE, MUTED, muted=True)

    def draw_circuit(self, c, result):
        pg.draw.line(c.screen, MUTED, (178, 253), (178, 441), 5)
        pg.draw.line(c.screen, MUTED, (912, 253), (912, 441), 5)
        for i, y in enumerate((253, 441)):
            self.draw_branch(c, result, i, y)
        pg.draw.line(c.screen, MUTED, (912, 346), (1020, 346), 4)
        c.text("Shared wire", 1020, 336, 18, MUTED)
        for label, rect in PADS.items():
            c.game_button(rect, label, partial(self.place, label), TILE, shortcut=label)
            if self.tips[0] == label:
                pg.draw.circle(c.screen, RED, (rect.left + 17, rect.top - 9), 6)
            if self.tips[1] == label:
                c.screen.fill(CYAN, (rect.right - 22, rect.top - 14, 10, 10))

    def draw_branch(self, c, result, i, y):
        color = CYAN if i in measured_parts(result) else MUTED
        pg.draw.line(c.screen, color, (416, y), (914, y), 5)
        pg.draw.line(c.screen, MUTED, (178, y), (266, y), 5)
        pg.draw.line(c.screen, MUTED, (321, y), (416, y), 5)
        height = y if self.links[i] else y - 28
        pg.draw.line(c.screen, MUTED, (266, y), (321, height), 5)
        pg.draw.circle(c.screen, WHITE, (321, y), 5, 1)
        pg.draw.circle(c.screen, WHITE, (266, y), 5)
        now = c.motion_time
        if self.changed and self.changed[0] == i and now is not None and now - self.changed[1] < .32:
            pg.draw.rect(c.screen, GOLD, (253, y - 39, 81, 53), 2, border_radius=4)
        label = "Open link" if self.links[i] else "Close link"
        c.game_button(LINKS[i], label, partial(self.toggle, i, now), TILE, shortcut=str(i + 1))
        c.screen.blit(resistor_art(), (562, y - 27))
        center(c, PEDALS[i], (643, y + 49), 20, GOLD if i == self.job else WHITE, i == self.job)

    @staticmethod
    def draw_pedal(c, x, y):
        pg.draw.polygon(c.screen, GOLD, ((x + 8, y), (x + 42, y), (x + 42, y + 24),
                                         (x + 50, y + 31), (x + 50, y + 40), (x, y + 40), (x, y + 24)), 3)
        for offset in (9, 17, 25):
            c.screen.fill(GOLD, (x + 11, y + offset, 20, 3))
