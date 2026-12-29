"""Store the free-build board independently of campaign progress."""

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory

from battery_quest.common.wiring import WIRE_COLORS, normalized_wire, valid_hole
from battery_quest.island import island_board as board
from battery_quest.island import wire_shape_store
from battery_quest.island.island_drafts import fit_saved_slots, index, saved_probes
from battery_quest.sandbox.sandbox_circuit import make_level

FIELDS = ("keys", "ids", "slots", "pages", "page", "bits", "switch_open", "ink")
COLORS = ("Auto", *WIRE_COLORS)
RECENT_LIMIT = 6


def backup(path):
    """Keep the original bytes before the first edit replaces an unreadable build."""
    try:
        original = path.read_bytes()
    except FileNotFoundError:
        return
    with NamedTemporaryFile(dir=path.parent, prefix="sandbox-", suffix=".bak", delete=False) as copy:
        copy.write(original)


def save(path, game):
    """Persist only the editable portion of the current sandbox build."""
    _write(Path(path), _encode(vars(game)))


def _encode(state):
    """Convert the wire map into JSON records alongside the saved build fields."""
    data = {key: state[key] for key in FIELDS}
    data["wires"] = [(a, b, color) for (a, b), color in state["wires"].items()]
    if shapes := wire_shape_store.prune(state.get("wire_shapes", {}), state["wires"], state["pages"]):
        data["wire_shapes"] = wire_shape_store.encode(shapes)
    return data


def _write(path, data):
    """Stage JSON beside the save and replace it only after a successful write."""
    path.parent.mkdir(parents=True, exist_ok=True)
    # A failed write or replacement must leave the previous build available.
    with TemporaryDirectory(dir=path.parent) as staging:
        temp = Path(staging) / path.name
        temp.write_text(json.dumps(data), encoding="utf-8")
        temp.replace(path)


def _wires(records, pages):
    """Validate endpoints and colors, rejecting duplicate or zero-length jumpers."""
    wires = {}
    for record in records:
        if not isinstance(record, list) or len(record) != 3:
            raise ValueError("Invalid sandbox jumper.")
        a, b, color = record
        if any(not isinstance(h, list) or not valid_hole(h) or h[1] >= pages for h in (a, b)):
            raise ValueError("Sandbox jumper is outside the board.")
        wire = normalized_wire(tuple(a), tuple(b))
        if a == b or wire in wires or color not in COLORS:
            raise ValueError("Invalid or duplicate sandbox jumper.")
        wires[wire] = color
    return wires


def load(path):
    """Return a complete editable build, or None on the first visit."""
    data = _read(path)
    return None if data is None else _decode(data)


def _read(path):
    """Parse saved JSON, reserving None for a file that does not exist."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except RecursionError as exc:
        raise ValueError("Invalid sandbox file.") from exc
    if data is None:
        raise ValueError("Invalid sandbox file.")
    return data


def _decode(data):
    """Validate the full build and reconstruct the editor's native data structures."""
    if not isinstance(data, dict) or data.keys() - {"wire_shapes"} != {*FIELDS, "wires"}:
        raise ValueError("Unexpected sandbox save format.")
    pages = data["pages"]
    if type(pages) is not int or not index(data["page"], pages):
        raise ValueError("Invalid sandbox board number.")
    keys, ids = data["keys"], data["ids"]
    if not all(isinstance(data[k], list) for k in ("keys", "ids", "wires")):
        raise ValueError("Invalid sandbox parts or wires.")
    level = make_level(keys, ids)
    slots, fitted_pages = fit_saved_slots(level, data["slots"], pages)
    if None in slots:
        raise ValueError("Invalid sandbox part placement.")
    data["slots"], data["pages"] = slots, fitted_pages
    bits = data["bits"]
    if (
        not isinstance(bits, dict)
        or bits.keys() != set(level.inputs.split())
        or any(not index(value, 2) for value in bits.values())
    ):
        raise ValueError("Invalid sandbox button settings.")
    if type(data["switch_open"]) is not bool or (data["switch_open"] and "switch" not in keys):
        raise ValueError("Invalid sandbox switch state.")
    if data["ink"] not in COLORS:
        raise ValueError("Unknown sandbox wire color.")
    data["wires"] = _wires(data["wires"], pages)
    if shapes := wire_shape_store.decode(data.pop("wire_shapes", None), data["wires"], pages, board.BOARD):
        data["wire_shapes"] = shapes
    return data


@dataclass
class SavedBuild:
    """Store the information needed to restore a sandbox design."""

    when: datetime
    label: str
    state: dict
    probes: tuple = ()
    parked: bool = False


def recent(path):
    """Read independent recovery copies without changing the active autosave."""
    rows = _read(path)
    if rows is None:
        return []
    if not isinstance(rows, list) or len(rows) > RECENT_LIMIT:
        raise ValueError("Invalid recent builds.")
    builds = []
    for row in rows:
        if not isinstance(row, list) or len(row) != 3:
            raise ValueError("Invalid recent build.")
        stamp, label, data = row
        if not isinstance(stamp, str) or not isinstance(label, str) or not label.isprintable():
            raise ValueError("Invalid build details.")
        contacts = data.pop("meter_tips", None) if isinstance(data, dict) else None
        parked = data.pop("meter_parked", False) if isinstance(data, dict) else False
        state = _decode(data)
        probes = saved_probes(contacts, state["pages"])
        builds.append(SavedBuild(datetime.fromisoformat(stamp), label, state, probes, len(probes) == 2 and parked is True))
    return builds


def same_build(a, b):
    """Moving between boards and selecting an ink color do not change the circuit."""
    return (a.get("wire_shapes", {}) == b.get("wire_shapes", {})
            and all(a[k] == b[k] for k in a if k not in ("page", "ink", "wire_shapes")))


def remember(path, state, label, opening=None, *, probes=(), parked=False):
    """Commit the previous circuit before allowing a replacement to autosave."""
    try:
        builds = recent(path)
    except ValueError:
        backup(path)
        builds = []
    if opening is not None and not probes:
        # Opening an example after a relaunch should not drop a saved measurement.
        previous = next((item for item in builds if same_build(item.state, state)), None)
        if previous is not None:
            probes, parked = previous.probes, previous.parked
    builds = [item for item in builds if not same_build(item.state, state)]
    if opening:
        # Reopening the oldest item must not evict it before the next autosave succeeds.
        builds.sort(key=lambda item: not same_build(item.state, opening))
    builds.insert(0, SavedBuild(datetime.now(), label, state, tuple(probes), parked))
    rows = []
    for item in builds[:RECENT_LIMIT]:
        data = _encode(item.state)
        if item.probes:
            data["meter_tips"] = item.probes
        if item.parked:
            data["meter_parked"] = True
        rows.append((item.when.isoformat(timespec="seconds"), item.label, data))
    _write(path, rows)
