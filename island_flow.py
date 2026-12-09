"""Plan one check animation from the installed components and actual jumper routes."""

from collections import defaultdict, deque
from dataclasses import dataclass, field

from island_meter import Probe, meter, volts
from wiring import strip


@dataclass
class Flow:
    wires: dict = field(default_factory=dict)  # jumper -> (starting hole, zero-based stage)
    leds: dict = field(default_factory=dict)  # anode name -> stage reached
    low: set = field(default_factory=set)  # logic-zero signals, distinct from load current

    @property
    def stages(self):
        return 1 + max((stage for _, stage in self.wires.values()), default=0)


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


def _paths(circuit, levels, lit, time):
    """Yield complete conducting paths as alternating jumper runs and components."""
    nodes = circuit.nodes
    analog = "M" in circuit.lesson.pins
    potential = {}
    if analog:
        # Ideal probes draw no current. Equal-voltage bridge taps don't either.
        for pin, node in nodes.items():
            if node not in potential:
                reading = meter(circuit, Probe(red=pin))
                if reading is not None:
                    potential[node] = volts(reading, time)

    def walk(node, seen, path):
        if node in seen:
            return
        if seen and node in circuit.sources:
            sink = circuit.sources[node]
            if analog or levels.get(sink) == 0:
                yield path + (sink,)
            return
        for part, dest in circuit.edges.get(node, ()):
            if part.led and part.pins[0] not in lit:
                continue
            if analog and (dest not in potential or potential[node] - potential[dest] < 1e-9):
                continue
            a, b = part.pins
            if nodes[a] != node:
                a, b = b, a
            yield from walk(dest, seen | {node}, path + (a, b))

    for node, source in circuit.sources.items():
        if node in potential or levels.get(source):
            yield from walk(node, set(), (source,))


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

    def carry(a, b, stage, low=False):
        start, end = strip(circuit.pins[a]), strip(circuit.pins[b])
        for wire, hole in _route(links, start, end):
            if wire not in flow.wires or stage < flow.wires[wire][1]:
                flow.wires[wire] = hole, stage
            if low:
                flow.low.add(wire)
            stage += 1
        return stage

    reading = live or (circuit.rows[0] if circuit.rows else circuit)
    lit = reading.lit - reading.unprotected
    levels = reading.levels if circuit.rows else {"+": 1, "-": 0}
    ready = dict.fromkeys(("+", "-", *circuit.lesson.inputs.split()), 0)

    def signal(pin):
        driver = circuit.sources[circuit.nodes[pin]]
        return carry(driver, pin, ready[driver], low=not levels[driver])

    # A gate's output starts only after all of its input signals have arrived.
    for _ in circuit.blocks:
        for part in circuit.blocks:
            *inputs, output = part.pins
            if output in ready or output not in levels:
                continue
            if any(circuit.sources.get(circuit.nodes[p]) not in ready for p in inputs):
                continue
            power = 0
            if part.op in ("COPY", "MASK"):
                power = carry("+", "V", 0)
                carry("G", "-", power)
                inputs = inputs[2:]
            ready[output] = max(power, *(signal(p) for p in inputs))
    for pin in circuit.lesson.outputs:
        if pin.startswith("D") and pin in levels:
            signal(pin)

    for path in _paths(circuit, levels, lit, time):
        stage = ready.get(path[0], 0)
        for a, b in zip(path[::2], path[1::2]):
            stage = carry(a, b, stage)
            if b in lit:
                flow.leds[b] = min(flow.leds.get(b, stage), stage)
    return flow
