"""Meter Bay fixtures. A named test pad is an ordinary breadboard contact."""

from collections import defaultdict
from dataclasses import dataclass
from functools import cache, lru_cache
from itertools import pairwise

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, MUTED, WHITE, font
from battery_quest.common.wiring import TOP_MINUS, TOP_PLUS, hole, strip
from battery_quest.island import island_board
from battery_quest.island.island_art import DEEP, FOAM, GuideClearance, center
from battery_quest.island.island_board import BOARD, CONTACTS, address, arch, plastic, point
from battery_quest.island.island_parts import resistor
from battery_quest.island.island_pulse import CYAN, YELLOW, pulse, resistor_body
from battery_quest.meter_bay.bench_paths import draw_current, draw_resistance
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
READOUT_BAND = pg.Rect(38, 378, 856, 30)  # Supply, live measurement and contact label.
VOLTAGE_CARD = pg.Rect(212, 379, 450, 28)


def pad(name):
    """Resolve a labeled test point to its hole on the lab board."""
    return hole(0, *PADS[name])


def probe_target(rig, pos):
    """Distinguish exposed metal and test points from artwork over unused holes."""
    if not pos or not BOARD.collidepoint(pos):
        return None, ""
    h = island_board.contact(pos, 0)
    if h:
        # A one-pixel rounding difference at a resistor's edge must not turn
        # the same socket center from a bare lead into an insulated case.
        x, y = point(h)
        if abs(pos[0] - x) <= 1 and abs(pos[1] - y) <= 1:
            pos = x, y
    for part in _mounts(rig):
        if part.body.collidepoint(pos) or part.name.inflate(16, 5).collidepoint(pos):
            return None, f"The case is insulated. Touch a metal lead or a test point at {part.a} or {part.b}."
        left, right = point(part.left), point(part.right)
        if abs(pos[1] - left[1]) <= 5 and left[0] <= pos[0] <= right[0]:
            return (part.left if pos[0] < part.body.centerx else part.right), ""
    if h:
        return h, ""
    if island_board.rail_gap(pos, 0):
        return None, "No hole here. Touch a square hole or the label at the right end of the rail."
    return None, "Click a hole, a round test point or a metal lead to place the probe."


@cache
def _part(ohms, capacitance):
    """Scale a banded resistor or a capacitance-coded sprite for the bench."""
    if capacitance:
        sprite, _ = component_image("capacitor", False, capacitance_nf=round(capacitance * 1e9))
    else:
        sprite = pg.Surface((54, 18), pg.SRCALPHA)
        resistor(sprite, ohms)
    return pg.transform.scale_by(sprite, 2)


@dataclass(frozen=True)
class Mount:
    """Use the drawn case, label and lead positions for probe placement too."""
    a: str
    b: str
    left: tuple
    right: tuple
    image: pg.Surface
    rect: pg.Rect
    body: pg.Rect
    label: pg.Surface
    name: pg.Rect
    capacitor: bool


@cache
def _mounts(rig):
    parts = [
        _mount(a, b, value, hidden=rig.hidden and i == len(rig.resistors) - 1)
        for i, (a, b, value) in enumerate(rig.resistors)
    ]
    if rig.capacitor:
        parts.append(_mount(*rig.capacitor, capacitor=True))
    return tuple(parts)


def _mount(a, b, value, capacitor=False, hidden=False):
    """Locate a component and its physical contacts on the prewired bench."""
    # Stagger the legs on a shared strip so each part gets its own pair of holes.
    left, right = sorted((PADS[a][0], PADS[b][0]))
    row = 2 if left == PADS["A"][0] else 3
    if PADS[a][1] >= 5:
        row = 9 - row
    left, right = hole(0, left, row), hole(0, right, row)
    start, end = point(left), point(right)
    x, y = (start[0] + end[0]) // 2, start[1]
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
    label = font(15, True).render(text, True, GOLD if hidden else WHITE)
    # Leave room for a probe on the last row below the lower branch.
    offset = 36 if capacitor else 33 if row > 4 else -35
    name = label.get_rect(center=(x, y + offset))
    body = image.get_bounding_rect().move(rect.topleft)
    if not capacitor:
        # The 38-pixel axial case is drawn at 2× with bare wire on both sides.
        body.width = 76
        body.centerx = x
    return Mount(a, b, left, right, image, rect, body, label, name, capacitor)


def _component(c, part, *, outline=None):
    """Draw a part and return its flow paths, keeping capacitor plates separate."""
    start, end = point(part.left), point(part.right)
    x, y = part.rect.centerx, start[1]
    span = 20 if part.capacitor else 46
    for color, width in (("#435663", 6), ("#c5d4db", 3)):
        pg.draw.line(c.screen, color, start, (x - span, y), width)
        pg.draw.line(c.screen, color, (x + span, y), end, width)
    for pos in (start, end):
        pg.draw.circle(c.screen, DEEP, pos, 6)
        pg.draw.circle(c.screen, "#c5d4db", pos, 4)
    c.screen.blit(part.image, part.rect)
    box = part.name.inflate(16, 5)
    pg.draw.rect(c.screen, DEEP, box, border_radius=5)
    if outline:
        pg.draw.rect(c.screen, outline, box, 2, border_radius=5)
    c.screen.blit(part.label, part.name)
    if part.capacitor:
        # Charge reaches one plate and leaves the other. It never crosses the insulator.
        return ((start, (x - span, y)), ((x + span, y), end))
    # Keep still arrows on a metal lead, clear of the color bands.
    path = (start, *resistor_body(x, y, span), end)
    if c.reduced_motion:
        path = path[:2]
    if PADS[part.a][0] != part.left[2]:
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


def _supply(c, rig, powered, frequency, *, compact=False):
    """Label the rails with the source settings and show whether power is on."""
    for rail, color in (("+", POSITIVE), ("-", RETURN)):
        y = point(pad(rail))[1]
        pg.draw.line(c.screen, color if powered else "#85878a", (18, y), (70, y), 5)
    source = f"{rig.volts:g} V DC"
    if rig.hz:
        source = f"Sine   {frequency:g} Hz   ·   2 V peak   ·   2.5 V offset"
        if compact:
            source = f"{frequency / 1000:g} kHz  ·  2 V peak  ·  2.5 V DC"
    label = font(15).render(source, True, WHITE)
    pg.draw.rect(c.screen, DEEP, (38, 379, 92 + label.get_width(), 28), border_radius=5)
    pg.draw.circle(c.screen, MINT if powered else "#818b99", (53, 393), 5)
    center(c, "ON" if powered else "OFF", (83, 393), 14, MINT if powered else MUTED, True)
    c.screen.blit(label, label.get_rect(midleft=(116, 393)))
    return 130 + label.get_width()


def voltage_terms(s, reading):
    """Teach the sign from the two contacts the player actually chose."""
    if s.task.mode != "V" or s.mode != "V" or not s.powered:
        return
    if reading is None:
        return "Red tip", "Black tip", "DC volts"
    if reading.tip_volts is None:
        return
    red, black = reading.tip_volts
    result = f"{reading.value:.2f} V".replace("-", "−")
    return f"Red {red:.2f}", f"Black {black:.2f}", result


def _probe_icon(c, x, y, red):
    """Match the grips on the board: colored handle, collar and silver tip."""
    body, shine = ("#d53b40", "#ffad92") if red else ("#415772", "#a6bad9")
    c.box((x + 12, y + 3, 8, 3), WHITE)
    c.box((x, y + 1, 13, 8), body)
    c.box((x + 1, y + 1, 9, 2), shine)
    c.box((x + 9, y, 4, 10), shine)
    c.box((x + 3, y + 4, 2, 4), DEEP)


def _voltage_outcome(c, rect, signed):
    """Supply an up, down or level cue even with motion off."""
    c.box(rect, "#274357")
    label, direction = ("Red higher", -1) if signed > 0 else ("Red lower", 1) if signed < 0 else ("Same level", 0)
    x, y = rect.left + 9, rect.centery
    if direction:
        c.box((x - 1, y - 4, 3, 8), FOAM)
        pg.draw.polygon(c.screen, FOAM, ((x - 5, y), (x + 5, y), (x, y + direction * 6)))
    else:
        c.box((x - 5, y - 1, 10, 3), FOAM)
    center(c, label, (rect.centerx + 8, y), 16, WHITE)


def draw_volts(c, terms, reading, supply_edge, progress=1):
    """Show the real tip levels and why their difference has this sign."""
    rect = VOLTAGE_CARD.copy()
    rect.x = x = max(rect.x, supply_edge + 8)
    # The generator legend is longer than the DC supply label. Leave room
    # for it and the hovered socket name when they share this band.
    show_outcome = reading is not None and x <= 255
    if not show_outcome:
        rect.width = 338
    pg.draw.rect(c.screen, DEEP, rect, border_radius=5)
    red, black, result = terms
    for index, (dx, grip, label, ink) in enumerate(((64, 6, red, "#ffaba0"), (194, 127, black, "#c5e4ff"))):
        _probe_icon(c, x + grip, 385, index == 0)
        center(c, label, (x + dx, 390), 16, ink)
        # Five one-volt segments show which tip is higher, even when the result is negative.
        span = round(reading.tip_volts[index] * 16) if reading else 0
        for bar in range(5):
            start = x + dx - 39 + 16 * bar
            c.box((start, 401, 14, 4), "#435c76")
            length = min(14, span - bar * 16)
            if length > 0:
                c.box((start, 401, length, 4), ink)
    center(c, "−", (x + 114, 391), 18, WHITE)
    center(c, "=", (x + 249, 391), 18, WHITE)
    center(c, result, (x + 297, 391), 17, MINT)
    if show_outcome:
        _voltage_outcome(c, pg.Rect(x + 338, 382, 108, 22), round(reading.value, 2))
        if progress < 1 and not c.reduced_motion:
            # Briefly acknowledge a new measurement along the badge border.
            # Both tip levels and the signed difference are immediately visible.
            c.box((x + 406 + round(progress * 24), 404, 14, 3), MINT)


@cache
def _protected(rig):
    """Keep the instrument grips off labels, cases, exposed ends and test points."""
    boxes = [(None, rect) for rect in island_board.RAIL_PADS.values()]
    boxes.append((None, READOUT_BAND))
    for part in _mounts(rig):
        boxes.extend(((None, part.body), (None, part.name.inflate(16, 5))))
        for contact in (part.left, part.right):
            x, y = point(contact)
            boxes.append((contact, pg.Rect(x - 6, y - 6, 13, 13)))
    for name in "+-" + rig.points:
        contact = pad(name)
        x, y = point(contact)
        boxes.append((contact, pg.Rect(x - 13, y - 13, 27, 27)))
    return tuple(boxes)


@lru_cache(maxsize=768)
def grip_pose(rig, tip, dx, other=None):
    """Try the usual outward angle first. A tight corner gets a short straight grip."""
    x, y = point(tip)
    if tip[3] in island_board.RAIL_PADS and tip[2] == island_board.RAIL_COLUMNS[-1]:
        return 1, 0, 7, .47
    dy = 1 if y < 240 or 395 < y < 550 else -1
    nearby = pg.Rect(x - 80, y - 55, 161, 111)
    avoid = [box for owner, box in _protected(rig) if owner != tip and nearby.colliderect(box)]
    if other:
        ox, oy = point(other)
        avoid.append(pg.Rect(ox - 10, oy - 10, 21, 21))
    radius = 4 if any(box.inflate(14, 14).collidepoint(x, y) for box in avoid) else 7
    inside = BOARD.inflate(-20, -20)
    for length in (1, .55):
        for up in (dy, -dy, 0):
            for side in (dx, -dx):
                neck = x + round(22 * length) * side, y + round(13 * length) * up
                end = x + round(66 * length) * side, y + round(40 * length) * up
                if not inside.collidepoint(end):
                    continue
                margin = 22 if length == 1 else 16
                if any(box.inflate(4, 4).clipline((x, y), neck) or box.inflate(margin, margin).clipline(neck, end)
                       for box in avoid):
                    continue
                return side, up, radius, length
    return dx, 0, radius, 0


def probe_poses(s):
    """Fan close handles outwards but keep a distant parked lead stable."""
    red_dx = 1 if s.black and 0 < point(s.red)[0] - point(s.black)[0] < 145 else -1
    if s.red:
        yield s.red, True, grip_pose(s.rig, s.red, red_dx, s.black)
    if s.black:
        yield s.black, False, grip_pose(s.rig, s.black, -red_dx, s.red)


def guide_clearance(s):
    """Keep Triple T clear of the contacts, component markings and both probe handles."""
    areas = [box for _, box in _protected(s.rig)]
    for part in _mounts(s.rig):
        left, y = point(part.left)
        areas.append(pg.Rect(left, y - 4, point(part.right)[0] - left, 9))
    for tip, _, (dx, dy, _, length) in probe_poses(s):
        x, y = point(tip)
        grip = pg.Rect(x, y, dx * round(66 * length), dy * round(40 * length))
        grip.normalize()
        areas.append(grip.inflate(22, 22))
    return GuideClearance(BOARD, areas, 14)


def _probe(screen, tip, red, marked, pose):
    """Draw the parked probe without changing its electrical contact."""
    x, y = point(tip)
    dx, dy, radius, length = pose
    body, shine = ("#e03534", "#ff9481") if red else ("#141b2a", "#657086")

    def tip_dot():
        pg.draw.circle(screen, DEEP, (x, y), radius)
        pg.draw.circle(screen, body, (x, y), radius - 1)
        pg.draw.circle(screen, WHITE, (x, y), radius // 3)

    if not length:
        tip_dot()
        return (x, y), (x, y)

    def along(n, offset=0):
        """Offset a point along and across the probe shaft in screen pixels."""
        n *= length
        if length < 1:
            offset *= .75
        if dy == 0:
            return x + round(n) * dx, y + round(offset)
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
    for n in ((32, 57) if length < 1 else (32, 51, 56, 61)):
        r = 10 if n == 32 else 5
        pg.draw.line(screen, INK, along(n, -r), along(n, r), 2 if length < 1 else 3)
    if not marked:
        tip_dot()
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
            # A route around a copper jumper can be connected yet have no voltage drop.
            # Exclude these branches before following the remaining jumper paths.
            for (a, b, _), share in zip(s.rig.resistors, reading.test_flow, strict=True):
                if not share:
                    paths.pop((a, b))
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
    rates = {}
    if reading and reading.branch_ma:
        # At a fork the lower resistance passes more charge per second.
        # Use one pass per second for each 5 mA on the equal-length resistors.
        rates = {(a, b): abs(value) / 5 for (a, b, _), value
                 in zip(s.rig.resistors, reading.branch_ma, strict=True)}
    for (a, b), pieces in paths.items():
        if (a, b) not in active and (b, a) not in active:
            continue
        for path in pieces:
            if (b, a) in active:
                path = path[::-1]
            pulse(
                c.screen,
                path,
                t * rates.get((a, b), .5) % 1,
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
    image = font(15).render(f"{location}   ·   {group}", True, MINT if names else GOLD)
    rect = image.get_rect(midright=(884, 393))
    pg.draw.rect(screen, DEEP, rect.inflate(20, 8), border_radius=5)
    screen.blit(image, rect)


def draw_bench(c, s, reading, highlight, pointer, t, *, motion=None, keyboard=False):
    """Render the rig, probes and connected strips, then return the flow legend."""
    rig = s.rig
    screen = c.screen
    screen.blit(plastic(), BOARD)
    hover, _ = probe_target(rig, pointer)
    pads = {pad(name): name for name in "+-" + rig.points}
    used = {strip(h) for h in pads if h[3] >= 0}
    shared = connected_pads(s, hover) if hover else []
    connected = {strip(pad(name)) for name in shared}
    selected = strip(hover) if hover else None
    if motion:
        motion.aim(c, s, hover, shared, keyboard)
    for h in CONTACTS:
        group = strip(h)
        if group in connected:
            pg.draw.circle(screen, "#00856c", point(h), 10, 3)
        elif group == selected:
            # An empty strip still joins its own sockets. It reaches no test pad.
            x, y = point(h)
            pg.draw.rect(screen, "#a55a1b", (x - 8, y - 8, 17, 17), 2, border_radius=3)
        elif group in used:
            pg.draw.circle(screen, "#518094", point(h), 9, 2)
        if motion and group == selected:
            motion.glint(c, h)
    paths = {}
    link_path = None
    for link in rig.links:
        paths[tuple(link)] = _link(c, link, False)
    if rig.gap:
        path = _link(c, rig.gap, not s.linked)
        link_path = path[0]
        if s.linked:
            paths[tuple(rig.gap)] = path
    if motion:
        # A landing or rejection near the center channel can extend onto
        # the voltage equation. Paint the numbers and cases above it.
        motion.board(c, s, link_path)
    terms = voltage_terms(s, reading)
    compact = (s.task.mode == s.mode == "V") or (s.mode == "Scope" and s.saved_signal is not None)
    supply_edge = _supply(c, rig, s.powered, s.frequency, compact=compact)
    for row in island_board.RAIL_PADS:
        if row not in (TOP_PLUS, TOP_MINUS):
            label = "FREE"
        elif not s.powered:
            label = "OFF"
        elif row == TOP_MINUS:
            label = "0 V"
        else:
            label = "WAVE" if s.frequency else f"{rig.volts:g} V"
        island_board.draw_rail_pad(c, row, label, hover and hover[3] == row)
    if hover:
        _contact_label(screen, hover, shared)
    if terms:
        progress = 1
        if motion and reading:
            progress = min(motion.progress(key, .28) for key in ("red", "black", "supply", "mode", "link", "frequency"))
        draw_volts(c, terms, reading, supply_edge, progress)
    parts = _mounts(rig)
    outlines = ()
    if s.task.mode == s.mode == "Ω" and not s.powered and reading is not None:
        draw_resistance(c, s, reading, parts, t)
        outlines = tuple(CYAN if share else None for share in reading.test_flow)
    elif s.task.mode == s.mode == "mA":
        measured = draw_current(c, s, reading, parts)
        outlines = tuple(YELLOW if included else None for included in measured)
    for i, part in enumerate(parts):
        path = _component(c, part, outline=outlines[i] if i < len(outlines) else None)
        if not part.capacitor or (s.powered and s.frequency):
            paths[part.a, part.b] = path
    probes = [_probe(screen, tip, red, tip in pads, motion.pose(pose, red) if motion else pose)
              for tip, red, pose in probe_poses(s)]
    if s.moving and not (keyboard and hover == getattr(s, s.moving)):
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
