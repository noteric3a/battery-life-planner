"""Route breadboard jumpers through the gaps between components and other wires."""

from collections import defaultdict
from functools import cached_property, lru_cache
from heapq import heappop, heappush
from itertools import count, pairwise
from math import inf

import pygame as pg

WIRE_CLEARANCE = 6
BADGE_CLEARANCE = 15
TRACK_SPACING = 10


def corners(points):
    """Keep the endpoints and turns of an orthogonal path."""
    path = [points[0]]
    for previous, point, following in zip(points, points[1:], points[2:]):
        if point != previous and not any(
            previous[axis] == point[axis] == following[axis] for axis in (0, 1)
        ):
            path.append(point)
    if points[-1] != path[-1]:
        path.append(points[-1])
    return tuple(path)


def segment(a, b):
    """Describe a straight segment as its axis, track and interval."""
    axis = int(a[0] == b[0])
    low, high = sorted((a[axis], b[axis]))
    return axis, a[1 - axis], low, high


class WireTraffic:
    """Reserve the routes of previously placed jumpers, within this board only."""

    def __init__(self):
        self.tracks = (defaultdict(list), defaultdict(list))
        self.badges = []

    def add(self, path, *, badge=False):
        """Make the next jumper prefer its own lane and badge position."""
        for a, b in pairwise(path):
            axis, track, low, high = segment(a, b)
            self.tracks[axis][track].append((low, high))
        if badge:
            size = BADGE_CLEARANCE * 2
            box = pg.Rect(0, 0, size, size)
            box.center = path[-1]
            self.badges.append(box)

    def cost(self, a, b):
        """Penalize sharing a lane more than crossing it at a right angle."""
        axis, track, low, high = segment(a, b)
        penalty = 0
        for nearby in range(track - TRACK_SPACING + 1, track + TRACK_SPACING):
            for start, end in self.tracks[axis].get(nearby, ()):
                overlap = min(high, end) - max(low, start)
                if overlap > 0:
                    penalty += overlap * (18 if track == nearby else 8)
        for across, spans in self.tracks[1 - axis].items():
            if low < across <= high:
                penalty += 68 * sum(start < track < end for start, end in spans)
        return penalty + 300 * sum(bool(box.clipline(a, b)) for box in self.badges)


class WireLayout:
    """Keep wire strokes and off-board badges outside the installed footprints."""

    def __init__(self, board, footprints, header_pins=(), contacts=()):
        self.header_pins = header_pins
        self.bounds = board.inflate(-20, -20)
        self.badge_bounds = board.inflate(-2 * BADGE_CLEARANCE, -2 * BADGE_CLEARANCE)
        self.blocks = tuple(rect.inflate(2 * WIRE_CLEARANCE, 2 * WIRE_CLEARANCE) for rect in footprints)
        self.badge_blocks = tuple(rect.inflate(2 * BADGE_CLEARANCE, 2 * BADGE_CLEARANCE) for rect in footprints)
        self.contacts = contacts
        self.hole_axes = tuple({point[i] for point in contacts} for i in (0, 1))

    @lru_cache(maxsize=32768)
    def covered(self, point):
        """Tell whether a route must first escape a pin's padded area."""
        return any(rect.collidepoint(point) for rect in self.blocks)

    @lru_cache(maxsize=32768)
    def straight_clear(self, start, end):
        """Check a straight edge, allowing it to meet a pad at either end."""
        return all(
            rect.collidepoint(start) or rect.collidepoint(end) or not rect.clipline(start, end)
            for rect in self.blocks
        )

    def badge_fits(self, pos):
        """Leave room for the badge, including its selection outline."""
        return (
            self.badge_bounds.collidepoint(pos)
            and not any(rect.collidepoint(pos) for rect in self.badge_blocks)
            and all((x - pos[0]) ** 2 + (y - pos[1]) ** 2 > 10**2 for x, y in self.contacts)
        )

    @cached_property
    def header_exits(self):
        """Leave a mounted controller's headers from the exposed side."""
        exits = {}
        for pin, direction in self.header_pins:
            x, y = pin
            options = ((x, y + direction * length) for length in (23, 31, 40))
            exits[pin] = next((
                end for end in options
                if self.bounds.collidepoint(end)
                and not self.covered(end)
                and self.straight_clear(pin, end)
            ), pin)
        return exits

    @cached_property
    def lanes(self):
        """Offer open space between the holes and just outside part boundaries."""
        tracks = []
        for axis, left, right in (
            (0, self.bounds.left, self.bounds.right - 1),
            (1, self.bounds.top, self.bounds.bottom - 1),
        ):
            holes = sorted({left, *self.hole_axes[axis], right})
            gaps = {(a + b) // 2 for a, b in pairwise(holes)}
            edges = {
                coordinate
                for rect in self.blocks
                for coordinate in (
                    (rect.left - 1, rect.right) if axis == 0 else (rect.top - 1, rect.bottom)
                )
                if left <= coordinate <= right
            }
            tracks.append(gaps | edges | {left, right})
        return tracks

    def route(self, start, end, traffic):
        """Find a short right-angled path, keeping clear lanes open for the next wire."""
        if start == end:
            return (start, end)
        lanes = [sorted(values | {start[i], end[i]}) for i, values in enumerate(self.lanes)]
        indices = [{value: i for i, value in enumerate(values)} for values in lanes]

        def adjacent(point, *, terminal=False):
            for axis, values in enumerate(lanes):
                index = indices[axis][point[axis]]
                for step in (-1, 1):
                    k = index + step
                    while 0 <= k < len(values):
                        target = (values[k], point[1]) if axis == 0 else (point[0], values[k])
                        if not self.covered(target):
                            if self.straight_clear(point, target):
                                yield target, axis
                            break
                        if not terminal:
                            break
                        k += step

        # A labeled pad can sit inside the clearance rectangle. Connect it to
        # the first open junction in each direction without opening that pad to other wires.
        departures = tuple(adjacent(start, terminal=True))
        arrivals = {p: axis for p, axis in adjacent(end, terminal=True)}

        def neighbors(point):
            if point == start:
                yield from departures
                return
            if point in arrivals:
                yield end, arrivals[point]
            yield from adjacent(point)

        @lru_cache(maxsize=None)
        def edge_cost(a, b, axis):
            length = abs(a[axis] - b[axis])
            # Running along the middle of open holes makes them harder to see.
            return length * (1.7 if a[1 - axis] in self.hole_axes[1 - axis] else 1) + traffic.cost(a, b)

        def remaining(point):
            return abs(point[0] - end[0]) + abs(point[1] - end[1])

        order = count()
        initial = start, -1
        queue = [(remaining(start), 0, next(order), initial)]
        costs = {initial: 0}
        previous = {}
        while queue:
            _, cost, _, state = heappop(queue)
            if cost != costs[state]:
                continue
            point, last_axis = state
            if point == end:
                path = [end]
                while state != initial:
                    state = previous[state]
                    path.append(state[0])
                return corners(path[::-1])
            for target, axis in neighbors(point):
                step = target, axis
                total = cost + edge_cost(point, target, axis)
                if last_axis not in (-1, axis):
                    total += 18
                if total < costs.get(step, inf):
                    costs[step] = total
                    previous[step] = state
                    heappush(queue, (total + remaining(target), total, next(order), step))

        # Some older or densely built boards bury a wire end under a part.
        # Keep the connection drawn with a corner even if no clear lane reaches it.
        return min(
            (corners((start, turn, end)) for turn in ((start[0], end[1]), (end[0], start[1]))),
            key=lambda path: sum(
                traffic.cost(a, b) + 1000 * (not self.straight_clear(a, b)) for a, b in pairwise(path)
            ),
        )
