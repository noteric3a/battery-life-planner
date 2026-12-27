"""Inspect solved gate pins without changing the circuit or the paused trace."""

from functools import partial

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import INK, WHITE
from battery_quest.common.logic import OPERATIONS
from battery_quest.island.gate_display import gate_values
from battery_quest.island.island_art import DEEP, SEA
from battery_quest.island.island_flow import PART_TIME
from battery_quest.island.island_pulse import CYAN, YELLOW

PROMPT = "Click a gate or press Tab"
FRAME = "#ffa0ca"
RULES = {
    "NOT": ("EN is 0. The bit flips.", "EN is 0. The bit flips."),
    "AND": ("One 0 is enough for 0.", "Two 1s give 1."),
    "OR": ("Two 0s give 0.", "A single 1 is enough."),
    "XOR": ("Matching bits give 0.", "Different bits give 1."),
    "NAND": ("Two 1s give 0.", "One 0 is enough for 1."),
    "NOR": ("One 1 is enough for 0.", "Two 0s give 1."),
}


def incomplete(g, row):
    """A floating output has no binary answer, even on an untargeted Logic Board."""
    return "?" in row.actual or any(gate.pins[-1] not in row.levels for gate in g.circuit.blocks)


def disabled(g, row):
    return any(gate.enable and gate not in g.circuit.gate_supply_faults and row.levels.get(gate.enable) == 1
               for gate in g.circuit.blocks)


def choices(g):
    """Keep fault guidance visible and offer only powered chips on this page."""
    if g.mode != "flow" or not g.flow_paused or not g.circuit.blocks:
        return ()
    row = g.live
    if not row or row.unprotected or incomplete(g, row) or disabled(g, row):
        return ()
    gates = []
    for gate in g.circuit.blocks:
        if gate.op in RULES and g.pins[gate.pins[0]][1] == g.page:
            values, supply = gate_values(g, gate)
            # A backfed strip can have a voltage the chip itself isn't driving.
            if all(supply) and None not in values and OPERATIONS[gate.op](values[:-1]) == values[-1]:
                gates.append(gate)
    return tuple(gates)


def crossing(g, gates):
    """Only follow real crossings on the current board."""
    if g.c.reduced_motion:
        return None
    # The source path and the return of a sinking output are different legs.
    for gate in gates:
        output = gate.pins[-1]
        for pair in ((gate.power, output), (output, gate.ground)):
            stage = g.flow.parts.get(pair)
            if stage is not None and 0 <= stage - g.flow_phase < PART_TIME:
                return gate
    return None


def focus(g):
    """A manual pin reading can also show a low output with no supply pulse."""
    gates = choices(g)
    if not gates:
        return None
    return g.replay_gate if g.replay_gate in gates else crossing(g, gates)


def cycle(g, direction):
    """Tab steps through mounted chips and back to the trace's own explanation."""
    gates = choices(g)
    if not gates:
        return
    automatic = crossing(g, gates)
    # None returns to the ordinary key when there is no active chip.
    order = gates if automatic else (*gates, None)
    current = g.replay_gate if g.replay_gate in gates else automatic
    g.replay_gate = order[(order.index(current) + direction) % len(order)]


def select(g, gate, phase):
    """Reject a click queued while the trace is changing stages or boards."""
    if gate in choices(g) and g.flow_phase == phase and g.drawn_pause:
        g.replay_gate = None if g.replay_gate == gate else gate


def mark(g, gate, rect, selected):
    """Only the chip is clickable. Frame it outside the pin windows."""
    g.c.targets.append((rect, partial(select, g, gate, g.flow_phase)))
    if gate != selected:
        return
    rect = rect.inflate(6, 6)
    for x, dx in ((rect.left, 1), (rect.right - 1, -1)):
        for y, dy in ((rect.top, 1), (rect.bottom - 1, -1)):
            elbow = ((x + 15 * dx, y), (x, y), (x, y + 9 * dy))
            pg.draw.lines(g.c.screen, DEEP, False, elbow, 7)
            pg.draw.lines(g.c.screen, FRAME, False, elbow, 4)
            g.c.box((x - 2, y - 2, 5, 5), WHITE)


def pin(c, rect, label, value):
    """Repeat the actual terminal name alongside the same gold or cyan bit."""
    bit = pg.Rect(rect.right - 36, rect.y, 36, rect.h)
    c.box(rect, SEA)
    c.box(bit, YELLOW if value else CYAN)
    board_text.show(c, (rect.x, rect.y, rect.w - bit.w, rect.h), label, WHITE, 22, centered=True)
    board_text.show(c, bit, str(value), INK, 26, centered=True)


def arrow(c, x, y):
    c.box((x, y - 2, 22, 4), WHITE)
    for i in range(4):
        c.box((x + 16 + i * 3, y - 8 + i * 2, 3, 16 - i * 4), WHITE)


def draw(g, area, gate):
    """Show the actual row in the existing caption space, leaving the board clear."""
    c = g.c
    values, _ = gate_values(g, gate)
    names = ("IN", "OUT") if gate.enable else gate.pins
    x = area.x
    for label, value in zip(names[:-1], values[:-1], strict=True):
        pin(c, pg.Rect(x, area.y, 100, area.h), label, value)
        x += 108
    arrow(c, x, area.centery)
    box = pg.Rect(x + 36, area.y, 100, area.h)
    c.box(box, FRAME)
    board_text.show(c, box, gate.op, INK, 24, centered=True)
    arrow(c, box.right + 8, area.centery)
    out = pg.Rect(box.right + 44, area.y, 100, area.h)
    pin(c, out, names[-1], values[-1])
    note = pg.Rect(out.right + 16, area.y, area.right - out.right - 16, area.h)
    board_text.show(c, note, RULES[gate.op][values[-1]], WHITE, 24)
