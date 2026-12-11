"""Rendering and hit testing share one scaled copy of the planner breadboard."""

from functools import cache, lru_cache, partial
from itertools import pairwise

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.common.led_flame import draw_led_flame
from battery_quest.common.wiring import ROWS, TOP_MINUS, TOP_PLUS, WIRE_COLORS, hole, normalized_wire, outline, strip, valid_hole
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, center
from battery_quest.island.island_circuit import RESISTOR_SPAN, SLOTS, bay, is_vertical, module_holes, placement
from battery_quest.island.island_flow import PART_TIME
from battery_quest.island.island_nano import (
    NANO, NANO_FIRST, NANO_LAST, NANO_NAMES, NANO_ROWS, NANO_SLOT, nano_anchor, nano_slot,
)
from battery_quest.island.island_parts import (
    button_offset,
    draw_button_lock,
    draw_chip,
    icon,
    icon_state,
    pixel_part,
)
from battery_quest.island.island_pulse import (
    CLOCK_CAPTURE,
    CLOCK_RISE,
    OUTLINE,
    PURPLE,
    YELLOW,
    along,
    arc_lengths,
    draw_strip_flow,
    pulse,
    resistor_body,
)
from battery_quest.island.island_wire_layout import WireLayout, WireTraffic, corners, segment
from battery_quest.workbench.bench_view import SHELL, molded_board, near_segment, xy

BOARD = pg.Rect(18, 162, 905, 446)
TERMINAL_X = BOARD.left + 16
SUPPLY_LEADS = (
    (hole(0, 0, TOP_PLUS), "+", "#bf4539"),
    (hole(0, 0, TOP_MINUS), "−", "#2872aa"),
)
CONTACTS = tuple(
    hole(0, col, row) for col in range(30) for row in range(-2, 12) if valid_hole(hole(0, col, row))
)


def point(h):
    """Convert a hole to canvas coordinates with consistent rounding across columns."""
    x, y = xy(h)
    # All column centers land on half pixels at 1.25×. Round them in the same
    # direction so adjacent holes are always 25 pixels apart, never 24 or 26.
    return BOARD.x + int((x - SHELL.x) * 1.25 + 0.5), BOARD.y + round((y - SHELL.y) * 1.25)


@cache
def plastic():
    """Scale the molded breadboard surface to the game's board rectangle."""
    return pg.transform.smoothscale(molded_board(), BOARD.size)


@cache
def dots():
    """Pair each visible socket center with its column and row for hit testing."""
    return [(point(h), h[2], h[3]) for h in CONTACTS]


def contact(pos, page):
    """Find the socket under the pointer on the displayed board."""
    if not BOARD.collidepoint(pos):
        return None
    # The round supply terminals are shortcuts to real holes. Other boards
    # have printed polarity labels, but no supply leads of their own.
    if page == 0:
        for h, _, _ in SUPPLY_LEADS:
            x, y = point(h)
            if pos[0] <= x and abs(pos[1] - y) <= 10:
                return h
    for (x, y), col, row in dots():
        if (x - pos[0]) ** 2 + (y - pos[1]) ** 2 <= 12**2:
            return hole(page, col, row)
    return None


def block(slot):
    """Center a horizontal part beside its pins or a vertical resistor between them."""
    if nano_slot(slot):
        page, column, row = nano_anchor(slot)
        x, y = point(hole(page, column, row))
        left, top, right, bottom = outline(NANO)
        return pg.Rect(
            x + round(left * 25), y + round(top * 25),
            round((right - left) * 25), round((bottom - top) * 25),
        )
    page, col, row = bay(slot)[:3]
    x, y = point(hole(page, col, row))
    if is_vertical(slot):
        bottom = point(hole(page, col, row + RESISTOR_SPAN))[1]
        rect = pg.Rect(0, 0, 25, 76)
        rect.center = x, (y + bottom) // 2
        return rect
    return pg.Rect(x - 59, y + (25 if row < 5 else -25) - 12, 118, 25)


def slots(page):
    """Offer the original spaced-out positions as optional automatic placements."""
    return range(page * SLOTS, (page + 1) * SLOTS)


def on_page(slot, page):
    """Identify a part on this board, whether hand-placed or automatically arranged."""
    return slot is not None and bay(slot)[0] == page


@cache
def column_range(module):
    """Find the outermost centers that keep even asymmetric pin rows on the board."""
    # The supply pad uses an extra hole without changing the placement anchor.
    columns = [h[2] for h in module_holes(module, (0, 0, 3), include_power=False)]
    return -min(columns), 29 - max(columns)


def positions(module, page, *, vertical=False):
    """Visit every legal pin anchor for the chosen orientation."""
    if module.is_controller:
        for row in NANO_ROWS:
            for column in range(NANO_FIRST, NANO_LAST + 1):
                yield page, column, row, NANO_SLOT
        return
    if vertical and module.ohms:
        for row in range(10 - RESISTOR_SPAN):
            for column in range(30):
                yield placement(page, column, row, True)
        return
    first, last = column_range(module)
    rows = (3,) if len(module.pins) == 8 else (3, 6, 0, 9, 1, 8, 2, 7, 4, 5)
    for row in rows:
        for column in range(first, last + 1):
            yield placement(page, column, row)


def slot_at(pos, page, module, *, vertical=False):
    """Snap the body under the cursor and keep all pins in the terminal strips."""
    x, y = pos
    left, top = point(hole(page, 0, 0))
    right, bottom = point(hole(page, 29, 9))
    if not (left - 13 <= x <= right + 13 and top - 13 <= y <= bottom + 13):
        return None
    if module.is_controller:
        column = min(NANO_LAST, max(NANO_FIRST, round((x - left) / 25)))
        return min(
            ((page, column, row, NANO_SLOT) for row in NANO_ROWS),
            key=lambda anchor: abs(block(anchor).centery - y),
        )
    if vertical and module.ohms:
        column = min(29, max(0, round((x - left) / 25)))
        anchors = (placement(page, column, row, True) for row in range(10 - RESISTOR_SPAN))
        return min(anchors, key=lambda anchor: abs(block(anchor).centery - y))
    first, last = column_range(module)
    # Even rows of chip pins have their center between two columns. Keep the
    # same anchor when the player picks up the chip by the middle of its case.
    offset = int((29 - last - first) * 25 / 2)
    column = min(last, max(first, round((x - left - offset) / 25)))
    # Only dual-row packages must span the trench. Each bank otherwise has
    # five possible pin rows, with space in the trench for the innermost bodies.
    if len(module.pins) == 8:
        row = 3
    elif y < (top + bottom) / 2:
        row = min(4, max(0, round((y - top) / 25) - 1))
    else:
        row = max(5, min(9, 10 - round((bottom - y) / 25)))
    return placement(page, column, row)


def in_bounds(module, slot, pages):
    """Validate the anchor and pin span before drawing or restoring a placement."""
    if module.is_controller:
        if not nano_slot(slot) or not all(type(v) is int for v in slot):
            return False
        page, column, row, _ = slot
        return 0 <= page < pages and NANO_FIRST <= column <= NANO_LAST and row in NANO_ROWS
    if type(slot) is not int and not (
        isinstance(slot, (list, tuple))
        and (len(slot) == 3 or is_vertical(slot))
        and all(type(v) is int for v in slot)
    ):
        return False
    page, col, row = bay(slot)[:3]
    if is_vertical(slot):
        return bool(module.ohms and 0 <= page < pages and 0 <= col < 30 and 0 <= row < 10 - RESISTOR_SPAN)
    first, last = column_range(module)
    row_ok = row == 3 if len(module.pins) == 8 else 0 <= row < 10
    return 0 <= page < pages and first <= col <= last and row_ok


def chip_body(contacts):
    """Fit the case to its pin span, leaving the labeled ends free to wire."""
    xs, ys = zip(*contacts)
    lead = 19  # Room for the 12 px contact label and a visible metal leg.
    margin = 16 if len(contacts) == 2 else 9
    left, right = min(xs) - margin, max(xs) + margin
    top, bottom = min(ys), max(ys)
    if top == bottom:
        # Single-row trainers sit on the trench side of their pins.
        height = 28
        top += lead if top < BOARD.centery else -(lead + height - 1)
    else:
        # A DIP has a row on each bank and sits over the trench.
        height = bottom - top + 1 - 2 * lead
        top += lead
    return pg.Rect(left, top, right - left + 1, height)


def part_body(module, slot):
    """Measure the actual case or artwork, excluding the sprite's transparent margins."""
    if module.is_controller and nano_slot(slot):
        return block(slot)
    if is_vertical(slot):
        return block(slot)
    if module.is_chip:
        rect = chip_body([point(h) for h in module_holes(module, slot, include_power=False)])
        # The NOT return pin sits beside its original signal span.
        return rect.inflate(24, 0) if module.ground and len(module.pins) == 2 else rect
    anchor = block(slot)
    sprite = pixel_part(module, scale=2).get_bounding_rect()
    # Include the horizontal leads joining the body to the sockets.
    first, last = column_range(module)
    width = max(sprite.width, 25 * (first + 29 - last) + 5)
    rect = pg.Rect(0, anchor.top, width, max(25, sprite.height))
    rect.centerx = anchor.centerx
    if bay(slot)[2] >= 5:
        rect.bottom = anchor.bottom
    return rect


def body(g, i):
    """Use the same body for picking, drawing and collision checks."""
    # Camera framing can enlarge its copy without mutating the cached footprint.
    return footprint(g.level.modules[i], bay(g.slots[i]))[0].copy()


@lru_cache(maxsize=2048)
def footprint(module, anchor):
    """Reserve the case and each labeled contact, leaving all other holes accessible."""
    pads = []
    for h in module_holes(module, anchor):
        x, y = point(h)
        pads.append(pg.Rect(x - 12, y - 12, 25, 25))
    return (part_body(module, anchor), *pads)


def obstruction(module, slot, parts, positions, ignore=None):
    """Return the first overlapping part, ignoring a moving part's old location."""
    anchor = bay(slot)
    proposed = footprint(module, anchor)
    for i, other in enumerate(positions):
        if i == ignore or not on_page(other, anchor[0]):
            continue
        occupied = footprint(parts[i], bay(other))
        if any(rect.collidelist(occupied) >= 0 for rect in proposed):
            return i


def part_at(g, pos):
    """Identify the placed component under the pointer on this page."""
    for i, slot in enumerate(g.slots):
        if not on_page(slot, g.page):
            continue
        rect = body(g, i)
        if not rect.collidepoint(pos):
            continue
        m = g.level.modules[i]
        if nano_slot(slot) and any(
            pg.Vector2(pos).distance_squared_to(point(h)) <= 12**2 for h in module_holes(m, slot)
        ):
            continue
        if m.is_chip or block(slot).collidepoint(pos):
            return i
        # Keep jumpers clickable in the transparent space beside the sprite.
        image = icon(g, m, 2)
        art = image.get_rect(center=rect.center)
        if art.collidepoint(pos) and image.get_at((pos[0] - art.x, pos[1] - art.y)).a:
            return i
    return None


def button_faces(g, i):
    """Map each physical button to its signal, including multi-button modules."""
    m = g.level.modules[i]
    if m.label.startswith("Button"):
        x, y = body(g, i).center
        for j, pin in enumerate(m.pins):
            yield pin, pg.Rect(x + 2 * button_offset(j, len(m.pins)) - 16, y - 16, 32, 32)


def button_at(g, pos):
    """Find a pressable input face unless a wiring or move tool owns the click."""
    if g.start or g.moving is not None or g.moving_tip is not None:
        return None
    i = part_at(g, pos)
    if i is not None:
        return next((pin for pin, face in button_faces(g, i) if face.collidepoint(pos)), None)


def draw_button_locks(g, i):
    """Mark held inputs so the player can tell which buttons remain pressed."""
    for pin, face in button_faces(g, i):
        if g.bits[pin]:
            draw_button_lock(g.c.screen, face)


def address(h):
    """Format a board and socket as a numbered terminal or a named supply rail."""
    _, page, col, row = h
    rail = {-2: "Top +", -1: "Top −", 10: "Bottom +", 11: "Bottom −"}
    name = rail[row] if row in rail else f"{ROWS[row]}{col + 1}"
    return f"B{page + 1} / {name}"


@lru_cache(maxsize=512)
def arch(a, b, *, mirrored=False):
    """Vary the loop height with span so branches stay visible."""
    x, y = a
    dx, dy = b[0] - x, b[1] - y
    rise = min(85, 16 + abs(dx) * 0.14)
    bend_x, bend_y = 0, 0
    if abs(dx) < abs(dy) * 0.4:
        bend_x = 22 if x < 470 else -22
    else:
        bend_y = rise if y + b[1] > 770 else -rise
    if mirrored:
        bend_x, bend_y = -bend_x, -bend_y
    pts = []
    for i in range(25):
        t = i / 24
        f = 4 * t * (1 - t)
        px = x + t * dx + f * bend_x
        py = y + t * dy + f * bend_y
        pts.append((round(px), round(max(173, min(598, py)))))
    return tuple(pts)


def wire_layout(modules, placements, page):
    """Select this board's footprint cache using the current installed parts."""
    return _wire_layout(tuple(
        (module, bay(slot))
        for module, slot in zip(modules, placements, strict=True)
        if on_page(slot, page)
    ))


@lru_cache(maxsize=96)
def _wire_layout(parts):
    """Reuse the part boundaries until a component is moved, rotated or removed."""
    rectangles = [rect for module, slot in parts for rect in footprint(module, slot)]
    header_pins = tuple(
        (point(h), -1 if h[3] < 5 else 1)
        for module, slot in parts if nano_slot(slot)
        for h in module_holes(module, slot)
    )
    return WireLayout(BOARD, rectangles, header_pins, tuple(p for p, _, _ in dots()))


def wire_stub(start, layout, traffic):
    """Find an exposed spot for the badge of a jumper to another board."""
    x, y = start
    direction = 1 if BOARD.centery < y < BOARD.bottom - 39 or y < BOARD.top + 39 else -1
    default = (start, (x + 13, y), (x + 13, y + direction * 28))
    candidates = (default,)
    candidates += tuple(
        (start, (x + dx * length, y + dy * length))
        for length in (28, 42, 56)
        for dx, dy in ((0, direction), (1, 0), (-1, 0), (0, -direction))
    )
    candidates += tuple(
        (start, (x + dx, y), (x + dx, y + dy))
        for dx in (-13, 25, -25, 37, -37)
        for dy in (direction * 28, -direction * 28)
    )
    best, score = None, float("inf")
    for path in candidates:
        pos = path[-1]
        if (
            not layout.badge_fits(pos)
            or any(layout.covered(turn) for turn in path[1:-1])
            or not all(layout.straight_clear(a, b) for a, b in pairwise(path))
        ):
            continue
        cost = sum(traffic.cost(a, b) for a, b in pairwise(path))
        cost += 500 * sum(box.inflate(24, 24).collidepoint(pos) for box in traffic.badges)
        # Candidate order favors a short exit on the nearest side.
        if cost < score:
            best, score = path, cost
        if not cost:
            break
    return best or default


@lru_cache(maxsize=4096)
def wire_path(wire, page, layout=None):
    """Route a single jumper on an otherwise unwired board."""
    return _wire_path(wire, page, layout or _wire_layout(()), WireTraffic())


def _wire_path(wire, page, layout, traffic):
    """Leave both sockets in place while finding clear corners between them."""
    a, b = wire
    exits = layout.header_exits
    if a[1] != b[1]:
        here = point(a if a[1] == page else b)
        exposed = exits.get(here, here)
        stub = wire_stub(exposed, layout, traffic)
        return (here, *stub) if exposed != here else stub
    start, end = point(a), point(b)
    exposed_start, exposed_end = exits.get(start, start), exits.get(end, end)
    path = layout.route(exposed_start, exposed_end, traffic)
    before = (start,) if start != exposed_start else ()
    after = (end,) if end != exposed_end else ()
    return before + path + after


def badge_at(game, wire, pos, path=None):
    """Check the same on-screen badge location used to draw the off-page link."""
    if wire[0][1] == wire[1][1]:
        return False
    if path is None:
        path = wire_paths(game.level.modules, game.slots, game.page, game.wires)[wire]
    return pg.Vector2(pos).distance_squared_to(path[-1]) <= 9**2


def wire_paths(modules, placements, page, wires):
    """Reuse the geometry until the wire endpoints or occupied parts change."""
    layout = wire_layout(modules, placements, page)
    visible = tuple(wire for wire in wires if page in (wire[0][1], wire[1][1]))
    return dict(_wire_paths(layout, page, visible))


@lru_cache(maxsize=128)
def _wire_paths(layout, page, wires):
    """Keep earlier routes stable as additional wires move around them."""
    routes = []
    for wire in wires:
        path = next_wire_path(wire, page, layout, tuple(routes))
        routes.append((wire, path))
    return tuple(routes)


@lru_cache(maxsize=512)
def next_wire_path(wire, page, layout, earlier):
    """Reuse the previewed route when its second endpoint is placed."""
    traffic = WireTraffic()
    for previous, path in earlier:
        traffic.add(path, badge=previous[0][1] != previous[1][1])
    return _wire_path(wire, page, layout, traffic)


def paths(game, hovered=None):
    """Keep drawing and picking in the same order, including shared badges."""
    visible = wire_paths(game.level.modules, game.slots, game.page, game.wires)
    for wire in (hovered, game.selected, game.wire_marker):
        if wire in visible:
            visible[wire] = visible.pop(wire)
    return visible


def wire_at(game, pos):
    """Pick a visible jumper near the pointer, favoring the uppermost path."""
    visible = paths(game)
    for w in reversed(visible):
        path = visible[w]
        if badge_at(game, w, pos, path) or any(near_segment(pos, a, b) for a, b in pairwise(path)):
            return w
    return None


def target_at(g, pos):
    """Pick the visible contact or jumper using the same rules for hover and left-click."""
    if not BOARD.collidepoint(pos) or g.mode != "play" or g.moving is not None:
        return None, None
    h = contact(pos, g.page)
    wire = wire_at(g, pos) if g.tips is None else None
    if wire and pg.key.get_mods() & pg.KMOD_SHIFT and not button_at(g, pos):
        return None, wire
    if part_at(g, pos) is not None:
        return None, None
    # Keep the center of a crossed hole available for starting a new wire.
    # A loose end or probe can use its entire hit area.
    if (
        wire
        and not g.start
        and h not in g.pins.values()
        and h not in wire
        and (not h or pg.Vector2(pos).distance_squared_to(point(h)) > 3**2)
    ):
        return None, wire
    return h, None


def wire_color(game, wire):
    """Resolve the player's chosen color or infer one from the connected pins."""
    color = game.wires[wire]
    if color in WIRE_COLORS:
        return WIRE_COLORS[color]
    net = game.circuit.net(wire[0])
    for p, name in (("+", "Red"), ("-", "Blue")):
        if game.circuit.nodes.get(p) == net:
            return WIRE_COLORS[name]
    signals = [p for p in game.level.drivers if game.circuit.nodes.get(p) == net]
    if signals:
        index = game.level.drivers.index(signals[0]) - 2
        return WIRE_COLORS[("Green", "Violet", "Orange", "Pink", "Black", "Blue", "Red")[index % 7]]
    return WIRE_COLORS["Green"]


def draw_placement(g, pending):
    """Preview the exact body and pin holes without changing the circuit underneath."""
    slot = g.drop_at(g.pointer)
    if slot is None:
        return False
    part = pending or g.level.modules[g.moving]
    rect = part_body(part, slot)
    contacts = [point(h) for h in module_holes(part, slot)]
    swap = pending and part_at(g, g.pointer) in g.swap_targets()
    fits = swap or g.available(g.moving, slot)
    ink = GOLD if swap else "#00a47c" if fits else "#d44236"
    screen = g.c.screen
    if fits:
        if part.is_chip:
            draw_chip(screen, part, contacts, rect, False)
        else:
            for x, y in contacts:
                pg.draw.lines(screen, "#52646b", False, [(x, y), (x, rect.centery), rect.center], 4)
            vertical = is_vertical(slot)
            image = pixel_part(part, scale=2, vertical=vertical) if pending else icon(g, part, 2, vertical=vertical)
            screen.blit(image, image.get_rect(center=rect.center))
    pg.draw.rect(screen, ink, rect.inflate(4, 4), 2, border_radius=5)
    for pin, pt in zip(part.terminals, contacts, strict=True):
        if fits:
            pg.draw.circle(screen, DEEP, pt, 12)
            pg.draw.circle(screen, GOLD if swap else MINT, pt, 10)
            label = NANO_NAMES[pin] if part.is_controller else pin
            center(g.c, label, pt, 14 if len(label) < 3 else 11, INK)
        else:
            pg.draw.circle(screen, ink, pt, 12, 3)
            x, y = pt
            for sign in (-1, 1):
                pg.draw.line(screen, ink, (x - 6, y - 6 * sign), (x + 6, y + 6 * sign), 3)
    return True


def draw_board(g, targets, hover_target=(None, None), *, inventory_hover=True, pending=None):
    """Draw the board and tell the caller whether the placement preview is visible."""
    c = g.c
    screen = c.screen
    screen.blit(plastic(), BOARD)
    page = g.page
    hover, hovered_wire = hover_target
    if page == 0:
        for h, name, col in SUPPLY_LEADS:
            x, y = point(h)
            terminal = (TERMINAL_X, y)
            pg.draw.line(screen, col, (BOARD.left, y), (x - 6, y), 5)
            if h == hover or h == g.start:
                pg.draw.circle(screen, "#159a84", terminal, 12)
            pg.draw.circle(screen, col, terminal, 10)
            center(c, name, terminal, 15)
    # Never point to a hole that a part covers, regardless of the chosen row.
    traced = {g.circuit.net(h) for h in (hover, g.start) if h}
    if hovered_wire:
        traced.add(g.circuit.net(hovered_wire[0]))
    if traced or targets:
        covered = [body(g, i) for i, slot in enumerate(g.slots) if on_page(slot, page)]
        for pt, col, row in dots():
            if any(rect.collidepoint(pt) for rect in covered):
                continue
            h = hole(page, col, row)
            if g.circuit.net(h) in traced:
                pg.draw.circle(screen, "#159a84", pt, 9, 3)
            if strip(h) in targets:
                pg.draw.circle(screen, "#e39315", pt, 10, 3)
    if g.mode == "flow":
        draw_strip_flow(g, point)
    draw_wires(g, hovered_wire, traced)
    if g.start and g.start[1] == page and BOARD.collidepoint(g.pointer) and hover != g.start:
        start = point(g.start)
        preview = corners((start, (start[0], g.pointer[1]), g.pointer))
        if hover:
            wire = normalized_wire(g.start, hover)
            preview = wire_paths(g.level.modules, g.slots, page, dict.fromkeys((*g.wires, wire)))[wire]
        if len(preview) > 1:
            pg.draw.lines(screen, WIRE_COLORS.get(g.ink, INK), False, preview, 3)
    if hover and hover not in g.pins.values():
        pg.draw.circle(screen, "#159a84", point(hover), 9, 3)
    hovered_part = part_at(g, g.pointer) if g.mode == "play" else None
    hovered_card = card_at(g, g.pointer) if inventory_hover and g.mode == "play" else None
    hovered_copies = card_members(g, hovered_card) if hovered_card is not None else ()
    supply = {p: rail for m in g.circuit.parts for p, rail in m.supply}
    flow_rows = {}
    for i, slot in enumerate(g.slots):
        if not on_page(slot, page):
            continue
        m = g.level.modules[i]
        rect = body(g, i)
        x, y = rect.center
        vertical = is_vertical(slot)
        if g.mode == "flow":
            flow_rows.update(dict.fromkeys(m.terminals, (x, y, bool(m.ohms), vertical)))
        if g.mode == "play" and (i in (g.moving, hovered_part) or i in hovered_copies):
            pg.draw.rect(screen, "#e99413", rect.inflate(1, 7), 2, border_radius=5)
        contacts = [point(g.pins[p]) for p in m.terminals]
        if m.is_chip:
            draw_chip(screen, m, contacts, rect, bool(icon_state(g, m)[0]))
            if (
                m.label == "D flip-flop"
                and g.mode == "play"
                and not c.reduced_motion
                and g.tick_at is not None
                and 0 <= g.time - g.tick_at < CLOCK_CAPTURE
            ):
                # Every register samples the same edge, including bits that held.
                pg.draw.rect(screen, CLOCK_RISE, rect.inflate(4, 4), 3, border_radius=5)
                if g.bits[m.pins[-1]]:
                    progress = (g.time - g.tick_at) / CLOCK_CAPTURE
                    pulse(
                        screen,
                        [(contacts[0][0], rect.bottom), (contacts[1][0], rect.bottom)],
                        progress,
                        YELLOW,
                        radius=5,
                    )
            continue
        ends = [rect.center] * len(contacts)
        if m.power:
            faces = [face.center for _, face in button_faces(g, i)]
            edge = rect.left if contacts[-1][0] < x else rect.right - 1
            ends = [*faces, (edge, y)]
        for pt, end in zip(contacts, ends, strict=True):
            link = [pt, (pt[0], y), end]
            pg.draw.lines(screen, "#536771", False, link, 5)
            pg.draw.lines(screen, "#c4d3d8", False, link, 2)
        if m.led and g.is_lit(m.pins[0]):
            draw_led_flame(screen, (x, y - 4), m.profile.art, None if c.reduced_motion else g.now)
        image = icon(g, m, 2, vertical=vertical)
        screen.blit(image, image.get_rect(center=(x, y)))
        draw_button_locks(g, i)
    if g.mode == "flow":
        draw_part_flow(g, flow_rows)
    # The Nano header uses the board names alongside the lesson signal names.
    controller_pins = {
        pin for module in g.level.modules if module.is_controller for pin in module.pins
    }
    # Keep all pin names above the wires, even on the most densely wired levels.
    for pin, h in g.pins.items():
        if h[1] != page or pin in ("+", "-"):
            continue
        pt = point(h)
        source = pin in g.level.drivers
        col = "#ffbe56" if source else "#9fdef7"
        if pin in supply:
            col = "#f4a399" if supply[pin] == "+" else "#8cc1ed"
        if pin.startswith("K"):
            col = "#c0cdda"
        if strip(h) in targets or h == g.start or hover == h:
            col = "#ffe44f"
        if g.circuit.net(h) in traced:
            pg.draw.circle(screen, "#159a84", pt, 15)
        pg.draw.circle(screen, DEEP, pt, 12)
        pg.draw.circle(screen, col, pt, 11)
        label = NANO_NAMES[pin] if pin in controller_pins else pin
        center(c, label, pt, 14 if len(label) < 3 else 11, INK)
        if pin in controller_pins:
            inward = 1 if h[3] < 5 else -1
            center(c, pin, (pt[0], pt[1] + inward * 22), 13, WHITE)
    if g.start and g.start[1] == page:
        pg.draw.circle(screen, "#e79012", point(g.start), 15, 3)
    for tip, color, direction, sign in zip(g.tips or (), ("#c33731", "#202536"), (-1, 1), ("+", "−")):
        if tip[1] != page:
            continue
        x, y = point(tip)
        dy = -1 if y > BOARD.centery else 1
        base = (x + direction * 32, y + dy * 34)
        pg.draw.circle(screen, color, (x, y), 14, 3)
        pg.draw.line(screen, color, (x + 9 * direction, y + 9 * dy), base, 6)
        if g.moving_tip == (0 if direction == -1 else 1):
            pg.draw.circle(screen, DEEP, base, 17)
            pg.draw.circle(screen, MINT, base, 15)
        pg.draw.circle(screen, color, base, 12)
        center(c, sign, base, 16, WHITE)
    return draw_placement(g, pending) if g.moving is not None else False


def draw_current(screen, path, progress, color, charge):
    """Paint the moving charge along the energized portion of a wire."""
    if progress <= 0:
        return
    lengths = arc_lengths(path)
    i, head = along(path, lengths, lengths[-1] * min(1, progress))
    lit = path[:i] + (head,)
    for width, ink in ((11, OUTLINE[charge]), (9, charge), (5, color)):
        pg.draw.lines(screen, ink, False, lit, width)
    if progress < 1:
        pulse(screen, path, progress, charge, radius=10)


def draw_part_flow(g, flow_rows):
    """Connect a jumper's arrival to the next departure through the actual part."""
    # Keep the shimmer visible for half a second even on fast, many-stage circuits.
    cooldown = 0.5 * g.flow.stages / (g.flow_duration * PART_TIME)
    for (entry, exit_pin), stage in g.flow.parts.items():
        if g.pins[entry][1] != g.page:
            continue
        phase = (g.flow_phase - stage + PART_TIME) / PART_TIME
        x, row, resistor, vertical = flow_rows[entry]
        heats = resistor and (entry, exit_pin) not in g.flow.signal_parts
        if not g.c.reduced_motion and not 0 <= phase <= 1 + (cooldown if heats else 0):
            continue
        a, b = point(g.pins[entry]), point(g.pins[exit_pin])
        if vertical:
            edges = resistor_body(x, row, vertical=True)
            path = [a, *(edges if a[1] < b[1] else edges[::-1]), b]
            heat_span = (1, 2)
        else:
            path = [a, (a[0], row), (b[0], row), b]
            if resistor:
                edges = resistor_body(x, row)
                path[2:2] = edges if a[0] < b[0] else edges[::-1]
            heat_span = (2, 3)
        color = YELLOW
        if exit_pin == "6" or (g.flow.output and g.circuit.sources.get(g.circuit.nodes[entry]) == "6"):
            color = PURPLE
        # Keep still arrows clear of the chip lettering and resistor bands.
        if g.c.reduced_motion:
            path = path[:2]
        pulse(
            g.c.screen,
            path,
            phase,
            color,
            steady=g.c.reduced_motion,
            radius=6,
            resistors=(heat_span,) if heats else (),
            cooldown=cooldown,
        )


def draw_wires(g, hovered, traced):
    """Render jumpers, highlights, destination markers and active current pulses."""
    c = g.c
    screen = c.screen
    page = g.page
    flow = g.flow if g.mode == "flow" else None
    marked = g.wire_marker

    def flow_stage(item):
        """Sort energized wires above dormant ones as the demonstration advances."""
        wire = item[0]
        if wire in flow.wires:
            stage = flow.wires[wire][1]
            return stage + 1 if g.flow_phase >= stage else 0
        return 0

    visible = tuple(paths(g, hovered).items())
    if flow:
        visible = tuple(sorted(visible, key=flow_stage))
    for (w, path), bridges in zip(visible, wire_crossings(tuple(path for _, path in visible)), strict=True):
        col = wire_color(g, w)
        active = w in (g.selected, hovered)
        connected = g.circuit.net(w[0]) in traced
        border = GOLD if active else MINT if connected else "#6e797b"
        # Leave a visible gap in the lower jumper, even when colors match.
        for axis, x, y in bridges:
            dx, dy = (0, 8) if axis else (8, 0)
            pg.draw.line(screen, "#e9e6dc", (x - dx, y - dy), (x + dx, y + dy), 15)
        if w == marked:
            # Keep the original wire color visible inside the dotted outline.
            for width, ink in ((13, "#77232a"), (9, "#ffec99"), (5, col)):
                pg.draw.lines(screen, ink, False, path, width)
            lengths = arc_lengths(tuple(path))
            for offset in range(10, int(lengths[-1]), 16):
                _, p = along(path, lengths, offset)
                pg.draw.circle(screen, "#77232a", p, 5)
                pg.draw.circle(screen, "#fff4be", p, 2)
        else:
            pg.draw.lines(screen, border, False, path, 11 if active else 9 if connected else 7)
            pg.draw.lines(screen, col, False, path, 5)
        if flow and w in flow.wires:
            source, stage = flow.wires[w]
            progress = flow.wire_progress(g.flow_phase, stage)
            # The local stub always runs from its hole toward the other board's badge.
            outward = source == w[0]
            if w[0][1] != w[1][1]:
                outward = source[1] == page
                progress = progress * 2 - int(not outward)
            trail = tuple(path if outward else reversed(path))
            charge = PURPLE if w in flow.output else YELLOW
            draw_current(screen, trail, progress, col, charge)
        if w[0][1] != w[1][1]:
            other = next(e for e in w if e[1] != page)
            if active:
                pg.draw.circle(screen, GOLD, path[-1], 14)
            pg.draw.circle(screen, INK, path[-1], 12)
            center(c, str(other[1] + 1), path[-1], 14)
        for h in w:
            if h[1] == page:
                pg.draw.circle(screen, DEEP, point(h), 6)
                pg.draw.circle(screen, col, point(h), 4)


@lru_cache(maxsize=128)
def wire_crossings(routes):
    """Find where a later stroke crosses a lower one away from shared tips."""
    spans = ([], [])
    crossings = []
    for route in routes:
        bridges = set()
        edges = [segment(a, b) for a, b in pairwise(route)]
        for axis, track, low, high in edges:
            for across, start, end in spans[1 - axis]:
                if low < across < high and start < track < end:
                    bridges.add((axis, track, across) if axis else (axis, across, track))
        for axis, track, low, high in edges:
            spans[axis].append((track, low, high))
        crossings.append(tuple(sorted(bridges)))
    return tuple(crossings)


INVENTORY_PAGE = 12


@lru_cache(maxsize=64)
def group_inventory(modules, stock_count):
    """Group identical stock by part and footprint, ignoring the names of its pins."""
    groups = {}
    for i, part in enumerate(modules):
        if i >= stock_count:
            # Each chip added from the open library has its own labeled card.
            key = i
        else:
            key = (
                part.label, part.product, part.op, part.fixture,
                len(part.pins), bool(part.power), bool(part.ground),
            )
        groups.setdefault(key, []).append(i)
    return tuple(tuple(copies) for copies in groups.values())


def inventory_groups(g):
    """List campaign cards in the order of their first component."""
    modules = g.level.modules
    return group_inventory(modules, len(modules) - len(g.extra_gates))


def card_index(g, i):
    """Find the shared card position for a specific part, including newer copies."""
    return next(j for j, copies in enumerate(inventory_groups(g)) if i in copies)


def card_members(g, i):
    """Get the individual component indices represented by this part's card."""
    return inventory_groups(g)[card_index(g, i)]


def visible_cards(g):
    """Use the first part of each visible card as its stable hit target."""
    groups = inventory_groups(g)
    if g.level.open_gates:
        start = INVENTORY_PAGE * g.inventory_page
        groups = groups[start : start + INVENTORY_PAGE]
    return tuple(copies[0] for copies in groups)


def card(g, i):
    """Size and position a card shared by every copy it represents."""
    position = card_index(g, i)
    if g.level.open_gates:
        position %= INVENTORY_PAGE
        return pg.Rect(952 + 151 * (position % 2), 88 + 44 * (position // 2), 146, 42)
    if len(inventory_groups(g)) <= 4:
        return pg.Rect(954, 93 + position * 66, 294, 59)
    return pg.Rect(952 + 151 * (position % 2), 88 + 50 * (position // 2), 146, 46)


def card_at(g, pos):
    """Identify an inventory item at the given screen position."""
    return next((i for i in visible_cards(g) if card(g, i).collidepoint(pos)), None)


def icon_position(g, i):
    """Find the center of the part illustration within its inventory card."""
    rect = card(g, i)
    return rect.x + (29 if rect.width < 200 else 57), rect.centery


def inventory(g):
    """Draw the parts library and distinguish placed items from available ones."""
    c = g.c
    c.box((940, 16, 322, 384), SEA, EDGE)
    c.text("Parts library", 956, 32, 15, MINT, True)
    if g.installing and g.dock:
        c.button((1120, 26, 126, 34), "Skip setup", g.dock.skip_setup)
    elif g.installing:
        c.button((1120, 26, 126, 34), "Place all", g.place_all, MINT, INK)
    elif all(slot is not None for slot in g.slots):
        c.text("All placed", 1156, 34, 15, MINT)
    c.text("Drag a part or click it, then the board.", 955, 64, 15, FOAM)
    groups = inventory_groups(g)
    small = g.level.open_gates or len(groups) > 4
    for i in visible_cards(g):
        m = g.level.modules[i]
        rect = card(g, i)
        copies = card_members(g, i)
        remaining = sum(g.slots[j] is None for j in copies)
        active = g.moving in copies or rect.collidepoint(g.pointer)
        placed = remaining == 0
        fill, border = ("#194c50", MINT) if placed else (TILE, EDGE)
        c.box(rect, fill, GOLD if active else border)
        if active:
            pg.draw.rect(c.screen, GOLD, rect, 2)
        image = icon(g, m, 1 if small else 2)
        c.screen.blit(image, image.get_rect(center=icon_position(g, i)))
        label = (
            m.label.replace("Closed switch", "Switch")
            .replace("MCU • ", "Nano ")
            .replace("Wave source", "Wave")
        )
        left = rect.x + (57 if small else 111)
        if m.optional:
            value = f"{m.ohms / 1000:g} kΩ" if m.ohms >= 1000 else label
            label = f"{value} spare"
        elif m.ohms and not small:
            label += " resistor"
        c.text(label, left, rect.y + 5, 14 if small else 17, WHITE, width=rect.right - left - 3)
        if len(copies) > 1:
            detail = f"{remaining}/{len(copies)} left"
        else:
            detail = "Pins 1–8" if len(m.pins) == 8 else " ".join(m.terminals)
        c.text(
            detail,
            left,
            rect.y + (24 if small else 31),
            14,
            FOAM,
            width=rect.right - left - 1,
        )
        if placed:
            x, y = rect.x + 5, rect.y + 5
            pg.draw.lines(c.screen, MINT, False, [(x, y + 2), (x + 3, y + 5), (x + 9, y - 1)], 2)
            if not small and len(copies) == 1:
                c.text(f"B{bay(g.slots[i])[0] + 1}", rect.right - 34, rect.y + 30, 14, MINT)
    if g.level.open_gates:
        c.button((954, 357, 114, 32), "Add gate", g.gates, MINT, INK)
        if len(groups) > INVENTORY_PAGE:
            last = (len(groups) - 1) // INVENTORY_PAGE + 1
            c.button((1076, 357, 31, 32), "<", partial(g.turn_inventory, -1))
            center(c, f"{g.inventory_page + 1}/{last}", (1158, 373), 15, FOAM)
            c.button((1215, 357, 31, 32), ">", partial(g.turn_inventory, 1))
    elif g.level.programmable:
        c.button((954, 358, 292, 32), f"Program MCU   ·   {g.program}", g.firmware, MINT, INK)
    else:
        c.text("Right-click a placed part to return it.", 955, 367, 15, FOAM)
