"""Live gate signals above the big board. Guide keeps the full switch model."""

import pygame as pg

from battery_quest.common.board_text import show
from battery_quest.common.console import INK, WHITE
from battery_quest.island.gate_display import (
    GAP, TRACE, gate_feed_warning, gate_phase, gate_values, moving_bit, open_gate_rails, rail_caption, switches,
)
from battery_quest.island.island_art import DEEP, FOAM, SEA
from battery_quest.island.island_parts import CHIP_COLORS, ENABLED


def badge(c, box, text, color, selected=False):
    c.box(box, color if selected else SEA, color)
    show(c, box.inflate(-6, 0), text, INK if selected else color, 26, centered=True)


def arrow(screen, left, right, bit, phase=None):
    """Match the marked pin even when the player can't distinguish the trace colors."""
    x, y = left
    end = right - 6
    ink = TRACE[bit]
    pg.draw.line(screen, ink, left, (end, y), 3)
    pg.draw.lines(screen, ink, False, ((end - 6, y - 6), (end, y), (end - 6, y + 6)), 3)
    if phase is not None and 0 <= phase <= 1:
        moving_bit(screen, ((x + 5, y), (end - 4, y)), bit, phase, size=5)


def power(g, module, box, supply):
    """A valid output of zero is different from a chip with no supply."""
    box = box.copy()
    missing = open_gate_rails(module, supply)
    focus = g.inspect_pin
    if module.enable:
        enable = g.live.levels.get(module.enable) if g.live and not g.circuit.short else None
        cell = box.copy()
        cell.w = box.w // 2 - 3
        cell.right = box.right
        badge(g.c, cell, f"EN={enable if enable is not None else '?'}",
              TRACE[enable] if supply[1] else GAP, focus == module.enable)
        box.width = cell.x - 6 - box.x
    if g.circuit.short:
        text = "Short"
    elif not missing:
        text = "Power"
    elif any(g.circuit.wrong_feed(pin, rail) for pin, rail in missing):
        text = "Wrong feed"
    elif gate_feed_warning(g.circuit, g.evaluate_wiring, missing):
        text = "Check wires"
    elif len(missing) == 2:
        text = "No power"
    else:
        text = rail_caption(*missing[0])
    selected = focus in (module.power, module.ground)
    powered = text == "Power"
    if powered:
        # A pixel check remains legible in monochrome.
        x, y = box.x + 12, box.centery
        pg.draw.lines(g.c.screen, ENABLED, False, ((x - 7, y), (x - 2, y + 5), (x + 7, y - 6)), 4)
        box.x += 23
        box.w -= 23
        if box.w < 65:
            text = "5 V"
    show(g.c, box, text, WHITE if selected else FOAM if powered else GAP, 23, centered=True)


def draw(g, module, box):
    c = g.c
    values, supply = gate_values(g, module)
    if g.circuit.short:
        values = (None,) * len(values)
    phase = gate_phase(g, module)
    full, tiny = box.w > 500, box.w < 400
    pin_width = 96 if full else 63 if tiny else 80
    row = box.inflate(0, -2)
    c.box(box, DEEP)
    output = row.copy()
    output.width = pin_width
    output.right = box.right
    # In the forecast and selector layouts leave room for the neighboring button.
    if not tiny and (full or module.enable or not all(supply)
                     or g.inspect_pin in (module.power, module.ground)):
        size = 110 if full else 81
        status = row.copy()
        status.w = size * (2 if module.enable else 1)
        status.right = box.right
        power(g, module, status, supply)
        output.right = status.left - 7
    cell = row.copy()
    cell.w = pin_width
    for i, (pin, bit) in enumerate(zip(module.pins, values, strict=True)):
        cell.x = output.x if i == len(values) - 1 else box.x + i * (pin_width + 5)
        badge(c, cell, f"{pin}={bit if bit is not None else '?'}", TRACE[bit], pin == g.inspect_pin)

    gate = row.copy()
    gate.w = 86 if full else 65 if not tiny else 56
    if module.enable:
        # EN lights the case independently of whether the output or lamp is high.
        gate.centerx = (box.left + output.right) // 2
        enabled = all(supply)
        badge(c, gate, "NOT", ENABLED if enabled else FOAM, enabled)
        if not enabled or None in values:
            phase = None
        if phase is not None and .45 <= phase <= .55:
            pg.draw.rect(c.screen, WHITE, gate, 2)
        arrow(c.screen, (box.x + pin_width, row.centery), gate.left, values[0],
              phase / .45 if phase is not None else None)
        arrow(c.screen, gate.midright, output.left, values[-1],
              (phase - .55) / .45 if phase is not None else None)
    else:
        gate.x = box.left + pin_width * 2 + 10
        show(c, gate, module.op, CHIP_COLORS[module.op], 26, centered=True)
        start = gate.right + 2
        width = output.x - start - 18
        if width >= 84:
            # The chip, strip and Guide all use the same switch network and clock.
            network = c.screen.subsurface((start, row.top, width, row.h))
            switches(network, module, values, phase, all(supply), out=width - 1, inline=True)
            start += width - 1
        arrow(c.screen, (start, row.centery), output.left, values[-1])
    elapsed = g.time - g.inspect_since - .32
    if not c.reduced_motion and 0 <= elapsed < .22:
        x = box.x + round((box.w - 27) * elapsed / .22)
        c.box((x, box.y, 27, 3), CHIP_COLORS[module.op])
    return box
