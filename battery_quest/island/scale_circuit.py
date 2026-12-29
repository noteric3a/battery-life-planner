"""Measure the player's completed Balance Bridge with simulated cargo."""

from dataclasses import replace
from itertools import chain

from battery_quest.common.wiring import hole, normalized_wire
from battery_quest.island.island_circuit import Circuit
from battery_quest.island.island_levels import resistance
from battery_quest.island.island_meter import Probe, meter


BALANCE_BRIDGE = 24
MIN_CARGO_V, MAX_CARGO_V = .08, .16
LINKS = ("330 Ω", "Wire", "Gap")


def cargo_in_range(value):
    return value is not None and MIN_CARGO_V <= abs(value) <= MAX_CARGO_V


class ScaleCircuit:
    """Build independent service copies from the actual mounted circuit and nets."""

    def __init__(self, source):
        self.source = source
        ground = source.nodes["-"]
        # Identify the lower sensor by its connections. Either resistor and
        # either pin order can form this leg in a player's working bridge.
        self.sensor, = (part for part in source.parts if part.ohms == 1000
                        and ground in (source.nodes[pin] for pin in part.pins))
        tap = next(source.nodes[pin] for pin in self.sensor.pins if source.nodes[pin] != ground)
        self.left, self.right = ("F1", "F2") if source.nodes["F1"] == tap else ("F2", "F1")
        self.bridge, = (part for part in source.parts if part.ohms == 330)
        self.reference_dock = int(source.nodes["M"] == tap)
        # This service post is physically unconnected, even on a full player board.
        contacts = chain(source.pins.values(), chain.from_iterable(source.wires))
        last_board = max(end[1] for end in contacts)
        self.posts = (source.pins[self.left], source.pins[self.right], source.pins["-"], hole(last_board + 1, 0, 0))

    def board(self, link, loaded):
        """Use the lesson solver. Cargo exaggerates the sensor's rise to 10 kΩ."""
        source = self.source
        modules = source.lesson.modules
        if loaded:
            sensor = resistance(" ".join(self.sensor.pins), 10000)
            modules = tuple(sensor if part == self.sensor else part for part in modules)
        if link != LINKS[0]:
            modules = tuple(part for part in modules if part != self.bridge)
        wires = source.wires
        if link == LINKS[1]:
            wires = (*wires, normalized_wire(*self.posts[:2]))
        return Circuit(replace(source.lesson, modules=modules), source.pins, wires, contacts=source.contacts)


class ScaleReadings:
    """Keep the two cargo states and the player's independent measurement evidence."""

    def __init__(self, scale, link):
        self.scale = scale
        self.tips = [None, None]
        self.loaded = False
        self.logged = {}
        self.install(link)

    def install(self, link):
        self.link = link
        self.boards = tuple(self.scale.board(link, loaded) for loaded in (False, True))

    def value(self, loaded, red, black):
        posts = self.scale.posts
        signal = meter(self.boards[loaded], Probe("Scale probe", posts[red], posts[black]))
        return signal[0] if signal is not None else None

    @property
    def reading(self):
        return None if None in self.tips else self.value(self.loaded, *self.tips)

    def log(self):
        """Store readings in net-independent post order, skipping floating and identical tips."""
        value = self.reading
        if value is None or self.tips[0] == self.tips[1]:
            return False
        red, black = self.tips
        first, second = sorted(self.tips)
        self.logged[self.loaded, first, second] = value if red < black else -value
        return True

    def difference(self, loaded):
        direct = self.logged.get((loaded, 0, 1))
        if direct is not None:
            return direct
        left = self.logged.get((loaded, 0, 2))
        right = self.logged.get((loaded, 1, 2))
        if left is not None and right is not None:
            return left - right

    @property
    def passes(self):
        empty = self.value(False, 0, 1)
        return empty is not None and abs(empty) < .005 and cargo_in_range(self.value(True, 0, 1))
