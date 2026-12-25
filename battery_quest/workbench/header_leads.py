"""Bring a controller jumper out of its header before turning across the board."""

from functools import lru_cache
from itertools import pairwise

import pygame as pg

from battery_quest.common.wiring import BOARDS, LOGIC, MODULES, art_of


def package(b, end):
    if end[0] != "pin":
        return None
    ref = end[1]
    art = art_of(b.board[ref])
    if art in BOARDS or art in LOGIC or (art in MODULES and not b.layout.turns.get(ref, 0) % 2):
        return tuple(b.rect(ref))


def simplify(points):
    """Keep only corners and endpoints, including for contacts sharing a row."""
    path = []
    for point in points:
        if path and point == path[-1]:
            continue
        if len(path) >= 2:
            a, b = path[-2:]
            if a[0] == b[0] == point[0] or a[1] == b[1] == point[1]:
                path.pop()
        if not path or point != path[-1]:
            path.append(point)
    return tuple(path) if len(path) > 1 else None


def border(rect, side):
    return rect.bottom if side > 0 else rect.top


@lru_cache(maxsize=1024)
def bends(start, stop, source, target, limits):
    """Use staggered exits so adjacent signal wires remain individually visible."""
    x, y = start
    tx, ty = stop
    body = pg.Rect(source)
    face = 1 if y > body.centery else -1
    edge = border(body, face)
    if not target and (ty - y) * face > 0:
        # A normal bend starts nine pixels before halfway. Clear the header
        # by at least fourteen pixels before letting that diagonal begin.
        if tx == x or abs(ty - y) >= 46:
            return None  # The normal bend already leaves this header on the correct side.
        near = edge + face * 4
        return simplify([start, (x, near), (tx, near), stop])
    # A lane depends on the physical pad, never on the order of drawing the wires.
    right = tx >= body.right or (tx >= body.left and x + tx >= 2 * body.centerx)
    distance = body.right - x if right else x - body.left
    inner = (distance // 20) % 2
    out = edge + face * (4 if inner else 20)
    obstacles = [body]
    if target:
        other = pg.Rect(target)
        side = 1 if ty > other.centery else -1
        if other == body and face == side:
            out = edge + face * 4
            return simplify([start, (x, out), (tx, out), stop])
        # Approach a second header from its exposed side, with space for adjacent pins.
        rank = (tx - other.left if right else other.right - tx) // 20
        into = border(other, side) + side * (4 + 6 * ((rank + 1) // 2 % 3))
        if other != body:
            obstacles.append(other)
    elif body.left <= tx < body.right:
        if body.top <= ty < body.bottom:
            return None  # A pre-existing wire under a newly placed part.
        into = border(body, -face) - face * 4
    else:
        into = ty

    # Prefer the shorter side of the package. With two parts, test both edges
    # of each so the vertical leg never needs to run through the second header.
    candidates = []
    offset = 6 if inner else 26
    for rect in obstacles:
        candidates.extend((rect.left - offset, rect.right + offset, rect.left - 5, rect.right + 5))
    if not target:
        candidates.insert(0, tx)
    elif body.right <= other.left or other.right <= body.left:
        candidates.append((max(body.left, other.left) + min(body.right, other.right)) // 2)

    def cost(mx):
        run = ((x, out), (mx, out), (mx, into), (tx, into))
        cuts = sum(bool(rect.clipline(a, b)) for rect in obstacles for a, b in pairwise(run))
        return cuts, abs(x - mx) + abs(tx - mx)

    # Wide boards can put a USB connector within a few pixels of the frame.
    left, right_edge = limits
    mid = min((k for k in candidates if left + 3 <= k <= right_edge - 4), key=cost, default=tx)
    path = [start]
    if not inner and abs(mid - x) >= 20:
        # Turn into the half-pitch gap before reaching the first spare hole.
        along = x + (10 if mid > x else -10)
        near = edge + face * 4
        path.extend(((x, near), (along, near), (along, out)))
    else:
        path.append((x, out))
    return simplify([*path, (mid, out), (mid, into), (tx, into), stop])


def header_route(b, wire, points):
    for i, end in enumerate(wire):
        if end[0] == "pin" and art_of(b.board[end[1]]) in BOARDS:
            panels = [b.panels[b.end_hole(e)[1]] for e in wire]
            bounds = panels[0].union(panels[1])
            path = bends(points[i], points[1 - i], package(b, end), package(b, wire[1 - i]),
                         (bounds.left, bounds.right))
            if path:
                return list(reversed(path)) if i else list(path)
            break
