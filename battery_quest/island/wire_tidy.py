"""Shorten real jumpers by moving their plugs along the same metal strips."""

from collections import defaultdict
from itertools import pairwise, product

import pygame as pg

from battery_quest.common.wiring import hole, normalized_wire, strip
from battery_quest.island import island_board as board
from battery_quest.island.island_wire_layout import TRACK_SPACING, WireTraffic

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
        turns += len(path) - 2
        for a, b in pairwise(path):
            length += abs(a[0] - b[0]) + abs(a[1] - b[1])
            penalty += traffic.cost(a, b)
        traffic.add(path, badge=wire[0][1] != wire[1][1])
    crossings = sum(map(len, board.wire_crossings(tuple(routes.values()))))
    return length, turns, crossings, penalty


def compact(g):
    """Keep every jumper on exactly the same pair of strips, in its original order."""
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
        if a[1] == b[1] and strip(a) != strip(b):
            # Keep the original plug when moving it saves only one column.
            x, y = min(product(options(a), options(b)), key=lambda pair:
                       placement_cost(layout, *pair) + PITCH * ((pair[0] != a) + (pair[1] != b)))
            reserved.update((x, y))
            wire = normalized_wire(x, y)
        proposed[wire] = ink
        routes.append((wire, board.next_wire_path(wire, page, layout, tuple(routes))))

    if proposed == g.wires:
        return g.wires
    old = board.wire_paths(g.level.modules, g.slots, page, g.wires)
    length, turns, crossings, traffic = route_cost(old)
    shorter, bends, bridges, overlap = route_cost(dict(routes))
    if shorter < length and bends <= turns and bridges <= crossings and overlap <= traffic:
        return proposed
    return g.wires
