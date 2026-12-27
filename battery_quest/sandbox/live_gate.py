"""Trace the actual signals on a single or measured Logic board gate."""

from typing import NamedTuple

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import INK, WHITE
from battery_quest.island.gate_display import TRACE, gate_values
from battery_quest.island.island_art import DEEP, FOAM, SUN, center
from battery_quest.island.island_parts import CHIP_COLORS, ENABLED


class Signal(NamedTuple):
    source: str
    label: str
    bit: int


class Reading(NamedTuple):
    op: str
    inputs: tuple[Signal, Signal]
    output: str
    bit: int | None
    caption: str


def select(g):
    """Only follow a measured output if the red tip is there and black is grounded."""
    circuit = g.circuit
    if g.tips is None:
        if len(circuit.blocks) == 1 and not circuit.open_gate_path(g.live):
            return circuit.blocks[0]
    elif len(g.tips) == 2 and circuit.net(g.tips[1]) == circuit.nodes["-"]:
        node = circuit.net(g.tips[0])
        return next((m for m in circuit.blocks if circuit.nodes[m.pins[-1]] == node), None)


def explain(op, bits, output):
    """Connect the observed input pattern to this gate's rule."""
    if op == "XOR":
        return "Different inputs give 1." if output else "Matching inputs give 0."
    if op in ("AND", "NAND"):
        return f"Two ones give {output}." if all(bits) else f"At least one 0 gives {output}."
    return f"At least one 1 gives {output}." if any(bits) else f"Two zeros give {output}."


def read(g):
    """Use the current row, including a high EN that releases the NOT driver."""
    circuit, row = g.circuit, g.live
    if (g.mode != "play" or not row or not row.voltages or g.input_pause or g.alert or circuit.short
            or circuit.bare_leds or circuit.unpowered_buttons or circuit.gate_supply_faults
            or circuit.held_enable or circuit.led_hint):
        return
    gate = select(g)
    if gate is None:
        return
    values, feeds = gate_values(g, gate)
    output = gate.pins[-1]
    pins = (gate.pins[0], gate.enable) if gate.enable else gate.pins[:-1]
    labels = ("IN", "EN") if gate.enable else pins
    if not feeds[0] or not all(pin in row.levels for pin in pins):
        return
    inputs = tuple(Signal(circuit.signal_source(circuit.nodes[p]), name, row.levels[p])
                   for p, name in zip(pins, labels, strict=True))
    if any(signal.source is None for signal in inputs):
        return
    bit = values[-1]
    if not feeds[1]:
        # Several gates can share an enable. The first fault may be on a different chip.
        if output not in circuit.disabled or circuit.enable_buttons.get(output) != inputs[1].source:
            return
        # A resistor may still hold the output at a voltage when the gate releases it.
        if circuit.nodes[output] in row.voltages:
            caption = f"Other parts set {output} now."
        else:
            caption = f"No fixed voltage at {output}."
    elif circuit.error or bit is None:
        return
    elif gate.enable:
        roles = circuit.inverter_controls()
        if roles:
            button = inputs[0 if bit else 1].source
            if lamp := circuit.bare_after_toggle(tuple(circuit.inputs.items()), button):
                caption = f"Check LED {lamp} first."
            else:
                caption = f"Try {button}. Watch {output} flip." if bit else f"0 V. Try {button} to turn it off."
        else:
            caption = "EN is 0. NOT flips IN."
    else:
        caption = explain(gate.op, values[:-1], bit)
    return Reading(gate.op, inputs, output, bit, caption)


def trace(c, left, right, y, color, key):
    """Briefly follow a changed signal without delaying its displayed value."""
    c.box((left, y - 2, right - left, 4), color)
    if c.reduced_motion:
        return
    age = c.animation_time - c.menu.motion(c, ("gate-trace", key), 1).start
    if 0 <= age < .4:
        x = left + round((right - left - 6) * age / .4)
        c.box((x, y - 5, 6, 10), WHITE)


def draw(c, reading):
    """A live two-row pin diagram in the same space as the library examples."""
    op, signals, output, bit, caption = reading
    for signal, y in zip(signals, (466, 497), strict=True):
        source, label, value = signal
        color = TRACE[value]
        c.box((952, y - 14, 104, 28), DEEP)
        board_text.show(c, (953, y - 13, 31, 26), "−" if source == "-" else source, FOAM, 21, centered=True)
        pg.draw.polygon(c.screen, FOAM, ((986, y - 7), (994, y), (986, y + 7)))
        board_text.show(c, (996, y - 13, 32, 26), label, WHITE, 21, centered=True)
        c.box((1029, y - 14, 27, 28), color)
        center(c, value, (1042, y), 24, INK)
        trace(c, 1056, 1076, y, color, (output, signal))

    active = bit is not None
    color = (ENABLED if active else TRACE[None]) if op == "NOT" else CHIP_COLORS[op]
    pg.draw.rect(c.screen, DEEP, (1075, 452, 82, 59), border_radius=6)
    pg.draw.rect(c.screen, color, (1075, 452, 82, 59), 3, border_radius=6)
    center(c, "LIVE", (1116, 469), 18, FOAM)
    center(c, op, (1116, 493), 23, color)
    if active:
        trace(c, 1157, 1179, 481, TRACE[bit], (output, bit))
        pg.draw.polygon(c.screen, TRACE[bit], ((1170, 473), (1180, 481), (1170, 489)))
        c.box((1180, 464, 70, 34), DEEP)
        board_text.show(c, (1180, 465, 40, 32), output, WHITE, 22, centered=True)
        c.box((1220, 464, 30, 34), TRACE[bit])
        center(c, bit, (1235, 481), 27, INK)
    else:
        for left in (1157, 1171):
            c.box((left, 479, 8, 4), TRACE[None])
        c.box((1180, 454, 70, 55), DEEP)
        center(c, output, (1215, 468), 21)
        center(c, "OFF", (1215, 492), 22, SUN)
    board_text.show(c, (952, 513, 298, 27), caption, WHITE if active else SUN, 22, centered=True)
