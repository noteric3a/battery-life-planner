"""An off-board packing line driven by the existing two-bit counter."""

from typing import NamedTuple

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, MINT
from battery_quest.island.island_art import EDGE, FOAM, SEA


class PackingState(NamedTuple):
    count: int
    status: str
    loaded: bool = False
    sealed: bool = False


def will_seal(g, count, pending):
    """A live enabled sample can close the box only on the fourth carton."""
    return g.bits["A"] and count == 3 and pending is not None and g.memory_value(pending) == 0


def seal_handoff(g):
    """Offer one more Tick after the scored checks, while the clock is available."""
    if (g.number == 45 and g.mode == "play" and not g.c.board_drawer_open and not g.c.wire_keys
            and not g.editing_clock_board and g.ready
            and will_seal(g, g.memory_value(g.bits), g.next_memory)):
        return "Try one more Tick to seal the batch."


def packing_state(g):
    """Describe the verified live circuit and its last real Tick, if one ran."""
    if g.circuit.error or g.circuit.bare_leds or g.editing_clock_board or (pending := g.next_memory) is None:
        return None
    count = g.memory_value(g.bits)
    sample = g.last_sample
    loaded = (g.tick_pulse_at is not None and sample is not None and ("A", 1) in sample.switches
              and sample.d == f"{count:02b}" and sample.q != sample.d)
    sealed = loaded and sample.q == "11" and count == 0
    if not g.bits["A"]:
        status = f"{count}/4 · Paused"
    elif sealed:
        status = "Batch packed"
    elif will_seal(g, count, pending):
        status = "3/4 · Tick seals"
    else:
        status = f"{count}/4 in box"
    return PackingState(count, status, loaded, sealed)


def carton(c, box, full):
    """Use outlines and tape so the fill level is readable without color."""
    c.box(box, "#ce864e" if full else INK, GOLD if full else EDGE)
    if full:
        c.box((box.centerx - 2, box.y + 1, 4, box.h - 2), "#ffe5a3")
        c.box((box.x + 2, box.bottom - 4, 4, 2), INK)


def draw(c, g, area):
    """Fit the same live packing display in Wide and Guide without adding controls."""
    if (state := packing_state(g)) is None:
        return False
    left, top, width, height = area
    c.box(area, SEA)
    age = g.time - g.tick_pulse_at if state.loaded and not c.reduced_motion else 1
    for i in range(4):
        box = pg.Rect(left + 8 + 28 * i, top + 4, 24, height - 8)
        carton(c, box, i < state.count)
        if i == state.count - 1 and age < .26:
            c.box((box.x, box.bottom - 3, box.w, 3), MINT)
        if i == 3 and state.sealed and age < .45:
            carton(c, box.move(round(age / .45 * 16), 0), True)
    board_text.show(c, (left + 136, top, width - 141, height), state.status,
                    MINT if state.sealed else GOLD if not g.bits["A"] else FOAM, 22)
    return True
