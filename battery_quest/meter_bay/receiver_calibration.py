"""Use a passive divider to fit a signal into a receiver's voltage range."""

from functools import cache, partial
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


LEVEL = 19
SCREEN = "receiver_calibration"
ACTION = "Calibrate the receiver"
SPARES = (560, 680, 1000, 1500, 2000, 3300)
START = SPARES.index(1000)
RETURN_OHMS = 1000
# Each receiver has its own accepted peak-to-peak swing and source rate.
JOBS = ((1.25, 1.70, 800), (2.30, 2.70, 1200))
WINDOW_SECONDS = .0025
INPUT, TAP = "A", "B"

READINGS = pg.Rect(25, 22, 196, 52)
MAP = pg.Rect(1045, 22, 180, 52)
CARDS = tuple(pg.Rect(x, 151, 598, 262) for x in (30, 652))
PROBES = tuple(pg.Rect(card.x + 17, card.y + 11, 201, 45) for card in CARDS)
CHOICES = tuple(pg.Rect(45 + 200 * i, 561, 182, 58) for i in range(len(SPARES)))
HELP = pg.Rect(28, 695, 226, 56)
LOG = pg.Rect(939, 694, 308, 58)
PART_KEYS = (pg.K_1, pg.K_2, pg.K_3, pg.K_4, pg.K_5, pg.K_6)
KEYPAD_PARTS = (pg.K_KP1, pg.K_KP2, pg.K_KP3, pg.K_KP4, pg.K_KP5, pg.K_KP6)
KEYS = {pg.K_ESCAPE: READINGS, pg.K_m: MAP, pg.K_h: HELP, pg.K_a: PROBES[0], pg.K_b: PROBES[1],
        pg.K_RETURN: LOG, pg.K_KP_ENTER: LOG, **dict(zip(PART_KEYS, CHOICES, strict=True)),
        **dict(zip(KEYPAD_PARTS, CHOICES, strict=True))}


@cache
def scope_read(job, part, probe):
    """Read the selected point with the bench solver and the actual common ground."""
    branches = ((INPUT, TAP, SPARES[part]), (TAP, "0", RETURN_OHMS))
    return measure("Scope", probe, "0", branches, {INPUT: 2.5, "0": 0}, wave=(INPUT, 2, JOBS[job][2]))


def part_index(value):
    return type(value) is int and 0 <= value < len(SPARES)


class ReceiverCalibration:
    """Keep the current part separate from the logged tap trace."""

    def __init__(self, job=None):
        self.job = randrange(len(JOBS)) if job is None else job
        self.part = START
        self.probe = INPUT
        self.input_logged = False
        self.tap_part = None
        self.tap_current = False
        self.help = False
        self.drawn = None
        self.last_log = None

    @property
    def phase(self):
        return self.part, self.probe, self.input_logged, self.tap_part, self.tap_current, self.help

    @property
    def readings(self):
        return int(self.input_logged) + int(self.tap_part is not None)

    @property
    def tap_state(self):
        if self.tap_part is None:
            return "Unmeasured"
        if not self.tap_current:
            return "Previous test"
        swing = 2 * scope_read(self.job, self.part, TAP).amplitude
        low, high, _ = JOBS[self.job]
        if swing < low:
            return "Too low"
        if swing > high:
            return "Too high"
        return "In range"

    @property
    def ready(self):
        return self.input_logged and self.tap_state == "In range"

    def select(self, part):
        if part != self.part:
            self.part = part
            self.tap_current = False

    def choose_probe(self, probe):
        self.probe = probe

    def log(self, now):
        if self.probe == INPUT:
            self.input_logged = True
        else:
            self.tap_part = self.part
            self.tap_current = True
        self.last_log = self.probe, now

    def capture(self):
        return {"job": self.job, "part": self.part, "probe": self.probe,
                "input_logged": self.input_logged, "tap_part": self.tap_part, "tap_current": self.tap_current}

    @classmethod
    def from_record(cls, data):
        if not isinstance(data, dict):
            return None
        job, part = data.get("job"), data.get("part")
        if type(job) is not int or not 0 <= job < len(JOBS) or not part_index(part):
            return None
        attempt = cls(job)
        attempt.part = part
        if data.get("probe") in (INPUT, TAP):
            attempt.probe = data["probe"]
        attempt.input_logged = data.get("input_logged") is True
        if part_index(data.get("tap_part")):
            attempt.tap_part = data["tap_part"]
            attempt.tap_current = attempt.tap_part == part and data.get("tap_current") is True
        return attempt

    def toggle_help(self):
        self.help = not self.help

    def next_step(self):
        if self.ready:
            return "Both readings verified. Finish the level."
        if not self.input_logged or self.tap_part is None:
            return "Log the input and tap so you can compare their waves."
        if not self.tap_current:
            return "Part changed. Log the tap to test the installed resistor."
        return f"Tap swing is {self.tap_state.lower()} for this receiver. Try another resistor."

    def hint(self):
        if self.tap_state == "Too high":
            return "The tap swings too far. What changes if the input resistor is larger?"
        if self.tap_state == "Too low":
            return "The tap swings too little. What changes if the input resistor is smaller?"
        return "Compare the height and the spacing of the waves. Which changed at the tap?"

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
              and not getattr(event, "mod", 0) & MODIFIERS and (rect := KEYS.get(event.key))):
            c.hit(rect.center)
            c.targets.clear()

    def draw(self, bay):
        c = bay.c
        self.drawn = self.phase
        c.screen.fill(NIGHT)
        c.game_button(READINGS, "Readings", partial(bay.review, 0), TILE, shortcut="Esc", picture="back")
        c.game_button(MAP, "Map", bay.leave, TILE, shortcut="M", picture="map")
        c.text("CALIBRATE THE RECEIVER", 246, 34, 25, SUN, True)
        low, high, _ = JOBS[self.job]
        c.box((30, 86, 1220, 51), PANEL, EDGE)
        board_text.show(c, (49, 90, 594, 43), f"Receiver swing   {low:.2f}–{high:.2f} Vpp", CYAN, 24)
        board_text.show(c, (665, 90, 567, 43), "Fit the voltage swing. Keep the signal's rhythm.", FOAM, 23)
        for card, button, probe in zip(CARDS, PROBES, (INPUT, TAP), strict=True):
            self.draw_trace(c, card, button, probe)
        self.draw_circuit(c)
        for i, rect in enumerate(CHOICES):
            c.game_button(rect, f"{SPARES[i]:,} Ω", partial(self.select, i),
                          active=self.part == i, shortcut=str(i + 1))
        c.game_button(HELP, "Hide hint" if self.help else "Ask Triple T", self.toggle_help,
                      shortcut="H", picture="book")
        x = 269
        if self.help:
            triple_t.portrait(c, 290, 752, 60, bay.game.now, pointing=True)
            x = 336
        board_text.show(c, (x, 692, 908 - x, 67), self.hint() if self.help else self.next_step(),
                        SUN if self.help else FOAM, 24, rows=2)
        if self.ready:
            label, action = "Finish level", bay.finish_receiver
        else:
            label = "Log input" if self.probe == INPUT else "Log tap"
            action = partial(self.log, c.animation_time)
        c.game_button(LOG, label, action, MINT, INK, shortcut="Enter", primary=True)

    def draw_trace(self, c, card, button, probe):
        is_input = probe == INPUT
        c.box(card, PANEL, EDGE)
        c.game_button(button, "Input A" if is_input else "Tap B", partial(self.choose_probe, probe),
                      active=self.probe == probe, shortcut=probe)
        graph = pg.Rect(card.x + 60, card.y + 68, card.w - 78, 137)
        c.box(graph, DEEP, EDGE)
        for i in range(1, 5):
            y = graph.bottom - i * graph.h // 5
            pg.draw.line(c.screen, EDGE, (graph.left, y), (graph.right - 1, y))
        for i in range(1, 5):
            x = graph.left + i * graph.w // 5
            pg.draw.line(c.screen, EDGE, (x, graph.top), (x, graph.bottom - 1))
        center(c, "5 V", (card.x + 31, graph.top + 4), 20, MUTED)
        center(c, "0 V", (card.x + 31, graph.bottom - 4), 20, MUTED)
        center(c, "0", (graph.left, graph.bottom + 15), 18, MUTED)
        center(c, "2.5 ms", (graph.right - 32, graph.bottom + 15), 18, MUTED)
        tested = self.tap_part
        if is_input:
            tested = START if self.input_logged else None
        if tested is None:
            center(c, "Unmeasured", graph.center, 25, MUTED)
            return
        reading = scope_read(self.job, tested, probe)
        state = "Source" if is_input else self.tap_state
        stale = not is_input and not self.tap_current
        color = MINT if state in ("Source", "In range") else MUTED if stale else GOLD
        footer = "Input logged" if is_input else f"{SPARES[tested]:,} Ω test   ·   {state}"
        if (not is_input and self.tap_current and self.input_logged
                and reading.frequency == scope_read(self.job, START, INPUT).frequency):
            footer += "   ·   Same rate"
        center(c, footer, (graph.centerx, card.bottom - 18), 19, color)
        center(c, f"{2 * reading.amplitude:.2f} Vpp    {reading.frequency:,g} Hz",
               (card.right - 170, button.centery), 23, MUTED if stale else WHITE)
        points = []
        span = graph.w - 1
        for x in range(1, span):
            angle = tau * reading.frequency * WINDOW_SECONDS * x / span + reading.phase
            volts = reading.value + reading.amplitude * sin(angle)
            points.append((graph.left + x, graph.bottom - 1 - round(volts * (graph.h - 2) / 5)))
        pg.draw.lines(c.screen, color, False, points, 3)
        if self.last_log and not c.reduced_motion and probe == self.last_log[0] and not stale:
            age = c.animation_time - self.last_log[1]
            if 0 <= age < .32:
                x = graph.left + 1 + round((graph.w - 3) * age / .32)
                pg.draw.line(c.screen, FOAM, (x, graph.top + 2), (x, graph.bottom - 2), 2)

    def draw_circuit(self, c):
        c.box((30, 431, 1220, 205), PANEL, EDGE)
        y = 478
        pg.draw.line(c.screen, FOAM, (180, y), (1060, y), 4)
        center(c, "Input A", (110, y), 24, FOAM)
        center(c, "Ground −", (1140, y), 24, FOAM)
        for x, label in ((394, f"{SPARES[self.part]:,} Ω"), (829, "1,000 Ω fixed")):
            c.box((x - 105, y - 23, 210, 46), DEEP, SUN if x == 394 else EDGE)
            center(c, label, (x, y), 22, SUN if x == 394 else FOAM)
        pg.draw.line(c.screen, CYAN, (612, y), (612, y + 35), 3)
        pg.draw.circle(c.screen, MINT if self.ready else CYAN, (612, y), 7)
        center(c, "Receiver tap B", (612, y + 53), 22, MINT if self.ready else CYAN)
        center(c, "Replace the left resistor", (226, 537), 20, WHITE)
        self.draw_range(c)

    def draw_range(self, c):
        """Put the acceptable swing on a magnitude ruler, separate from the wave's DC level."""
        ruler = pg.Rect(835, 518, 369, 16)
        low, high, _ = JOBS[self.job]
        c.box(ruler, DEEP, EDGE)
        left, right = (ruler.x + round(ruler.w * volts / 4) for volts in (low, high))
        c.box((left, ruler.top + 2, right - left, ruler.h - 4), CYAN)
        if self.tap_current:
            swing = 2 * scope_read(self.job, self.tap_part, TAP).amplitude
            x = ruler.x + round(ruler.w * swing / 4)
            pg.draw.polygon(c.screen, WHITE, ((x - 6, ruler.top - 8), (x + 6, ruler.top - 8), (x, ruler.top + 1)))
        center(c, "0", (ruler.left, 547), 18, FOAM)
        center(c, "Receiver range", (ruler.centerx, 547), 18, CYAN)
        center(c, "4 Vpp", (ruler.right - 16, 547), 18, FOAM)
