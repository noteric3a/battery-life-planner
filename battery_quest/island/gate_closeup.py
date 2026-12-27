"""Identify a marked gate terminal and read the real chip after practice."""

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import INK, WHITE
from battery_quest.island import island_board as board
from battery_quest.island.enable_hint import EnablePractice
from battery_quest.island.gate_display import TRACE
from battery_quest.island.island_art import DEEP, SEA, SUN, center
from battery_quest.island.open_hint import OpenPractice
from battery_quest.island.power_hint import PowerPractice
from battery_quest.island.rail_closeup import frame, marker


def gate_map(game, target, practice):
    """A marked wire or a different test row cannot stand in for a live pin."""
    if not isinstance(practice, (OpenPractice, PowerPractice, EnablePractice)):
        return
    gate = practice.gate
    if isinstance(practice, EnablePractice):
        pin = gate.enable
        if game.live.levels.get(pin) != practice.en:
            return
    else:
        pin = practice.pin
    if game.pins.get(pin) == target:
        return GateMap(game, gate, pin)


COLORS = {"IN": "#9fdef7", "+": "#f4a399", "-": "#8cc1ed", "EN": "#8cc1ed", "OUT": "#ffbe56"}
NAMES = {"IN": "Input", "+": "Power", "-": "Return", "EN": "Enable"}


class GateMap:
    """Freeze readings before the player can change any of the practice switches."""

    def __init__(self, game, gate, pin):
        self.op, self.pin = gate.op, pin
        points = {p: board.point(game.pins[p]) for p in gate.terminals}
        self.pins = tuple(sorted(points, key=points.get))
        self.roles = dict.fromkeys(gate.pins[:-1], "IN")
        self.roles[gate.pins[-1]] = "OUT"
        self.roles[gate.power] = "+"
        self.roles[gate.enable or gate.ground] = "EN" if gate.enable else "-"

        # These faults all prevent the chip from driving OUT. Another wire
        # can still set that contact, or put a known voltage on the wrong rail.
        self.readings = {p: game.live.levels.get(p) for p in self.pins}
        self.external = self.readings[gate.pins[-1]] is not None

        # Center the whole chip, including a wrapped enable pad at the board edge.
        self.crop = pg.Rect(0, 0, 189, 148)
        self.crop.center = (min(points.values())[0] + max(points.values())[0]) // 2, points[pin][1]
        self.crop.clamp_ip(board.BOARD)
        self.photo = game.hint_board(crop=self.crop)

    def draw(self, c, elapsed, lift):
        face = frame(c, pg.Rect(654, 20 + lift, 594, 514), f"{self.op} pins")
        c.box(face, SEA)
        step = 108 if len(self.pins) == 5 else 131
        left = face.centerx - (len(self.pins) - 1) * step // 2
        for i, pin in enumerate(self.pins):
            self.pad(c, pin, left + i * step, face.y + 69, elapsed)

        role = self.roles[self.pin]
        status = {"+": "No power", "-": "No return path"}.get(role, "No signal")
        if role == "EN" and self.readings[self.pin] == 1:
            status = "High EN disables the gate."
        box = pg.Rect(face.left + 16, face.bottom - 154, face.width - 32, 134)
        pg.draw.rect(c.screen, DEEP, box, border_radius=8)
        center(c, f"{self.pin}   ·   {NAMES[role]}", (box.centerx, box.top + 35), 39, SUN)
        center(c, status, (box.centerx, box.top + 94), 37, WHITE)
        note = ("Trace OUT first. Its value comes from another connection." if self.external
                else "? means unknown. A 0 is a real signal.")
        center(c, note, (640, 579 + lift), 33, WHITE)

    def pad(self, c, pin, x, y, elapsed):
        role, bit = self.roles[pin], self.readings[pin]
        pg.draw.rect(c.screen, DEEP, (x - 47, y + 21, 95, 169), border_radius=8)
        pg.draw.circle(c.screen, DEEP, (x, y), 42)
        pg.draw.circle(c.screen, COLORS[role], (x, y), 37)
        board_text.show(c, (x - 33, y - 21, 66, 42), pin, INK, 32, centered=True)
        if pin == self.pin:
            marker(c, (x, y), elapsed, 47)
        center(c, role, (x, y + 84), 27, WHITE, True)
        voltage = role in ("+", "-") and bit is not None
        label = f"{5 * bit} V" if voltage else "?" if bit is None else str(int(bit))
        center(c, label, (x, y + 142), 27 if voltage else 35, TRACE[bit], True)
