"""Compare real lamp readings when Check has found an isolated terminal."""

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island.fixture_names import fixture_name
from battery_quest.island.fixtures import capture_frame
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_parts import mounted_fixture, ordered_lamps
from battery_quest.island.practice_choice import choose


ROWS = tuple(pg.Rect(136, 160 + 181 * i, 1008, 165) for i in range(2))
OPTIONS = tuple(pg.Rect(row.left + 20, row.y + 16, 274, 52) for row in ROWS)
CORAL = "#ffab8d"


def lamp_end(circuit, lamps, pin):
    """Trace the marker at either lamp leg or the far end of its own resistor."""
    if circuit.pin_counts[circuit.nodes[pin]] != 1:
        return
    for lamp in lamps:
        if pin in lamp.pins:
            return lamp, pin
    for part in circuit.parts:
        if not part.ohms or pin not in part.pins:
            continue
        near = next(p for p in part.pins if p != pin)
        node = circuit.nodes[near]
        if circuit.pin_counts[node] == 2:
            for lamp in lamps:
                for leg in lamp.pins:
                    if circuit.nodes[leg] == node:
                        return lamp, leg


def pair_at(game, target):
    """Choose a second measured row. Never invent a working sibling or a zero."""
    c = game.circuit
    if (not target or target != c.fault_hole or not game.live or game.marked_case or c.fault_wire
            or c.short or c.bare_leds or c.reversed_led or c.shared_return or c.floating_input):
        return
    lamps = ordered_lamps(game.level)
    if len(lamps) != 2 or not all(lamp in c.parts for lamp in lamps):
        return
    pin = next((p for p, h in c.pins.items() if h == target), None)
    if not pin or not (end := lamp_end(c, lamps, pin)):
        return
    lamp, leg = end
    other = lamps[1 - lamps.index(lamp)]
    bad, good = (game.level.outputs.index(part.pins[0]) for part in (lamp, other))
    live = game.live
    if live.actual[bad] != "?" or live.actual[good] not in "01":
        return
    opposite = "1" if live.actual[good] == "0" else "0"
    choices = (r for r in c.rows if r.actual[bad] == "?" and r.actual[good] == opposite)
    alternate = min(choices, key=lambda r: sum(a != b for a, b in zip(r.inputs, live.inputs)), default=None)
    if alternate:
        return PairReadings(game.level, lamps, pin, leg, lamp, other, (live, alternate))


class PairReadings:
    """A read-only comparison. The second setting can include a different saved Q."""

    def __init__(self, level, lamps, pin, leg, lamp, other, rows):
        self.lamps = lamps
        self.pin, self.leg = pin, leg
        self.readings = rows
        self.inputs = level.inputs.split()
        self.values = tuple(tuple(row.actual[level.outputs.index(m.pins[0])] for m in lamps) for row in rows)
        self.other = other.pins[0]
        self.index = lamps.index(other)
        self.open = lamp.pins[0]
        self.selection = 0
        self.since = None
        side = "signal" if leg == self.open else "return"
        self.summary = f"{pin} open on {side} side"
        self.advice = f"Trace the {side} side of {fixture_name(lamp)} ({self.open})."
        where = pin if pin == leg else f"the resistor end {pin}"
        mark = "+" if side == "signal" else "−"
        trace = f"Start at {leg}, the {mark} leg."
        if pin != leg:
            trace += f" Follow the resistor to {pin}."
        self.lines = (
            f"The {side} path stops at {where}. That leaves {self.open} without a reading.",
            "Try both rows. Which light changes? Which one keeps its question mark?",
            f"{trace} Where does that strip lead?",
        )

    def reply(self):
        if self.values[self.selection][self.index] == "0":
            return Reaction(f"Both look dark. {self.other} reads 0, so it's off. {self.open} still has no reading.", "?")
        return Reaction(f"{self.other} lights up here. Why does {self.open} still show a question mark?")

    def event(self, c, page, event):
        if page != 1 or (choice := choose(event, OPTIONS, ROWS)) is None:
            return False
        self.selection = choice
        self.since = c.animation_time
        c.press(OPTIONS[choice].center)
        return True

    def draw(self, c, page, age):
        if page != 1:
            return False
        c.box((97, 72, 1086, 488), DEEP, MINT)
        c.box((105, 80, 1070, 472), SEA, EDGE)
        c.text("Compare lights", 139, 105, 22, SUN, True)
        note = "Q = saved bit. No Tick." if "Q0" in self.inputs else "Your board stays put."
        c.text(f"Preview only    •    {note}", 678, 101, 21, WHITE)
        if self.since is None:
            self.since = c.animation_time
        for i, row in enumerate(ROWS):
            active = i == self.selection
            motion = c.animation_time - self.since if active and not c.reduced_motion else None
            c.box(row, DEEP)
            frame = GOLD if active else WHITE if row.collidepoint(c.pointer) else EDGE
            pg.draw.rect(c.screen, frame, row, 4 if active else 2)
            title = "[1] Your settings" if i == 0 else "[2] Compare"
            c.game_button(OPTIONS[i], title, None, GOLD if active else TILE, INK if active else WHITE)
            for pos, (name, bit) in enumerate(zip(self.inputs, self.readings[i].inputs, strict=True)):
                x = round(OPTIONS[i].centerx + (pos - (len(self.inputs) - 1) / 2) * 69)
                changed = bit != self.readings[1 - i].inputs[pos]
                center(c, name, (x, row.y + 91), 20, SUN if changed else FOAM)
                box = pg.Rect(x - 26, row.y + 108, 52, 39)
                c.box(box, MINT if bit == "1" else SEA)
                if changed:
                    pg.draw.rect(c.screen, GOLD, box, 3)
                center(c, bit, box.center, 18, INK if bit == "1" else WHITE, True)
            for j, lamp in enumerate(self.lamps):
                show_lamp(c, lamp, self.values[i][j], row.x + 495 + 333 * j, row.centery, motion)
        center(c, "Tap a row or press 1 or 2", (640, 528), 20, WHITE)
        return True


def show_lamp(c, lamp, bit, x, y, age):
    lit = bit == "1"
    ink = CORAL if bit == "?" else MINT if lit else FOAM
    c.box((x - 159, y - 65, 318, 130), SEA, EDGE)
    center(c, f"{lamp.pins[0]}   {fixture_name(lamp)}", (x, y - 43), 21, WHITE)
    art = mounted_fixture(lamp, (lit, capture_frame(age) if lit else 0, None, bit == "?"), (135, 90))
    c.screen.blit(art, art.get_rect(center=(x - 80, y + 17)))
    c.box((x + 8, y - 18, 134, 72), DEEP, ink)
    center(c, bit, (x + 75, y + 2), 23, ink, True)
    label = {"0": "Off", "1": "On", "?": "No reading"}[bit]
    center(c, label, (x + 75, y + 34), 20, ink)
