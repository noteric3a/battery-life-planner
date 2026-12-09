"""Live instrument faces shared by the breadboard, sidebar and mini lessons."""

import pygame as pg

from battery_quest.common.console import GOLD, MINT, RED, WHITE, font
from battery_quest.island.island_art import DEEP, FOAM, center
from battery_quest.island.island_meter import LIVE, sample

LCD = "#092a31"


def measurement(g):
    """Resolve the selected leads and distinguish a real zero from an open circuit."""
    if g.tips is not None:
        title = ("Place the red probe", "Place the black probe", "Red minus black")[len(g.tips)]
        if len(g.tips) < 2:
            return title, None, "—"
        signal, probe = g.manual_reading, LIVE
    else:
        probe = g.probes[g.probe_index]
        title, signal = probe.label, g.reading
        if "M" not in g.pins:
            return "Place the meter", None, "—"
    if g.circuit.short:
        return title, None, "SHORT"
    if signal is None:
        return title, None, "OPEN"
    if signal[1] and probe.phase is None and g.mode != "flow":
        title += "  ·  " + ("midpoint" if g.c.reduced_motion else "slow sweep")
    value = sample(signal, g.sample_time if g.mode == "flow" else g.now, probe)
    return title, value, f"{value:.2f} V"


def live_face(g, sprite):
    """Put the active reading on the component without changing the cached artwork."""
    _, _, text = measurement(g)
    image = sprite.copy()
    rect = pg.Rect(18, 6, 54, 24)
    image.fill(LCD, rect)
    size = 15
    while size > 10 and font(size).size(text)[0] > rect.width - 2:
        size -= 1
    label = font(size).render(text, True, RED if text == "SHORT" else MINT)
    image.blit(label, label.get_rect(center=rect.center))
    return image


def scale_bar(c, rect, fraction, color=MINT):
    """Draw a fixed full-scale bar with ten divisions and a visible midpoint."""
    x, y, w, h = rect
    filled = round(w * min(1, max(0, fraction)))
    c.box(rect, "#315361")
    if filled:
        c.box((x, y, filled, h), color)
    for i in range(1, 10):
        c.box((x + round(w * i / 10) - 1, y, 2, h), LCD)
    c.box((x + w // 2 - 1, y - 3, 2, h + 6), WHITE)


def instrument(c, rect, title, value, text, *, leads_left=False):
    """Pair a numeric reading with a scale and two color-coded sockets."""
    x, y, w, h = rect
    tall = h >= 90
    c.box(rect, "#d5892c")
    c.box((x + 2, y + 2, w - 4, h - 5), GOLD)
    socket = x + 19 if leads_left else x + w - 19
    if leads_left:
        x += 30
    c.box((x + 6, y + 6, w - 42, h - 12), DEEP)
    c.box((x + 8, y + 8, w - 46, h - 16), LCD)
    mid = x + (w - 30) // 2
    for sign, color in ((-1, "#e3433a"), (1, "#1a2333")):
        pin = (socket, y + h // 2 + sign * (18 if tall else 12))
        pg.draw.circle(c.screen, color, pin, 10)
        pg.draw.circle(c.screen, DEEP, pin, 5)
    center(c, title, (mid, y + (21 if tall else 18)), 15, FOAM)
    color = RED if text == "SHORT" else MINT if value is not None else WHITE
    center(c, text, (mid, y + (50 if tall else 43)), 29 if tall else 21, color)
    if tall:
        if text in ("OPEN", "SHORT"):
            note = {"OPEN": "Connect M to the circuit", "SHORT": "Check the supply rails"}[text]
            center(c, note, (mid, y + h - 24), 15, FOAM)
        elif value is not None:
            center(c, "0", (x + 22, y + h - 24), 15, FOAM)
            center(c, "5 V", (x + w - 62, y + h - 24), 15, FOAM)
            scale_bar(c, (x + 37, y + h - 29, w - 122, 10), abs(value) / 5)


def board_meter(g):
    """Leave space for the probe controls when a level uses multiple readings."""
    compact = g.tips is not None or len(g.probes) > 1
    instrument(g.c, (956, 512, 290, 64 if compact else 108), *measurement(g))
