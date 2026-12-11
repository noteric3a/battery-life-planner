"""Free-play components and a live snapshot of the current switch settings."""

from collections import Counter
from dataclasses import replace
from itertools import product
from typing import NamedTuple

from battery_quest.common.wiring import Connections, strip
from battery_quest.island.island_circuit import Circuit
from battery_quest.island.island_levels import Lesson, Module, button, led, part, resistance, switch
from battery_quest.island.island_meter import dc_sources, led_branches
from battery_quest.sandbox.sandbox_dc import solve_lamps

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
    """Validate a catalog key and identify the group that shares its pin numbering."""
    if not isinstance(key, str) or key not in CATALOG:
        raise ValueError("Unknown sandbox part.")
    module = CATALOG[key]
    if module.led:
        return "led"
    if module.ohms:
        return "resistor"
    return "gate" if module.op else key


def _numbers(family):
    """Return the permitted one-based IDs for a family of components."""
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
            module = replace(module, pins=(name,), power=f"{name}+")
        elif family == "gate":
            pins = tuple(p + SUFFIXES[i - 1] for p in module.pins)
            module = replace(module, pins=pins, power=pins[-1] + "+", ground=pins[-1] + "-")
        elif family != "switch":
            module = replace(module, pins=tuple(p + SUFFIXES[i - 1] for p in module.pins))
        parts.append(module)
    return Lesson("Sandbox", "", "", (), tuple(parts), inputs=" ".join(inputs))


class LedHint(NamedTuple):
    """Identify the affected LED terminals and explain a lighting fault."""

    anode: str
    cathode: str
    reason: str
    count: int


class TruthSample(NamedTuple):
    """Record the displayed outputs for one sandbox input combination."""

    inputs: str
    levels: dict
    lit: set
    unprotected: set
    short: bool = False


class SandboxCircuit(Circuit):
    """Simulate just the chosen inputs, without a target layout or a score."""

    def __init__(self, level, pins, wires, switch_open=False, bits=None):
        """Build the sandbox nets with the current input bits and switch continuity."""
        self.inputs = {p: (bits or {}).get(p, 0) for p in level.inputs.split() if p in pins}
        # A closed switch carries logic and power in either direction. Include
        # it in net connectivity and replay it as a component, not a jumper.
        contacts = (switch.pins,) if not switch_open and "S1" in pins else ()
        super().__init__(level, pins, wires, switch_open=True, contacts=contacts)
        self.led_hint = self.dim_led()

    def lamp_reading(self, values):
        """Only resistor-free routes are unsafe. Solve other branches independently."""
        _, bare = self.illuminate(values, bare_only=True)
        lit, volts = solve_lamps(self, values, bare)
        return lit, bare, volts

    def input_rows(self):
        """Sample the button settings without changing the live row or switch."""
        if self.short:
            return
        for values in product((0, 1), repeat=len(self.inputs)):
            bits = dict(zip(self.inputs, values, strict=True))
            yield self.rows[0] if bits == self.inputs else self.evaluate(bits, "")

    def truth_samples(self, switch_open):
        """Sweep every placed input, rebuilding nets once for the other switch position."""
        if "S1" not in self.pins:
            for row in self.input_rows():
                yield TruthSample(row.inputs, row.levels, row.lit, row.unprotected)
            return
        for closed in (0, 1):
            opened = not closed
            circuit = self if opened == switch_open else SandboxCircuit(
                self.lesson, self.pins, self.wires, opened, self.inputs
            )
            if circuit.short:
                for bits in product("01", repeat=len(self.inputs)):
                    yield TruthSample("".join((*bits, str(closed))), {}, set(), set(), True)
            else:
                for row in circuit.input_rows():
                    yield TruthSample(row.inputs + str(closed), row.levels, row.lit, row.unprotected)

    def unsafe_setting(self):
        """Look for a missing resistor masked by the current inputs, only on Run."""
        if not self.inputs or self.bare_leds or not any(m.led for m in self.parts):
            return None
        for row in self.input_rows():
            if row.unprotected:
                settings = ", ".join(f"{pin}={v}" for pin, v in zip(self.inputs, row.inputs, strict=True))
                return min(row.unprotected), settings
        return None

    def dim_led(self):
        """Find a dark LED or an unbranched string with two measurable ends."""
        if self.error:
            return None
        volts = self.rows[0].voltages
        for lamp in self.parts:
            if not lamp.led or lamp.pins[0] in self.lit:
                continue
            a, k = lamp.pins
            high, low = self.nodes[a], self.nodes[k]
            if high not in volts:
                continue
            # A dark string's middle pins float. Only its outer two pins have
            # a meaningful voltage difference. Resistors drop zero at rest.
            seen = {lamp}
            count, required = 1, lamp.profile.forward_v
            while low not in volts and self.branch_pins(low) == 2:
                onward = [(m, node) for m, node in self.edges[low] if m not in seen]
                if len(onward) != 1:
                    break
                component, low = onward[0]
                seen.add(component)
                if component.led:
                    k = component.pins[1]
                    count += 1
                    required += component.profile.forward_v
            if low not in volts or self.nodes[k] != low:
                continue
            available = volts[high] - volts[low]
            if 0.005 <= available <= required + 1e-9:
                subject = f"{lamp.label} needs" if count == 1 else f"{count} LEDs in series need"
                reason = f"{a} to {k} has {available:.2f} V. {subject} more than {required:.2f} V to light."
                return LedHint(a, k, reason, count)
        return None

    def open_end(self, pin):
        """Follow series resistors in either orientation, stopping at junctions and sources."""
        seen = set()
        while (node := self.nodes[pin]) not in seen:
            seen.add(node)
            if self.pin_counts[node] == 1:
                return pin
            if self.branch_pins(node) == 1:
                # A closed switch merges its two contacts in the simulation.
                # Follow just the jumpers to see which side has no connection.
                jumpers = Connections()
                for a, b in self.wires:
                    jumpers.join(strip(a), strip(b))
                wired = jumpers.root(strip(self.pins[pin]))
                return next((p for p in switch.pins if jumpers.root(strip(self.pins[p])) != wired), pin)
            if node in self.sources or self.branch_pins(node) != 2:
                break
            # Cross the next resistor, never the one we arrived through.
            resistor = next((m for m, _ in self.edges.get(node, ()) if m.ohms and pin not in m.pins), None)
            if not resistor:
                break
            left, right = resistor.pins
            pin = right if self.nodes[left] == node else left

    def open_led_end(self):
        """Give an optional tip for a partly wired LED. Ignore spare parts and open switches."""
        if self.error:
            return None
        for lamp in self.parts:
            if not lamp.led or lamp.pins[0] in self.lit:
                continue
            a, k = lamp.pins
            if all(self.pin_counts[self.nodes[p]] == 1 for p in lamp.pins):
                continue
            for start in (a, k):
                if not (pin := self.open_end(start)):
                    continue
                other = self.nodes[k if start == a else a]
                volts = self.rows[0].voltages.get(other)
                if (
                    volts is not None
                    and self.fixed_terminal(other)
                    and abs(volts - (5 if start == a else 0)) < 1e-9
                ):
                    return (
                        pin,
                        f"The path stops at {pin}. Check polarity too. {a} needs a higher voltage than {k}.",
                    )
                direction = "toward + or a signal output" if start == a else "toward ground (top −)"
                return (
                    pin,
                    f"{lamp.label} {a} has an open path at {pin}. Continue {direction} with a resistor in the loop.",
                )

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

    def probe_dc(self, red, black=None):
        """Read red minus black, using the ground rail for a quick hover reading."""
        hover = black is None
        if self.short:
            return "Short circuit" if hover else "Separate the shorted sources before measuring."
        sources = dc_sources(self, self.rows[0].levels)
        a, b = self.net(red), self.nodes["-"] if hover else self.net(black)
        nonlinear = bool({a, b} & led_branches(self, sources))
        volts = self.rows[0].voltages
        if not volts or (nonlinear and self.bare_leds):
            return "Voltage unavailable. Check the circuit."
        if a not in volts or b not in volts:
            return "Floating • no reference" if hover else "Floating probe. Check both connections."
        delta = volts[a] - volts[b]
        reading = (
            f"{LED_ESTIMATE}{round(delta, 3) or 0:.3f} V" if nonlinear else f"{round(delta, 2) or 0:.2f} V"
        )
        return reading + " to ground" if hover else reading

    def branch_pins(self, node):
        """A closed switch merges two strips without adding a branch."""
        return self.pin_counts[node] - sum(2 for a, _ in self.contacts if self.nodes[a] == node)

    def fixed_terminal(self, node):
        """A rail, or a lamp terminal tied only to rails through resistors."""
        if node in self.sources:
            return self.sources[node] in ("+", "-")
        ends = [other for part, other in self.edges[node] if part.ohms]
        return (
            bool(ends)
            and self.branch_pins(node) == len(ends) + 1
            and all(self.sources.get(end) in ("+", "-") for end in ends)
        )

    def check(self):
        """Evaluate the live inputs and identify the first circuit fault to explain."""
        if self.short:
            return self.short
        reading = self.evaluate(self.inputs, "")
        self.rows.append(reading)
        self.lit, self.unprotected = reading.lit, reading.unprotected
        if self.unprotected:
            pin = min(self.unprotected)
            return self.pin_error(pin, f"Add a resistor in series with the LED at {pin}.")
        if error := self.check_button_power():
            return error
        if error := self.check_gate_power():
            return error
        if not reading.voltages:
            return "Could not resolve this circuit. Try one LED branch at a time."
        for gate in self.blocks:
            for pin in gate.pins[:-1]:
                if self.signal_source(self.nodes[pin]) is None:
                    return self.input_error(
                        pin, f"Connect {gate.label} input {pin} to a powered button, rail or output."
                    )
        for gate in self.blocks:
            output = gate.pins[-1]
            if output not in reading.levels:
                return self.logic_loop(output, reading.levels)
        # A dark LED on a logic output may be intentional. Diagnose reversed
        # polarity only on a branch tied to the fixed supply rails.
        volts = reading.voltages
        for lamp in self.parts:
            if not lamp.led:
                continue
            a, k = lamp.pins
            left, right = self.nodes[a], self.nodes[k]
            if left == right:
                # Wires are replayed first. A switch alone may intentionally
                # shunt the lamp, but a permanent jumper will bypass it even when open.
                hole = self.conflicting_lead([{a: 0, k: 1}])
                if self.fault_wire:
                    self.fault_hole = hole
                    return f"{a} and {k} are joined. This bypasses the LED, so both legs have the same voltage."
                continue
            if left not in volts or right not in volts or volts[left] >= volts[right] - 1e-9:
                continue
            if self.fixed_terminal(left) and self.fixed_terminal(right):
                return self.polarity_error(lamp)
        return ""
