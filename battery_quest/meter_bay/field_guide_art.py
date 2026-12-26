"""Small instrument diagrams for the Field Guide's stationary reference cards."""

import pygame as pg

from battery_quest.common.console import GOLD, INK, WHITE
from battery_quest.island.island_art import FOAM, center
from battery_quest.meter_bay.rooftop import CYAN, EDGE, NIGHT, PANEL


RED, RETURN, COPPER = "#ff9b88", "#8dc8ee", "#e5b77b"


def lead(c, ink, *points):
    pg.draw.lines(c.screen, ink, False, points, 3)


def ring(c, x, y, ink):
    c.box((x - 4, y - 4, 9, 9), PANEL, ink)
    c.box((x - 1, y - 1, 3, 3), ink)


def resistor(c, x, y):
    c.box((x - 22, y - 8, 44, 17), COPPER, NIGHT)
    for offset, ink in ((-13, "#68402d"), (-5, "#cb5248"), (4, "#ec873a"), (14, GOLD)):
        c.box((x + offset, y - 7, 4, 15), ink)


def meter_path(c, x, y, kind):
    """V leaves the main path intact. Ω isolates the part. mA fills a gap."""
    left, right, middle = x + 30, x + 142, x + 86
    bottom = y + 54
    lead(c, RED, (left, bottom), (left, y + 21), (middle - 22, y + 21))
    lead(c, RETURN, (right, bottom), (right, y + 21), (middle + 22, y + 21))
    c.box((middle - 22, y + 7, 44, 28), PANEL, CYAN)
    center(c, kind, (middle, y + 21), 16, WHITE)
    if kind == "mA":
        lead(c, FOAM, (x + 5, bottom), (left, bottom))
        lead(c, FOAM, (right, bottom), (x + 166, bottom))
        center(c, "Gap", (middle, bottom), 16, GOLD)
    else:
        a, b = (x + 5, x + 166) if kind == "V" else (left, right)
        lead(c, FOAM, (a, bottom), (b, bottom))
        resistor(c, middle, bottom)
        if kind == "Ω":
            center(c, "OFF", (x + 165, y + 21), 14, GOLD, True)
    ring(c, left, bottom, RED)
    ring(c, right, bottom, RETURN)


def probes(c, x, y):
    """Draw two distinct probe grips, pointed at two separate contacts."""
    for dx, ink, fill, caption in ((28, RED, "#9e4345", "1"), (103, RETURN, "#243453", "2")):
        tip_x = x + dx
        lead(c, ink, (tip_x - 14, y + 11), (tip_x - 7, y + 11))
        c.box((tip_x - 7, y + 7, 17, 29), fill, ink)
        c.box((tip_x - 4, y + 12, 4, 18), ink)
        c.box((tip_x - 1, y + 36, 6, 13), ink)
        c.box((tip_x + 1, y + 48, 2, 7), WHITE)
        ring(c, tip_x + 2, y + 62, ink)
        center(c, caption, (tip_x + 24, y + 25), 19, ink, True)


def screen_trace(c, x, y, kind):
    """Distinguish signal/ground at the inputs from the scope's two axes."""
    scale = kind == "ms/div"
    plot = pg.Rect(x + (17 if scale else 46), y + 7, 129 if scale else 121, 57)
    c.box(plot, PANEL, CYAN)
    for px in range(plot.x + 15, plot.right, 15):
        c.box((px, plot.top + 1, 1, plot.height - 2), EDGE)
    for py in range(plot.y + 14, plot.bottom, 14):
        c.box((plot.x + 1, py, plot.width - 2, 1), EDGE)
    if scale:
        px, py = plot.x + 13, plot.bottom - 10
        lead(c, FOAM, (px, py - 32), (px, py), (plot.right - 14, py))
        pg.draw.polygon(c.screen, FOAM, ((px, py - 36), (px - 4, py - 29), (px + 4, py - 29)))
        pg.draw.polygon(c.screen, FOAM, ((plot.right - 10, py), (plot.right - 17, py - 4), (plot.right - 17, py + 4)))
        center(c, "V", (px + 13, py - 25), 15, GOLD, True)
        center(c, "ms", (plot.right - 28, py - 12), 15, GOLD, True)
    else:
        lead(c, RED, (x + 15, plot.y + 11), (plot.left, plot.y + 11))
        lead(c, RETURN, (x + 15, plot.bottom - 10), (plot.left, plot.bottom - 10))
        ring(c, x + 15, plot.y + 11, RED)
        ring(c, x + 15, plot.bottom - 10, RETURN)
        steps = (0, -7, -14, -21, -21, -14, -7, 0, 7, 14, 14, 7, 0)
        points = [(plot.x + 7, plot.centery)]
        for i, step in enumerate(steps, 1):
            x = plot.x + 7 + 8 * i
            points.extend(((x, points[-1][1]), (x, plot.centery + step)))
        lead(c, GOLD, *points)


def card(c, rect, label, title, lines):
    """One visual example and up to three short directions, clear of the shortcut row."""
    c.box(rect, NIGHT, EDGE)
    c.box((rect.x + 9, rect.y + 8, 274, 73), PANEL, EDGE)
    c.box((rect.x + 83, rect.y + 16, 2, 57), EDGE)
    center(c, label, (rect.x + 46, rect.centery), 17, CYAN)
    x, y = rect.x + 98, rect.y + 8
    if label == "PROBES":
        probes(c, x, y)
    elif label in ("SCOPE", "ms/div"):
        screen_trace(c, x, y, label)
    else:
        meter_path(c, x, y, label)
    c.text(title, rect.x + 303, rect.y + 8, 21, WHITE)
    for i, line in enumerate(lines):
        c.text(line, rect.x + 303, rect.y + 30 + i * 18, 18, FOAM)
