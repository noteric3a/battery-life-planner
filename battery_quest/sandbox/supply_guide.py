"""Follow a loose supply lead without choosing or connecting a hole for the player."""

from typing import NamedTuple

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.common.wiring import strip
from battery_quest.island import island_board as board
from battery_quest.island.island_art import DEEP, FOAM, SUN, center
from battery_quest.island.island_circuit import rail_name
from battery_quest.island.island_editor import wire_preview
from battery_quest.island.wire_controls import local_pin


class Guide(NamedTuple):
    pin: str
    role: str
    start: tuple
    target: tuple
    volts: str
    line: str
    picture: str = "wire"
    hover: tuple | None = None
    observed: str = ""


def read(g, end):
    """Use the same target as the gold rail outline and the same hit as a click."""
    start = g.start
    if (not start or g.mode != "play" or g.tips is not None or g.moving_wire or g.moving is not None
            or g.alert or g.indication or g.wire_marker or g.selected or g.wire_preview_notice
            or g.view.space or g.view.pan_button is not None):
        return
    circuit = g.wiring_circuit
    target = circuit.supply_target(start)
    if not target or circuit.supply_caution(circuit.fault_hole):
        return
    pins = circuit.probe(start)
    pin = local_pin(g.pins, start) or (pins[0] if len(pins) == 1 else "Group")
    volts = circuit.rail_label(target)
    enables = [m for m in circuit.blocks if m.enable in pins]
    enable = len(enables) == len(pins)
    role = "Power" if volts == "5 V" else "Ground"
    if enables:
        role = "EN" if enable else "Shared"
    lead = pin, role, start, target, volts
    if end and end != start:
        node = circuit.net(end)
        if node == circuit.net(start):
            return Guide(*lead, "These holes already share a connection.", "blocked", end, "Already linked")
        if node == circuit.net(target):
            if wire_preview(circuit, start, end):
                return
            action = "Press Enter" if g.c.keyboard_contact == end else "Click"
            line = f"{action} to set EN to 0." if enable else f"{action} to connect this wire."
            return Guide(*lead, line, "fits", end, f"{volts} matches")
        if node in (circuit.nodes["+"], circuit.nodes["-"]):
            actual = circuit.rail_label(end)
            if enable:
                return Guide(*lead, "5 V turns NOT off. 0 V enables it.", "wire", end, "5 V · EN off")
            return Guide(*lead, f"That is {actual}. Look for {volts}.", "blocked", end, f"{actual} · Try {volts}")
        if strip(end)[0] == "bus" and circuit.rail_label(end) in ("FREE", "OPEN"):
            return Guide(*lead, f"This row has no supply. Find the {volts} label.", "blocked", end, "No supply")
        if wire_preview(circuit, start, end):
            return
        idle = min((p for p in circuit.undriven if circuit.nodes[p] == node), default=None)
        if idle:
            return Guide(*lead, f"{idle} has no power yet.", "blocked", end, "Unpowered output")
        if source := circuit.sources.get(node):
            if not enable:
                return Guide(*lead, f"{source} is an output. Use a supply row.", "blocked", end, "Signal output")
            if any(m.pins[-1] == source for m in enables):
                return Guide(*lead, "This loops back to the same gate.", "blocked", end, "Output to EN")
            bit = circuit.rows[0].levels.get(source)
            if bit is None:
                return Guide(*lead, f"{source} has no signal for EN.", "blocked", end, "No 0 or 1")
            return Guide(*lead, f"{source} sends {bit}. EN uses 0 for on.", "wire", end, f"Signal · {source} = {bit}")

    if g.power_aim == target:
        line = "Press J to aim at 5 V."
    elif (not end or end == start) and (target[1] != g.page or not g.view.crop.contains(board.RAIL_PADS[target[3]])):
        line = f"Use Find {volts} below to see the row."
    elif enable:
        line = "0 V on EN enables NOT. A button works too."
    elif not end or end == start:
        line = f"Find the gold outline around {volts}."
    else:
        line = f"Look for {volts} on {rail_name(target)}."
    return Guide(*lead, line)


def draw_route(c, guide):
    """A dashed aim guide never looks like a finished current path."""
    color = MINT if guide.picture == "fits" else GOLD
    c.box((142, 81, 100, 61), DEEP)
    board_text.show(c, (144, 82, 96, 31), guide.pin, color, 28, centered=True)
    board_text.show(c, (144, 113, 96, 27), guide.role, WHITE, 22, centered=True)
    for x in range(244, 311, 14):
        c.box((x, 109, 8, 5), FOAM)
    age = c.animation_time - c.menu.motion(c, ("lead", guide.start, guide.target), 1).start
    x = 305 if c.reduced_motion else 247 + round(58 * min(1, age / .38))
    c.box((x - 7, 104, 15, 15), color)
    c.box((x - 3, 108, 7, 7), INK)
    c.box((315, 81, 150, 61), DEEP, color)
    ink = "#ff968b" if guide.volts == "5 V" else "#89d4ff"
    for x in (331, 351, 371):
        c.box((x - 7, 92, 14, 14), ink)
        c.box((x - 3, 96, 6, 6), DEEP)
    center(c, guide.volts, (420, 98), 26, ink)
    # Another row may carry the same supply. Its printed sign can differ.
    row = guide.hover if guide.picture == "fits" and strip(guide.hover)[0] == "bus" else guide.target
    board_text.show(c, (317, 112, 146, 28), rail_name(row), WHITE, 23, centered=True)


def draw_card(c, guide):
    """Identify the actual starting socket, including spares on another board."""
    color = {"blocked": SUN, "fits": MINT}.get(guide.picture, FOAM)
    for y, label, contact in ((452, "From", guide.start),
                              (483, "Here" if guide.hover else "Find", guide.hover or guide.target)):
        c.box((952, y, 298, 29), DEEP)
        board_text.show(c, (960, y, 74, 29), label, FOAM if y == 452 else color, 22)
        board_text.show(c, (1037, y, 208, 29), board.address(contact), WHITE, 23, centered=True)
    caption = guide.observed or "Esc cancels the wire."
    board_text.show(c, (952, 514, 298, 27), caption, color, 23, centered=True)
