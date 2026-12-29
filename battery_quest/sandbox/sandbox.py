"""Free building on the island. No objectives, completion state or campaign save access."""

from functools import partial

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, MINT, RED, TILE, WHITE
from battery_quest.common.wiring import TOP_MINUS, TOP_PLUS, hole, normalized_wire, strip
from battery_quest.island import island_board as board
from battery_quest.island import short_result, wire_reshape, wire_shape_store
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, point_out, shark, wrap
from battery_quest.island.island_circuit import pin_holes
from battery_quest.island.island_controls import draw_controls
from battery_quest.island.island_editor import INPUT_KEYS, BoardEditor, InputNotice
from battery_quest.island import replay_controls, replay_gates
from battery_quest.island.island_flow import trace
from battery_quest.island.island_parts import icon, pixel_part
from battery_quest.island.island_scenery import PIER, seascape
from battery_quest.island.trace_key import draw_legend, draw_replay_key
from battery_quest.sandbox import sandbox_guide, sandbox_save, supply_guide
from battery_quest.sandbox.sandbox_builds import PER_PAGE, draw_builds, preview, recent_key
from battery_quest.sandbox.sandbox_circuit import CATALOG, LED_ESTIMATE, SandboxCircuit, make_level, next_id
from battery_quest.sandbox.sandbox_library import (
    RUN, TRUTH, TRUTH_COLS, TRUTH_ROWS, button_rect, card_key, draw_library, draw_truth_table, library_choice,
)
from battery_quest.sandbox.sandbox_meter import draw_meter, draw_retest
from battery_quest.sandbox.sandbox_sheets import Datasheet, draw_sheet, practice_key

TRY_NOT = pg.Rect(505, 90, 174, 41)
TRY_NOT_LABEL = "Try NOT + probes [N]"
RESET_CLEAR = pg.Rect(430, 424, 420, 48)
RESET_CANCEL = pg.Rect(514, 500, 252, 44)
CHOOSERS = ("examples", "recent", "truth", "reset")
CONFIRM_KEYS = (pg.K_RETURN, pg.K_KP_ENTER)

# Editable examples use the same contacts and parts as a hand-built board.
EXAMPLES = {
    "Lamp and switch": (
        ["switch", "r330", "red"],
        [1, 2, 4],
        (("+", "S1"), ("S2", "R1"), ("T1", "A1"), ("K1", "-")),
        "Click the switch on the board to turn the LED off. Click it again, then run the circuit.",
    ),
    "Two-button AND": (
        ["button", "button", "and", "r330", "green"],
        [0, 6, 1, 3, 4],
        (("+", "A+"), ("+", "B+"), ("A", "X1"), ("B", "Y1"), ("O1", "R1"), ("T1", "A1"), ("K1", "-")),
        "Use the A and B buttons to see when the AND gate lights the LED.",
    ),
    "Voltage divider": (
        ["r330", "r330"],
        [2, 4],
        (("+", "R1"), ("T1", "R2"), ("T2", "-")),
        "Choose Probe V. Click T1, then the top − rail. Two equal resistors split 5 V in half.",
    ),
    "Balanced bridge": (
        ["r330"] * 5,
        [0, 5, 6, 11, 2],
        (
            ("+", "R1"),
            ("R1", "R3"),
            ("T1", "R2"),
            ("T3", "R4"),
            ("T2", "-"),
            ("T2", "T4"),
            ("T1", "R5"),
            ("R4", "T5"),
        ),
        "Probe R5 to T5 for 0 V. Swap R1 for 220 Ω, then run again to see current cross the bridge.",
    ),
    "Half adder": (
        ["button", "button", "and", "xor", "r330", "r330", "green", "red"],
        [0, 6, 1, 7, 3, 9, 4, 10],
        (
            ("+", "A+"),
            ("+", "B+"),
            ("A", "X1"),
            ("B", "Y2"),
            ("X1", "X2"),
            ("Y1", "Y2"),
            ("O1", "R1"),
            ("O2", "R2"),
            ("T1", "A1"),
            ("T2", "A2"),
            ("K1", "-"),
            ("K2", "K1"),
        ),
        "Count the buttons that are on. One lights red. Two light up green. Try the truth table.",
    ),
    "NOT with enable": (
        ["button", "button", "not", "r330", "green"],
        [0, 6, 1, 3, 4],
        (("+", "A+"), ("+", "B+"), ("A", "X1"), ("B", "O1-"), ("O1", "R1"), ("T1", "A1"), ("K1", "-")),
        "Press 1 to flip OUT. Press 2 to disable NOT and see the output float.",
    ),
}

EXAMPLE_HEIGHT = 200 + 73 * len(EXAMPLES)


def example_row(top, index):
    return pg.Rect(652, top + 162 + 68 * index, 300, 46)


def new_build(example, ink):
    """Create a blank or prewired example board with the selected wire color."""
    state = {
        "keys": [],
        "slots": [],
        "ids": [],
        "wires": {},
        "pages": 1,
        "page": 0,
        "bits": {},
        "switch_open": False,
        "ink": ink,
    }
    if not example:
        return state
    keys, slots, pairs, _ = EXAMPLES[example]
    ids = state["ids"]
    for i, key in enumerate(keys):
        ids.append(next_id(keys[:i], ids, key))
    level = make_level(keys, ids)
    pins = pin_holes(level, slots)
    # An example can wire EN to a button rather than holding it at ground.
    connected = {pin for pair in pairs for pin in pair}
    pairs = (*pairs, *((rail, pin) for m in level.modules if m.op for pin, rail in m.supply if pin not in connected))
    # Keep supply jumpers local so they don't cross the other wires.
    pins["+"] = hole(0, 6, TOP_PLUS)
    pins["-"] = hole(0, 24, TOP_MINUS)
    state.update(
        keys=keys.copy(),
        slots=slots.copy(),
        bits=dict.fromkeys(level.inputs.split(), 0),
        wires={normalized_wire(pins[a], pins[b]): "Auto" for a, b in pairs},
    )
    return state


class Sandbox(BoardEditor):
    """Provide a free-form editor independent of campaign goals and scoring."""

    input_y = button_rect(0).y
    input_rect = staticmethod(button_rect)
    meter_button = pg.Rect(446, 16, 99, 40)
    retest_button = pg.Rect(684, 89, 220, 42)

    def __init__(self, canvas, path, leave):
        """Restore the autosave or start blank while protecting an unreadable save."""
        super().__init__()
        self.c, self.path, self.leave = canvas, path, leave
        self.back_label = "< Map"
        self.mode = "play"
        self.time = 0
        self.recent_path = path.with_name("sandbox-recent.json")
        self.example_index = 0
        self.reset_clear_focused = False
        self.panel_error = ""
        self.chooser_drawn = False
        self.past, self.future = [], []
        self.last_pair = ()
        self.reset_tools()
        self.save_error = ""
        self.needs_backup = False
        # Preserve an unreadable original instead of overwriting it with an empty board.
        try:
            saved = sandbox_save.load(path)
        except (ValueError, OSError):
            self.save_error = (
                "Couldn't load this build. Your first edit will back up the old file and start a new save."
            )
            self.needs_backup = True
            saved = None
        self.restore(saved or new_build(None, "Auto"))
        self.saved = self.snapshot()

    @property
    def empty(self):
        """Check for a single board with no parts or jumpers."""
        return not self.keys and not self.wires and self.pages == 1

    @property
    def unsaved_edits(self):
        """Distinguish failed edits from an untouched fallback after a load error."""
        # Simply opening an unreadable file must never replace it with the blank fallback.
        return bool(self.save_error) and (not self.needs_backup or self.saved != self.snapshot())

    def snapshot(self):
        """Copy the build and input state without transient tools or animations."""
        state = {
            "keys": self.keys.copy(),
            "slots": self.slots.copy(),
            "ids": self.ids.copy(),
            "pages": self.pages,
            "page": self.page,
            "wires": self.wires.copy(),
            "bits": self.bits.copy(),
            "switch_open": self.switch_open,
            "ink": self.ink,
        }
        if self.wire_shapes:
            state["wire_shapes"] = self.wire_shapes.copy()
        return state

    def restore(self, state):
        """Install a build snapshot and recompute its circuit."""
        self.keys, self.ids, self.slots = state["keys"], state["ids"], state["slots"]
        self.wires, self.bits = state["wires"], state["bits"]
        self.wire_shapes = state.get("wire_shapes", {}).copy()
        self.pages, self.page, self.ink = state["pages"], state["page"], state["ink"]
        self.switch_open = state["switch_open"]
        self.update()

    def autosave(self, *, force=False):
        """Save changed builds, with playback writes reserved for an explicit quit save."""
        if self.mode == "flow" and not force:
            return False
        state = self.snapshot()
        if self.saved == state and (self.needs_backup or not self.save_error):
            return True
        try:
            if self.needs_backup:
                sandbox_save.backup(self.path)
                self.needs_backup = False
            sandbox_save.save(self.path, self)
            self.saved = state
            self.save_error = ""
        except OSError:
            self.save_error = "Your changes aren't saved. Retry before closing the game."
            return False
        return True

    def save_wire_shapes(self):
        """Autosave a visible wire edit without rerunning the circuit."""
        return self.autosave()

    @property
    def probe_contacts(self):
        """Copy only placed tips. A pending move has not changed the contacts."""
        return tuple(self.tips or self.parked_probes or ())

    @property
    def saved_meter(self):
        """Capture active contacts or the pair available from Wiring's Readings panel."""
        if self.tips is not None or self.parked_probes is not None:
            return self.probe_contacts, False
        return self.last_pair, bool(self.last_pair)

    def record(self, *, replacement=False):
        """Save the pre-edit state for undo and invalidate the redo stack."""
        self.past.append((self.snapshot(), self.saved_meter if replacement else None))
        self.future.clear()

    def history(self, redo=False):
        """Restore an edit and fit any different board shown by the history."""
        src, dst = (self.future, self.past) if redo else (self.past, self.future)
        if not src:
            self.message = "Nothing to redo." if redo else "Nothing to undo."
            return
        previous_page = self.page
        state, saved_meter = src.pop()
        replacement = saved_meter is not None
        current = self.snapshot()
        dst.append((current, self.saved_meter if replacement else None))
        shapes = state.get("wire_shapes", {})
        if (not replacement and shapes != self.wire_shapes
                and all(state[key] == current[key] for key in ("keys", "ids", "slots", "wires", "pages"))):
            self.wire_shapes = shapes.copy()
            return
        before = self.circuit
        probes = self.parked_probes if self.pending else self.tips
        self.reset_tools()
        self.restore(state)
        if replacement or self.page != previous_page:
            self.view.reset()
            self.pointer = self.view.pointer()
        if replacement:
            probes, parked = saved_meter
            self.restore_saved_meter(probes, parked=parked)
            self.c.targets.clear()
            self.message = "Build restored." if not self.empty else "Blank board restored."
        else:
            self.restore_tips(probes)
            self.short_result = short_result.after_edit(self, before)

    def reset_tools(self, *, keep_inspection=False):
        """Clear the shared editor tools, pending library part and parked probes."""
        super().reset_tools(keep_inspection=keep_inspection)
        self.pending = None
        self.parked_probes = None

    def evaluate_wiring(self, wires):
        """Use the same Sandbox inputs in a jumper preview as on the live board."""
        return SandboxCircuit(self.level, self.pins, wires, self.switch_open, self.bits)

    def update(self):
        """Rebuild the circuit after an edit and refresh any connected voltmeter."""
        if self.wire_shapes:
            self.wire_shapes = wire_shape_store.prune(self.wire_shapes, self.wires, self.pages)
        self.close_warning = ""
        self.indication = None
        self.alert = False
        self.level = make_level(self.keys, self.ids)
        self.bits = {pin: self.bits.get(pin, 0) for pin in self.level.inputs.split()}
        self.switch_open = self.switch_open and "switch" in self.keys
        self.pins = pin_holes(self.level, self.slots)
        self.circuit = self.evaluate_wiring(self.wires)
        self.signal_at = self.time
        self.hover_volts = {}
        self.tip_labels = {}
        if any(h[1] >= self.pages for h in self.last_pair):
            self.last_pair = ()
        if self.tips and len(self.tips) == 2:
            self.manual_reading = self.circuit.probe_dc(*self.tips)

    def pin_readout(self, pin):
        """Combine the logic signal with a DC reading cached per electrical node."""
        # Contacts on one strip share a reading until the build or an input changes.
        node = self.circuit.nodes[pin]
        if node not in self.hover_volts:
            self.hover_volts[node] = self.circuit.probe_dc(self.pins[pin])
        signal = super().pin_readout(pin)
        return "    •    ".join(filter(None, (signal, self.hover_volts[node])))

    def read_tips(self, *, record=True):
        """Refresh the voltmeter across the two selected contacts."""
        self.manual_reading = self.circuit.probe_dc(*self.tips)
        self.last_pair = tuple(self.tips)

    def clear_tips(self):
        """Explicitly clearing the meter also forgets the pair on this board."""
        super().clear_tips()
        self.last_pair = ()

    @property
    def can_retest(self):
        """Never replace a gesture, active reading or wiring diagnosis with a recalled pair."""
        return (bool(self.last_pair) and self.mode == "play" and self.tips is None
                and self.meter_keys_available and not self.pending and not self.alert and not self.indication
                and not (self.needs_backup and not self.unsaved_edits))

    def retest(self):
        """Remeasure physical holes after edits. A moved component does not move a probe."""
        if self.can_retest:
            self.recall_probes(self.last_pair)

    def meter_key(self, key):
        if key == pg.K_v and self.can_retest:
            self.c.press(self.retest_button.center)
            self.retest()
        else:
            super().meter_key(key)

    def show_fault(self, case=None):
        """A marked short can be repaired from the toolbar while the meter stays connected."""
        probes = self.tips
        if (conflict := self.circuit.wired_output_conflict) and not self.circuit.bare_leds:
            self.reset_tools()
            self.message = conflict.caution.message
            self.alert = True
            h, wire = self.circuit.output_repair(conflict)
            if wire:
                self.mark_jumper(wire, h)
            else:
                same_clip = strip(self.pins[conflict.first]) == strip(self.pins[conflict.second])
                step = "Move one part to a free strip." if same_clip else "Open the switch to separate them."
                self.indicate(h, step)
        else:
            super().show_fault(case)
        if lead := self.circuit.bare_lamp_lead():
            self.mark_jumper(*lead)
        if self.wire_marker and (self.circuit.short or self.circuit.bare_leds or conflict):
            self.restore_tips(probes)

    def remove_displayed_wire(self, wire):
        """Remeasure the same contacts after removing the short, just as Undo does."""
        probes = self.tips if wire == self.wire_marker else None
        super().remove_displayed_wire(wire)
        self.restore_tips(probes)

    @property
    def probe_issue(self):
        if self.moving_tip is None and (self.manual_reading or "").startswith("Floating"):
            return self.circuit.floating_probe(*self.tips)

    @property
    def probe_focus(self):
        if issue := self.probe_issue:
            return issue.move

    @property
    def live(self):
        """Return the simulated row for the current inputs, if available."""
        return self.circuit.rows[0] if self.circuit.rows else None

    @property
    def truth_inputs(self):
        """Label the table with the actual buttons and switch on the board."""
        switch = ("SW",) if "S1" in self.pins else ()
        return (*self.circuit.inputs, *switch)

    @property
    def input_keys_available(self):
        """Allow experiments with parked probes, without interrupting a drag or fault guide."""
        return self.mode == "play" and self.meter_keys_available and self.moving_tip is None and not self.alert

    @property
    def numbered_buttons(self):
        """Follow the visible input strip even after removing and replacing an earlier button."""
        return tuple(self.bits) if self.input_keys_available else ()

    def toggle(self, pin):
        """Flip an existing input and recompute the circuit as one undoable edit."""
        # A quick undo or right-click can remove a control before it redraws.
        if not self.accept_input(pin):
            return
        if self.tips is None:
            self.reset_tools(keep_inspection=True)
        self.record()
        self.bits[pin] ^= 1
        self.update()
        self.input_response(pin)

    def show_truth_table(self):
        """Generate the table from placed inputs without editing the live circuit."""
        if not self.truth_inputs:
            return
        samples = sorted(self.circuit.truth_samples(self.switch_open, self.tips), key=lambda row: row.inputs)
        if not samples or all(row.short for row in samples):
            self.show_fault()
            return
        # Evaluate only once while opening the panel. Sampling never edits the board.
        self.samples = samples
        self.control_roles = self.circuit.inverter_controls()
        self.truth_outputs = [(m.pins[-1], m.op) for m in self.level.modules if m.op]
        self.truth_outputs += [(m.pins[0], "LED") for m in self.level.modules if m.led]
        self.output_page = 0
        self.live_inputs = "".join(map(str, self.bits.values()))
        if "S1" in self.pins:
            self.live_inputs += str(int(not self.switch_open))
        self.truth_index = next(i for i, row in enumerate(samples) if row.inputs == self.live_inputs)
        self.short_attempt_at = None
        self.open_panel("truth")

    @property
    def row_page(self):
        return self.truth_index // TRUTH_ROWS

    def select_sample(self, index):
        """Keep keyboard focus on the visible rows without applying their inputs."""
        page = self.row_page
        index %= len(self.samples)
        if index != self.truth_index:
            self.truth_index = index
            self.short_attempt_at = None
        if self.row_page != page:
            self.c.targets.clear()

    def turn_outputs(self, step):
        pages = (len(self.truth_outputs) + TRUTH_COLS - 1) // TRUTH_COLS
        if pages > 1:
            self.output_page = (self.output_page + step) % pages

    def table_key(self, key):
        """Move through the sweep. Only Enter commits a row to the real board."""
        if key in CONFIRM_KEYS:
            self.apply_sample(self.truth_index)
        elif key in (pg.K_LEFT, pg.K_RIGHT):
            self.turn_outputs(1 if key == pg.K_RIGHT else -1)
        elif key in (pg.K_UP, pg.K_DOWN):
            self.select_sample(self.truth_index + (1 if key == pg.K_DOWN else -1))
        elif key in (pg.K_HOME, pg.K_END):
            self.select_sample(0 if key == pg.K_HOME else -1)
        elif key in (pg.K_PAGEUP, pg.K_PAGEDOWN) and len(self.samples) > TRUTH_ROWS:
            self.select_sample(self.truth_index + (TRUTH_ROWS if key == pg.K_PAGEDOWN else -TRUTH_ROWS))

    def apply_sample(self, index):
        """Try a truth-table row and keep the panel open for a short circuit."""
        sample = self.samples[index]
        if sample.short:
            self.select_sample(index)
            self.short_attempt_at = self.c.animation_time
            return
        values = dict(zip(self.bits, map(int, sample.inputs[:len(self.bits)]), strict=True))
        switch_open = sample.inputs[-1] == "0" if "S1" in self.pins else self.switch_open
        if values != self.bits or switch_open != self.switch_open:
            if self.tips is None and self.meter_keys_available:
                self.reset_tools()
            self.record()
            self.bits = values
            self.switch_open = switch_open
            self.update()
        self.return_to_board()

    @property
    def switch_pause(self):
        """Keep a checked short or unprotected lamp from being activated under its warning."""
        return super().switch_pause or self.close_warning

    def flip_switch(self):
        """Toggle the physical switch and recalculate the connected circuit."""
        if "switch" not in self.keys or not self.accept_switch():
            return
        if self.tips is None:
            self.reset_tools()
        self.record()
        self.switch_open = not self.switch_open
        self.update()

    @property
    def placement_paused(self):
        """Settled probes can stay in place while a compatible part is swapped."""
        return self.start is not None or self.moving_tip is not None

    def part_choice(self, pos):
        if key := card_key(pos):
            return library_choice(self, key)

    def close_up(self):
        choice = self.part_choice(self.pointer)
        if choice and choice.target is not None:
            self.frame_part(choice.target)
        else:
            super().close_up()

    def add_part(self, key):
        """Start a library drag while keeping the real circuit intact until the drop."""
        # Temporarily free the mouse for placement. A compatible swap leaves
        # the probe contacts and jumpers exactly where the player put them.
        choice = library_choice(self, key)
        if choice.paused:
            self.c.press(choice.rect.center)
            return
        if choice.action == "Find":
            self.frame_part(choice.target)
            return
        probes = self.parked_probes if self.pending else self.tips
        self.reset_tools()
        self.parked_probes = probes
        # The preview is never a real component until the player commits the drop.
        self.moving = len(self.keys)
        self.pending = key
        self.drag = self.pointer
        self.show_landing_slot(self.swap_targets())

    def cancel_move(self):
        """Discard the preview and restore any probes parked during placement."""
        # A canceled drop is a no-op for an attached voltmeter.
        probes = self.parked_probes
        self.reset_tools()
        self.tips = probes
        if probes and len(probes) == 2:
            self.manual_reading = self.circuit.probe_dc(*probes)

    def placement_part(self, i):
        """Use the catalog footprint before a new part has an assigned instance ID."""
        return CATALOG[self.pending] if self.pending and i == len(self.keys) else self.level.modules[i]

    def preview_part(self):
        """Show the pin names the player will get, preserving IDs on a compatible swap."""
        if self.pending:
            target = board.part_at(self, self.pointer)
            if target in self.swap_targets():
                number = self.ids[target]
            else:
                number = next_id(self.keys, self.ids, self.pending)
            return make_level([self.pending], [number]).modules[0]

    def drop_at(self, pos):
        """Snap compatible replacements to the original pins anywhere on their body."""
        target = board.part_at(self, pos)
        if target in self.swap_targets():
            return self.slots[target]
        return super().drop_at(pos)

    def swap_targets(self):
        """Find installed parts whose pin layout matches the pending library part."""
        # Identical pin names mean identical contacts and spacing in the tray.
        # Only a new library part can replace a part already on the board.
        if not self.pending:
            return []
        return [
            i
            for i, key in enumerate(self.keys)
            if board.on_page(self.slots[i], self.page)
            and key != self.pending
            and CATALOG[key].pins == CATALOG[self.pending].pins
            and (self.vertical_placement is None or board.is_vertical(self.slots[i]) == self.vertical_placement)
        ]

    def relocate(self, slot):
        """Commit a valid move, new placement or pin-compatible replacement."""
        i = self.moving
        target = board.part_at(self, self.pointer)
        if target in self.swap_targets() and self.slots[target] == slot:
            self.record()
            self.keys[target] = self.pending
            probes = self.parked_probes
            self.reset_tools()
            self.tips = probes
            self.update()
            self.message = "Part replaced. The pins and wires stayed in place. Undo restores the old part."
            return
        if not self.available(i, slot):
            self.message = (
                "Drop on a gold part to replace it, or find an open spot."
                if self.swap_targets()
                else "That space is occupied. Try a clear spot or use + to add a board."
            )
            self.alert = True
            return
        if self.pending:
            self.record()
            self.ids.append(next_id(self.keys, self.ids, self.pending))
            self.keys.append(self.pending)
            self.slots.append(slot)
        elif self.slots[i] != slot:
            self.record()
            self.slots[i] = slot
        self.reset_tools()
        self.update()

    def put_back(self, i):
        """Remove a part while leaving its jumpers in their original holes."""
        if i >= len(self.keys):
            self.cancel_move()
            return
        self.reset_tools()
        self.record()
        for items in (self.slots, self.keys, self.ids):
            items.pop(i)
        self.update()
        self.message = "Part removed. Its wires stay in their holes. Undo brings the part back."

    def clear(self):
        """Remove jumpers as one undoable edit unless the meter tool is active."""
        # Restoring parked probes after a swap or cancel can leave the old
        # Clear wires button clickable until Clear tips is drawn in its place.
        if self.tips is not None or not self.wires:
            return
        self.reset_tools()
        self.record()
        self.wires.clear()
        self.update()
        self.message = "Wires cleared. Undo restores them."

    def replace_board(self, example=None):
        """Start a blank board or load an example while retaining the wire color."""
        self.switch_build(new_build(example, self.ink), "")

    def build_title(self):
        """Describe matching examples or list the build's parts and input states."""
        # A pair of loose resistors isn't necessarily a voltage divider.
        title = None
        for name, (keys, slots, _, _) in EXAMPLES.items():
            if self.keys == keys and self.slots == slots:
                example = new_build(name, self.ink)
                if self.wires.keys() == example["wires"].keys() and self.ids == example["ids"]:
                    title = name
                    break
        if not title:
            parts = dict.fromkeys("Switch" if k == "switch" else CATALOG[k].label for k in self.keys)
            title = " + ".join(list(parts)[:3]) or "Breadboard"
        if self.bits:
            title += "   ·   " + "  ".join(f"{p}={v}" for p, v in self.bits.items())
        if "switch" in self.keys:
            title += "   ·   " + ("Open" if self.switch_open else "Closed")
        return title

    def remember(self, opening=None):
        """Save a copy to Recent and report whether it is safe to switch builds."""
        probes, parked = self.saved_meter
        try:
            sandbox_save.remember(
                self.recent_path, self.snapshot(), self.build_title(), opening, probes=probes, parked=parked,
            )
        except OSError:
            self.panel_error = (
                "Couldn’t save a copy. Your board is unchanged. Check folder access and try again."
            )
            return False
        return True

    def switch_build(self, state, message, probes=(), *, parked=False):
        """Archive a nonempty circuit before replacing it in one undoable step."""
        if self.snapshot() == state:
            self.return_to_board()
            return
        if not self.empty and not self.remember(state):
            return
        self.record(replacement=True)
        self.reset_tools()
        self.view.reset()
        self.restore(state)
        self.restore_saved_meter(probes, parked=parked)
        self.message = message
        self.return_to_board()

    def restore_saved_meter(self, probes, *, parked=False):
        """Keep probes recalled from Wiring available without opening the meter."""
        self.last_pair = probes if parked else ()
        if not parked:
            self.restore_tips(list(probes) or None)

    def recall_probes(self, probes, *, parked=False):
        """Recover a saved meter setup on the same build without replacing any wires."""
        self.reset_tools()
        if not parked:
            self.set_page(probes[0][1])
            self.view.reveal(board.point(probes[0]))
        self.restore_saved_meter(probes, parked=parked)
        self.return_to_board()

    def open_recent(self):
        """Load saved builds and prepare the first page of circuit previews."""
        self.open_panel("recent")
        self.recent_page = 0
        self.recent_index = 0
        self.recent_time = self.recent_focus = self.c.animation_time
        try:
            self.copies = sandbox_save.recent(self.recent_path)
        except (ValueError, OSError):
            self.copies = []
            self.panel_error = "Couldn’t read Recent. Your current build is safe."
        self.previews = [preview(item.state, item.probes) for item in self.copies]

    def save_copy(self):
        """Archive the current nonempty build and show it in Recent on success."""
        if not self.empty and self.remember():
            self.open_recent()

    def turn_recent(self, page):
        """Change preview pages and discard click targets from the previous page."""
        if page < 0 or page * PER_PAGE >= len(self.copies):
            return
        self.recent_page = page
        self.recent_index = PER_PAGE * page
        self.recent_time = self.recent_focus = self.c.animation_time
        self.c.targets.clear()

    @property
    def can_try_example(self):
        """Offer quick builds only on a blank, idle board with no save warning."""
        return (self.mode == "play" and self.empty and self.tips is None and not self.can_retest
                and self.meter_keys_available and not self.pending and not self.save_error
                and not self.indication)

    def try_not(self):
        """Let a first-time player compare a driven low with a floating output."""
        if not self.can_try_example:
            return
        self.replace_board("NOT with enable")
        self.toggle_meter()
        self.touch_meter(self.pins["O1"])
        self.touch_meter(self.pins["-"])

    def try_divider(self):
        """Carry the level 5 experiment into a blank Sandbox without a score or goal."""
        if not self.can_try_example:
            return
        self.replace_board("Voltage divider")
        self.toggle_meter()
        # Use a free hole on T1's strip so the tip doesn't hide the color bands.
        self.touch_meter(hole(0, self.pins["T1"][2], 0))
        self.touch_meter(self.pins["-"])

    @property
    def check_paused(self):
        """A held jumper and a lifted probe both need a deliberate resolution."""
        return self.start is not None or super().check_paused

    def check(self):
        """Trace the circuit without clearing a pending wire or lifting probes."""
        if self.mode != "play" or self.pause_for_probe("Run"):
            return
        if self.start is not None:
            self.c.press(RUN.center)
            finish = "Finish moving the wire" if self.moving_wire else "Finish the wire"
            self.input_notice = InputNotice(
                self.time, f"Run paused. {finish} or press Esc to cancel.", until_input=True, wire_start=self.start
            )
            return
        tips = self.tips
        self.reset_tools()
        self.restore_tips(tips)
        self.c.targets.clear()
        self.start_flow()

    def probe_led(self, hint):
        """Measure the highlighted path without changing the player's wiring."""
        if self.alert or hint is not self.circuit.led_hint or not self.indication or self.tips is not None:
            return
        self.probe_pair(self.circuit, (hint.anode, hint.cathode))

    def probe_pair(self, circuit, pins):
        """Follow a diagram to the real contacts, even after moving the view."""
        if (self.mode != "play" or self.circuit is not circuit or self.alert
                or not self.meter_keys_available or self.moving_tip is not None):
            return
        red, black = (self.pins[p] for p in pins)
        if self.tips is None:
            self.toggle_meter()
        else:
            self.clear_tips()
        self.set_page(red[1])
        area = pg.Rect(board.point(red), (1, 1))
        if red[1] == black[1]:
            area.union_ip(pg.Rect(board.point(black), (1, 1)))
        self.view.reveal_area(area.inflate(48, 62))
        self.touch_meter(red)
        self.touch_meter(black)

    def resolve_check(self):
        """End playback and point out faults, open paths or ways to explore the build."""
        self.stop_check()
        if self.circuit.short or self.circuit.bare_leds:
            self.show_fault()
            return
        if self.input_advice():
            if self.alert:
                self.clear_tips()
                self.tips = None  # Keep the marked wiring advice visible.
            return
        if control := self.circuit.disabled_by_button:
            output, button = control
            for pin in self.circuit.probed_inverters(self.tips):
                if pin in self.circuit.disabled and self.circuit.enable_buttons.get(pin) == button:
                    output = pin
                    break
            volts = self.circuit.row_voltage(self.live, self.pins[output])
            if volts == "FLOAT":
                state = f"{output} has no fixed voltage."
            elif volts == "—":
                state = f"Check {output}."
            else:
                state = f"{output} to ground {volts}."
            self.message = f"NOT is off. {state} Try {button}."
        elif self.circuit.held_enable:
            self.message = self.circuit.error
        elif self.circuit.error:
            self.show_fault()
        elif hint := self.circuit.led_hint:
            self.indicate(self.pins[hint.anode], hint.reason)
            self.message = (
                "Try fewer LEDs in series. Keep a resistor in each path."
                if hint.count > 1
                else "Try another resistor or LED color. Probe V shows how the voltage changes."
            )
        elif gap := self.circuit.open_gate_path(self.live):
            output, feed = gap
            self.indicate(
                self.pins[feed],
                f"The lamp has a resistor and a return to ground. Try connecting {output} to the marked pin {feed}.",
            )
            self.message = f"{output} is sending {self.live.levels[output]}. The lamp needs a complete path to respond."
        elif branch := self.circuit.open_led_end():
            pin, advice = branch
            self.indicate(self.pins[pin], advice)
            self.message = "Keep a resistor in series with the LED. It can go on either side."
        elif not self.flow.active:
            if not self.keys:
                self.message = "Choose parts on the right or open Examples to try a working circuit."
            elif self.switch_open and not self.bits:
                self.message = "No flow. Try a loop from + through the switch, a resistor and an LED to −."
            elif self.bits:
                self.message = (
                    "No active path. Try another input or trace the route from a signal to ground."
                )
            else:
                self.message = (
                    "No flow. Follow a path from top + through your parts to top −. Check LED polarity."
                )
        else:
            self.message = "Replay finished. Change the wiring or inputs and run it again."

    def warn_unsafe_inputs(self, circuit, *, closing=False):
        """Flag an input combination that could short the circuit or bypass LED protection."""
        risk = circuit.unsafe_setting()
        if not risk:
            return False
        pin, settings = risk
        condition = "With the switch closed and " if closing else "With "
        self.alert = True
        self.message = f"{condition}{settings}, LED {pin} would have no series resistor."
        self.indicate(self.pins[pin], "Wire a resistor in series on either side of this LED.")
        return True

    def input_advice(self):
        """Check switch and button settings without changing the player's board."""
        if not self.switch_open:
            return self.warn_unsafe_inputs(self.circuit)
        # An immediate short on closing the switch takes priority over a
        # missing resistor that only matters after changing a button too.
        closed = SandboxCircuit(self.level, self.pins, self.wires, bits=self.bits)
        if closed.short:
            self.alert = True
            self.close_warning = "Closing would join two sources."
            if closed.nodes["+"] == closed.nodes["-"]:
                self.close_warning = "Closing would short the rails."
                self.message = (
                    "Closing the switch would short + to −. Keep it open and add a load in series."
                )
            else:
                self.message = "Closing the switch would join two sources. Keep them separate."
            self.indicate(
                self.pins["S1"],
                "Follow the wires from S1 and S2. A closed switch connects these pins directly.",
            )
            return True
        if closed.bare_leds:
            pin = min(closed.bare_leds)
            self.alert = True
            self.close_warning = f"Add a resistor to protect {pin}."
            self.message = f"Closing the switch would leave {pin} unprotected. Add a series resistor first."
            self.indicate(
                self.pins[pin],
                "Place a resistor before or after this LED so current must pass through both.",
            )
            return True
        if self.warn_unsafe_inputs(self.circuit) or self.warn_unsafe_inputs(closed, closing=True):
            return True
        if self.circuit.held_enable or self.circuit.disabled_by_button:
            return False
        if self.flow.active and not self.circuit.error:
            return False
        closed_fault = closed.error and not (closed.held_enable or closed.disabled_by_button)
        if closed_fault and not self.circuit.error:
            self.alert = True
            self.message = closed.error
            self.indicate(closed.fault_hole, "Check this connection before closing the switch.")
            return True
        if not closed_fault and (
            self.circuit.error or any("S1" in pair for pair in trace(closed).parts)
        ):
            self.message = "The open switch breaks the path. Close it on the board and run again."
            return True
        return False

    def practice_gate(self, index):
        self.open_sheet(self.keys[index], self.level.modules[index])

    def open_sheet(self, key=None, module=None):
        """Keep the experiment separate from the player's tools, circuit and undo history."""
        if self.drag is not None:
            return
        if key is None:
            key = self.pending or next((k for k in self.keys if CATALOG[k].op), None)
            key = key or (self.keys[0] if self.keys else "red")
        if module is None and key in self.keys:
            module = self.level.modules[self.keys.index(key)]
        self.sheet = Datasheet(key, self.now, module)
        if module and module.op and module.pins[0] in self.pins:
            self.sheet.inspect(self)
        self.open_panel("sheet")

    def inspect_part(self):
        """Open a reference sheet from a component body, pin or library card."""
        key = card_key(self.pointer)
        if key:
            self.gate_focus.clear()
            self.open_sheet(key)
            return
        i = self.gate_focus.shortcut(self, all_parts=True)
        if i is not None:
            self.gate_focus.pin_open(self)
            self.practice_gate(i)
        else:
            self.open_sheet()

    def open_panel(self, mode):
        """Switch panels without disturbing probes or a partially drawn wire."""
        # Browsing help or canceling a replacement should leave both probes
        # and any unfinished wire in place. replace_board resets them on commit.
        self.panel_error = ""
        if mode == "controls":
            self.controls()
            return
        self.mode = mode
        self.chooser_drawn = False
        if mode == "examples":
            self.example_index = 0
        elif mode == "reset":
            self.reset_clear_focused = False
        self.c.targets.clear()

    def back(self):
        """Dismiss the current overlay or tool before leaving the sandbox."""
        if self.mode == "flow":
            self.stop_check()
        elif self.mode != "play":
            self.return_to_board()
        elif self.moving_wire or self.moving is not None:
            self.cancel_preview()
        elif self.start or self.selected or self.indication or self.tips is not None:
            self.reset_tools()
        else:
            self.exit()

    def exit(self):
        """Clear temporary editing tools and return to the parent screen."""
        self.reset_tools()
        self.leave()

    def event(self, event):
        """Dispatch sandbox input and autosave changes after actionable events."""
        if event.type == pg.KEYDOWN:
            if self.switch_press is not None and (event.key in INPUT_KEYS or event.key == pg.K_t):
                return
            # Let navigation set the first highlight. The choice must be drawn before it can change the build.
            if not self.chooser_drawn and (
                (self.mode in CHOOSERS and event.key in CONFIRM_KEYS)
                or (self.mode == "recent" and event.key == pg.K_s)
            ):
                return
        if not self.accept_event(event):
            return
        if event.type == pg.MOUSEMOTION:
            if self.mode == "examples" and self.chooser_drawn:
                top = (self.c.screen.get_height() - EXAMPLE_HEIGHT) // 2
                for i in range(len(EXAMPLES)):
                    if example_row(top, i).collidepoint(event.pos):
                        self.example_index = i
                        break
            return
        if event.type == pg.KEYDOWN:
            plain = (not getattr(event, "repeat", False)
                     and not getattr(event, "mod", 0) & (pg.KMOD_SHIFT | pg.KMOD_CTRL | pg.KMOD_ALT | pg.KMOD_GUI))
            if event.key == pg.K_ESCAPE:
                self.back()
            elif self.mode == "sheet" and plain:
                practice_key(self, event.key)
            elif self.mode == "recent" and plain:
                recent_key(self, event.key)
            elif self.mode == "examples" and plain:
                if event.key in (pg.K_UP, pg.K_DOWN):
                    step = 1 if event.key == pg.K_DOWN else -1
                    self.example_index = (self.example_index + step) % len(EXAMPLES)
                elif event.key in CONFIRM_KEYS:
                    self.replace_board(tuple(EXAMPLES)[self.example_index])
            elif self.mode == "reset" and plain and self.chooser_drawn:
                if event.key in (pg.K_UP, pg.K_DOWN, pg.K_LEFT, pg.K_RIGHT, pg.K_TAB):
                    self.reset_clear_focused = not self.reset_clear_focused
                elif event.key in (*CONFIRM_KEYS, pg.K_SPACE):
                    choice = RESET_CLEAR if self.reset_clear_focused else RESET_CANCEL
                    self.c.hit(choice.center)
            elif (self.mode == "play" and plain and self.meter_keys_available
                  and self.moving_tip is None and event.key in (pg.K_b, pg.K_e)):
                if event.key == pg.K_b:
                    self.open_recent()
                else:
                    self.open_panel("examples")
            elif self.mode == "truth" and plain:
                self.table_key(event.key)
            elif plain and event.key == pg.K_n and self.can_try_example:
                self.c.press(TRY_NOT.center)
                self.try_not()
            elif (self.mode == "play" and plain and not self.bits and "switch" in self.keys
                  and INPUT_KEYS.get(event.key) == 0):
                self.flip_switch()
            elif self.input_keys_available and plain and event.key == pg.K_t and self.truth_inputs:
                self.c.press(TRUTH.center)
                self.show_truth_table()
            elif self.mode == "flow" and event.key in (pg.K_SPACE, pg.K_RETURN, pg.K_KP_ENTER):
                self.resolve_check()
            elif self.mode == "play" and event.key == pg.K_d and plain:
                self.inspect_part()
            elif self.mode == "play" and event.key == pg.K_F1:
                self.open_panel("controls")
            elif event.key == pg.K_RETURN and getattr(event, "repeat", False):
                return
            elif self.mode == "play":
                self.edit_key(event)
            elif self.mode == "controls" and event.key in (pg.K_RETURN, pg.K_KP_ENTER):
                self.back()
        elif event.type == pg.MOUSEBUTTONUP and event.button == 1 and self.mode == "play" and self.drag:
            self.drop_part()
        elif event.type == pg.MOUSEBUTTONDOWN:
            if self.mode == "play" and board.BOARD.collidepoint(event.pos) and event.button in (1, 3):
                self.handle_board(self.pointer, event.button, getattr(event, "mod", None))
            elif self.mode == "play" and event.button == 3:
                if key := card_key(event.pos):
                    self.open_sheet(key)
            elif event.button == 1:
                self.c.hit(event.pos)
        else:
            return
        self.autosave()

    def draw(self, before_panel=None):
        """Render the sandbox and any active playback, reference or build panel."""
        self.drawn_mode = self.mode
        self.chooser_drawn = self.mode in CHOOSERS
        c = self.c
        if self.mode == "sheet":
            draw_sheet(self)
            return
        if self.mode == "controls":
            c.screen.blit(seascape(PIER), (0, 0))
            draw_controls(self, sandbox=True)
            return
        c.board_buttons = True
        playing = self.mode == "play"
        flowing = self.mode == "flow"
        probe_issue = self.probe_issue if playing else None
        c.button(
            (18, 16, 98, 40),
            self.back_label if not flowing else "Stop",
            self.exit if not flowing else self.stop_check,
        )
        c.text("LOGIC BOARD", 136, 13, 16, SUN, True)
        status, color = ("Free play", FOAM) if self.empty else ("Autosaved", MINT)
        if self.save_error:
            status, color = "Unsaved", RED
        pg.draw.circle(c.screen, color, (143, 50), 4)
        c.text(status, 156, 41, 15, color)
        if flowing:
            cue = "Space shows the result" if c.reduced_motion else "Space skips playback"
            center(c, replay_gates.PROMPT if replay_gates.choices(self) else cue, (457, 23), 19, WHITE)
            center(c, "Esc returns to editing", (457, 48), 18, FOAM)
            replay_controls.draw(self)
        else:
            measuring = self.tips is not None
            c.button((313, 16, 124, 40), "Recent   [B]", self.open_recent, TILE, MINT)
            label = "Wire" if measuring else "Probe V"
            c.button(
                self.meter_button,
                label + (" [M]" if self.meter_keys_available and self.moving_tip is None else ""),
                partial(self.probe_command, pg.K_m),
                MINT if measuring else TILE,
                INK if measuring else WHITE,
                muted=self.moving_tip is not None,
            )
            for x, name, mode in (
                (553, "Examples [E]", "examples"),
                (679, "Controls", "controls"),
                (805, "New build", "reset"),
            ):
                c.button(
                    (x, 16, 118, 40),
                    name,
                    partial(self.open_panel, mode),
                    FOAM if mode == "examples" else TILE,
                    INK if mode == "examples" else WHITE,
                )
        preview = board.placement_preview(self, self.preview_part())
        hover_target = board.target_at(self, self.pointer)
        lead = supply_guide.read(self, hover_target[0])
        output_hint = sandbox_guide.output_hint(self, hover_target[0])
        coach = None
        if not (flowing or self.tips is not None or self.can_retest or self.save_error):
            coach = lead or sandbox_guide.instruction(self, preview, output_hint)
        if not coach or coach.line:
            c.box((18, 75, 905, 73), SEA, EDGE)
        if flowing:
            shark(c, 78, 140, 77, self.now)
            fraction = min(1, self.flow_phase / self.flow.stages)
            status = "Paused" if c.reduced_motion else "Paused · Arrows step through the circuit"
            c.text(status if self.flow_paused else "Tracing your circuit", 146, 86, 18, WHITE)
            c.text(f"{int(100 * fraction)}%", 846, 86, 17, SUN)
            c.box((146, 119, 750, 10), DEEP)
            c.box((146, 119, int(750 * fraction), 10), SUN if self.flow_paused else MINT)
        elif self.tips is not None:
            draw_meter(self)
        elif self.can_retest:
            draw_retest(self)
        elif self.needs_backup and not self.unsaved_edits and self.save_error:
            shark(c, 78, 140, 77, self.now)
            wrap(c, self.save_error, (142, 88, 762, 52), 17, RED, 4)
        else:
            sandbox_guide.draw(c, coach or sandbox_guide.instruction(self, preview, output_hint))
            if self.can_try_example:
                c.button(TRY_NOT, TRY_NOT_LABEL, self.try_not, MINT, INK)
                c.button((694, 90, 212, 41), "Voltage divider + probes", self.try_divider, FOAM, INK)
        choice = self.part_choice(self.pointer) if playing else None
        placement = board.draw_board(self, (), hover_target, inventory_hover=False, preview=preview,
                                     library_target=choice.target if choice else None)
        for i in self.swap_targets():
            rect = board.body(self, i)
            pg.draw.rect(
                c.screen,
                GOLD,
                rect.inflate(1, 7),
                3 if rect.collidepoint(self.pointer) else 2,
                border_radius=5,
            )
        if not flowing:
            self.draw_toolbar(hover_target, focus=probe_issue.move if probe_issue else None, placement=placement)
        else:
            c.box((18, 625, 905, 90), SEA, EDGE)
            draw_replay_key(self, pg.Rect(34, 633, 871, 33))
            if c.reduced_motion and self.flow_summary:
                board_text.show(c, (40, 670, 861, 38), self.flow_summary, MINT, 24, rows=2, centered=True)
            else:
                draw_legend(self, 670, sandbox=True)
        lamps = [m.pins[0] for m in self.level.modules if m.led]
        lit = sum(self.is_lit(p) for p in lamps)
        count = len(self.wires)
        if self.wire_marker:
            note = "Find either end to inspect it. Undo puts a removed wire back."
        elif self.circuit.short:
            note = self.circuit.short
        elif self.circuit.bare_leds:
            note = "Add a series resistor to protect the LED."
        elif self.tips is not None:
            note = ""
            if self.moving_tip is not None:
                color = ("red", "black")[self.moving_tip]
                note = f"Place {color} to update the reading. Esc cancels the move."
            elif probe_issue and probe_issue.gate:
                hold = self.circuit.held_enable
                if hold and hold.row and hold.output == probe_issue.gate.pins[-1]:
                    note = "Keep the probes here. Change the inputs to enable NOT."
                else:
                    note = "Press M to fix the wiring, then V to retest these holes."
            elif probe_issue:
                if probe_issue.enable:
                    pin = probe_issue.downstream or probe_issue.enable[0]
                    note = f"{pin} has no fixed voltage. Keep the probes here."
                else:
                    note = "Only the top rails on board 1 supply 5 V and ground."
            elif self.manual_reading and self.manual_reading.endswith(" V"):
                if self.manual_reading.removeprefix(LED_ESTIMATE).startswith("-"):
                    note = "Black is at a higher voltage than red. Press S to swap tips."
                elif self.manual_reading.startswith(LED_ESTIMATE):
                    note = "LED branch estimate. Swap the LED color to compare."
                elif self.manual_reading == "0.00 V":
                    note = "Both points are at the same voltage to meter precision."
                else:
                    note = "Positive reading. Red is at a higher voltage than black."
        elif self.circuit.blocks:
            values = self.live.levels if self.live else {}
            pins = [
                m.pins[-1]
                for m, slot in zip(self.level.modules, self.slots)
                if m.op and board.on_page(slot, self.page)
            ]
            note = (
                "Outputs    " + "    ".join(f"{p}={values.get(p, 'Off' if p in self.circuit.disabled else '?')}" for p in pins)
                if pins
                else "No gates on this board."
            )
        else:
            note = ""
        if note or playing and self.unsaved_edits:
            c.box((18, 723, 905, 51), SEA, EDGE)
        if count:
            c.text("1 wire" if count == 1 else f"{count} wires", 35, 739, 16, FOAM)
        if lamps:
            c.text(f"{lit} / {len(lamps)} lit", 150, 739, 16, MINT if lit else FOAM)
        if playing and self.unsaved_edits:
            c.text("Retry before closing the game.", 327, 739, 16, RED)
            c.button((757, 731, 150, 34), "Retry save", self.autosave, SUN, INK)
        elif c.wire_zoom_in_big_board and self.selected and self.can_reshape:
            c.button(wire_reshape.GUIDE, "Reshape wire [Q]", self.reshape_selected)
        elif note:
            c.text(
                note,
                327,
                739,
                16,
                SUN if self.wire_marker else RED if self.circuit.short or self.circuit.bare_leds else WHITE,
                width=578,
            )
        draw_library(self, probe_issue, lead, output_hint)
        self.inspect_gate()
        if not flowing:
            self.view.draw(c.screen)
        if playing and self.indication and not self.preview_end:
            target, since, _ = self.indication
            if self.view.crop.collidepoint(target):
                location = self.view.screen(target)
                # Anodes sit on the left. Keep the lamp and its return pin
                # clear by pointing from the left when the shark fits there.
                face_right = location[0] >= board.BOARD.left + 248 if self.circuit.led_hint else None
                point_out(c, location, self.time - since, self.view.cursor, face_right=face_right,
                          clearance=board.guide_clearance(self))
        if playing and self.drag and self.moving is not None and self.pointer != self.drag and not placement:
            image = (
                pixel_part(CATALOG[self.pending], scale=2, vertical=self.vertical_placement)
                if self.pending
                else icon(self, self.level.modules[self.moving], 2, vertical=self.vertical_placement)
            )
            c.screen.blit(image, image.get_rect(center=self.view.cursor))
        if before_panel and self.mode in ("examples", "reset", "recent", "truth"):
            before_panel(self)
        if self.mode in ("examples", "reset"):
            self.draw_panel()
        elif self.mode == "recent":
            draw_builds(self)
        elif self.mode == "truth":
            draw_truth_table(self)

    def draw_panel(self):
        """Dim the board and present the reset confirmation or example picker."""
        c = self.c
        c.targets.clear()
        height = 376 if self.mode == "reset" else EXAMPLE_HEIGHT
        top = 202 if self.mode == "reset" else (c.screen.get_height() - height) // 2
        panel = pg.Rect(290, top, 700, height)
        phase = c.menu.panel(c, self.mode, panel, SUN if self.mode == "reset" else MINT, (3, 13, 28, 190))
        c.box((290, top + 6, 700, height), DEEP)
        c.box((290, top, 700, height), SEA, FOAM)
        c.box((290, top, 700, 5), MINT)
        if self.mode == "reset":
            center(c, "Start a new build?", (640, 270 + round(8 * (1 - phase))), 20, SUN, True)
            wrap(
                c,
                self.panel_error
                or (
                    "Your board is already empty. Choose Examples to try a working circuit."
                    if self.empty
                    else "Start with an empty board. You can reopen this build from Recent, even after closing the game."
                ),
                (359, 320, 560, 82),
                18,
                RED if self.panel_error else WHITE,
            )
            clear = self.reset_clear_focused
            c.button(RESET_CLEAR, "Clear Sandbox [Enter]" if clear else "Clear Sandbox",
                     self.replace_board, GOLD, INK)
            c.button(RESET_CANCEL, "Cancel [Esc]" if clear else "Cancel [Enter / Esc]", self.back)
            focus = RESET_CLEAR if clear else RESET_CANCEL
            pg.draw.rect(c.screen, GOLD, focus.inflate(6, 6), 2, border_radius=4)
            mark = round(c.menu.slide(c, "reset focus", focus.centery))
            c.box((focus.left - 12, mark - 9, 5, 18), GOLD)
            center(c, "Arrow keys or Tab to choose", (640, 560), 15, FOAM)
        else:
            center(c, "Try a circuit", (640, top + 42), 21, SUN, True)
            if not self.empty and not self.panel_error:
                center(c, "Your current build will be saved in Recent.", (640, top + 69), 16, FOAM)
            example = tuple(EXAMPLES.values())[self.example_index]
            wrap(
                c,
                self.panel_error or example[-1],
                (325, top + 88, 630, 49),
                16,
                RED if self.panel_error else WHITE,
                gap=2,
                dialogue=True,
            )
            center(c, "Up / Down to choose   ·   Enter to open", (640, top + 141), 16, FOAM)
            mark = round(c.menu.slide(c, "example", top + 185 + 68 * self.example_index))
            c.box((632, mark - 13, 6, 26), SUN)
            for i, (name, (keys, _, _, _)) in enumerate(EXAMPLES.items()):
                rect = example_row(top, i)
                y = rect.centery
                for j, key in enumerate(keys):
                    image = pixel_part(CATALOG[key])
                    row, col = divmod(j, 4) if len(keys) > 5 else (0, j)
                    dy = 28 * row - 14 if len(keys) > 5 else 0
                    x = 355 + col * 58 + round(12 * (1 - phase))
                    c.screen.blit(image, image.get_rect(center=(x, y + dy)))
                selected = i == self.example_index
                if selected:
                    pg.draw.rect(c.screen, SUN, rect.inflate(8, 11), 2)
                c.button(
                    rect, name, partial(self.replace_board, name),
                    MINT if selected else TILE, INK if selected else WHITE, picture="play",
                )
            c.button((514, top + height - 78, 252, 44), "Cancel   [Esc]", self.back)
