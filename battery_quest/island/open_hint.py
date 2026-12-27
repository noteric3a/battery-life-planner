"""Compare a genuinely floating gate input with two driven logic levels."""

import pygame as pg

from battery_quest.common.console import GOLD, MINT, TILE, WHITE
from battery_quest.common.logic import OPERATIONS
from battery_quest.island.gate_display import TRACE, gate_values, moving_bit
from battery_quest.island.gate_hint_output import draw_output
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, EDGE, SEA, SUN, center
from battery_quest.island.island_editor import OPERATIONS_HELP
from battery_quest.island.island_parts import CHIP_COLORS, ENABLED, symbol
from battery_quest.island.practice_choice import choose, draw_choice


OPTIONS = tuple(pg.Rect(147, 190 + 106 * i, 234, 67) for i in range(3))
SOURCES = tuple(pg.Rect(429, rect.centery - 23, 103, 46) for rect in OPTIONS)
VALUES = (None, 0, 1)
CHOICES = ("Open", "Low  ·  0 V", "High  ·  5 V")
SILK_TEXT = "#c1e2e4"


def open_at(game, target):
    """Use only Check's actual open gate input, after supply and other faults."""
    circuit, pin = game.circuit, game.circuit.floating_input
    if (not pin or game.pins.get(pin) != target or circuit.fault_hole != target
            or circuit.fault_wire or game.marked_case or circuit.short or circuit.bare_leds
            or circuit.missing_feed or circuit.gate_supply_faults or circuit.unpowered_buttons):
        return
    gate = next((part for part in circuit.blocks if part.op in OPERATIONS and pin in part.pins[:-1]), None)
    if gate is None or not game.live:
        return
    values, supply = gate_values(game, gate)
    index = gate.pins.index(pin)
    if all(supply) and values[index] is None:
        return OpenPractice(gate, index, values[:-1])


class OpenPractice:
    """Move a lead on a powered copy. Keep any other input as observed."""

    def __init__(self, gate, index, values):
        self.gate, self.index, self.values = gate, index, values
        self.choice = 0
        self.changed = None
        self.visible = False
        self.lines = (
            f"{self.pin} has no signal. Look for where its connection stops on your board.",
            f"Try Open, Low and High. Which two give {self.pin} a 0 or a 1?",
            f"Back on your board, follow the strip at {self.pin}. Where should its signal come from?",
        )

    @property
    def pin(self):
        return self.gate.pins[self.index]

    @property
    def bit(self):
        return VALUES[self.choice]

    @property
    def output(self):
        bits = self.values[:self.index] + (self.bit,) + self.values[self.index + 1:]
        return None if None in bits else int(OPERATIONS[self.gate.op](bits))

    def reply(self):
        if self.bit is None:
            return Reaction(f"There's a gap at {self.pin}. The ? means we can't read a 0 or a 1 there.", "?")
        output = self.gate.pins[-1]
        if len(self.values) == 1:
            return Reaction(f"{self.pin} gets {self.bit}. Watch NOT flip that bit to {self.output} at {output}.")
        other = self.gate.pins[1 - self.index]
        if self.output is None:
            return Reaction(f"{self.pin} gets {self.bit}. What does the ? at {other} tell us?", "?")
        op = self.gate.op
        return Reaction(f"{self.pin} gets {self.bit}. With {other} at {self.values[1 - self.index]}, "
                        f"{output} is {self.output}. {op} gives {OPERATIONS_HELP[op]}.")

    def event(self, c, page, event):
        if page != 1 or (choice := choose(event, OPTIONS, SOURCES)) is None:
            return False
        self.choice = choice
        self.changed = c.animation_time
        c.press(OPTIONS[choice].center)
        return True

    def draw(self, c, page, age):
        if page != 1:
            self.visible = False
            return False
        if not self.visible:
            self.visible = True
            self.changed = c.animation_time
        elapsed = None if c.reduced_motion or self.changed is None else c.animation_time - self.changed
        c.box((109, 75, 1062, 489), DEEP, MINT)
        c.box((117, 83, 1046, 473), SEA, EDGE)
        c.text(f"What reaches {self.pin}?", 147, 114, 22, SUN, True)
        c.text("Practice only  /  Your board stays put", 739, 114, 20, WHITE)
        c.box((141, 155, 999, 3), EDGE)
        c.box((404, 173, 731, 357), "#0e3b45", EDGE)
        for i, (button, source, title) in enumerate(zip(OPTIONS, SOURCES, CHOICES, strict=True)):
            active = i == self.choice
            _source(c, source, VALUES[i], active)
            draw_choice(c, button, i + 1, title, GOLD if active else TILE, contact=source)
        self._gate(c, elapsed)
        return True  # This page has its own diagram instead of the real contact ring.

    def _gate(self, c, elapsed):
        dual = len(self.values) == 2
        y = 299 if dual else 319
        color = TRACE[self.bit]
        source = SOURCES[self.choice].midright
        if self.bit is None:
            # The loose end and the open socket never meet, even while highlighted.
            socket = (SOURCES[0].right - 33, source[1])
            free = (572, y)
            end = (612, y)
            _lead(c, (socket, (free[0], socket[1]), free), EDGE)
            _reading_lead(c, end, (736, y), None)
            pg.draw.circle(c.screen, DEEP, socket, 6)
            pg.draw.circle(c.screen, EDGE, free, 8, 3)
            pg.draw.circle(c.screen, DEEP, end, 10)
            pg.draw.circle(c.screen, color, end, 8, 3)
            if elapsed is not None and elapsed < .34:
                pg.draw.circle(c.screen, SUN, end, round(20 + 19 * elapsed), 2)
        else:
            path = (source, (553, source[1]), (553, y), (736, y))
            _lead(c, path, color)
            if elapsed is not None and elapsed < .39:
                moving_bit(c.screen, path, self.bit, elapsed / .39, stop=10, size=6)
        c.box((586, y - 46, 133, 35), DEEP, color)
        center(c, f"{self.pin}   {_bit_mark(self.bit)}", (652, y - 28), 24, WHITE)
        other = None
        note_other = "IN and OUT use separate contacts"
        if dual:
            other = self.values[1 - self.index]
            other_name = self.gate.pins[1 - self.index]
            note_other = f"{other_name} also needs a signal" if other is None else f"{other_name} stays at {other}"
            _reading_lead(c, (660, 341), (736, 341), other)
            c.box((578, 324, 103, 34), DEEP, TRACE[other])
            center(c, f"{other_name}   {_bit_mark(other)}", (629, 341), 23, WHITE)
        power = "Enabled  ·  EN at 0 V" if self.gate.enable else "Powered"
        c.box((726, 187, 241, 37), DEEP, EDGE)
        pg.draw.circle(c.screen, ENABLED, (746, 205), 6)
        c.text(power, 764, 194, 19, WHITE)
        c.box((733, 241, 196, 155), "#071c2a", "#497282")
        c.box((737, 245, 188, 147), DEEP, SEA)
        c.box((742, 249, 178, 27), SEA)
        center(c, self.gate.op, (831, 262), 21, CHIP_COLORS[self.gate.op], True)
        art = pg.transform.scale_by(symbol(self.gate.op), 10)
        c.screen.blit(art, art.get_rect(center=(831, 320)))
        _reading_lead(c, (736, y), (757, y), self.bit)
        if dual:
            _reading_lead(c, (736, 341), (757, 341), other)
        out = self.output
        path = ((904, 320), (963, 320))
        _reading_lead(c, *path, out)
        if out is not None and elapsed is not None and .39 <= elapsed < .74:
            moving_bit(c.screen, path, out, (elapsed - .39) / .35, size=6)
        # Only the loose practice lead is known to be open. The second input
        # might be wired to a gate which has no output of its own yet.
        cause = f"{self.pin} open"
        if dual and other is None:
            cause = "Check both" if self.bit is None else f"Check {other_name}"
        draw_output(c, self.gate.pins[-1], out, cause, elapsed, arrival=.74)
        center(c, note_other, (838, 428), 23, SILK_TEXT)
        note = {
            None: "The gap leaves the input without a bit.",
            0: "A connected 0 V lead gives the gate a real zero.",
            1: "A connected 5 V lead gives the gate a real one.",
        }[self.bit]
        if dual and self.bit is not None and out is None:
            note = "This input has a bit. The other input still has no signal."
        c.box((420, 472, 703, 43), DEEP, EDGE)
        center(c, note, (772, 494), 20, WHITE)


def _bit_mark(bit):
    return "?" if bit is None else str(bit)


def _lead(c, path, color):
    pg.draw.lines(c.screen, DEEP, False, path, 10)
    pg.draw.lines(c.screen, color, False, path, 5)


def _reading_lead(c, a, b, bit):
    if bit is None:
        for x in range(a[0], b[0] - 2, 10):
            c.box((x, a[1] - 2, 6, 4), TRACE[None])
    else:
        _lead(c, (a, b), TRACE[bit])


def _source(c, rect, bit, active):
    c.box(rect, DEEP, GOLD if active else EDGE)
    if bit is None:
        for x in (rect.x + 33, rect.right - 33):
            pg.draw.circle(c.screen, TRACE[None], (x, rect.centery), 7, 2)
        return
    c.box(rect.inflate(-8, -8), "#1e6693" if not bit else "#a8444b")
    center(c, "0 V" if not bit else "5 V", rect.center, 22, WHITE, True)
    pg.draw.circle(c.screen, TRACE[bit] if active else EDGE, rect.midright, 7)
