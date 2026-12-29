"""Use signed meter readings to check two keyed dock sockets."""

from dataclasses import dataclass
from functools import cache, partial
from random import randrange

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, MINT, RED, TILE, WHITE
from battery_quest.island.guide_buttons import keycap
from battery_quest.island.island_art import FOAM, center
from battery_quest.island.island_choices import MODIFIERS
from battery_quest.meter_bay.bench_meter import measure
from battery_quest.meter_bay.rooftop import CYAN, EDGE, NIGHT, PANEL


LEVEL = 2
SCREEN = "dock_polarity"
ACTION = "Test the dock sockets"
READINGS = pg.Rect(37, 24, 203, 48)
MAP = pg.Rect(1032, 24, 176, 48)
PADS = (pg.Rect(133, 283, 167, 137), pg.Rect(431, 283, 167, 137))
PROBES = (pg.Rect(40, 535, 140, 55), pg.Rect(201, 535, 145, 55))
CLEAR = pg.Rect(367, 535, 146, 55)
SWAP = pg.Rect(534, 535, 154, 55)
PREDICTIONS = (pg.Rect(750, 545, 217, 65), pg.Rect(990, 545, 217, 65))
COMMIT = pg.Rect(750, 656, 457, 66)


@dataclass(frozen=True)
class Socket:
    job: str
    contacts: str
    square: str
    power_banks: tuple[tuple[int, int], tuple[int, int]]

    @property
    def circle(self):
        return next(contact for contact in self.contacts if contact != self.square)

    @cache
    def voltage(self, orientation, red, black):
        if not red or not black:
            return None
        nodes = dict(zip(self.contacts, self.power_banks[orientation], strict=True))
        return measure("V", red, black, (), nodes).value

    def plug_voltage(self, orientation):
        return self.voltage(orientation, self.square, self.circle)


SOCKETS = (
    Socket("Pump dock", "AB", "A", ((0, 5), (5, 0))),
    Socket("Signal pier", "CD", "D", ((0, 5), (5, 0))),
)


def valid_tips(socket, tips):
    return isinstance(tips, list) and len(tips) == 2 and all(tip in (*socket.contacts, None) for tip in tips)


def valid_sign(value):
    return type(value) is int and value in (-1, 1)


def display(value):
    if value is None:
        return "— V"
    if value == 0:
        return "0.00 V"
    return f"{value:+.2f} V"


def shape(c, pos, square, color, filled=False):
    if square:
        x, y = pos
        c.box((x - 26, y - 26, 52, 52), color if filled else NIGHT, color)
    else:
        pg.draw.circle(c.screen, color, pos, 25, 0 if filled else 3)


class DockPolarity:
    def __init__(self, layout=None):
        self.layout = randrange(1 << len(SOCKETS)) if layout is None else layout
        self.checked = []
        self.tips = [None, None]
        self.active = 0
        self.prediction = None
        self.tested = False
        self.message = ""
        self.drawn = None

    @property
    def step(self):
        return len(self.checked)

    @property
    def socket(self):
        return SOCKETS[self.step]

    @property
    def phase(self):
        return self.step, self.prediction, self.tested, tuple(self.tips), self.active

    @property
    def reading(self):
        return self.socket.voltage(self.socket_orientation, *self.tips)

    @property
    def measured(self):
        return self.reading not in (None, 0)

    @property
    def socket_orientation(self):
        return (self.layout >> self.step) & 1

    @property
    def dock_voltage(self):
        if self.tested:
            return self.socket.plug_voltage(self.socket_orientation)

    @property
    def correct(self):
        return self.tested and self.prediction * self.dock_voltage > 0

    @property
    def readings(self):
        return self.step + int(self.correct)

    @property
    def ready(self):
        return self.readings == len(SOCKETS)

    def next_step(self):
        if self.ready:
            return "Both sockets checked. Finish the level."
        if self.correct:
            return "Choose Next socket to check the other dock."
        if self.tested:
            return "Try the same socket again with the reading in view."
        return "Measure this socket and predict the plug voltage."

    def select_tip(self, index):
        if not self.tested:
            self.active = index

    def place(self, contact):
        if self.tested:
            return
        self.message = ""
        self.prediction = None
        self.tips[self.active] = contact
        self.active = 1 - self.active

    def clear(self):
        if self.tested:
            return
        self.tips[:] = None, None
        self.active = 0
        self.prediction = None
        self.message = ""

    def swap(self):
        if self.tested or None in self.tips:
            return
        self.tips.reverse()
        self.prediction = None
        self.message = ""

    def predict(self, prediction):
        if self.tested:
            return
        if self.measured:
            self.prediction = prediction
            self.message = ""
        else:
            self.message = "Put a probe on each socket contact."

    def commit(self, bay):
        if bay.screen != SCREEN:
            return
        if self.ready:
            bay.win()
            return
        if self.tested:
            passed = self.correct
            self.tested = False
            if passed:
                self.checked.append((tuple(self.tips), self.prediction))
                self.clear()
                return
            self.prediction = None
            self.message = "Keep the reading. Which contact is higher?"
            return
        if not self.measured:
            self.message = "Put a probe on each socket contact."
            return
        if self.prediction is None:
            self.message = "Choose the sign the plug will see."
            return
        self.tested = True
        self.message = ""

    @property
    def feedback(self):
        if not self.tested:
            return self.message
        if not self.correct:
            return "Prediction missed. The plug’s + pin lands on the square."
        if self.dock_voltage > 0:
            return "Square is higher. The indicator comes on."
        return "Square is lower. The protected indicator stays off."

    def capture(self):
        return {"layout": self.layout, "checked": [[list(tips), sign] for tips, sign in self.checked],
                "tips": self.tips.copy(), "active": self.active, "prediction": self.prediction, "tested": self.tested}

    @classmethod
    def from_record(cls, data):
        """Replay every passed probe pair and prediction before advancing the socket."""
        if not isinstance(data, dict) or data.keys() != {"layout", "checked", "tips", "active", "prediction", "tested"}:
            return None
        layout, checked = data.get("layout"), data.get("checked")
        if (type(layout) is not int or not 0 <= layout < 1 << len(SOCKETS)
                or not isinstance(checked, list) or len(checked) >= len(SOCKETS)):
            return None
        trial = cls(layout)
        for index, check in enumerate(checked):
            if not isinstance(check, list) or len(check) != 2:
                return None
            tips, sign = check
            socket = SOCKETS[index]
            orientation = (layout >> index) & 1
            if (not valid_tips(socket, tips) or None in tips or tips[0] == tips[1]
                    or not valid_sign(sign) or sign * socket.plug_voltage(orientation) <= 0):
                return None
            trial.checked.append((tuple(tips), sign))
        tips, active, prediction, tested = (data.get(key) for key in ("tips", "active", "prediction", "tested"))
        if (not valid_tips(trial.socket, tips) or type(active) is not int or active not in (0, 1)
                or type(tested) is not bool or (tested and prediction is None)):
            return None
        trial.tips[:] = tips
        if prediction is not None and (not valid_sign(prediction) or not trial.measured):
            return None
        trial.active, trial.prediction, trial.tested = active, prediction, tested
        return trial

    def draw(self, bay):
        c = bay.c
        self.drawn = self.phase
        c.screen.fill(NIGHT)
        c.game_button(READINGS, "Readings", bay.review, TILE, shortcut="Esc", picture="back")
        c.game_button(MAP, "Map", bay.leave, TILE, shortcut="M", picture="map")
        c.text("Dock indicator", 268, 42, 38, MINT, True)
        c.text(f"Socket {self.step + 1} / {len(SOCKETS)}", 867, 49, 25, FOAM)
        c.text("Check the wiring at two docks.", 43, 112, 30, WHITE)
        self.draw_socket(c)
        self.draw_test(c)
        for index, (rect, label, key) in enumerate(zip(PROBES, ("Red", "Black"), ("R", "K"), strict=True)):
            c.game_button(rect, label, partial(self.select_tip, index), TILE, shortcut=key,
                          active=index == self.active, muted=self.tested)
        c.game_button(CLEAR, "Clear", self.clear, TILE, shortcut="Bksp", muted=self.tested)
        c.game_button(SWAP, "Swap", self.swap, TILE, shortcut="S", muted=self.tested)
        board_text.show(c, (41, 628, 642, 100), self.feedback, FOAM, maximum=30, rows=3)

        if self.ready:
            label = "Finish level"
        elif self.correct:
            label = "Next socket"
        elif self.tested:
            label = "Try again"
        else:
            label = "Test plug"
        accent = self.tested or self.prediction is not None
        c.game_button(COMMIT, label, partial(self.commit, bay), MINT if accent else TILE,
                      INK if accent else WHITE, shortcut="Enter", primary=accent)

    def draw_socket(self, c):
        c.box((40, 178, 648, 325), PANEL, EDGE)
        center(c, self.socket.job, (364, 218), 31, WHITE)
        c.box((98, 263, 534, 190), NIGHT, EDGE)
        for contact, rect in zip(self.socket.contacts, PADS, strict=True):
            self.draw_pad(c, contact, rect)

    def draw_test(self, c):
        c.box((726, 178, 508, 146), PANEL, EDGE)
        center(c, "Voltmeter", (980, 206), 25, FOAM)
        center(c, display(self.reading), (980, 251), 49, WHITE)
        red, black = (contact or "—" for contact in self.tips)
        center(c, f"Red {red}  −  Black {black}", (980, 299), 25, WHITE)

        c.box((726, 344, 508, 143), PANEL, EDGE)
        center(c, "Indicator plug pins", (980, 371), 26, FOAM)
        state_color = MINT if self.dock_voltage and self.dock_voltage > 0 else FOAM
        for x, contact in zip((840, 1118), self.socket.contacts, strict=True):
            square = contact == self.socket.square
            shape(c, (x, 431), square, state_color, filled=True)
            center(c, "+" if square else "−", (x, 430), 34, INK)
        if self.tested:
            center(c, display(self.dock_voltage), (979, 425), 40, state_color)
            center(c, "On" if self.dock_voltage > 0 else "Off", (979, 462), 23, state_color)

        center(c, "Predict plug voltage (square − round)", (978, 519), 25, WHITE)
        for sign, rect, label, key in zip((1, -1), PREDICTIONS, ("Positive +", "Negative −"), ("Up", "Down"), strict=True):
            selected = sign == self.prediction
            c.game_button(rect, label, partial(self.predict, sign), GOLD if selected else TILE,
                          active=selected, shortcut=key, muted=self.tested and not selected)

    def draw_pad(self, c, contact, rect):
        c.game_button(rect, "", partial(self.place, contact), TILE, muted=self.tested)
        x, y = rect.center
        red, black = self.tips
        color = RED if red == contact else CYAN if black == contact else FOAM
        shape(c, (x, y - 15), contact == self.socket.square, color)
        cap = pg.transform.scale_by(keycap(contact), 1.25)
        c.screen.blit(cap, cap.get_rect(center=(x, y + 38)))
        if red == contact:
            pg.draw.circle(c.screen, RED, (x - 50, y - 15), 9)
        if black == contact:
            pg.draw.circle(c.screen, CYAN, (x + 50, y - 15), 9)

    def event(self, bay, event):
        c = bay.c
        if event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN):
            bay.game.pointer = event.pos
        if bay.game.drawn_mode != "bay" or self.drawn != self.phase or not c.targets:
            return
        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            c.hit(event.pos)
        elif (event.type == pg.KEYDOWN and not getattr(event, "repeat", False)
              and not getattr(event, "mod", 0) & MODIFIERS):
            keys = {pg.key.key_code(name.lower()): rect
                    for name, rect in zip(self.socket.contacts, PADS, strict=True)}
            keys.update({pg.K_r: PROBES[0], pg.K_k: PROBES[1], pg.K_BACKSPACE: CLEAR,
                         pg.K_s: SWAP, pg.K_ESCAPE: READINGS, pg.K_m: MAP, pg.K_UP: PREDICTIONS[0],
                         pg.K_DOWN: PREDICTIONS[1], pg.K_RETURN: COMMIT, pg.K_KP_ENTER: COMMIT})
            if target := keys.get(event.key):
                c.hit(target.center)
            elif event.key == pg.K_TAB:
                self.select_tip(1 - self.active)
            else:
                return
        else:
            return
        c.targets.clear()
