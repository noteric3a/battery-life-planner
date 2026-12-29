"""Show what the recorder receives from the player's protected driver."""

import pygame as pg

from battery_quest.common.console import GOLD, MINT, RED
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, center


LABELS = {"0": "Idle", "1": "Recording", "noise": "Interference", "?": "No signal", "!": "Fault"}
COLORS = {"0": FOAM, "1": MINT, "noise": GOLD, "?": GOLD, "!": RED}


def state(bits, drive):
    if drive == "1" and (bits["A"] or bits["B"]):
        return "noise"
    return drive


def drive(circuit, row):
    """Unknown or unsafe inputs never start the recorder."""
    if circuit.short or "L" in circuit.bare_leds:
        return "!"
    return row.actual if row and "L" in circuit.pins else "?"


def command(g):
    return drive(g.circuit, g.live)


def observation(bits, drive):
    signal = state(bits, drive)
    if signal == "0" and bits["C"] and (bits["A"] or bits["B"]):
        return "Motor noise. Recorder idle."
    if signal == "1":
        return "Recording in quiet water." if bits["C"] else "Recording without a request."
    if signal == "noise":
        return "Recording motor interference."
    return f"{LABELS[signal]}."


def display(g, area):
    """Keep the three physical inputs visible beside an independent recorder readout."""
    c, bits = g.c, g.bits
    signal = state(bits, command(g))
    color = COLORS[signal]
    c.box(area, DEEP)
    if area.h <= 25:
        for i, name in enumerate("ABC"):
            center(c, f"{name}{bits[name]}", (area.x + 18 + i * 33, area.centery),
                   17, MINT if bits[name] else FOAM)
        plot = pg.Rect(area.x + 103, area.y + 2, 51, 19)
        label = area.x + 232, area.centery
    else:
        for i, name in enumerate("ABC"):
            text = (f"{name} Motor {'on' if bits[name] else 'off'}" if name != "C"
                    else "C Request" if bits[name] else "C Off")
            cell = pg.Rect(area.x + 3 + i * 97, area.y + 1, 92, 18)
            c.box(cell, SEA, EDGE)
            center(c, text, cell.center, 16, MINT if bits[name] else FOAM)
        plot = pg.Rect(area.x + 8, area.y + 22, 126, 30)
        label = area.x + 215, area.y + 38
    c.box(plot, SEA, EDGE)
    center(c, LABELS[signal], label, 20, color)
    if signal in ("1", "noise"):
        # This is a state illustration, with no measured waveform or units.
        levels = ((0, 0, 2, -1, 0, 1, -2, 0, 0) if signal == "1" else (0, 3, -3, 2, -2, 3, -3, 3, 0))
        points = [(plot.x + 4 + round(i * (plot.w - 8) / 8), plot.centery + level * (plot.h // 10))
                  for i, level in enumerate(levels)]
        pg.draw.lines(c.screen, color, False, points, 2)
        if not c.reduced_motion:
            cursor = plot.x + 3 + int(g.now * 38) % (plot.w - 6)
            pg.draw.line(c.screen, FOAM, (cursor, plot.y + 3), (cursor, plot.bottom - 4))
    elif signal == "0":
        c.box((plot.centerx - 4, plot.centery - 4, 2, 8), color)
        c.box((plot.centerx + 2, plot.centery - 4, 2, 8), color)
    else:
        center(c, signal, plot.center, 15, color)
