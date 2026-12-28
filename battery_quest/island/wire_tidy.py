"""Shorten real jumpers by moving their plugs along the same metal strips."""

from collections import defaultdict
from itertools import pairwise, product
from math import dist

import pygame as pg

from battery_quest.common.wiring import hole, normalized_wire, strip
from battery_quest.island import island_board as board
from battery_quest.island.island_wire_layout import TRACK_SPACING, WireTraffic, lane_path

PITCH = 25  # One column on the game board.


def placement_cost(layout, a, b):
    """Prefer short spans and one straight drop from a rail beside a part."""
    (x, y), (u, v) = board.point(a), board.point(b)
    length = abs(x - u) + abs(y - v)
    if strip(a)[0] == strip(b)[0]:
        return length + (PITCH if x != u and y != v else 0)
    if strip(b)[0] == "bus":
        x, y, u, v = u, v, x, y
    # A rail hole immediately above a large chip can force the wire all
    # the way around it. Allow a detour of up to eight columns for a clear aisle.
    if layout.covered((x, v)) or not layout.straight_clear((x, y), (x, v)):
        return length + 8 * PITCH
    return length + (18 if x != u else 0)


def route_cost(routes):
    """Compare the actual paths, including crossings and shared tracks."""
    length = turns = penalty = 0
    traffic = WireTraffic()
    for wire, path in routes.items():
        length += sum(dist(a, b) for a, b in pairwise(path))
        planned = lane_path(path)
        turns += len(planned) - 2
        for a, b in pairwise(planned):
            penalty += traffic.cost(a, b)
        traffic.add(path, badge=wire[0][1] != wire[1][1])
    crossings = sum(map(len, board.wire_crossings(tuple(routes.values()))))
    return length, turns, crossings, penalty


def covered_plugs(g, routes):
    """Track each false junction by visible wire order and physical socket."""
    plugs = {h: board.point(h) for wire in routes for h in wire if h[1] == g.page}
    return {
        (index, h)
        for index, (wire, path) in enumerate(routes.items())
        for h, pos in plugs.items()
        if h not in wire and (
            board.badge_at(g, wire, pos, path)
            or any(board.near_segment(pos, a, b) for a, b in pairwise(path))
        )
    }


def _proposal(g, old, keep):
    """Keep the first visible leads in place and tuck the remaining ones around them."""
    page = g.page
    layout = board.wire_layout(g.level.modules, g.slots, page)
    fixtures = board.fixture_areas(board.page_parts(g.level.modules, g.slots, page))
    reserved = set(g.pins.values())
    reserved.update(h for wire in g.wires for h in wire)
    sockets = defaultdict(list)
    for _, _, col, row in board.CONTACTS:
        h = hole(page, col, row)
        pos = board.point(h)
        if h not in reserved and not layout.covered(pos) and not any(r.collidepoint(pos) for r in fixtures.values()):
            sockets[strip(h)].append(h)

    proposed = {}
    routes = []
    shaped = {wire for wire, _ in getattr(g, "wire_shapes", {})}

    def options(h):
        # Leave room for a visible gap around the plug. A genuine shared
        # endpoint can stay connected, even when every other hole is taken.
        clear = []
        for other in [h, *sockets[strip(h)]]:
            if other != h and other in reserved:
                continue
            pos = board.point(other)
            gap = pg.Rect(pos, (1, 1)).inflate(2 * TRACK_SPACING, 2 * TRACK_SPACING)
            for earlier, path in routes:
                if other in earlier:
                    continue
                if board.badge_at(g, earlier, pos, path) or any(gap.clipline(a, b) for a, b in pairwise(path)):
                    break
            else:
                clear.append(other)
        return clear or [h]

    for wire, ink in g.wires.items():
        a, b = wire
        if page not in (a[1], b[1]):
            proposed[wire] = ink
            continue
        if wire in shaped or len(routes) < keep:
            proposed[wire] = ink
            routes.append((wire, old[wire]))
            continue
        if a[1] == b[1] and strip(a) != strip(b):
            # Keep the original plug when moving it saves only one column.
            x, y = min(product(options(a), options(b)), key=lambda pair:
                       placement_cost(layout, *pair) + PITCH * ((pair[0] != a) + (pair[1] != b)))
            reserved.update((x, y))
            wire = normalized_wire(x, y)
        proposed[wire] = ink
        routes.append((wire, board.next_wire_path(wire, page, layout, tuple(routes))))

    return proposed, dict(routes)


def compact(g):
    """Keep every jumper on exactly the same pair of strips, in its original order."""
    shapes = getattr(g, "wire_shapes", None)
    old = board.wire_paths(g.level.modules, g.slots, g.page, g.wires, shapes)
    # A change in nearby traffic can hide a bend even if its own plugs stay put.
    visible_bends = [
        (wire, bend)
        for (wire, page), bends in (shapes or {}).items()
        if page == g.page and wire in old
        for bend in bends
        if bend in old[wire]
    ]
    length, turns, crossings, traffic = route_cost(old)
    # Moving an early lead can force every later one to detour. If that happens,
    # make one smaller attempt with the first half of the routes held steady.
    keep = len(old) // 2
    for fixed in (0, keep):
        proposed, new = _proposal(g, old, fixed)
        if proposed == g.wires:
            break
        if shapes:
            new = board.wire_paths(g.level.modules, g.slots, g.page, proposed, shapes)
        shorter, bends, bridges, overlap = route_cost(new)
        # A later plug can land under an earlier wire even if the whole board
        # has fewer crossings. Never trade one hidden plug for a different one.
        if (shorter < length and bends <= turns and bridges <= crossings and overlap <= traffic
                and all(bend in new[wire] for wire, bend in visible_bends)
                and covered_plugs(g, new) <= covered_plugs(g, old)):
            return proposed
        if tuple(old)[:keep] == tuple(new)[:keep]:
            break
    return g.wires
