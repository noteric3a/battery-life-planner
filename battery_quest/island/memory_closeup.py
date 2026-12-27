"""Read a paused flip-flop beside the actual contact that stopped the game clock."""

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import INK, WHITE
from battery_quest.common.wiring import strip
from battery_quest.island import island_board as board
from battery_quest.island.capture_hint import CapturePractice
from battery_quest.island.gate_display import GAP, TRACE, storage_cell
from battery_quest.island.island_art import DEEP, SEA, SUN, center
from battery_quest.island.island_pulse import paused_wave
from battery_quest.island.rail_closeup import frame, marker


def memory_map(game, target, practice):
    if isinstance(practice, CapturePractice) and target == game.pins[practice.d]:
        return MemoryMap(game, practice)


class MemoryMap:
    """Practice can change D and Q. Preserve the real inputs and saved bits separately."""

    def __init__(self, game, practice):
        self.pin = practice.d
        self.pairs = tuple((cell.d, cell.q) for cell in practice.cells)
        self.holes = {pin: game.pins[pin] for pair in self.pairs for pin in pair}
        self.readings = {}
        for d, q in self.pairs:
            self.readings[d] = game.live.levels.get(d)
            self.readings[q] = game.bits[q]

        # Unknown is a reading. Show a physical gap only on an isolated input.
        wired = {strip(end) for wire in game.wires for end in wire}
        self.isolated = set()
        waiting = []
        for d, _ in self.pairs:
            if self.readings[d] is not None:
                continue
            group = strip(self.holes[d])
            if group in wired:
                waiting.append(d)
            elif not any(p != d and strip(h) == group for p, h in game.pins.items()):
                self.isolated.add(d)

        if len(waiting) == 2:
            self.note = "Wires reach both inputs. Both signals are unknown."
        elif waiting:
            self.note = f"A wire reaches {waiting[0]}. Its signal is unknown."
        elif len(self.pairs) == 2:
            self.note = "Both inputs need a bit before the game can copy them."
        else:
            self.note = "The game waits for a 0 or 1 before copying the input."

        # The second chip may live on a different board. Photograph only the marked one.
        left, right = (board.point(self.holes[p]) for p in (practice.d, practice.q))
        self.crop = pg.Rect(0, 0, 189, 148)
        self.crop.center = (left[0] + right[0]) // 2, left[1]
        self.crop.clamp_ip(board.BOARD)
        self.photo = game.hint_board(crop=self.crop)

    def draw(self, c, elapsed, lift):
        face = frame(c, pg.Rect(654, 20 + lift, 594, 514), "Memory")
        c.box(face, SEA)
        x = face.centerx
        center(c, "Input", (x - 172, face.y + 34), 30, WHITE, True)
        center(c, "Saved", (x + 172, face.y + 34), 30, WHITE, True)
        paired = len(self.pairs) == 2
        for i, (d, q) in enumerate(self.pairs):
            y = face.y + (119 + 145 * i if paired else 190)
            self.lane(c, d, q, x, y, elapsed)

        y = face.bottom - 51
        paused_wave(c.screen, (x - 232, y - 16, 78, 30), None if c.reduced_motion else elapsed)
        center(c, "Tick paused", (x + 62, y), 34, GAP, True)
        center(c, self.note, (640, 579 + lift), 33, WHITE)

    def lane(self, c, d, q, x, y, elapsed):
        data, saved = self.readings[d], self.readings[q]
        pg.draw.rect(c.screen, DEEP, (x - 270, y - 57, 540, 134), border_radius=9)
        storage_cell(c.screen, (x, y), (x - 77, y), (x + 77, y), (data, saved), None, large=True)
        if d in self.isolated:
            c.box((x - 61, y - 5, 18, 10), DEEP)
            for dx in (-62, -42):
                pg.draw.circle(c.screen, GAP, (x + dx, y), 4)
        for pin, offset, tint in ((d, -172, "#9fdef7"), (q, 172, "#ffbe56")):
            mid = x + offset
            pad = mid - 38, y - 7
            pg.draw.circle(c.screen, tint, pad, 39)
            center(c, pin, pad, 33, INK)
            if pin == self.pin:
                marker(c, pad, elapsed, 49)
            bit = self.readings[pin]
            center(c, "?" if bit is None else str(bit), (mid + 55, y - 7), 49, TRACE[bit], True)
            address = (mid - 97, y + 41, 194, 32)
            board_text.show(c, address, board.address(self.holes[pin]), WHITE, 28, centered=True)
