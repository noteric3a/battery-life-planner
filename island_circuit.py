"""Signal Island circuit checker. No graphics, coordinates, or reference wire lists."""

from collections import defaultdict
from dataclasses import dataclass
from itertools import product

from logic import OPERATIONS
from wiring import TOP_MINUS, TOP_PLUS, Connections, hole, strip

FUNCTIONS = {**OPERATIONS, "COPY": lambda bits: bits[0], "MASK": lambda bits: bits[0] and not bits[1]}


def score(wires, par, hints):
    """One penalty for a nonminimal layout. Credit is awarded only after a pass."""
    return max(1, 3 - hints - 0.5 * (wires > par))


SLOTS = 12


def bay(slot):
    """Six independent five-column bays in each bank."""
    return slot // SLOTS, 2 + 5 * (slot % 6), 3 if slot % SLOTS < 6 else 6


def pin_holes(lesson, slots):
    pins = {"+": hole(0, 1, TOP_PLUS), "-": hole(0, 1, TOP_MINUS)}
    for module, slot in zip(lesson.modules, slots, strict=True):
        if slot is None:
            continue
        page, center, row = bay(slot)
        if len(module.pins) == 8:
            # A DIP straddles the center trench. Number counterclockwise from the notch.
            for i, pin in enumerate(module.pins):
                pins[pin] = hole(page, center - 2 + min(i, 7 - i), 6 if i < 4 else 3)
            continue
        pitch = 2 if len(module.pins) <= 3 else 1
        if module.ohms:
            pitch = 4
        for i, pin in enumerate(module.pins):
            offset = i * pitch - (len(module.pins) - 1) * pitch // 2
            pins[pin] = hole(page, center + offset, row)
    return pins


@dataclass
class Reading:
    inputs: str
    target: str
    actual: str
    levels: dict
    lit: set
    unprotected: set

    @property
    def passed(self):
        return self.target == self.actual


class Circuit:
    def __init__(self, lesson, pins, wires, switch_open=False):
        self.lesson = lesson
        self.links = Connections()
        for a, b in wires:
            self.links.join(strip(a), strip(b))
        self.nodes = {p: self.net(h) for p, h in pins.items()}
        self.parts = [m for m in lesson.modules if m.pins[0] in pins]
        self.blocks = [m for m in self.parts if m.op]
        self.sources = {}
        self.edges = defaultdict(list)
        self.rows = []
        self.lit, self.unprotected = set(), set()
        self.short = self.connect_parts(switch_open)
        self.error = self.check()

    def connect_parts(self, switch_open):
        """Only jumpers and a closed switch are direct connections."""
        for p in self.lesson.drivers:
            if p not in self.nodes:
                continue
            node = self.nodes[p]
            if node in self.sources:
                other = self.sources[node]
                if p == "-":
                    return "Short circuit! Separate the red and blue supply rails."
                return f"Output conflict! {other} and {p} are both outputs. Separate these sources."
            self.sources[node] = p
        for m in self.parts:
            switch = m.label == "Closed switch" and not switch_open
            if not (m.profile or switch):
                continue
            a, b = (self.nodes[p] for p in m.pins)
            if switch and a != b and a in self.sources and b in self.sources:
                return "Short circuit! The closed switch joins the two supply rails."
            self.edges[a].append((m, b))
            if not m.led:
                self.edges[b].append((m, a))
        return ""

    def illuminate(self, values):
        """Trace forward paths independently of lesson goals, even during placement.

        A path ends at the next driven node. The trainer uses ideal 5 V highs
        and the catalog forward drops. This is a continuity model, not SPICE.
        """
        lit, bare = set(), set()
        for origin, high in values.items():
            if not high:
                continue
            pending = [(origin, {origin}, 5.0, set(), 0)]
            while pending:
                node, seen, headroom, lamps, ohms = pending.pop()
                for m, dest in self.edges[node]:
                    if dest in seen:
                        continue
                    volts = headroom - (m.profile.forward_v if m.led else 0)
                    if volts <= 0:
                        continue
                    branch = lamps | {m.pins[0]} if m.led else lamps
                    resistance = ohms + m.ohms
                    if dest not in self.sources:
                        pending.append((dest, seen | {dest}, volts, branch, resistance))
                    elif values.get(dest) == 0:
                        lit.update(branch)
                        if not resistance:
                            bare.update(branch)
        return lit, bare

    def net(self, h):
        return self.links.root(strip(h))

    def probe(self, h):
        return [p for p, node in self.nodes.items() if node == self.net(h)]

    def check(self):
        if self.short:
            return self.short
        if self.lesson.networks:
            self.lit, self.unprotected = self.illuminate({self.nodes["+"]: 1, self.nodes["-"]: 0})
        else:
            names = self.lesson.inputs.split()
            for idx, bits in enumerate(product((0, 1), repeat=len(names))):
                self.rows.append(self.evaluate(dict(zip(names, bits)), self.lesson.table[idx]))
        for module in self.lesson.modules:
            if module.pins[0] not in self.nodes:
                return f"Place the {module.label} from the inventory first."
        if self.lesson.networks:
            return self.check_passive()
        return self.check_logic()

    def check_passive(self):
        # Compare partitions, including isolation between junctions. Extra free
        # strips, branches, alternative lead order and different routes are fine.
        loose = []
        for groups in self.lesson.networks:
            roots = [{self.nodes[p] for p in group} for group in groups]
            if len(set.union(*roots)) != sum(map(len, roots)):
                continue
            missing = [group for group, nodes in zip(groups, roots) if len(nodes) > 1]
            if not missing:
                return ""
            loose.extend(missing)
        if not loose:
            return "Check for a bypass or reversed LED. Hover over a pin to trace its entire net."
        return "Open path. Check the strip at " + min(loose, key=len)[0] + " and follow the loop."

    def led_source(self, led):
        """Accept either resistor orientation on either side of the LED."""
        anode, cathode = (self.nodes[p] for p in led.pins)
        ground = self.nodes["-"]
        for r in self.parts:
            if not r.ohms:
                continue
            for x, y in (r.pins, r.pins[::-1]):
                middle, outer = self.nodes[x], self.nodes[y]
                if list(self.nodes.values()).count(middle) != 2:
                    continue
                if cathode == middle and outer == ground:
                    return anode
                if anode == middle and cathode == ground:
                    return outer
        return None

    def check_logic(self):
        for p, rail in (("V", "+"), ("G", "-")):
            if p in self.nodes and self.nodes[p] != self.nodes[rail]:
                return f"MCU power missing. Check the {p} pin and the top {rail} rail."
        logic_pins = [p for m in self.parts if not m.profile for p in m.pins]
        for p in logic_pins:
            if self.nodes[p] not in self.sources:
                return f"{p} is floating. It needs a signal from a source."
        needed = {self.nodes[p] for p in self.lesson.outputs if p.startswith("D")}
        for led in (m for m in self.parts if m.led):
            source = self.led_source(led)
            if source not in self.sources:
                return f"{led.pins[0]} needs an output, its own series resistor and a return to minus."
            needed.add(source)
        # A direct button-to-LED wire cannot substitute for the required MCU.
        for _ in self.blocks:
            for m in self.blocks:
                if self.nodes[m.pins[-1]] in needed:
                    needed.update(self.nodes[p] for p in m.pins[:-1])
        for m in self.blocks:
            if self.nodes[m.pins[-1]] not in needed:
                return f"{m.label} is bypassed. Use its output {m.pins[-1]} in your circuit."
        for row in self.rows:
            if "?" in row.actual or any(p not in row.levels for p in logic_pins):
                return "Logic loop. Route feedback through a flip-flop so it has a stored value."
            if not row.passed:
                return f"At {row.inputs} I read {row.actual}. The target is {row.target}. Check the signal order."
        return ""

    def evaluate(self, inputs, target):
        values = {self.nodes["+"]: 1, self.nodes["-"]: 0}
        values.update({self.nodes[p]: v for p, v in inputs.items() if p in self.nodes})
        for _ in self.blocks:
            for m in self.blocks:
                args = m.pins[:-1]
                if m.op in ("MASK", "COPY"):
                    if self.nodes["V"] != self.nodes["+"] or self.nodes["G"] != self.nodes["-"]:
                        continue
                    args = args[2:]
                if all(self.nodes[p] in values for p in args):
                    bits = [values[self.nodes[p]] for p in args]
                    values[self.nodes[m.pins[-1]]] = int(FUNCTIONS[m.op](bits))
        levels = {p: values[n] for p, n in self.nodes.items() if n in values}
        lit, unprotected = self.illuminate(values)
        actual = "".join(
            str(int(p in lit)) if p.startswith("L") else str(levels.get(p, "?"))
            for p in self.lesson.outputs
        )
        return Reading("".join(map(str, inputs.values())), target, actual, levels, lit, unprotected)
