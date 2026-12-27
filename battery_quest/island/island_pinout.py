"""Numbered pin diagrams and functions for the campaign and Sandbox trainers."""

from functools import cache
from typing import NamedTuple

import pygame as pg

from battery_quest.common.console import WHITE
from battery_quest.island.island_art import center
from battery_quest.island.island_nano import NANO_NAMES

PAPER, PRINT, RUBY, RULE, TINT = "#fffefa", "#202e3b", "#ab2036", "#b9c5cb", "#edf1f3"


class TrainerPin(NamedTuple):
    """Pair a numbered datasheet terminal with the corresponding breadboard label."""

    number: int
    name: str
    board: str
    kind: str
    function: str


@cache
def trainer_pins(module):
    """Name the pins by electrical function and number them for the training module."""
    pins = module.pins
    if module.is_button:
        outputs = ["VOUT"] if len(pins) == 1 else [f"VOUT{i}" for i in range(1, len(pins) + 1)]
        rows = [(module.power, "VIN", "Power", "5 V supply")]
        rows += [(pin, name, "Output", "Signal out") for pin, name in zip(pins, outputs, strict=True)]
    elif module.op in ("COPY", "MASK"):
        vcc, ground, data, *inhibit, output = pins
        rows = [
            (vcc, NANO_NAMES[vcc], "Power", "5 V supply"),
            (ground, NANO_NAMES[ground], "Ground", "0 V return"),
            (data, NANO_NAMES[data], "Input", "Data input"),
            *((pin, NANO_NAMES[pin], "Input", "Block input") for pin in inhibit),
            (output, NANO_NAMES[output], "Output", "Signal out"),
        ]
    elif module.enable:
        rows = [
            (pins[0], "IN", "Input", "Input bit"),
            (pins[-1], "OUT", "Output", "Output bit"),
            (module.power, "P+", "Power", "Power to +"),
            (module.enable, "EN", "Enable", "Enable at 0"),
        ]
    elif module.op:
        rows = [
            (module.power, "VCC", "Power", "5 V supply"),
            (module.ground, "GND", "Ground", "0 V return"),
        ]
        rows += [(pin, chr(ord("A") + i), "Input", "Logic input") for i, pin in enumerate(pins[:-1])]
        rows.append((pins[-1], "Y", "Output", "Logic out"))
    elif module.label == "D flip-flop":
        rows = [(pins[0], "D", "Input", "Data input"), (pins[1], "Q", "Output", "Stored bit")]
    elif module.led:
        rows = [(pins[0], "A", "Passive", "Anode +"), (pins[1], "K", "Passive", "Cathode −")]
    elif module.ohms:
        rows = [(pin, f"END{i}", "Passive", "Terminal") for i, pin in enumerate(pins, 1)]
    elif module.label == "Closed switch":
        rows = [(pin, f"SW{i}", "Passive", "Switch contact") for i, pin in enumerate(pins, 1)]
    else:
        rows = [(pin, pin, "Passive", "Terminal") for pin in pins]
    return tuple(
        TrainerPin(i, name, board, kind, function)
        for i, (board, name, kind, function) in enumerate(rows, 1)
    )


def draw_pinout(c, body, pins, *, levels=None):
    """Draw numbered pads and names. Return the leads in their signal-flow directions."""
    c.box(body, TINT, PRINT)
    incoming = tuple(pin for pin in pins if pin.kind != "Output")
    outgoing = tuple(pin for pin in pins if pin.kind == "Output")
    if not outgoing:
        incoming, outgoing = pins[:1], pins[1:]
    leads = {}
    for group, side, direction in ((incoming, body.left, -1), (outgoing, body.right, 1)):
        for j, pin in enumerate(group, 1):
            y = body.top + round(body.height * j / (len(group) + 1))
            terminal = (side + direction * 30, y)
            contact = (side + direction * 10, y)
            ink = RUBY if pin.kind == "Power" else PRINT
            pg.draw.line(c.screen, ink, terminal, contact, 2)
            pg.draw.rect(c.screen, ink, (terminal[0] - 2, y - 2, 5, 5))
            c.box((side - 10, y - 9, 21, 18), PAPER, ink)
            center(c, pin.number, (side, y), 14, ink)
            label = f"{pin.name}  {levels[pin.board]}" if levels and pin.kind == "Input" else pin.name
            center(c, label, (terminal[0] + direction * 29, y), 14, ink)
            leads[pin.board] = (terminal, contact) if direction < 0 else (contact, terminal)
    return leads


def draw_pin_functions(c, origin, width, pins):
    """List each pin number, standard name, board label and function in a compact table."""
    left, top = origin
    columns = (8, 39, 101, 156)
    widths = (27, 58, 50, width - 162)
    height = 19
    c.box((left, top, width, height), PRINT)
    for x, label in zip(columns, ("No.", "Pin", "Board", "Function"), strict=True):
        c.text(label, left + x, top + 1, 14, WHITE)
    for j, pin in enumerate(pins):
        top += height
        c.box((left, top, width, height), TINT if j % 2 == 0 else PAPER)
        for x, w, label in zip(
            columns, widths, (pin.number, pin.name, pin.board, pin.function), strict=True
        ):
            c.text(label, left + x, top + 1, 14, RUBY if label in ("VIN", "VCC", "P+") else PRINT, width=w)
    bottom = top + height
    c.box((left, bottom, width, 1), RULE)
    return bottom
