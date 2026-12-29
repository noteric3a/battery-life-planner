"""Show what the dock radio does with the player's odd-parity output."""

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, RED, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, center


STOP = 10
STATES = {"0": "Resend", "1": "Accept", "?": "No signal", "!": "Check wiring"}
COLORS = {"0": GOLD, "1": MINT, "?": FOAM, "!": RED}


def command(circuit, row):
    """Use the protected L reading. Missing power cannot accept a message."""
    if circuit.short or "L" in circuit.bare_leds:
        return "!"
    if row is None or "L" not in circuit.pins or circuit.undriven_buttons:
        return "?"
    return row.actual


def packet(c, levels, x, y):
    """Show two received data bits and an extra check bit."""
    for i, pin in enumerate("ABC"):
        bit = levels.get(pin)
        left = x + i * 47 + (4 if pin == "C" else 0)
        border = GOLD if pin == "C" else EDGE
        c.box((left, y + 17, 42, 22), MINT if bit == 1 else DEEP, border)
        center(c, f"{pin}   {'?' if bit is None else bit}", (left + 21, y + 28), 16, INK if bit else WHITE)
    center(c, "DATA", (x + 44, y + 8), 14, FOAM)
    center(c, "CHECK", (x + 119, y + 8), 14, GOLD)


def decision_mark(c, signal, x, y):
    color = COLORS[signal]
    c.box((x - 11, y - 10, 22, 20), DEEP, color)
    if signal == "1":
        pg.draw.lines(c.screen, color, False, ((x - 6, y), (x - 2, y + 4), (x + 6, y - 5)), 2)
    elif signal == "0":
        pg.draw.lines(c.screen, color, False, ((x - 6, y + 2), (x - 6, y - 4), (x + 5, y - 4), (x + 5, y + 3)), 2)
        pg.draw.lines(c.screen, color, False, ((x + 1, y), (x + 5, y + 4), (x + 9, y)), 2)
    else:
        center(c, signal, (x, y), 17, color)


def draw_live(g, area, focused):
    """The receiver acts on the actual signal, even when the logic is wrong."""
    c, signal = g.c, command(g.circuit, g.live)
    c.box(area, DEEP, GOLD if focused else EDGE)
    levels = g.live.levels if g.live and not g.circuit.short else {}
    packet(c, {p: v for p, v in levels.items() if p not in g.circuit.undriven_buttons}, area.x + 8, area.y + 8)
    x, y = area.x + 168, area.centery
    decision_mark(c, signal, x, y)
    center(c, STATES[signal], (area.x + 235, y - 8), 19, COLORS[signal])
    center(c, f"L = {signal}", (area.x + 235, y + 11), 14, WHITE)

    # The packet flashes on input. The actual decision is already visible.
    slide = c.menu.motion(c, (g, "radio packet"), int(g.live.inputs, 2) if g.live else -1, .23)
    age = (c.animation_time - slide.start) / slide.duration
    if slide.origin != slide.target and 0 <= age < 1 and signal in ("0", "1"):
        pg.draw.rect(c.screen, COLORS[signal], (area.x + 10, area.bottom - 5, round(138 * age), 2))
