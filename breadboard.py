"""Load profiles, saved circuits, and their baseline and alternative power budgets."""

import json
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from tempfile import TemporaryDirectory

from power_model import Component, Supply, compare_scenarios, positive
from wiring import BATTERIES as BATTERIES
from wiring import BOARDS as BOARDS
from wiring import Nets, Wiring

HERE = Path(__file__).resolve().parent
SCENARIOS = ("Baseline", "Alternative")


@dataclass(frozen=True)
class Profile:
    active_ma: float
    sleep_ma: float
    baseline_duty: float
    alternative_duty: float
    rail_v: float | None = None
    aliases: tuple[str, ...] = ()
    art: str = ""
    basis: str = ""
    source: str = ""

    ohms: float = 0
    forward_v: float = 0

    def schedules(self, name):
        return [
            Component(name, self.active_ma, self.sleep_ma, duty, self.rail_v)
            for duty in (self.baseline_duty, self.alternative_duty)
        ]

    def validate(self):
        if self.forward_v:
            positive("LED forward voltage", self.forward_v)
        if self.art == "resistor":
            positive("Resistance", self.ohms)
        for part in self.schedules("Load"):
            part.validate()


def load_catalog(path=HERE / "components.json"):
    with path.open(encoding="utf-8-sig") as source:
        entries = json.load(source)
    if not isinstance(entries, dict) or not entries:
        raise ValueError("The catalog must be a JSON object keyed by part name.")
    catalog = {}
    for name, fields in entries.items():
        try:
            profile = Profile(**fields)
            profile.validate()
            if not isinstance(profile.aliases, (list, tuple)) or not all(
                isinstance(a, str) for a in profile.aliases
            ):
                raise ValueError("Aliases must be a list of names.")
        except (TypeError, ValueError) as error:
            raise ValueError(f"Invalid profile for {name}: {error}") from error
        catalog[name] = profile
    return catalog


class Board(dict):
    """Parts by reference, optionally mounted on a wired breadboard."""

    wiring = None


@dataclass
class Socket:
    label: str
    profile: Profile | None
    positive: bool = True
    ground: bool = True

    @property
    def connected(self):
        return self.positive and self.ground


def place(board, label, profile):
    index = len(board) + 1
    while f"P{index}" in board:
        index += 1
    ref = f"P{index}"
    board[ref] = Socket(label, profile)
    return ref


def demo_board(catalog, names=None):
    board = Board()
    for name in names or catalog:
        place(board, name, catalog[name])
    return board


def simulate(board, supplies, target_h, strict=False):
    cases = []
    for index, (name, supply) in enumerate(zip(SCENARIOS, supplies)):
        try:
            parts = scenario_loads(board, supply, index, strict)
        except ValueError as error:
            raise ValueError(f"{name} · {error}") from error
        cases.append((name, supply, parts))
    return compare_scenarios(cases, target_h)


def scenario_loads(board, supply, index, strict):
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
        ref = missing[0]
        page = board.wiring.positions[ref][0] + 1
        extra = f" Also check {', '.join(missing[1:6])}." if len(missing) > 1 else ""
        raise ValueError(f"Board {page} · {nets.issue(board, ref)}{extra}")
    if strict and all(getattr(s.profile, "art", "") == "capacitor" for s in board.values()):
        raise ValueError("Add a DC load. A bypass capacitor alone draws no steady-state current.")
    derived = {}
    for branch in nets.branches if nets else ():
        derived.update(branch.loads(board, nets.drives[branch.source], index))
    schedule = []
    for ref, socket in board.items():
        if ref not in powered:
            continue
        if socket.profile is None:
            raise ValueError(f"Set currents for {ref}, or remove the part.")
        part = socket.profile.schedules(f"{ref} {socket.label}")[index]
        schedule.append(derived.get(ref) or wired_load(nets, ref, part))
    return schedule


def wired_load(nets, ref, part):
    if not nets:
        return part
    if ref in nets.input_voltages:
        return replace(part, rail_v=nets.input_voltages[ref])
    rail = next((nets.drives[n] for n in nets.nets(ref, "vin") if n in nets.drives), part.rail_v)
    return replace(part, rail_v=rail)


def default_supplies():
    return [Supply(), Supply()]


def save_board(path, board, supplies, target):
    """Commit the whole design together, including disconnected and unresolved parts."""
    data = {
        "sockets": {ref: asdict(socket) for ref, socket in board.items()},
        "supplies": [asdict(s) for s in supplies],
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
    data = json.loads(path.read_text(encoding="utf-8"))
    try:
        supplies = [Supply(**fields) for fields in data["supplies"]]
        if len(supplies) != 2:
            raise ValueError("Expected baseline and alternative supplies.")
        for supply in supplies:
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
            if socket.profile is not None:
                socket.profile = Profile(**socket.profile)
                socket.profile.validate()
            board[ref] = socket
        if "wiring" in data:
            board.wiring = Wiring.decode(data["wiring"], board)
        return board, supplies, target
    except (KeyError, TypeError, AttributeError) as error:
        raise ValueError("Invalid saved breadboard format.") from error
