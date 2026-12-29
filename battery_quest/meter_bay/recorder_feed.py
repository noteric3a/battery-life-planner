"""Compare instrument readings before powering a recorder from a live feed."""

from functools import partial
from math import sin, tau
from random import randrange

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, MINT, MUTED, TILE, WHITE
from battery_quest.island.island_art import DEEP, FOAM, SUN, center
from battery_quest.island.island_choices import MODIFIERS
from battery_quest.meter_bay import triple_t
from battery_quest.meter_bay.bench_meter import measure
from battery_quest.meter_bay.rooftop import CYAN, EDGE, NIGHT, PANEL

LEVEL = 18
MIN_VOLTS, MAX_VOLTS = 1, 4
FEEDS = ("A", "B")
# (DC volts, peak AC volts). The second board's quieter feed can still go too high.
JOBS = (((2.5, 2), (2.5, .75)), ((2.5, .75), (2.5, 2)),
        ((3.8, .4), (2.5, 1)), ((2.5, 1), (3.8, .4)))
START_MS = (.0, .35, .5, .10)
TRACE_MS, STEPS = 2, 40
RECEIVER = pg.Rect(936, 155, 314, 392)
READINGS = pg.Rect(26, 22, 184, 49)
MAP = pg.Rect(1034, 22, 176, 49)
SIGNALS = (pg.Rect(28, 240, 235, 74), pg.Rect(28, 351, 235, 74))
DC = pg.Rect(306, 157, 276, 54)
SCOPE = pg.Rect(596, 157, 307, 54)
GRAPH = pg.Rect(349, 260, 535, 254)
LOG = pg.Rect(303, 695, 270, 56)
POWER = pg.Rect(952, 473, 280, 53)
HELP = pg.Rect(28, 695, 244, 56)
FINISH = pg.Rect(952, 695, 280, 56)
KEYS = {
    pg.K_ESCAPE: READINGS, pg.K_m: MAP, pg.K_h: HELP, pg.K_a: SIGNALS[0], pg.K_b: SIGNALS[1],
    pg.K_1: DC, pg.K_KP1: DC, pg.K_v: DC, pg.K_4: SCOPE, pg.K_KP4: SCOPE,
    pg.K_RETURN: LOG, pg.K_KP_ENTER: LOG, pg.K_c: POWER, pg.K_f: FINISH,
}


def voltage(job, feed, mode):
    """Measure an ideal teaching supply through the bench's two-lead instrument."""
    offset, peak = JOBS[job][feed]
    return measure(mode, "+", "−", (), {"+": offset, "−": 0}, wave=("+", peak, 1000))


def voltage_at(reading, job, position):
    milliseconds = START_MS[job] + TRACE_MS * position
    return reading.value + reading.amplitude * sin(tau * reading.frequency * milliseconds / 1000 + reading.phase)


class RecorderFeed:
    """Keep two observed voltage windows and the feed connected to the recorder."""

    def __init__(self, job=None):
        self.job = randrange(len(JOBS)) if job is None else job
        self.selected = 0
        self.mode = "V"
        self.logs = {}
        self.connected = None
        self.cursor = self.witness = None
        self.tested_at = None
        self.help = False
        self.drawn = None
        self.message = ""

    @property
    def phase(self):
        return self.selected, self.mode, tuple(self.logs), self.connected, self.witness, self.help

    @property
    def ready(self):
        return self.running and self.witness is not None and self.witness[0] != self.connected

    @property
    def running(self):
        return len(self.logs) == len(FEEDS) and self.connected in self.logs and self.in_range(self.connected)

    def in_range(self, feed):
        low, high = self.logs[feed]
        return low >= MIN_VOLTS and high <= MAX_VOLTS

    def next_step(self):
        if self.ready:
            return "Choose Finish level to sign off."
        if self.running:
            return "Mark when the other feed goes out of range, then log it."
        if len(self.logs) == len(FEEDS):
            return "Connect the feed that stays within the voltage limits."
        return "Compare both feeds. Log each range before connecting the recorder."

    def select(self, feed):
        if self.selected != feed:
            self.cursor = None
        self.selected = feed
        self.message = ""

    def instrument(self, mode):
        self.mode = mode
        self.message = ""

    def record(self, feed):
        reading = voltage(self.job, feed, "Scope")
        self.logs[feed] = reading.value - reading.amplitude, reading.value + reading.amplitude

    def unsafe_sample(self, feed, cursor):
        volts = voltage_at(voltage(self.job, feed, "Scope"), self.job, cursor / STEPS)
        return volts < MIN_VOLTS or volts > MAX_VOLTS

    def log(self, now):
        if self.mode != "Scope":
            self.message = "The meter shows the average. Use Scope to record the range."
            return
        self.record(self.selected)
        self.tested_at = now
        self.message = f"Feed {FEEDS[self.selected]} range recorded."
        if self.cursor is not None and self.unsafe_sample(self.selected, self.cursor):
            self.witness = self.selected, self.cursor
            self.message = f"Feed {FEEDS[self.selected]} out-of-range sample recorded."
        elif not self.in_range(self.selected) and (not self.witness or self.witness[0] != self.selected):
            self.message = "Mark a spot outside the dashed lines, then log it."

    def connect(self, now):
        if len(self.logs) != len(FEEDS):
            self.message = "Log both feed ranges before connecting the recorder."
            return
        self.connected = self.selected
        self.tested_at = now
        if self.ready:
            self.message = "Recorder running. This feed stays inside its voltage range."
        elif self.running:
            self.message = "Recorder running. Mark when the other feed goes out of range."
        else:
            self.message = "Recorder cut out. Does the wave go outside the dashed lines?"

    def toggle_help(self):
        self.help = not self.help

    def capture(self):
        return {"job": self.job, "selected": self.selected, "mode": self.mode,
                "logged": tuple(self.logs), "connected": self.connected, "cursor": self.cursor,
                "witness": self.witness}

    @classmethod
    def from_record(cls, value):
        if not isinstance(value, dict):
            return None
        job, selected, mode, logged, connected = (value.get(key) for key in
                                                   ("job", "selected", "mode", "logged", "connected"))
        if type(job) is not int or not 0 <= job < len(JOBS) or type(selected) is not int or selected not in (0, 1):
            return None
        if mode not in ("V", "Scope") or not isinstance(logged, (list, tuple)) or len(logged) > 2:
            return None
        if any(type(feed) is not int or feed not in (0, 1) for feed in logged):
            return None
        check = cls(job)
        check.selected, check.mode = selected, mode
        for feed in logged:
            check.record(feed)
        if len(check.logs) == len(FEEDS) and type(connected) is int and connected in check.logs:
            check.connected = connected
        if type(cursor := value.get("cursor")) is int and 0 <= cursor <= STEPS:
            check.cursor = cursor
        witness = value.get("witness")
        if isinstance(witness, (list, tuple)) and len(witness) == 2:
            feed, cursor = witness
            if (type(feed) is int and feed in check.logs and type(cursor) is int and 0 <= cursor <= STEPS
                    and check.unsafe_sample(feed, cursor)):
                check.witness = feed, cursor
        return check

    def event(self, bay, event):
        c = bay.c
        if event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN):
            bay.game.pointer = event.pos
        if bay.game.drawn_mode != "bay" or self.drawn != self.phase or not c.targets:
            return
        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            if self.mode == "Scope" and GRAPH.collidepoint(event.pos):
                self.cursor = round((event.pos[0] - GRAPH.x) * STEPS / GRAPH.w)
                self.message = ""
            else:
                c.hit(event.pos)
            c.targets.clear()
        elif (event.type == pg.KEYDOWN and not getattr(event, "repeat", False)
              and not getattr(event, "mod", 0) & MODIFIERS):
            if self.mode == "Scope" and event.key in (pg.K_LEFT, pg.K_RIGHT):
                step = -1 if event.key == pg.K_LEFT else 1
                self.cursor = min(STEPS, max(0, (self.cursor or 0) + step))
                self.message = ""
                c.targets.clear()
            elif rect := KEYS.get(event.key):
                c.hit(rect.center)
                c.targets.clear()

    def draw(self, bay):
        c = bay.c
        self.drawn = self.phase
        c.screen.fill(NIGHT)
        c.game_button(READINGS, "Readings", partial(bay.review, 0), shortcut="Esc", picture="back")
        c.game_button(MAP, "Map", bay.leave, shortcut="M", picture="map")
        c.text("POWER THE RECORDER", 239, 33, 27, SUN, True)
        board_text.show(c, (29, 87, 1221, 49),
                        "Find a feed that stays in range. The average can hide a voltage spike.", FOAM, 25)
        for feed, rect in enumerate(SIGNALS):
            c.game_button(rect, f"Feed {FEEDS[feed]}", partial(self.select, feed),
                          active=feed == self.selected, shortcut=FEEDS[feed])
        c.game_button(DC, "DC meter", partial(self.instrument, "V"),
                      active=self.mode == "V", shortcut="1", picture="meter")
        c.game_button(SCOPE, "Scope", partial(self.instrument, "Scope"),
                      active=self.mode == "Scope", shortcut="4")
        age = None if c.reduced_motion or self.tested_at is None else c.animation_time - self.tested_at
        self.draw_trace(c, age)
        self.draw_recorder(c, age)
        for feed, x in enumerate((29, 654)):
            card = pg.Rect(x, 571, 597, 81)
            c.box(card, PANEL, EDGE)
            text = "No range logged"
            if feed in self.logs:
                text = "{:.2f} to {:.2f} V".format(*self.logs[feed])
            c.text(f"Feed {FEEDS[feed]}", x + 17, 591, 28, CYAN, True)
            c.text(text, x + 232, 582 if self.witness and self.witness[0] == feed else 593,
                   27, WHITE if feed in self.logs else MUTED)
            if self.witness and self.witness[0] == feed:
                c.text("Outside range marked", x + 232, 616, 22, GOLD)
        c.game_button(LOG, "Log range", partial(self.log, c.animation_time), MINT, INK, shortcut="Enter")
        c.game_button(POWER, f"Connect feed {FEEDS[self.selected]}", partial(self.connect, c.animation_time),
                      TILE, WHITE, shortcut="C", picture="bolt")
        c.game_button(HELP, "Hide hint" if self.help else "Ask Triple T", self.toggle_help,
                      shortcut="H", picture="book")
        if self.ready:
            c.game_button(FINISH, "Finish level", bay.finish_recorder, MINT, INK, shortcut="F", primary=True)
        board_text.show(c, (29, 653, 1197, 37), self.message or self.next_step(), FOAM, 23)
        if self.help:
            triple_t.portrait(c, 614, 754, 57, bay.game.now, pointing=True)
            board_text.show(c, (655, 697, 282, 60),
                            "The scope shows the whole wave. Check both dashed lines.", SUN, 21, rows=2)

    def draw_trace(self, c, age):
        reading = voltage(self.job, self.selected, self.mode)
        c.box(GRAPH.inflate(75, 36), PANEL, EDGE)

        def y(volts):
            return GRAPH.bottom - round(volts * GRAPH.h / 5)

        c.box(GRAPH, DEEP, EDGE)
        c.box((GRAPH.x, y(MAX_VOLTS), GRAPH.w, y(MIN_VOLTS) - y(MAX_VOLTS)), "#184944")
        for volts in range(6):
            height = y(volts)
            center(c, f"{volts} V", (GRAPH.left - 22, height), 18, FOAM)
            if volts in (MIN_VOLTS, MAX_VOLTS):
                for x in range(GRAPH.x, GRAPH.right - 6, 16):
                    pg.draw.line(c.screen, GOLD, (x, height), (x + 8, height), 2)
            else:
                pg.draw.line(c.screen, EDGE, (GRAPH.x, height), (GRAPH.right, height))
        for n in range(1, 10):
            x = GRAPH.x + n * GRAPH.w // 10
            pg.draw.line(c.screen, EDGE, (x, GRAPH.top), (x, GRAPH.bottom))
        # The two instruments use the same voltage scale and the grid covers two periods.
        points = [(GRAPH.x + dx, y(voltage_at(reading, self.job, dx / GRAPH.w))) for dx in range(GRAPH.w + 1)]
        pg.draw.lines(c.screen, WHITE, False, points, 4)
        if age is not None and self.mode == "Scope" and 0 <= age < .34:
            x, height = points[round(GRAPH.w * age / .34)]
            pg.draw.line(c.screen, CYAN, (x, GRAPH.top), (x, GRAPH.bottom), 2)
            pg.draw.circle(c.screen, MINT, (x, height), 5)
        if self.mode != "Scope":
            label = f"DC average   {reading.value:.2f} V"
        elif self.cursor is None:
            label = "Click wave or use Left / Right"
        else:
            position = self.cursor / STEPS
            volts = voltage_at(reading, self.job, position)
            x, height = GRAPH.x + round(position * GRAPH.w), y(volts)
            ink = GOLD if volts < MIN_VOLTS or volts > MAX_VOLTS else CYAN
            pg.draw.line(c.screen, ink, (x, GRAPH.top), (x, GRAPH.bottom), 2)
            pg.draw.circle(c.screen, NIGHT, (x, height), 9)
            pg.draw.circle(c.screen, ink, (x, height), 7, 3)
            label = f"Marked   {position * TRACE_MS:.2f} ms · {volts:.2f} V"
        center(c, label, (GRAPH.centerx, 548), 25, CYAN)

    def draw_recorder(self, c, age):
        c.box(RECEIVER, PANEL, EDGE)
        center(c, "RECORDER", (RECEIVER.centerx, 182), 27, SUN)
        c.box((968, 217, 251, 109), "#132b42", CYAN if self.running else EDGE)
        status, ink = "Unpowered", MUTED
        if self.connected is not None:
            status, ink = ("Recording", MINT) if self.running else ("Power cutout", GOLD)
        center(c, status, (RECEIVER.centerx, 290), 28, ink)
        if self.running:
            for i, height in enumerate((6, 13, 23, 17, 9, 16, 21, 10, 6)):
                c.box((1019 + 17 * i, 253 - height // 2, 7, height), ink)
        elif self.connected is not None:
            low, high = self.logs[self.connected]
            limits = []
            if low < MIN_VOLTS:
                limits.append(f"Below {MIN_VOLTS} V")
            if high > MAX_VOLTS:
                limits.append(f"Above {MAX_VOLTS} V")
            center(c, "  ·  ".join(limits), (RECEIVER.centerx, 312), 19, GOLD)
        if age is not None and self.connected is not None and 0 <= age < .25:
            c.box((971, 222, round(243 * age / .25), 3), ink)
        center(c, f"Allowed   {MIN_VOLTS}–{MAX_VOLTS} V", (RECEIVER.centerx, 371), 27, GOLD)
        current = "No feed connected" if self.connected is None else f"Connected to feed {FEEDS[self.connected]}"
        center(c, current, (RECEIVER.centerx, 422), 22, FOAM)
