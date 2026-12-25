"""Small waterfront instruments for the working meter stations on the pier."""

from functools import cache

import pygame as pg

INK, IRON, LIGHT = "#0a1631", "#56718d", "#def5ff"
RED, ORANGE, BRASS = "#bd4350", "#ff8152", "#ffcf66"
SEA, FOAM, MINT = "#216aa0", "#6cdbe9", "#78ffbb"


def signal(s, x, y, color, direction=1, phase=0):
    """Two stepped radio arcs spreading out from a transmitter."""
    for a in (3, 6):
        if phase and not 0 <= phase - a + 2 <= 3:
            continue
        side = x + a * direction
        pg.draw.lines(s, color, False, (
            (side - 2 * direction, y - a + 1), (side, y - a + 3),
            (side, y + a - 3), (side - 2 * direction, y + a - 1),
        ))


@cache
def radio(on, phase=0):
    """Fit an aerial and two radio waves beside the mixer scope title."""
    s = pg.Surface((15, 12), pg.SRCALPHA)
    pg.draw.lines(s, LIGHT, False, [(4, 11), (7, 3), (10, 11)])
    s.fill(IRON, (5, 9, 5, 1))
    s.fill(BRASS if on else IRON, (6, 3, 3, 3))
    for side in (-1, 1):
        signal(s, 7, 5, MINT if on else IRON, side, phase)
    return pg.transform.scale_by(s, 2)


@cache
def wave_generator():
    """A stepped metal transmitter with a violet rim, amber trace and miniature aerial."""
    s = pg.Surface((54, 18), pg.SRCALPHA)
    s.fill(INK, (6, 1, 42, 16))
    s.fill(INK, (7, 0, 40, 18))
    s.fill("#7653ae", (7, 1, 40, 16))
    s.fill("#c3aeff", (8, 1, 38, 1))
    s.fill("#493d75", (8, 16, 38, 1))
    s.fill("#0c243b", (8, 2, 28, 14))
    s.fill("#325168", (9, 9, 26, 1))
    pg.draw.lines(s, BRASS, False, ((9, 9), (13, 5), (17, 5), (25, 13), (29, 13), (33, 9)))
    s.fill(INK, (37, 3, 9, 12))
    pg.draw.lines(s, LIGHT, False, ((39, 11), (41, 6), (43, 11)))
    s.fill(IRON, (40, 10, 3, 1))
    s.fill(BRASS, (40, 5, 3, 2))
    for x in (38, 44):
        s.fill(MINT, (x, 4, 1, 4))
    s.fill(MINT, (39, 13, 5, 1))
    return s


def station_values(stop, leads):
    """Use the station terminals for its gauges, even when the hand probes are elsewhere."""
    if stop in (5, 22):
        pair = leads[0] if leads else None, (2.5 if stop == 5 else 1, 0)
        names = "M", "Goal"
    else:
        pair = leads or (None, None)
        names = "F1", "F2"
        if stop == 25:
            # The meter subtracts input from output. The speakers face input to output.
            pair = pair[::-1]
            names = "Pin 3", "Pin 6"
    levels = tuple(None if v is None else min(10, max(0, round(v[0] * 2))) for v in pair)
    return levels, names, pair


@cache
def station_preview(stop, *, small=False):
    """Show the goal on a map card or on the meter before it is installed."""
    levels = {5: (5,), 22: (2,), 23: (), 24: (5, 5), 25: (5, 5)}
    sprite = station(stop, True, levels[stop], 0)
    return pg.transform.scale(sprite, (54, 26)) if small else sprite


@cache
def station(stop, working, levels, phase, *, bypass=False):
    """Show the station's own signals in half-volt steps, independent of hand probes."""
    s = pg.Surface((54, 26), pg.SRCALPHA)
    light = MINT if working else IRON
    lamp = "#fff69d" if working else "#81445c"

    def r(x, y, w, h, shade):
        s.fill(shade, (x, y, w, h))

    def panel(x, y, w, h, shade):
        r(x, y, w, h, INK)
        r(x + 1, y + 1, w - 2, h - 2, shade)

    def column(x, y, height):
        panel(x, y, 6, 12, "#303958")
        if height is not None:
            r(x + 1, y + 11 - height, 4, height, MINT if working else ORANGE)
            r(x + 1, y + 11 - height, 4, 1, LIGHT)

    for x, y, w in ((2, 21, 15), (13, 24, 9), (22, 22, 23), (44, 20, 9), (39, 24, 10)):
        r(x, y, w, 2, SEA)
        r(x + (phase // 3 if working else 1), y, w - 3, 1, FOAM)

    if stop == 5:  # A ruler at the jetty shows the half-tide mark.
        for x in (5, 18):
            panel(x, 7, 5, 15, "#975347")
            r(x + 1, 9, 1, 11, ORANGE)
        panel(1, 7, 26, 5, "#a75838")
        r(2, 8, 23, 1, BRASS)
        panel(25, 0, 9, 24, LIGHT)
        for y in range(2, 23, 3):
            r(26, y, 5 if y % 2 else 3, 1, INK)
        r(26, 11, 7, 3, RED)
        r(26, 11, 6, 1, ORANGE)
        if levels[0] is not None:
            y = 22 - 2 * levels[0]
            pg.draw.polygon(s, INK, ((33, y), (40, y - 4), (40, y + 4)))
            pg.draw.polygon(s, lamp if working else ORANGE, ((34, y), (39, y - 2), (39, y + 2)))
            panel(40, y - 2, 8, 5, light if working else ORANGE)
        r(21, 21, 4, 1, FOAM)
    elif stop == 22:  # A floating sensor reads the surface and radios back.
        r(26, 2, 3, 11, INK)
        r(27, 4, 1, 8, LIGHT)
        r(25, 2, 5, 5, INK)
        r(26, 3, 3, 3, lamp)
        for d in (-1, 1):
            signal(s, 27, 5, light, d, phase)
        panel(21, 10, 13, 7, BRASS)
        r(24, 12, 7, 3, INK)
        if levels[0] is not None:
            r(25, 13, (levels[0] + 1) // 2, 1, light if working else ORANGE)
        panel(12, 16, 31, 4, LIGHT)
        panel(15, 19, 25, 4, RED)
        for x in (16, 24, 32):
            r(x, 17, 4, 2, ORANGE)
        r(18, 22, 19, 1, FOAM)
    elif stop == 23:  # The three mixer channels feed a radio tower.
        pg.draw.lines(s, LIGHT, False, ((4, 21), (11, 5), (18, 21)), 2)
        for y, w in ((13, 7), (17, 11)):
            r(12 - w // 2, y, w, 1, IRON)
        for side in (-1, 1):
            signal(s, 11, 5, light, side, phase)
        panel(9, 3, 5, 5, ORANGE)
        r(10, 4, 2, 2, lamp)
        panel(19, 2, 32, 20, "#67559a")
        r(20, 3, 29, 1, "#c8aaff")
        r(21, 5, 28, 8, INK)
        pg.draw.lines(s, light, False, ((22, 9), (25, 9), (28, 6), (31, 6), (36, 11),
                                        (40, 11), (43, 8), (47, 8)))
        for x, y, color in ((25, 15, BRASS), (34, 18, ORANGE), (43, 16, FOAM)):
            r(x, 14, 2, 6, INK)
            r(x - 2, y, 6, 2, color)
    elif stop == 24:  # The bridge brings the two equal taps to the center.
        for x in (10, 39):
            panel(x, 2, 6, 21, IRON)
            r(x + 1, 3, 2, 18, LIGHT)
            panel(x - 1, 1, 8, 6, RED)
            r(x + 1, 2, 4, 3, lamp)
        pg.draw.lines(s, BRASS, False, ((1, 15), (12, 5), (21, 10), (33, 10), (41, 5), (52, 15)))
        for x in (6, 17, 21, 33, 37, 48):
            r(x, 11 if x in (6, 48) else 10, 1, 6, LIGHT)
        panel(1, 15, 52, 4, ORANGE)
        panel(20, 13, 15, 7, LIGHT)
        for x, col in ((23, ORANGE), (26, ORANGE), (29, "#724134"), (32, BRASS)):
            r(x, 14, 2, 5, col)
        for x, height in zip((10, 39), levels):
            column(x, 7, height)
        if bypass:
            # Show the direct jumper above the orange resistor on the deck.
            for width, color in ((4, INK), (2, "#ff6f58")):
                pg.draw.lines(s, color, False, ((14, 13), (14, 6), (40, 6), (40, 13)), width)
            panel(23, 1, 9, 11, "#c13737")
            r(27, 3, 1, 4, LIGHT)
            r(27, 8, 1, 1, LIGHT)
    elif stop == 25:  # A pair of horns repeats the same signal.
        for x, facing in ((13, 1), (41, -1)):
            panel(x - 2, 10, 5, 12, IRON)
            panel(x - 7, 19, 15, 4, RED)
            r(x - 5, 20, 11, 1, ORANGE)
            panel(x - 4, 8, 9, 6, BRASS)
            end = x + 6 * facing
            pg.draw.polygon(s, INK, ((x, 8), (end, 3), (end, 18), (x, 13)))
            pg.draw.polygon(s, LIGHT, ((x, 9), (end - facing, 5), (end - facing, 16), (x, 12)))
            r(end, 4, 1, 13, ORANGE)
            signal(s, end, 10, light, facing, phase)
        for x, height in zip((1, 47), levels):
            column(x, 7, height)
    return pg.transform.scale_by(s, 2)
