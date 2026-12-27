"""Match a marked Nano pin with its header and the player's current signals."""

import pygame as pg

from battery_quest.common.console import INK, WHITE
from battery_quest.island import island_board as board
from battery_quest.island.gate_display import TRACE
from battery_quest.island.island_art import DEEP, SEA, SUN, center
from battery_quest.island.island_nano import NANO_NAMES
from battery_quest.island.nano_hint import NanoPractice
from battery_quest.island.nano_pads import ROLES
from battery_quest.island.rail_closeup import frame, marker


def nano_map(game, target, practice):
    if isinstance(practice, NanoPractice) and game.pins[practice.pin] == target and game.live is not None:
        return NanoMap(game, practice)


class NanoMap:
    def __init__(self, game, practice):
        self.pin, self.pins = practice.pin, practice.pins
        # The failed test can use different buttons. Keep the readings and
        # the photograph on the same settings, even after a practice choice.
        levels = game.live.levels
        self.readings = {pin: levels.get(pin) for pin in self.pins}
        points = [board.point(game.pins[p]) for p in self.pins]
        self.crop = pg.Rect(0, 0, 189, 148)
        self.crop.center = (points[0][0] + points[-1][0]) // 2, points[0][1]
        self.crop.clamp_ip(board.BOARD)
        self.photo = game.hint_board(crop=self.crop)

        if game.marked_case:  # nano_at verified the crossed inputs.
            self.status = "Pin I reads button B."
            self.note = f"Now A = {game.bits['A']} and B = {game.bits['B']}. Check can try other settings."
        elif practice.power:
            self.status = f"{NANO_NAMES[self.pin]} is the printed label."
            self.note = "? means unknown. 0 V is a real reading."
        else:
            self.status = f"Pin {self.pin} has no clear 0 or 1."
            self.note = "? means unknown. A 0 is a real signal."

    def draw(self, c, elapsed, lift):
        face = frame(c, pg.Rect(654, 20 + lift, 594, 514), "Nano now")
        c.box(face, SEA)
        # Keep the middle position free when D3 is unused or on the power row.
        spacing = 364 // (len(self.pins) - 1)
        for i, pin in enumerate(self.pins):
            x = face.centerx - 182 + i * spacing
            self.pad(c, pin, x, face.y + 76, elapsed)
        box = pg.Rect(face.x + 12, face.bottom - 134, face.w - 24, 116)
        pg.draw.rect(c.screen, DEEP, box, border_radius=8)
        center(c, f"{self.pin}   /   {NANO_NAMES[self.pin]}", (box.centerx, box.y + 30), 30, SUN, True)
        center(c, self.status, (box.centerx, box.y + 82), 36, WHITE)
        center(c, self.note, (640, 579 + lift), 33, WHITE)

    def pad(self, c, pin, x, y, elapsed):
        bit = self.readings[pin]
        color = {"V": "#f4a399", "G": "#8cc1ed", "E": "#ffbe56"}.get(pin, "#9fdef7")
        pg.draw.rect(c.screen, DEEP, (x - 86, y, 172, 213), border_radius=10)
        pg.draw.circle(c.screen, DEEP, (x, y), 61)
        pg.draw.circle(c.screen, color, (x, y), 55)
        center(c, NANO_NAMES[pin], (x, y), 27 if pin == "G" else 34, INK, True)
        if pin == self.pin:
            marker(c, (x, y), elapsed, 66)
        center(c, f"{pin} · {ROLES[pin]}", (x, y + 99), 28, WHITE)
        voltage = pin in ("V", "G") and bit is not None
        label = f"{5 * bit} V" if voltage else "?" if bit is None else str(int(bit))
        center(c, label, (x, y + 164), 37 if voltage else 46, TRACE[bit], True)
