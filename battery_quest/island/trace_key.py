"""A one-line illustrated key for the circuit the player is checking."""

from functools import lru_cache
from typing import NamedTuple

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import INK, MINT, WHITE
from battery_quest.island import replay_gates
from battery_quest.island.island_art import DEEP, SUN
from battery_quest.island.island_parts import stamp
from battery_quest.island.island_pulse import CYAN, PURPLE, YELLOW, spark
from battery_quest.island.island_trials import open_memory_pin, undriven_clock_inputs


class Key(NamedTuple):
    icon: str
    title: str
    message: str
    tint: str
    pin: str | None = None


UNSAFE = Key("!", "Unsafe", "A lamp has a path without a resistor.", "#ff9883")
GATE_OFF = Key("?", "Gate off", "EN is high. This NOT gate sends no signal.", SUN)
MISSING = Key("?", "Missing", "Go back to wiring and open Parts.", SUN)
UNKNOWN = Key("?", "Unknown", "A signal is missing. A 0 would mean low.", SUN)


def clock_warning(g, row):
    """Distinguish a blocked next sample from the register driving the lamps now."""
    circuit = g.circuit
    if circuit.floating_input not in ("D1", "D0"):
        return
    saved = tuple(pin for pin in ("Q1", "Q0") if pin in g.bits)
    data = tuple("D" + pin[1:] for pin in saved)
    if any(pin not in circuit.pins for pin in (*saved, *data)):
        return
    missing = undriven_clock_inputs(data, row)
    if not missing or not all(open_memory_pin(circuit, circuit.pins[pin]) for pin in missing):
        return
    pins = " and ".join(missing)
    value = "".join(str(g.bits[pin]) for pin in saved)
    name = "Saved Q" if len(saved) > 1 else saved[0]
    return Key("?", "Tick paused", f"No signal at {pins}. {name} stays at {value}.", SUN)


def replay_warning(g):
    """Keep Guide's question and the illustrated key on the same fault."""
    row = g.live
    if (row or g.circuit).unprotected:
        return UNSAFE
    if row and replay_gates.disabled(g, row):
        return GATE_OFF
    if any(m.led and m.pins[0] not in g.circuit.pins for m in g.circuit.lesson.modules):
        return MISSING
    if row and (warning := clock_warning(g, row)):
        return warning
    if row and replay_gates.incomplete(g, row):
        pin = g.circuit.floating_input
        if (pin in g.circuit.pins and pin not in row.levels
                and row.actual and all(bit in "01" for bit in row.actual)):
            return Key("?", "Open input", f"No signal at {pin}. Check this input first.", SUN, pin)
        return UNKNOWN


def replay_key(g):
    """Use the current row and actual component crossings, including reversed resistors."""
    if warning := replay_warning(g):
        return warning
    row = g.live
    flow = g.flow
    if flow.output:
        return Key("feedback", "Feedback", "Pin 3 reads voltage. Pin 6 feeds back to pin 2.", PURPLE)
    # High-impedance inputs can see a high through a resistor with no current.
    if any(m.ohms and any(pair in flow.parts and pair not in flow.signal_parts
                           for pair in (m.pins, m.pins[::-1])) for m in g.circuit.parts):
        if g.c.reduced_motion:
            return Key("resistor", "Current", "The same current enters and leaves the resistor.", SUN)
        return Key("heat", "Heat", "Orange shows heat. Current in = current out.", "#ffab53")
    if flow.signal_parts:
        return Key("voltage", "Voltage", "This input reads voltage and draws no current.", MINT)
    if row:
        # A dark lamp alone cannot tell us what the gate is sending. Look up
        # the driver before the series resistor, whichever side it sits on.
        for lamp in g.circuit.parts:
            if lamp.led and (pin := g.circuit.led_feed(lamp.pins)) and row.levels.get(pin) == 0:
                message = {"hydrophone": "The recorder drive is low at 0 V.",
                           "message_receiver": "The receiver input is low at 0 V.",
                           "feeder_driver": "The feeder drive is low at 0 V."}.get(
                               lamp.fixture, "The lamp gets a real signal at 0 V.")
                return Key("0", "Low", message, CYAN)
    if g.bits or g.circuit.blocks:
        return Key("logic", "Signals", "Read the numbers on the board. 1 is high. 0 is low.", MINT)
    return Key("wire", "Path", "Follow the highlighted connections.", SUN)


def draw_legend(g, top, *, sandbox=False):
    """The Wide view also uses this 36-pixel strip. Keep all marks inside it."""
    c = g.c
    digital = g.bits or g.circuit.blocks
    divider = g.flow.output
    c.screen.blit(spark(YELLOW, 8), (30, top - 1))
    label = "Input divider" if divider else "Path" if digital or c.reduced_motion else "Current"
    board_text.show(c, (77, top, 182, 36), label, SUN, 24)
    if digital:
        for x, bit, name, tint in ((172, "1", "High", YELLOW), (310, "0", "Low", CYAN)):
            c.box((x, top + 3, 34, 30), tint)
            board_text.show(c, (x, top, 34, 36), bit, INK, 25, centered=True)
            board_text.show(c, (x + 44, top, 83, 36), name, tint, 24)
    elif divider:
        c.screen.blit(spark(PURPLE, 8), (294, top - 1))
        board_text.show(c, (344, top, 494, 36), "Op-amp output and feedback", PURPLE, 24)
    if sandbox:
        board_text.show(c, (542, top, 360, 36), "Esc to return to editing", WHITE, 22, centered=True)
    else:
        for i, (pin, value) in enumerate(g.bits.items()):
            x = 465 + i * 112
            if pin not in g.pins or pin in g.circuit.undriven_buttons:
                value = "?"
            tint = {1: YELLOW, 0: CYAN, "?": WHITE}[value]
            c.box((x, top + 2, 99, 32), DEEP)
            board_text.show(c, (x, top, 60, 36), pin, WHITE, 23, centered=True)
            board_text.show(c, (x + 58, top, 34, 36), str(value), tint, 25, centered=True)


@lru_cache(maxsize=48)
def icon(kind, tint, frame):
    """Draw on a fixed pixel grid, keeping motion clear of the letters."""
    art = pg.Surface((22, 13), pg.SRCALPHA)
    if kind in ("heat", "resistor"):
        y = 8 if kind == "heat" else 6
        pg.draw.lines(art, INK, False, [(1, y), (4, y), (6, y - 3), (9, y + 3),
                                       (12, y - 3), (15, y + 3), (17, y), (21, y)], 2)
        if kind == "heat":
            for j, x in enumerate((7, 11, 15)):
                art.fill("#9a390d", (x, 3 - (j + frame) % 3, 2, 2))
    elif kind == "feedback":
        pg.draw.lines(art, INK, False, [(1, 4), (18, 4), (18, 10), (5, 10), (5, 7)], 2)
        pg.draw.polygon(art, INK, [(7, 0), (14, 4), (7, 8)])
    elif kind in ("logic", "voltage", "wire"):
        y = 6 if kind == "wire" else 3
        pg.draw.lines(art, INK, False, [(1, 9), (8, 9), (8, y), (20, y)], 2)
        art.fill(INK, (0, 8, 4, 4))
        art.fill(INK, (18, y - 1, 4, 4))
    elif kind == "!":
        pg.draw.polygon(art, INK, [(1, 12), (11, 0), (21, 12)])
        art.fill(tint, (10, 4, 3, 4))
        art.fill(tint, (10, 9, 3, 2))
    else:
        digit = pg.Surface((3, 5), pg.SRCALPHA)
        stamp(digit, kind, 0, 0, INK)
        art.blit(pg.transform.scale(digit, (8, 11)), (7, 1))
        for x in (0, 17):
            art.fill(INK, (x, 6, 5, 2))
    return pg.transform.scale_by(art, 2)


def draw_replay_key(g, area):
    """Fit the same key above a wide board and below a board with Guide open."""
    if gate := replay_gates.focus(g):
        replay_gates.draw(g, area, gate)
        return
    c = g.c
    key = replay_key(g)
    badge = pg.Rect(area.x, area.y, 174, area.h)
    c.box(badge, key.tint)
    age = g.flow_elapsed
    frame = int(age * 7) % 3 if key.icon == "heat" else 0
    image = icon(key.icon, key.tint, frame)
    c.screen.blit(image, image.get_rect(center=(badge.left + 26, badge.centery)))
    board_text.show(c, (badge.left + 52, badge.y, badge.w - 56, badge.h), key.title, INK, 24, centered=True)
    text = pg.Rect(badge.right + 14, area.y, area.right - badge.right - 14, area.h)
    board_text.show(c, text, key.message, WHITE, 25)
