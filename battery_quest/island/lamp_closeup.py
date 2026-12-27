"""Match a checked socket to a lamp leg, including spare holes on its strip."""

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import INK, WHITE
from battery_quest.common.wiring import ROWS, strip
from battery_quest.island import island_board as board
from battery_quest.island.fixture_names import fixture_name
from battery_quest.island.island_art import DEEP, SEA, SUN, center
from battery_quest.island.island_parts import icon_state, pixel_part
from battery_quest.island.island_polarity import PIN_BLUE, PIN_RED
from battery_quest.island.lamp_hint import LampTrace
from battery_quest.island.rail_closeup import frame, marker


def lamp_map(game, target, practice):
    if not isinstance(practice, LampTrace):
        return
    for pin in practice.lamp.pins:
        if strip(game.pins[pin]) == strip(target):
            return LampMap(game, target, practice, pin)


def socket(hole):
    _, _, col, row = hole
    return f"{ROWS[row]}{col + 1}"


class LampMap:
    """Keep the actual light and lead positions fixed while the example changes."""

    def __init__(self, game, target, practice, pin):
        lamp = practice.lamp
        self.pin = pin
        self.holes = {p: game.pins[p] for p in lamp.pins}
        self.spare = self.holes[pin] != target
        self.name = fixture_name(lamp) if lamp.fixture else lamp.label
        self.art = pixel_part(lamp, icon_state(game, lamp), 8)
        self.note = "The + and − signs belong to the lamp legs."
        if self.spare:
            self.note = f"{socket(target)} shares a metal strip with {pin} at {socket(self.holes[pin])}."
        elif practice.example:
            self.note = f"Check found a path without a resistor when {practice.example}."

        # A spare jumper can sit four rows from its lamp. Keep both ends in view.
        body = board.mounted_area(game, game.level.modules.index(lamp))
        required = body.inflate(8, 8).union(pg.Rect(board.point(target), (1, 1)).inflate(40, 40))
        self.crop = pg.Rect(0, 0, 189, 148)
        if required.h > self.crop.h:
            self.crop.size = (236, 185)
        self.crop.center = required.center
        self.crop.clamp_ip(board.BOARD)
        self.photo = game.hint_board(crop=self.crop)
        if self.spare:
            self.strip_end = board.point(self.holes[pin])

    def draw(self, c, elapsed, lift):
        face = frame(c, pg.Rect(654, 20 + lift, 594, 514), "Lamp legs")
        c.box(face, SEA)
        board_text.show(c, (face.x, face.y + 6, face.w, 55), self.name, SUN, 40, centered=True)
        y = face.y + 203
        c.screen.blit(self.art, self.art.get_rect(center=(face.centerx, y)))
        for i, (pin, hole) in enumerate(self.holes.items()):
            x = face.centerx + (198 if i else -198)
            plate = pg.Rect(x - 72, y - 127, 144, 261)
            pg.draw.rect(c.screen, DEEP, plate, border_radius=10)
            pg.draw.rect(c.screen, PIN_BLUE if i else PIN_RED, (x - 66, y - 121, 132, 63), border_radius=6)
            c.box((x - 21, y - 94, 42, 9), WHITE)
            if not i:
                c.box((x - 4, y - 111, 9, 43), WHITE)
            pg.draw.circle(c.screen, "#8cc1ed" if i else "#f4a399", (x, y), 43)
            if pin == self.pin:
                marker(c, (x, y), elapsed, 54)
            board_text.show(c, (x - 38, y - 22, 76, 44), pin, INK, 38, centered=True)
            center(c, socket(hole), (x, y + 90), 36, WHITE)
        a, k = self.holes
        board_text.show(c, (face.x + 8, face.bottom - 85, face.w - 16, 73),
                        f"When lit, current goes from {a} to {k}.", WHITE, 32, centered=True)
        board_text.show(c, (48, 542 + lift, 1184, 73), self.note, WHITE, 33, centered=True)
