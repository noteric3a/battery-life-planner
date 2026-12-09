"""Signal Island circuit checker. No graphics, coordinates, or reference wire lists."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import chain, product

from logic import OPERATIONS
from wiring import TOP_MINUS, TOP_PLUS, Connections, hole, strip

FUNCTIONS = {**OPERATIONS, "COPY": lambda bits: bits[0], "MASK": lambda bits: bits[0] and not bits[1]}

# Distinguish an open supply, signal or measurement lead from a broken load path.
OPEN_PINS = {
    "M": "M is floating. Connect the meter to the point you want to measure.",
    "W": "The wave source W is disconnected. It needs its own resistor to the mixer.",
    "Z": "The −5 V supply Z is disconnected. The blue rail supplies 0 V.",
    "7": "Pin 7 has no positive supply. Check the top + rail on board 1.",
    "2": "The feedback path is open. Pin 2 needs to sense the output voltage.",
    "3": "The amplifier input at pin 3 is floating. Check the divider tap.",
}


def score(wires, par, hints):
    """One penalty for a nonminimal layout. Credit is awarded only after a pass."""
    return max(1, 3 - hints - 0.5 * (wires > par))


def part_name(part):
    if part.ohms:
        return f"{part.label} resistor"
    return "switch" if part.label == "Closed switch" else part.label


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
    voltages: dict | None = None  # DC potentials for this Sandbox input combination.

    @property
    def passed(self):
        return self.target == self.actual

    def first_difference(self, outputs):
        return next(
            (pin, actual, target)
            for pin, actual, target in zip(outputs, self.actual, self.target, strict=True)
            if actual != target
        )


class Circuit:
    def __init__(self, lesson, pins, wires, switch_open=False, *, contacts=()):
        self.lesson = lesson
        self.pins = pins
        self.wires = tuple(wires)
        self.contacts = contacts
        self.fault_hole = None
        self.fault_wire = None
        self.links = Connections()
        for a, b in self.wires:
            self.links.join(strip(a), strip(b))
        for a, b in contacts:
            self.links.join(strip(pins[a]), strip(pins[b]))
        self.nodes = {p: self.net(h) for p, h in pins.items()}
        self.pin_counts = Counter(self.nodes.values())
        self.parts = [m for m in lesson.modules if m.pins[0] in pins]
        self.blocks = [m for m in self.parts if m.op]
        self.sources = {}
        self.edges = defaultdict(list)
        self.rows = []
        self.lit, self.unprotected = set(), set()
        self.short = self.connect_parts(switch_open)
        self.error = self.check()
        # Safety checks also cover LED paths that only conduct on another input row.
        self.bare_leds = self.unprotected.union(*(r.unprotected for r in self.rows))
        if self.bare_leds:
            self.fault_hole = pins[min(self.bare_leds)]
            self.fault_wire = None

    def conflicting_lead(self, layouts):
        """Find the first jumper that makes every candidate pin grouping impossible.

        Replay the player's leads in order. One named terminal per joined strip
        suffices because the surviving layouts already agree on earlier joins.
        """
        terminal = {strip(self.pins[p]): p for p in layouts[0]}
        links = Connections()
        contacts = ((self.pins[x], self.pins[y]) for x, y in self.contacts)
        for index, (a, b) in enumerate(chain(self.wires, contacts)):
            left, right = links.root(strip(a)), links.root(strip(b))
            if left == right:
                continue
            links.join(left, right)
            if left not in terminal:
                continue
            if right not in terminal:
                terminal[right] = terminal[left]
                continue
            x, y = terminal[left], terminal[right]
            layouts = [layout for layout in layouts if layout[x] == layout[y]]
            if not layouts:
                # A closed switch can complete the short without being a removable jumper.
                if index < len(self.wires):
                    self.fault_wire = (a, b)
                return b

    def pin_error(self, pin, message):
        self.fault_hole = self.pins[pin]
        return message

    def connect_parts(self, switch_open):
        """Only jumpers and a closed switch are direct connections."""
        for p in self.lesson.drivers:
            if p not in self.nodes:
                continue
            node = self.nodes[p]
            if node in self.sources:
                other = self.sources[node]
                self.fault_hole = self.conflicting_lead([{other: 0, p: 1}]) or self.pins[p]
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
                return self.pin_error(
                    m.pins[0], "Short circuit! The closed switch joins the two supply rails."
                )
            self.edges[a].append((m, b))
            if not m.led:
                self.edges[b].append((m, a))
        return ""

    def illuminate(self, values, *, bare_only=False):
        """Trace forward paths independently of lesson goals, even during placement.

        A path ends at the next driven node. The trainer uses ideal 5 V highs
        and the catalog forward drops. This is a continuity model, not SPICE.
        """
        lit, bare = set(), set()
        if not any(m.led for m in self.parts):
            return lit, bare
        for origin, high in values.items():
            if not high:
                continue
            # Parallel chains can have millions of electrically equivalent
            # routes. For LED safety only the presence of resistance matters.
            visited = set()
            pending = [(origin, frozenset({origin}), 5.0, frozenset(), False)]
            while pending:
                node, seen, headroom, lamps, protected = pending.pop()
                state = (node, seen, lamps, protected)
                if state in visited:
                    continue
                visited.add(state)
                for m, dest in self.edges[node]:
                    if dest in seen or (bare_only and m.ohms):
                        continue
                    volts = headroom - (m.profile.forward_v if m.led else 0)
                    if volts <= 0:
                        continue
                    branch = lamps | {m.pins[0]} if m.led else lamps
                    has_resistor = protected or bool(m.ohms)
                    if dest not in self.sources:
                        pending.append((dest, seen | {dest}, volts, branch, has_resistor))
                    elif values.get(dest) == 0:
                        lit.update(branch)
                        if not has_resistor:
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
                return f"Place the {part_name(module)} from the Parts library first."
        if self.lesson.networks:
            return self.check_passive()
        return self.check_logic()

    def open_groups(self, nodes):
        """Return [] for a match, unfinished groups for a partial match, or None for a conflict."""
        # Compare partitions, including isolation between junctions. Extra free
        # strips, branches, alternative lead order and different routes are fine.
        loose = []
        for groups in self.lesson.networks:
            roots = [{nodes[p] for p in group} for group in groups]
            if len(set.union(*roots)) != sum(map(len, roots)):
                continue
            missing = [group for group, group_roots in zip(groups, roots) if len(group_roots) > 1]
            if not missing:
                return []
            loose.extend(missing)
        return loose or None

    def polarity_error(self, led):
        a, k = led.pins
        return self.pin_error(
            a, f"{led.label} is reversed. Swap the leads so current enters {a} and leaves {k}."
        )

    def check_passive(self):
        loose = self.open_groups(self.nodes)
        if loose == []:
            return ""
        if loose is None:
            # Only call a reversal when swapping that LED alone fixes the circuit.
            for led in (m for m in self.parts if m.led):
                a, k = led.pins
                flipped = {**self.nodes, a: self.nodes[k], k: self.nodes[a]}
                if self.open_groups(flipped) == []:
                    return self.polarity_error(led)
            return self.passive_conflict()
        rail = next(
            (
                p
                for p in ("+", "-")
                if self.pin_counts[self.nodes[p]] == 1 and any(p in group for group in loose)
            ),
            None,
        )
        group = min((group for group in loose if not rail or rail in group), key=len)
        terminals = (p for p in group if p not in ("+", "-"))
        pin = min(terminals, key=lambda p: self.pin_counts[self.nodes[p]])
        if rail == "+":
            return self.pin_error(pin, "The 5 V supply is disconnected. Check the top + rail on board 1.")
        if rail == "-":
            return self.pin_error(pin, "No return path to ground. Check the top − rail on board 1.")
        if self.pin_counts[self.nodes[pin]] == 1:
            if pin in OPEN_PINS:
                return self.pin_error(pin, OPEN_PINS[pin])
            if pin in ("F1", "F2"):
                return self.pin_error(pin, f"The bridge is open at {pin}. Each end needs a different tap.")
            if "Z" in self.nodes and pin in ("U1", "U2"):
                return self.pin_error(
                    pin, f"The load is open at {pin}. Check the path from pin 6 to ground."
                )
            if "M" in self.nodes and any(m.ohms and pin in m.pins for m in self.parts):
                return self.pin_error(pin, f"Resistor end {pin} is loose. No current can take this branch.")
            if self.lit:
                return self.pin_error(pin, f"One path lights up, but the branch at {pin} is still open.")
        return self.pin_error(pin, f"Open path. Check the strip at {pin} and follow the loop.")

    def passive_conflict(self):
        """Explain what the player's wiring does, even if a light already works."""
        nodes = self.nodes
        if "M" in nodes:
            for rail, label, volts in (("+", "positive", 5), ("-", "ground", 0)):
                if nodes["M"] == nodes[rail]:
                    return self.pin_error(
                        "M",
                        f"M is tied to the {label} rail. The meter reads {volts} V at every hole on that rail.",
                    )
        for part in self.parts:
            if len(part.pins) != 2:
                continue
            a, b = part.pins
            if nodes[a] == nodes[b]:
                self.fault_hole = self.conflicting_lead([{a: 0, b: 1}])
                return f"{a} and {b} are wired together. This bypasses the {part_name(part)}."

        lights = [m for m in self.parts if m.led]
        resistors = [m for m in self.parts if m.ohms]
        for led in lights:
            a, k = led.pins
            if nodes[k] == nodes["+"]:
                return self.pin_error(k, f"{k} is tied to +. Current must enter at {a} and leave at {k}.")
            if nodes[a] == nodes["-"]:
                return self.pin_error(
                    a, f"{a} is tied to ground. Current must enter at {a} and leave at {k}."
                )
        if len(lights) == 2 and self.lit:
            first, second = lights
            if all(nodes[a] == nodes[b] for a, b in zip(first.pins, second.pins)):
                return self.pin_error(
                    second.pins[0],
                    "The LEDs share both ends. Give each LED its own resistor in a separate branch.",
                )
        if self.lit:
            for part in self.parts:
                for pin in part.pins:
                    if self.pin_counts[nodes[pin]] == 1:
                        return self.pin_error(
                            pin, f"The light is on, but {pin} on the {part_name(part)} is disconnected."
                        )
            if self.single_chain():
                if len(lights) == 2:
                    return self.pin_error(
                        lights[1].pins[0],
                        "Both LEDs light in one series loop. Each buoy needs its own path from + to −.",
                    )
                if len(resistors) == 2:
                    total = sum(m.ohms for m in resistors)
                    return self.pin_error(
                        resistors[1].pins[0],
                        f"The resistors are in series ({total:g} Ω). Parallel resistors share both ends.",
                    )
                if len(resistors) == 3:
                    return self.pin_error(
                        "T1",
                        "All three resistors are in series. The 470 Ω and 1 kΩ branches must split and rejoin.",
                    )
            if len(resistors) == 3:
                first, *branches = resistors
                if any(
                    {nodes[p] for p in first.pins} == {nodes[p] for p in part.pins} for part in branches
                ):
                    return self.pin_error(
                        "R1",
                        "The 100 Ω resistor is in parallel. Put it on the shared path before or after the fork.",
                    )
        if len(resistors) == 2 and all(len(group) == 2 for group in self.lesson.networks[0]):
            first, second = resistors
            if {nodes[p] for p in first.pins} == {nodes[p] for p in second.pins}:
                return self.pin_error(
                    second.pins[0],
                    "The resistors share both ends. That makes parallel paths. Use one series path.",
                )

        self.fault_hole = self.conflicting_lead(
            [{p: i for i, group in enumerate(plan) for p in group} for plan in self.lesson.networks]
        )
        if self.fault_hole is None:
            return "Check for pins that share a strip but need separate connections."
        return self.join_error(set(self.probe(self.fault_hole)))

    def join_error(self, joined):
        """Explain the net containing the marked lead, even on a rerouted repair board."""
        if "W" in self.nodes:
            for source, name in (("+", "+5 V"), ("-", "ground"), ("W", "W")):
                if source in joined and len(joined - {source, "M"}) > 1:
                    return f"Several resistors share {name}. Give each mixer branch its own source."
        if (
            "F1" in self.nodes
            and joined.isdisjoint(("+", "-"))
            and {"R", "T", "U", "S"} <= {pin[0] for pin in joined}
        ):
            return "The taps are wired together. Only the 330 Ω resistor should join them."
        if "Z" in self.nodes:
            for pin in ("1", "5", "8"):
                if pin in joined:
                    return f"Pin {pin} is unused on this amplifier. Leave its strip separate."
            if {"4", "-"} <= joined:
                return "Pin 4 is at ground (0 V). It needs the −5 V supply from Z."
            if {"4", "+"} <= joined or {"7", "Z"} <= joined:
                return "Amplifier power is reversed. Pin 7 needs +5 V and pin 4 needs −5 V."
            if {"3", "6"} <= joined:
                return "Pin 6 feeds the wrong input. Feedback belongs on the minus input, pin 2."
            if "2" in joined and joined.intersection(("R1", "R2", "T1", "T2")):
                return "The divider feeds pin 2. Use the plus input, pin 3, for the signal."
            if {"M", "3"} <= joined:
                return "M is measuring the input. Move it to the amplifier output."
        return "Two points that need to stay separate are connected. Trace the marked wire."

    def single_chain(self):
        """Follow a single, unbranched path from supply to ground through every part."""
        if any(count != 2 for count in self.pin_counts.values()):
            return False
        node = self.nodes["+"]
        used = set()
        while node != self.nodes["-"]:
            step = next(((m, other) for m, other in self.edges[node] if m not in used), None)
            if not step:
                return False
            part, node = step
            used.add(part)
        return len(used) == len(self.parts)

    def led_source(self, pins):
        """Accept either resistor orientation on either side of the LED."""
        anode, cathode = (self.nodes[p] for p in pins)
        ground = self.nodes["-"]
        for r in self.parts:
            if not r.ohms:
                continue
            for x, y in (r.pins, r.pins[::-1]):
                middle, outer = self.nodes[x], self.nodes[y]
                if self.pin_counts[middle] != 2:
                    continue
                if cathode == middle and outer == ground:
                    return anode
                if anode == middle and cathode == ground:
                    return outer
        return None

    def loose_led_pin(self, led):
        """Trace the LED's own branch before pointing at an open resistor lead."""
        for pin in led.pins:
            node = self.nodes[pin]
            if self.pin_counts[node] == 1:
                return pin
            for part, other in self.edges[node]:
                if part.ohms and self.pin_counts[other] == 1:
                    return next(p for p in part.pins if self.nodes[p] == other)
        return led.pins[0]

    def logic_loop(self, output, levels):
        """Follow unknown gate inputs upstream until an output repeats.

        Power and undriven inputs have already been checked. Each remaining
        unknown comes from another unresolved gate, possibly the same gate.
        """
        gates = {m.pins[-1]: m for m in self.blocks}
        seen = set()
        while output not in seen:
            seen.add(output)
            pin = next(p for p in gates[output].pins[:-1] if p not in levels)
            output = self.sources[self.nodes[pin]]
        return self.pin_error(
            pin, f"Logic loop. Disconnect {output} from {pin} and drive {pin} from a separate source."
        )

    def wrong_row(self, row, needed):
        pin, actual, target = row.first_difference(self.lesson.outputs)
        names = self.lesson.inputs.split()
        inputs = ", ".join(f"{p}={bit}" for p, bit in zip(names, row.inputs))
        if "J" in self.nodes and self.nodes["I"] == self.nodes["B"] and self.nodes["J"] == self.nodes["A"]:
            return self.pin_error(
                "I",
                f"{inputs} gives {pin}={actual} (target {target}). MCU inputs swapped. Wire A to I and B to J.",
            )
        for button in names:
            if button.startswith("Q") or self.nodes[button] in needed:
                continue
            advice = "Connect it to an input."
            for gate in self.blocks:
                if len(gate.pins) != 3:
                    continue
                a, b, _ = gate.pins
                if self.nodes[a] == self.nodes[b]:
                    advice = f"Give {a} and {b} separate signals."
                    break
            return self.pin_error(
                button, f"{inputs} gives {pin}={actual} (target {target}). {button} is unused. {advice}"
            )
        return self.pin_error(
            pin, f"With {inputs}, {pin} reads {actual}. Its target is {target}. Check the signal order."
        )

    def check_logic(self):
        if self.nodes.get("V") == self.nodes["-"] and self.nodes.get("G") == self.nodes["+"]:
            return self.pin_error(
                "V", "MCU power is reversed. Connect V to the top + rail and G to the top − rail."
            )
        for p, rail in (("V", "+"), ("G", "-")):
            if p in self.nodes and self.nodes[p] != self.nodes[rail]:
                return self.pin_error(p, f"MCU power missing. Check the {p} pin and the top {rail} rail.")
        logic_pins = [p for m in self.parts if not m.profile for p in m.pins]
        for p in logic_pins:
            if self.nodes[p] not in self.sources:
                return self.pin_error(p, f"{p} is floating. It needs a signal from a source.")
        needed = {self.nodes[p] for p in self.lesson.outputs if p.startswith("D")}
        for led in (m for m in self.parts if m.led):
            source = self.led_source(led.pins)
            if source not in self.sources:
                if self.led_source(led.pins[::-1]) in self.sources:
                    return self.polarity_error(led)
                anode, cathode = led.pins
                loose = self.loose_led_pin(led)
                if self.nodes[anode] in self.sources and self.pin_counts[self.nodes[loose]] == 1:
                    if loose == cathode:
                        return self.pin_error(
                            loose, f"Connect {cathode} through its own resistor to the top − rail."
                        )
                    if any(
                        part.ohms and self.nodes[loose] == other
                        for part, other in self.edges[self.nodes[cathode]]
                    ):
                        return self.pin_error(
                            loose, f"Finish the return path. Connect {loose} to the top − rail."
                        )
                return self.pin_error(
                    loose,
                    f"{led.pins[0]} needs an output, its own series resistor and a return to minus.",
                )
            needed.add(source)
        # Start at the LED or memory input so breaking a loop preserves the path to the load.
        # Gate inputs must all be known regardless of the selected truth-table row.
        levels = self.rows[0].levels
        for gate in self.blocks:
            output = gate.pins[-1]
            if self.nodes[output] in needed and output not in levels:
                return self.logic_loop(output, levels)
        # A direct button-to-LED wire cannot substitute for the required MCU.
        for _ in self.blocks:
            for m in self.blocks:
                if self.nodes[m.pins[-1]] in needed:
                    needed.update(self.nodes[p] for p in m.pins[:-1])
        for m in self.blocks:
            if self.nodes[m.pins[-1]] not in needed:
                pin = m.pins[-1]
                return self.pin_error(pin, f"{m.label} is bypassed. Use its output {pin} in your circuit.")
        for row in self.rows:
            if not row.passed:
                return self.wrong_row(row, needed)
        return ""

    def lamp_reading(self, values):
        lit, bare = self.illuminate(values)
        return lit, bare, None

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
        lit, unprotected, voltages = self.lamp_reading(values)
        # An unsafe path is suppressed on the board. A missing signal is
        # unknown, even on a row where the target happens to be zero.
        outputs = {}
        if self.lesson.outputs:
            for lamp in self.parts:
                if not lamp.led:
                    continue
                pin = lamp.pins[0]
                if pin in unprotected:
                    outputs[pin] = "!"
                elif pin in lit:
                    outputs[pin] = "1"
                elif self.led_source(lamp.pins) in values:
                    outputs[pin] = "0"
        actual = "".join(
            outputs.get(p, "?") if p.startswith("L") else str(levels.get(p, "?"))
            for p in self.lesson.outputs
        )
        return Reading(
            "".join(map(str, inputs.values())), target, actual, levels, lit, unprotected, voltages
        )
