"""Save Signal Island builds independently of stars and unlocks."""

import json
from dataclasses import replace

from battery_quest.common.wiring import WIRE_COLORS, normalized_wire, strip, valid_hole
from battery_quest.island import island_board as board
from battery_quest.island.island_circuit import MCU_PROGRAMS, bay, module_holes, pin_holes, placement
from battery_quest.island.island_labs import ALL_LEVELS, FIRST_LAB, REPAIRS
from battery_quest.island.island_levels import with_gates
from battery_quest.island.island_meter import PROBES
from battery_quest.island.island_nano import nano_slot
from battery_quest.island.island_progress import save_attempt, write_progress
from battery_quest.island.island_route import is_lab
from battery_quest.island.island_trials import TRIALS


def index(value, size):
    """Accept only integer indices within bounds, rejecting booleans in save data."""
    return type(value) is int and 0 <= value < size


def valid_slots(level, slots, pages):
    """Check that a saved layout fits the lesson's parts and allowed board space."""
    if not isinstance(slots, list) or len(slots) != len(level.modules):
        return False
    for i, (part, slot) in enumerate(zip(level.modules, slots)):
        if slot is None:
            continue
        if not board.in_bounds(part, slot, pages):
            return False
        if board.obstruction(part, slot, level.modules, slots[:i]) is not None:
            return False
    return True


def restore_slots(slots):
    """Recover immutable coordinates from JSON while keeping legacy preset IDs intact."""
    restored = []
    for slot in slots:
        if isinstance(slot, (list, tuple)):
            slot = tuple(slot) if nano_slot(slot) else placement(*slot)
        restored.append(slot)
    return restored


def fit_saved_slots(level, slots, pages):
    """Fit added supply pads into legacy layouts, preserving all jumpers."""
    if valid_slots(level, slots, pages):
        return restore_slots(slots), pages
    parts = [replace(m, power="", ground="") if m.power else m for m in level.modules]
    if not valid_slots(replace(level, modules=parts), slots, pages):
        raise ValueError("Invalid part placement.")
    slots = restore_slots(slots)
    for i, (part, slot) in enumerate(zip(level.modules, slots, strict=True)):
        if not part.power or slot is None:
            continue
        if board.obstruction(part, slot, parts, slots, ignore=i) is not None:
            page, column, row = bay(slot)[:3]

            def distance(candidate):
                """Prefer a hole on the original strips to preserve the signal wiring."""
                _, col, letter = bay(candidate)[:3]
                same_strips = col == column and (letter < 5) == (row < 5)
                return not same_strips, abs(col - column) + abs(letter - row)

            # Old bodies and pins still reserve space until each part is checked.
            for candidate in sorted(board.positions(part, page), key=distance):
                if board.obstruction(part, candidate, parts, slots, ignore=i) is None:
                    slots[i] = candidate
                    break
            else:
                slots[i] = next(board.positions(part, pages))
                pages += 1
        parts[i] = part
    return slots, pages


def save_slots(slots):
    """Use the same form before and after JSON so a restored board compares equal."""
    return [list(slot) if isinstance(slot, tuple) else slot for slot in slots]


def valid_progress(i, data):
    """Bound the saved trial and meter steps by the exercises for this level."""
    limit = len(PROBES.get(i, (None,)))
    return index(data["stage"], len(TRIALS.get(i, ())) + 1) and all(
        index(data[k], limit) for k in ("probe_index", "measured")
    )


def migrate(i, data):
    """Retain old jumper locations when a redesigned stop adds or retires a part."""
    if not isinstance(data, dict) or data.get("gates"):
        return data
    old_sizes = {27: 4, 28: 4, 29: 4, 30: 4, 31: 5, 34: 5, 38: 5}
    slots = data.get("slots")
    if i not in old_sizes or not isinstance(slots, list) or len(slots) != old_sizes[i]:
        return data
    level = ALL_LEVELS[i]
    if i == 38:
        slots = slots[:2] + slots[3:]
    elif len(slots) == len(level.modules):
        return data
    bits = data.get("bits")
    if not isinstance(bits, dict):
        return data
    revised = {
        **data,
        "slots": slots + [None] * (len(level.modules) - len(slots)),
        "bits": {pin: bits.get(pin, 0) for pin in level.inputs.split()},
        "stage": 0,
    }
    revised.pop("last_check", None)
    return revised


def add_spare_slot(i, data):
    """Append Flag Match's optional resistor slot to an existing saved layout."""
    if i == 34 and isinstance(data, dict):
        slots, gates = data.get("slots"), data.get("gates", [])
        spare = len(ALL_LEVELS[i].modules) - 1
        if isinstance(slots, list) and isinstance(gates, list) and len(slots) == spare + len(gates):
            return {**data, "slots": slots[:spare] + [None] + slots[spare:]}
    return data


def upgrade_nano(level, data):
    """Move the old miniature controller's connections to the Nano header."""
    try:
        slots = restore_slots(data["slots"])
        if len(slots) != len(level.modules) or type(data["pages"]) is not int:
            return data
        controller = next(
            (i for i, m in enumerate(level.modules) if m.is_controller and slots[i] is not None), None
        )
        if controller is None or nano_slot(slots[controller]):
            return data
        part = level.modules[controller]
        old = module_holes(part, slots[controller])
        page, column, _ = bay(slots[controller])
        pages = data["pages"]
        wires = [(tuple(a), tuple(b), color) for a, b, color in data["wires"]]
        if not 0 <= page < pages or any(not valid_hole(h) for h in old):
            return data
        if any(not valid_hole(h) or h[1] >= pages for a, b, _ in wires for h in (a, b)):
            return data

        old_strips = set(map(strip, old))
        other = {strip(h) for pin, h in pin_holes(level, slots).items() if pin not in part.pins}
        shared = other & old_strips
        moving = old_strips - shared
        occupied = {h for a, b, _ in wires for h in (a, b) if strip(h) not in moving}
        occupied.update(h for h in old if strip(h) in shared)
        used = other | set(map(strip, occupied))
        visible = [board.point(h) for h in occupied if h[1] == page]
        for candidate in sorted(board.positions(part, page), key=lambda slot: abs(slot[1] - column)):
            if used.intersection(map(strip, module_holes(part, candidate))):
                continue
            if board.obstruction(part, candidate, level.modules, slots, ignore=controller) is not None:
                continue
            body = board.block(candidate)
            if all(not body.collidepoint(point) for point in visible):
                break
        else:
            candidate = next(board.positions(part, pages))
            pages += 1

        new = module_holes(part, candidate)
        moved = {strip(a): b for a, b in zip(old, new, strict=True) if strip(a) in moving}
        rerouted = {}
        for a, b, color in wires:
            a, b = moved.get(strip(a), a), moved.get(strip(b), b)
            if a != b:
                rerouted.setdefault(normalized_wire(a, b), color)
        for a, b in zip(old, new, strict=True):
            if strip(a) in shared:
                rerouted.setdefault(normalized_wire(a, b), "Auto")
        slots[controller] = candidate
        return {
            **data, "slots": [list(slot) if isinstance(slot, tuple) else slot for slot in slots],
            "pages": pages, "wires": [[list(a), list(b), color] for (a, b), color in rerouted.items()],
        }
    except (AttributeError, KeyError, TypeError, ValueError):
        return data


def valid(i, data):
    """Reject malformed drafts before rebuilding a playable circuit from them."""
    level = ALL_LEVELS[i]
    try:
        gates = data.get("gates", [])
        if not isinstance(gates, list):
            return False
        level = with_gates(level, gates)
        program = data.get("program", "Copy")
        if program not in MCU_PROGRAMS or (program != "Copy" and not level.programmable):
            return False
        pages = data["pages"]
        if type(pages) is not int or not index(data["page"], pages):
            return False
        if not isinstance(data["wires"], list):
            return False
        fit_saved_slots(level, data["slots"], pages)
        for a, b, color in data["wires"]:
            if a == b or color not in ("Auto", *WIRE_COLORS):
                return False
            if any(not isinstance(h, list) or not valid_hole(h) or h[1] >= pages for h in (a, b)):
                return False
        return (
            type(data["switch_open"]) is bool
            and (not data["switch_open"] or i == 3)
            and type(data["repair"]) is bool
            and (not data["repair"] or is_lab(i))
            and index(data["hints"], 3)
            and index(data["shown_hint"], data["hints"] + 1)
            and valid_progress(i, data)
            and isinstance(data["bits"], dict)
            and set(data["bits"]) == set(level.inputs.split())
            and all(index(v, 2) for v in data["bits"].values())
        )
    except (AttributeError, KeyError, ValueError, TypeError):
        return False


def capture(g):
    """Snapshot the current build, measurement progress and tutorial practice state."""
    # The dock explicitly asks the player to undo and redo the last edit.
    # Retain that one exercise even though ordinary undo history is temporary.
    practice = None
    if g.dock and (edit := g.dock.practice_edit()):
        redo, (_, slots, pages, page, _) = edit
        practice = {"redo": redo, "slots": save_slots(slots), "pages": pages, "page": page}
    if not (
        practice or g.wires or g.hints or g.pages > 1 or g.repair
        or g.program != "Copy" or any(s is not None for s in g.slots)
    ):
        return None
    data = {
        "pages": g.pages,
        "page": g.page,
        "slots": save_slots(g.slots),
        "wires": [[list(a), list(b), color] for (a, b), color in g.wires.items()],
        "repair": bool(g.repair),
        "switch_open": g.switch_open,
        "bits": g.bits.copy(),
        "hints": g.hints,
        "shown_hint": g.shown_hint,
        "hint_page": g.hint_page,
        "stage": g.stage,
        "probe_index": g.probe_index,
        "measured": g.measured,
        "traced": bool(g.dock and g.dock.traced),
        "practiced": bool(g.dock and g.dock.practiced),
        "practice": practice,
    }
    if g.extra_gates:
        data["gates"] = list(g.extra_gates)
    if g.level.programmable:
        data["program"] = g.program
    if g.experiment is not None and (g.stage or g.measured):
        data["last_check"] = {
            "groups": sorted(sorted(group) for group in g.experiment),
            "stage": g.stage,
            "measured": g.measured,
            "probe_index": g.probe_index,
        }
    return data


def restore_check(g, check):
    """Only the same valid groups of connected pins can reclaim observations after a repair."""
    if not isinstance(check, dict):
        return
    try:
        groups = check["groups"]
        if not valid_progress(g.number, check) or not isinstance(groups, list):
            return
        if not all(isinstance(group, list) and group for group in groups):
            return
        pins = [pin for group in groups for pin in group]
        if len(pins) != len(g.level.pins) or set(pins) != set(g.level.pins):
            return
        key = frozenset(frozenset(group) for group in groups)
        g.experiments[key] = check["stage"], check["measured"], check["probe_index"]
    except (KeyError, TypeError):
        # A damaged optional checkpoint must not discard the actual board.
        return


def restore_practice(g, data):
    """Preserve one wire-free action. Ignore damaged history without losing the build."""
    g.dock.traced = data.get("traced") is True
    g.dock.practiced = data.get("practiced", g.dock.traced) is True
    practice = data.get("practice")
    if g.wires or g.dock.practiced or not practice:
        return
    if isinstance(practice, list):  # Original saves stored only the part positions.
        redo, slots, pages, page = g.installing, practice, g.pages, g.page
    elif isinstance(practice, dict):
        redo, slots = practice.get("redo"), practice.get("slots")
        pages, page = practice.get("pages"), practice.get("page")
    else:
        return
    if type(redo) is not bool or type(pages) is not int or not index(page, pages):
        return
    if not valid_slots(g.level, slots, pages) or (None in slots if redo else g.installing):
        return
    history = g.future if redo else g.past
    history.append(({}, restore_slots(slots), pages, page, None))


class Drafts:
    """Save editable and finished circuits by permanent map identifier."""

    @property
    def entries(self):
        """Expose the saved drafts indexed by campaign stop."""
        return self.boards

    def flush(self):
        """Write the most recent board per stop and flag any write failure."""
        self.error = not write_progress(self.path, {**self.completed, **self.boards})

    def __init__(self, path):
        """Match stored level IDs to the current campaign and discard invalid drafts."""
        self.path = path
        self.error = False
        self.boards = {}
        self.completed = {}
        try:
            saved = json.loads(path.read_text())
        except (OSError, ValueError):
            return
        if isinstance(saved, dict):
            ids = {str(i): i for i in range(len(ALL_LEVELS))}
            for key, data in saved.items():
                if key not in ids:
                    continue
                data = add_spare_slot(ids[key], migrate(ids[key], data))
                data = upgrade_nano(ALL_LEVELS[ids[key]], data)
                if valid(ids[key], data):
                    builds = self.completed if data.get("completed") is True else self.boards
                    builds[ids[key]] = data

    def save(self, game):
        """Autosave edits, preserving earlier checks through temporary wiring changes."""
        if game.won:
            return
        i = game.number
        data = capture(game)
        previous = self.boards.get(i) or self.completed.get(i)
        if data and previous and "last_check" in previous:
            data.setdefault("last_check", previous["last_check"])
        save_attempt(self, i, data)

    def restore(self, g):
        """Restore the player's latest circuit, including a finished build on replay."""
        data = self.boards.get(g.number) or self.completed.get(g.number)
        if not data:
            return False
        g.extra_gates = tuple(data.get("gates", ()))
        g.level = with_gates(ALL_LEVELS[g.number], g.extra_gates)
        g.program = data.get("program", "Copy")
        original = restore_slots(data["slots"])
        g.slots, g.pages = fit_saved_slots(g.level, data["slots"], data["pages"])
        g.page = data["page"]
        g.wires = {normalized_wire(tuple(a), tuple(b)): color for a, b, color in data["wires"]}
        if data["repair"]:
            g.repair = REPAIRS[g.number - FIRST_LAB]
        g.bits.update(data["bits"])
        g.switch_open = data["switch_open"]
        g.hints, g.shown_hint = data["hints"], data["shown_hint"]
        page = data.get("hint_page")
        g.hint_page = page if index(page, len(g.hint_pages)) else 0
        g.stage = data["stage"]
        g.probe_index, g.measured = data["probe_index"], data["measured"]
        if g.dock:
            restore_practice(g, data)
        restore_check(g, data.get("last_check"))
        g.update(edited=False)
        if g.slots != original:
            g.message = "Build restored. A part moved to make space for its new supply pins."
        else:
            g.message = "Build restored." if g.dock else "Build restored. Undo starts here."
        return True
