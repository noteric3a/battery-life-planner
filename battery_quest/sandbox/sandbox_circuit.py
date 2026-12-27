"""Free-play components and a live snapshot of the current switch settings."""

from collections import Counter, defaultdict
from dataclasses import replace
from functools import cached_property
from itertools import combinations, product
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
            module = part(module.label, " ".join(pins), module.op)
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


class Caution(NamedTuple):
    """Show the same finding beside the part, the loose wire and the checked pin."""

    title: str
    line: str

    @property
    def message(self):
        return f"{self.title}. {self.line}"


class OutputConflict(NamedTuple):
    """Two terminals that would independently drive one connection."""

    first: str
    second: str

    @property
    def rail(self):
        return next((pin for pin in self if pin in ("+", "-")), None)

    @property
    def caution(self):
        if self.rail:
            pin = self.second if self.rail == self.first else self.first
            voltage = "5 V" if self.rail == "+" else "0 V"
            return Caution(f"{pin} meets {voltage}", f"{pin} is an output. Keep it off the supply row.")
        return Caution(f"{self.first} meets {self.second}", "Both are outputs. Keep them on separate strips.")


class ProbeIssue(NamedTuple):
    """A missing reference may call for a probe move or a change of input."""

    message: str
    move: str | None = None
    enable: tuple | None = None
    gate: Module | None = None
    downstream: str | None = None


class EnableHint(NamedTuple):
    """A gate holds EN high. A single button may release it without rewiring."""

    output: str
    source: str
    button: str | None
    advice: str
    row: str | None = None


class TruthSample(NamedTuple):
    """Record the displayed outputs for one sandbox input combination."""

    inputs: str
    levels: dict
    lit: set
    unprotected: set
    short: bool = False
    disabled: frozenset = frozenset()
    reading: str | None = None
    enabled: frozenset = frozenset()
    not_volts: tuple[tuple[str, str], ...] = ()
    probed_not: tuple[str, ...] = ()


class SandboxCircuit(Circuit):
    """Simulate just the chosen inputs, without a target layout or a score."""

    def __init__(self, level, pins, wires, switch_open=False, bits=None, *, _preview=False):
        """Build the sandbox nets with the current input bits and switch continuity."""
        self.inputs = {p: (bits or {}).get(p, 0) for p in level.inputs.split() if p in pins}
        self._supply_checks = None
        self.enable_sources = {}
        self.held_enable = None
        self.switch_open = switch_open
        # A closed switch carries logic and power in either direction. Include
        # it in net connectivity and replay it as a component, not a jumper.
        contacts = (switch.pins,) if not switch_open and "S1" in pins else ()
        super().__init__(level, pins, wires, switch_open=True, contacts=contacts)
        self.led_hint = self.dim_led()
        self.disabled = self.inverter_outputs(self.rows[0], enable_bit=1) if self.rows else frozenset()
        self.enable_buttons = {}
        for gate in self.blocks:
            if gate.enable and gate not in self.gate_supply_faults and not self.short:
                source = self.signal_source(self.nodes[gate.enable])
                if source in self.inputs:
                    self.enable_buttons[gate.pins[-1]] = source
        # Only a fully solved snapshot offers advice. A preview must never preview itself.
        if not _preview:
            self._supply_checks = {}
            if self.error and (warning := self.supply_caution(self.fault_hole)):
                self.error = warning.message

    def supply_caution(self, contact):
        """Check once per connected group, including other pads sharing its supply."""
        if not contact or self._supply_checks is None or self.short:
            return
        node = self.net(contact)
        if node in self.sources:
            return
        if node not in self._supply_checks:
            feeds = [(part, pin, rail) for part in self.parts for pin, rail in part.supply if self.nodes[pin] == node]
            if feeds and self.bare_leds:
                self._supply_checks[node] = self.lamp_caution
            elif feeds:
                self._supply_checks[node] = self.check_feed(contact, feeds)
            else:
                self._supply_checks[node] = None
        return self._supply_checks[node]

    @cached_property
    def driver_groups(self):
        """Include mounted drivers whose supply is missing as well as live ones."""
        groups = defaultdict(list)
        for pin in self.lesson.drivers:
            if pin in self.nodes:
                groups[self.nodes[pin]].append(pin)
        return groups

    def output_caution(self, start, end):
        """Warn when joining two driver groups, even if one has no power yet."""
        if conflict := self.crossed_outputs(start, end):
            return conflict.caution

    def crossed_outputs(self, start, end):
        """Identify the driver on each proposed side of an unresolved join."""
        if not start or not end or self.short:
            return
        a, b = self.net(start), self.net(end)
        if a == b:
            return
        left, right = self.driver_groups.get(a), self.driver_groups.get(b)
        if left and right and not (a in self.sources and b in self.sources):
            # Preserve the existing live-source diagnostic whenever both drive.
            first = self.sources.get(a) or next((p for p in left if strip(self.pins[p]) == strip(start)), left[0])
            second = self.sources.get(b) or next((p for p in right if strip(self.pins[p]) == strip(end)), right[0])
            order = self.lesson.drivers
            return OutputConflict(*sorted((first, second), key=order.index))

    @cached_property
    def wired_output_conflict(self):
        """Find a dormant conflict already wired on the board."""
        if not self.short:
            for pins in self.driver_groups.values():
                if len(pins) > 1:
                    return OutputConflict(*pins[:2])

    def output_repair(self, conflict):
        """Find the junction that first joined those drivers, without changing the simulation."""
        return self.find_conflicting_lead([dict(zip(conflict, (0, 1), strict=True))])

    @property
    def lamp_caution(self):
        if self.bare_leds:
            return Caution(f"Protect LED {min(self.bare_leds)}", "Add a resistor in its path.")

    def check_feed(self, contact, feeds):
        """Ask what connecting this supply would do, without changing any live wire."""
        # EN can intentionally share a fixed supply. Only suggest a low EN on its own.
        rails = {rail for part, pin, rail in feeds if pin != part.enable}
        if len(rails) > 1:
            return Caution("Mixed supplies", "Keep power and ground apart.")
        for part, pin, _ in feeds:
            output = part.pins[-1]
            if self.nodes[output] == self.nodes[pin]:
                return Caution(f"{output} meets {pin}", "Keep the output separate.")
            for driver in self.lesson.drivers:
                if driver != output and self.nodes.get(driver) == self.nodes[output]:
                    other = {"+": "5 V", "-": "0 V"}.get(driver, driver)
                    return Caution(f"{output} meets {other}", "Keep sources apart.")
        if not any(m.led for m in self.parts):
            return
        target = self.pins[next(iter(rails), "-")]
        trial = SandboxCircuit(self.lesson, self.pins, (*self.wires, (contact, target)),
                               self.switch_open, self.inputs, _preview=True)
        if trial.short:
            return Caution("Check the wires", "Keep sources apart.")
        unsafe = trial.unsafe_setting()
        if trial.bare_leds or unsafe:
            lamp = min(trial.bare_leds) if trial.bare_leds else unsafe[0]
            return Caution(f"Check LED {lamp}", "Is there a resistor in its path?")

    def supply_target(self, contact):
        """Withhold automatic Aim and gold rail markers, never block manual wiring."""
        target = super().supply_target(contact)
        if target and not self.supply_caution(contact):
            return target

    def supply_step(self, pin, rail):
        if warning := self.supply_caution(self.pins.get(pin)):
            return warning.message
        return super().supply_step(pin, rail)

    def supply_error(self, pin, rail, message):
        """Diagnose the bad lead first. Recheck the new supply when the lead is lifted."""
        note = super().supply_error(pin, rail, message)
        if self.wrong_feed(pin, rail):
            return self.supply_step(pin, rail)
        return note

    def inverter_outputs(self, row, *, enable_bit):
        """The case follows EN, even with a low output or a missing input."""
        return frozenset(
            m.pins[-1] for m in self.blocks
            if m.enable and m not in self.gate_supply_faults and row.levels.get(m.enable) == enable_bit
        )

    def inverter_controls(self):
        """Identify the IN and EN buttons only if their roles are unambiguous across the table."""
        if "S1" in self.pins or self.short or len(self.blocks) != 1:
            return {}
        gate = self.blocks[0]
        if not gate.enable:
            return {}
        data = self.signal_source(self.nodes[gate.pins[0]])
        enable = self.signal_source(self.nodes[gate.enable])
        if data != enable and {data, enable} == self.inputs.keys():
            return {data: "IN", enable: "EN"}
        return {}

    @property
    def disabled_by_button(self):
        """Distinguish a live input choice from a wiring fault at the enable pin."""
        for gate in self.blocks:
            output = gate.pins[-1]
            if output in self.disabled and output in self.enable_buttons and self.pins[gate.enable] == self.fault_hole:
                return output, self.enable_buttons[output]

    def probed_inverters(self, tips):
        """Prefer red, then black, including equivalent contacts across a closed switch."""
        if not tips or len(tips) != 2:
            return ()
        outputs = {self.nodes[m.pins[-1]]: m.pins[-1] for m in self.blocks
                   if m.enable and m not in self.gate_supply_faults}
        return tuple(outputs[node] for h in tips if (node := self.net(h)) in outputs)

    def enable_hint(self, gate):
        """Find the smallest safe button change that restores a driven NOT output."""
        output = gate.pins[-1]
        source = self.enable_sources[output]
        # There are at most four buttons. Keep the switch in its current position.
        for size in range(1, len(self.inputs) + 1):
            for changes in combinations(self.inputs, size):
                bits = self.inputs | {p: 1 - self.inputs[p] for p in changes}
                values = self.propagate(bits, self.nodes)
                if self.nodes[output] not in values or self.illuminate(values, bare_only=True)[1]:
                    continue
                row = "".join(map(str, bits.values()))
                if "S1" in self.pins:
                    row += str(int(not self.switch_open))
                if size == 1:
                    button, = changes
                    note = f"Click {button} to make {source} send 0 and enable NOT."
                    return EnableHint(output, source, button, note, row)
                return EnableHint(output, source, None, f"Try row {row} in the truth table to enable NOT.", row)
        return EnableHint(output, source, None, f"Check what feeds {source}. EN needs a 0 to light NOT.")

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

    def truth_samples(self, switch_open, tips=None):
        """Read the parked probes on each solved row, including the other switch position."""
        switched = "S1" in self.pins
        for opened in ((True, False) if switched else (switch_open,)):
            suffix = str(int(not opened)) if switched else ""
            circuit = self if opened == switch_open else SandboxCircuit(
                self.lesson, self.pins, self.wires, opened, self.inputs
            )
            if circuit.short:
                for bits in product("01", repeat=len(self.inputs)):
                    yield TruthSample("".join(bits) + suffix, {}, set(), set(), short=True)
            else:
                probed = circuit.probed_inverters(tips)
                for row in circuit.input_rows():
                    # The switch can change which strips are joined. Read the pin on
                    # this row's circuit, independently of either parked probe.
                    disabled = circuit.inverter_outputs(row, enable_bit=1)
                    enabled = circuit.inverter_outputs(row, enable_bit=0)
                    outputs = tuple((pin, circuit.row_voltage(row, circuit.pins[pin]))
                                    for pin in sorted(disabled | enabled))
                    yield TruthSample(
                        row.inputs + suffix, row.levels, row.lit, row.unprotected,
                        disabled=disabled, enabled=enabled, not_volts=outputs, probed_not=probed,
                        reading=circuit.row_voltage(row, *tips) if tips and len(tips) == 2 else None,
                    )

    def unsafe_setting(self):
        """Look for a missing resistor masked by the current inputs."""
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

    @property
    def first_lamp(self):
        """Offer a series example only for one lamp alone or with one resistor."""
        if not self.short and len(self.parts) <= 2:
            lamp = next((m for m in self.parts if m.led), None)
            if lamp and all(m == lamp or m.ohms for m in self.parts):
                return lamp

    @property
    def lamp_layouts(self):
        """Include both resistor orientations and both placements around the lamp."""
        if len(self.parts) != 2 or not (lamp := self.first_lamp):
            return ()
        a, k = lamp.pins
        pins = next(m.pins for m in self.parts if m.ohms)
        return tuple(
            plan for r, t in (pins, pins[::-1])
            for plan in ((("+", r), (t, a), (k, "-")), (("+", a), (k, r), (t, "-")))
        )

    def bare_lamp_lead(self):
        """Identify a lead whose removal really breaks the direct path across the rails."""
        if not self.bare_leds or not (lamp := self.first_lamp):
            return
        for pin in reversed(lamp.pins):
            terminal = strip(self.pins[pin])
            for wire in reversed(self.wires):
                end = next((h for h in wire if strip(h) == terminal), None)
                if not end:
                    continue
                trial = Connections()
                for a, b in self.wires:
                    if (a, b) != wire:
                        trial.join(strip(a), strip(b))
                rail = "+" if pin == lamp.pins[0] else "-"
                if trial.root(terminal) != trial.root(strip(self.pins[rail])):
                    return wire, end

    def measured_gate(self, tips):
        """Find the driven gate output on the red probe, referenced to ground."""
        if len(tips) != 2 or not self.rows or self.net(tips[1]) != self.nodes["-"]:
            return None
        node = self.net(tips[0])
        for gate in self.blocks:
            if self.nodes[gate.pins[-1]] == node and all(pin in self.rows[0].levels for pin in gate.pins):
                return gate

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

    def floating_probe(self, red, black):
        """Identify the undriven tip and any live control that can restore it."""
        a, b = self.net(red), self.net(black)
        volts = self.rows[0].voltages
        if a not in volts and b not in volts:
            return ProbeIssue("Floating probes. Neither tip has a reference.", move="Clear tips")
        color, node = ("red", a) if a not in volts else ("black", b)
        for pin, button in self.enable_buttons.items():
            if pin in self.disabled and self.nodes[pin] == node:
                return ProbeIssue(f"Floating output at {pin}. EN is high.", enable=(pin, button))
        for gate in self.blocks:
            output = gate.pins[-1]
            if self.nodes[output] == node and output not in self.rows[0].levels:
                if recovery := self.upstream_probe_enable(gate, red, black):
                    source, button = recovery
                    return ProbeIssue(f"Floating output at {output}. {button} holds {source} off.",
                                      enable=recovery, downstream=output)
                return ProbeIssue(f"Floating output at {output}. Check the gate.", gate=gate)
        return ProbeIssue(f"Floating {color} probe. This strip has no reference.", move=f"Move {color}")

    def upstream_probe_enable(self, gate, red, black):
        """Check whether one button restores this NOT and the parked voltage reading."""
        levels = self.rows[0].levels
        if not gate.enable or gate in self.gate_supply_faults or levels.get(gate.enable) != 0:
            return
        source = self.sources.get(self.nodes[gate.pins[0]])
        button = self.enable_buttons.get(source)
        if source not in self.disabled or not button:
            return
        trial = self.probe_enable_trials.get(button)
        if trial and gate.pins[-1] in trial.levels and self.row_voltage(trial, red, black) not in ("—", "FLOAT"):
            return source, button

    @cached_property
    def probe_enable_trials(self):
        """Share safe trial results across frames of the same circuit and input state."""
        trials = {}
        buttons = {self.enable_buttons[pin] for pin in self.disabled if pin in self.enable_buttons}
        for button in buttons:
            trial = self.evaluate(self.inputs | {button: 0}, "")
            if not trial.unprotected:
                trials[button] = trial
        return trials

    def row_voltage(self, row, red, black=None):
        """Use this row's sources, LED protection and voltage solution, even during a preview."""
        a, b = self.net(red), self.nodes["-"] if black is None else self.net(black)
        sources = dc_sources(self, row.levels)
        nonlinear = bool({a, b} & led_branches(self, sources))
        volts = row.voltages
        if not volts or (nonlinear and row.unprotected):
            return "—"
        if a not in volts or b not in volts:
            return "FLOAT"
        delta = volts[a] - volts[b]
        return f"≈ {round(delta, 3) or 0:.3f} V" if nonlinear else f"{round(delta, 2) or 0:.2f} V"

    def probe_dc(self, red, black=None):
        """Read red minus black, using the ground rail for a quick hover reading."""
        hover = black is None
        if self.short:
            return "Short circuit" if hover else "Separate the shorted sources before measuring."
        reading = self.row_voltage(self.rows[0], red, black)
        if reading == "—":
            return "Voltage unavailable. Check the circuit."
        if reading == "FLOAT":
            return "Floating • no reference" if hover else self.floating_probe(red, black).message
        if reading.startswith("≈ "):
            reading = LED_ESTIMATE + reading.removeprefix("≈ ")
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
        outputs = {m.pins[-1] for m in self.blocks}
        self.enable_sources = {
            gate.pins[-1]: driver for gate in self.blocks
            if gate.enable and (driver := self.signal_source(self.nodes[gate.enable])) in outputs
        }
        if error := self.check_gate_power(controlled_outputs=self.enable_sources):
            return error
        if not reading.voltages:
            return "Could not resolve this circuit. Try one LED branch at a time."
        for gate in self.blocks:
            for pin in gate.pins[:-1]:
                if self.signal_source(self.nodes[pin]) is None:
                    return self.input_error(
                        pin, f"Connect {gate.label} input {pin} to a powered button, rail or output."
                    )
        # A known high can release a whole chain. Check it before tracing loops.
        for gate in self.blocks:
            if gate.pins[-1] in self.enable_sources and reading.levels.get(gate.enable) == 1:
                hint = self.held_enable = self.enable_hint(gate)
                return self.pin_error(gate.enable, f"{hint.source} sends 1 to EN. {hint.advice}")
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
