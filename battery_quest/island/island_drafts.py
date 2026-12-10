"""Autosave unfinished Signal Island builds independently of stars and unlocks."""

import json

from battery_quest.common.wiring import WIRE_COLORS, normalized_wire, strip, valid_hole
from battery_quest.island import island_board as board
from battery_quest.island.island_circuit import bay, module_holes, pin_holes, placement
from battery_quest.island.island_labs import ALL_LEVELS, FIRST_LAB, REPAIRS
from battery_quest.island.island_meter import PROBES
from battery_quest.island.island_nano import nano_slot
from battery_quest.island.island_progress import write_progress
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


def valid_progress(i, data):
    """Bound the saved trial and meter steps by the exercises for this level."""
    limit = len(PROBES.get(i, (None,)))
    return index(data["stage"], len(TRIALS.get(i, ())) + 1) and all(
        index(data[k], limit) for k in ("probe_index", "measured")
    )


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
        pages = data["pages"]
        if type(pages) is not int or not index(data["page"], pages):
            return False
        if not valid_slots(level, data["slots"], pages) or not isinstance(data["wires"], list):
            return False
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
    except (KeyError, ValueError, TypeError):
        return False


def capture(g):
    """Snapshot the current build, measurement progress and tutorial practice state."""
    # The dock explicitly asks the player to undo and redo the last edit.
    # Retain that one exercise even though ordinary undo history is temporary.
    practice = None
    if g.dock and (edit := g.dock.practice_edit()):
        redo, (_, slots, pages, page, _) = edit
        practice = {"redo": redo, "slots": slots.copy(), "pages": pages, "page": page}
    if not (
        practice or g.wires or g.hints or g.pages > 1 or g.repair or any(s is not None for s in g.slots)
    ):
        return None
    return {
        "pages": g.pages,
        "page": g.page,
        "slots": g.slots.copy(),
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
    """Save unfinished circuit challenges by permanent map identifier."""

    @property
    def entries(self):
        """Expose the saved drafts indexed by campaign stop."""
        return self.boards

    def flush(self):
        """Write the draft collection and flag any failure for the game to report."""
        self.error = not write_progress(self.path, self.boards)

    def __init__(self, path):
        """Match stored level IDs to the current campaign and discard invalid drafts."""
        self.path = path
        self.error = False
        self.boards = {}
        try:
            saved = json.loads(path.read_text())
        except (OSError, ValueError):
            return
        if isinstance(saved, dict):
            ids = {str(i): i for i in range(len(ALL_LEVELS))}
            for key, data in saved.items():
                if key not in ids:
                    continue
                i = ids[key]
                data = upgrade_nano(ALL_LEVELS[i], add_spare_slot(i, data))
                if valid(i, data):
                    self.boards[i] = data

    def save(self, game):
        """Persist unfinished work or clear the draft for a completed level."""
        i = game.number
        data = None if game.won else capture(game)
        previous = self.boards.get(i)
        if data:
            # Keep one tested circuit while a wiring edit temporarily breaks it.
            # Current switch settings, memory bits and hint costs belong to the live board.
            if game.experiment is not None and (game.stage or game.measured):
                data["last_check"] = {
                    "groups": sorted(sorted(group) for group in game.experiment),
                    "stage": game.stage,
                    "measured": game.measured,
                    "probe_index": game.probe_index,
                }
            elif previous and "last_check" in previous:
                data["last_check"] = previous["last_check"]
        if previous == data and not self.error:
            return
        self.boards.pop(i, None)
        if data:
            self.boards[i] = data
        self.flush()

    def restore(self, g):
        """Rebuild the saved level and its active tools, returning whether a draft existed."""
        data = self.boards.get(g.number)
        if not data:
            return False
        g.pages, g.page = data["pages"], data["page"]
        g.slots = restore_slots(data["slots"])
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
        g.message = "Build restored." if g.dock else "Build restored. Undo starts here."
        return True
