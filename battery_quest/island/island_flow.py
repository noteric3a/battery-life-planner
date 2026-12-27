"""Plan one check animation from the installed components and actual jumper routes."""

from collections import defaultdict, deque
from dataclasses import dataclass, field
from functools import lru_cache
from graphlib import CycleError, TopologicalSorter
from itertools import pairwise

from battery_quest.common.wiring import strip
from battery_quest.island.island_meter import dc_sources, led_branches, solve, voltage_sources, volts

PART_TIME = 0.30  # fraction of an arrival stage spent crossing the component


@dataclass
class Flow:
    """Animate propagation through the player's wiring during a circuit check."""

    wires: dict = field(default_factory=dict)  # jumper -> (starting hole, zero-based stage)
    parts: dict = field(default_factory=dict)  # (entry, exit) pins -> stage at exit
    output: set = field(default_factory=set)  # op-amp output, feedback and load
    leds: dict = field(default_factory=dict)  # anode name -> stage reached
    strips: dict = field(default_factory=dict)  # (from hole, to hole) -> stage along one metal clip

    signal_parts: set = field(default_factory=set)  # unloaded resistor crossings

    @property
    def active(self):
        """Include signals that travel between parts without any visible jumper."""
        return bool(self.wires or self.parts or self.strips)

    @property
    def stages(self):
        """Allow one interval for each successive jumper or direct strip connection."""
        last_wire = max((stage for _, stage in self.wires.values()), default=0)
        return 1 + max(last_wire, max(self.strips.values(), default=0))

    def wire_duration(self, stage):
        """Reserve the end of a stage for the component it feeds."""
        return 1 - PART_TIME if stage + 1 in self.parts.values() else 1

    def wire_progress(self, phase, stage):
        """Scale jumper travel to leave time for the following component animation."""
        return (phase - stage) / self.wire_duration(stage)

    def stops(self):
        """Inspect each wire and part in flight, including both sides of a board hop."""
        hops = {stage for (a, b), (_, stage) in self.wires.items() if a[1] != b[1]}
        yield 0
        for stage in range(self.stages):
            travel = self.wire_duration(stage)
            for fraction in ((.25, .75) if stage in hops else (.5,)):
                yield stage + travel * fraction
            if travel < 1:
                yield stage + 1 - PART_TIME / 2
        yield self.stages


def _route(links, start, end):
    """Find shortest routes toward the same destination, sharing their downstream leads."""
    queue = deque([end])
    previous = {end: None}
    while queue:
        node = queue.popleft()
        if node == start:
            break
        for other, wire, hole in links[node]:
            if other not in previous:
                previous[other] = node, wire, hole
                queue.append(other)
    while start != end:
        start, wire, hole = previous[start]
        yield wire, _other_end(wire, hole) if wire else hole[::-1]


def _other_end(wire, here):
    """Find the contact at the opposite end of a jumper."""
    return wire[1] if here == wire[0] else wire[0]


def _legs(links, pins, a, b, *, show_clips=False):
    """Break a run into directed jumpers, metal clips and closed contacts."""
    start, end = pins[a], pins[b]
    previous = start
    for wire, entry in _route(links, strip(start), strip(end)):
        if wire:
            if show_clips and previous not in (None, entry):
                yield "strip", (previous, entry), None
            yield "wire", wire, entry
            previous = _other_end(wire, entry) if show_clips else None
        else:
            contact_in, contact_out = map(pins.__getitem__, entry)
            if previous not in (None, contact_in):
                yield "strip", (previous, contact_in), None
            yield "part", entry, None
            previous = contact_out
    if previous not in (None, end):
        yield "strip", (previous, end), None


def _clip_edges(routes):
    """Split overlapping strip runs at their junctions so they share a single trace."""
    holes = defaultdict(set)
    for route in routes:
        for kind, ends, _ in route:
            if kind == "strip":
                holes[strip(ends[0])].update(ends)
    ordered = {clip: sorted(contacts) for clip, contacts in holes.items()}
    for route in routes:
        legs = []
        for leg in route:
            kind, ends, _ = leg
            if kind != "strip":
                legs.append(leg)
                continue
            a, b = ends
            lo, hi = sorted(ends)
            points = [h for h in ordered[strip(a)] if lo <= h <= hi]
            legs.extend(("strip", edge, None) for edge in pairwise(points if a < b else reversed(points)))
        yield legs


def _merged_schedule(circuit, links, paths, ready):
    """Start a shared downstream leg after every incoming branch reaches it."""
    origins = defaultdict(set)
    for path in paths:
        for a, b in zip(path[::2], path[1::2]):
            origins[circuit.nodes[b]].add(a)
    junctions = {node for node, pins in origins.items() if len(pins) > 1}
    if not junctions:
        return None

    routes = []
    for path in paths:
        route = []
        for i in range(0, len(path), 2):
            a, b = path[i : i + 2]
            route.extend(_legs(links, circuit.pins, a, b, show_clips=circuit.nodes[b] in junctions))
            if i + 2 < len(path):
                route.append(("part", (b, path[i + 2]), None))
        routes.append(route)

    predecessors = defaultdict(set)
    starts = {}
    for path, route in zip(paths, _clip_edges(routes), strict=True):
        if route:
            first = route[0]
            starts[first] = max(starts.get(first, 0), ready.get(path[0], 0))
            predecessors.setdefault(first, set())
        for incoming, outgoing in pairwise(route):
            predecessors[outgoing].add(incoming)

    try:
        order = tuple(TopologicalSorter(predecessors).static_order())
    except CycleError:
        # An unfinished mesh can conduct in opposing directions in the continuity model.
        # Retain the independent route trace when there is no forward order.
        return None
    stages = {}
    for leg in order:
        arrivals = (stages[p] + (p[0] != "part") for p in predecessors[leg])
        stages[leg] = max(starts.get(leg, 0), max(arrivals, default=0))
    return stages


def _paths(circuit, levels, lit, time, supplies, dc):
    """Yield complete conducting paths as alternating jumper runs and components."""
    nodes = circuit.nodes
    analog = supplies is not None
    drivers = circuit.sources
    potential = dc or {}
    if analog:
        # Ideal probes draw no current. Equal-voltage bridge taps don't either.
        # An unpowered follower is not a source even when current passes its output strip.
        drivers = {node: pin for node, pin in drivers.items() if node in supplies}
    elif dc is None and circuit.rows and any(part.ohms for part in circuit.parts):
        supplies = dc_sources(circuit, levels)
    if supplies is not None:
        # Keep continuity tracing for LED branches. A separate resistor network
        # on the same rails still has measurable voltage drops.
        for node in set(nodes.values()) - led_branches(circuit, supplies):
            reading = solve(circuit, node, supplies)
            if reading is not None:
                potential[node] = volts(reading, time)

    # At a join, route each new branch to a sink once. Combining every
    # upstream path with every downstream path makes parallel chains explode.
    suffixes = {}

    def walk(node, seen, path, headroom):
        """Yield conducting routes to sinks without revisiting nodes in a loop."""
        if node in seen:
            return
        if seen and node in drivers:
            sink = drivers[node]
            if analog or levels.get(sink) == 0:
                yield path + (sink,)
            return
        # Solved DC paths only go downhill, so no suffix can revisit an
        # upstream node. A mesh of resistors needs one visit per junction.
        state = node if dc is not None else (node, seen, headroom)
        if state in suffixes:
            if suffixes[state]:
                yield path + suffixes[state]
            return
        suffixes[state] = ()
        for part, dest in circuit.edges.get(node, ()):
            if part.led and part.pins[0] not in lit:
                continue
            if (analog or dc is not None) and dest not in potential:
                continue
            if node in potential and dest in potential and potential[node] - potential[dest] < 1e-9:
                continue
            a, b = part.pins
            if nodes[a] != node:
                a, b = b, a
            remaining = headroom - (part.profile.forward_v if part.led else 0)
            if remaining <= 0:
                continue
            for route in walk(dest, seen | {node}, path + (a, b), remaining):
                if not suffixes[state]:
                    suffixes[state] = route[len(path) :]
                yield route

    for node, source in drivers.items():
        if (analog and node in potential) or levels.get(source):
            yield from walk(node, frozenset(), (source,), 5.0)


def lamp_routes(circuit):
    """Read the conducting components in order on a passive lamp board."""
    if circuit.short or circuit.bare_leds or not circuit.lit:
        return ()
    parts = {pin: part for part in circuit.parts for pin in part.pins}
    return tuple(
        tuple(parts[pin] for pin in path[1:-1:2])
        for path in _paths(circuit, {"+": 1, "-": 0}, circuit.lit, 0, None, None)
        if path[0] == "+" and path[-1] == "-"
    )


def _connections(circuit):
    """Map actual jumper ends and closed switches in both directions."""
    links = defaultdict(list)
    for wire in circuit.wires:
        a, b = wire
        links[strip(a)].append((strip(b), wire, a))
        links[strip(b)].append((strip(a), wire, b))
    for a, b in circuit.contacts:
        left, right = strip(circuit.pins[a]), strip(circuit.pins[b])
        links[left].append((right, None, (a, b)))
        links[right].append((left, None, (b, a)))
    return links


@dataclass(frozen=True)
class SignalChain:
    """Live board timing, independent of the current traced during a check."""

    layers: dict  # output -> zero-based step, for connected groups of gates
    wires: dict  # jumper -> (driving pin, starting hole, hop, hops on the longest branch)
    steps: int


@lru_cache(maxsize=4)
def signal_chain(circuit):
    """Order resolved gates by signal dependency. A stored Q starts a fresh chain."""
    if not circuit.rows or not circuit.blocks:
        return SignalChain({}, {}, 1)
    known = circuit.rows[0].levels
    gates = {m.pins[-1]: m for m in circuit.blocks
             if m.pins[-1] in known and m not in circuit.gate_supply_faults}
    parents = {}
    receivers = defaultdict(list)
    for output, m in gates.items():
        parents[output] = set()
        inputs = m.pins[2:-1] if m.is_controller else m.pins[:-1]
        if m.enable:
            inputs = (*inputs, m.enable)
        for pin in inputs:
            driver = circuit.signal_source(circuit.nodes[pin])
            if driver in gates:
                parents[output].add(driver)
                receivers[driver].append(pin)
    # A new bit can reach D at any time. It may leave Q only at the next Tick.
    for m in circuit.parts:
        if m.label == "D flip-flop":
            pin = m.pins[0]
            driver = circuit.signal_source(circuit.nodes[pin])
            if driver in gates:
                receivers[driver].append(pin)

    try:
        order = tuple(TopologicalSorter(parents).static_order())
    except CycleError:
        # An unfinished feedback loop has no meaningful direction of travel.
        return SignalChain({}, {}, 1)
    layers = {}
    for output in order:
        if parents[output] or output in receivers:
            layers[output] = max((layers[p] + 1 for p in parents[output]), default=0)
    if not layers:
        return SignalChain({}, {}, 1)

    links = _connections(circuit)
    wires = {}
    for driver, pins in receivers.items():
        branches = {}
        for pin in pins:
            start = driver
            hop = 0
            path = circuit.resistive_inputs.get(circuit.nodes[pin])
            # An input resistor carries the signal across two separate nets.
            crossings = path.resistors if path else ()
            for end, onward in (*crossings, (pin, None)):
                for kind, wire, here in _legs(links, circuit.pins, start, end):
                    if kind == "wire":
                        branches.setdefault(wire, (here, hop))
                        hop += 1
                start = onward
        span = max((hop + 1 for _, hop in branches.values()), default=0)
        for wire, (here, hop) in branches.items():
            wires[wire] = driver, here, hop, span
    return SignalChain(layers, wires, max(layers.values()) + 1)


def trace(circuit, live=None, *, time=0.0):
    """Follow the current input row from each driver through complete conducting paths."""
    flow = Flow()
    if circuit.short:
        return flow
    links = _connections(circuit)

    def record(leg, stage, output=False):
        """Store the time and color for one physical segment or component crossing."""
        kind, ends, source = leg
        if kind == "part":
            flow.parts[ends] = min(flow.parts.get(ends, stage), stage)
            if ends[0] in lit:
                flow.leds[ends[0]] = min(flow.leds.get(ends[0], stage), stage)
            return stage
        if kind == "strip":
            flow.strips[ends] = min(flow.strips.get(ends, stage), stage)
        elif ends not in flow.wires or stage < flow.wires[ends][1]:
            flow.wires[ends] = source, stage
        if output:
            flow.output.add(ends)
        return stage + 1

    def carry(a, b, stage, output=False):
        """Schedule travel between two pins, including a shared strip with no jumper."""
        for leg in _legs(links, circuit.pins, a, b):
            stage = record(leg, stage, output)
        return stage

    reading = live or (circuit.rows[0] if circuit.rows else circuit)
    lit = reading.lit - reading.unprotected
    levels = reading.levels if circuit.rows else {"+": 1, "-": 0}
    ready = dict.fromkeys(("+", "-", *(p for p in circuit.lesson.inputs.split() if p in levels)), 0)
    for part in circuit.parts:
        if not part.is_button or part in circuit.unpowered_buttons:
            continue
        # Only a pressed button passes the rail's high signal to its output.
        high = [p for p in part.pins if levels.get(p) == 1]
        if high:
            power = carry("+", part.power, 0)
            for output in high:
                flow.parts[part.power, output] = power
                ready[output] = power

    def signal(pin):
        """Trace the known level from its driver through any series resistors."""
        node = circuit.nodes[pin]
        source = circuit.signal_source(node)
        stage = ready[source]
        high = levels[source] == 1
        path = circuit.resistive_inputs.get(node)
        if path:
            if not high:
                return stage
            for entry, exit_pin in path.resistors:
                stage = carry(source, entry, stage)
                ends = entry, exit_pin
                flow.parts[ends] = min(flow.parts.get(ends, stage), stage)
                flow.signal_parts.add(ends)
                source = exit_pin
        return carry(source, pin, stage) if high else stage

    # A gate's output starts only after all of its input signals have arrived.
    for _ in circuit.blocks:
        for part in circuit.blocks:
            *inputs, output = part.pins
            if part.enable:
                inputs.append(part.enable)
            if output in ready or output not in levels or part in circuit.gate_supply_faults:
                continue
            if any(circuit.signal_source(circuit.nodes[p]) not in ready for p in inputs):
                continue
            high = levels[output] == 1
            supply_pin = part.power
            power = 0
            if part.op in ("COPY", "MASK"):
                supply_pin = "V"
                power = carry("+", supply_pin, 0)
                carry("G", "-", power)
                inputs = inputs[2:]
            elif supply_pin and high:
                power = carry("+", supply_pin, 0)
            ready[output] = max(power, *(signal(p) for p in inputs))
            if high and supply_pin:
                flow.parts[supply_pin, output] = ready[output]
    for pin in circuit.lesson.outputs:
        if pin.startswith("D") and pin in levels:
            signal(pin)

    # The ideal follower senses voltage at pin 3. Show this signal and its
    # feedback separately from the divider and the load's conducting paths.
    supplies = voltage_sources(circuit) if "M" in circuit.lesson.pins else None
    follower = supplies is not None and circuit.nodes.get("6") in supplies
    returns = {m.pins[-1]: m.ground for m in circuit.blocks if m.ground and m.pins[-1] in ready}
    paths = []
    for path in _paths(circuit, levels, lit, time, supplies, reading.voltages if circuit.rows else None):
        if ground := returns.get(path[-1]):
            # A low output can sink real current from an active-low LED.
            path += (ground, "-")
        paths.append(path)
    if not follower and (schedule := _merged_schedule(circuit, links, paths, ready)) is not None:
        for leg, stage in schedule.items():
            record(leg, stage)
        return flow
    for path in paths:
        stage = ready.get(path[0], 0)
        for i in range(0, len(path), 2):
            a, b = path[i : i + 2]
            if follower and circuit.nodes[a] == circuit.nodes["3"]:
                ready["6"] = carry(a, "3", stage)
                flow.parts["3", "6"] = ready["6"]
                carry("6", "2", ready["6"], output=True)
            stage = carry(a, b, stage, output=a == "6")
            if i + 2 < len(path):
                record(("part", (b, path[i + 2]), None), stage)
    return flow
