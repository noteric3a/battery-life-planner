"""Live instrument faces shared by the breadboard, sidebar and mini lessons."""

import pygame as pg

from battery_quest.common.console import GOLD, MINT, RED, WHITE, font
from battery_quest.island.island_art import DEEP, FOAM, center
from battery_quest.island.island_meter import LIVE, W_SIGNAL, sample, volts, wave_time
from battery_quest.island.pier_instruments import station_preview

LCD = "#092a31"


def measurement(g):
    """Resolve the selected leads and distinguish a real zero from an open circuit."""
    if g.tips is not None:
        title = ("Place the red probe", "Place the black probe", "Red minus black")[len(g.tips)]
        if len(g.tips) == 1 and g.red_open:
            return "Red probe   •   OPEN", None, "—"
        if len(g.tips) < 2:
            return title, None, "—"
        signal, probe = g.manual_reading, LIVE
        if g.open_tips:
            title = "Both probes" if len(g.open_tips) == 2 else ("Red probe", "Black probe")[g.open_tips[0]]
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
    if "M" not in g.pins and g.tips is None:
        image.blit(station_preview(g.number, small=True), (rect.x, rect.y - 1))
        return image
    size = 15
    while size > 10 and font(size).size(text)[0] > rect.width - 2:
        size -= 1
    label = font(size).render(text, True, RED if text == "SHORT" else MINT)
    image.blit(label, label.get_rect(center=rect.center))
    return image


def transmitter_face(g, sprite):
    """Show W's signed voltage and phase on its case, even when the meter is reading M."""
    image = sprite.copy()
    image.fill("#0c243b", (16, 4, 56, 28))
    if g.circuit.short:
        text = font(14).render("SHORT", True, RED)
        image.blit(text, text.get_rect(center=(44, 18)))
        return image
    t = wave_time(g)
    value = sample(W_SIGNAL, t)
    image.fill("#385370", (19, 11, 49, 1))
    curve = [(19 + i, 11 - round(2.5 * volts(W_SIGNAL, i / 12))) for i in range(49)]
    pg.draw.lines(image, GOLD, False, curve, 2)
    x, y = curve[round(t * 12)]
    image.fill(WHITE, (x - 2, y - 2, 5, 5))
    text = font(13 if value < 0 else 14).render(f"{value:.2f} V", True, "#ffecac")
    image.blit(text, text.get_rect(center=(44, 24)))
    return image


def draw_meter_case(g, rect, *, preview=False):
    """Enlarge the installed meter while keeping its lead and contact outside the LCD."""
    c = g.c
    _, value, text = ("", None, "—") if preview else measurement(g)
    x, y, w, h = rect
    c.box(rect, "#152339")
    c.box(rect.inflate(-4, -4), "#be6423")
    c.box((x + 2, y + 2, w - 4, h - 7), GOLD)
    c.box((x + 4, y + 2, w - 8, 2), "#ffe6a1")
    display = pg.Rect(x + 5, y + 5, w - 23, h - 11)
    c.box(display, LCD, "#183341")
    if getattr(g, "number", None) == 5:
        if g.tips is None:
            c.box((x + w - 16, y + h // 2 - 2, 10, 3), "#2872aa")
    else:
        for j, color in enumerate(("#ed4942", "#12223a")):
            center_pt = x + w - 10, y + h // 2 - 8 + 15 * j
            pg.draw.circle(c.screen, color, center_pt, 6)
            pg.draw.circle(c.screen, DEEP, center_pt, 3)
    if preview:
        scene = station_preview(g.number, small=True)
        c.screen.blit(scene, scene.get_rect(center=display.center))
        return
    tint = RED if text == "SHORT" else "#9affdc" if value is not None else WHITE
    size = 22 if h >= 40 else 19
    while size > 14 and font(size).size(text)[0] > display.w - 3:
        size -= 1
    center(c, text, (display.centerx, display.centery - (3 if h >= 40 else 0)), size, tint)
    if h >= 40 and value is not None:
        scale_bar(c, (display.x + 5, display.bottom - 7, display.w - 10, 3), abs(value) / 5, tint)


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
    title, value, text = measurement(g)
    if g.bridge_bypass and g.tips is None:
        title = "M to ground   •   Taps joined"
    instrument(g.c, (956, 512, 290, 64 if compact else 108), title, value, text)
