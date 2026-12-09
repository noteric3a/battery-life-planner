"""Solderless-board geometry, jumper endpoints and DC connectivity. No screen coordinates here."""

import json
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

HARDWARE = json.loads(Path(__file__).with_name("hardware.json").read_text(encoding="utf-8"))
BOARDS, BATTERIES = HARDWARE["boards"], HARDWARE["batteries"]
COLUMNS = 30
ROWS = "ABCDEFGHIJ"
TOP_PLUS, TOP_MINUS, LOWER_PLUS, LOWER_MINUS = -2, -1, 10, 11
# Physical row pitch numbers include the two unused pitches in the center channel.
PITCH_ROW = (0, 1, 2, 3, 4, 7, 8, 9, 10, 11)
HEADER_SPAN = {"pico": 7, "nano": 6, "esp32": 10}
POWER_PINS = {"pico": ("VBUS", "VSYS"), "nano": ("5V", "VIN"), "esp32": ("5V",)}
INPUT_ONLY = {"VP / GPIO36", "VN / GPIO39", "GPIO34", "GPIO35", "A6 / ADC only", "A7 / ADC only"}
FLASH = {"D2 / GPIO9", "D3 / GPIO10", "CMD / GPIO11", "D1 / GPIO8", "D0 / GPIO7", "CLK / GPIO6"}


def art_of(socket):
    return getattr(socket.profile, "art", "")


@dataclass(frozen=True)
class Pin:
    key: str
    name: str
    column: int
    pitch: int
    role: str


def header_role(art, name):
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
    if art in BOARDS:
        return tuple(
            Pin(f"{side}{i}", name, i, offset, header_role(art, name))
            for side, offset in (("right", 0), ("left", HEADER_SPAN[art]))
            for i, name in enumerate(BOARDS[art][side])
        )
    names = {
        "led": ("A", "K"),
        "bme280": ("VDD", "GND", "SDA", "SCL"),
        "tmp117": ("VDD", "GND", "SDA", "SCL"),
    }.get(art, ("V+", "GND"))
    roles = ("vin", "ground", "sda", "scl")
    return tuple(Pin(name, name, i, 0, role) for i, (name, role) in enumerate(zip(names, roles)))


def pin_end(ref, key):
    return ("pin", ref, key)


def hole(page, column, row):
    return ("hole", page, column, row)


def rail_hole(column):
    return column % 6 != 5


def valid_hole(end):
    if len(end) != 4 or end[0] != "hole" or any(type(v) is not int for v in end[1:]):
        return False
    _, page, col, row = end
    return (
        page >= 0
        and 0 <= col < COLUMNS
        and TOP_PLUS <= row <= LOWER_MINUS
        and (0 <= row <= 9 or rail_hole(col))
    )


def locations(art, position):
    page, col, row = position
    return {p.key: hole(page, col + p.column, PITCH_ROW.index(PITCH_ROW[row] + p.pitch)) for p in pins(art)}


@cache
def dimensions(art):
    return max(p.column for p in pins(art)) + 1, HEADER_SPAN.get(art, 0)


@cache
def allowed_rows(art):
    span = dimensions(art)[1]
    return tuple(row for row, pitch in enumerate(PITCH_ROW) if pitch + span in PITCH_ROW)


def bounds(art, position):
    page, col, row = position
    left, top, right, bottom = outline(art)
    return col + left, PITCH_ROW[row] + top, col + right, PITCH_ROW[row] + bottom


@cache
def outline(art):
    """Package edges in hole pitches relative to the first contact."""
    width, span = dimensions(art)
    if art in BOARDS:
        first, last = BOARDS[art]["rows"]
        dx = (width - 1) / (last - first)
        dy = span / (BOARDS[art]["width"] - 19)
        return -first * dx, -9 * dy, (384 - first) * dx, (BOARDS[art]["width"] - 9) * dy
    tip = 1.75 if art == "led" else 1.65
    return -0.6, -tip, width - 0.4, 2.05 - tip


def overlaps(a, b):
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def strip(end):
    _, page, col, row = end
    if row == TOP_PLUS:
        return ("supply",)
    if row == TOP_MINUS:
        return ("return",)
    if row in (LOWER_PLUS, LOWER_MINUS):
        return ("bus", page, row)
    return ("strip", page, col, row // 5)


def normalized_wire(a, b):
    return tuple(sorted((a, b)))


@dataclass
class Wiring:
    positions: dict = field(default_factory=dict)  # ref -> (board page, column, row)
    wires: set = field(default_factory=set)  # unordered pairs of endpoints

    def fits(self, board, art, position, excluding=None):
        page, col, row = position
        if page < 0 or row not in allowed_rows(art) or not 0 <= col <= COLUMNS - dimensions(art)[0]:
            return False
        rect = bounds(art, position)
        return all(
            not overlaps(rect, bounds(art_of(board[ref]), other))
            for ref, other in self.positions.items()
            if ref != excluding and other[0] == page
        )

    def free_position(self, board, art, page=0, excluding=None):
        while True:
            for col in range(COLUMNS):
                for row in allowed_rows(art):
                    pos = (page, col, row)
                    if self.fits(board, art, pos, excluding):
                        return pos
            page += 1

    def forget(self, ref):
        self.positions.pop(ref, None)
        self.wires = {w for w in self.wires if not any(e[:2] == ("pin", ref) for e in w)}

    def change_pins(self, ref, old_art, new_art):
        """Retain named connections or equivalent supply/return pins when replacing a part."""
        new = pins(new_art)
        by_name = {p.name: p.key for p in reversed(new)}
        by_role = {p.role: p.key for p in reversed(new) if p.role in ("vin", "ground", "sda", "scl")}
        mapping = {p.key: by_name.get(p.name, by_role.get(p.role)) for p in pins(old_art)}

        def redirect(end):
            if end[:2] != ("pin", ref):
                return end
            key = mapping[end[2]]
            return pin_end(ref, key) if key is not None else None

        updated = [(redirect(a), redirect(b)) for a, b in self.wires]
        self.wires = {normalized_wire(a, b) for a, b in updated if a and b and a != b}

    def encoded(self):
        return {"positions": self.positions, "jumpers": sorted(self.wires)}

    @classmethod
    def decode(cls, data, board):
        layout = cls()
        if set(data["positions"]) != set(board):
            raise ValueError("Each part needs one breadboard position.")
        for ref, raw in data["positions"].items():
            pos = tuple(raw)
            if (
                len(pos) != 3
                or any(type(v) is not int for v in pos)
                or not layout.fits(board, art_of(board[ref]), pos)
            ):
                raise ValueError(f"Invalid breadboard position for {ref}.")
            layout.positions[ref] = pos
        valid = {pin_end(ref, p.key) for ref, s in board.items() for p in pins(art_of(s))}
        for raw in data["jumpers"]:
            a, b = map(tuple, raw)
            if a == b or any(e not in valid and not valid_hole(e) for e in (a, b)):
                raise ValueError("Saved jumper has an invalid endpoint.")
            layout.wires.add(normalized_wire(a, b))
        return layout

    @classmethod
    def from_parallel(cls, board):
        """Give each old load independent strips, preserving its two saved switch states."""
        layout = cls()
        page, col = 0, 1
        for ref, socket in board.items():
            art = art_of(socket)
            width, _ = dimensions(art)
            row = min(allowed_rows(art), key=lambda r: abs(r - 2))
            while col + width <= COLUMNS and not layout.fits(board, art, (page, col, row)):
                col += 1
            if col + width > COLUMNS:
                page, col = page + 1, 1
            layout.positions[ref] = (page, col, row)
            anchor = min(col + 2, COLUMNS - 2)
            anchor -= int(not rail_hole(anchor))
            for enabled, role, rail in (
                (socket.positive, "vin", TOP_PLUS),
                (socket.ground, "ground", TOP_MINUS),
            ):
                pin = next(p for p in pins(art) if p.role == role)
                if enabled:
                    layout.wires.add(normalized_wire(pin_end(ref, pin.key), hole(page, anchor, rail)))
            col += width + 3
        return layout


class Nets:
    """Join occupied strips, jumpers and common controller ground pins into nets."""

    def __init__(self, board, wiring):
        self.parents = {}
        self.terminals = {}
        for ref, position in wiring.positions.items():
            art = art_of(board[ref])
            holes = locations(art, position)
            terminals = [(p, strip(holes[p.key])) for p in pins(art)]
            self.terminals[ref] = terminals
            grounds = [net for p, net in terminals if p.role == "ground"]
            for net in grounds[1:]:
                self.join(grounds[0], net)
            for pin, net in terminals:
                self.join(pin_end(ref, pin.key), net)
        for a, b in wiring.wires:
            self.join(self.endpoint(a), self.endpoint(b))
        self.positive = self.root(("supply",))
        self.ground = self.root(("return",))
        self.terminals = {
            ref: [(p, self.root(net)) for p, net in entries] for ref, entries in self.terminals.items()
        }
        self.shorted = self.positive == self.ground
        self.powered = set()
        self.signal_ready = set()
        self.evaluate(board)

    def endpoint(self, end):
        return strip(end) if end[0] == "hole" else end

    def root(self, net):
        while net in self.parents:
            net = self.parents[net]
        return net

    def join(self, a, b):
        a, b = self.root(a), self.root(b)
        if a != b:
            self.parents[a] = b

    def nets(self, ref, role):
        return {net for pin, net in self.terminals[ref] if pin.role == role}

    def evaluate(self, board):
        sources = {self.positive}
        controllers = [r for r in self.terminals if art_of(board[r]) in BOARDS]
        # A powered board can supply another through its regulated output.
        while True:
            active = {
                r
                for r in controllers
                if self.nets(r, "vin") & sources and self.ground in self.nets(r, "ground")
            }
            outputs = {n for r in active for n in self.nets(r, "3v3")}
            self.powered.update(active)
            self.shorted |= self.ground in outputs
            if outputs <= sources:
                break
            sources.update(outputs)
        gpio = {r: self.nets(r, "gpio") - sources - {self.ground} for r in active}
        drivers = set().union(*gpio.values())
        for ref, socket in board.items():
            art = art_of(socket)
            live, returns = self.nets(ref, "vin"), self.nets(ref, "ground")
            powered = bool(live & sources and self.ground in returns)
            if art == "led":
                high = bool(live & drivers and self.ground in returns)
                low = bool(live & sources and returns & drivers)
                powered = (powered or high or low) and not live & returns
            if powered:
                self.powered.add(ref)
            sda, scl = self.nets(ref, "sda"), self.nets(ref, "scl")
            if ref in self.powered and not sda & scl and any(sda & io and scl & io for io in gpio.values()):
                self.signal_ready.add(ref)
