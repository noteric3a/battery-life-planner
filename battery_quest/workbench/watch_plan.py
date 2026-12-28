"""Battery Watch. One fixed-duration beacon flash costs one unit of charge."""

from dataclasses import dataclass


WEST, EAST = 1, 2
CHARGE = 5
RESERVE = 1


@dataclass(frozen=True)
class Boat:
    shore: int
    first: int
    last: int

    def sees(self, time, lit):
        return self.first <= time <= self.last and bool(lit & self.shore)


@dataclass(frozen=True)
class Route:
    name: str
    length: int
    boats: tuple[Boat, ...]


# Times are inclusive and use the same numbers as the chart.
FERRY = Route("Ferry", 6, (
    Boat(WEST, 1, 2), Boat(WEST, 2, 3), Boat(WEST, 5, 6),
    Boat(EAST, 1, 2), Boat(EAST, 3, 4), Boat(EAST, 4, 5),
))
REEF = Route("Reef", 6, (
    Boat(WEST, 1, 3), Boat(WEST, 3, 4), Boat(WEST, 4, 6),
    Boat(EAST, 1, 2), Boat(EAST, 2, 4), Boat(EAST, 5, 6),
))
PRACTICE = Route("Flash test", 2, (
    Boat(WEST, 1, 1), Boat(WEST, 1, 2), Boat(EAST, 1, 2),
))


@dataclass(frozen=True)
class Beat:
    remaining: int
    lit: int
    guided: frozenset[int]
    cut: bool


def simulate(route, plan):
    """Compute the whole night from dusk. Inspection only reads this trace."""
    charge = CHARGE
    guided = set()
    beats = []
    for time, request in enumerate(plan, 1):
        # A single relay controls both beacons. It rejects the whole request
        # before switching on either light if that draw would exceed the pack.
        cut = request.bit_count() > charge
        lit = 0 if cut else request
        charge -= lit.bit_count()
        guided.update(i for i, boat in enumerate(route.boats) if boat.sees(time, lit))
        beats.append(Beat(charge, lit, frozenset(guided), cut))
    return tuple(beats)


class Schedule:
    """A route's private draft, history and inspection position for this visit."""

    def __init__(self, route):
        self.route = route
        self.history = []
        self.focus = (WEST, 1)
        self.apply((0,) * route.length)

    def apply(self, plan):
        self.plan = plan
        self.beats = simulate(self.route, plan)
        self.time = 0

    @property
    def current(self):
        return self.beats[self.time - 1] if self.time else None

    @property
    def first_cut(self):
        return next((i for i, beat in enumerate(self.beats, 1) if beat.cut), None)

    @property
    def won(self):
        last = self.beats[-1]
        return (len(last.guided) == len(self.route.boats) and last.remaining >= RESERVE
                and self.first_cut is None)

    def toggle(self, shore, time):
        self.focus = shore, time
        self.history.append(self.plan)
        self.apply((*self.plan[:time - 1], self.plan[time - 1] ^ shore, *self.plan[time:]))

    def clear(self):
        if any(self.plan):
            self.history.append(self.plan)
            self.apply((0,) * self.route.length)

    def undo(self):
        if self.history:
            self.apply(self.history.pop())
