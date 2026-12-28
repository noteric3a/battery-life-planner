"""Load profiles, saved circuits, and battery selection for a shared power budget."""

import json
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from tempfile import TemporaryDirectory

from battery_quest.common.wiring import BATTERIES as BATTERIES
from battery_quest.common.wiring import BOARDS as BOARDS
from battery_quest.common.wiring import IC_ART, Nets, Wiring
from battery_quest.paths import DATA
from battery_quest.planner.battery_packs import compare_batteries
from battery_quest.planner.power_model import Component, Supply, positive


@dataclass(frozen=True)
class Profile:
    """Describe active and sleeping currents, duty cycle and optional supply voltage."""

    active_ma: float
    sleep_ma: float
    duty: float
    rail_v: float | None = None
    aliases: tuple[str, ...] = ()
    art: str = ""
    basis: str = ""
    source: str = ""

    ohms: float = 0
    forward_v: float = 0
    capacitance_nf: int = 0

    @classmethod
    def from_fields(cls, fields):
        """Migrate older duty cycle and capacitor fields into a current profile."""
        fields = dict(fields)
        # JSON stores both catalog aliases and the empty tuple of a custom
        # load as arrays. Keep profile equality stable across a save and reload.
        aliases = fields.get("aliases", ())
        if not isinstance(aliases, (list, tuple)) or not all(isinstance(a, str) for a in aliases):
            raise ValueError("Aliases must be a list of names.")
        fields["aliases"] = tuple(aliases)
        if fields.get("art") == "capacitor":
            fields.setdefault("capacitance_nf", 100)  # Original saves only had 100 nF.
        if "baseline_duty" in fields:
            fields.setdefault("duty", fields.pop("baseline_duty"))
            fields.pop("alternative_duty", None)
        return cls(**fields)

    def component(self, name):
        """Package the profile's current schedule as a named simulation load."""
        return Component(name, self.active_ma, self.sleep_ma, self.duty, self.rail_v)

    def validate(self):
        """Check device-specific ratings as well as the shared load settings."""
        if self.forward_v:
            positive("LED forward voltage", self.forward_v)
        if self.art == "resistor":
            positive("Resistance", self.ohms)
        if self.art == "capacitor":
            positive("Capacitance", self.capacitance_nf)
        self.component("Load").validate()


def load_catalog(path=DATA / "components.json"):
    """Read named profiles and include the offending part in validation errors."""
    with path.open(encoding="utf-8-sig") as source:
        entries = json.load(source)
    if not isinstance(entries, dict) or not entries:
        raise ValueError("The catalog must be a JSON object keyed by part name.")
    catalog = {}
    for name, fields in entries.items():
        try:
            profile = Profile.from_fields(fields)
            profile.validate()
        except (TypeError, ValueError) as error:
            raise ValueError(f"Invalid profile for {name}: {error}") from error
        catalog[name] = profile
    return catalog


class Board(dict):
    """Parts by reference, optionally mounted on a wired breadboard."""

    wiring = None


@dataclass
class Socket:
    """Pair a component profile with the availability of its two supply connections."""

    label: str
    profile: Profile | None
    positive: bool = True
    ground: bool = True
    art_hint: str = ""

    @property
    def connected(self):
        """Require both supply and return for a socket to draw power."""
        return self.positive and self.ground


def place(board, label, profile):
    """Add a socket under an unused part reference and return that reference."""
    index = len(board) + 1
    while f"P{index}" in board:
        index += 1
    ref = f"P{index}"
    board[ref] = Socket(label, profile)
    return ref


def demo_board(catalog, names=None):
    """Populate a sample project with selected parts or the whole catalog."""
    board = Board()
    for name in names or catalog:
        place(board, name, catalog[name])
    return board


def simulate(board, supply, target_h, strict=False):
    """Derive one load schedule for both the chosen and recommended batteries."""
    # Previous API versions accepted a list of two scenario supplies.
    if isinstance(supply, (list, tuple)):
        supply = supply[0]
    parts = circuit_loads(board, supply, strict)
    return compare_batteries(supply, parts, target_h)


def circuit_loads(board, supply, strict):
    """Reject electrical faults and build a schedule from powered components."""
    nets = Nets(board, board.wiring, supply.rail_v) if getattr(board, "wiring", None) is not None else None
    powered = nets.powered if nets else {r for r, s in board.items() if s.connected}
    if nets and nets.shorted:
        raise ValueError("Power is shorted to return. Remove the jumper or move the part.")
    if nets and nets.parallel_sources:
        raise ValueError("Two supply outputs share a positive rail. Separate their positive leads.")
    if nets and nets.input_errors:
        ref = next(iter(nets.input_errors))
        raise ValueError(nets.issue(board, ref))
    if strict and not board:
        raise ValueError("The board is empty. Drag a load from the component library.")
    if strict and not board.wiring.feeds:
        raise ValueError("Add a rail output in Power supplies, then connect its two leads.")
    missing = [r for r in board if r not in powered and getattr(board[r].profile, "art", "") != "capacitor"]
    if strict and missing:
        ref = nets.reversed_led_for.get(missing[0], missing[0])
        page = board.wiring.positions[ref][0] + 1
        other = [r for r in missing if r != ref and nets.reversed_led_for.get(r) != ref]
        extra = f" Also check {', '.join(other[:5])}." if other else ""
        raise ValueError(f"Board {page} · {nets.issue(board, ref)}{extra}")
    if strict and all(getattr(s.profile, "art", "") == "capacitor" for s in board.values()):
        raise ValueError("Add a DC load. A bypass capacitor alone draws no steady-state current.")
    derived = {}
    if nets:
        supply_controls = {
            nets.root(("source", key, "+")): "Battery setup" if feed.voltage is None else "Power supplies"
            for key, feed in board.wiring.feeds.items()
        }
        for branch in nets.branches:
            derived.update(branch.loads(board, nets.drives[branch.source],
                                        supply_control=supply_controls.get(branch.source)))
    schedule = []
    for ref, socket in board.items():
        if ref not in powered:
            continue
        if socket.profile is None:
            raise ValueError(f"Set currents for {ref}, or remove the part.")
        part = socket.profile.component(f"{ref} {socket.label}")
        schedule.append(derived.get(ref) or wired_load(nets, ref, part))
    return schedule


def wired_load(nets, ref, part):
    """Use the resolved supply voltage when the wiring determines it."""
    if not nets:
        return part
    if ref in nets.input_voltages:
        return replace(part, rail_v=nets.input_voltages[ref])
    rail = next((nets.drives[n] for n in nets.nets(ref, "vin") if n in nets.drives), part.rail_v)
    return replace(part, rail_v=rail)


def default_supplies():
    """Create independent supply defaults for the two legacy scenario slots."""
    return [Supply(), Supply()]


def save_board(path, board, supply, target):
    """Commit the whole design together, including disconnected and unresolved parts."""
    data = {
        "sockets": {ref: asdict(socket) for ref, socket in board.items()},
        "battery": asdict(supply[0] if isinstance(supply, (list, tuple)) else supply),
        "target_h": target,
    }
    if getattr(board, "wiring", None) is not None:
        data["wiring"] = board.wiring.encoded()
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as folder:
        draft = Path(folder) / "board.json"
        draft.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        draft.replace(path)


def read_board(path):
    """Restore a saved project and translate malformed data into a board error."""
    data = json.loads(path.read_text(encoding="utf-8"))
    try:
        if "battery" in data:
            supply = Supply(**data["battery"])
        else:
            previous = data["supplies"]
            if len(previous) != 2:
                raise ValueError("Expected two supplies in this older design.")
            supply = Supply(**previous[0])
            product = next((name for name, pack in BATTERIES.items()
                            if (pack["capacity_mah"], pack["battery_v"]) == (supply.capacity_mah, supply.battery_v)), None)
            supply = replace(supply, product=product)
        supply.validate()
        target = data["target_h"]
        positive("Target hours", target)
        board = Board()
        for ref, fields in data["sockets"].items():
            socket = Socket(**fields)
            if not ref or not isinstance(socket.label, str) or not socket.label.strip():
                raise ValueError("Each socket needs a reference and load name.")
            if not all(isinstance(pin, bool) for pin in (socket.positive, socket.ground)):
                raise ValueError("Jumper states must be true or false.")
            if not isinstance(socket.art_hint, str) or socket.art_hint and socket.art_hint not in IC_ART:
                raise ValueError("Unrecognized saved component icon.")
            if socket.profile is not None:
                socket.profile = Profile.from_fields(socket.profile)
                socket.profile.validate()
            board[ref] = socket
        if "wiring" in data:
            board.wiring = Wiring.decode(data["wiring"], board)
        return board, supply, target
    except (KeyError, TypeError, AttributeError) as error:
        raise ValueError("Invalid saved breadboard format.") from error
