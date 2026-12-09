"""Free-play components and a live snapshot of the current switch settings."""

from collections import Counter
from dataclasses import replace

from island_circuit import Circuit
from island_levels import Lesson, Module, button, led, part, resistance, switch
from island_meter import dc_sources, led_branches, solve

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

    def measured_divider(self, tips):
        """Identify a simple divider by connectivity, regardless of placement or pin order."""
        if len(tips) != 2 or len(self.parts) != 2 or self.short:
            return None
        tap, reference = map(self.net, tips)
        high, low = self.nodes["+"], self.nodes["-"]
        if reference != low or tap in (high, low):
            return None
        branches = {
            frozenset(self.nodes[p] for p in resistor.pins): resistor
            for resistor in self.parts
            if resistor.ohms
        }
        upper = branches.get(frozenset((high, tap)))
        lower = branches.get(frozenset((tap, low)))
        if upper and lower:
            return upper, lower
        return None

    def probe_dc(self, red, black=None):
        """Read red minus black, using the ground rail for a quick hover reading."""
        hover = black is None
        if self.short:
            return "Short circuit" if hover else "Separate the shorted sources before measuring."
        sources = dc_sources(self, self.rows[0].levels)
        # The continuity model knows when LEDs light but cannot resolve voltage
        # inside a nonlinear branch. Stop at driven nodes, which are known.
        a, b = self.net(red), self.nodes["-"] if hover else self.net(black)
        if {a, b} & led_branches(self, sources):
            if hover:
                return "LED branch • voltage unavailable"
            return "LED branch. Probe a driven pin or a resistor divider instead."
        high, low = solve(self, a, sources), solve(self, b, sources)
        if high is None or low is None:
            if hover:
                return "Floating • no reference"
            return "Floating probe. Check that both strips connect to the circuit."
        reading = f"{round(high[0] - low[0], 2) or 0:.2f} V"
        return reading + " to ground" if hover else reading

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
                return self.logic_loop(output, reading.levels)
        # A dark LED on a logic output may be intentional. Diagnose reversed
        # polarity only on a branch tied to the fixed supply rails.
        for lamp in self.parts:
            if lamp.led:
                a, k = lamp.pins
                direct = self.nodes[k] == self.nodes["+"] and self.nodes[a] == self.nodes["-"]
                if direct or self.led_source((k, a)) == self.nodes["+"]:
                    return self.polarity_error(lamp)
        return ""
