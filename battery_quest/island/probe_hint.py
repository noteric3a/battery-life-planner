"""Trace an open hand probe without changing a real measurement or moving a lead."""

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.common.wiring import TOP_MINUS, TOP_PLUS, hole, strip
from battery_quest.island import island_board as board
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, EDGE, SEA, SUN, center
from battery_quest.island.island_circuit import Circuit, pin_holes
from battery_quest.island.island_levels import Lesson
from battery_quest.island.island_meter import Probe, difference, lead_voltages, open_tip_note
from battery_quest.island.practice_choice import choose, draw_choice
from battery_quest.island.rail_closeup import ColumnDetail, RowDetail
from battery_quest.island.strip_guide import StripGuide

GROUND, TEST = hole(0, 0, TOP_MINUS), hole(0, 3, 3)
FIXED = hole(0, 3, 1)
ENDS = tuple(hole(0, 6, row) for row in (TOP_PLUS, TOP_MINUS, 1))
CONTROLS = tuple(pg.Rect(118 + 354 * i, 491, 335, 65) for i in range(3))
PROBES = (("Red", "#bc3537", "+"), ("Black", "#17243b", "−"))
RAILS = (("#b53739", "+5 V"), ("#175e93", "0 V"))


def socket(h):
    _, _, col, row = h
    return 294 + 61 * col, 181 + 78 * (row + 2) if row < 0 else 321 + 30 * row


CONTACTS = tuple(pg.Rect(socket(h), (1, 1)).inflate(68, 68) for h in ENDS)


def open_contact(g, *, include_hidden=False):
    """Prefer a visible, parked tip. Find can also recover one outside this board's crop."""
    if (g.mode != "play" or not g.number or not g.tips or g.circuit.short
            or g.moving_tip is not None or not g.meter_keys_available):
        return
    first = None
    for i in ((0,) if g.red_open else g.open_tips):
        h = g.tips[i]
        if h[1] != g.page:
            continue
        if g.view.crop.collidepoint(board.point(h)):
            return h
        if include_hidden and first is None:
            first = h
    return first


class ProbeGuide(StripGuide):
    """Give the floating tip a known voltage on an independent example circuit."""

    def __init__(self, game, target):
        super().__init__(game, target)
        self.index = game.tips.index(target)
        color = PROBES[self.index][0].lower()
        if strip(target)[0] == "bus":
            self.detail = RowDetail(game, target, open_probe=PROBES[self.index])
            where = "This row has no supply."
        else:
            self.detail = ColumnDetail(game, target, open_probe=PROBES[self.index])
            where = f"{self.detail.span} share a strip."
        if game.number == 23 and game.has_task_help and not game.ready:
            action = "Clear tips" if len(game.tips) == 1 else f"Move {color}"
            clue = f"Try {action} for another hole. Return to lab meter for the wave."
        elif len(game.tips) == 1:
            clue = f"Use Clear tips to try another strip. {where}"
        elif len(game.open_tips) == 2:
            clue = f"Try Move {color} on another strip. Both tips need a known voltage."
        else:
            other = PROBES[1 - self.index][0].lower()
            clue = f"Keep {other} still. Try Move {color}. {where}"
        intro = open_tip_note(game)
        self.lines = (
            intro + (" Its voltage is unknown." if len(game.open_tips) < 2 else ""),
            "Move the gold wire with 1, 2 or 3. Can you get 0.00 V?",
            clue,
        )
        self.origin = socket(ENDS[2])
        self.changed = None
        self.connect(2)

    def connect(self, index):
        lesson = Lesson("Open probe", "", "", (), (), table=("",))
        circuit = Circuit(lesson, pin_holes(lesson, ()), ((FIXED, ENDS[index]),))
        tips = (GROUND, TEST) if self.index else (TEST, GROUND)
        self.choice = index
        self.leads = lead_voltages(circuit, Probe("Practice", *tips))
        self.signal = difference(self.leads)

    def reply(self):
        if self.signal is None:
            return Reaction("The jumper joins two strips. Where could they get a voltage?", "?")
        if self.signal[0] == 0:
            return Reaction("Both tips read 0 V. Equal voltages give a real zero!")
        lower = "lower" if self.signal[0] < 0 else "higher"
        return Reaction(f"Red is 5 V {lower} than black. How can you make them equal?", "?")

    def event(self, c, page, event):
        if page != 1 or (index := choose(event, CONTROLS, CONTACTS)) is None:
            return False
        self.origin = self.tip(c)
        self.connect(index)
        self.changed = c.animation_time
        c.press(CONTROLS[index].center)
        return True

    def tip(self, c):
        dest = socket(ENDS[self.choice])
        if c.reduced_motion or self.changed is None:
            return dest
        t = min(1, max(0, (c.animation_time - self.changed) / .32))
        x, y = pg.Vector2(self.origin).lerp(dest, t * t * (3 - 2 * t))
        return round(x - 120 * t * (1 - t)), round(y)

    def draw(self, c, page, age):
        self.show_strip(c, page)
        if page != 1:
            self.changed = None
            return False
        c.box((81, 42, 1118, 543), DEEP, MINT)
        c.box((89, 50, 1102, 527), SEA, EDGE)
        c.text("OPEN or zero?", 121, 77, 29, SUN, True)
        c.text("Practice only   /   Your board stays put", 667, 77, 24, WHITE)
        tip = self.tip(c)
        moving = tip != socket(ENDS[self.choice])
        self.diagram(c, tip, moving)
        self.meter(c, moving)
        labels = (("+5 V rail", "rail-5"), ("0 V rail", "rail-0"), ("Free strip", "free-strip"))
        for i, (label, picture) in enumerate(labels):
            active = i == self.choice
            draw_choice(c, CONTROLS[i], i + 1, label, GOLD if active else TILE,
                        contact=CONTACTS[i], picture=picture)
        return True

    @staticmethod
    def metal(c, holes, ink):
        pg.draw.line(c.screen, "#ac9a75", holes[0], holes[-1], 25)
        pg.draw.line(c.screen, ink, holes[0], holes[-1], 17)
        for x, y in holes:
            c.box((x - 8, y - 8, 17, 17), "#ffe8ba")
            c.box((x - 7, y - 7, 15, 14), INK)

    def diagram(self, c, tip, moving):
        c.box((117, 134, 628, 335), "#f5efdf", INK)
        for row, (ink, name) in enumerate(RAILS, TOP_PLUS):
            points = [socket(hole(0, col, row)) for col in range(7)]
            y = points[0][1]
            c.box((137, y - 24, 97, 48), ink)
            center(c, name, (185, y), 30)
            self.metal(c, points, ink)
        for col in (3, 6):
            linked = not moving and col == 3 and self.signal is not None
            ink = RAILS[self.choice][0] if linked else "#edcd8c"
            self.metal(c, [socket(hole(0, col, row)) for row in range(5)], ink)
        for contact, index in ((GROUND, 1 - self.index), (TEST, self.index)):
            label, ink, sign = PROBES[index]
            x, y = socket(contact)
            if contact == GROUND:
                start = x + 47, y + 65
                label_x, label_y = start[0] + 36, start[1] + 12
            else:
                start = x - 84, y
                label_x, label_y = start[0] - 66, y
            for width, color in ((17, WHITE), (12, INK), (7, ink)):
                pg.draw.line(c.screen, color, (x, y), start, width)
            pg.draw.circle(c.screen, ink, (x, y), 17)
            center(c, sign, (x, y - 2), 30)
            c.box((label_x - 68, label_y - 25, 136, 50), ink)
            center(c, label, (label_x, label_y), 28)
        base = socket(FIXED)
        # A small arch over the blue rail distinguishes a crossing from a connection.
        bridge = ((567, 278), (580, 269), (580, 249), (567, 240)) if tip[1] < 232 else ()
        path = (base, (567, base[1]), *bridge, (567, tip[1]), tip)
        for width, ink in ((21, INK), (13, "#f5a712"), (5, "#ffe165")):
            pg.draw.lines(c.screen, ink, False, path, width)
            for pos in path:
                pg.draw.circle(c.screen, ink, pos, width // 2)
        for i, rect in enumerate(CONTACTS):
            hot = rect.collidepoint(c.pointer) or CONTROLS[i].collidepoint(c.pointer)
            if hot:
                pg.draw.circle(c.screen, "#1b8b76", rect.center, 34)
            pg.draw.circle(c.screen, INK, rect.center, 28)
            pg.draw.circle(c.screen, GOLD if i == self.choice and not moving else WHITE, rect.center, 23)
            center(c, i + 1, rect.center, 23, INK, True)

    def meter(self, c, moving):
        c.box((765, 134, 399, 335), DEEP, EDGE)
        center(c, "Red minus black", (965, 167), 27, WHITE)
        for i, (name, ink, sign) in enumerate(PROBES):
            y = 231 + 66 * i
            c.box((784, y - 27, 157, 54), WHITE)
            c.box((787, y - 24, 151, 48), ink)
            center(c, f"{name}  {sign}", (863, y), 27)
            lead = self.leads[i]
            value = "OPEN" if lead is None else f"{lead[0]:g} V"
            if moving and i == self.index:
                value = "—"
            center(c, value, (1044, y), 32, SUN if value == "OPEN" else WHITE)
        c.box((785, 342, 359, 105), "#093037", EDGE)
        result = "OPEN" if self.signal is None else f"{self.signal[0]:.2f} V"
        center(c, "—" if moving else result, (965, 394), 50, SUN if self.signal is None else MINT)
