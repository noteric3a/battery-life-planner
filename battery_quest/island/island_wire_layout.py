"""Route breadboard jumpers through the gaps between components and other wires."""

from bisect import bisect_left, bisect_right
from collections import defaultdict
from functools import cache, cached_property, lru_cache
from heapq import heappop, heappush
from itertools import count, pairwise
from math import inf

import pygame as pg

WIRE_CLEARANCE = 6
BADGE_RADIUS = 12
BADGE_CLEARANCE = 15
TRACK_SPACING = 10
TURN_COST = 38
ROUTE_CROSSING_COST = 94
# A false junction is more confusing than an extra trip around the board.
# Keep this finite so a crowded or older layout can always be drawn.
TIP_PASS_COST = 5000
INLINE_HOLE_COST = 13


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
        self.tips = (defaultdict(set), defaultdict(set))
        self.badges = []
        self.track_positions = None

    def add(self, path, *, badge=False):
        """Make the next jumper prefer its own lane and badge position."""
        self.track_positions = None
        for a, b in pairwise(path):
            axis, track, low, high = segment(a, b)
            self.tracks[axis][track].append((low, high))
        for tip in (path[:1] if badge else (path[0], path[-1])):
            # A stroke beside the socket center can still cover the round plug.
            for offset in range(-WIRE_CLEARANCE, WIRE_CLEARANCE + 1):
                self.tips[0][tip[1] + offset].add(tip)
                self.tips[1][tip[0] + offset].add(tip)
        if badge:
            size = BADGE_CLEARANCE * 2
            box = pg.Rect(0, 0, size, size)
            box.center = path[-1]
            self.badges.append(box)

    def cost(self, a, b, terminals=()):
        """Penalize sharing a lane more than crossing it at a right angle."""
        axis, track, low, high = segment(a, b)
        if self.track_positions is None:
            self.track_positions = tuple(sorted(tracks) for tracks in self.tracks)
        parallel = self.track_positions[axis]
        perpendicular = self.track_positions[1 - axis]
        penalty = 0
        for nearby in parallel[bisect_right(parallel, track - TRACK_SPACING):
                               bisect_left(parallel, track + TRACK_SPACING)]:
            for start, end in self.tracks[axis][nearby]:
                overlap = min(high, end) - max(low, start)
                if overlap > 0:
                    penalty += overlap * (18 if track == nearby else 8)
        crossing = ROUTE_CROSSING_COST if terminals else 68
        for across in perpendicular[bisect_right(perpendicular, low):bisect_right(perpendicular, high)]:
            for start, end in self.tracks[1 - axis][across]:
                if start < track < end:
                    penalty += crossing
        if terminals and (tips := self.tips[axis].get(track)):
            # Include bends that turn just before a plug, but allow genuine joins.
            for tip in tips:
                if low - WIRE_CLEARANCE <= tip[axis] <= high + WIRE_CLEARANCE and tip not in terminals:
                    penalty += TIP_PASS_COST
        for box in self.badges:
            if box.clipline(a, b):
                penalty += 300
        return penalty


class WireLayout:
    """Keep wire strokes and off-board badges outside the installed footprints."""

    def __init__(self, board, footprints, header_pins=(), contacts=(), *, badge_art=()):
        self.header_pins = header_pins
        self.bounds = board.inflate(-20, -20)
        self.badge_bounds = board.inflate(-2 * BADGE_CLEARANCE, -2 * BADGE_CLEARANCE)
        self.blocks = tuple(rect.inflate(2 * WIRE_CLEARANCE, 2 * WIRE_CLEARANCE) for rect in footprints)
        self.badge_blocks = tuple(rect.inflate(2 * BADGE_CLEARANCE, 2 * BADGE_CLEARANCE)
                                  for rect in (*footprints, *badge_art))
        self.contacts = contacts
        rows = (defaultdict(set), defaultdict(set))
        for x, y in contacts:
            rows[0][y].add(x)
            rows[1][x].add(y)
        self.hole_axes = tuple(set(lines) for lines in reversed(rows))
        # Keep the open holes readable, including along the edge of a part
        # where a lane can miss the hole center by only one or two pixels.
        # Header exits need the wider part clearance. On open boards the
        # four-pixel picking radius still leaves room beside the pin labels.
        radius = WIRE_CLEARANCE if header_pins else 4
        self.contact_tracks = ({}, {})
        for tracks, lines in zip(self.contact_tracks, rows):
            for track, values in lines.items():
                sockets = sorted(values)
                for delta in range(-radius, radius + 1):
                    tracks[track + delta] = sockets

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

    @lru_cache(maxsize=32768)
    def badge_fits(self, pos):
        """Leave room for the badge, including its selection outline."""
        return (
            self.badge_bounds.collidepoint(pos)
            and not any(rect.collidepoint(pos) for rect in self.badge_blocks)
            and all((x - pos[0]) ** 2 + (y - pos[1]) ** 2 >= (BADGE_RADIUS + 1)**2 for x, y in self.contacts)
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
            lanes = gaps | edges | {left, right}
            # Let jumpers run side by side in wide margins around large chips.
            # Only add lanes with a full gap to the next lane and any socket.
            for a, b in pairwise(sorted(lanes)):
                for lane in range(a + TRACK_SPACING, b - TRACK_SPACING + 1, TRACK_SPACING):
                    if all(abs(lane - h) >= TRACK_SPACING for h in self.hole_axes[axis]):
                        lanes.add(lane)
            tracks.append(lanes)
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

        # The two arrival directions at a junction have different turn costs,
        # but they share the same exits. Both caches live for this search only.
        @cache
        def neighbors(point):
            if point == start:
                return departures
            exits = tuple(adjacent(point))
            if point in arrivals:
                return ((end, arrivals[point]), *exits)
            return exits

        @cache
        def edge_cost(a, b, axis):
            track = a[1 - axis]
            low, high = a[axis], b[axis]
            sockets = self.contact_tracks[axis].get(track, ())
            # Charge each socket once as a stroke proceeds along its row or column.
            inline = bisect_right(sockets, high) - bisect_right(sockets, low)
            if inline and any(p[1 - axis] == track and low < p[axis] <= high for p in (start, end)):
                inline -= 1
            length = (high - low) * (1.7 if sockets else 1)
            return length + INLINE_HOLE_COST * inline + traffic.cost(a, b, (start, end))

        def remaining(point, axis=-1):
            """Count the remaining distance and any unavoidable change of direction."""
            dx, dy = abs(point[0] - end[0]), abs(point[1] - end[1])
            needs_turn = (dx > 0 and dy > 0) or (dx > 0 and axis == 1) or (dy > 0 and axis == 0)
            return dx + dy + TURN_COST * needs_turn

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
                best = costs.get(step, inf)
                if cost >= best:
                    continue  # Even a free segment could not improve this arrival.
                # A segment crosses the same sockets and wires in either direction.
                a, b = (point, target) if point < target else (target, point)
                total = cost + edge_cost(a, b, axis)
                if last_axis not in (-1, axis):
                    total += TURN_COST
                if total < best:
                    costs[step] = total
                    previous[step] = state
                    heappush(queue, (total + remaining(target, axis), total, next(order), step))

        # Some older or densely built boards bury a wire end under a part.
        # Keep the connection drawn with a corner even if no clear lane reaches it.
        return min(
            (corners((start, turn, end)) for turn in ((start[0], end[1]), (end[0], start[1]))),
            key=lambda path: sum(
                traffic.cost(a, b) + 1000 * (not self.straight_clear(a, b)) for a, b in pairwise(path)
            ),
        )
