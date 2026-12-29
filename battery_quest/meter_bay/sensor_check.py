"""Use a voltage measurement to locate the bad tap in a pair of sensor circuits."""

from functools import partial
from random import choice

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import INK, MINT, MUTED, TILE, WHITE
from battery_quest.common.wiring import strip
from battery_quest.island.island_art import FOAM, SUN, center
from battery_quest.island.island_board import BOARD, address, point
from battery_quest.island.island_choices import MODIFIERS
from battery_quest.meter_bay import triple_t
from battery_quest.meter_bay.bench_board import draw_bench, pad, probe_target
from battery_quest.meter_bay.bench_drafts import restore_probe
from battery_quest.meter_bay.bench_lessons import Rig
from battery_quest.meter_bay.bench_meter import measure
from battery_quest.meter_bay.bench_motion import MeterMotion
from battery_quest.meter_bay.bench_session import Experiment
from battery_quest.meter_bay.rooftop import CYAN, EDGE, NIGHT, PANEL


LEVEL = 5
TAPS = ("B", "E")
LETTERS = "+-ABCDEF"
NOTES = pg.Rect(18, 18, 172, 49)
MAP = pg.Rect(1047, 18, 154, 49)
LOG = pg.Rect(940, 619, 322, 57)
TAGS = (pg.Rect(940, 690, 155, 60), pg.Rect(1107, 690, 155, 60))
CLEAR = pg.Rect(18, 619, 195, 53)
SWAP = pg.Rect(225, 619, 195, 53)
MOVE = {"red": pg.Rect(432, 619, 239, 53), "black": pg.Rect(683, 619, 240, 53)}
HELP = pg.Rect(18, 686, 195, 64)


def rig(fault):
    """Build two dividers across the same rails, one with an out-of-spec lower resistor."""
    # Upper circuit runs right to left. Lower circuit runs left to right.
    return Rig("ABCDEF", (("C", "B", 1000), ("B", "A", 3000 if fault == "B" else 1000),
                          ("D", "E", 1000), ("E", "F", 3000 if fault == "E" else 1000)),
               ("+C", "A-", "+D", "F-"), hidden=(1, 3))


def at_pair(bench, red, black):
    """Solve this exact voltmeter connection on either candidate circuit."""
    return measure("V", bench.net(red), bench.net(black), bench.resistor_branches(),
                   {bench.net("+"): bench.rig.volts, bench.net("-"): 0})


def contact_name(tip):
    """Retain the visible pad letter on any of its physical contacts."""
    if tip is None:
        return "—"
    for name in LETTERS:
        if strip(pad(name)) == strip(tip):
            return "−" if name == "-" else name
    return address(tip).split(" / ")[-1]


class SensorCheck:
    """Keep the repair report separate from the original two notebook readings."""

    def __init__(self, fault=None):
        self.fault = fault if fault in TAPS else choice(TAPS)
        self.fixtures = {tap: Experiment(LEVEL, rig=rig(tap)) for tap in TAPS}
        self.bench = self.fixtures[self.fault]
        self.motion = MeterMotion()
        self.witness = None
        self.tagged = False
        self.note = ""
        self.help = False
        self.drawn = None

    @property
    def phase(self):
        if self.tagged:
            return "finish"
        return "tag" if self.witness else "test"

    def evidence(self, red, black):
        """Accept any valid physical pair with distinct meter values across candidates."""
        if not red or not black or red == black:
            return None
        results = {name: at_pair(bench, red, black) for name, bench in self.fixtures.items()}
        a, b = (results[tap] for tap in TAPS)
        if a.value is not None and b.value is not None and round(a.value, 2) != round(b.value, 2):
            return results[self.fault]
        return None

    def log(self):
        bench = self.bench
        if self.tagged or bench.moving:
            return
        bench.message = ""
        reading = bench.read()
        if reading is None:
            self.note = "Place both probes to take a reading."
        elif reading.error:
            self.note = reading.error
        elif self.evidence(bench.red, bench.black):
            self.witness = bench.red, bench.black
            self.note = "This reading separates the two faults. Tag the sensor that needs service."
        else:
            self.note = f"{bench.value_label(reading)} either way. Try a different pair of contacts."

    def tag(self, tap):
        if not self.witness or self.tagged or self.bench.moving:
            return
        self.bench.message = ""
        if tap != self.fault:
            self.note = "That tag doesn’t fit the test. Look at the signed reading and the normal tap voltage."
            return
        self.tagged = True

    def capture(self):
        """Keep actual contacts and the selected circuit. Recompute evidence on reload."""
        def saved(contact):
            return list(contact) if contact else None

        return {"fault": self.fault, "tips": [saved(self.bench.red), saved(self.bench.black)],
                "witness": [saved(tip) for tip in self.witness] if self.witness else None,
                "tag": self.fault if self.tagged else None}

    @classmethod
    def from_record(cls, record):
        """Reject malformed state while leaving the older notebook loadable."""
        if not isinstance(record, dict) or record.get("fault") not in TAPS:
            return None
        try:
            red, black = map(restore_probe, record["tips"])
            if black and (not red or red == black):
                raise ValueError("Probe pair")
            test = cls(record["fault"])
            test.bench.red, test.bench.black = red, black
            witness = record.get("witness")
            if witness is not None:
                first, second = map(restore_probe, witness)
                if test.evidence(first, second):
                    test.witness = first, second
                    test.tagged = record.get("tag") == test.fault
            return test
        except (KeyError, TypeError, ValueError):
            return None

    def place(self, h):
        self.bench.message = ""
        self.bench.probe(h)

    def clear(self):
        self.bench.message = ""
        self.bench.clear()

    def toggle_help(self):
        self.help = not self.help

    def event(self, bay, event):
        """Only the probe controls and actions on the painted stage accept input."""
        c, bench = bay.c, self.bench
        if bay.game.drawn_mode != "bay" or self.drawn != self.phase or not c.targets:
            return
        if event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN):
            bay.game.pointer = event.pos
        if event.type == pg.MOUSEBUTTONDOWN:
            if BOARD.collidepoint(event.pos) and not self.tagged:
                if event.button == 3:
                    bench.cancel_move() if bench.moving else self.clear()
                elif event.button == 1:
                    h, note = probe_target(bench.rig, event.pos)
                    if h:
                        self.place(h)
                    else:
                        bench.message = note
                        self.motion.reject(c, event.pos)
            elif event.button == 1:
                c.hit(event.pos)
            return
        if event.type != pg.KEYDOWN or getattr(event, "repeat", False):
            return
        mod, key = getattr(event, "mod", 0) & MODIFIERS, event.key
        if mod and (key not in (pg.K_EQUALS, pg.K_PLUS) or mod & ~pg.KMOD_SHIFT):
            return
        if key == pg.K_ESCAPE and bench.moving:
            bench.cancel_move()
            return
        if not self.tagged and bench.next_tip:
            letter = {pg.K_KP_PLUS: "+", pg.K_EQUALS: "+", pg.K_KP_MINUS: "-"}.get(key)
            if letter is None:
                letter = next((name for name in LETTERS if key == ord(name.lower())), None)
            if letter:
                self.place(pad(letter))
                c.press(point(pad(letter)))
                return
        shortcuts = {pg.K_ESCAPE: NOTES, pg.K_m: MAP, pg.K_h: HELP, pg.K_BACKSPACE: CLEAR,
                     pg.K_s: SWAP, pg.K_r: MOVE["red"], pg.K_k: MOVE["black"],
                     pg.K_1: TAGS[0], pg.K_KP1: TAGS[0], pg.K_2: TAGS[1], pg.K_KP2: TAGS[1],
                     pg.K_RETURN: LOG, pg.K_KP_ENTER: LOG}
        if rect := shortcuts.get(key):
            c.hit(rect.center)

    def draw(self, bay):
        c, bench = bay.c, self.bench
        self.drawn = self.phase
        c.screen.fill(NIGHT)
        c.game_button(NOTES, "Readings", bay.ask, TILE, shortcut="Esc", picture="back")
        c.game_button(MAP, "Map", bay.leave, TILE, shortcut="M", picture="map")
        c.text("SENSOR CHECK", 222, 30, 27, SUN, True)
        self.draw_ticket(c)
        reading = bench.read()
        self.motion.watch(c, bench)
        draw_bench(c, bench, reading, None, bay.game.pointer, bay.game.now, motion=self.motion)
        self.draw_meter(c, reading)
        if not self.tagged:
            c.game_button(CLEAR, "Clear tips", self.clear, shortcut="Bksp")
            if bench.black:
                c.game_button(SWAP, "Swap tips", bench.swap, shortcut="S")
                for color, rect in MOVE.items():
                    c.game_button(rect, f"Move {color}", partial(bench.move_tip, color),
                                  active=bench.moving == color, shortcut="R" if color == "red" else "K",
                                  picture="probe" if color == "red" else "probe_black")
        c.game_button(HELP, "Hide hint" if self.help else "Ask Triple T", self.toggle_help, shortcut="H", picture="book")
        self.draw_note(bay)
        if self.tagged:
            c.game_button(LOG, "Finish level", bay.finish_sensor, MINT, INK, shortcut="Enter", primary=True)
        else:
            c.game_button(LOG, "Log test", self.log, MINT, INK, shortcut="Enter", primary=True,
                          muted=bool(bench.moving))
            if self.witness:
                for i, (rect, tap) in enumerate(zip(TAGS, TAPS, strict=True), 1):
                    c.game_button(rect, f"Tag {tap}", partial(self.tag, tap), shortcut=str(i),
                                  muted=bool(bench.moving))

    def draw_ticket(self, c):
        c.box((18, 81, 1244, 66), PANEL, EDGE)
        board_text.show(c, (34, 87, 692, 52), "One sensor is reading high. Find it and tag it.", WHITE, 27)
        c.box((753, 93, 2, 42), EDGE)
        board_text.show(c, (776, 87, 466, 52), "Normal at B and E     2.50 V above −", MINT, 25)

    def draw_meter(self, c, reading):
        c.box((940, 162, 322, 446), PANEL, EDGE)
        center(c, "DC VOLTMETER", (1101, 200), 23, CYAN, True)
        c.box((957, 237, 288, 97), "#081f25", "#5e8798")
        actual = self.bench.value_label(reading) if reading and reading.value is not None else "— V"
        board_text.show(c, (962, 244, 278, 82), actual, MINT, 51, centered=True)
        for i, color in enumerate(("red", "black")):
            label = contact_name(getattr(self.bench, color))
            tint = "#ffb4a7" if color == "red" else FOAM
            center(c, f"{color.title()}  {label}", (1030 + 141 * i, 360), 22, tint)
        c.box((961, 397, 280, 2), EDGE)
        if self.witness:
            red, black = self.witness
            saved = self.evidence(red, black)
            center(c, "RECORDED TEST", (1101, 439), 21, CYAN, True)
            center(c, self.bench.value_label(saved), (1101, 482), 33, MINT)
            for i, tip in enumerate((red, black)):
                name = contact_name(tip)
                center(c, f"{'Red' if i == 0 else 'Black'}  {name}", (1030 + 141 * i, 529), 18, FOAM)
        else:
            center(c, "No useful test logged", (1101, 480), 22, MUTED)
        if self.tagged:
            c.box((975, 551, 252, 40), "#153c3d", MINT)
            board_text.show(c, (983, 554, 236, 30), f"SENSOR {self.fault} TAGGED", MINT, 23, centered=True)

    def draw_note(self, bay):
        c, bench = bay.c, self.bench
        hint = "The + and − rails only tell me about the supply. Where can I test a sensor’s own voltage?"
        prompt = ("Use the recorded test to tag a sensor, or take another reading." if self.witness
                  else "Click a contact or type its label for each probe.")
        if bench.moving:
            prompt = f"Place {bench.moving}, or press Esc to keep the pair."
        text = (f"Sensor {self.fault} tagged for service." if self.tagged
                else bench.message or (hint if self.help else self.note or prompt))
        x = 235
        if self.help:
            triple_t.portrait(c, 271, 756, 69, bay.game.now, pointing=True)
            x = 323
        board_text.show(c, (x, 686, 918 - x, 64), text, SUN if bench.message or self.help else FOAM, 24, rows=2)
