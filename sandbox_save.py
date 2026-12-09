"""Store the free-build board independently of campaign progress."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory

from island_drafts import index, valid_slots
from sandbox_circuit import make_level
from wiring import WIRE_COLORS, normalized_wire, valid_hole

FIELDS = ("keys", "ids", "slots", "pages", "page", "bits", "switch_open", "ink")
COLORS = ("Auto", *WIRE_COLORS)


def backup(path):
    """Keep the original bytes before the first edit replaces an unreadable build."""
    try:
        original = path.read_bytes()
    except FileNotFoundError:
        return
    with NamedTemporaryFile(dir=path.parent, prefix="sandbox-", suffix=".bak", delete=False) as copy:
        copy.write(original)


def save(path, game):
    path = Path(path)
    data = {key: getattr(game, key) for key in FIELDS}
    data["wires"] = [(a, b, color) for (a, b), color in game.wires.items()]
    path.parent.mkdir(parents=True, exist_ok=True)
    # A failed write or replacement must leave the previous build available.
    with TemporaryDirectory(dir=path.parent) as staging:
        temp = Path(staging) / path.name
        temp.write_text(json.dumps(data), encoding="utf-8")
        temp.replace(path)


def _wires(records, pages):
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
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except RecursionError as exc:
        raise ValueError("Invalid sandbox file.") from exc
    if not isinstance(data, dict) or data.keys() != {*FIELDS, "wires"}:
        raise ValueError("Unexpected sandbox save format.")
    pages = data["pages"]
    if type(pages) is not int or not index(data["page"], pages):
        raise ValueError("Invalid sandbox board number.")
    keys, ids = data["keys"], data["ids"]
    if not all(isinstance(data[k], list) for k in ("keys", "ids", "wires")):
        raise ValueError("Invalid sandbox parts or wires.")
    level = make_level(keys, ids)
    if not valid_slots(level, data["slots"], pages) or None in data["slots"]:
        raise ValueError("Invalid sandbox part placement.")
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
    return data
