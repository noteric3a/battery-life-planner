"""Plan one check animation from the installed components and actual jumper routes."""

from collections import defaultdict, deque
from dataclasses import dataclass, field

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
    low: set = field(default_factory=set)  # logic-zero signals, distinct from load current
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

    def wire_progress(self, phase, stage):
        """Scale jumper travel to leave time for the following component animation."""
        duration = 1 - PART_TIME if stage + 1 in self.parts.values() else 1
        return (phase - stage) / duration


def _route(links, start, end):
    """Find one shortest jumper path inside a net. Travel within a strip is free."""
    queue = deque([start])
    previous = {start: None}
    while queue:
        node = queue.popleft()
        if node == end:
            break
        for other, wire, hole in links[node]:
            if other not in previous:
                previous[other] = node, wire, hole
                queue.append(other)
    steps = []
    while end != start:
        end, wire, hole = previous[end]
        steps.append((wire, hole))
    return reversed(steps)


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


def trace(circuit, live=None, *, time=0.0):
    """Follow the current input row. Shared leads and LEDs use their earliest arrival."""
    flow = Flow()
    if circuit.short:
        return flow
    links = defaultdict(list)
    for wire in circuit.wires:
        a, b = wire
        links[strip(a)].append((strip(b), wire, a))
        links[strip(b)].append((strip(a), wire, b))
    for a, b in circuit.contacts:
        left, right = strip(circuit.pins[a]), strip(circuit.pins[b])
        links[left].append((right, None, (a, b)))
        links[right].append((left, None, (b, a)))

    def carry(a, b, stage, low=False, output=False):
        """Schedule travel between two pins, including a shared strip with no jumper."""

        def cross_strip(first, last, arrival):
            """Show adjacent pins passing a signal through the breadboard's metal clip."""
            if first is None or first == last:
                return arrival
            segment = circuit.pins[first], circuit.pins[last]
            flow.strips[segment] = min(flow.strips.get(segment, arrival), arrival)
            if low:
                flow.low.add(segment)
            if output:
                flow.output.add(segment)
            return arrival + 1

        start, end = strip(circuit.pins[a]), strip(circuit.pins[b])
        direct_from = a
        for wire, hole in _route(links, start, end):
            if wire is None:
                # An internal contact crosses a part, consuming no extra jumper.
                stage = cross_strip(direct_from, hole[0], stage)
                flow.parts[hole] = min(flow.parts.get(hole, stage), stage)
                direct_from = hole[1]
                continue
            direct_from = None
            if wire not in flow.wires or stage < flow.wires[wire][1]:
                flow.wires[wire] = hole, stage
            if low:
                flow.low.add(wire)
            if output:
                flow.output.add(wire)
            stage += 1
        return cross_strip(direct_from, b, stage)

    reading = live or (circuit.rows[0] if circuit.rows else circuit)
    lit = reading.lit - reading.unprotected
    levels = reading.levels if circuit.rows else {"+": 1, "-": 0}
    ready = dict.fromkeys(("+", "-", *circuit.lesson.inputs.split()), 0)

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
        return carry(source, pin, stage, low=not high)

    # A gate's output starts only after all of its input signals have arrived.
    for _ in circuit.blocks:
        for part in circuit.blocks:
            *inputs, output = part.pins
            if output in ready or output not in levels:
                continue
            if any(circuit.signal_source(circuit.nodes[p]) not in ready for p in inputs):
                continue
            power = 0
            if part.op in ("COPY", "MASK"):
                power = carry("+", "V", 0)
                carry("G", "-", power)
                inputs = inputs[2:]
            ready[output] = max(power, *(signal(p) for p in inputs))
            for pin in inputs:
                flow.parts[pin, output] = ready[output]
    for pin in circuit.lesson.outputs:
        if pin.startswith("D") and pin in levels:
            signal(pin)

    # The ideal follower senses voltage at pin 3. Show this signal and its
    # feedback separately from the divider and the load's conducting paths.
    supplies = voltage_sources(circuit) if "M" in circuit.lesson.pins else None
    follower = supplies is not None and circuit.nodes.get("6") in supplies
    for path in _paths(circuit, levels, lit, time, supplies, reading.voltages if circuit.rows else None):
        stage = ready.get(path[0], 0)
        for i in range(0, len(path), 2):
            a, b = path[i : i + 2]
            if follower and circuit.nodes[a] == circuit.nodes["3"]:
                ready["6"] = carry(a, "3", stage)
                flow.parts["3", "6"] = ready["6"]
                carry("6", "2", ready["6"], output=True)
            stage = carry(a, b, stage, output=a == "6")
            if i + 2 < len(path):
                pair = b, path[i + 2]
                flow.parts[pair] = min(flow.parts.get(pair, stage), stage)
            if b in lit:
                flow.leds[b] = min(flow.leds.get(b, stage), stage)
    return flow
