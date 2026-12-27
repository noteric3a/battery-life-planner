"""Follow the selected NOT row from enable to the actual voltage at its output."""

from typing import NamedTuple

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, WHITE
from battery_quest.island.gate_display import TRACE
from battery_quest.island.island_art import DEEP, FOAM, center
from battery_quest.island.island_parts import ENABLED
from battery_quest.sandbox.live_gate import trace


class Example(NamedTuple):
    pin: str
    off: bool
    bit: int | None
    volts: str

    @property
    def caption(self):
        if not self.off:
            if self.bit is None:
                return "NOT is enabled. Check its input."
            return f"NOT flips {1 - self.bit} to {self.bit}. It sets the voltage at {self.pin}."
        if self.volts == "FLOAT":
            return f"{self.pin} has no fixed voltage. It floats."
        if self.volts == "—":
            return f"NOT is off. Check the wiring at {self.pin}."
        return f"NOT is off. Another path sets the voltage at {self.pin}."


def select(row, visible):
    """Follow a measured output on this page, then a released or enabled gate."""
    if row.short or row.unprotected:
        return
    volts = dict(row.not_volts)
    pins = [pin for pin, name in visible if name == "NOT" and pin in volts]
    order = (*row.probed_not, *(pin for pin in pins if pin in row.disabled), *pins)
    for pin in order:
        if pin in pins:
            off = pin in row.disabled
            return Example(pin, off, None if off else row.levels.get(pin), volts[pin])


def draw(c, y, example):
    """A broken line means NOT has let go. The voltage stays on the socket side."""
    pin, off, bit, volts = example
    color = FOAM if off else ENABLED
    c.box((194, y - 27, 892, 54), DEEP)
    center(c, "EN", (232, y), 26, WHITE)
    c.box((261, y - 18, 38, 36), TRACE[int(off)])
    center(c, int(off), (280, y), 28, INK)
    trace(c, 299, 357, y, TRACE[int(off)], ("truth-en", pin, off))
    c.box((357, y - 20, 162, 40), color)
    center(c, "Disabled" if off else "Enabled", (438, y), 26, INK)
    if off:
        for x in (519, 602):
            c.box((x, y - 2, 30, 4), FOAM)
        for x in (549, 602):
            pg.draw.circle(c.screen, GOLD, (x, y), 7, 3)
        pg.draw.line(c.screen, GOLD, (554, y - 3), (590, y - 20), 5)
    elif bit is None:
        center(c, "?", (575, y), 26, GOLD)
    else:
        trace(c, 519, 632, y, TRACE[bit], ("truth-out", pin, bit))
        pg.draw.polygon(c.screen, TRACE[bit], ((619, y - 10), (634, y), (619, y + 10)))
    c.box((633, y - 20, 441, 40), "#173b52")
    center(c, f"{pin} to ground", (747, y), 25, WHITE)
    ink = GOLD if volts in ("FLOAT", "—") else WHITE
    board_text.show(c, (865, y - 18, 200, 36), volts, ink, 29, centered=True)
