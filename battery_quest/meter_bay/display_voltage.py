"""Verify an unloaded display input on a DC divider with the bench meter."""

from functools import cache, partial
from math import isclose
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


LEVEL = 4
SCREEN = "display_voltage"
ACTION = "Set the display voltage"
TARGETS = (1.25, 3.75)
ORDERS = ((1000, 3000), (3000, 1000))
CONTACTS = ("A", "B", "C", "-")
DISPLAY_PAIR = ("B", "C")
TIP_TINTS = (RED, CYAN)

READINGS = pg.Rect(25, 20, 186, 49)
MAP = pg.Rect(1036, 20, 181, 49)
PADS = tuple(pg.Rect(x - 58, 279, 116, 52) for x in (172, 484, 798, 1012))
RED_TIP = pg.Rect(52, 477, 165, 52)
BLACK_TIP = pg.Rect(228, 477, 177, 52)
CLEAR = pg.Rect(416, 477, 162, 52)
SWAP_TIPS = pg.Rect(589, 477, 177, 52)
SWAP = pg.Rect(52, 691, 263, 58)
HELP = pg.Rect(331, 691, 207, 58)
LOG = pg.Rect(690, 691, 261, 58)
FINISH = pg.Rect(969, 691, 265, 58)
KEYS = {
    pg.K_ESCAPE: READINGS, pg.K_m: MAP, pg.K_r: RED_TIP, pg.K_k: BLACK_TIP,
    pg.K_BACKSPACE: CLEAR, pg.K_s: SWAP_TIPS, pg.K_x: SWAP, pg.K_h: HELP, pg.K_RETURN: LOG,
    pg.K_KP_ENTER: LOG, pg.K_f: FINISH, pg.K_KP_MINUS: PADS[-1],
    **dict(zip((pg.K_a, pg.K_b, pg.K_c, pg.K_MINUS), PADS, strict=True)),
}


def net(contact):
    """The blue return pad and C share the same wire."""
    return "C" if contact == "-" else contact


@cache
def read(order, red, black):
    """Use the two physical resistors and the ideal voltmeter without loading the tap."""
    high, low = ORDERS[order]
    branches = (("A", "B", high), ("B", "C", low))
    return measure("V", net(red), net(black), branches, {"A": 5, "C": 0}).value


def volts(value):
    return "—" if value is None else f"{value:.2f} V"


def valid_index(value):
    return type(value) is int and value in (0, 1)


@cache
def part_art(ohms):
    """Paint the same resistor bands used on the campaign board."""
    sprite = pg.Surface((54, 18), pg.SRCALPHA)
    resistor(sprite, ohms)
    return pg.transform.scale_by(sprite, 3)


class DisplayVoltage:
    """Fit the divider and certify the voltage between the display input and return."""

    def __init__(self, job=None, order=None):
        self.job = randrange(len(TARGETS)) if job is None else job
        self.order = randrange(len(ORDERS)) if order is None else order
        self.tips = [None, None]
        self.active = 0
        self.checked_tips = None
        self.help = False
        self.message = ""
        self.swapped_at = None
        self.drawn = None

    @property
    def phase(self):
        return self.order, tuple(self.tips), self.active, self.checked_tips, self.help, self.message

    @property
    def recorded(self):
        return read(self.order, *self.checked_tips) if self.checked_tips else None

    @property
    def ready(self):
        return self.checked_tips is not None and isclose(self.recorded, TARGETS[self.job], abs_tol=1e-8)

    def next_step(self):
        if self.ready:
            return "Display input verified. Finish the level."
        if self.checked_tips:
            return f"The display input measured {volts(self.recorded)}. Check the resistor order."
        return "Test the display input against the 0 V return."

    def choose_tip(self, side):
        self.active = side

    def place(self, contact):
        self.tips[self.active] = contact
        self.active = 1 - self.active
        self.message = ""

    def clear(self):
        self.tips[:] = [None, None]
        self.active = 0
        self.message = ""

    def swap_tips(self):
        if None not in self.tips:
            self.tips.reverse()
            self.message = ""

    def swap_parts(self, now=None):
        self.order = 1 - self.order
        self.checked_tips = None
        self.message = "Resistors swapped. Log a new reading."
        self.swapped_at = now

    def log(self):
        pair = tuple(map(net, self.tips))
        if None in pair:
            self.message = "Place both probes before logging a reading."
        elif pair == DISPLAY_PAIR[::-1]:
            self.message = "Black is on the display input. Swap the probes to read input above 0 V."
        elif pair != DISPLAY_PAIR:
            self.message = "This reading does not measure the display input above 0 V."
        else:
            self.checked_tips = tuple(self.tips)
            self.message = ""

    def toggle_help(self):
        self.help = not self.help

    def capture(self):
        return {"job": self.job, "order": self.order, "tips": self.tips.copy(), "active": self.active,
                "log": list(self.checked_tips) if self.checked_tips else None}

    @classmethod
    def from_record(cls, data):
        if not isinstance(data, dict) or not valid_index(data.get("job")) or not valid_index(data.get("order")):
            return None
        result = cls(data["job"], data["order"])
        tips = data.get("tips")
        if isinstance(tips, list) and len(tips) == 2 and all(tip is None or tip in CONTACTS for tip in tips):
            result.tips[:] = tips
        if valid_index(data.get("active")):
            result.active = data["active"]
        logged = data.get("log")
        if (isinstance(logged, list) and len(logged) == 2 and all(tip in CONTACTS for tip in logged)
                and tuple(map(net, logged)) == DISPLAY_PAIR):
            result.checked_tips = tuple(logged)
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
        c.text(ACTION.upper(), 246, 33, 24, SUN, True)
        c.box((52, 92, 1182, 359), PANEL, EDGE)
        c.text("DISPLAY TARGET", 878, 124, 21, WHITE, True)
        c.text(volts(TARGETS[self.job]), 975, 163, 38, MINT)
        self.draw_circuit(c)
        c.game_button(RED_TIP, "Red probe", partial(self.choose_tip, 0), TILE,
                      active=self.active == 0, shortcut="R")
        c.game_button(BLACK_TIP, "Black probe", partial(self.choose_tip, 1), TILE,
                      active=self.active == 1, shortcut="K")
        c.game_button(CLEAR, "Clear tips", self.clear, TILE)
        c.game_button(SWAP_TIPS, "Swap tips", self.swap_tips, TILE, shortcut="S", muted=None in self.tips)
        c.box((778, 477, 456, 52), INK, EDGE)
        board_text.show(c, (795, 481, 423, 44), f"Red − black   {volts(read(self.order, *self.tips))}", CYAN, 26)
        if self.checked_tips:
            color = MINT if self.ready else GOLD
            board_text.show(c, (52, 552, 916, 51), f"Tested input   {volts(self.recorded)}", color, 29)
        x = 52
        if self.help:
            triple_t.portrait(c, 90, 656, 55, bay.game.now, pointing=True)
            x = 149
        note = self.message or (
            "Which resistor sits between the display input and the 0 V return?" if self.help else self.next_step()
        )
        board_text.show(c, (x, 611, 1176 - x, 55), note, GOLD if self.message or self.help else FOAM, 23, rows=2)
        c.game_button(SWAP, "Swap resistors", partial(self.swap_parts, c.motion_time), TILE, shortcut="X")
        c.game_button(HELP, "Hide clue" if self.help else "Ask Triple T", self.toggle_help,
                      TILE, shortcut="H", picture="book")
        c.game_button(LOG, "Log reading", self.log, TILE, shortcut="Enter")
        if self.ready:
            c.game_button(FINISH, "Finish level", bay.finish_display_voltage, MINT, INK, shortcut="F", primary=True)
        else:
            board_buttons.draw(c, FINISH, "Finish level", TILE, MUTED, muted=True)

    def draw_circuit(self, c):
        y = PADS[0].centery
        now = c.motion_time
        swapping = now is not None and self.swapped_at is not None and now - self.swapped_at < .32
        c.text("+ 5 V", 129, 232, 25, RED)
        c.text("RETURN  0 V", 945, 232, 25, CYAN)
        pg.draw.line(c.screen, MUTED, PADS[0].center, PADS[-1].center, 4)
        for x, ohms in zip((328, 641), ORDERS[self.order], strict=True):
            sprite = part_art(ohms)
            bounds = sprite.get_rect(center=(x, y))
            c.screen.blit(sprite, bounds)
            if swapping:
                pg.draw.rect(c.screen, GOLD, bounds.inflate(12, 10), 2)
            center(c, f"{ohms // 1000} kΩ", (x, y + 52), 21, WHITE)
        pg.draw.lines(c.screen, GOLD, False, ((484, PADS[1].bottom), (484, 401), (819, 401)), 4)
        c.box((819, 372, 351, 56), INK, EDGE)
        center(c, "Display input", (994, 401), 24, GOLD)
        for contact, rect in zip(CONTACTS, PADS, strict=True):
            c.game_button(rect, "−" if contact == "-" else contact, partial(self.place, contact), TILE, WHITE,
                          shortcut=contact)
            for side, tip in enumerate(self.tips):
                if tip == contact:
                    x = rect.x + 21 + side * (rect.w - 42)
                    pg.draw.circle(c.screen, TIP_TINTS[side], (x, rect.y - 11), 6)
