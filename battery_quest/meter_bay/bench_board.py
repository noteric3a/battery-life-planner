"""Meter Bay fixtures. A named test pad is an ordinary breadboard contact."""

from collections import defaultdict
from functools import cache
from itertools import pairwise

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, MUTED, WHITE, font
from battery_quest.common.wiring import TOP_MINUS, TOP_PLUS, hole, strip
from battery_quest.island import island_board
from battery_quest.island.island_art import DEEP, center
from battery_quest.island.island_board import BOARD, CONTACTS, address, arch, plastic, point
from battery_quest.island.island_parts import resistor
from battery_quest.island.island_pulse import CYAN, YELLOW, pulse, resistor_body
from battery_quest.workbench.bench_view import component_image

PADS = {
    "+": (1, TOP_PLUS),
    "-": (27, TOP_MINUS),
    "A": (6, 1),
    "B": (15, 1),
    "C": (24, 1),
    "D": (6, 8),
    "E": (15, 8),
    "F": (24, 8),
}
POSITIVE, RETURN, JUMPER = "#c53f36", "#196bab", "#158467"


def pad(name):
    """Resolve a labeled test point to its hole on the lab board."""
    return hole(0, *PADS[name])


def contact(pos):
    """Find the board contact under the pointer, if any."""
    return island_board.contact(pos, 0)


@cache
def _part(ohms, capacitance):
    """Scale a banded resistor or a capacitance-coded sprite for the bench."""
    if capacitance:
        sprite, _ = component_image("capacitor", False, capacitance_nf=round(capacitance * 1e9))
    else:
        sprite = pg.Surface((54, 18), pg.SRCALPHA)
        resistor(sprite, ohms)
    return pg.transform.scale_by(sprite, 2)


def _component(c, a, b, value, capacitor=False, hidden=False):
    """Draw a part and return its flow paths, keeping capacitor plates separate."""
    # Stagger the legs on a shared strip so each part gets its own pair of holes.
    left, right = sorted((PADS[a][0], PADS[b][0]))
    row = 2 if left == PADS["A"][0] else 3
    if PADS[a][1] >= 5:
        row = 9 - row
    start = point(hole(0, left, row))
    end = point(hole(0, right, row))
    x, y = (start[0] + end[0]) // 2, start[1]
    span = 20 if capacitor else 46
    for color, width in (("#435663", 6), ("#c5d4db", 3)):
        pg.draw.line(c.screen, color, start, (x - span, y), width)
        pg.draw.line(c.screen, color, (x + span, y), end, width)
    for pos in (start, end):
        pg.draw.circle(c.screen, DEEP, pos, 6)
        pg.draw.circle(c.screen, "#c5d4db", pos, 4)
    if capacitor:
        image = _part(0, value)
        rect = image.get_rect(center=(x, y - 14))
        text = f"{value * 1e9:g} nF"
    else:
        image = _part(0 if hidden else value, 0)
        rect = image.get_rect(center=(x, y - 1))
        text = f"{value / 1000:g} kΩ" if value >= 1000 else f"{value:g} Ω"
        if hidden:
            text = "?"
    c.screen.blit(image, rect)
    label = font(15, True).render(text, True, GOLD if hidden else WHITE)
    name = label.get_rect(center=(x, y + (36 if capacitor or row > 4 else -35)))
    pg.draw.rect(c.screen, DEEP, name.inflate(16, 5), border_radius=5)
    c.screen.blit(label, name)
    if capacitor:
        # Charge reaches one plate and leaves the other. It never crosses the insulator.
        return ((start, (x - span, y)), ((x + span, y), end))
    # Keep still arrows on a metal lead, clear of the color bands.
    path = (start, *resistor_body(x, y, span), end)
    if c.reduced_motion:
        path = path[:2]
    if PADS[a][0] != left:
        path = path[::-1]
    return (path,)


def _link(c, link, opened):
    """Draw a jumper or dashed gap and orient its path from the first pad to the second."""
    a, b = link
    if a in "+-" or b in "+-":
        rail, other = (a, b) if a in "+-" else (b, a)
        col, row = PADS[other]
        rail_col = col - 2 if rail == "+" else col + 1
        start = point(hole(0, rail_col, PADS[rail][1]))
        end = point(hole(0, col, 0 if row < 5 else 9))
        color = POSITIVE if rail == "+" else RETURN
    else:
        start = point(hole(0, PADS[a][0], 4 if PADS[a][1] < 5 else 5))
        end = point(hole(0, PADS[b][0], 4 if PADS[b][1] < 5 else 5))
        color = JUMPER
    path = arch(start, end)
    if opened:
        for i in range(0, len(path) - 1, 6):
            dash = path[i : i + 4]
            for radius, tint in ((4, DEEP), (2, GOLD)):
                for pos in dash:
                    pg.draw.circle(c.screen, tint, pos, radius)
    else:
        pg.draw.lines(c.screen, "#495660", False, path, 8)
        pg.draw.lines(c.screen, color, False, path, 5)
    for pos in (start, end):
        pg.draw.circle(c.screen, DEEP, pos, 7)
        pg.draw.circle(c.screen, GOLD if opened else color, pos, 5)
    if b in "+-":
        path = path[::-1]  # The jumper was drawn starting at the rail.
    return (path,)


def _supply(c, rig, powered, frequency):
    """Label the rails with the source settings and show whether power is on."""
    for rail, color in (("+", POSITIVE), ("-", RETURN)):
        y = point(pad(rail))[1]
        pg.draw.line(c.screen, color if powered else "#85878a", (18, y), (70, y), 5)
    source = f"{rig.volts:g} V DC"
    if rig.hz:
        source = f"Sine   {frequency:g} Hz   ·   2 V peak   ·   2.5 V offset"
    label = font(15).render(source, True, WHITE)
    pg.draw.rect(c.screen, DEEP, (38, 379, 92 + label.get_width(), 28), border_radius=5)
    pg.draw.circle(c.screen, MINT if powered else "#818b99", (53, 393), 5)
    center(c, "ON" if powered else "OFF", (83, 393), 14, MINT if powered else MUTED, True)
    c.screen.blit(label, label.get_rect(midleft=(116, 393)))


def draw_probe(screen, tip, red, marked):
    """Draw one angled probe and return its lead endpoints for the flow animation."""
    x, y = map(round, tip)
    dx = -1 if red else 1
    dy = 1 if y < 240 or 395 < y < 550 else -1
    body, shine = ("#e03534", "#ff9481") if red else ("#141b2a", "#657086")

    def along(n, offset=0):
        """Offset a point along and across the probe shaft in screen pixels."""
        return x + round(n - 0.6 * offset) * dx, y + round(n * 0.6 + offset) * dy

    # The metal point touches the edge of the pad, leaving its letter readable.
    start = along(9 if marked else 0)
    pg.draw.line(screen, DEEP, start, along(30), 5)
    pg.draw.line(screen, "#d2e3ea", start, along(30), 2)
    shape = [(23, -2), (31, -7), (62, -7), (66, -4), (66, 4), (62, 7), (31, 7), (23, 2)]
    grip = [along(n, offset) for n, offset in shape]
    pg.draw.polygon(screen, body, grip)
    pg.draw.polygon(screen, INK, grip, 2)
    pg.draw.line(screen, shine, along(31, -3), along(60, -3), 3)
    for n in (32, 51, 56, 61):
        r = 10 if n == 32 else 5
        pg.draw.line(screen, INK, along(n, -r), along(n, r), 3)
    if not marked:
        pg.draw.circle(screen, DEEP, (x, y), 7)
        pg.draw.circle(screen, body, (x, y), 6)
        pg.draw.circle(screen, WHITE, (x, y), 2)
    return start, along(66)


def current_edges(links, start, end):
    """Trace all complete paths in the bay's series and parallel fixtures."""
    adjacent = defaultdict(list)
    for a, b in links:
        adjacent[a].append(b)
        adjacent[b].append(a)
    active = set()
    pending = [(start,)]
    while pending:
        path = pending.pop()
        if path[-1] == end:
            active.update(pairwise(path))
            continue
        for other in adjacent[path[-1]]:
            if other not in path:
                pending.append((*path, other))
    return active


def _flow(c, s, reading, paths, probes, t):
    """Animate the active paths and return the legend for this measurement."""
    # Only a current meter closes a gap. A powered voltmeter or scope is a spectator.
    valid = reading is not None and not reading.error and reading.value not in (None, 0)
    test = not s.powered and s.mode == "Ω" and valid
    if not s.powered and not test:
        return
    color, label = YELLOW, "Current  ·  slow motion"
    start, end = "+", "-"
    if test or (s.mode == "mA" and valid):
        names = {strip(pad(name)): name for name in "+-" + s.rig.points}
        red, black = names[strip(s.red)], names[strip(s.black)]
        if test:
            # The isolated ohmmeter supplies its own small current, from red to black.
            color, label = CYAN, "Meter test current  ·  supply off"
            start, end = "red", "black"
            paths[start, red] = (probes[0][::-1],)
            paths[black, end] = (probes[1],)
        else:
            label = "Current through the meter  ·  slow motion"
            paths[red, black] = (probes[0], probes[1][::-1])
    if s.rig.capacitor and s.powered and s.frequency:
        # This AC-only series path alternates. The scope gives the actual time scale.
        if int(t / 2) % 2:
            start, end = end, start
            label = "Capacitor discharging  ·  slow motion"
        else:
            label = "Capacitor charging  ·  slow motion"
    active = current_edges(paths, start, end)
    if not active:
        return None
    resistors = {(a, b) for a, b, _ in s.rig.resistors}
    for (a, b), pieces in paths.items():
        if (a, b) not in active and (b, a) not in active:
            continue
        for path in pieces:
            if (b, a) in active:
                path = path[::-1]
            pulse(
                c.screen,
                path,
                t / 2 % 1,
                color,
                steady=c.reduced_motion,
                radius=6,
                resistors=((1, 2),) if (a, b) in resistors else (),
            )
    return color, label.removesuffix("  ·  slow motion") if c.reduced_motion else label


def connected_pads(s, hover):
    """Only copper strips and closed links join pads. A resistor separates them."""
    node = s.net(hover)
    return [name for name in "+-" + s.rig.points if s.net(name) == node]


def _contact_label(screen, hover, names):
    """Show the hovered hole and any test points connected to it."""
    location = address(hover).split(" / ")[-1]
    group = "  =  ".join(names).replace("-", "−") or "unused"
    image = font(15).render(f"{location}   ·   {group}", True, MINT if names else WHITE)
    rect = image.get_rect(midright=(884, 393))
    pg.draw.rect(screen, DEEP, rect.inflate(20, 8), border_radius=5)
    screen.blit(image, rect)


def draw_bench(c, s, reading, highlight, pointer, t):
    """Render the rig, probes and connected strips, then return the flow legend."""
    rig = s.rig
    screen = c.screen
    screen.blit(plastic(), BOARD)
    hover = contact(pointer) if pointer else None
    pads = {pad(name): name for name in "+-" + rig.points}
    used = {strip(h) for h in pads if h[3] >= 0}
    shared = connected_pads(s, hover) if hover else []
    connected = {strip(pad(name)) for name in shared}
    if hover:
        connected.add(strip(hover))
    for h in CONTACTS:
        if strip(h) in connected:
            pg.draw.circle(screen, "#00856c", point(h), 10, 3)
        elif strip(h) in used:
            pg.draw.circle(screen, "#518094", point(h), 9, 2)
    _supply(c, rig, s.powered, s.frequency)
    if hover:
        _contact_label(screen, hover, shared)
    paths = {}
    for link in rig.links:
        paths[tuple(link)] = _link(c, link, False)
    if rig.gap:
        path = _link(c, rig.gap, not s.linked)
        if s.linked:
            paths[tuple(rig.gap)] = path
    for index, (a, b, value) in enumerate(rig.resistors):
        paths[a, b] = _component(c, a, b, value, hidden=rig.hidden and index == len(rig.resistors) - 1)
    if rig.capacitor:
        path = _component(c, *rig.capacitor, capacitor=True)
        if s.powered and s.frequency:
            paths[rig.capacitor[:2]] = path
    probes = [draw_probe(screen, point(tip), tip == s.red, tip in pads) for tip in (s.red, s.black) if tip]
    if s.moving:
        target = s.red if s.moving == "red" else s.black
        pg.draw.circle(screen, DEEP, point(target), 19, 4)
        pg.draw.circle(screen, MINT, point(target), 18, 2)
    legend = _flow(c, s, reading, paths, probes, t)
    for h, name in pads.items():
        pos = point(h)
        if name == highlight:
            pg.draw.circle(screen, "#975917", pos, 18)
            pg.draw.circle(screen, "#ffcb38", pos, 17)
        elif name in shared:
            pg.draw.circle(screen, "#00856c", pos, 15)
        face = {"+": POSITIVE, "-": RETURN}.get(name, "#a7e2ee")
        pg.draw.circle(screen, DEEP, pos, 12)
        pg.draw.circle(screen, face, pos, 10)
        center(c, "−" if name == "-" else name, pos, 15, WHITE if name in "+-" else INK, True)
    return legend
