"""Signal Island circuit checker. No graphics, coordinates, or reference wire lists."""

from dataclasses import dataclass
from itertools import product

from logic import OPERATIONS
from wiring import TOP_MINUS, TOP_PLUS, Connections, hole, strip

FUNCTIONS = {**OPERATIONS, "COPY": lambda bits: bits[0], "MASK": lambda bits: bits[0] and not bits[1]}


def score(wires, par, hints):
    """One penalty for a nonminimal layout. Credit is awarded only after a pass."""
    return max(1, 3 - hints - 0.5 * (wires > par))


def bay(slot):
    """Eight independent plug-in positions per trainer, four on each bank."""
    return slot // 8, 4 + 7 * (slot % 4), 3 if slot % 8 < 4 else 6


def pin_holes(lesson, slots):
    pins = {"+": hole(0, 1, TOP_PLUS), "-": hole(0, 1, TOP_MINUS)}
    for module, slot in zip(lesson.modules, slots, strict=True):
        page, center, row = bay(slot)
        # Keep at least one spare column between printed pin labels.
        pitch = 2 if len(module.pins) <= 3 else 1
        for i, pin in enumerate(module.pins):
            pins[pin] = hole(page, center + (i - len(module.pins) // 2) * pitch, row)
    return pins


@dataclass
class Reading:
    inputs: str
    target: str
    actual: str
    levels: dict

    @property
    def passed(self):
        return self.target == self.actual


class Circuit:
    def __init__(self, lesson, pins, wires):
        self.lesson = lesson
        self.links = Connections()
        for a, b in wires:
            self.links.join(strip(a), strip(b))
        self.nodes = {p: self.net(h) for p, h in pins.items()}
        self.rows = []
        self.error = self.check()

    def net(self, h):
        return self.links.root(strip(h))

    def probe(self, h):
        return [p for p, node in self.nodes.items() if node == self.net(h)]

    def check(self):
        if self.nodes["+"] == self.nodes["-"]:
            return "Short circuit! Separate the red and blue supply rails."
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

    def check_logic(self):
        sources = {}
        for pin in self.lesson.drivers:
            node = self.nodes[pin]
            if node in sources:
                return f"{sources[node]} and {pin} are both outputs. Move one to a separate strip."
            sources[node] = pin
        names = self.lesson.inputs.split()
        for idx, bits in enumerate(product((0, 1), repeat=len(names))):
            self.rows.append(self.evaluate(dict(zip(names, bits)), self.lesson.table[idx]))
        for p, rail in (("V", "+"), ("G", "-")):
            if p in self.nodes and self.nodes[p] != self.nodes[rail]:
                return f"MCU power missing. Check the {p} pin and the top {rail} rail."
        for p, node in self.nodes.items():
            if node not in sources:
                return f"{p} is floating. It needs a signal from a source."
        # Every installed block must participate in the solution. A direct A-to-L
        # jumper would otherwise mimic the copy program with the MCU bypassed.
        needed = {self.nodes[p] for p in self.lesson.outputs}
        for _ in self.lesson.modules:
            for m in self.lesson.modules:
                if m.op and self.nodes[m.pins[-1]] in needed:
                    needed.update(self.nodes[p] for p in m.pins[:-1])
        for m in self.lesson.modules:
            if m.op and self.nodes[m.pins[-1]] not in needed:
                return f"{m.label} is bypassed. Use its output {m.pins[-1]} in your circuit."
        for row in self.rows:
            if "?" in row.actual or len(row.levels) != len(self.nodes):
                return "Logic loop. Route feedback through a flip-flop so it has a stored value."
            if not row.passed:
                return f"At {row.inputs} I read {row.actual}. The target is {row.target}. Check the signal order."
        return ""

    def evaluate(self, inputs, target):
        values = {self.nodes["+"]: 1, self.nodes["-"]: 0}
        values.update({self.nodes[p]: v for p, v in inputs.items()})
        blocks = [m for m in self.lesson.modules if m.op]
        for _ in blocks:
            for m in blocks:
                args = m.pins[:-1]
                if m.op in ("MASK", "COPY"):
                    if self.nodes["V"] != self.nodes["+"] or self.nodes["G"] != self.nodes["-"]:
                        continue
                    args = args[2:]
                if all(self.nodes[p] in values for p in args):
                    bits = [values[self.nodes[p]] for p in args]
                    values[self.nodes[m.pins[-1]]] = int(FUNCTIONS[m.op](bits))
        levels = {p: values[n] for p, n in self.nodes.items() if n in values}
        actual = "".join(str(levels.get(p, "?")) for p in self.lesson.outputs)
        return Reading("".join(map(str, inputs.values())), target, actual, levels)
