"""Find a visible cable path around the occupied area of a breadboard."""

from functools import cached_property, lru_cache
from heapq import heappop, heappush
from itertools import pairwise
from math import dist, inf

import pygame as pg

WIRE_CLEARANCE = 8
BADGE_CLEARANCE = 15


class WireLayout:
    """Keep wire strokes and off-board badges clear of cases and labeled pins."""

    def __init__(self, board, footprints, header_pins=()):
        self.header_pins = header_pins
        self.bounds = board.inflate(-20, -20)
        self.badge_bounds = board.inflate(-2 * BADGE_CLEARANCE, -2 * BADGE_CLEARANCE)
        self.blocks = tuple(rect.inflate(2 * WIRE_CLEARANCE, 2 * WIRE_CLEARANCE) for rect in footprints)
        self.badge_blocks = tuple(rect.inflate(2 * BADGE_CLEARANCE, 2 * BADGE_CLEARANCE) for rect in footprints)

    def clear(self, path):
        """Allow a wire to meet a covered socket at either end."""
        xs, ys = zip(*path)
        span = pg.Rect(min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1)
        for rect in self.blocks:
            if not rect.colliderect(span):
                continue
            first, last = 0, len(path)
            while first < last and rect.collidepoint(path[first]):
                first += 1
            while last > first and rect.collidepoint(path[last - 1]):
                last -= 1
            if any(rect.clipline(a, b) for a, b in pairwise(path[first:last])):
                return False
        return True

    @lru_cache(maxsize=8192)
    def straight_clear(self, start, end):
        """Check a single edge while allowing it to leave either terminal."""
        for rect in self.blocks:
            if rect.clipline(start, end) and not (rect.collidepoint(start) or rect.collidepoint(end)):
                return False
        return True

    def badge_fits(self, pos):
        """Leave room for the badge, including its selection outline."""
        return self.badge_bounds.collidepoint(pos) and not any(
            rect.collidepoint(pos) for rect in self.badge_blocks
        )

    @cached_property
    def header_exits(self):
        """Let a wire leave from the exposed side of the mounted board's header."""
        exits = {}
        for pin, direction in self.header_pins:
            x, y = pin
            options = (
                (x + offset, y + direction * length)
                for length in (23, 31, 40)
                for offset in (0, -9, 9, -17, 17)
            )
            exits[pin] = next((
                end for end in options
                if self.bounds.collidepoint(end)
                and not any(rect.collidepoint(end) for rect in self.blocks)
                and self.straight_clear(pin, end)
            ), pin)
        return exits

    @cached_property
    def corners(self):
        """Use the exposed corners of the padded rectangles as possible turns."""
        candidates = dict.fromkeys(
            (x, y)
            for rect in self.blocks
            for x in (rect.left - 3, rect.right + 2)
            for y in (rect.top - 3, rect.bottom + 2)
        )
        return tuple(
            point for point in candidates
            if self.bounds.collidepoint(point) and not any(rect.collidepoint(point) for rect in self.blocks)
        )

    def detour(self, start, end):
        """Find the shortest unobstructed route through the available turns."""
        vertices = (end, *self.corners)
        queue = [(dist(start, end), 0, start)]
        distances = {start: 0}
        parent = {}
        while queue:
            _, distance, point = heappop(queue)
            if distance != distances[point]:
                continue
            if point == end:
                path = [end]
                while path[-1] != start:
                    path.append(parent[path[-1]])
                return self.round_bends(tuple(reversed(path)))
            for target in vertices:
                length = distance + dist(point, target)
                if length >= distances.get(target, inf):
                    continue
                if self.straight_clear(point, target):
                    distances[target] = length
                    parent[target] = point
                    heappush(queue, (length + dist(target, end), length, target))
                    if target == end:
                        break
        return None

    def round_bends(self, path):
        """Soften the turns when the curve still has enough clearance."""
        rounded = [path[0]]
        for previous, corner, following in zip(path, path[1:], path[2:]):
            pivot = pg.Vector2(corner)
            before = pivot.lerp(previous, min(0.3, 12 / dist(corner, previous)))
            after = pivot.lerp(following, min(0.3, 12 / dist(corner, following)))
            for t in (0, 0.25, 0.5, 0.75, 1):
                point = before.lerp(pivot, t).lerp(pivot.lerp(after, t), t)
                rounded.append((round(point.x), round(point.y)))
        rounded.append(path[-1])
        return tuple(rounded) if self.clear(rounded) else path
