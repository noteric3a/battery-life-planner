"""Free-play components and a live snapshot of the current switch settings."""

from collections import Counter
from dataclasses import replace

from island_circuit import Circuit
from island_levels import Lesson, Module, button, led, part, resistance, switch
from island_meter import solve

CATALOG = {
    "red": led("A K"),
    "green": led("A K", True),
    "blue": Module("Blue LED", ("A", "K"), product="Blue LED 5 mm"),
    **{f"r{value}": resistance("R T", value) for value in (220, 330, 680, 1000)},
    "switch": switch,
    "button": button,
    "not": part("NOT", "X O", "NOT"),
    **{op.lower(): part(op, "X Y O", op) for op in ("AND", "OR", "XOR", "NAND", "NOR")},
}

# Pin prefixes identify the family. A green and red LED must never both be A1.
SUFFIXES = "123456789abcdefghijklmnopqrstuvwxyz"
BUTTONS = "ABCD"


def _family(key):
    if not isinstance(key, str) or key not in CATALOG:
        raise ValueError("Unknown sandbox part.")
    module = CATALOG[key]
    if module.led:
        return "led"
    if module.ohms:
        return "resistor"
    return "gate" if module.op else key


def _numbers(family):
    limit = {"switch": 1, "button": len(BUTTONS)}.get(family, len(SUFFIXES))
    return range(1, limit + 1)


def next_id(keys, ids, key):
    """Reuse the first free number, preserving labels on parts already placed."""
    family = _family(key)
    used = {i for other, i in zip(keys, ids, strict=True) if _family(other) == family}
    return next((i for i in _numbers(family) if i not in used), None)


def make_level(keys, ids=None):
    """Build a tray in placement order. Sparse IDs survive removals and reloads."""
    if ids is None:
        counts = Counter()
        ids = []
        for key in keys:
            family = _family(key)
            counts[family] += 1
            ids.append(counts[family])
    parts, inputs, used = [], [], set()
    for key, i in zip(keys, ids, strict=True):
        family = _family(key)
        if type(i) is not int or i not in _numbers(family) or (family, i) in used:
            raise ValueError("Invalid sandbox part number.")
        used.add((family, i))
        module = CATALOG[key]
        if family == "button":
            name = BUTTONS[i - 1]
            inputs.append(name)
            module = replace(module, pins=(name,))
        elif family != "switch":
            module = replace(module, pins=tuple(p + SUFFIXES[i - 1] for p in module.pins))
        parts.append(module)
    return Lesson("Sandbox", "", "", (), tuple(parts), inputs=" ".join(inputs))


class SandboxCircuit(Circuit):
    """Simulate just the chosen inputs, without a target layout or a score."""

    def __init__(self, level, pins, wires, switch_open=False, bits=None):
        self.inputs = {p: (bits or {}).get(p, 0) for p in level.inputs.split() if p in pins}
        # A closed switch carries logic and power in either direction. Include
        # it in net connectivity and replay it as a component, not a jumper.
        contacts = (switch.pins,) if not switch_open and "S1" in pins else ()
        super().__init__(level, pins, wires, switch_open=True, contacts=contacts)

    def probe_dc(self, red, black):
        """Read red minus black on resistor networks and driven logic pins."""
        if self.short:
            return "Separate the shorted sources before measuring."
        sources = {self.nodes[p]: (5 * value, 0) for p, value in self.rows[0].levels.items()}
        # The continuity model knows when LEDs light but cannot resolve voltage
        # inside a nonlinear branch. Stop at driven nodes, which are known.
        led_nodes = {self.nodes[p] for part in self.parts if part.led for p in part.pins}
        a, b = self.net(red), self.net(black)
        seen = set(sources)
        queue = [a, b]
        while queue:
            node = queue.pop()
            if node in seen:
                continue
            if node in led_nodes:
                return "LED branch. Probe a driven pin or a resistor divider instead."
            seen.add(node)
            queue.extend(other for part, other in self.edges[node] if part.ohms)
        high, low = solve(self, a, sources), solve(self, b, sources)
        if high is None or low is None:
            return "Floating probe. Check that both strips connect to the circuit."
        return f"{round(high[0] - low[0], 2) or 0:.2f} V"

    def check(self):
        if self.short:
            return self.short
        reading = self.evaluate(self.inputs, "")
        self.rows.append(reading)
        self.lit, self.unprotected = reading.lit, reading.unprotected
        if self.unprotected:
            pin = min(self.unprotected)
            return self.pin_error(pin, f"Add a resistor in series with the LED at {pin}.")
        for gate in self.blocks:
            for pin in gate.pins[:-1]:
                if self.nodes[pin] not in self.sources:
                    return self.pin_error(
                        pin, f"Connect {gate.label} input {pin} to a button, rail or output."
                    )
        for gate in self.blocks:
            output = gate.pins[-1]
            if output not in reading.levels:
                return self.pin_error(output, f"Logic loop at {output}. Break the feedback path.")
        # A dark LED on a logic output may be intentional. Diagnose reversed
        # polarity only on a branch tied to the fixed supply rails.
        for lamp in self.parts:
            if lamp.led:
                a, k = lamp.pins
                direct = self.nodes[k] == self.nodes["+"] and self.nodes[a] == self.nodes["-"]
                if direct or self.led_source((k, a)) == self.nodes["+"]:
                    return self.polarity_error(lamp)
        return ""
