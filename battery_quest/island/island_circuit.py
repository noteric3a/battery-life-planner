"""Signal Island circuit checker. No graphics, coordinates, or reference wire lists."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import cached_property, lru_cache
from itertools import chain, product
from typing import NamedTuple

from battery_quest.common.logic import OPERATIONS
from battery_quest.common.wiring import (
    LOWER_MINUS, LOWER_PLUS, TOP_MINUS, TOP_PLUS, Connections, hole, normalized_wire, strip,
)
from battery_quest.island.fixture_names import fixture_name
from battery_quest.island.island_nano import NANO_NAMES, nano_holes, nano_slot


FUNCTIONS = {**OPERATIONS, "COPY": lambda bits: bits[0], "MASK": lambda bits: bits[0] and not bits[1]}
PROGRAM_RULES = {"Copy": "E = I", "Invert": "E = NOT I", "Always on": "E = 1"}
MCU_PROGRAMS = tuple(PROGRAM_RULES)
AMPLIFIER_FEEDS = {"4": ("Z", "−5 V from Z"), "7": ("+", "+5 V")}
AMPLIFIER_VOLTAGES = {"+": "+5 V", "-": "ground (0 V)", "Z": "−5 V"}


def programmed_output(program, bit):
    """Evaluate the programmable trainer's single digital output."""
    return {"Copy": bit, "Invert": 1 - bit, "Always on": 1}[program]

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
    """Describe a component in player-facing diagnostics, including resistor values."""
    if part.ohms:
        return f"{part.label} resistor"
    return "switch" if part.label == "Closed switch" else part.label


SLOTS = 12  # Original preset IDs per board, retained for saves and example layouts.
RESISTOR_SPAN = 4  # Hole intervals between the leads in either orientation.


def bay(slot):
    """Expand a legacy preset to coordinates or keep the full free placement."""
    if not isinstance(slot, int):
        return tuple(slot)
    return slot // SLOTS, 2 + 5 * (slot % 6), 3 if slot % SLOTS < 6 else 6


def is_vertical(slot):
    """Read the optional orientation on a free-placement anchor."""
    return isinstance(slot, (tuple, list)) and len(slot) == 4 and slot[3] == 1


def placement(page, column, row, vertical=False):
    """Keep horizontal presets stable and store vertical placements explicitly."""
    if vertical:
        return page, column, row, 1
    if row in (3, 6) and column % 5 == 2:
        return page * SLOTS + column // 5 + (6 if row == 6 else 0)
    return page, column, row


def module_holes(module, slot, *, include_power=True):
    """Return the physical contacts in pin order for a proposed or installed part."""
    if module.is_controller and nano_slot(slot):
        header = nano_holes(slot)
        return tuple(header[pin] for pin in module.pins)
    page, center, row = bay(slot)[:3]
    if is_vertical(slot):
        return hole(page, center, row), hole(page, center, row + RESISTOR_SPAN)
    count = len(module.pins)
    if count == 8:
        # A DIP straddles the center trench. Number counterclockwise from the notch.
        return tuple(hole(page, center - 2 + min(i, 7 - i), 6 if i < 4 else 3) for i in range(8))
    pitch = 2 if count <= 3 else 1
    if module.ohms:
        pitch = RESISTOR_SPAN
    left = center - (count - 1) * pitch // 2
    contacts = tuple(hole(page, left + i * pitch, row) for i in range(count))
    if (module.ground or module.enable) and include_power:
        # Keep the fourth pad on the free column at either edge of the board.
        last = left + 3 if left + 3 < 30 else left - 1
        return (*contacts, hole(page, left + 1, row), hole(page, last, row))
    if module.power and include_power:
        # Append the supply beside the signal row without shifting its original pins.
        power_column = left + (1 if count > 1 or left == 0 else -1)
        return (*contacts, hole(page, power_column, row))
    return contacts


def rail_name(h):
    """Name a printed rail without implying that it has power."""
    _, page, _, row = h
    bank = "top" if row < 0 else "bottom"
    return f"B{page + 1} {bank} {'+' if row % 2 == 0 else '−'}"


def pin_holes(lesson, slots):
    """Resolve the lesson's named pins and power contacts to physical sockets."""
    pins = {"+": hole(0, 1, TOP_PLUS), "-": hole(0, 1, TOP_MINUS)}
    for module, slot in zip(lesson.modules, slots, strict=True):
        if slot is not None:
            pins.update(zip(module.terminals, module_holes(module, slot), strict=True))
    return pins


@dataclass
class Reading:
    """Record the expected and observed signals for one set of inputs."""

    inputs: str
    target: str
    actual: str
    levels: dict
    lit: set
    unprotected: set
    voltages: dict | None = None  # DC potentials for this Sandbox input combination.

    @property
    def passed(self):
        """Check whether all observed output bits match the expected row."""
        return self.target == self.actual

    def first_difference(self, outputs):
        """Find the first mismatched output and its actual and expected bits."""
        return next(
            (pin, actual, target)
            for pin, actual, target in zip(outputs, self.actual, self.target, strict=True)
            if actual != target
        )


@dataclass(frozen=True)
class LogicFeedback:
    """Keep the tested input combination, result and next action readable."""

    inputs: str
    pin: str
    tested: str
    result: str
    advice: str
    clue: str
    input_move: "InputMove | None" = None

    @property
    def observation(self):
        """Report this row without suggesting a replacement connection."""
        return f"{self.tested} {self.result}"

    @property
    def message(self):
        """Keep the full diagnosis for circuit checks and deliberate repairs."""
        return f"{self.observation} {self.advice}"


class SignalLead(NamedTuple):
    """The exact jumper hole can differ from the named contact on its strip."""

    pin: str
    hole: tuple
    wire: tuple

    @property
    def fixed(self):
        return self.wire[1] if self.hole == self.wire[0] else self.wire[0]


class InputMove(NamedTuple):
    """Keep the verified jumper and destination with a failed row."""

    lead: SignalLead
    source: str
    target: str

    @property
    def advice(self):
        return f"Button {self.target} is unused. Keep {self.lead.pin} wired. Move its {self.source} end to {self.target}."


@dataclass(frozen=True)
class LeadSwap:
    """Keep both sources, custom colors and wire order when trading two load ends."""

    first: SignalLead
    second: SignalLead

    @property
    def changes(self):
        a, b = self.first, self.second
        return {a.wire: normalized_wire(a.fixed, b.hole), b.wire: normalized_wire(b.fixed, a.hole)}

    def apply(self, wires):
        changes = self.changes
        return {changes.get(w, w): color for w, color in wires.items()}


@dataclass(frozen=True)
class ResistiveSignal:
    """A single driver feeding a high-impedance input through resistors."""

    driver: str
    resistors: tuple[tuple[str, str], ...]


class Circuit:
    """Evaluate the connected strips, devices and output indicators for a lesson."""

    def __init__(self, lesson, pins, wires, switch_open=False, *, contacts=(), program="Copy"):
        """Build connected nets from shared strips and jumpers and track wiring faults."""
        self.lesson = lesson
        self.pins = pins
        self._switch_open = switch_open
        self.program = program
        self.program_fault = False
        self.enable_fault = None
        self.wires = tuple(wires)
        self.contacts = contacts
        self.fault_hole = None
        self.fault_wire = None
        self.short_drivers = None
        self.reversed_led = None
        self.floating_input = None
        self.missing_feed = None
        self.shared_return = ()
        self.unused_output = None
        self.memory_bypass = False
        self.failed_cases = {}
        self.links = Connections()
        self.rail_links = {}
        for a, b in self.wires:
            self.links.join(strip(a), strip(b))
            if strip(a) != strip(b):
                for h in (a, b):
                    if strip(h)[0] == "bus":
                        self.rail_links.setdefault(strip(h), h)
        for a, b in contacts:
            self.links.join(strip(pins[a]), strip(pins[b]))
        self.nodes = {p: self.net(h) for p, h in pins.items()}
        self.pin_counts = Counter(self.nodes.values())
        self.parts = [m for m in lesson.modules if m.pins[0] in pins]
        self.blocks = [m for m in self.parts if m.op]
        # Only the fixed supply pins belong here. In Sandbox a button or
        # another chip can control an inverter's enable independently.
        self.required_rails = {
            pin: rail
            for part in self.parts
            for pin, rail in ((("V", "+"), ("G", "-")) if part.is_controller else part.supply)
            if pin in pins and pin != part.enable
        }
        self.unpowered_buttons = tuple(
            m for m in self.parts if m.is_button and self.nodes.get(m.power) != self.nodes["+"]
        )
        self.undriven_buttons = {p for m in self.unpowered_buttons for p in m.pins}
        self.gate_supply_faults = {}
        for module in self.blocks:
            for pin, rail in module.supply:
                if pin == module.enable:
                    # A button or another gate can drive EN. Test it separately on each row.
                    continue
                if self.nodes.get(pin) != self.nodes[rail]:
                    self.gate_supply_faults[module] = (pin, rail)
                    break
        self.undriven = self.undriven_buttons | {m.pins[-1] for m in self.gate_supply_faults}
        self.sources = {}
        self.edges = defaultdict(list)
        self.rows = []
        self.lit, self.unprotected = set(), set()
        self.short = self.connect_parts(switch_open)
        self.resistive_inputs, self.resistive_issues = (
            ({}, {}) if self.short else self.find_resistive_inputs()
        )
        self.error = self.check()
        # Safety checks also cover LED paths that only conduct on another input row.
        self.bare_leds = self.unprotected.union(*(r.unprotected for r in self.rows))
        if self.bare_leds:
            self.fault_hole = pins[min(self.bare_leds)]
            self.fault_wire = None
            self.reversed_led = None
            self.floating_input = None
            self.missing_feed = None
            self.unused_output = None
            self.memory_bypass = False
            self.failed_cases.clear()
            self.program_fault = False

    @property
    def logic_feedback(self):
        """Default to the first failing case when the player's current combination passes."""
        return next(iter(self.failed_cases.values()), None)

    @property
    def effective_par(self):
        """Count only the jumpers needed to join distinct occupied strips in each valid net."""
        if self.error or self.bare_leds:
            return self.lesson.par
        # A net spanning n strips needs n - 1 jumpers. Spare holes used to
        # detour a wire do not increase the minimum for the player's layout.
        strips = defaultdict(set)
        for pin, node in self.nodes.items():
            strips[node].add(strip(self.pins[pin]))
        required = sum(len(group) - 1 for group in strips.values())
        return min(self.lesson.par + sum(m.optional for m in self.parts), required)

    def conflicting_lead(self, layouts):
        """Remember the conflicting jumper selected by the wiring check."""
        found = self.find_conflicting_lead(layouts)
        if found:
            hole, wire = found
            if wire:
                self.fault_wire = wire
            return hole

    def find_conflicting_lead(self, layouts, *, wires=None):
        """Find the first jumper that makes every candidate pin grouping impossible.

        Replay the player's leads in order. One named terminal per joined strip
        suffices because the surviving layouts already agree on earlier joins.
        """
        # Parts on one clip are joined before the first jumper is placed.
        # Eliminate incompatible plans before choosing a representative pin.
        terminal = {}
        for pin in layouts[0]:
            group = strip(self.pins[pin])
            if group in terminal:
                other = terminal[group]
                layouts = [layout for layout in layouts if layout[pin] == layout[other]]
                if not layouts:
                    return self.pins[pin], None
            else:
                terminal[group] = pin
        links = Connections()
        wires = self.wires if wires is None else wires
        contacts = ((self.pins[x], self.pins[y]) for x, y in self.contacts)
        for index, (a, b) in enumerate(chain(wires, contacts)):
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
                return b, (a, b) if index < len(wires) else None

    def pin_error(self, pin, message):
        """Mark the socket to highlight alongside an explanation of the fault."""
        self.fault_hole = self.pins[pin]
        return message

    @cached_property
    def controller_fault(self):
        """Flag an existing wrong connection before inviting a missing power lead."""
        missing = None
        for pin in ("V", "G"):
            rail = self.required_rails.get(pin)
            if rail and self.nodes[pin] != self.nodes[rail]:
                if self.wrong_feed(pin, rail):
                    return pin, rail
                if missing is None:
                    missing = pin, rail
        return missing

    def wrong_feed(self, pin, rail):
        """Find an existing source that must be separated before adding a supply lead."""
        node = self.nodes.get(pin)
        if node is None or node == self.nodes[rail]:
            return None
        # Even a currently unpowered output would conflict once its rail is added.
        return self.sources.get(node) or next(
            (p for p in self.lesson.drivers if self.nodes.get(p) == node), None
        ) or next(
            (p for p, target in self.required_rails.items() if target != rail and self.nodes[p] == node), None
        )

    def rail_label(self, h):
        """Show direct connections only. A resistor tap needs an actual meter reading."""
        node = self.net(h)
        if self.short and self.fault_hole and node == self.net(self.fault_hole):
            return "!"
        for pin, label in (("+", "5 V"), ("-", "0 V"), ("Z", "−5 V"), ("W", "AC")):
            if self.nodes.get(pin) == node:
                return label
        if strip(h) not in self.rail_links:
            return "FREE"
        if self.missing_feed and node == self.net(self.fault_hole):
            return "OPEN"
        if self.signal_source(node) is None and (
            any(self.nodes[p] == node for p in self.required_rails)
            or any(gate.enable and self.nodes.get(gate.enable) == node for gate in self.blocks)
        ):
            return "OPEN"
        return "LINK"

    def spare_rail(self, pin):
        """Find a wired strip used as a rail without any source, even across pages."""
        node = self.nodes.get(pin)
        if node is not None and self.signal_source(node) is None:
            return next((h for h in self.rail_links.values() if self.net(h) == node), None)

    def powered_rail(self, contact, rail):
        """Prefer a local rail only if its printed sign and direct supply both agree."""
        page = contact[1]
        if page and not self.short:
            rows = (TOP_PLUS, LOWER_PLUS) if rail == "+" else (TOP_MINUS, LOWER_MINUS)
            for row in rows:
                local = hole(page, 1, row)
                if self.net(local) == self.nodes[rail]:
                    return local
        return self.pins[rail]

    def supply_caution(self, contact):
        """Free builds can have another source on a part that hasn't powered up yet."""
        return None

    def output_caution(self, start, end):
        """Free builds can join outputs before their power or ground is wired."""
        return None

    def button_power_note(self, start, end, *, compact=False):
        """Warn about a button's signal joined to its own supply before it drives."""
        if not self.lesson.table or self.short:
            return
        ends = {self.net(start), self.net(end)}
        positive = self.nodes["+"]
        drivers = self.lesson.drivers
        for bank in self.unpowered_buttons:
            power = self.nodes.get(bank.power)
            if power not in ends:
                continue
            for pin in bank.pins:
                if pin not in drivers:
                    continue
                signal = self.nodes[pin]
                if ends == {power, positive}:
                    if compact and signal in (power, positive):
                        return f"Powering {bank.power} would short {pin}."
                    if signal == power:
                        return f"{pin} shares {bank.power}. Adding 5 V causes a short. Esc cancels."
                    if signal == positive:
                        return f"{pin} is on 5 V. Powering {bank.power} causes a short. Esc cancels."
                if positive not in ends and ends == {power, signal}:
                    if compact:
                        return f"Keep {pin} separate from {bank.power}."
                    return f"{pin} sends a signal. Keep it separate from {bank.power}."

    def button_power_repair(self):
        """Prefer cutting an output branch when the verified power feeds can stay."""
        if not self.fault_wire or not self.short_drivers or self.short_drivers[0] != "+":
            return
        source = self.short_drivers[1]
        positive = self.nodes["+"]
        bank = next((part for part in self.parts if part.is_button and source in part.pins
                     and self.nodes.get(part.power) == positive), None)
        if bank is None:
            return
        layout = {pin: 0 for pin, rail in self.required_rails.items()
                  if rail == "+" and self.nodes[pin] == positive}
        layout.update({"+": 0, source: 1})
        if not (lead := self.find_conflicting_lead([layout])):
            return
        for wire in dict.fromkeys((self.fault_wire, lead[1], *self.wires)):
            if not wire or self.net(wire[0]) != positive:
                continue
            remaining = tuple(w for w in self.wires if w != wire)
            if self.find_conflicting_lead([layout], wires=remaining):
                continue
            trial = Circuit(self.lesson, self.pins, remaining, self._switch_open,
                            contacts=self.contacts, program=self.program)
            if trial.short or trial.bare_leds or trial.nodes[source] == trial.nodes["+"]:
                continue
            if any(self.nodes[pin] == self.nodes[rail] and trial.nodes[pin] != trial.nodes[rail]
                   for pin, rail in self.required_rails.items()):
                continue
            if wire == self.fault_wire:
                return
            if end := next((h for h in wire if trial.net(h) == trial.nodes[source]), None):
                return wire, end, source, bank.power

    def supply_target(self, contact):
        """Offer a destination only for an isolated set of matching supply contacts."""
        if not contact or self.short or self.bare_leds:
            return
        if "4" in self.nodes:
            # The amplifier's negative supply is a component, not a blue ground rail.
            pins = self.probe(contact)
            if pins == ["4"]:
                return self.pins.get("Z")
            if pins == ["7"]:
                return self.powered_rail(contact, "+")
            return
        if not self.required_rails:
            return
        node = self.net(contact)
        if self.signal_source(node) or self.edges.get(node):
            return
        supplies = self.required_rails.copy()
        supplies.update((m.enable, "-") for m in self.blocks if m.enable)
        needed = {supplies.get(pin) for pin in self.probe(contact)}
        if len(needed) == 1 and None not in needed:
            return self.powered_rail(contact, needed.pop())

    def supply_step(self, pin, rail):
        """Describe one safe action in the space beside the input buttons."""
        if other := self.wrong_feed(pin, rail):
            source = {"+": "red +", "-": "blue −"}.get(other, other)
            return f"Separate {pin} from {source} first."
        if h := self.spare_rail(pin):
            return f"Link {rail_name(h)} to {rail_name(self.powered_rail(h, rail))}."
        return f"Wire {pin} to {rail_name(self.powered_rail(self.pins[pin], rail))}."

    def missing_rail_error(self, pin, rail):
        """Point to a spare rail only if adding a feed would not join two sources."""
        h = self.spare_rail(pin)
        if h and not self.wrong_feed(pin, rail):
            self.fault_hole = h
            self.missing_feed = rail
            if pin in ("V", "G") and pin in self.required_rails:
                return f"{pin} reaches an unpowered row. Which rows have a reading?"
            return f"{pin} has no supply. {self.supply_step(pin, rail)}"

    def supply_error(self, pin, rail, message):
        """Mark a conflicting lead before asking the player to connect the other rail."""
        other = self.wrong_feed(pin, rail)
        if not other:
            return self.missing_rail_error(pin, rail) or self.pin_error(pin, message)
        # Consider the other supply pins on this net before replaying the
        # leads. If PWR and P− were linked first, leave P−'s ground wire alone.
        layout = {
            p: int(target != rail) for p, target in self.required_rails.items()
            if self.nodes[p] == self.nodes[pin]
        }
        layout[pin], layout[other] = 0, 1
        contact = self.conflicting_lead([layout])
        if self.fault_wire:
            self.fault_hole = next(
                (h for h in self.fault_wire if strip(h) == strip(self.pins[pin])), contact
            )
        else:
            self.fault_hole = self.pins[pin]
        if pin in ("V", "G") and pin in self.required_rails:
            return self.supply_step(pin, rail)
        color = "red +" if rail == "+" else "blue −"
        return f"{self.supply_step(pin, rail)} Connect {pin} to {color}."

    def idle_button(self, pin):
        """Identify a wired but unpowered input without counting it as a signal source."""
        node = self.nodes[pin]
        if self.signal_source(node) is None:
            for part in self.unpowered_buttons:
                for output in part.pins:
                    if self.nodes[output] == node:
                        return output, part.power

    def check_button_power(self):
        """Point to the supply terminal of the first unpowered button bank."""
        if self.unpowered_buttons:
            part = self.unpowered_buttons[0]
            target = self.powered_rail(self.pins[part.pins[0]], "+")
            note = f"Connect {part.power} to {rail_name(target)} to power the button."
            if part.power not in self.pins:
                return self.pin_error(part.pins[0], note)
            return self.supply_error(part.power, "+", note)

    def check_gate_power(self, *, controlled_outputs=()):
        """Identify a bad supply, then check for a disabled output on any tested row."""
        if self.gate_supply_faults:
            gate = next(iter(self.gate_supply_faults))
            pin, rail = self.gate_supply_faults[gate]
            label = f"{pin} (P+)" if gate.enable else pin
            target = self.powered_rail(self.pins[gate.pins[0]], rail)
            note = f"Power {gate.label}. Connect {label} to {rail_name(target)}."
            if pin not in self.pins:
                return self.pin_error(gate.pins[0], note)
            return self.supply_error(pin, rail, note)
        for gate in self.blocks:
            pin = gate.enable
            # Free play traces a controlling gate's own inputs before EN.
            if gate.pins[-1] in controlled_outputs:
                continue
            if pin and any(row.levels.get(pin) != 0 for row in self.rows):
                source = self.signal_source(self.nodes[pin])
                if source == "+":
                    note = f"Separate {pin} from red + before reconnecting."
                    self.supply_error(pin, "-", note)
                    return "NOT disabled at EN. " + note
                if source in self.lesson.inputs.split() and not self.lesson.table:
                    return self.pin_error(pin, f"NOT is disabled. {source} sends 1 to {pin} (EN).")
                if source:
                    if self.lesson.table:
                        # A low input can light the case now yet disconnect OUT on another row.
                        # Mark only the EN branch. Leave the button's other loads attached.
                        self.enable_fault = pin, source
                        if lead := self.strip_lead(pin):
                            self.fault_wire = lead.wire
                            self.fault_hole = lead.hole
                            return f"{source} can disable NOT at {pin}. Keep EN low for every test."
                    return self.pin_error(pin, f"{source} can disable NOT at {pin}. Keep EN low for every test.")
                if other := self.wrong_feed(pin, "-"):
                    return self.pin_error(pin, f"{pin} (EN) shares a connection with {other}. Follow that connection.")
                note = f"No signal at {pin} (EN). A low signal enables NOT."
                if self.missing_rail_error(pin, "-"):
                    return f"{rail_name(self.fault_hole)} has no supply. {note}"
                return self.pin_error(pin, note)

    def connect_parts(self, switch_open):
        """Only jumpers and a closed switch are direct connections."""
        for p in self.lesson.drivers:
            if p not in self.nodes or p in self.undriven:
                continue
            node = self.nodes[p]
            if node in self.sources:
                other = self.sources[node]
                self.short_drivers = other, p
                self.fault_hole = self.conflicting_lead([{other: 0, p: 1}]) or self.pins[p]
                if p == "-":
                    return "Short circuit! Separate the red and blue supply rails."
                if p == "Z" and other in ("+", "-"):
                    rail = "red +5 V" if other == "+" else "blue 0 V"
                    return f"Supply conflict! Z (−5 V) is connected to the {rail} rail."
                return f"Output conflict! {other} and {p} are both outputs. Separate these sources."
            self.sources[node] = p
        for m in self.parts:
            switch = m.label == "Closed switch" and not switch_open
            if not (m.profile or switch):
                continue
            a, b = (self.nodes[p] for p in m.pins)
            if switch and a != b and a in self.sources and b in self.sources:
                self.short_drivers = self.sources[a], self.sources[b]
                return self.pin_error(
                    m.pins[0], "Short circuit! The closed switch joins the two supply rails."
                )
            self.edges[a].append((m, b))
            if not m.led:
                self.edges[b].append((m, a))
        return ""

    def find_resistive_inputs(self):
        """Follow unloaded resistor paths without joining their electrical nets."""
        inputs = {p for gate in self.blocks for p in gate.pins[:-1] if p not in ("V", "G")}
        inputs.update(gate.enable for gate in self.blocks if gate.enable)
        inputs.update(p for p in self.lesson.outputs if p.startswith("D"))
        loads = {self.nodes[p] for lamp in self.parts if lamp.led for p in lamp.pins}
        paths, issues = {}, {}
        starts = {self.nodes[p] for p in inputs if p in self.nodes} - self.sources.keys()
        for start in starts:
            # Search from the input, stopping as soon as each branch reaches a driver.
            previous = {start: None}
            queue = [start]
            drivers = []
            loaded = False
            for node in queue:
                if node in self.sources:
                    drivers.append(node)
                    continue
                loaded |= node in loads
                for part, other in self.edges.get(node, ()):
                    if part.ohms and other not in previous:
                        previous[other] = node, part
                        queue.append(other)
            if not drivers:
                continue
            if len(drivers) > 1:
                issues[start] = "reaches several sources through resistors. Give it one defined signal."
                continue
            if loaded:
                issues[start] = "shares this resistor path with an LED load. Feed the input separately."
                continue

            driver = drivers[0]
            node = driver
            crossings = []
            while node != start:
                onward, resistor = previous[node]
                a, b = resistor.pins
                crossings.append((a, b) if self.nodes[a] == node else (b, a))
                node = onward
            paths[start] = ResistiveSignal(self.sources[driver], tuple(crossings))
        return paths, issues

    def signal_source(self, node):
        """Name the driver seen by an input while keeping it separate from power nets."""
        path = self.resistive_inputs.get(node)
        return path.driver if path else self.sources.get(node)

    def signal_node(self, node):
        """Read a resistive input from its driver without creating a new voltage source."""
        path = self.resistive_inputs.get(node)
        return self.nodes[path.driver] if path else node

    def input_error(self, pin, floating):
        """Distinguish a floating input from a loaded or conflicting resistor network."""
        issue = self.resistive_issues.get(self.nodes[pin])
        if not issue:
            self.floating_input = pin
        return self.pin_error(pin, f"{pin} {issue}" if issue else floating)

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
        """Identify the electrically common set of strips containing this hole."""
        return self.links.root(strip(h))

    def unwired(self, pin):
        """Check for a lone terminal with no jumper on its strip."""
        pad = strip(self.pins[pin])
        return self.pin_counts[self.nodes[pin]] == 1 and not any(
            strip(end) == pad for wire in self.wires for end in wire
        )

    def probe(self, h):
        """List named terminals electrically connected to a socket."""
        return [p for p, node in self.nodes.items() if node == self.net(h)]

    def check(self):
        """Report a short or incomplete build before testing the lesson's behavior."""
        if self.short:
            return self.short
        if self.lesson.networks:
            self.lit, self.unprotected = self.illuminate({self.nodes["+"]: 1, self.nodes["-"]: 0})
        else:
            names = self.lesson.inputs.split()
            for idx, bits in enumerate(product((0, 1), repeat=len(names))):
                self.rows.append(self.evaluate(dict(zip(names, bits)), self.lesson.table[idx]))
        for module in self.lesson.modules:
            if self.lesson.required(module) and module.pins[0] not in self.nodes:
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
        """Highlight the reversed LED and explain which leg should receive current."""
        self.reversed_led = led
        a, k = led.pins
        name = fixture_name(led) if led.fixture else led.label
        return self.pin_error(a, f"{name} is reversed. Swap the leads so current enters {a} and leaves {k}.")

    def check_passive(self):
        """Compare the build with valid paths and locate missing or bypassed connections."""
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
        if rail and (note := self.missing_rail_error(pin, rail)):
            return note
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
                        f"M is tied to the {label} rail. Every hole on that rail reads {volts} V.",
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
                self.conflicting_lead([{k: 0, "+": 1}])
                return self.pin_error(k, f"{k} is tied to +. Current must enter at {a} and leave at {k}.")
            if nodes[a] == nodes["-"]:
                self.conflicting_lead([{a: 0, "-": 1}])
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
        if self.fault_wire is None:
            return "These pins share a strip. Move one part to a different column to separate them."
        return self.join_error(set(self.probe(self.fault_hole)))

    def amplifier_supply_note(self, joined, *, proposed=False, compact=False):
        """Name the actual direct feed of an amplifier supply in this connection."""
        sources = joined & AMPLIFIER_VOLTAGES.keys()
        if len(sources) != 1:
            return
        source, = sources
        for pin, (expected, needed) in AMPLIFIER_FEEDS.items():
            if pin not in joined or source == expected:
                continue
            if proposed and self.nodes[pin] == self.nodes[source]:
                continue
            if compact:
                voltage = "0 V" if source == "-" else AMPLIFIER_VOLTAGES[source]
                return f"Pin {pin} gets {voltage}, needs {needed}."
            if (not proposed and self.nodes["4"] == self.nodes["+"]
                    and self.nodes["7"] == self.nodes.get("Z")):
                return "Amplifier power is reversed. Pin 4 needs −5 V and pin 7 needs +5 V."
            verb = "would be" if proposed else "is"
            return f"Pin {pin} {verb} at {AMPLIFIER_VOLTAGES[source]}. It needs {needed}."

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
            if note := self.amplifier_supply_note(joined):
                return note
            if {"2", "3", "6"} <= joined:
                return "Pin 6 feeds both inputs. Keep feedback to pin 2 and separate pin 3."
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

    def led_feed(self, pins):
        """Return the pin that receives the signal, on the LED or its series resistor."""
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
                    return pins[0]
                if anode == middle and cathode == ground:
                    return y
        return None

    def led_source(self, pins):
        """Find the net feeding an LED through its associated series path."""
        return self.nodes.get(self.led_feed(pins))

    def open_gate_path(self, row):
        """Separate a valid bit from a missing load in a single-gate lamp circuit."""
        if not row or self.short or self.bare_leds or len(self.blocks) != 1:
            return
        gate = self.blocks[0]
        if gate.is_controller or any(m.is_chip and m != gate for m in self.parts):
            return
        output = gate.pins[-1]
        if output not in row.levels or self.pin_counts[self.nodes[output]] != 1:
            return
        lamps = [m for m in self.parts if m.led]
        if len(lamps) == 1 and (feed := self.led_feed(lamps[0].pins)):
            # The resistor and return are already in place. Never suggest a
            # signal connection to a loaded strip or an unprotected lamp.
            if self.pin_counts[self.nodes[feed]] == 1:
                return output, feed

    def lamp_fault(self, led):
        """Trace a broken indicator from each leg, including a resistor on either side."""
        a, k = led.pins
        high, low = self.nodes[a], self.nodes[k]
        ground = self.nodes["-"]
        if high == low:
            return self.pin_error(k, f"{a} and {k} share one connection. Separate the two LED legs.")
        if self.led_source((k, a)) in self.sources:
            return self.polarity_error(led)
        if low in self.sources and low != ground:
            driver = self.sources[low]
            route = "through a resistor " if high in self.sources else ""
            return self.pin_error(k, f"{k} is tied to {driver}. Connect {k} {route}to the top − rail.")
        # A common ground is fine. Sharing the same resistor on the way there
        # can still light one lamp, masking the wiring fault on the other.
        if low != ground and any(m.ohms and node == ground for m, node in self.edges[low]):
            mate = next((m.pins[1] for m in self.parts
                         if m.led and m != led and self.nodes[m.pins[1]] == low), None)
            if mate:
                self.shared_return = k, mate
                self.fault_hole = self.conflicting_lead([{k: 0, mate: 1}]) or self.pins[k]
                return f"{k} and {mate} share a return. Give each lamp its own resistor."
        for pin, node in ((k, low), (a, high)):
            if node in self.sources:
                continue
            if self.pin_counts[node] == 1:
                if pin == k:
                    route = "through its own resistor " if high in self.sources else ""
                    return self.pin_error(k, f"Connect {k} {route}to the top − rail.")
                return self.pin_error(a, f"{a} is open. Connect the signal and keep a resistor in series.")
            if self.pin_counts[node] > 2:
                return self.pin_error(
                    pin, f"Too many pins share {pin}. Give this LED its own series resistor."
                )
            for part, other in self.edges[node]:
                if not part.ohms:
                    continue
                outer = next(p for p in part.pins if self.nodes[p] == other)
                if pin == k and other != ground:
                    driver = self.sources.get(other)
                    cause = f"{outer} is tied to {driver}." if driver else "Finish the return path."
                    return self.pin_error(outer, f"{cause} Connect {outer} to the top − rail.")
                if pin == a and other not in self.sources:
                    return self.pin_error(outer, f"{outer} needs the signal that drives {a}.")
        return self.pin_error(a, f"{a} needs an output, its own series resistor and a return to minus.")

    def logic_loop(self, output, levels):
        """Follow unknown gate inputs upstream until an output repeats.

        Power and undriven inputs have already been checked. Each remaining
        unknown comes from another unresolved gate, possibly the same gate.
        """
        # A loop can have several edges. Prefer one that can actually be
        # changed to meet every target. Sandbox has no target truth table.
        suspects = self.suspect_inputs if self.lesson.outputs else []
        if len(suspects) == 1:
            pin = suspects[0]
            output = self.signal_source(self.nodes[pin])
        else:
            gates = {m.pins[-1]: m for m in self.blocks}
            seen = set()
            while output not in seen:
                seen.add(output)
                gate = gates[output]
                inputs = gate.pins[:-1] + ((gate.enable,) if gate.enable else ())
                pin = next(p for p in inputs if p not in levels)
                output = self.signal_source(self.nodes[pin])
        return self.pin_error(
            pin, f"Logic loop. Disconnect {output} from {pin} and drive {pin} from a separate source."
        )

    @cached_property
    def suspect_inputs(self):
        """Locate a single input change that would repair every row, without editing the board.

        A new Circuit is built for each edit, so all failed outputs can share this search.
        If more than one net could be at fault, leave the marker on the failing output.
        Two tied inputs of a symmetric gate can both be valid places to make the change.
        """
        return self.input_repairs(self.sources)

    def input_repairs(self, sources):
        """Find which gate inputs can meet the whole truth table from the given sources."""
        outputs = {m.pins[0]: self.led_source(m.pins) for m in self.parts if m.led}
        names = self.lesson.inputs.split()
        cases = [(dict(zip(names, map(int, row.inputs))), row.target) for row in self.rows]

        def matches(nodes):
            """Test a candidate routing against every supplied input and output pair."""
            targets = [outputs.get(p, nodes[p]) for p in self.lesson.outputs]
            for bits, target in cases:
                levels = self.propagate(bits, nodes)
                if any(node not in levels for node in self.sources):
                    return False
                if any(levels.get(self.signal_node(node)) != int(bit) for node, bit in zip(targets, target, strict=True)):
                    return False
            return True

        candidates = []
        for block in self.blocks:
            for pin in block.pins[:-1]:
                if pin in ("V", "G"):
                    continue
                if any(
                    matches({**self.nodes, pin: node}) for node in sources if node != self.nodes[pin]
                ):
                    candidates.append(pin)
                    if self.nodes[pin] != self.nodes[candidates[0]] or len(candidates) > 2:
                        return []
        return candidates

    def explain_case(self, row, needed, traces):
        """Keep the measured result for this case and share one trace per output."""
        pin, actual, target = row.first_difference(self.lesson.outputs)
        inputs = ", ".join(
            f"{p} stored {bit}" if p.startswith("Q") else f"{p} {'on' if bit == '1' else 'off'} ({bit})"
            for p, bit in zip(self.lesson.inputs.split(), row.inputs, strict=True)
        )
        lamp = next((part for part in self.parts if part.led and part.pins[0] == pin), None)
        subject = pin
        if lamp:
            fixture_labels = ("dock", "hydrophone", "message_receiver", "pass_reader")
            label = fixture_name(lamp) if lamp.fixture in fixture_labels else "Lamp"
            subject = f"{label} {pin}"
        states = {"0": "off (0)", "1": "on (1)"} if lamp else {"0": "low (0)", "1": "high (1)"}
        observed = states.get(actual, "unsafe" if actual == "!" else "undefined")
        result = f"{subject} was {observed}. It should have been {states[target]}."
        if pin not in traces:
            traces[pin] = self.trace_mismatch(pin, lamp, needed)
        trace = traces[pin]
        move = trace if isinstance(trace, InputMove) else None
        marker, advice = (move.lead.pin, move.advice) if move else trace
        clue = self.trace_clue(row, marker, pin)
        return LogicFeedback(row.inputs, marker, f"Tested {inputs}.", result, advice, clue, move)

    def trace_clue(self, row, marker, output):
        """Use the selected row's signals, even if the live board shows different bits."""
        if self.program_fault:
            return "A reaches the Nano. How should the program respond when A changes?"
        if marker == "I" and self.nano_inputs_crossed():
            return "Which button reaches I on the Nano? Follow its wire."
        if marker not in row.levels:
            return f"Trace the path at {marker}. Which part sends the signal?"
        if marker in self.lesson.inputs.split():
            return f"Tested {marker} at {row.levels[marker]}. Where does its signal go?"
        if marker.startswith("D"):
            return f"{marker} read {row.levels[marker]} in this test. What feeds it before Tick?"
        if marker.startswith("L"):
            return f"Start at {marker}. Which signal controls this light?"
        gate = next((m for m in self.blocks if m.pins[-1] == marker), None)
        if gate and output.startswith("L"):
            return self.gate_clue(gate, output)
        return f"{marker} read {row.levels[marker]} in this test. Where did that signal come from?"

    @staticmethod
    def gate_clue(gate, lamp):
        label = gate.label.split(" • ", 1)[0]
        inputs = " and ".join(p for p in gate.pins[:-1] if p not in ("V", "G"))
        return f"The {label} output {gate.pins[-1]} drives lamp {lamp}. Start there and check what feeds {inputs}."

    def nano_inputs_crossed(self):
        """Identify the two button paths at D2 and D3, independent of button states."""
        return ("J" in self.nodes and self.nodes["I"] == self.nodes["B"]
                and self.nodes["J"] == self.nodes["A"])

    def trace_mismatch(self, pin, lamp, needed):
        """Point to a suspect input or to the source of the mismatched result."""
        if (self.lesson.programmable and lamp and self.signal_source(self.nodes["I"]) == "A"
                and self.led_source(lamp.pins) == self.nodes["E"]):
            # The Nano already receives A and drives the protected exit sign.
            # Keep the player on the program choice instead of undoing good wires.
            self.program_fault = True
            return "E", f"A reaches I. {self.program} gives {PROGRAM_RULES[self.program]}. Press P to compare programs."
        if self.nano_inputs_crossed():
            return "I", "Trace one Nano input at a time. Which button reaches D2?"
        if pin in ("D1", "D0", "L1", "L0"):
            other = pin[0] + ("0" if pin[1] == "1" else "1")
            if other in self.lesson.outputs and self.crossed_pair(pin, other):
                if not lamp:
                    return pin, "The D signals are swapped. Switch the wires at D1 and D0. Leave the Q wires in place."
                # The signal can enter the branch through the resistor first.
                mate = next(m for m in self.parts if m.led and m.pins[0] == other)
                feed, second = self.led_feed(lamp.pins), self.led_feed(mate.pins)
                driver = self.sources[self.nodes[feed]]
                fix = f"The lamp signals are swapped. Switch the wires at {feed} and {second}."
                if "Q1" in self.nodes:
                    return feed, f"{driver} drives {pin}. {fix}"
                gate = next((m for m in self.blocks if m.pins[-1] == driver), None)
                source = f"The {gate.op} output {driver}" if gate else driver
                # Keep the gate marker for a direct lead. With an upstream resistor,
                # point to its signal end so the player leaves the LED leg alone.
                return driver if feed == pin else feed, f"{source} drives lamp {pin}. {fix}"
        for button in self.lesson.inputs.split():
            if button.startswith("Q") or self.nodes[button] in needed:
                continue
            if self.lesson.open_gates and not self.blocks:
                return button, f"Button {button} is unused. Press G to compare gates and place one on the board."
            if len(self.blocks) == 1 and self.blocks[0].is_controller and "Q0" not in self.nodes:
                contact = "I" if button == "A" else "J"
                if contact in self.nodes:
                    driver = self.signal_source(self.nodes[contact])
                    source = {"+": "red +", "-": "blue −"}.get(driver, driver)
                    pad = f"{contact} ({NANO_NAMES[contact]})"
                    return contact, f"Button {button} is unused. Move {pad} from {source} to {button}."
            for gate in self.blocks:
                if len(gate.pins) == 3:
                    a, b, _ = gate.pins
                    if self.nodes[a] == self.nodes[b]:
                        return button, f"Button {button} is unused. Give {a} and {b} separate signals."
            if (self.lesson.open_gates or button == self.lesson.guided_input) and all(
                self.signal_source(self.nodes[p]) for gate in self.blocks for p in gate.pins[:-1]
            ):
                suspects = self.suspect_inputs
                if len(suspects) == 1:
                    contact = suspects[0]
                    lead = self.strip_lead(contact)
                    driver = self.signal_source(self.nodes[contact])
                    # A single named button keeps the instruction aligned with the Move label.
                    if (lead and driver in self.lesson.inputs.split() and not driver.startswith("Q")
                            and [p for p, h in self.pins.items() if strip(h) == strip(lead.fixed)] == [driver]
                            and self.input_repairs((self.nodes[button],)) == suspects):
                        return InputMove(lead, driver, button)
                return button, f"Button {button} is unused. Reroute the input wiring to use {button}. Keep outputs separate."
            return button, f"Button {button} is unused. Connect it to a gate input."

        suspects = self.suspect_inputs
        if len(suspects) == 2:
            a, b = suspects
            return a, f"{a} and {b} share a signal. Give each input its own signal."
        if suspects:
            contact = suspects[0]
            driver = self.signal_source(self.nodes[contact])
            if (driver == "A" and {"Q1", "I", "J", "E"} <= self.nodes.keys()
                    and self.signal_source(self.nodes["I"]) == "A" and self.signal_source(self.nodes["J"]) == "B"
                    and any(m.op == "AND" and contact in m.pins[:-1] for m in self.blocks)):
                return contact, f"A feeds {contact} even in a storm. With B on, compare A with E."
            source = {"+": "+5 V", "-": "ground"}.get(driver, driver)
            return contact, f"Check input {contact}. It currently gets its signal from {source}."
        if not lamp:
            driver = self.signal_source(self.nodes[pin])
            source = {"+": "+5 V", "-": "ground"}.get(driver, driver)
            return pin, f"{source} drives {pin}. On Tick, {pin} sets Q{pin[1:]}. Check this path."

        feed = self.led_feed(lamp.pins)
        driver = self.sources[self.nodes[feed]]
        gate = next((block for block in self.blocks if block.pins[-1] == driver), None)
        if gate:
            return driver, self.gate_clue(gate, pin)
        return driver, f"{driver} drives lamp {pin}. Check which signal should control the lamp."

    def load_pin(self, output):
        """Follow the signal into the resistor first when it sits upstream of the lamp."""
        lamp = next((m for m in self.parts if m.led and m.pins[0] == output), None)
        return self.led_feed(lamp.pins) if lamp else output

    def strip_lead(self, pin):
        """Only select an unambiguous branch, never guess between two shared leads."""
        pad = strip(self.pins[pin])
        if any(name != pin and strip(h) == pad for name, h in self.pins.items()):
            return
        leads = [SignalLead(pin, h, wire) for wire in self.wires if strip(wire[0]) != strip(wire[1])
                 for h in wire if strip(h) == pad]
        if len(leads) == 1:
            return leads[0]

    def empty_strip_lead(self, pin):
        """Identify the only lead at this input when its far strip reaches nothing else."""
        lead = self.strip_lead(pin)
        if not lead:
            return
        far = strip(lead.fixed)
        if far[0] != "strip" or any(strip(h) == far for h in self.pins.values()):
            return
        if not any(strip(h) == far for wire in self.wires if wire != lead.wire for h in wire):
            return lead

    def case_wire(self, case):
        """If a driver feeds several loads, select the jumper at the failing load."""
        if not case or self.failed_cases.get(case.inputs) is not case or self.program_fault:
            return
        if case.pin == self.lesson.guided_input and case.input_move is None:
            # Keep the failed-row marker, but don't offer a move on an unrelated source lead.
            return
        output, _, _ = self.rows[int(case.inputs, 2)].first_difference(self.lesson.outputs)
        feed = self.load_pin(output)
        pin = feed if feed and self.nodes[feed] == self.nodes[case.pin] else case.pin
        return self.strip_lead(pin)

    def mark_memory_bypass(self, gate):
        """Find where the saved bit returns to memory without passing through NOT."""
        if (gate.op != "NOT" or self.lesson.inputs != "Q0" or self.lesson.outputs != ("L", "D0")
                or self.lesson.table != ("01", "10")):
            return
        saved = self.nodes["Q0"]
        if self.nodes["D0"] != saved or self.nodes[gate.pins[0]] != saved:
            return
        self.memory_bypass = True
        message = "Q0 feeds D0 without going through NOT. Tick stores the same bit."
        if lead := self.strip_lead("D0"):
            self.fault_hole, self.fault_wire = lead.hole, lead.wire
            return message
        return self.pin_error("D0", message)

    def crossed_leads(self, case, wire, end):
        """Offer a swap only after the player picks the load end of a confirmed reversal."""
        first = self.case_wire(case)
        if not first or first.wire != wire or first.hole != end:
            return
        output, _, _ = self.rows[int(case.inputs, 2)].first_difference(self.lesson.outputs)
        mate = {"D0": "D1", "D1": "D0", "L0": "L1", "L1": "L0"}.get(output)
        if mate not in self.lesson.outputs or not self.crossed_pair(output, mate):
            return
        if first.pin == self.load_pin(output) and (other := self.strip_lead(self.load_pin(mate))):
            return LeadSwap(first, other)

    def crossed_pair(self, pin, other):
        """Only call a pair swapped when exchanging these two columns fixes every failing row."""
        a, b = self.lesson.outputs.index(pin), self.lesson.outputs.index(other)
        for row in self.rows:
            bits = list(row.actual)
            bits[a], bits[b] = bits[b], bits[a]
            if "".join(bits) != row.target:
                return False
        return True

    def check_logic(self):
        """Diagnose supply, input and output mistakes before accepting a logic design."""
        if error := self.check_button_power():
            return error
        if error := self.check_gate_power():
            return error
        if self.controller_fault:
            p, rail = self.controller_fault
            note = self.supply_error(p, rail, f"Nano power missing at {p}. Trace both power pins.")
            if self.nodes.get("V") == self.nodes["-"] and self.nodes.get("G") == self.nodes["+"]:
                return self.pin_error(
                    "V", "Nano power is reversed. Remove both power leads before reconnecting V and G."
                )
            return note
        logic_pins = [p for m in self.parts if not m.profile for p in m.pins]
        for p in logic_pins:
            if self.signal_source(self.nodes[p]) is None:
                name = f"{p} ({NANO_NAMES[p]})" if p in ("I", "J") else p
                return self.input_error(p, f"{name} is floating. It needs a signal from a source.")
        needed = {self.signal_node(self.nodes[p]) for p in self.lesson.outputs if p.startswith("D")}
        for led in (m for m in self.parts if m.led):
            feed = self.led_feed(led.pins)
            source = self.nodes.get(feed)
            if source not in self.sources:
                anode = led.pins[0]
                if any(anode in row.unprotected for row in self.rows):
                    return self.pin_error(anode, f"LED {anode} needs its own series resistor.")
                return self.lamp_fault(led)
            if self.sources[source] in ("+", "-"):
                # All story indicators must change state. Follow the actual
                # feed, even when the resistor sits before the LED.
                a = led.pins[0]
                return self.pin_error(
                    feed, f"{feed} is tied to {self.sources[source]}. Use a changing signal to drive {a}."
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
                    needed.update(self.signal_node(self.nodes[p]) for p in m.pins[:-1])
                    if m.enable:
                        needed.add(self.signal_node(self.nodes[m.enable]))
        unused = [m for m in self.blocks if self.nodes[m.pins[-1]] not in needed]
        if unused:
            # Point to the free end of a bypassed chain before its upstream gates.
            m = min(unused, key=lambda gate: self.pin_counts[self.nodes[gate.pins[-1]]])
            pin = m.pins[-1]
            self.unused_output = pin
            return (self.mark_memory_bypass(m)
                    or self.pin_error(pin, f"{m.label} is bypassed. Use its output {pin} in your circuit."))
        traces = {}
        for row in self.rows:
            if not row.passed:
                self.failed_cases[row.inputs] = self.explain_case(row, needed, traces)
        if first := self.logic_feedback:
            return self.pin_error(first.pin, first.message)
        return ""

    def lamp_reading(self, values):
        """Report lit and unprotected LEDs with no analog voltage data."""
        lit, bare = self.illuminate(values)
        return lit, bare, None

    def propagate(self, inputs, nodes):
        """Follow known input and supply values through gates until signals settle."""
        values = {nodes["+"]: 1, nodes["-"]: 0}
        values.update({nodes[p]: v for p, v in inputs.items() if p in nodes and p not in self.undriven_buttons})
        for _ in self.blocks:
            for m in self.blocks:
                if m in self.gate_supply_faults:
                    continue
                if m.enable and values.get(self.signal_node(nodes[m.enable])) != 0:
                    # High or disconnected EN releases the output. It must not read as a zero.
                    continue
                args = m.pins[:-1]
                if m.op in ("MASK", "COPY"):
                    if nodes["V"] != nodes["+"] or nodes["G"] != nodes["-"]:
                        continue
                    args = args[2:]
                sources = [self.signal_node(nodes[p]) for p in args]
                if all(node in values for node in sources):
                    bits = [values[node] for node in sources]
                    value = int(FUNCTIONS[m.op](bits))
                    if self.lesson.programmable and m.op == "COPY":
                        value = programmed_output(self.program, value)
                    values[nodes[m.pins[-1]]] = value
        return values

    def evaluate(self, inputs, target):
        """Simulate one test case and collect signal levels and LED observations."""
        values = self.propagate(inputs, self.nodes)
        levels = {
            pin: values[source]
            for pin, node in self.nodes.items()
            if (source := self.signal_node(node)) in values
        }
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

    @lru_cache(maxsize=32)
    def bare_after_toggle(self, inputs, button):
        """Find a lamp that would lose protection when a live input changes."""
        if not any(part.led for part in self.parts):
            return
        bits = dict(inputs)
        bits[button] ^= 1
        values = self.propagate(bits, self.nodes)
        return min(self.illuminate(values, bare_only=True)[1], default=None)
