"""Solderless-board geometry, jumper endpoints and DC connectivity. No screen coordinates here."""

import json
from dataclasses import dataclass, field
from functools import cache
from math import isclose, isfinite

from battery_quest.common.branches import DISCRETE, LEDS, resolve_branches
from battery_quest.common.logic import level, resolve_logic
from battery_quest.paths import DATA

HARDWARE = json.loads((DATA / "hardware.json").read_text(encoding="utf-8"))
BOARDS, BATTERIES = HARDWARE["boards"], HARDWARE["batteries"]
MODULES = HARDWARE["modules"]
LOGIC = HARDWARE["logic"]
IC_ART = frozenset(("ic", "ic_dip", "ic_smd", "ic_grid"))
COLUMNS = 30
WIRE_COLORS = {"Red": "#dd473d", "Orange": "#ec8418", "Yellow": "#f5ca26", "Green": "#129569",
               "Blue": "#257fc9", "Violet": "#9550c7", "Pink": "#e45497", "Black": "#202936"}
ROWS = "ABCDEFGHIJ"
TOP_PLUS, TOP_MINUS, LOWER_PLUS, LOWER_MINUS = -2, -1, 10, 11
# Physical row pitch numbers include the two unused pitches in the center channel.
PITCH_ROW = (0, 1, 2, 3, 4, 7, 8, 9, 10, 11)
HEADER_SPAN = {"pico": 7, "nano": 6, "esp32": 10}
POWER_PINS = {"pico": ("VBUS", "VSYS"), "nano": ("5V", "VIN"), "esp32": ("5V",)}
for key, board in BOARDS.items():
    if "header" in board:
        base = board["header"]
        BOARDS[key] = {**BOARDS[base], **board}
        HEADER_SPAN[key] = HEADER_SPAN[base]
        POWER_PINS[key] = POWER_PINS[base]
INPUT_ONLY = {"VP / GPIO36", "VN / GPIO39", "GPIO34", "GPIO35", "A6 / ADC only", "A7 / ADC only"}
FLASH = {"D2 / GPIO9", "D3 / GPIO10", "CMD / GPIO11", "D1 / GPIO8", "D0 / GPIO7", "CLK / GPIO6"}


def art_of(socket):
    """Get the modeled footprint or the saved icon for an imported chip."""
    return getattr(socket.profile, "art", "") or socket.art_hint


@dataclass(frozen=True)
class Pin:
    """Identify a physical header contact and its electrical role."""

    key: str
    name: str
    column: int
    pitch: int
    role: str


def header_role(art, name):
    """Classify a controller header pin by its electrical function."""
    if name in POWER_PINS[art]:
        return "vin"
    if name in {"GND", "AGND"}:
        return "ground"
    if name in {"3V3", "3V3 OUT"}:
        return "3v3"
    if name in INPUT_ONLY or name in FLASH:
        return "reserved"
    if name.startswith(("GP", "D", "A0", "A1", "A2", "A3", "A4", "A5", "TX /", "RX /")):
        return "gpio"
    return "control"


@cache
def pins(art):
    """Build named pins with physical offsets and roles for this footprint."""
    if art in LOGIC:
        labels = HARDWARE["dip14"][LOGIC[art]["layout"]]
        roles = {"VCC": "vin", "GND": "ground", "NC3": "reserved", "NC11": "reserved"}
        return tuple(
            Pin(
                key,
                f"{i} · {key}",
                min(i - 1, 14 - i),
                3 if i <= 7 else 0,
                roles.get(key, "output" if key.endswith("Y") else "input"),
            )
            for i, key in enumerate(labels, 1)
        )
    if art in BOARDS:
        return tuple(
            Pin(f"{side}{i}", name, i, offset, header_role(art, name))
            for side, offset in (("right", 0), ("left", HEADER_SPAN[art]))
            for i, name in enumerate(BOARDS[art][side])
        )
    if art in {"resistor", "capacitor"}:
        return (Pin("1", "1", 0, 0, "vin"), Pin("2", "2", 3 if art == "resistor" else 1, 0, "ground"))
    if art in LEDS:
        return (Pin("A", "A", 0, 0, "vin"), Pin("K", "K", 1, 0, "ground"))
    names = ("V+", "GND")
    if art in MODULES:
        names = MODULES[art].get("pins", ("VDD", "GND", "SDA", "SCL"))
    roles = {"VDD": "vin", "V+": "vin", "GND": "ground", "SDA": "sda", "SCL": "scl"}
    return tuple(Pin(name, name, i, 0, roles.get(name, "signal")) for i, name in enumerate(names))


def pin_end(ref, key):
    """Identify a jumper endpoint that moves with a component pin."""
    return ("pin", ref, key)


def hole(page, column, row):
    """Identify a fixed contact by page, column and row."""
    return ("hole", page, column, row)


def rail_hole(column):
    """Skip the gap after every five contacts along a power rail."""
    return column % 6 != 5


def valid_hole(end, columns=COLUMNS):
    """Check the page and coordinates against the grid and rail gaps."""
    if len(end) != 4 or end[0] != "hole" or any(type(v) is not int for v in end[1:]):
        return False
    _, page, col, row = end
    return (
        page >= 0
        and 0 <= col < columns
        and TOP_PLUS <= row <= LOWER_MINUS
        and (0 <= row <= 9 or rail_hole(col))
    )


@cache
def footprint(art, turns=0):
    """Rotate the physical header coordinates around the first bounding-box corner."""
    points = {p.key: (p.column, p.pitch) for p in pins(art)}
    for _ in range(turns % 4):
        height = max(y for x, y in points.values())
        points = {key: (height - y, x) for key, (x, y) in points.items()}
    return points


def locations(art, position, turns=0):
    """Map rotated pin offsets to holes while accounting for the center trench."""
    page, col, row = position
    return {
        key: hole(page, col + x, PITCH_ROW.index(PITCH_ROW[row] + y))
        for key, (x, y) in footprint(art, turns).items()
    }


@cache
def dimensions(art, turns=0):
    """Return the column count and vertical pitch span of the rotated pins."""
    points = footprint(art, turns).values()
    return max(x for x, y in points) + 1, max(y for x, y in points)


@cache
def allowed_rows(art, turns=0):
    """Find anchor rows that seat every pin and keep DIP chips across the trench."""
    if art in LOGIC:
        return () if turns % 2 else (4,)  # DIP pins land in rows e and f.
    offsets = {y for x, y in footprint(art, turns).values()}
    return tuple(
        row for row, pitch in enumerate(PITCH_ROW) if all(pitch + dy in PITCH_ROW for dy in offsets)
    )


def bounds(art, position, turns=0):
    """Translate the package outline to absolute hole-pitch coordinates."""
    _, col, row = position
    left, top, right, bottom = outline(art, turns)
    return col + left, PITCH_ROW[row] + top, col + right, PITCH_ROW[row] + bottom


@cache
def outline(art, turns=0):
    """Package edges in hole pitches relative to the rotated header bounds."""
    if turns:
        left, top, right, bottom = outline(art, turns - 1)
        height = dimensions(art, turns - 1)[1]
        return height - bottom, left, height - top, right
    width, span = dimensions(art)
    if art in LOGIC:
        return -0.5, -0.45, 6.5, 3.45
    if art in BOARDS:
        first, last = BOARDS[art]["rows"]
        dx = (width - 1) / (last - first)
        dy = span / (BOARDS[art]["width"] - 19)
        return -first * dx, -9 * dy, (384 - first) * dx, (BOARDS[art]["width"] - 9) * dy
    if art in LEDS:
        return -0.4, -0.8, 1.4, 0.4
    if art == "capacitor":
        return -0.4, -1.05, 1.4, 0.35
    if art == "resistor":
        return -0.4, -0.7, width - 0.6, 0.7
    if art in IC_ART:
        return -0.6, -0.4, width - 0.4, 1.65
    return -0.6, -1.65, width - 0.4, 0.4


def overlaps(a, b):
    """Test whether two package rectangles touch or intersect."""
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def strip(end):
    """Map each hole to its shared rail or five-contact terminal strip."""
    _, page, col, row = end
    if row in (TOP_PLUS, TOP_MINUS, LOWER_PLUS, LOWER_MINUS):
        return ("bus", page, row)
    return ("strip", page, col, row // 5)


def normalized_wire(a, b):
    """Give either ordering of the same jumper a single storage key."""
    return tuple(sorted((a, b)))


@dataclass(frozen=True)
class Feed:
    """Supply a pair of board rails at a fixed voltage or the default rail voltage."""

    name: str = "Main output"
    page: int = 0
    lower: bool = False
    voltage: float | None = None  # Follow the scenario's default rail when blank.

    def validate(self):
        """Check the output name, board index, rail selection and optional voltage."""
        if (
            not self.name.strip()
            or type(self.page) is not int
            or self.page < 0
            or type(self.lower) is not bool
        ):
            raise ValueError("Give the output a name and a positive board number.")
        if self.voltage is not None and (not isfinite(self.voltage) or self.voltage <= 0):
            raise ValueError("Output voltage must be positive.")

    def leads(self, key):
        """Generate the positive and return jumpers for the selected rail pair."""
        rows = (LOWER_PLUS, LOWER_MINUS) if self.lower else (TOP_PLUS, TOP_MINUS)
        return {
            normalized_wire(("source", key, polarity), hole(self.page, 28, row))
            for polarity, row in zip(("+", "-"), rows)
        }


@dataclass
class Wiring:
    """Track components, jumpers and power connections across breadboards."""

    positions: dict = field(default_factory=dict)  # ref -> (board page, column, row)
    wires: set = field(default_factory=lambda: Feed().leads("S1"))  # unordered pairs of endpoints

    turns: dict = field(default_factory=dict)
    feeds: dict = field(default_factory=lambda: {"S1": Feed()})

    widths: dict = field(default_factory=dict)

    panels: set = field(default_factory=lambda: {0})
    colors: dict = field(default_factory=dict)

    def paint(self, wire, color):
        """Store an explicit jumper color or revert to automatic coloring."""
        if color in WIRE_COLORS and wire in self.wires:
            self.colors[wire] = color
        else:
            self.colors.pop(wire, None)

    def remove_wires(self, wires):
        """Discard the requested jumpers and any matching color overrides."""
        for wire in list(wires):
            self.wires.discard(wire)
            self.colors.pop(wire, None)

    def page_ids(self):
        """Collect board numbers from explicit pages and placed circuit elements."""
        return sorted(
            self.panels
            | self.widths.keys()
            | {p[0] for p in self.positions.values()}
            | {f.page for f in self.feeds.values()}
            | {end[1] for wire in self.wires for end in wire if end[0] == "hole"}
        )

    def add_board(self):
        """Allocate a new page after the highest existing board number."""
        page = max(self.page_ids(), default=-1) + 1
        self.panels.add(page)
        return page

    def endpoint_page(self, end):
        """Resolve a pin, rail hole or supply terminal to its board page."""
        if end[0] == "source":
            return self.feeds[end[1]].page
        if end[0] == "pin":
            return self.positions[end[1]][0]
        return end[1]

    def board_contents(self, page):
        """Collect parts, attached wires and outputs affected by deleting a page."""
        refs = {ref for ref, pos in self.positions.items() if pos[0] == page}
        wires = {w for w in self.wires if any(self.endpoint_page(e) == page for e in w)}
        feeds = {key for key, f in self.feeds.items() if f.page == page}
        return refs, wires, feeds

    def remove_board(self, page, board):
        """Remove the page and all connections that depend on its contents."""
        refs, wires, feeds = self.board_contents(page)
        self.panels = set(self.page_ids()) - {page}
        self.remove_wires(wires)
        for ref in refs:
            del board[ref]
            del self.positions[ref]
            self.turns.pop(ref, None)
        for key in feeds:
            del self.feeds[key]
        self.widths.pop(page, None)

    def columns(self, page):
        """Use the saved width for extended boards and the standard width otherwise."""
        return self.widths.get(page, COLUMNS)

    def set_feed(self, key, feed):
        """Validate the assignment and rewire only when changing rail pairs."""
        feed.validate()
        if any((f.page, f.lower) == (feed.page, feed.lower) for k, f in self.feeds.items() if k != key):
            raise ValueError("Those rails already have an output. Choose another bank or board number.")
        previous = self.feeds.get(key)
        if previous and (previous.page, previous.lower) == (feed.page, feed.lower):
            self.feeds[key] = feed
            return
        self.remove_feed(key)
        self.feeds[key] = feed
        self.panels.add(feed.page)
        self.wires.update(feed.leads(key))

    def remove_feed(self, key):
        """Delete an output and disconnect its terminals."""
        self.feeds.pop(key, None)
        self.disconnect("source", key)

    def disconnect(self, kind, ref):
        """Remove every lead attached to a particular device or supply."""
        self.remove_wires(w for w in self.wires if any(e[:2] == (kind, ref) for e in w))

    def fits(self, board, art, position, excluding=None, turns=None):
        """Check grid limits and package clearance, ignoring the part being moved."""
        if turns is None:
            turns = self.turns.get(excluding, 0)
        page, col, row = position
        if (
            page < 0
            or row not in allowed_rows(art, turns)
            or not 0 <= col <= self.columns(page) - dimensions(art, turns)[0]
        ):
            return False
        rect = bounds(art, position, turns)
        return all(
            not self.collides(art, position, turns, rect, art_of(board[ref]), other, self.turns.get(ref, 0))
            for ref, other in self.positions.items()
            if ref != excluding and other[0] == page
        )

    @staticmethod
    def collides(art, pos, turns, rect, other_art, other_pos, other_turns):
        """Allow nearby discrete parts to overlap visually if their holes differ."""
        if not overlaps(rect, bounds(other_art, other_pos, other_turns)):
            return False
        small = DISCRETE | {"capacitor"}
        if art in small and other_art in small:
            a = set(locations(art, pos, turns).values())
            return not a.isdisjoint(locations(other_art, other_pos, other_turns).values())
        return True

    def free_position(self, board, art, page=0, excluding=None):
        """Search successive pages for the first available mounting position."""
        while True:
            for col in range(self.columns(page)):
                for row in allowed_rows(art, self.turns.get(excluding, 0)):
                    pos = (page, col, row)
                    if self.fits(board, art, pos, excluding):
                        return pos
            page += 1

    def forget(self, ref):
        """Drop a component's position, rotation and pin connections."""
        self.positions.pop(ref, None)
        self.turns.pop(ref, None)
        self.disconnect("pin", ref)

    def encoded(self):
        """Assemble the board layout and jumper colors for project storage."""
        return {
            "panels": sorted(self.panels),
            "widths": self.widths,
            "positions": self.positions,
            "jumpers": sorted(self.wires),
            "colors": [(a, b, self.colors[a, b]) for a, b in sorted(self.wires & self.colors.keys())],
            "turns": self.turns,
            "feeds": {k: vars(f) for k, f in self.feeds.items()},
        }

    @classmethod
    def decode(cls, data, board):
        """Restore and validate the wiring, migrating older board layouts as needed."""
        layout = cls()
        if set(data["positions"]) != set(board):
            raise ValueError("Each part needs one breadboard position.")
        panels = data.get("panels", [0])
        if not isinstance(panels, list) or any(type(p) is not int or p < 0 for p in panels):
            raise ValueError("Invalid saved breadboard IDs.")
        layout.panels = set(panels)
        layout.widths = {int(k): v for k, v in data.get("widths", {}).items()}
        if any(k < 0 or type(v) is not int or v < COLUMNS or v % COLUMNS for k, v in layout.widths.items()):
            raise ValueError("Invalid saved rail length.")
        layout.turns = data.get("turns", {})
        if any(k not in board or type(t) is not int or t not in range(4) for k, t in layout.turns.items()):
            raise ValueError("Invalid saved rotation.")
        if "feeds" in data:
            layout.feeds.clear()
            for key, spec in data["feeds"].items():
                layout.set_feed(key, Feed(**spec))
            layout.wires.clear()
        for ref, raw in data["positions"].items():
            pos = tuple(raw)
            if (
                len(pos) != 3
                or any(type(v) is not int for v in pos)
                or not layout.fits(board, art_of(board[ref]), pos, ref)
            ):
                raise ValueError(f"Invalid breadboard position for {ref}.")
            layout.positions[ref] = pos
        valid = {pin_end(ref, p.key) for ref, s in board.items() for p in pins(art_of(s))}
        if "feeds" not in data:
            layout.legacy_feeds(
                {pos[0] for pos in layout.positions.values()}
                | {e[1] for wire in data["jumpers"] for e in wire if e[0] == "hole"}
            )
        valid.update(("source", key, pole) for key in layout.feeds for pole in ("+", "-"))
        for raw in data["jumpers"]:
            a, b = map(tuple, raw)
            if a == b or any(
                e not in valid and not (len(e) == 4 and valid_hole(e, layout.columns(e[1]))) for e in (a, b)
            ):
                raise ValueError("Saved jumper has an invalid endpoint.")
            layout.wires.add(normalized_wire(a, b))
        for a, b, color in data.get("colors", []):
            layout.paint(normalized_wire(tuple(a), tuple(b)), color)
        return layout

    def legacy_feeds(self, pages):
        """Recreate the implicit supply outputs of older multi-board saves."""
        for page in sorted(pages - {0}):
            self.set_feed(f"S{page + 1}", Feed(f"Board {page + 1}", page))

    @classmethod
    def from_parallel(cls, board):
        """Give each old load independent strips, preserving its two saved switch states."""
        layout = cls()
        if not board:
            return layout
        layout.remove_feed("S1")
        banks = {}
        page, col = 0, 1
        for ref, socket in board.items():
            art = art_of(socket)
            width, _ = dimensions(art)
            row = min(allowed_rows(art), key=lambda r: abs(r - 2))
            while col + width <= COLUMNS and not layout.fits(board, art, (page, col, row)):
                col += 1
            voltage = getattr(socket.profile, "rail_v", None)
            banks_full = len(banks.get(page, {})) == 2 and voltage not in banks[page]
            if col + width > COLUMNS or banks_full:
                page, col = page + 1, 1
            rails = banks.setdefault(page, {})
            if voltage not in rails:
                lower = bool(rails)
                rails[voltage] = LOWER_PLUS if lower else TOP_PLUS
                key = f"S{len(layout.feeds) + 1}"
                layout.set_feed(key, Feed(f"Output {key[1:]}", page, lower, voltage))
            positive_row = rails[voltage]
            layout.positions[ref] = (page, col, row)
            anchor = min(col + 2, COLUMNS - 2)
            anchor -= int(not rail_hole(anchor))
            power_role = (
                "3v3" if art == "esp32" and voltage is not None and 3.0 <= voltage <= 3.6 else "vin"
            )
            for enabled, role, rail in (
                (socket.positive, power_role, positive_row),
                (socket.ground, "ground", positive_row + 1),
            ):
                pin = next(p for p in pins(art) if p.role == role)
                if enabled:
                    layout.wires.add(normalized_wire(pin_end(ref, pin.key), hole(page, anchor, rail)))
            col += width + 3
        return layout


class Connections:
    """Merge electrically common points without relying on jumper direction."""

    def __init__(self):
        """Start with each electrical node in its own set."""
        self.parents = {}

    def root(self, net):
        """Follow parent links to the representative of a connected net."""
        while net in self.parents:
            net = self.parents[net]
        return net

    def join(self, a, b):
        """Merge the two endpoint sets when their representatives differ."""
        a, b = self.root(a), self.root(b)
        if a != b:
            self.parents[a] = b


class Nets(Connections):
    """Join occupied strips, jumpers and common controller ground pins into nets."""

    def __init__(self, board, wiring, default_rail_v=5.0):
        """Resolve physical connections, driven nets, logic outputs and DC branches."""
        super().__init__()
        self.terminals = {}
        for ref, position in wiring.positions.items():
            art = art_of(board[ref])
            holes = locations(art, position, wiring.turns.get(ref, 0))
            terminals = [(p, strip(holes[p.key])) for p in pins(art)]
            self.terminals[ref] = terminals
            grounds = [net for p, net in terminals if p.role == "ground"]
            for net in grounds[1:]:
                self.join(grounds[0], net)
            for pin, net in terminals:
                self.join(pin_end(ref, pin.key), net)
        for a, b in wiring.wires:
            self.join(self.endpoint(a), self.endpoint(b))
        for key in wiring.feeds:
            self.join(("source", key, "-"), ("return",))
        self.voltages = {
            self.root(("source", key, "+")): (feed.voltage or default_rail_v)
            for key, feed in wiring.feeds.items()
        }
        self.parallel_sources = len(self.voltages) != len(wiring.feeds)
        self.ground = self.root(("return",))
        self.terminals = {
            ref: [(p, self.root(net)) for p, net in entries] for ref, entries in self.terminals.items()
        }
        self.shorted = self.ground in self.voltages
        self.powered = set()
        self.signal_ready = set()
        self.input_voltages = {}
        self.input_errors = {}
        self.direct_3v3 = set()
        self.evaluate(board)
        chips = {ref: LOGIC[art_of(s)]["gate"] for ref, s in board.items() if art_of(s) in LOGIC}
        self.logic_outputs = resolve_logic(self, chips)
        self.drives.update(self.logic_outputs)
        self.branches, self.series_parts, self.reversed_led_for = resolve_branches(board, self)
        self.off = {ref for branch in self.branches if branch.off for ref in branch.members}
        self.powered.update(self.series_parts)

    def logic_state(self, ref, key):
        """Report a pin's logic level relative to its chip supply."""
        if ref not in self.powered:
            return "OFF"
        vcc = self.drives[self.root(pin_end(ref, "VCC"))]
        net = self.root(pin_end(ref, key))
        voltage = 0 if net == self.ground else self.drives.get(net)
        return {True: "HIGH", False: "LOW", None: "?"}[level(voltage, vcc)]

    def issue(self, board, ref):
        """Explain the missing connection or invalid supply for one part."""
        tag = f"{ref} {board[ref].label}"
        if ref in self.input_errors:
            return f"{tag}: {self.input_errors[ref]}"
        if led := self.reversed_led_for.get(ref):
            positions = board.wiring.positions
            page = positions[led][0]
            board_name = f"Board {page + 1} · " if page != positions[ref][0] else ""
            return f"{board_name}{led} LED is reversed. Connect A toward + and K toward −."
        if self.ground not in self.nets(ref, "ground") and art_of(board[ref]) not in DISCRETE:
            return f"{tag} needs GND connected to supply −."
        if art_of(board[ref]) in LEDS:
            return f"{tag} needs a path from power to A and from K to ground."
        if art_of(board[ref]) == "resistor":
            return f"{tag} needs a complete rail-to-return branch. Check both leads."
        return f"{tag} needs its power input wired to a live supply."

    def endpoint(self, end):
        """Collapse a physical hole to its strip while preserving device terminals."""
        return strip(end) if end[0] == "hole" else end

    def nets(self, ref, role):
        """Collect the electrical nets connected to a part's pins of one role."""
        return {net for pin, net in self.terminals[ref] if pin.role == role}

    def regulator_outputs(self, board, controllers):
        """Find regulators energized through VIN, retaining who drives each 3V3 net."""
        rails = dict(self.voltages)
        owners = {}
        while True:
            before = set(rails)
            for ref in controllers:
                inputs = self.nets(ref, "vin") & rails.keys()
                nominal_5v = any(isclose(rails[n], 5, rel_tol=0, abs_tol=0.25) for n in inputs)
                if not inputs or (art_of(board[ref]) == "esp32" and not nominal_5v):
                    continue
                for net in self.nets(ref, "3v3"):
                    owners.setdefault(net, set()).add(ref)
                    rails.setdefault(net, 3.3)
            if before == rails.keys():
                return rails, owners

    def esp_input(self, ref, rails, owners):
        """Check for conflicting ESP32 power inputs and out-of-range rail voltages."""
        five = self.nets(ref, "vin") & rails.keys()
        direct = {n for n in self.nets(ref, "3v3") if n in self.voltages or owners.get(n, set()) - {ref}}
        if five and direct:
            return None, "Both power headers are driven. Use just one supply input."
        inputs = direct or five
        if not inputs:
            return None, ""
        voltage = rails[next(iter(inputs))]
        if direct and not 3.0 <= voltage <= 3.6:
            return None, f"The 3V3 pin sees {voltage:g} V. Supply regulated 3.3 V here."
        if five and not isclose(voltage, 5, rel_tol=0, abs_tol=0.25):
            return None, f"The 5V pin sees {voltage:g} V. Use a nominal 5 V supply here."
        return voltage, ""

    def evaluate(self, board):
        """Resolve powered controllers, GPIO drivers and connected I²C devices."""
        controllers = {
            r
            for r in self.terminals
            if art_of(board[r]) in BOARDS and self.ground in self.nets(r, "ground")
        }
        esp = {r for r in controllers if art_of(board[r]) == "esp32"}
        rails, owners = self.regulator_outputs(board, controllers)
        for ref in esp:
            _, error = self.esp_input(ref, rails, owners)
            if error:
                self.input_errors[ref] = error
        if self.input_errors:
            controllers.difference_update(self.input_errors)
            rails, owners = self.regulator_outputs(board, controllers)
        self.shorted |= self.ground in owners
        for ref in controllers:
            inputs = self.nets(ref, "vin") & rails.keys()
            voltage = next((rails[n] for n in inputs), None)
            if ref in esp:
                voltage, _ = self.esp_input(ref, rails, owners)
            if voltage is None:
                continue
            self.input_voltages[ref] = voltage
            if ref in esp and not inputs:
                self.direct_3v3.add(ref)
        active = set(self.input_voltages)
        self.powered.update(active)
        sources = set(rails)
        gpio = {r: self.nets(r, "gpio") - sources - {self.ground} for r in active}
        drivers = set().union(*gpio.values())
        self.drives = dict(rails)
        self.drives.update({net: self.gpio_voltage(board, r) for r, nets in gpio.items() for net in nets})
        self.gpios = drivers
        self.outputs = sources
        for ref, socket in board.items():
            art = art_of(socket)
            if art in DISCRETE or art in BOARDS:
                continue
            if self.nets(ref, "vin") & sources and self.ground in self.nets(ref, "ground"):
                self.powered.add(ref)
            sda, scl = self.nets(ref, "sda"), self.nets(ref, "scl")
            if ref in self.powered and not sda & scl and any(sda & io and scl & io for io in gpio.values()):
                self.signal_ready.add(ref)

    def gpio_voltage(self, board, ref):
        """Determine the controller's driven high voltage from its supply path."""
        if ref in self.direct_3v3:
            return self.input_voltages[ref]
        return 5 if art_of(board[ref]) == "nano" else 3.3

    def power_led_on(self, ref):
        """Account for boards that bypass the indicator on direct 3.3 V power."""
        return ref in self.powered and ref not in self.direct_3v3 and ref not in self.off
