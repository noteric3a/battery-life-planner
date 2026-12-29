"""Rendering and hit testing share one scaled copy of the planner breadboard."""

from functools import cache, lru_cache, partial
from itertools import pairwise, takewhile
from math import atan2, dist
from typing import NamedTuple

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, RED, TILE, WHITE, font
from battery_quest.common.contact_motion import draw_contacts, draw_retraction
from battery_quest.common.led_flame import draw_led_flame
from battery_quest.common.part_tiles import part_tile, pause_mark, placed_tick
from battery_quest.common.wiring import (
    COLUMNS, LOWER_MINUS, LOWER_PLUS, ROWS, TOP_MINUS, TOP_PLUS, WIRE_COLORS, hole, normalized_wire, outline, strip,
    valid_hole,
)
from battery_quest.island import replay_gates
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, GuideClearance, center
from battery_quest.island.probe_motion import TIP_COLORS
from battery_quest.island.fixtures import fixture_name
from battery_quest.island.gate_display import (
    SWITCHES, TRACE, clock_mark, draw_controller, gate_frame, gate_phase, gate_values, moving_bit, power_badge,
    signal_inks, signal_markers, signal_nodes, source_caption, storage_cell,
)
from battery_quest.island.island_circuit import RESISTOR_SPAN, SLOTS, bay, is_vertical, module_holes, placement
from battery_quest.island.island_flow import PART_TIME
from battery_quest.island.island_gauges import draw_meter_case
from battery_quest.island.island_levels import Module
from battery_quest.island.island_monitor import (
    PAIRED, grove_cells, lamp_cell, lamp_driver, lamp_path_at, lamp_paths, launch_cells, missing_link, monitor, monitor_area,
    STATION_PINS, nano_cells, pair_lamp_at, pair_window, pump_cell, relay_at, relay_cells, station_target,
)
from battery_quest.island.island_route import COVE, SINGLE_MEMORY
from battery_quest.island.island_nano import (
    NANO, NANO_FIRST, NANO_LAST, NANO_NAMES, NANO_ROWS, NANO_SLOT, nano_anchor, nano_slot,
)
from battery_quest.island.island_parts import (
    button_offset,
    chip_face,
    draw_button_lock,
    draw_chip,
    icon,
    icon_state,
    mounted_control,
    mounted_fixture,
    pixel_part,
    scene_lamps,
    symbol,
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
from battery_quest.island.island_wire_layout import BADGE_RADIUS, WireLayout, WireTraffic, corners, diagonal, segment
from battery_quest.workbench.bench_view import SHELL, molded_board, near_segment, xy

BOARD = pg.Rect(18, 162, 905, 446)
LIBRARY = pg.Rect(940, 16, 322, 384)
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


RAIL_PADS = {
    row: pg.Rect(843, point(hole(0, 0, row))[1] - 10, 68, 20)
    for row in (TOP_PLUS, TOP_MINUS, LOWER_PLUS, LOWER_MINUS)
}
RAIL_COLUMNS = tuple(h[2] for h in CONTACTS if h[3] == TOP_PLUS)
ARROW_STEPS = {pg.K_LEFT: (-1, 0), pg.K_RIGHT: (1, 0), pg.K_UP: (0, -1), pg.K_DOWN: (0, 1)}
PROBE_RING_RADIUS = 14


def step_contact(current, key, column, exposed):
    """Skip insulation and rail gaps, remembering the column before a vertical detour."""
    dx, dy = ARROW_STEPS[key]
    col, row = current[2:]
    if dy:
        col = column
    while True:
        col += dx
        row += dy
        if not (0 <= col < COLUMNS and TOP_PLUS <= row <= LOWER_MINUS):
            return current
        x = col
        if dy and row in RAIL_PADS and x not in RAIL_COLUMNS:
            x -= 1
        target = hole(current[1], x, row)
        if valid_hole(target) and exposed(target):
            return target


def rail_gap(pos, page):
    """Find a real nearby rail hole after a click in a gap in the plastic."""
    if BOARD.collidepoint(pos):
        for row, rect in RAIL_PADS.items():
            if abs(rect.centery - pos[1]) <= 11:
                col = min(RAIL_COLUMNS, key=lambda col: abs(point(hole(page, col, row))[0] - pos[0]))
                return hole(page, col, row)


def contact(pos, page):
    """Find the socket under the pointer on the displayed board."""
    if not BOARD.collidepoint(pos):
        return None
    # Each right-hand rail label is a shortcut to its last physical hole.
    for row, rect in RAIL_PADS.items():
        if rect.collidepoint(pos):
            return hole(page, RAIL_COLUMNS[-1], row)
    # Only board 1 has round supply terminals on the left.
    if page == 0:
        for h, _, _ in SUPPLY_LEADS:
            x, y = point(h)
            if pos[0] <= x and abs(pos[1] - y) <= 10:
                return h
    for (x, y), col, row in dots():
        if (x - pos[0]) ** 2 + (y - pos[1]) ** 2 <= 12**2:
            return hole(page, col, row)
    return None


def mounted_contact(g, pos):
    """Keep the round socket target and include the filled corners of an LED badge."""
    h = contact(pos, g.page)
    if h is not None or not BOARD.collidepoint(pos):
        return h
    for lamp in g.level.modules:
        if not lamp.led:
            continue
        for pin in lamp.pins:
            h = g.pins.get(pin)
            if not h or h[1] != g.page:
                continue
            x, y = point(h)
            dx, dy = pos[0] - x, pos[1] - y
            if abs(dx) <= 12 and abs(dy) <= 12:
                face = led_pad(pin, pin == lamp.pins[0], FOAM)
                if face.get_at((dx + 12, dy + 12)).a:
                    return h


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


def suggested_positions(module, page, *, vertical=False):
    """Start with the same spaced-out positions for Place all and keyboard pickup."""
    if not module.is_controller and not vertical:
        for j in (1, 4, 7, 10, 2, 9, 0, 5, 6, 11, 3, 8):
            yield page * SLOTS + j
    yield from positions(module, page, vertical=vertical)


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


def chip_body(contacts, *, compact=False):
    """Fit the case to its pin span, leaving the labeled ends free to wire."""
    xs, ys = zip(*contacts)
    lead = 19  # Room for the 12 px contact label and a visible metal leg.
    margin = 16 if len(contacts) == 2 else 9
    left, right = min(xs) - margin, max(xs) + margin
    top, bottom = min(ys), max(ys)
    if top == bottom:
        # Single-row trainers sit on the trench side of their pins.
        height = 28
        if not compact:
            # Use the free space over the trench. On outer rows keep the next
            # exposed strip clear, including jumper ends from existing saves.
            lead = 17
            height = 40 if abs(top - BOARD.centery) <= 74 else 30
        top += lead if top < BOARD.centery else -(lead + height - 1)
    else:
        # A DIP has a row on each bank and sits over the trench.
        height = bottom - top + 1 - 2 * lead
        top += lead
    return pg.Rect(left, top, right - left + 1, height)


def part_body(module, slot, *, compact=False):
    """Measure the actual case or artwork, excluding the sprite's transparent margins."""
    if module.is_controller and nano_slot(slot):
        return block(slot)
    if is_vertical(slot):
        return block(slot)
    if module.is_chip:
        rect = chip_body([point(h) for h in module_holes(module, slot, include_power=False)], compact=compact)
        if module.enable:
            rect.inflate_ip(24, 0)
            # Give EN its own legend directly under the last pad. The old,
            # narrower shell still fits tightly packed saved builds.
            if not compact:
                if module_holes(module, slot)[-1][2] < bay(slot)[1]:
                    rect.x -= 10
                rect.w += 10
        return rect
    anchor = block(slot)
    sprite = pixel_part(module, scale=2).get_bounding_rect()
    # Include the horizontal leads joining the body to the sockets.
    first, last = column_range(module)
    width = max(sprite.width, 25 * (first + 29 - last) + 5)
    rect = pg.Rect(0, anchor.top, width, max(25, sprite.height))
    if module.label == "Meter" and not compact:
        rect.size = 98, 44 if 3 <= bay(slot)[2] <= 6 else 36
    rect.centerx = anchor.centerx
    if bay(slot)[2] >= 5:
        rect.bottom = anchor.bottom
    return rect


def body(g, i):
    """Use the same body for picking, drawing and collision checks."""
    # Camera framing can enlarge its copy without mutating the cached footprint.
    module, anchor = g.level.modules[i], bay(g.slots[i])
    if module.is_chip or module.label == "Meter":
        return installed(page_parts(g.level.modules, g.slots, anchor[0]))[module, anchor][0].copy()
    return footprint(module, anchor)[0].copy()


def mounted_area(g, i, *, show_strips=False, pin=None):
    """Include all labeled pads, including separate supply and enable contacts."""
    area = body(g, i)
    module = g.level.modules[i]
    if module.fixture:
        anchor = bay(g.slots[i])
        parts = page_parts(g.level.modules, g.slots, anchor[0])
        if art := fixture_areas(parts).get((module, anchor)):
            area.union_ip(art)
    contacts = [g.pins[p] for p in module.terminals]
    for h in contacts:
        area.union_ip(pg.Rect(point(h), (1, 1)).inflate(30, 30))
    # While carrying a jumper or probe, keep the far end of a five-hole strip in view.
    # For a part spanning the trench, include the entire bank of the selected signal.
    if show_strips and (pin or len({h[3] // 5 for h in contacts}) == 1):
        _, page, col, row = g.pins[pin] if pin else contacts[0]
        if 0 <= row < 10:
            for edge in (0, 4):
                pos = point(hole(page, col, row // 5 * 5 + edge))
                area.union_ip(pg.Rect(pos, (1, 1)))
    return area


@lru_cache(maxsize=2048)
def footprint(module, anchor, compact=False):
    """Reserve the case and each labeled contact, leaving all other holes accessible."""
    pads = []
    for h in module_holes(module, anchor):
        x, y = point(h)
        pads.append(pg.Rect(x - 12, y - 12, 25, 25))
    return (part_body(module, anchor, compact=compact), *pads)


def obstruction(module, slot, parts, positions, ignore=None, *, compact=False):
    """Return the first overlapping part, ignoring a moving part's old location."""
    anchor = bay(slot)
    proposed = footprint(module, anchor, compact)
    for i, other in enumerate(positions):
        if i == ignore or not on_page(other, anchor[0]):
            continue
        occupied = footprint(parts[i], bay(other), compact)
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
        if m.is_chip or m.label == "Meter" or block(slot).collidepoint(pos):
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


def page_parts(modules, placements, page):
    """Pair each mounted part with its physical pin anchor."""
    return tuple(
        (module, bay(slot))
        for module, slot in zip(modules, placements, strict=True)
        if on_page(slot, page)
    )


@lru_cache(maxsize=128)
def installed(parts):
    """Let a crowded old save keep its original spacing without moving any pins."""
    normal = {part: footprint(*part) for part in parts}
    result = normal.copy()
    for part, (case, *_) in normal.items():
        m, slot = part
        if (m.is_chip or m.label == "Meter") and any(
            case.collidelist(other) >= 0 for key, other in normal.items() if key != part
        ):
            result[part] = footprint(m, slot, True)
    return result


@lru_cache(maxsize=128)
def fixture_areas(parts):
    """Grow roomy fixtures towards the trench without changing their footprints."""
    occupied = installed(parts)
    enlarged = {}
    for (module, anchor), (case, *pads) in occupied.items():
        row = anchor[2]
        if not module.fixture or not 3 <= row <= 6:
            continue
        # The two original pin rows stay clear. A width under 75 pixels also
        # keeps the adjacent square sockets exposed at the 25-pixel pitch.
        art = pg.Rect(0, 0, 69, 46)
        art.centerx = case.centerx
        if row < 5:
            art.top = case.top
        else:
            art.bottom = case.bottom
        if not BOARD.contains(art) or art.collidelist(pads) >= 0:
            continue
        if any(art.collidelist(areas) >= 0 for part, areas in occupied.items() if part != (module, anchor)):
            continue
        if not any(art.colliderect(other) for other in enlarged.values()):
            enlarged[module, anchor] = art
    return enlarged


def badge_areas(g):
    """Reserve the visible board numbers for both pointing guides and meter handles."""
    for (a, b), path in paths(g).items():
        if a[1] != b[1]:
            x, y = path[-1]
            yield pg.Rect(x - 12, y - 12, 25, 25)


@lru_cache(maxsize=512)
def trace_areas(path):
    """Allow for the full 13-pixel outline of a marked jumper at each bend."""
    return tuple(pg.Rect(a, (1, 1)).union(pg.Rect(b, (1, 1))).inflate(12, 12) for a, b in pairwise(path))


def guide_clearance(g):
    """Keep the character clear of probes and wire routes, including at higher zoom."""
    def project(rect):
        area = pg.Rect(g.view.screen(rect.topleft), (0, 0))
        area.size = pg.Vector2(g.view.screen(rect.bottomright)) - area.topleft
        return area

    parts = page_parts(g.level.modules, g.slots, g.page)
    occupied = installed(parts)
    groups = (*occupied.values(), fixture_areas(parts).values(), RAIL_PADS.values(), badge_areas(g))
    areas = [project(rect) for part in groups
             for rect in part if rect.colliderect(g.view.crop)]
    traces = []
    if g.tips:
        for _, contact, base in probe_badges(g):
            areas.append(project(pg.Rect(contact, (1, 1)).inflate(32, 32)))
            if base:
                areas.append(project(pg.Rect(base, (1, 1)).inflate(34, 34)))
                traces.append(project(pg.Rect(contact, (1, 1)).union(pg.Rect(base, (1, 1))).inflate(6, 6)))
    # The halo must stay visible even where several wires meet the same terminal.
    for path in paths(g).values():
        traces.extend(project(r) for r in trace_areas(path) if r.colliderect(g.view.crop))
    return GuideClearance(BOARD, areas, round(12 * g.view.zoom), tuple(traces))


def wire_layout(modules, placements, page):
    """Select this board's footprint cache using the current installed parts."""
    return _wire_layout(page_parts(modules, placements, page))


@lru_cache(maxsize=96)
def _wire_layout(parts):
    """Reuse the part boundaries until a component is moved, rotated or removed."""
    rectangles = [rect for areas in installed(parts).values() for rect in areas]
    header_pins = tuple(
        (point(h), -1 if h[3] < 5 else 1)
        for module, slot in parts if nano_slot(slot)
        for h in module_holes(module, slot)
    )
    return WireLayout(BOARD, rectangles, header_pins, tuple(p for p, _, _ in dots()),
                      badge_art=fixture_areas(parts).values())


# Tuck the number into the margin on the same side as its rail. A normal
# 28-pixel exit can look like a jumper onto the opposite supply.
RAIL_EXITS = {
    point(hole(0, 0, row))[1]: dy
    for row, dy in ((TOP_PLUS, -14), (TOP_MINUS, 21), (LOWER_PLUS, -16), (LOWER_MINUS, 6))
}
PAD_CLEARANCE = tuple(area.inflate(28, 28) for area in RAIL_PADS.values())
STRIP_MID = {
    point(hole(0, 0, row))[1]: point(hole(0, 0, 2 if row < 5 else 7))[1]
    for row in range(10)
}
LAST_COLUMN = point(hole(0, COLUMNS - 1, 0))[0]


def badge_routes(start):
    """Aim between four holes, keeping the number in the five-hole close-up."""
    x, y = start
    if y in RAIL_EXITS:
        # Even a packed rail must leave on its own side. Try the nearest gaps first.
        for length in range(13, 180, 25):
            for dx in (length, -length):
                if x + dx >= TERMINAL_X + 26:
                    yield start, (x + dx, y), (x + dx, y + RAIL_EXITS[y])
        return

    mid = STRIP_MID.get(y, y)  # A controller header can start between rows.
    toward = 1 if mid > y else -1
    # Leave the printed row letters beyond the last column visible.
    horizontal = (-1, 1) if x == LAST_COLUMN else (1, -1)
    sides = tuple((dx, dy) for dy in (toward, -toward) for dx in horizontal)
    # Socket pitch is 25 px. A half-pitch turn, then another pitch, keeps
    # the disk off the plug and the short leg away from neighboring holes.
    for dx, dy in sides:
        if abs(y + dy * 13 - mid) < 60:
            yield start, (x, y + dy * 13), (x + dx * 37, y + dy * 13)
        if abs(y + dy * 37 - mid) < 60:
            yield start, (x + dx * 13, y), (x + dx * 13, y + dy * 37)

    # Get past a labeled pin and its padding (18 px) before turning.
    for reach, across in ((37, 13), (37, 37), (62, 13), (37, 62)):
        for dx, dy in sides:
            u, v = x + dx * 19, y + dy * 19
            yield start, (x, v), (x + dx * across, v), (x + dx * across, y + dy * reach)
            yield start, (u, y), (u, y + dy * across), (x + dx * reach, y + dy * across)

    # On very tight boards a direct exit into the center gap or a longer
    # run beside the part can be the only space for a readable number.
    for dy in (28, -28):
        yield start, (x, y + dy)
    for length in (37, 62):
        for dx, dy in sides:
            yield start, (x + dx * length, y), (x + dx * length, y + dy * 13)
            yield start, (x, y + dy * length), (x + dx * 13, y + dy * length)


def wire_stub(start, layout, traffic):
    """Keep board numbers separately clickable before minimizing line overlap."""
    best = score = None
    for path in badge_routes(start):
        pos = path[-1]
        if (
            any(area.collidepoint(pos) for area in PAD_CLEARANCE)
            or not layout.badge_fits(pos)
            or any(layout.covered(turn) for turn in path[1:-1])
            or not all(layout.straight_clear(a, b) for a, b in pairwise(path))
        ):
            continue
        overlap = sum(dist(pos, box.center) < 2 * BADGE_RADIUS for box in traffic.badges)
        cost = sum(traffic.cost(a, b, (start,)) for a, b in pairwise(path))
        if not overlap and not cost:
            return path
        if score is None or (overlap, cost) < score:
            best, score = path, (overlap, cost)
    return best or next(badge_routes(start))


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
    path = layout.bevel(layout.route(exposed_start, exposed_end, traffic), traffic)
    before = (start,) if start != exposed_start else ()
    after = (end,) if end != exposed_end else ()
    return before + path + after


@lru_cache(maxsize=128)
def wire_badge_face(number=None):
    """Keep large pixel digits inside the same round click target at every zoom."""
    radius = BADGE_RADIUS
    face = pg.Surface((2 * radius, 2 * radius), pg.SRCALPHA)
    pg.draw.circle(face, INK, (radius, radius), radius)
    if number is not None:
        label = (font(16, True) if number < 10 else font(14)).render(str(number), True, WHITE)
        label = label.subsurface(label.get_bounding_rect())
        if label.get_width() > 18:
            label = pg.transform.smoothscale(label, (18, label.get_height()))
        face.blit(label, label.get_rect(center=(radius, radius)))
    return face


def badge_at(game, wire, pos, path=None):
    """Check the same on-screen badge location used to draw the off-page link."""
    if wire[0][1] == wire[1][1]:
        return False
    if path is None:
        path = paths(game)[wire]
    face = wire_badge_face()
    bounds = face.get_rect(center=path[-1])
    return bounds.collidepoint(pos) and bool(face.get_at((pos[0] - bounds.x, pos[1] - bounds.y)).a)


def wire_paths(modules, placements, page, wires, shapes=None):
    """Reuse the geometry until the wire endpoints or occupied parts change."""
    layout = wire_layout(modules, placements, page)
    visible = tuple(wire for wire in wires if page in (wire[0][1], wire[1][1]))
    automatic = _wire_paths(layout, page, visible)
    return _shaped_paths(layout, automatic, _page_shapes(shapes or {}, page))


def _page_shapes(shapes, page):
    """Keep the saved edit order on each board."""
    return ((wire, points) for (wire, local), points in shapes.items() if local == page and points)


def _shaped_paths(layout, automatic, shapes):
    """Let each edited wire reserve its actual displayed lane for later edits."""
    paths = dict(automatic)
    for wire, points in shapes:
        if wire in paths:
            paths[wire] = _route_saved_shape(layout, automatic, paths, wire, points) or paths[wire]
    return paths


def _route_saved_shape(layout, automatic, paths, wire, points):
    """Prefer earlier shaped lanes and keep bends the original routing still fits."""
    original = paths[wire]
    lanes = tuple(paths.items())
    route = _reshape_path(layout, original, points, lanes, wire)
    if route is None and lanes != automatic:
        return _reshape_path(layout, original, points, automatic, wire)
    return route


class ShapeTraffic(WireTraffic):
    """Leave a readable gap where the selected jumper turns back beside itself."""

    def __init__(self):
        super().__init__()
        self.legs = WireTraffic(pitch=18)

    def cost(self, a, b, terminals=()):
        return super().cost(a, b, terminals) + self.legs.cost(a, b, terminals)

    def cut_fits(self, a, b):
        return super().cut_fits(a, b) and self.legs.cut_fits(a, b)


@lru_cache(maxsize=2048)
def _reshape_path(layout, original, points, other_paths, wire):
    """Pass through the chosen bends with the original plugs and board link intact."""
    if not points:
        return original
    if any(
        not layout.bounds.collidepoint(pos) or layout.covered(pos)
        or any((x - pos[0])**2 + (y - pos[1])**2 <= 49 for x, y in layout.contacts)
        for pos in points
    ):
        return None
    start, end = original[0], original[-1]
    start_exit = layout.header_exits.get(start, start)
    end_exit = layout.header_exits.get(end, end) if wire[0][1] == wire[1][1] else end
    bends = (start_exit, *points, end_exit)
    forward = _route_bends(layout, bends, other_paths, wire)
    if forward and not retraces_wire(forward, clearance=14):
        route = forward
    else:
        backward = _route_bends(layout, bends[::-1], other_paths, wire)
        if not backward or retraces_wire(backward, clearance=14):
            return None
        route = backward[::-1]
    return ((start,) if start != start_exit else ()) + route + ((end,) if end != end_exit else ())


def _route_bends(layout, bends, other_paths, wire):
    """Give each leg of the jumper a separate lane as it passes the earlier bends."""
    traffic = ShapeTraffic()
    for other, path in other_paths:
        if other != wire:
            traffic.add(path, badge=other[0][1] != other[1][1])
    route = []
    for a, b in pairwise(bends):
        leg = layout.bevel(layout.route(a, b, traffic), traffic)
        if not all(layout.straight_clear(p, q) for p, q in pairwise(leg)):
            return None
        route.extend(leg[:-1])
        traffic.legs.add(leg)
    return (*route, bends[-1])


def retraces_wire(route, *, clearance=0):
    """Detect doubled-back strokes and nearby fusions between long parallel runs."""
    lanes = {}
    for a, b in pairwise(route):
        if a == b:
            continue
        if a[0] != b[0] and a[1] != b[1]:
            slope, track, low, high = diagonal(a, b)
            direction = 2 if slope > 0 else 3
        else:
            direction, track, low, high = segment(a, b)
        used = lanes.setdefault(direction, [])
        spacing = clearance**2 * (2 if direction >= 2 else 1)
        for lane, start, end in used:
            overlap = min(high, end) - max(low, start)
            if (lane == track and overlap > 0) or ((lane - track)**2 < spacing and overlap > 8):
                return True
        used.append((track, low, high))
    return False


def reshape_wire(game, wire, page, points):
    """Preview one shape without replacing the board's committed paths."""
    layout = wire_layout(game.level.modules, game.slots, page)
    visible = tuple(w for w in game.wires if page in (w[0][1], w[1][1]))
    if wire not in visible:
        return None
    automatic = _wire_paths(layout, page, visible)
    shapes = _page_shapes(getattr(game, "wire_shapes", {}), page)
    earlier = takewhile(lambda shape: shape[0] != wire, shapes)
    paths = _shaped_paths(layout, automatic, earlier)
    return _route_saved_shape(layout, automatic, paths, wire, points)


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


def paths(game, hovered=None, *, page=None):
    """Keep drawing and picking in the same order, including shared badges."""
    visible = wire_paths(game.level.modules, game.slots, game.page if page is None else page, game.wires,
                         getattr(game, "wire_shapes", None))
    for wire in (hovered, game.selected, game.moving_wire, game.wire_marker):
        if wire in visible:
            visible[wire] = visible.pop(wire)
    return visible


def wire_at(game, pos):
    """Pick the uppermost number before any wire that passes underneath it."""
    visible = paths(game)
    for w in reversed(visible):
        if badge_at(game, w, pos, visible[w]):
            return w
    for w in reversed(visible):
        if any(near_segment(pos, a, b) for a, b in pairwise(visible[w])):
            return w
    return None


def target_at(g, pos):
    """Pick the visible contact or jumper using the same rules for hover and left-click."""
    if (not BOARD.collidepoint(pos) or g.mode != "play" or g.moving is not None
            or getattr(g, "bend_tool", None)):
        return None, None
    # A cross-board link or a held Shift must not change a focused socket into
    # a jumper selection. Physical pointer events release keyboard focus first.
    key = getattr(g.c, "keyboard_contact", None)
    if key and key[1] == g.page and pos == point(key) and part_at(g, pos) is None:
        return key, None
    if probe_handle_at(g, pos) is not None:
        return None, None
    if seat := probe_seat_at(g, pos):
        return seat, None
    h = mounted_contact(g, pos)
    if h and h[3] in RAIL_PADS and RAIL_PADS[h[3]].collidepoint(pos):
        return h, None
    wire = wire_at(g, pos) if g.tips is None else None
    if wire and pg.key.get_mods() & pg.KMOD_SHIFT and not button_at(g, pos):
        return None, wire
    if part_at(g, pos) is not None:
        return None, None
    # A number can sit on the thick line from the round supply terminal.
    # Follow the visible badge instead of starting another wire at that rail.
    if wire and not g.start and badge_at(g, wire, pos):
        return None, wire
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


def placement_hint(g, part, holes, blocker, swap, bypass):
    """Describe the preview using the same pin names and strips as the installed part."""
    if blocker is not None and not swap:
        other = g.level.modules[blocker]
        at = address(g.pins[other.pins[0]])
        return f"Blocked by {other.label} at {at}. Try a clear spot.", RED
    if bypass:
        return "Both leads share a strip. Cross the center gap so the resistor works.", GOLD
    if swap:
        old = g.level.modules[blocker]
        return f"Replace {old.label} with {part.label}. The pins and wires stay put.", GOLD
    moving = g.moving < len(g.slots) and g.slots[g.moving] is not None
    other_pins = {strip(h): p for p, h in g.pins.items() if p not in part.terminals}
    pads = sorted(zip(part.terminals, holes, strict=True), key=lambda pad: (pad[1][3], pad[1][2]))
    links = [f"{pin} with {other_pins[strip(h)]}" for pin, h in pads if strip(h) in other_pins]
    if links:
        return "Shared strips   •   " + "   •   ".join(links), FOAM
    action = "Enter" if g.c.keyboard_placement else "Release" if g.drag else "Click"
    action += " to move" if moving else " to place"
    if moving and part.is_button and not g.drag and not g.c.keyboard_placement:
        return "Esc cancels the move. Shift-click a button face to hold or release it.", WHITE
    if moving and g.wires:
        return f"{action}   •   Jumpers stay in their original holes.", WHITE
    joiner = "=" if len(pads) > 5 else " at "
    names = "   ".join(f"{pin}{joiner}{ROWS[h[3]]}{h[2] + 1}" for pin, h in pads)
    return f"{action} on B{g.page + 1}   •   {names}", MINT


class PlacementPreview(NamedTuple):
    part: Module
    slot: int | tuple
    holes: tuple
    blocker: int | None
    swap: bool
    bypass: bool
    from_library: bool


def placement_preview(g, pending=None):
    """Use the same footprint and contacts for the guide, outline and toolbar."""
    if g.moving is None or g.copy_notice:
        return
    slot = g.drop_at(g.pointer)
    if slot is None:
        return
    part = pending or g.placement_part(g.moving)
    holes = module_holes(part, slot)
    target = part_at(g, g.pointer) if pending else None
    swap = target is not None and target in g.swap_targets() and g.slots[target] == slot
    blocker = target if swap else g.occupying_part(g.moving, slot)
    fits = swap or blocker is None
    bypass = fits and bool(part.ohms) and strip(holes[0]) == strip(holes[1])
    return PlacementPreview(part, slot, holes, blocker, swap, bypass, pending is not None)


def draw_placement(g, preview):
    """Draw the proposed position and return its matching toolbar message."""
    if g.copy_notice:
        return g.copy_notice[1], MINT
    preview = preview or placement_preview(g)
    if preview is None:
        return
    part, slot, holes, blocker, swap, bypass, from_library = preview
    rect = part_body(part, slot)
    contacts = [point(h) for h in holes]
    fits = swap or blocker is None
    ink = "#bc4e22" if bypass else GOLD if swap else "#00a47c" if fits else "#d44236"
    pad_color = "#ffa475" if bypass else GOLD if swap else MINT
    screen = g.c.screen
    if fits:
        if part.is_chip:
            face = None
            if not part.is_controller and part.label != "Op-amp":
                face = gate_frame(part, rect, contacts, (None,) * len(part.pins), (False,) * len(part.supply), None)
            draw_chip(screen, part, contacts, rect, None, face=face)
        else:
            for x, y in contacts:
                pg.draw.lines(screen, "#52646b", False, [(x, y), (x, rect.centery), rect.center], 4)
            vertical = is_vertical(slot)
            image = pixel_part(part, scale=2, vertical=vertical) if from_library else icon(g, part, 2, vertical=vertical)
            if part.ohms:
                angle = g.motion.angle(g, vertical)
                if angle != (-90 if vertical else 0):
                    image = pg.transform.rotate(pixel_part(part, scale=2), angle)
                    # A diagonal lead can briefly extend past the landing outline.
                    # Leave round labels on neighboring components uncovered.
                    origin = image.get_rect(center=rect.center).topleft
                    for h in g.pins.values():
                        if h[1] == g.page:
                            x, y = point(h)
                            pg.draw.circle(image, (0, 0, 0, 0), (x - origin[0], y - origin[1]), 13)
            if part.label == "Meter":
                draw_meter_case(g, rect, preview=True)
            else:
                screen.blit(image, image.get_rect(center=rect.center))
    else:
        pg.draw.rect(screen, ink, body(g, blocker).inflate(6, 6), 2, border_radius=4)
    outline_rect = rect if part.is_chip and not part.is_controller else rect.inflate(4, 4)
    pg.draw.rect(screen, ink, outline_rect, 2, border_radius=5)
    g.motion.placement_corners(g, slot, outline_rect, ink)
    if bypass:
        # Show the path around the resistor within the same five-hole strip.
        (x, top), (_, bottom) = contacts
        path = ((x, top), (x + 10, top), (x + 10, bottom), (x, bottom))
        pg.draw.lines(screen, "#702d21", False, path, 5)
        pg.draw.lines(screen, GOLD, False, path, 2)
    for pin, h, pt in zip(part.terminals, holes, contacts, strict=True):
        if fits:
            if part.led:
                draw_led_pad(screen, pt, pin, pin == part.pins[0], pad_color)
                continue
            pg.draw.circle(screen, DEEP, pt, 12)
            pg.draw.circle(screen, pad_color, pt, 10)
            label = NANO_NAMES[pin] if part.is_controller else pin
            name = pin_text(label)
            screen.blit(name, name.get_rect(center=pt))
        else:
            if h in g.pins.values():
                # Leave the existing terminal ID readable underneath an invalid drop.
                pg.draw.circle(screen, ink, pt, 13, 2)
                continue
            pg.draw.circle(screen, ink, pt, 12, 3)
            x, y = pt
            for sign in (-1, 1):
                pg.draw.line(screen, ink, (x - 6, y - 6 * sign), (x + 6, y + 6 * sign), 3)
    return placement_hint(g, part, holes, blocker, swap, bypass)


@cache
def probe_bases(column, row, index):
    """Put the signs in the gaps between sockets, even at the trench and rails."""
    x, y = point(hole(0, column, row))
    dx = -37 if index == 0 else 37
    dy = -37 if y < BOARD.centery else 37
    if not 0 <= row < 10:
        dy = -dy
    # Halfway between columns, each 12 px sign leaves the socket centers
    # available. The vertical spacing changes beside each supply rail.
    rows = sorted({pt[1] for pt, _, _ in dots()})
    choices = []
    for top, bottom in pairwise(rows):
        v = (top + bottom) // 2 - y
        for u in (dx, -dx, -12, 12):
            if 32**2 <= u * u + v * v <= 66**2:
                choices.append((u, v))
    # Reach above a case when the probe is between the meter and another part.
    choices.sort(key=lambda uv: (abs(uv[1]) > 50, uv[1] * dy < 0, abs(uv[1] - dy), abs(uv[0] - dx)))
    if column == 0 and row == TOP_PLUS:
        # The left supply lead has a small pocket above it, away from both rails.
        choices.insert(0, (-37, -12))
    if column in (0, 29):
        side = -51 if column == 0 else 51
        choices.extend(((side, -12), (side, 12)))
    return tuple((x + u, y + v) for u, v in choices)


def probe_badges(g):
    """Place the sign handles without covering pin labels, meter faces or each other."""
    parts = page_parts(g.level.modules, g.slots, g.page)
    reserved = [tuple(rect) for rect in badge_areas(g)]
    if (h := getattr(g.c, "keyboard_contact", None)) and h not in g.tips:
        x, y = point(h)
        reserved.append((x - 12, y - 12, 25, 25))
    for pin in ("+", "-"):
        if (h := g.pins.get(pin)) and h[1] == g.page:
            x, y = point(h)
            reserved.append((x - 12, y - 12, 25, 25))
    yield from probe_layout(g.page, tuple(g.view.crop), parts, tuple(reserved), tuple(g.tips))


def probe_ring_radius(tips):
    """Keep both rings distinct even on two neighboring supply rows."""
    if len(tips) == 2 and tips[0][1] == tips[1][1]:
        distance = pg.Vector2(point(tips[0])).distance_to(point(tips[1]))
        return max(1, min(PROBE_RING_RADIUS, int((distance - 1) / 2)))
    return PROBE_RING_RADIUS


@lru_cache(maxsize=128)
def probe_layout(page, crop, parts, reserved, tips):
    """Use one layout for the meter drawing, hover, clicks and guide clearance."""
    blocked = [
        area
        for areas in installed(parts).values()
        for area in areas
    ]
    blocked.extend(RAIL_PADS.values())
    if page == 0:
        for h, _, _ in SUPPLY_LEADS:
            blocked.append(pg.Rect(TERMINAL_X - 12, point(h)[1] - 12, 25, 25))
    blocked.extend(pg.Rect(rect) for rect in reserved)
    crop = pg.Rect(crop)
    visible = [(i, h) for i, h in enumerate(tips) if h[1] == page]
    radius = probe_ring_radius(tips)
    for _, h in visible:
        x, y = point(h)
        blocked.append(pg.Rect(x - 14, y - 14, 29, 29))

    def options(i, h):
        x, y = point(h)
        for center_pt in probe_bases(h[2], h[3], i):
            badge = pg.Rect(0, 0, 35, 35)
            badge.center = center_pt
            if not crop.contains(badge) or badge.collidelist(blocked) >= 0:
                continue
            # The handle starts on the rim. Beside a case, the outward side can
            # still take a sign even when the hole is only a pixel from the edge.
            start = pg.Vector2(x, y) + (pg.Vector2(center_pt) - (x, y)).normalize() * (radius - 1)
            if any(area.inflate(6, 6).clipline(start, badge.center)
                   for area in blocked if not area.collidepoint(x, y)):
                continue
            yield badge

    choices = [list(options(i, h)) for i, h in visible]
    if len(visible) == 2 and all(choices):
        # The nearest red handle can take the only spot for black at the rails.
        red, black = map(point, tips)
        for a in choices[0]:
            for b in choices[1]:
                if not (a.colliderect(b) or a.clipline(black, b.center) or b.clipline(red, a.center)):
                    return (0, red, a.center), (1, black, b.center)
        choices[1].clear()
    # A crowded or zoomed edge still gets its colored ring.
    return tuple((i, point(h), bases[0].center if bases else None)
                 for (i, h), bases in zip(visible, choices, strict=True))


def probe_handle_at(g, pos):
    """The drawn + and − are controls. Keep the actual contacts for measuring."""
    if g.tips and g.mode == "play" and BOARD.collidepoint(pos):
        for i, _, base in probe_badges(g):
            if base and pg.Vector2(base).distance_squared_to(pos) <= 12**2:
                return i


def probe_seat_at(g, pos):
    """Give the painted probe ring priority over nearby empty holes."""
    if not (g.tips and g.mode == "play" and BOARD.collidepoint(pos)):
        return None
    limit = probe_ring_radius(g.tips)**2
    for h in g.tips:
        if h[1] == g.page and pg.Vector2(point(h)).distance_squared_to(pos) <= limit:
            return h


def draw_probes(g):
    """Connect each probe to its real contact while preserving the center label."""
    radius = probe_ring_radius(g.tips)
    for i, contact_pos, base in probe_badges(g):
        color, sign = TIP_COLORS[i], ("+", "−")[i]
        screen = g.c.screen
        if base:
            offset = (pg.Vector2(base) - contact_pos).normalize() * (radius - 1)
            pg.draw.line(screen, color, offset + contact_pos, base, 5)
            if g.moving_tip == i:
                pg.draw.circle(screen, DEEP, base, 17)
                pg.draw.circle(screen, MINT, base, 15)
            elif len(g.tips) == 2 and pg.Vector2(base).distance_squared_to(g.pointer) <= 12**2:
                pg.draw.circle(screen, DEEP, base, 17)
                pg.draw.circle(screen, GOLD, base, 15)
            pg.draw.circle(screen, color, base, 12)
            center(g.c, sign, base, 16, WHITE)
        elif g.moving_tip == i:
            pg.draw.circle(screen, MINT, contact_pos, radius + 2, 2)
        pg.draw.circle(screen, color, contact_pos, radius, 3)


@lru_cache(maxsize=256)
def pin_text(label):
    """Keep the full terminal ID inside its contact, even on added gates."""
    face = font(14 if len(label) < 3 else 12)
    text = face.render(label, True, INK)
    if text.get_width() > 20:
        return pg.transform.smoothscale(text, (20, text.get_height()))
    return text


LED_PLUS = "#ffdfce"
LED_MINUS = "#bfe3fc"


@lru_cache(maxsize=256)
def led_pad(pin, positive, color):
    """Keep the sign and the original pin name inside the 25-pixel socket pitch."""
    face = pg.Surface((25, 25), pg.SRCALPHA)
    pg.draw.rect(face, DEEP, face.get_rect(), border_radius=6)
    pg.draw.rect(face, color, (1, 1, 23, 23), border_radius=5)
    ink = "#b63548" if positive else "#1e66a0"
    pg.draw.rect(face, ink, (1, 1, 23, 10), border_top_left_radius=5, border_top_right_radius=5)
    face.fill(WHITE, (6, 5, 13, 3))
    if positive:
        face.fill(WHITE, (11, 2, 3, 9))
    name = pin_text(pin)
    bounds = name.get_bounding_rect()
    face.blit(name, bounds.move(12 - bounds.centerx, 17 - bounds.centery), bounds)
    return face


def draw_led_pad(screen, point, pin, positive, color):
    face = led_pad(pin, positive, color)
    screen.blit(face, face.get_rect(center=point))


def lamp_signal(g, lamp):
    """Read this installed lamp, not its target, driver voltage or saved bit."""
    if g.mode != "play" or not lamp.fixture or not g.level.table:
        return None
    pin = lamp.pins[0]
    if pin not in g.pins or pin not in g.level.outputs:
        return None
    if g.circuit.short:
        return "!"
    if row := g.live:
        return row.actual[g.level.outputs.index(pin)]


def lamp_note(g, lamp, signal):
    """Explain the observation without supplying the missing wire."""
    if signal == "!":
        return "Short circuit" if g.circuit.short else "Use a resistor"
    source = lamp_driver(g.circuit, lamp)
    if signal == "?":
        if source:
            return f"No signal from {source}"
        return "Trace both pins"
    if source and source not in ("+", "-"):
        return f"{source} sends {signal}"
    return "High signal" if signal == "1" else "Low signal"


@cache
def lamp_badge(signal, scale=1):
    """A distinct silhouette for each reading, even without color or motion."""
    if scale != 1:
        return pg.transform.scale_by(lamp_badge(signal), scale)
    tint, glyph = {
        "?": (GOLD, ("01110", "11011", "00011", "00111", "01100", "00000", "01100")),
        "0": (FOAM, ("01110", "11011", "10001", "10001", "10001", "11011", "01110")),
        "1": (MINT, ("00110", "01110", "10110", "00110", "00110", "00110", "11111")),
        "!": ("#ff8676", ("01110", "01110", "01110", "01110", "00100", "00000", "00100")),
    }[signal]
    face = pg.Surface((18, 20), pg.SRCALPHA)
    pg.draw.rect(face, DEEP, face.get_rect(), border_radius=4)
    pg.draw.rect(face, tint, (2, 2, 14, 16), border_radius=2)
    for y, row in enumerate(glyph):
        for x, pixel in enumerate(row):
            if pixel == "1":
                face.fill(DEEP, (4 + x * 2, 3 + y * 2, 2, 2))
    return face


def unknown_lamp_signal(g, lamp):
    """A floating gate output has no defined bit, even in free play without a target row."""
    if not g.live:
        return False
    a = lamp.pins[0]
    if a in g.level.outputs:
        return g.live.actual[g.level.outputs.index(a)] == "?"
    source = g.circuit.signal_source(g.circuit.led_source(lamp.pins))
    return source not in (None, "+", "-") and source not in g.live.levels


def lamp_reading(g, lamp):
    """Share this LED's actual status between the toolbar and the close-up."""
    a = lamp.pins[0]
    reading = g.live or g.circuit
    if g.circuit.short:
        return "Short", RED
    if a in reading.unprotected:
        return "Use a resistor", RED
    if g.is_lit(a):
        return "Current flowing", MINT
    if g.circuit.reversed_led is lamp:
        return "Reversed", GOLD
    if unknown_lamp_signal(g, lamp):
        return "Signal ?", GOLD
    return "Off", FOAM


def draw_led_direction(g, lamp, width):
    """Show the part's fixed polarity, with current only on a working path."""
    c = g.c
    a, k = lamp.pins
    state, tint = lamp_reading(g, lamp)
    lit = not g.circuit.short and g.is_lit(a)

    # Replay Tick can leave just 368 pixels for the entire diagram.
    signal = lamp_signal(g, lamp)
    # Reserve enough for the badge and "No signal from Q1" at 17 px.
    span = min(312, width - 202) if signal else min(384, width - 116)
    mid = 32 + width - span // 2
    label_width = width - span - 6
    if signal:
        badge = lamp_badge(signal, 1.5)
        c.screen.blit(badge, badge.get_rect(midleft=(32, 695)))
        size = 20 if label_width >= 220 else 17
        note = fixture_name(lamp) if signal == "!" else lamp_note(g, lamp, signal)
        c.text(note, 67, 674, size, WHITE, width=label_width - 35)
        c.text(state, 67, 693, size, tint, width=label_width - 35)
    else:
        size = 17 if label_width >= 140 else 14
        c.text(fixture_name(lamp) or lamp.label, 32, 675, size, WHITE, width=label_width)
        c.text(state, 32, 694, size, tint, width=label_width)
    y = 695
    left, right = mid - span // 2 + 13, mid + span // 2 - 13
    draw_led_pad(c.screen, (left, y), a, True, LED_PLUS)
    draw_led_pad(c.screen, (right, y), k, False, LED_MINUS)
    # On the shortest strip the signed pads alone leave room for both arrows.
    if span >= 268 or not signal:
        center(c, "IN", (left + 31, y), 18, WHITE)
        center(c, "OUT", (right - 37, y), 18, WHITE)
        left, right = left + 49, right - 60
    else:
        left, right = left + 19, right - 19
    art = pixel_part(lamp, icon_state(g, lamp, show_unknown=False), 2)
    c.screen.blit(art, art.get_rect(center=(mid, y)))
    for start, end in ((left, mid - 34), (mid + 34, right)):
        if not lit:
            for x in range(start, end - 3, 8):
                c.box((x, y - 1, 4, 3), EDGE)
            continue
        c.box((start, y - 1, end - start, 3), MINT)
        pg.draw.lines(c.screen, MINT, False, ((end - 6, y - 6), (end, y), (end - 6, y + 6)), 3)
        if not c.reduced_motion:
            x = start + int((g.now * 1.4 % 1) * (end - start - 6))
            c.box((x, y - 3, 6, 7), WHITE)


def draw_dashes(screen, preview, color, phase=1, outline=INK):
    """Draw a proposed route without suggesting the circuit has already changed."""
    pg.draw.lines(screen, outline, False, preview, 6)
    pg.draw.lines(screen, color, False, preview, 4)
    lengths = arc_lengths(tuple(preview))
    # Reveal the white stitches from both ends. Once seated, the jumper is solid.
    half = lengths[-1] / 2
    reach = half * (1 - (1 - phase) ** 2)
    for d in range(6, int(reach), 15):
        end = min(d + 6, reach)
        for a, b in ((d, end), (lengths[-1] - d, lengths[-1] - end)):
            pg.draw.line(screen, WHITE, along(preview, lengths, a)[1], along(preview, lengths, b)[1], 3)


def draw_loose_wire(g, hover, conflict=False):
    """Show the proposed route, including its numbered link when changing boards."""
    phase = g.motion.preview_phase(g, hover)
    if not g.start or not BOARD.collidepoint(g.pointer) or hover == g.start:
        return
    remote = g.start[1] != g.page
    if hover:
        wire = normalized_wire(g.start, hover)
        if wire in g.wires and not g.moving_wire:
            return  # Selecting an existing jumper is not a proposed new route.
        ordering = g.replaced_wires(wire) if g.moving_wire else dict.fromkeys((*g.wires, wire))
        preview = wire_paths(g.level.modules, g.slots, g.page, ordering)[wire]
    elif remote:
        return
    else:
        start = point(g.start)
        preview = corners((start, (start[0], g.pointer[1]), g.pointer))
    if len(preview) > 1:
        if conflict:
            draw_dashes(g.c.screen, preview, "#ff7764", phase, "#751d31")
        elif g.moving_wire:
            # The original is still connected. Only the proposed route is dashed.
            draw_dashes(g.c.screen, preview, wire_color(g, g.moving_wire), phase)
        elif hover:
            draw_dashes(g.c.screen, preview, WIRE_COLORS.get(g.ink, INK), phase)
        else:
            pg.draw.lines(g.c.screen, WIRE_COLORS.get(g.ink, INK), False, preview, 3)
    if remote:
        pg.draw.circle(g.c.screen, DEEP, preview[-1], 12)
        pg.draw.circle(g.c.screen, GOLD, preview[-1], 10)
        center(g.c, str(g.start[1] + 1), preview[-1], 14, INK)


def draw_rail_pad(c, row, label, hot):
    """Mark a playable rail end separately from the printed polarity."""
    screen = c.screen
    rect = RAIL_PADS[row]
    ink = {"5 V": "#9b322e", "0 V": "#1c5279", "FREE": "#536471",
           "LINK": "#434a70", "!": "#b92130", "OPEN": "#8c470c"}.get(label, "#365860")
    x, y = rect.left, rect.centery
    pg.draw.rect(screen, DEEP, rect, border_radius=3)
    pg.draw.rect(screen, GOLD if hot else "#efe9d9", (x + 2, y - 8, 16, 16))
    sign = "#be402e" if row % 2 == 0 else "#195985"
    pg.draw.rect(screen, sign, (x + 5, y - 1, 10, 2))
    if row % 2 == 0:
        pg.draw.rect(screen, sign, (x + 9, y - 5, 2, 10))
    pg.draw.rect(screen, ink, (x + 20, y - 8, 46, 16))
    center(c, label, (x + 43, y), 13, WHITE if not hot else GOLD)


def draw_rail_pads(g, hover):
    """Keep the printed polarity separate from the actual supply on each rail."""
    contact = g.start
    if not contact and g.alert and g.indication and not g.wire_marker:
        contact = g.marked_hole
    target = g.wiring_circuit.supply_target(contact) if g.mode == "play" and g.tips is None else None
    for row in RAIL_PADS:
        end = hole(g.page, RAIL_COLUMNS[-1], row)
        label = g.circuit.rail_label(end)
        hot = any(h and strip(h) == strip(end) for h in (hover, g.start))
        draw_rail_pad(g.c, row, label, hot)
        if target and target[1] == g.page and target[3] == row:
            rect = RAIL_PADS[row].inflate(6, 4)
            pg.draw.rect(g.c.screen, DEEP, rect.inflate(2, 2), 2, border_radius=4)
            pg.draw.rect(g.c.screen, GOLD, rect, 2, border_radius=3)


def wire_end_rim(screen, pos, h, moving):
    """Shape distinguishes the loose end from the fixed end without relying on hue."""
    if h == moving:
        rect = pg.Rect(0, 0, 33, 33)
        rect.center = pos
        pg.draw.rect(screen, INK, rect, 6, border_radius=5)
        pg.draw.rect(screen, GOLD, rect.inflate(-2, -2), 4, border_radius=4)
    else:
        pg.draw.circle(screen, INK, pos, 16, 5)
        pg.draw.circle(screen, "#55c4ff" if moving else GOLD, pos, 15, 3)


def show_wire_ends(g, *, rails):
    """Paint rail rings behind board numbers and other rings just below pin labels."""
    wire = g.moving_wire or g.wire_marker or g.selected
    if not wire or g.mode != "play" or g.dock or g.tips is not None:
        return
    moving = g.moving_end
    if g.wire_marker and not moving:
        return  # Keep the fault ring and its Find button in agreement.
    for h in wire:
        if not moving and g.located_end in wire and h != g.located_end:
            continue
        if h[1] == g.page and (h[3] in RAIL_PADS) == rails:
            wire_end_rim(g.c.screen, point(h), h, moving)
    if g.moving_wire and (swap := g.preview_swap):
        for h in swap.second.wire:
            if h[1] == g.page and (h[3] in RAIL_PADS) == rails:
                wire_end_rim(g.c.screen, point(h), h, swap.second.hole)


class WireFocus(NamedTuple):
    """Highlight a comparison without turning either wire into an editable selection."""

    highlight: tuple = ()
    released: tuple = ()
    shared: tuple = ()
    retractions: tuple = ()
    glints: tuple = ()
    phase: float = 1


def draw_board(g, targets, hover_target=(None, None), *, inventory_hover=True, preview=None, lamp=None,
               conflict=False, wire_focus=WireFocus(), library_target=None):
    """Draw the board and return the placement preview's caption when visible."""
    c = g.c
    screen = c.screen
    screen.blit(plastic(), BOARD)
    page = g.page
    hover, hovered_wire = hover_target
    swap_preview = bool(g.moving_wire and g.preview_swap)
    if swap_preview:
        hover, hovered_wire = None, None
    if hover and g.start and hover != g.start:
        circuit = g.wiring_circuit
        a, b = circuit.net(g.start), circuit.net(hover)
        if a != b and a in circuit.sources and b in circuit.sources:
            conflict = True
    hovered_part = part_at(g, g.pointer) if g.mode == "play" else None
    g.track_gate(hovered_part, hover)
    inks = signal_inks(g)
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
    rejected = g.circuit.net(hover) if conflict and hover else None
    if g.circuit.short and g.circuit.fault_hole:
        rejected = g.circuit.net(g.circuit.fault_hole)
    traced = {g.circuit.net(h) for h in (hover, g.start) if h}
    if swap_preview:
        # The green strip rings still refer to the old circuit.
        traced.clear()
    focus = signal_at(g, g.pointer) if inventory_hover else None
    focus_pin = focus[1] if focus and focus[1] in g.pins else None
    if focus_pin and not g.start:
        traced.update(signal_nodes(g.circuit, focus_pin))
        if getattr(g, "number", None) in STATION_PINS or (focus_pin in ("V", "G") and g.level.modules[focus[0]].is_controller):
            traced.add(g.circuit.nodes[focus_pin])
        if path := lamp_path_at(g, g.pointer):
            # Follow both sides of a resistor placed between a driver and the lamp.
            traced.update(signal_nodes(g.circuit, g.level.modules[path.lamp].pins[0]))
            if path.source:
                traced.update(signal_nodes(g.circuit, path.source[1]))
    elif inventory_hover and not g.start and (station := station_at(g, g.pointer)):
        traced.add(g.circuit.net(station.hole))
    if hovered_wire:
        traced.add(g.circuit.net(hovered_wire[0]))
    if traced or targets:
        covered = [body(g, i) for i, slot in enumerate(g.slots) if on_page(slot, page)]
        for pt, col, row in dots():
            if any(rect.collidepoint(pt) for rect in covered):
                continue
            h = hole(page, col, row)
            node = g.circuit.net(h)
            if node in traced:
                pg.draw.circle(screen, "#c83a49" if node == rejected else "#159a84", pt, 9, 3)
            if strip(h) in targets:
                pg.draw.circle(screen, "#e39315", pt, 10, 3)
    # Decorative overhangs sit behind jumpers and other cases. The original
    # fixture footprint will be drawn over wires in the regular part pass.
    expanded = fixture_areas(page_parts(g.level.modules, g.slots, page))
    fixture_faces = {}
    for i, (m, slot) in enumerate(zip(g.level.modules, g.slots)):
        if not on_page(slot, page) or not m.led:
            continue
        if art := expanded.get((m, bay(slot))):
            image = mounted_fixture(m, icon_state(g, m, show_unknown=False), art.size)
            screen.blit(image, art)
            fixture_faces[i] = art, image
        elif not m.fixture and g.is_lit(m.pins[0]):
            x, y = body(g, i).center
            instant = g.flow_elapsed if g.mode == "flow" else g.now
            draw_led_flame(screen, (x, y - 4), m.profile.art, None if c.reduced_motion else instant)
    if g.mode == "flow":
        draw_strip_flow(g, point)
    if g.mode == "play":
        g.motion.prepare(g)
    draw_wires(g, hovered_wire, traced, inks, wire_focus)
    if tool := getattr(g, "bend_tool", None):
        tool.paint_route()
    draw_rail_pads(g, hover)
    if g.mode == "play":
        g.tidy_pending_paint = False
        g.bend_pending_paint = False
        g.motion.show_input(g)
    if not swap_preview:
        draw_loose_wire(g, hover, conflict)
    if hover and hover not in g.pins.values():
        pg.draw.circle(screen, "#c83a49" if conflict else "#159a84", point(hover), 9, 3)
    if g.mode == "play":
        # Keep all sockets responsive, even one pixel from an instrument. The
        # physical cases, terminal names and probe signs must stay on top.
        g.motion.contact(g, hover, conflict)
    hovered_card = card_at(g, g.pointer) if inventory_hover and g.mode == "play" else None
    framed = library_target
    if focus:
        framed = focus[0] if focus_pin else None
    elif hovered_card is not None and g.can_frame:
        framed = next_copy(g, placed_copies(g, hovered_card))
    elif (framed is None and g.mode == "play" and g.view.framed is not None and g.can_frame
          and not g.alert and not hover and hovered_part is None and not hovered_wire):
        framed = g.view.framed
    hovered_copies = (focus[0],) if focus else (framed,)
    supply = g.circuit.required_rails | {m.enable: "-" for m in g.circuit.parts if m.enable}
    flow_rows = {}
    meters = []
    full_nano = False
    if g.mode == "flow" and g.flow_paused:
        # Draw behind every mounted part, including the short 28px cases.
        gates = replay_gates.choices(g)
        selected = replay_gates.focus(g)
        for gate in gates:
            replay_gates.mark(g, gate, body(g, g.level.modules.index(gate)), selected)
    for i, slot in enumerate(g.slots):
        if not on_page(slot, page):
            continue
        m = g.level.modules[i]
        rect = body(g, i)
        fixture = fixture_faces.get(i)
        x, y = rect.center
        vertical = is_vertical(slot)
        if g.mode == "flow":
            flow_rows.update(dict.fromkeys(m.terminals, (x, y, bool(m.ohms), vertical)))
        if g.mode == "play" and (i in (g.moving, hovered_part, lamp) or i in hovered_copies):
            highlight = fixture[0] if fixture else rect
            pg.draw.rect(screen, "#e99413", highlight.inflate(1, 7), 2, border_radius=5)
        contacts = [point(g.pins[p]) for p in m.terminals]
        if m.is_chip:
            face = phase = None
            if m.label == "Op-amp":
                animate = g.amplifier.following and g.mode == "play" and not c.reduced_motion
                phase = int(g.now * 9) % 15 if animate else None
                face = chip_face("AMP", None, rect.size, amp=g.amplifier, phase=phase)
            elif not m.is_controller:
                values, supply_ok = gate_values(g, m)
                saved = g.bits[m.pins[1]] if m.label == "D flip-flop" else None
                phase = gate_phase(g, m)
                face = gate_frame(m, rect, contacts, values, supply_ok, phase,
                                  inspect=i == g.inspected_gate, saved=saved)
            draw_chip(screen, m, contacts, rect, icon_state(g, m)[0], face=face)
            if m.is_controller and nano_slot(slot):
                full_nano = True
                draw_controller(g, m, rect, contacts)
            if m.label == "D flip-flop":
                clock_mark(g, m, rect)
            if m.label == "D flip-flop" and g.mode == "play" and phase is not None:
                # Every register samples the same edge, including bits that held.
                pg.draw.rect(screen, CLOCK_RISE, rect.inflate(4, 4), 3, border_radius=5)
                if g.bits[m.pins[-1]]:
                    # Run the high pulse along the rim without covering the stored digit.
                    row = rect.bottom - 1 if contacts[0][1] < rect.top else rect.top - 2
                    progress = (g.time - g.tick_pulse_at) / CLOCK_CAPTURE
                    x = rect.centerx + round((contacts[1][0] - rect.centerx) * progress)
                    screen.fill(YELLOW, (x - 5, row, 11, 3))
                    screen.fill(WHITE, (x - 2, row + 1, 5, 1))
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
        if m.label == "Meter":
            meters.append(rect)
        elif fixture:
            art, image = fixture
            screen.blit(image, rect.topleft, rect.move(-art.x, -art.y))
        elif m.fixture:
            # The board has its own readable badge. Keep the miniature ?
            # for the small library cards.
            image = pixel_part(m, icon_state(g, m, show_unknown=False), 2)
            screen.blit(image, image.get_rect(center=(x, y)))
        else:
            control = mounted_control(g, i) if g.mode == "play" else None
            image = control or icon(g, m, 2, vertical=vertical)
            screen.blit(image, image.get_rect(center=(x, y)))
        if signal := lamp_signal(g, m):
            badge = lamp_badge(signal)
            case = rect.clip(block(slot))
            # Keep the mark inside the solid hit area, away from both pads.
            where = badge.get_rect(topright=case.topright)
            if contacts[0][1] < y:
                where.bottom = case.bottom
            screen.blit(badge, where)
        draw_button_locks(g, i)
    if g.mode == "flow":
        draw_part_flow(g, flow_rows)
    # The Nano header uses the board names alongside the lesson signal names.
    controller_pins = {
        pin for module in g.level.modules if module.is_controller for pin in module.pins
    }
    led_pins = {pin: pin == lamp.pins[0] for lamp in g.level.modules if lamp.led for pin in lamp.pins}
    # Draw every halo first. Adjacent pads are just one pixel farther apart than
    # their combined radii, so drawing an outline later can cover a neighbor.
    pads = [(p, h) for p, h in g.pins.items() if h[1] == page and p not in ("+", "-")]
    highlighted_pins = {pin for j in (framed, lamp) if j is not None for pin in g.level.modules[j].terminals}
    for pin, h in pads:
        node = g.circuit.nodes[pin]
        if pin in highlighted_pins:
            pg.draw.circle(screen, "#e99413", point(h), 16)
        elif node in traced:
            pg.draw.circle(screen, "#c83a49" if node == rejected else "#159a84", point(h), 15)
        elif node in inks:
            pg.draw.circle(screen, DEEP, point(h), 16)
            pg.draw.circle(screen, inks[node], point(h), 15)
    show_wire_ends(g, rails=False)
    for pin, h in pads:
        pt = point(h)
        source = pin in g.level.drivers
        col = "#ffbe56" if source else "#9fdef7"
        if pin in supply:
            col = "#f4a399" if supply[pin] == "+" else "#8cc1ed"
        if pin.startswith("K"):
            col = "#c0cdda"
        if pin in led_pins:
            col = LED_PLUS if led_pins[pin] else LED_MINUS
        if conflict and h == hover:
            col = "#ff887b"
        elif pin == "Z" and g.start and g.wiring_circuit.supply_target(g.start) == h:
            col = "#ffe44f"
            pg.draw.circle(screen, GOLD, pt, 15, 3)
        elif g.moving_wire and h == g.start:
            col = FOAM
        elif strip(h) in targets or h == g.start or hover == h or pin == focus_pin:
            col = "#ffe44f"
        if pin in led_pins:
            draw_led_pad(screen, pt, pin, led_pins[pin], col)
            continue
        pg.draw.circle(screen, DEEP, pt, 12)
        pg.draw.circle(screen, col, pt, 11)
        label = NANO_NAMES[pin] if pin in controller_pins else pin
        name = pin_text(label)
        screen.blit(name, name.get_rect(center=pt))
        if full_nano and pin in ("V", "G"):
            power_badge(g, pin, pt)
        elif pin in controller_pins and not full_nano:
            inward = 1 if h[3] < 5 else -1
            center(c, pin, (pt[0], pt[1] + inward * 22), 13, WHITE)
    if g.start and not g.moving_wire and g.start[1] == page:
        pg.draw.circle(screen, "#e79012", point(g.start), 15, 3)
    if g.tips:
        draw_probes(g)
        if (getattr(g, "number", None) == 25 and hover and g.moving_tip is not None
                and not (g.occupied_tip(hover) or c.board_drawer_open or g.view.space or g.view.pan_button)):
            # Mark just the landing hole. The other rings show its entire electrical connection.
            landing = pg.Rect(0, 0, 24, 24)
            landing.center = point(hover)
            draw_contacts(screen, 0, ((landing, GOLD, False),), ())
    # Contacts beside M can sit one pixel from the case. Their rings belong
    # behind the instrument, including when a probe or jumper is lifted.
    for rect in meters:
        draw_meter_case(g, rect)
    if g.moving is not None:
        return draw_placement(g, preview)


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
        if (entry, exit_pin) == ("V", "E") or any(m.power == entry for m in g.circuit.blocks):
            continue  # The gate face shows the pulse through its own circuit.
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


def draw_wires(g, hovered, traced, inks, wire_focus=WireFocus()):
    """Render jumpers, highlights, destination markers and active current pulses."""
    c = g.c
    screen = c.screen
    page = g.page
    flow = g.flow if g.mode == "flow" else None
    markers = {} if traced else signal_markers(g)
    marked = g.wire_marker
    bypass = getattr(g, "checked_bypass_wire", None)
    highlight, released, shared = wire_focus.highlight, wire_focus.released, wire_focus.shared
    clip = screen.get_clip()
    if wire_focus.retractions:
        screen.set_clip(clip.clip(BOARD))
        for path in wire_focus.retractions:
            draw_retraction(screen, path, wire_focus.phase)
        screen.set_clip(clip)

    def flow_stage(item):
        """Sort energized wires above dormant ones as the demonstration advances."""
        wire = item[0]
        if wire in flow.wires:
            stage = flow.wires[wire][1]
            return stage + 1 if g.flow_phase >= stage else 0
        return 0

    originals = {}
    if g.moving_wire and (swap := g.preview_swap):
        # Route the entire preview in the same order as the eventual edit,
        # including the numbered stubs that lead to the neighboring boards.
        originals = {new: old for old, new in swap.changes.items()}
        previews = wire_paths(g.level.modules, g.slots, page, swap.apply(g.wires), getattr(g, "wire_shapes", None))
        visible = tuple(sorted(previews.items(), key=lambda pair: pair[0] in originals))
    else:
        visible = tuple(paths(g, hovered).items())
        if tool := getattr(g, "bend_tool", None):
            draft = tool.path(tool.points)
            if draft:
                visible = tuple((wire, draft if wire == tool.wire else path) for wire, path in visible)
    if flow:
        visible = tuple(sorted(visible, key=flow_stage))
    elif highlight:
        visible = tuple(sorted(visible, key=lambda pair: pair[0] in highlight))
    # A crowded build can be read one jumper at a time. The hit test still
    # uses the same route and priority, and other tools keep their own cues.
    follow = (hovered is not None and len(visible) >= 12 and g.mode == "play" and g.tips is None
              and g.moving is None and g.drag is None and g.view.pan_button is None
              and not (g.view.space or g.start or g.dock or g.alert or g.circuit.short or g.selected
                       or g.moving_wire or marked or inks or highlight or released))
    focus = follow or highlight or released or g.mode == "play" and not g.dock and (
        marked or g.selected or g.moving_wire or (inks and any(g.circuit.net(w[0]) in inks for w, _ in visible))
    )
    rim = MINT if released else GOLD
    faded = set()
    for (w, path), bridges in zip(visible, wire_crossings(tuple(path for _, path in visible)), strict=True):
        col = wire_color(g, originals.get(w, w))
        active = w in highlight or w in originals or w in (g.selected, g.moving_wire, hovered)
        node = g.circuit.net(w[0])
        connected = node in traced
        muted = focus and not (active or connected or w == marked or node in inks)
        border = GOLD if active else MINT if connected else "#6e797b"
        # In the background, a pale bridge would compete with the focused wire.
        if follow and muted:
            faded.add(w)
        else:
            for axis, x, y in bridges:
                dx, dy = BRIDGES[axis]
                pg.draw.line(screen, "#e9e6dc", (x - dx, y - dy), (x + dx, y + dy), 9 if muted else 15)
        if muted:
            col = pg.Color(col).lerp("#e9e6dc", .57)
            pg.draw.lines(screen, "#a3a7a7", False, path, 5)
            pg.draw.lines(screen, col, False, path, 3)
        elif w in originals:
            draw_dashes(screen, path, col)
        elif w == marked or w == bypass:
            # Keep the original wire color visible inside the dotted outline.
            for width, ink in ((13, "#77232a"), (9, "#ffec99"), (5, col)):
                pg.draw.lines(screen, ink, False, path, width)
            lengths = arc_lengths(tuple(path))
            for offset in range(10, int(lengths[-1]), 16):
                _, p = along(path, lengths, offset)
                pg.draw.circle(screen, "#77232a", p, 5)
                pg.draw.circle(screen, "#fff4be", p, 2)
        elif w in highlight or w in (g.selected, g.moving_wire):
            for width, ink in ((13, DEEP), (11, rim), (5, col)):
                pg.draw.lines(screen, ink, False, path, width)
        elif follow and w == hovered:
            for width, ink in ((13, DEEP), (10, GOLD), (5, col)):
                pg.draw.lines(screen, ink, False, path, width)
        elif node in inks and not (active or connected):
            for width, ink in ((11, DEEP), (9, inks[node]), (5, col)):
                pg.draw.lines(screen, ink, False, path, width)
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
        for h in w:
            if h[1] == page:
                if w in highlight:
                    pg.draw.circle(screen, DEEP, point(h), 11)
                    pg.draw.circle(screen, rim, point(h), 9)
                elif follow and w == hovered:
                    pg.draw.circle(screen, DEEP, point(h), 11)
                    pg.draw.circle(screen, GOLD, point(h), 9, 2)
                pg.draw.circle(screen, "#757f80" if muted else DEEP, point(h), 6)
                pg.draw.circle(screen, col, point(h), 4)
    if wire_focus.glints:
        screen.set_clip(clip.clip(BOARD))
        draw_contacts(screen, wire_focus.phase, (), wire_focus.glints)
        screen.set_clip(clip)
    if shared and shared[0][1] == page:
        # Show the metal inside the board, even where another jumper crosses it.
        start, end = map(point, shared)
        steps = max(1, round(pg.Vector2(start).distance_to(end) / 11))
        for step in range(1, steps):
            x, y = pg.Vector2(start).lerp(end, step / steps)
            dot = round(x) - 3, round(y) - 3
            pg.draw.rect(screen, DEEP, (*dot, 7, 7))
            pg.draw.rect(screen, rim, (dot[0] + 1, dot[1] + 1, 5, 5))
    # Mark the former ends even if the shorter wire no longer visits this board.
    for h in released:
        if h[1] == page:
            pg.draw.circle(screen, DEEP, point(h), 11, 6)
            pg.draw.circle(screen, MINT, point(h), 9, 3)
    # Let the signal remain visible at wire crossings, below the physical parts.
    if markers:
        for w, path in visible:
            if w in markers and w not in faded:
                bit, progress = markers[w]
                if w[0][1] == w[1][1] or (1 - progress) * arc_lengths(path)[-1] > 17:
                    moving_bit(screen, path, bit, progress, size=5)
    if g.mode == "play":
        g.motion.draw(g)
        show_wire_ends(g, rails=True)
    # The number stays legible even when another lead shares the same rail.
    for w, path in visible:
        if w[0][1] != w[1][1]:
            other = next(e for e in w if e[1] != page)
            if w in originals:
                old = originals[w]
                moving = next(h for h in w if h not in old)
                wire_end_rim(screen, path[-1], other, moving)
            elif w in (g.selected, g.moving_wire, marked) and g.moving_end:
                wire_end_rim(screen, path[-1], other, g.moving_end)
            elif w in highlight or w in (g.selected, g.moving_wire, hovered):
                pg.draw.circle(screen, FOAM if g.selected and w != g.selected else rim, path[-1], 14)
            face = wire_badge_face(other[1] + 1)
            screen.blit(face, face.get_rect(center=path[-1]))


BRIDGES = ((8, 0), (0, 8), (6, 6), (6, -6))


def _crosses_segment(t, det, px, py, dx, dy):
    # Use the entering direction at an internal bend. Count a through-crossing
    # once, but leave a shared tip or a wire merely touching the bend alone.
    if t == 0:
        return (px * dy - py * dx) * det > 0
    return 0 < t < det or det < t < 0


@lru_cache(maxsize=128)
def wire_crossings(routes):
    """Find where a later stroke crosses a lower one away from shared tips."""
    spans = []
    crossings = []
    for route in routes:
        bridges = set()
        edges = []
        px = py = 0
        for (x, y), (end_x, end_y) in pairwise(route):
            dx, dy = end_x - x, end_y - y
            edges.append((x, y, dx, dy, px, py))
            axis = 0 if not dy else 1 if not dx else 2 if dx * dy > 0 else 3
            for u, v, ex, ey, qx, qy in spans:
                if x == u and y == v:
                    # Two turns can cross at their shared vertex even when a pair
                    # of their arms points in opposite directions on one line.
                    # The four rays must alternate around the point.
                    if (px or py) and (qx or qy):
                        a, b = sorted((atan2(-py, -px), atan2(dy, dx)))
                        c, d = sorted((atan2(-qy, -qx), atan2(ey, ex)))
                        if a < c < b < d or c < a < d < b:
                            bridges.add((axis, x, y))
                    continue
                det = dx * ey - dy * ex
                if not det:
                    continue
                # a/det and b/det locate the intersection along each stroke.
                a = (u - x) * ey - (v - y) * ex
                b = (u - x) * dy - (v - y) * dx
                if (_crosses_segment(a, det, px, py, ex, ey)
                        and _crosses_segment(b, det, -qx, -qy, dx, dy)):
                    bridges.add((axis, round(x + a * dx / det), round(y + a * dy / det)))
            px, py = dx, dy
        spans.extend(edges)
        crossings.append(tuple(sorted(bridges)))
    return tuple(crossings)


# Four rows leave room for the live lamp monitor and the flight instructions.
INVENTORY_PAGE = 8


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
                len(part.pins), len(part.supply),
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


def fault_part(g):
    """Find the marked terminal's owner or the first missing required component."""
    h = g.marked_hole
    if h is not None:
        return next((i for i, m in enumerate(g.level.modules)
                     if any(g.pins.get(pin) == h for pin in m.terminals)), None)
    if g.installing:
        return next(i for i, m in enumerate(g.level.modules) if g.level.required(m) and g.slots[i] is None)


def card_members(g, i):
    """Get the individual component indices represented by this part's card."""
    return inventory_groups(g)[card_index(g, i)]


def placed_copies(g, i):
    """Find the mounted instances of a card, including ones on other boards."""
    return tuple(j for j in card_members(g, i) if g.slots[j] is not None)


def next_copy(g, copies):
    """The card preview and the actual jump must point to the same physical part."""
    if copies:
        last = g.view.framed
        return copies[(copies.index(last) + 1) % len(copies) if last in copies else 0]


def destination(g, copies, target, verb):
    """Name the specific copy by its board and actual pin labels."""
    number = f" {copies.index(target) + 1}/{len(copies)}" if len(copies) > 1 else ""
    pins = g.level.modules[target].terminals
    page = bay(g.slots[target])[0] + 1
    labels = "Pins 1–8" if len(pins) == 8 else " ".join(pins)
    return f"{verb}{number} · B{page} · {labels}"


class CardChoice(NamedTuple):
    rect: pg.Rect
    action: str
    note: str
    target: int | None = None
    pin: str | None = None

    @property
    def paused(self):
        return self.action == "Paused"


def card_pause(g, count, remaining):
    """Keep a held contact or piece intact when the card has no available action."""
    if g.start or g.tips is not None:
        if remaining == count or not g.can_frame:
            return "Finish the wire first." if g.start else "Return to wiring first."
    if g.mode == "play" and count > 1 and not remaining and not g.can_frame:
        return "Place the current part first." if g.moving is not None else "Finish the wire edit first."


def campaign_card(g, i, pos):
    """A hand holding a lead can find installed parts without changing stock."""
    rect = card(g, i)
    copies = placed_copies(g, i)
    memory = memory_at(g, pos) if rect.collidepoint(pos) else None
    target = memory[0] if memory else next_copy(g, copies)
    if target is not None and target in copies and g.can_frame:
        if memory:
            pin = memory[1]
            role = "next" if pin == g.level.modules[target].pins[0] else "stored"
            page = bay(g.slots[target])[0] + 1
            return CardChoice(rect, "Find", f"Find {pin} · B{page} · {role}", target, pin)
        if card_finds_part(g, i):
            return CardChoice(rect, "Find", destination(g, copies, target, "Find"), target)
        action = "Move" if len(card_members(g, i)) == 1 else "Place"
        return CardChoice(rect, action, destination(g, copies, target, "F zoom"), target)
    count = len(card_members(g, i))
    remaining = count if memory and target not in copies else count - len(copies)
    if tip := card_pause(g, count, remaining):
        return CardChoice(rect, "Paused", tip)
    if count == 1 and copies:
        return CardChoice(rect, "Move", "")
    return CardChoice(rect, "Place", "")


def card_finds_part(g, i):
    """Locate a part on another board before editing, or follow a card during wiring or measurement."""
    if not g.can_frame:
        return False
    copies = card_members(g, i)
    if g.start or g.tips is not None:
        return any(g.slots[j] is not None for j in copies)
    if len(copies) == 1:
        return g.slots[i] is not None and not on_page(g.slots[i], g.page)
    return all(g.slots[j] is not None for j in copies)


def search_prompt(g):
    """Offer a search only when the player has something to find."""
    if any(slot is not None for slot in g.slots):
        return "Click a placed card to find its pins."
    if g.start:
        return "Finish the wire before placing parts."
    if g.moving_tip is not None:
        return "Place the probe before adding parts."
    return "Return to wiring before placing parts."


def card_prompt(g, prompt):
    """Name the board and pins of the selected copy without obscuring its artwork."""
    if not g.can_frame:
        return prompt
    if LIBRARY.collidepoint(g.pointer) and (focus := memory_at(g, g.pointer)):
        i, pin = focus
        d, q = g.level.modules[i].pins
        if g.slots[i] is None:
            action = card_pause(g, 1, 1) or "Click to place"
            return f"D flip-flop  ·  {d} {q}  ·  {action}"
        role = "next" if pin == d else "stored"
        return f"B{bay(g.slots[i])[0] + 1}   ·   {pin} {role}   ·   Click to zoom"
    i = card_at(g, g.pointer)
    if i is not None:
        choice = campaign_card(g, i, g.pointer)
        if choice.note:
            # Extra chips can have five long labels, including G12a and G12b.
            if font(14).size(choice.note)[0] > 296:
                return choice.note.replace(" · ", " ").replace("F zoom", "F")
            return choice.note
    if g.start or g.tips is not None:
        return search_prompt(g)
    return prompt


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
    if g.level.open_gates or getattr(g, "number", None) == 45:
        position %= INVENTORY_PAGE
        return pg.Rect(952 + 151 * (position % 2), 88 + 44 * (position // 2), 146, 42)
    count = len(inventory_groups(g))
    # Leave space for the flag counter, Nano headers and memory predictions.
    readings = getattr(g, "number", None) in (10, *COVE, *SINGLE_MEMORY)
    if (count == 4 and not readings) or (count == 3 and "W" in g.level.pins):
        # The mixer needs its own space for both the trace and the scope legend.
        return pg.Rect(954, 89 + position * 53, 294, 49)
    if count < 4:
        return pg.Rect(954, 93 + position * 66, 294, 59)
    return pg.Rect(952 + 151 * (position % 2), 88 + 50 * (position // 2), 146, 46)


def card_at(g, pos):
    """Identify an inventory item at the given screen position."""
    if g.inspected_gate is not None:
        return None
    return next((i for i in visible_cards(g) if card(g, i).collidepoint(pos)), None)


def memory_columns(g, i):
    """Keep one column per register, in the same order as the lamps."""
    if g.level.modules[i].label != "D flip-flop":
        return
    copies = card_members(g, i)
    if getattr(g, "number", None) in SINGLE_MEMORY:
        rect = card(g, i)
        yield i, pg.Rect(rect.right - 59, rect.y + 2, 56, rect.h - 4)
        return
    if len(copies) != 2:
        return
    rect = card(g, i)
    for index, part in enumerate(sorted(copies, key=lambda j: g.level.modules[j].pins[-1], reverse=True)):
        yield part, pg.Rect(rect.right - 93 + index * 46, rect.y + 2, 44, rect.h - 4)


def memory_at(g, pos):
    """Locate a specific D or Q under the pointer on the board or its card."""
    if ("Q1" not in g.bits and getattr(g, "number", None) not in SINGLE_MEMORY) or not g.can_frame:
        return
    if BOARD.collidepoint(pos):
        h = contact(pos, g.page)
        if h:
            return next(((j, pin) for j, part in enumerate(g.level.modules) if part.label == "D flip-flop"
                         for pin in part.pins if g.pins.get(pin) == h), None)
        return
    if not LIBRARY.collidepoint(pos):
        return
    i = card_at(g, pos)
    if i is not None:
        for j, rect in memory_columns(g, i):
            if rect.collidepoint(pos):
                return j, g.level.modules[j].pins[int(pos[1] >= rect.centery)]


def station_at(g, pos):
    """Link only the visible readings to their own board, strip and pin."""
    if getattr(g, "number", None) in STATION_PINS and LIBRARY.collidepoint(pos):
        return station_target(g, pos, library_bottom(g))


def signal_at(g, pos):
    """Resolve the specific physical part and signal behind a shared card or readout."""
    if target := station_at(g, pos):
        return target.owner
    return memory_at(g, pos) or relay_at(g, pos)


def draw_memory_card(g, i, area, remaining, marked):
    """Put the next bit above the stored bit. Each column finds its own chip."""
    c = g.c
    single = getattr(g, "number", None) in SINGLE_MEMORY
    x = area.left + (43 if single else 27)
    levels = g.live.levels if g.live and not g.circuit.short else {}
    y = area.centery - 8
    if single:
        values = tuple(levels.get(p) for p in g.level.modules[i].pins) if not remaining else (None, None)
        saved = None if remaining else g.bits[g.level.modules[i].pins[1]]
        storage_cell(c.screen, (x, y), (x - 26, y), (x + 26, y), values, None, saved=saved)
        name = "D flip-flop"
    else:
        image = pg.transform.scale_by(symbol("DFF"), 2)
        c.screen.blit(image, image.get_rect(center=(x, y)))
        name = f"DFF×{remaining}" if remaining else "DFF"
    center(c, name, (x, area.centery + 11), 14, FOAM)
    focus = memory_at(g, g.pointer)
    for j, rect in memory_columns(g, i):
        placed = g.slots[j] is not None
        selected = j == focus[0] if focus else j in (g.moving, marked, g.view.framed)
        c.box(rect, DEEP if placed else TILE, GOLD if selected else MINT if placed else EDGE)
        for pin, y in zip(g.level.modules[j].pins, (rect.centery - 9, rect.centery + 9), strict=True):
            value = g.bits.get(pin, levels.get(pin)) if placed else None
            active = focus and focus[1] == pin
            center(c, pin, (rect.left + 14, y), 14, GOLD if active else WHITE if placed else FOAM)
            bit = str(value) if value is not None else "?" if placed else "–"
            center(c, bit, (rect.right - 10, y), 15, TRACE[value])


def lamp_at(g):
    """Link a lamp's card, mounted body and readout for highlighting and close-ups."""
    if g.mode != "play" or g.dock or g.moving is not None or g.start or g.tips is not None:
        return None
    if path := lamp_path_at(g, g.pointer):
        return path.lamp
    if (lamp := pair_lamp_at(g, g.pointer)) is not None:
        return lamp
    if (focus := signal_at(g, g.pointer)) and not g.circuit.short and focus[1] in g.pins:
        # Follow the real connection, even with crossed leads or a resistor before the lamp.
        node = g.circuit.nodes[focus[1]]
        return next((j for j, m in enumerate(g.level.modules)
                     if m.led and m in g.circuit.parts and g.circuit.led_source(m.pins) == node), None)
    if BOARD.collidepoint(g.pointer):
        i = part_at(g, g.pointer)
    elif LIBRARY.collidepoint(g.pointer):
        i = card_at(g, g.pointer)
        if i is None:
            bottom = 88 if g.inspected_gate is not None else library_bottom(g)
            area = monitor_area(g, bottom)
            if area and area.collidepoint(g.pointer):
                if pair_window(g):
                    return None  # The arrow between the two pictures is not a lamp.
                lamps = scene_lamps(g.level, g.number)
                for j, m in enumerate(lamps):
                    rect = pump_cell(area) if g.number == 16 else lamp_cell(area, len(lamps), j)
                    if rect.collidepoint(g.pointer):
                        return g.level.modules.index(m)
    else:
        return None
    if i is not None and g.level.modules[i].fixture:
        return i


def icon_position(g, i):
    """Find the center of the part illustration within its inventory card."""
    rect = card(g, i)
    return rect.x + (29 if rect.width < 200 else 57), rect.centery


def library_bottom(g):
    return max((card(g, j).bottom for j in visible_cards(g)), default=88)


def inventory_cards(g, lamp=None):
    """Draw the available parts and return the bottom of the last card."""
    c = g.c
    c.text("Parts library", 956, 32, 15, MINT, True)
    if g.installing and g.dock:
        c.button((1120, 26, 126, 34), "Skip setup", g.dock.skip_setup)
    elif g.installing:
        c.button((1120, 26, 126, 34), "Place all", g.place_all, MINT, INK,
                 picture="pause" if g.placement_paused else None, muted=g.placement_paused)
    elif all(slot is not None for slot in g.slots):
        c.text("All placed", 1156, 34, 15, MINT)
    prompt = ""
    if not g.installing:
        if getattr(g, "number", None) in SINGLE_MEMORY and g.can_frame:
            prompt = "Click D0 or Q0 to find the chip."
        elif getattr(g, "number", None) in PAIRED and g.can_frame:
            prompt = "Click a bit or lamp to zoom." if pair_window(g) else "Click D or Q to find that chip."
        elif "Q0" in g.bits:
            prompt = "Hover over a gate or DFF to see inside."
        elif g.can_frame and lamp_paths(g):
            prompt = "Click a signal or a lamp to zoom in."
        elif g.can_frame and launch_cells(g):
            prompt = "Point at O, N or P below to trace it."
        elif g.can_frame and grove_cells(g):
            prompt = "Click a reading to find that gate."
        elif g.can_frame and nano_cells(g):
            prompt = "Click a reading to find its pin."
        elif g.can_frame and (cells := relay_cells(g)):
            prompt = "Point at a reading to trace its pin."
            if g.alert and g.indication and missing_link(g, cells):
                prompt = "No link. Point at an input to trace it."
        elif any(m.enable for m in g.circuit.blocks):
            prompt = "Hover over NOT or any of its pins."
        elif any(m.op in SWITCHES for m in g.circuit.blocks):
            prompt = "Hover over a gate or pin to see inside."
        elif getattr(g, "number", None) == 26:
            prompt = "A gold lock means the button is held."
    if g.tips is not None:
        prompt = "Use a separate hole for each probe."
    if getattr(g, "number", None) in STATION_PINS and g.can_frame and not g.circuit.short:
        if g.tips:
            prompt = "Click a reading to find its probe."
        elif not g.installing:
            prompt = "Click a reading to find its pin."
    elif "Q1" in g.bits and g.moving is not None and (part := g.placement_part(g.moving)).label == "D flip-flop":
        prompt = f"Place {part.pins[0]} and {part.pins[1]}   ·   Esc cancels"
    elif g.level.open_gates and g.moving is not None and (part := g.placement_part(g.moving)).op:
        prompt = f"Placing {part.op}   •   Out {part.pins[-1]}   •   Esc cancels"
    prompt = card_prompt(g, prompt)
    if target := station_at(g, g.pointer):
        prompt = f"{target.label}  ·  {address(target.hole)}  ·  Click or F"
    elif relay := relay_at(g, g.pointer):
        j, pin = relay
        page = bay(g.slots[j])[0] + 1
        m = g.level.modules[j]
        if m.led:
            reading = f"{fixture_name(m)} · {' '.join(m.pins)}"
        elif m.is_button:
            reading = f"Button {pin}"
        elif m.is_controller:
            reading = f"Nano {NANO_NAMES[pin]} ({pin})"
        else:
            reading = f"{m.op} output {pin}" if pin == m.pins[-1] else f"{pin} · {source_caption(g.circuit, pin)}"
        prompt = f"B{page}  ·  {reading}  ·  Click to zoom"
    elif (lamp is not None and g.can_frame and g.slots[lamp] is not None
            and LIBRARY.collidepoint(g.pointer) and card_at(g, g.pointer) is None):
        pins = " ".join(g.level.modules[lamp].pins)
        prompt = f"B{bay(g.slots[lamp])[0] + 1}  ·  {pins}  ·  F to zoom"
    if prompt:
        c.text(prompt, 955, 64, 15 if font(15).size(prompt)[0] <= 296 else 14, FOAM, width=296)
    marked = fault_part(g) if g.alert and g.indication and not g.start and g.moving is None else None
    for i in visible_cards(g):
        m = g.level.modules[i]
        rect = card(g, i)
        small = rect.width < 200
        copies = card_members(g, i)
        remaining = sum(g.slots[j] is None for j in copies)
        active = i == lamp or g.moving in copies or marked in copies or rect.collidepoint(g.pointer)
        placed = remaining == 0
        memory = m.label == "D flip-flop" and (len(copies) == 2 or getattr(g, "number", None) in SINGLE_MEMORY)
        bay_width = 56 if small else 110
        if memory:
            bay_width = 84 if len(copies) == 1 else 54
        elif small and m.fixture:
            bay_width = 46
        paused = bool(card_pause(g, len(copies), remaining))
        lift = part_tile(c, rect, bay_width, active=active, mounted=placed, paused=paused)
        if memory:
            draw_memory_card(g, i, rect, remaining, marked)
            if paused:
                pause_mark(c, rect)
            continue
        image = icon(g, m, 1 if small else 2)
        sprite = image.get_rect(center=icon_position(g, i))
        sprite.y += max(lift, min(0, rect.top + 3 - sprite.y))
        c.screen.blit(image, sprite)
        label = (
            m.label.replace("Closed switch", "Switch")
            .replace("MCU • ", "Nano ")
            .replace("Wave source", "Wave")
        )
        left = rect.x + (57 if small else 111)
        if small and m.is_controller and g.level.programmable:
            label = "Nano MCU"
        elif m.fixture:
            label = fixture_name(m)
            if small:
                # Objective art only uses the central 27 pixels of the sprite.
                left = rect.x + 48
        elif m.ohms:
            if m.ohms >= 1000:
                label = f"{m.ohms / 1000:g} kΩ"
            if m.optional:
                label += " spare"
            elif not small:
                label += " resistor"
        c.text(label, left, rect.y + (3 if small else 5), 14 if small else 17, WHITE, width=rect.right - left - 3)
        if placed and m.label == "D flip-flop" and g.live and not g.circuit.short:
            detail = "   ".join(f"{pin} {g.live.levels.get(pin, '?')}" for pin in m.pins)
        elif len(copies) > 1:
            detail = f"{len(copies)} placed" if placed else f"{remaining}/{len(copies)} left"
        elif m.op and not m.is_controller and small:
            # The full input and supply list is available on hover.
            inputs = " ".join(m.pins[:-1])
            detail = f"{inputs} > {m.pins[-1]}"
            if font(14).size(detail)[0] > rect.right - left - 3:
                detail = f"Out {m.pins[-1]}"
        else:
            detail = "Pins 1–8" if len(m.pins) == 8 else " ".join(m.terminals)
            if m.fixture:
                detail += (" " + m.label.removesuffix(" LED")) if small else ("  " + m.label)
        c.text(
            detail,
            left,
            rect.y + (rect.h - 22 if small else 26 if rect.h < 50 else 31),
            14,
            FOAM,
            width=rect.right - left - 1,
        )
        if paused:
            pause_mark(c, rect)
        elif placed:
            placed_tick(c, rect)
            if len(copies) == 1:
                page = f"B{bay(g.slots[i])[0] + 1}"
                if not small:
                    c.text(page, rect.right - 34, rect.y + (25 if rect.h < 50 else 30), 14, MINT)
                elif g.pages > 1:
                    x = rect.right - font(14).size(page)[0] - 5
                    if left + font(14).size(label)[0] + 4 <= x:
                        c.text(page, x, rect.y + 5, 14, MINT)
    return library_bottom(g)


def inventory(g, lamp=None):
    """Retain the live lamp monitor below chip diagrams, even with extra parts."""
    c = g.c
    c.box(LIBRARY, SEA, EDGE)
    groups = inventory_groups(g)
    bottom = inventory_cards(g, lamp) if g.inspected_gate is None else 88
    if "W" in g.level.pins:
        # The live scope replaces the objective window and the return-part tip.
        return
    if not g.dock:
        pad = contact(g.pointer, g.page) if g.number in COVE and BOARD.collidepoint(g.pointer) else None
        monitor(g, bottom, g.level.modules[lamp] if lamp is not None else None, pad)
    if g.level.open_gates:
        highlight = g.alert and g.indication and g.marked_case and not g.circuit.blocks
        c.button((954, 357, 114, 32), "Add gate [G]", g.gates, GOLD if highlight else MINT, INK)
        if len(groups) > INVENTORY_PAGE:
            last = (len(groups) - 1) // INVENTORY_PAGE + 1
            c.button((1076, 357, 31, 32), "<", partial(g.turn_inventory, -1))
            center(c, f"{g.inventory_page + 1}/{last}", (1158, 373), 15, FOAM)
            c.button((1215, 357, 31, 32), ">", partial(g.turn_inventory, 1))
    elif g.level.programmable:
        highlight = g.alert and g.indication and g.circuit.program_fault
        c.button((954, 358, 292, 32), f"Program MCU  [P]   ·   {g.program}", g.firmware, GOLD if highlight else MINT, INK)
    elif g.tips is not None and g.number in STATION_PINS and not g.circuit.short and not g.installing:
        pins = " and ".join(STATION_PINS[g.number])
        c.text(f"Click the picture to find {pins}.", 955, 367, 15, FOAM)
    elif g.tips is not None:
        note = "Right-click to cancel the move." if g.moving_tip is not None else "Right-click the board to clear tips."
        c.text(note, 955, 367, 15, FOAM)
