"""A one-jumper repair, isolated from the live board and the guided example."""

from typing import NamedTuple

import pygame as pg

from battery_quest.common.wiring import TOP_MINUS, TOP_PLUS, hole, strip
from battery_quest.island.island_circuit import Circuit
from battery_quest.island.island_levels import passive, resistor

R1, R2 = hole(0, 1, 2), hole(0, 5, 2)
A, K = hole(0, 9, 7), hole(0, 13, 7)
PADS = tuple(hole(0, x, y) for x in range(15) for y in range(10))
PLUS, MINUS = hole(0, 1, TOP_PLUS), hole(0, 13, TOP_MINUS)
# Each supply plug has its own socket in the same strip as a component leg.
FIXED = ((PLUS, hole(0, 1, 0)), (hole(0, 13, 5), MINUS))
DIRECTION = {pg.K_LEFT: (-1, 0), pg.K_RIGHT: (1, 0), pg.K_UP: (0, -1), pg.K_DOWN: (0, 1)}


class Layout(NamedTuple):
    resistor: tuple
    lamp: tuple
    wires: tuple

    @property
    def occupied(self):
        return {h for wire in self.wires for h in wire} | {
            hole(0, x, left[3]) for left, right in (self.resistor, self.lamp)
            for x in range(left[2], right[2] + 1)
        }


PRACTICE = Layout((R1, R2), (A, K), FIXED)
OCCUPIED = PRACTICE.occupied
DOCK = Layout(
    (hole(0, 2, 7), hole(0, 6, 7)),
    (hole(0, 8, 2), hole(0, 12, 2)),
    ((hole(0, 2, TOP_PLUS), hole(0, 2, 5)), (hole(0, 12, 0), hole(0, 12, TOP_MINUS))),
)


class Repair:
    """The solver decides whether the actual two plugs complete a protected path."""

    def __init__(self, lamp, layout=PRACTICE):
        self.lamp = lamp
        self.layout = layout
        self.occupied = layout.occupied
        a, k = lamp.pins
        r1, r2 = layout.resistor
        anode, cathode = layout.lamp
        (plus, _), (_, minus) = layout.wires
        self.level = passive("Relight the lamp", "", "", "", "", (resistor, lamp), (f"+ R1, R2 {a}, {k} -",))
        self.pins = {"+": plus, "-": minus, "R1": r1, "R2": r2, a: anode, k: cathode}
        self.changed = -1
        self.reset()

    def reset(self):
        self.start = self.end = self.aim = self.hover = self.warning = self.outcome = None

    @property
    def lit(self):
        return bool(self.outcome and not self.outcome.short and not self.outcome.bare_leds
                    and self.lamp.pins[0] in self.outcome.lit)

    def choose(self, h, now):
        self.warning = None
        if h is None:
            self.warning = "Pick a square hole above or below the gap."
        elif h in self.occupied:
            self.warning = "That spot is occupied. Pick an empty hole."
        elif self.end:
            if h in (self.start, self.end):
                if h == self.start:
                    self.start = self.end
                self.undo()
            else:
                self.warning = "Lift a plug first, or undo the last end."
        elif not self.start:
            self.start = h
            self.changed = now
        elif h == self.start:
            self.start = None
        else:
            self.end = h
            self.outcome = Circuit(self.level, self.pins, (*self.layout.wires, (self.start, self.end)))
            self.changed = now

    def undo(self):
        self.warning = None
        if self.end:
            self.end = self.outcome = None
        else:
            self.start = None

    def move(self, key):
        """Start in a neutral column. Tab crosses the gap without choosing a column."""
        self.warning = self.hover = None
        if not self.aim:
            self.aim = hole(0, 7, 2)
        elif key != pg.K_w:
            _, _, x, y = self.aim
            if key == pg.K_TAB:
                y = (y + 5) % 10
            else:
                dx, dy = DIRECTION[key]
                x, y = max(0, min(14, x + dx)), max(0, min(9, y + dy))
            self.aim = hole(0, x, y)

    def action(self):
        if self.lit:
            return "Back [Enter]"
        if self.end:
            return "Lift end [Enter]"
        if not self.aim:
            return "Aim [W]"
        return "Fit [Enter]" if self.start else "Pick [Enter]"

    def enter(self, now):
        if self.end:
            self.undo()
        elif self.aim:
            self.choose(self.aim, now)
        else:
            self.move(pg.K_w)

    def note(self):
        if self.warning:
            return self.warning
        if self.lit:
            return "Lift a plug to move it, or head back."
        if self.end:
            if self.outcome.short:
                return "Short circuit. Undo and try another hole."
            if self.outcome.bare_leds:
                return "No protection. Keep the resistor in the loop."
            if strip(self.start) == strip(self.end):
                return "Already joined. Pick a plug to move it."
            return "Still dark. Pick a plug to move it."
        if self.aim:
            return "Arrows move. Tab crosses the gap. Enter picks."
        if self.start:
            return "Pick the other end. Click the plug to cancel."
        return "Use one wire. Pick two empty holes."
