"""Repeat the active meter on the task sheet without changing what it samples."""

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, MINT, RED, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SUN, center
from battery_quest.island.island_gauges import LCD, measurement
from battery_quest.island.island_meter import W_SIGNAL, sample, volts, wave_time


def display(c, box, text, value):
    """Match the pixel case, dark glass and gold rim of the physical voltmeter."""
    c.box(box, LCD, GOLD)
    c.box((box.x + 1, box.bottom - 3, box.w - 2, 3), "#b46728")
    color = RED if text == "SHORT" else MINT if value is not None else WHITE
    board_text.show(c, box.inflate(-12, -4), text, color, 29, centered=True)


def subtraction(g, area, value):
    """Make the sign of the meter reading visible even when the probes are reversed."""
    c, x, y = g.c, area.left, area.centery
    leads = g.hand_leads if g.tips is not None else g.lab_leads[g.probe_index]
    t = wave_time(g)
    red, black = (sample(v, t) for v in leads)
    for i, (name, number, tint) in enumerate((("Red", red, RED), ("Black", black, FOAM))):
        box = pg.Rect(x + i * 243, area.y, 207, area.h)
        c.box(box, DEEP, EDGE)
        # Show polarity without depending on colour vision.
        px = box.left + 19
        pg.draw.circle(c.screen, tint, (px, y), 13)
        pg.draw.circle(c.screen, "#bf3340" if not i else "#10121d", (px, y), 11)
        c.box((px - 7, y - 1, 15, 3), WHITE)
        if not i:
            c.box((px - 1, y - 7, 3, 15), WHITE)
        label = f"{number:.2f} V"
        if i and number < 0:
            label = f"({label})"
        board_text.show(c, (px + 18, area.y, 164, area.h), f"{name}  {label}", tint, 24, centered=True)
    center(c, "−", (x + 225, y), 32, WHITE)
    # Resolve the difference at full precision first. Rounding the two leads
    # for display can change their apparent difference by a hundredth.
    center(c, "=" if round(red - black, 2) == value else "≈", (x + 468, y), 30, WHITE)


def compare(g, area):
    """One cycle, one voltage scale and a shared instant for source W and meter M."""
    c, t = g.c, wave_time(g)
    y = area.centery + 1
    clock = pg.Rect(area.left + 187, area.top, 262, area.h)
    c.box(clock, DEEP, EDGE)
    c.box((clock.left + 9, y, 244, 2), EDGE)
    left = clock.left + 11
    at = left + round(60 * t)
    c.box((at - 1, clock.top + 1, 2, clock.h - 2), FOAM)
    for signal, color, is_source in ((W_SIGNAL, GOLD, True), (g.reading, MINT, False)):
        points = [(left + i, y - round(5.5 * volts(signal, i / 60))) for i in range(241)]
        pg.draw.lines(c.screen, color, False, points, 3)
        marker = at, y - round(5.5 * volts(signal, t))
        if is_source:
            for x, row in ((area.left + 10, y), marker):
                c.box((x - 8, row - 8, 17, 17), DEEP)
                pg.draw.rect(c.screen, color, (x - 8, row - 8, 17, 17), 3)
        else:
            for point in ((area.right - 19, y), marker):
                pg.draw.circle(c.screen, DEEP, point, 6)
                pg.draw.circle(c.screen, color, point, 4)
    center(c, f"W  {sample(W_SIGNAL, t):.2f} V", (area.left + 98, y), 25, SUN)


def draw(g, area, status, *, compact=False):
    """Keep warnings and unfinished edits ahead of any optional illustration."""
    c = g.c
    area = pg.Rect(area)
    title, value, text = measurement(g)
    full = (not compact and area.w >= 880 and value is not None and not g.circuit.error
            and g.moving_tip is None and g.meter_keys_available)
    wave = full and g.number == 23 and g.tips is None
    box = pg.Rect(area.right - 166, area.top, 166, area.h)
    if full:
        diagram = pg.Rect(box.x - 486, area.top, 486, area.h)
        if wave:
            compare(g, diagram)
            text = "M  " + text
            status = "Midpoint" if c.reduced_motion else "Live wave"
            if g.probes[g.probe_index].phase is not None:
                status = "Held high" if g.probe_index == 1 else "Held low"
        else:
            subtraction(g, diagram, value)
            status = title if g.tips is None else "Hand probes"
            if g.tips is not None and c.reduced_motion and any(v[1] for v in g.hand_leads):
                status = "Midpoint"
        if g.ready or g.can_log_reading:
            status = g.check_caption
        area.width = diagram.left - 8 - area.left
    else:
        if g.moving_tip is not None:
            if compact:
                text = "Last  " + text
            else:
                status = "Last pair · Place the probe or cancel the move"
        elif not compact and g.tips is not None and value is None and not g.circuit.short:
            status = title if len(g.tips) < 2 else f"{title} · No connection"
        elif value is not None and g.circuit.error:
            text = "Preview  " + text
        area.width = box.left - 10 - area.left
    board_text.show(c, area, status, FOAM if compact else SUN, 22 if compact else 25, rows=2 if compact else 1)
    display(c, box, text, value)
