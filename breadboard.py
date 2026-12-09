"""A socket has two rail jumpers and an editable load profile."""

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from power_model import Component, Supply, compare_scenarios, positive

HERE = Path(__file__).resolve().parent
HARDWARE = json.loads((HERE / "hardware.json").read_text(encoding="utf-8"))
BATTERIES = HARDWARE["batteries"]
BOARDS = HARDWARE["boards"]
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

    def schedules(self, name):
        return [Component(name, self.active_ma, self.sleep_ma, duty, self.rail_v)
                for duty in (self.baseline_duty, self.alternative_duty)]

    def validate(self):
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
            for part in profile.schedules(name):
                part.validate()
            if not isinstance(profile.aliases, (list, tuple)) or not all(isinstance(a, str) for a in profile.aliases):
                raise ValueError("Aliases must be a list of names.")
        except (TypeError, ValueError) as error:
            raise ValueError(f"Invalid profile for {name}: {error}") from error
        catalog[name] = profile
    return catalog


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
    board = {}
    for name in names or catalog:
        place(board, name, catalog[name])
    return board


def simulate(board, supplies, target_h):
    schedules = [[], []]
    for ref, socket in board.items():
        if not socket.connected:
            continue
        if socket.profile is None:
            raise ValueError(f"Set currents for {ref}, or unplug it to omit it.")
        parts = socket.profile.schedules(f"{ref} {socket.label}")
        for schedule, part in zip(schedules, parts):
            schedule.append(part)
    return compare_scenarios(zip(SCENARIOS, supplies, schedules), target_h)


def default_supplies():
    return [Supply(), Supply()]


def save_board(path, board, supplies, target):
    """Commit the whole design together, including disconnected and unresolved parts."""
    data = {"sockets": {ref: asdict(socket) for ref, socket in board.items()},
            "supplies": [asdict(s) for s in supplies], "target_h": target}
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
        board = {}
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
        return board, supplies, target
    except (KeyError, TypeError, AttributeError) as error:
        raise ValueError("Invalid saved breadboard format.") from error
