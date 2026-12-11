"""Pixel-art wipes for the four campaign worlds."""

from functools import cache
from math import sin, tau

import pygame as pg


PIER, GROVE, HALL, BAY = range(4)
CURTAIN_SECONDS = 1.60
SCENE_SECONDS = (0.40, 0.50, CURTAIN_SECONDS, 0.48)
WAVE_WIDTH = 116
ROW_HEIGHT = 12
CREST = (0, 8, 16, 28, 36, 36, 28, 20, 12, 4, 0, -8, -16, -24, -28, -28, -20, -12, -4)
CREST_PAD = max(abs(offset) for offset in CREST)
CANOPY = (8, 26, 40, 26, 8, 0, 14, 34, 22, 5, 12, 28)
SCAN_HEIGHT = 120


def smooth(progress):
    """Ease the motion at both ends of a wipe."""
    return progress * progress * (3 - 2 * progress)


def draw_wave(screen, outgoing, progress):
    """Wash the Pier in with the foam edge of a stepped wave."""
    width, height = screen.get_size()
    front = round((width + WAVE_WIDTH + 2 * CREST_PAD) * smooth(progress)) - CREST_PAD
    for row, y in enumerate(range(0, height, ROW_HEIGHT)):
        line = min(ROW_HEIGHT, height - y)
        tip = front + CREST[row % len(CREST)]
        edge = max(0, tip)
        if edge < width:
            screen.blit(outgoing, (edge, y), (edge, y, width - edge, line))
        screen.fill("#103246", (tip - WAVE_WIDTH, y, WAVE_WIDTH, line))
        screen.fill("#17647a", (tip - 64, y, 64, line))
        screen.fill("#30a7ac", (tip - 21, y, 21, line))
        screen.fill("#91e9cf", (tip - 7, y, 7, line))
        if row % 5 in (0, 1) and line > 3:
            screen.fill("#61bec0", (tip - 46, y + 3, 13, min(3, line - 3)))


def draw_grove(screen, outgoing, progress):
    """Sweep a diagonal canopy of leaves and berries down across Logic Grove."""
    width, height = screen.get_size()
    slope, band, tile = width // 4, 142, 26
    pad = max(CANOPY)
    depth = round((height + slope + band + pad) * smooth(progress)) - pad
    for i, x in enumerate(range(0, width, tile)):
        tip = depth - x * slope // width + CANOPY[i % len(CANOPY)]
        edge = max(0, tip)
        strip = min(tile, width - x)
        if edge < height:
            screen.blit(outgoing, (x, edge), (x, edge, strip, height - edge))
        screen.fill("#142d2b", (x, tip - band, strip, band))
        screen.fill("#23533b", (x, tip - 105, strip, 84))
        stem = x + 12
        for lift, leaf, vein in ((67, "#3b794a", "#61a759"), (17, "#569b51", "#9ad374")):
            y = tip - lift
            direction = -1 if (i + lift) % 2 else 1
            leaf_edge = stem + 18 * direction
            pg.draw.polygon(screen, leaf, (
                (stem, y + 12), (stem, y + 6), (stem - 10 * direction, y + 6),
                (stem - 10 * direction, y - 9), (stem + 6 * direction, y - 9),
                (stem + 6 * direction, y - 16), (leaf_edge, y - 16),
                (leaf_edge, y - 4), (stem + 10 * direction, y - 4),
                (stem + 10 * direction, y + 5),
            ))
            pg.draw.line(screen, vein, (stem, y + 7), (stem + 11 * direction, y - 9), 2)
        if i % 5 == 2:
            screen.fill("#8d465a", (stem - 6, tip - 37, 8, 8))
            screen.fill("#ef8e9e", (stem - 4, tip - 37, 4, 4))


@cache
def curtain_panels(half_width, height):
    """Build mirrored stage curtains with fixed pleats and gold embroidery."""
    fabric = pg.Surface((half_width, height))
    fabric.fill("#3c173b")
    folds = ((0, 15, "#62234b"), (15, 8, "#8c3a61"), (23, 5, "#a94c70"), (28, 11, "#772c53"))
    for x in range(0, half_width, 48):
        for offset, size, shade in folds:
            fabric.fill(shade, (x + offset, 0, size, height))
    fabric.fill("#a86154", (0, 16, half_width, 5))
    fabric.fill("#deab72", (0, 21, half_width, 3))
    fabric.fill("#e4af75", (half_width - 8, 0, 3, height))
    fabric.fill("#743b49", (half_width - 5, 0, 5, height))
    seam = half_width - 14
    for y in range(76, height, 112):
        pg.draw.polygon(fabric, "#cc8e64", ((seam, y - 6), (seam + 5, y), (seam, y + 6), (seam - 5, y)))
        fabric.fill("#f3c68d", (seam - 1, y - 2, 3, 3))
    return fabric, pg.transform.flip(fabric, True, False)


def draw_curtains(screen, outgoing, progress):
    """Close Clockwork Hall's stage curtains before opening on the new scene."""
    width, height = screen.get_size()
    if progress < 0.5 and outgoing is not None:
        screen.blit(outgoing, (0, 0))
    half = (width + 1) // 2
    # The parabola peaks at full closure, where both curtains slow to a stop.
    span = round(half * 4 * progress * (1 - progress))
    left, right = curtain_panels(half, height)
    screen.blit(left, (span - half, 0))
    screen.blit(right, (width - span, 0))


@cache
def scope_band(width):
    """Draw a phosphor trace and graticule on a dark oscilloscope screen."""
    band = pg.Surface((width, SCAN_HEIGHT))
    band.fill("#081a30")
    for x in range(0, width, 32):
        band.fill("#16384f", (x, 0, 2, SCAN_HEIGHT))
    for y in range(22, SCAN_HEIGHT, 24):
        band.fill("#1c4159", (0, y, width, 2))
    band.fill("#3b8baf", (0, 0, width, 5))
    band.fill("#90dcf1", (0, 5, width, 2))
    band.fill("#1d4866", (0, SCAN_HEIGHT - 4, width, 4))
    points = [(x, 60 + 4 * round(6 * sin(tau * x / 256))) for x in range(0, width + 8, 8)]
    pg.draw.lines(band, "#165578", False, points, 13)
    pg.draw.lines(band, "#2996b8", False, points, 6)
    pg.draw.lines(band, "#a3edf6", False, points, 2)
    return band


def draw_scope(screen, outgoing, progress):
    """Scan upward through Meter Bay with a glowing sine trace."""
    width, height = screen.get_size()
    edge = height - round((height + SCAN_HEIGHT) * smooth(progress))
    if edge > 0:
        screen.blit(outgoing, (0, 0), (0, 0, width, edge))
    if -SCAN_HEIGHT < edge < height:
        screen.blit(scope_band(width), (0, edge))


DRAWERS = (draw_wave, draw_grove, draw_curtains, draw_scope)


def draw_world_transition(screen, outgoing, progress, world):
    """Reveal the incoming screen using the destination world's animation."""
    DRAWERS[world](screen, outgoing, progress)


def draw_level_transition(screen, backdrop, progress, world):
    """Cover the old level at the handoff, then reveal the new one."""
    if world == HALL:
        draw_curtains(screen, None, progress)
    elif progress < 0.5:
        outgoing = screen.copy()
        screen.blit(backdrop, (0, 0))
        draw_world_transition(screen, outgoing, min(1, progress / 0.4), world)
    else:
        draw_world_transition(screen, backdrop, max(0, (progress - 0.6) / 0.4), world)
