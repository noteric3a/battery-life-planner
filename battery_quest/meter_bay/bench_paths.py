"""What sits between the tips on Meter Bay's series and parallel benches."""

from collections import defaultdict
from functools import lru_cache

import pygame as pg

from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.island.island_art import DEEP, center
from battery_quest.island.island_pulse import CYAN, YELLOW


# Two clear sections of the channel between the banks, away from all three link columns.
TRACE = pg.Rect(293, 379, 150, 28)
CAPTION = pg.Rect(510, 379, 150, 28)


def sections(s, reading):
    """Group conducting resistors by their two electrical endpoints, in board order."""
    groups = defaultdict(list)
    for i, flow in enumerate(reading.test_flow):
        if flow:
            a, b, _ = s.rig.resistors[i]
            groups[frozenset((s.net(a), s.net(b)))].append(i)
    return tuple(tuple(group) for group in groups.values())


def path_name(reading, groups):
    if reading.error:
        return "Open path · OL"
    if not groups:
        return "Joined · 0 Ω"
    parallel = any(len(group) > 1 for group in groups)
    if len(groups) == 1:
        return "Parallel" if parallel else "One resistor"
    return "Series + parallel" if parallel else "Series"


def resistance_note(s, reading):
    """Explain the measured section, including readings at an unintended pair of tips."""
    groups = sections(s, reading)
    if not groups:
        return "The tips are joined directly. No resistor separates them, so the meter reads 0 Ω."
    if len(groups) > 1:
        if any(len(group) > 1 for group in groups):
            return "The single resistor is in series with the fork. Its resistance adds to the two branches’ combined resistance."
        return "The same test current passes through both resistors. Their resistances add."
    if len(groups[0]) > 1:
        return "Both branches join the same two points. Together they give less resistance than either branch alone."
    part = groups[0][0]
    a, b, _ = s.rig.resistors[part]
    if s.rig.hidden and part == len(s.rig.resistors) - 1:
        return "The meter reaches just the mystery part. Read its unit carefully before logging the value."
    return f"Only the resistor between {a} and {b} carries test current. Swap the tips and the resistance stays the same."


@lru_cache(maxsize=16)
def small_resistor(image):
    """Use the same bands as the actual part. A missing label also hides its bands here."""
    return pg.transform.scale(image, (42, 12))


def _contact(screen, x, y, red):
    screen.fill(WHITE, (x - 5, y - 5, 10, 10))
    screen.fill("#ee4649" if red else "#111224", (x - 4, y - 4, 8, 8))
    screen.fill("#ffc1b4" if red else "#687f99", (x - 3, y - 3, 5, 2))


def draw_resistance(c, s, reading, parts, t):
    """Draw the section actually reached, with moving contacts on the metal leads only."""
    screen = c.screen
    groups = sections(s, reading)
    for box in (TRACE, CAPTION):
        pg.draw.rect(screen, DEEP, box, border_radius=5)
    ink = CYAN if groups else GOLD
    center(c, path_name(reading, groups), CAPTION.center, 15, ink)
    left, right = TRACE.left + 10, TRACE.right - 10
    x, y = TRACE.center
    forward = not groups or reading.test_flow[groups[0][0]] > 0
    if reading.error:
        pg.draw.lines(screen, ink, False, ((left, y), (x - 19, y), (x + 7, y - 10)), 3)
        pg.draw.line(screen, ink, (x + 19, y), (right, y), 3)
    elif not groups:
        pg.draw.line(screen, ink, (left, y), (right, y), 3)
    else:
        width = (right - left) // len(groups)
        for i, group in enumerate(groups):
            a = left + i * width
            b = a + width
            for j, index in enumerate(group):
                row = y if len(group) == 1 else y - 6 + 12 * j
                pg.draw.lines(screen, ink, False, ((a, y), (a, row), (b, row), (b, y)), 2)
                image = small_resistor(parts[index].image)
                screen.blit(image, image.get_rect(center=((a + b) // 2, row)))
                if not c.reduced_motion:
                    distance = 6 + round((width // 2 - 24) * (t % 1))
                    for pos in (a + distance, b - width // 2 + distance + 15):
                        px = pos if forward else a + b - pos
                        screen.fill(WHITE, (px - 2, row - 1, 4, 4))
            if i:
                screen.fill(WHITE, (a - 3, y - 3, 6, 6))
    _contact(screen, left, y, forward)
    _contact(screen, right, y, not forward)


def meter_position(rig):
    """Identify which part of the loop the missing jumper belongs to."""
    if rig.gap.endswith("-"):
        return "Return"
    if not rig.gap.startswith("+"):
        return "Lower"
    return "Both" if len(rig.resistors) > 1 else "Feed"


def current_note(rig):
    """Read the current bars in the same order as the parts on this board."""
    return {
        "Feed": "Each full segment is 1 mA. Choose Log reading or turn power off to move a tip.",
        "Return": "The same current returns through the meter after both resistors. Each full segment is 1 mA.",
        "Lower": "Only the lower branch passes through the meter. Each full segment is 1 mA.",
        "Both": "The meter is before the split. Add the two bars to get the supply current.",
    }[meter_position(rig)]


def _gap(c, s, x, y, live):
    """Fit the meter in the opening only when the two probes really bridge it."""
    screen = c.screen
    if s.linked:
        screen.fill(MINT, (x - 21, y - 2, 43, 5))
        return "Link closed"
    first, last = map(s.net, s.rig.gap)
    red = s.net(s.red) if s.red else None
    black = s.net(s.black) if s.black else None
    fitted = {first, last} == {red, black}
    if fitted:
        ink = YELLOW if live else MINT
        screen.fill(ink, (x - 21, y - 1, 43, 3))
        pg.draw.circle(screen, ink, (x, y), 8)
        pg.draw.circle(screen, DEEP, (x, y), 6)
        # Keep the circled A small enough to fit on just one branch.
        for j, row in enumerate(("010", "101", "111", "101", "101")):
            for i, pixel in enumerate(row):
                if pixel == "1":
                    screen.fill(WHITE, (x - 3 + 2 * i, y - 5 + 2 * j, 2, 2))
    else:
        for offset in range(-10, 11, 6):
            screen.fill(GOLD, (x + offset, y - 1, 3, 2))
    for net, side in ((first, x - 18), (last, x + 18)):
        if net in (red, black):
            # On a shared strip show the tip the player can keep.
            _contact(screen, side, y, net == first if red == black else net == red)
        else:
            pg.draw.circle(screen, GOLD, (side, y), 4)
            pg.draw.circle(screen, DEEP, (side, y), 2)
    if s.moving:
        return "Place " + s.moving
    step = s.current_step()
    if step is None:
        return " to ".join(s.rig.gap).replace("-", "−") + "  ·  open"
    return {"red": "Move red", "black": "Move black", "clear": "Clear tips",
            "swap": "Swap tips", "power": "Meter ready", "log": "Meter ready"}[step]


def _current_bars(c, position, currents, measured):
    """One segment per mA. A single loop has one bar even with two parts in series."""
    split = position in ("Lower", "Both")
    center(c, position, (CAPTION.left + 40, CAPTION.centery), 15, WHITE)
    for i, value in enumerate(currents if split else currents[:1]):
        y = CAPTION.centery + (i * 12 - 6 if split else 0)
        ink = YELLOW if measured[i] else "#a6c3d4"
        for j in range(5):
            x = CAPTION.left + 77 + 13 * j
            c.box((x, y - 4, 11, 8), "#334e67")
            width = min(11, round(11 * (abs(value) - j)))
            if width > 0:
                c.box((x, y - 4, width, 8), ink)
                c.box((x, y - 4, width, 2), WHITE)


def draw_current(c, s, reading, parts):
    """Show the jumper, gap or ammeter in its real place relative to the resistors."""
    screen = c.screen
    for box in (TRACE, CAPTION):
        pg.draw.rect(screen, DEEP, box, border_radius=5)
    position = meter_position(s.rig)
    currents = reading.branch_ma if reading else ()
    live = bool(currents)
    measured = tuple(position != "Lower" or i == 1 for i in range(len(currents)))
    wire = YELLOW if live else "#90a9ba"
    x, y = TRACE.left, TRACE.centery
    left, right = x + 17, x + 133
    # Lead paths follow the supply from left to right. The sign changes in the
    # meter when the tips swap, while the supply still drives the same direction.
    if position in ("Both", "Lower"):
        start = x + (71 if position == "Both" else 24)
        end = x + 122
        pg.draw.line(screen, wire, (left, y), (start, y), 2)
        pg.draw.line(screen, wire, (end, y), (right, y), 2)
        for i, row in enumerate((y - 6, y + 6)):
            color = "#a6c3d4" if live and not measured[i] else wire
            pg.draw.lines(screen, color, False, ((start, y), (start, row), (end, row), (end, y)), 2)
            image = small_resistor(parts[i].image)
            screen.blit(image, image.get_rect(center=(x + 97, row)))
        gap = (x + 49, y + 6) if position == "Lower" else (x + 44, y)
    else:
        pg.draw.line(screen, wire, (left, y), (right, y), 2)
        centers = (x + 35, x + 72) if position == "Return" else (x + 98,)
        for part, cx in zip(parts, centers, strict=True):
            image = small_resistor(part.image)
            screen.blit(image, image.get_rect(center=(cx, y)))
        gap = (x + 110 if position == "Return" else x + 44, y)
    screen.fill(DEEP, (gap[0] - 19, gap[1] - 1, 39, 4))
    caption = _gap(c, s, *gap, live)
    for side, symbol, color in ((x + 10, "+", "#ca3838"), (x + 140, "−", "#236da5")):
        screen.fill(color, (side - 7, y - 7, 15, 15))
        screen.fill(WHITE, (side - 4, y - 1, 9, 3))
        if symbol == "+":
            screen.fill(WHITE, (side - 1, y - 4, 3, 9))
    if live:
        _current_bars(c, position, currents, measured)
    else:
        center(c, caption, CAPTION.center, 15, MINT if caption == "Meter ready" else GOLD)
    return measured
