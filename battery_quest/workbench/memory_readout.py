"""Read a mounted memory chip above the wiring, without masking a single hole."""

import pygame as pg

from battery_quest.common.console import INK, MINT, font
from battery_quest.island.gate_display import CASE_TRACE, TRACE, moving_bit, source_caption
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, center
from battery_quest.island.island_parts import CHIP_COLORS
from battery_quest.island.island_pulse import CLOCK_CAPTURE, clock_wave, paused_wave


def readout(g, module):
    """D can change immediately after a clock edge. Q always shows the actual saved bit."""
    d, q = module.pins
    incoming = g.live.levels.get(d) if g.live and not g.circuit.short else None
    source = source_caption(g.circuit, d)
    pending = g.next_memory
    paused = pending is None or g.editing_clock_board or bool(g.circuit.short)
    if paused:
        # A missing signal on the other chip stops this one too, even with a wire attached.
        other = g.missing_data if incoming is not None and pending is None else ""
        label = f"No {other} signal" if other else "Paused"
    else:
        label = "Tick" if g.tick_at is None else f"Read {g.bits[q]}"
    return source, incoming, g.bits[q], paused, label


def tag(c, rect, pin, bit, selected):
    """Keep the digit legible independently of the high and low colors."""
    value = "?" if bit is None else bit
    tint = TRACE[bit]
    c.box(rect, tint if selected else SEA, tint)
    center(c, f"{pin}={value}", rect.center, 22 if rect.h < 28 else 25, INK if selected else tint)


def draw(g, module, box, *, recorded_d=None):
    """Reserve the task line for the chip, or just the title when a warning needs that line."""
    c = g.c
    source, incoming, saved, paused, label = readout(g, module)
    if recorded_d is not None:
        incoming, paused, label = recorded_d, False, "Read"
    d, q = module.pins
    small = box.w < 400
    full = box.w > 500
    mid = box.centery
    clip = c.screen.get_clip()
    c.screen.set_clip(clip.clip(box))
    c.box(box, DEEP)
    left = pg.Rect(box.x, box.y + 1, 83 if small else 96, box.h - 2)
    right = left.copy()
    right.right = box.right - (99 if full else 0)
    if not small:
        if g.circuit.short:
            source = "Short"
        space = 145 if full else 104
        size = 24 if full else 22
        while size > 15 and font(size).size(source)[0] > space - 8:
            size -= 1
        center(c, source, (box.x + space // 2, mid), size, CASE_TRACE if g.circuit.short else FOAM)
        left.x += space
    if full:
        center(c, "Saved", (right.right + 51, mid), 24, FOAM)
    tag(c, left, d, incoming, g.inspect_pin == d)
    tag(c, right, q, saved, g.inspect_pin == q)

    when = g.blocked_tick_at if paused else g.tick_pulse_at
    age = None if c.reduced_motion or when is None else g.time - when
    wave = paused_wave if paused else clock_wave
    w = 60 if full else 36 if paused else 44
    x = left.right + (7 if small else 12)
    wave(c.screen, (x, mid - 6, w, 14), age)
    x += w + 7
    if not small or recorded_d is not None:
        size = 23 if full else 19
        while size > 15 and font(size).size(label)[0] > right.left - x - 6:
            size -= 1
        width = font(size).size(label)[0]
        center(c, label, (x + width // 2, mid), size, CASE_TRACE if paused else MINT)
        x += width + 9
    if not paused:
        # Animate only the bit actually stored on this edge, even in feedback circuits.
        end = right.left - 8
        path = ((x, mid), (end, mid))
        pg.draw.line(c.screen, EDGE, *path, 3)
        pg.draw.lines(c.screen, MINT, False, ((end - 7, mid - 7), (end, mid), (end - 7, mid + 7)), 3)
        if age is not None and 0 <= age < CLOCK_CAPTURE:
            moving_bit(c.screen, path, saved, age / CLOCK_CAPTURE, size=6)

    elapsed = g.time - g.inspect_since - .32
    if not c.reduced_motion and 0 <= elapsed < .22:
        x = box.x + round((box.w - 27) * elapsed / .22)
        c.box((x, box.y, 27, 3), CHIP_COLORS["DFF"])
    c.screen.set_clip(clip)
    return box
