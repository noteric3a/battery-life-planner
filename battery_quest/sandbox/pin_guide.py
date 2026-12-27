"""Locate one missing Logic board connection without choosing the player's wire."""

from functools import lru_cache
from typing import NamedTuple

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, WHITE
from battery_quest.island.island_art import DEEP, FOAM, SUN, center
from battery_quest.island.island_board import address
from battery_quest.island.island_levels import Module
from battery_quest.island.island_parts import CHIP_COLORS, ENABLED
from battery_quest.sandbox.sandbox_circuit import SandboxCircuit


class Clue(NamedTuple):
    part: Module
    pin: str
    role: str
    line: str


class Caution(NamedTuple):
    title: str
    line: str


def feed_clue(circuit, clue):
    """Power can wake an output that is already wired to another source or a bare LED."""
    contact = circuit.pins[clue.pin]
    target = circuit.supply_target(contact)
    if not target:
        return
    output = clue.part.pins[-1]
    node = circuit.nodes[output]
    for driver in circuit.lesson.drivers:
        if driver != output and circuit.nodes.get(driver) == node:
            other = {"+": "5 V", "-": "0 V"}.get(driver, driver)
            return Caution(f"{output} meets {other}", "Keep sources apart.")
    if any(m.led for m in circuit.parts):
        trial = SandboxCircuit(circuit.lesson, circuit.pins, (*circuit.wires, (contact, target)),
                               circuit.switch_open, circuit.inputs)
        if trial.short:
            return Caution(f"Check {output}", "Keep sources apart.")
        unsafe = trial.unsafe_setting()
        if trial.bare_leds or unsafe:
            lamp = min(trial.bare_leds) if trial.bare_leds else unsafe[0]
            return Caution(f"Check LED {lamp}", "Is there a resistor in its path?")
    return clue


@lru_cache(maxsize=1)
def diagnose(circuit):
    """Follow the solver's first fault once per immutable circuit snapshot."""
    h = circuit.fault_hole
    if not h or circuit.short or circuit.bare_leds or circuit.fault_wire or circuit.missing_feed:
        return
    pins = circuit.probe(h)
    if len(pins) != 1:
        return
    pin, = pins
    if circuit.pins[pin] != h or circuit.spare_rail(pin) or circuit.signal_source(circuit.nodes[pin]):
        return
    if circuit.unpowered_buttons:
        part = circuit.unpowered_buttons[0]
        if pin == part.power:
            return feed_clue(circuit, Clue(part, pin, "Power", "Which row has 5 V?"))
        return
    if circuit.gate_supply_faults:
        gate = next(iter(circuit.gate_supply_faults))
        if pin == circuit.gate_supply_faults[gate][0]:
            if pin == gate.power:
                return feed_clue(circuit, Clue(gate, pin, "P+" if gate.enable else "Power", "Which row has 5 V?"))
            return feed_clue(circuit, Clue(gate, pin, "Ground", "Which row is at 0 V?"))
        return
    for gate in circuit.blocks:
        if pin == gate.enable:
            return feed_clue(circuit, Clue(gate, pin, "EN", "0 on EN turns NOT on."))
        if pin == circuit.floating_input and pin in gate.pins[:-1]:
            if gate.enable:
                # EN can be driven by a second gate whose own input is still missing.
                if circuit.rows[0].levels.get(gate.enable) != 0:
                    return
                return Clue(gate, pin, "IN", "IN needs a 0 or 1.")
            return Clue(gate, pin, "Input", "What can send 0 or 1?")


def read(g):
    """Leave active edits, probes, playback and checked warnings to their own guides."""
    if g.mode == "play" and g.tips is None and not g.alert and not g.indication and g.circuit.error:
        clue = diagnose(g.circuit)
        if not g.input_pause or (g.start and isinstance(clue, Caution)):
            return clue


def draw(c, pins, clue):
    """Map the actual socket order, including a left-side EN at the board's right edge."""
    if isinstance(clue, Caution):
        c.box((952, 452, 298, 36), DEEP)
        board_text.show(c, (955, 453, 292, 34), f"!  {clue.title}", SUN, 26, centered=True)
        board_text.show(c, (952, 490, 298, 50), clue.line, WHITE, 24, rows=2, centered=True)
        return
    part, pin, role, line = clue
    h = pins[pin]
    cols = [pins[p][2] for p in part.terminals]
    above = h[3] < 5
    y, cy = (467, 497) if above else (495, 465)
    color = ENABLED if role == "IN" else CHIP_COLORS.get(part.op, FOAM)
    c.box((952, 450, 130, 62), DEEP)
    c.box((959, cy - 14, 116, 28), INK, color)
    center(c, part.op or "Button", (1017, cy), 22, color)
    age = c.animation_time - c.menu.motion(c, ("pin-clue", pin, h), 1).start
    pulse = 0 if c.reduced_motion else max(0, 1 - age / .45)
    for pad, column in zip(part.terminals, cols, strict=True):
        x = 1017 + 12 * (2 * column - min(cols) - max(cols))
        c.box((x - 2, y if above else cy + 14, 4, 16), FOAM)
        if pad == pin:
            pg.draw.circle(c.screen, GOLD, (x, y), 12 + round(4 * pulse))
            center(c, "?", (x, y), 20, INK)
        else:
            tint = "#ffbe56" if pad == part.pins[-1] else "#f4a399" if pad == part.power else "#9fdef7"
            pg.draw.circle(c.screen, tint, (x, y), 8)
            pg.draw.circle(c.screen, DEEP, (x, y), 4)
    board_text.show(c, (1086, 450, 164, 31), f"{pin}  {role}", SUN, 25, centered=True)
    board_text.show(c, (1086, 481, 164, 30), address(h), FOAM, 24, centered=True)
    board_text.show(c, (952, 513, 298, 28), line, WHITE, 24, centered=True)
