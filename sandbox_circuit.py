"""Free-play components and a live snapshot of the current switch settings."""

from collections import Counter
from dataclasses import replace

from bench_meter import solve_network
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
LED_ESTIMATE = "LED branch ≈ "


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

    def evaluate(self, inputs, target):
        """Use continuity for safety, then check which LEDs have enough voltage."""
        row = super().evaluate(inputs, target)
        if row.unprotected:
            return row
        fixed = {self.nodes[pin]: 5 * value for pin, value in row.levels.items()}
        resistors = []
        candidates = {}
        for module in self.parts:
            if module.ohms:
                a, b = (self.nodes[p] for p in module.pins)
                resistors.append((a, b, 1 / module.ohms))
            elif module.led and module.pins[0] in row.lit:
                a, k = module.pins
                candidates[a] = self.nodes[a], self.nodes[k], module.profile.forward_v

        # Start with every forward path connected so series LEDs share current.
        # A conducting LED drops Vf plus a small slope resistance (1 ohm).
        # Its branch current is (Va - Vk - Vf) / 1 ohm. Recheck adjacent
        # branches after each change, since one LED can pull a shared tap down.
        active = frozenset(candidates)
        tried = set()
        while active not in tried and len(tried) <= 2 * len(candidates):
            tried.add(active)
            branches = resistors.copy()
            injections = Counter()
            for pin in active:
                a, k, drop = candidates[pin]
                branches.append((a, k, 1.0))
                injections[a] += drop
                injections[k] -= drop
            solution, _ = solve_network(branches, fixed, injections=injections)
            volts = {node: float(v.real) for node, v in solution.items()}
            forward = frozenset(
                pin
                for pin, (a, k, drop) in candidates.items()
                if a in volts and k in volts and volts[a] - volts[k] > drop + 1e-9
            )
            if forward == active:
                row.voltages = volts
                row.lit = set(forward)
                break
            active = forward
        return row

    def dim_led(self):
        """Explain a low positive voltage without calling a logic zero a fault."""
        if self.short or not self.rows[0].voltages:
            return None
        volts = self.rows[0].voltages
        for module in self.parts:
            if not module.led or module.pins[0] in self.lit:
                continue
            a, k = module.pins
            high, low = self.nodes[a], self.nodes[k]
            if high in volts and low in volts:
                available = volts[high] - volts[low]
                if 0.005 <= available <= module.profile.forward_v + 1e-9:
                    return a, (
                        f"{module.label} off. {a} to {k} has {available:.2f} V. "
                        f"It needs more than {module.profile.forward_v:.2f} V to light."
                    )
        return None

    def measured_divider(self, tips):
        """Identify a simple divider by connectivity, regardless of placement or pin order."""
        if len(tips) != 2 or len(self.parts) != 2 or self.short:
            return None
        tap, reference = map(self.net, tips)
        divider = self.divider()
        if divider and reference == self.nodes["-"] and tap == divider[0]:
            return divider[1:]

    def divider(self):
        """Find two resistors with a common tap between the supply rails."""
        high, low = self.nodes["+"], self.nodes["-"]
        resistors = [m for m in self.parts if m.ohms]
        if self.short or len(resistors) != 2:
            return None
        for upper, lower in (resistors, resistors[::-1]):
            top = {self.nodes[p] for p in upper.pins}
            bottom = {self.nodes[p] for p in lower.pins}
            taps = (top & bottom) - {high, low}
            if high in top and low in bottom and taps:
                return taps.pop(), upper, lower

    def divider_experiment(self):
        """Carry the level 5 lesson into an optional hands-on LED experiment."""
        if len(self.parts) not in (2, 3) or not (split := self.divider()):
            return None
        tap, upper, lower = split
        pin = next(p for p in upper.pins if self.nodes[p] == tap)
        if len(self.parts) == 2:
            return f"Place a blue LED. Connect its A pin to {pin} and K to top −. Will it light?"
        lamp = next((m for m in self.parts if m.led), None)
        if not lamp or self.error:
            return None
        a, k = lamp.pins
        for end, dest, label in ((a, tap, pin), (k, self.nodes["-"], "top −")):
            if self.nodes[end] != dest:
                if self.pin_counts[self.nodes[end]] == 1:
                    return f"Connect {end} to {label}. The top resistor limits the current through the LED."
                return None
        unloaded = 5 * lower.ohms / (upper.ohms + lower.ohms)
        if a in self.lit:
            return f"The LED draws current and lowers the tap from {unloaded:.2f} V. Probe {pin} and top − to see how far."
        if unloaded > CATALOG["red"].profile.forward_v:
            return "Drop a red LED onto this LED. It needs less voltage. The wires stay in place."
        return f"Try a smaller resistor at {upper.pins[0]} or a larger one at {lower.pins[0]} to raise the tap voltage."
        return None

    def probe_dc(self, red, black=None):
        """Read red minus black, using the ground rail for a quick hover reading."""
        hover = black is None
        if self.short:
            return "Short circuit" if hover else "Separate the shorted sources before measuring."
        sources = dc_sources(self, self.rows[0].levels)
        a, b = self.net(red), self.nodes["-"] if hover else self.net(black)
        nonlinear = bool({a, b} & led_branches(self, sources))
        volts = self.rows[0].voltages
        if volts is not None:
            if a not in volts or b not in volts:
                return "Floating • no reference" if hover else "Floating probe. Check both connections."
            delta = volts[a] - volts[b]
        else:
            # Never show guessed LED voltages on an unsafe or unresolved board.
            if nonlinear:
                return "LED branch • voltage unavailable"
            high, low = solve(self, a, sources), solve(self, b, sources)
            if high is None or low is None:
                return "Floating • no reference" if hover else "Floating probe. Check both connections."
            delta = high[0] - low[0]
        reading = (
            f"{LED_ESTIMATE}{round(delta, 3) or 0:.3f} V" if nonlinear else f"{round(delta, 2) or 0:.2f} V"
        )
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
