"""Reversible breadboard edits, selection commands and local clipboard."""

from copy import deepcopy
from dataclasses import dataclass

from battery_quest.common.branches import DISCRETE
from battery_quest.common.wiring import (
    Nets,
    art_of,
    normalized_wire,
    pin_end,
    pins,
    strip,
)
from battery_quest.workbench.dialogs import field_text
from battery_quest.workbench.edit_menu import EditMenu
from battery_quest.workbench.join_preview import JoinPreview
from battery_quest.workbench.part_clipboard import PartClipboard
from battery_quest.workbench.save_status import ProjectResult
from battery_quest.workbench.swap_preview import SwapPreview


@dataclass(frozen=True)
class MoveViews:
    """Keep both views of a cross-board part move through Undo and Redo."""

    ref: str
    view: tuple
    reverse_view: tuple


class Edits:
    """Track board revisions so the player can undo or redo edits."""

    def __init__(self, app):
        """Set up the undo stacks, part clipboard and pending edit modes."""
        self.app = app
        self.past, self.future = [], []
        self.history_result = None
        self.clipboard = None
        self.menu = self.swap = None
        self.actions = EditMenu()
        self.join_mode = None
        self.box_mode = False

    @property
    def replacing(self):
        return self.swap.ref if self.swap else None

    @property
    def board(self):
        """Resolve the active board even after an undo replaces the project."""
        return self.app.board

    @property
    def bench(self):
        """Get the current workbench view for selection and layout updates."""
        return self.app.bench

    def snapshot(self, track_view=False, *, move=None):
        """Copy the design, supply, target and view state for later restoration."""
        camera = self.bench.camera
        if move:
            page, view = move.view
            refs = {move.ref}
        else:
            page, refs = self.bench.page, self.bench.refs()
            view = (camera.crop, camera.zoom) if track_view else None
        return deepcopy(
            (self.board, self.app.supply, self.app.target, page, refs, view, move)
        )

    def checkpoint(self, *, track_view=False, move=None):
        """Save the pre-edit state and invalidate the previous redo path."""
        self.past.append(self.snapshot(track_view, move=move))
        self.future.clear()
        self.app.error = ""

    def checkpoint_move(self, destination):
        """Save the pre-lift and just-placed views of the selected part."""
        b = self.bench
        placement = b.placement
        origin = placement.original_page, placement.origin_view(b)
        landing = destination, (b.camera.crop, b.camera.zoom)
        self.checkpoint(move=MoveViews(placement.ref, origin, landing))

    @property
    def pending(self):
        """A gesture has no history entry until its part or jumper is placed."""
        b = self.bench
        return bool(b.pending or b.armed or b.drag or b.box_start)

    def undo_or_cancel(self):
        if self.pending:
            self.bench.cancel()
            self.app.notice = "Placement cancelled. Your circuit is unchanged."
        else:
            self.history()

    def load_history_result(self, board, action):
        """Name restored load settings for the editor's full or narrow footer."""
        if self.board.keys() != board.keys() or self.board.wiring != board.wiring:
            return None
        edited = [ref for ref in board if self.board[ref] != board[ref]]
        if len(edited) != 1:
            return None
        ref, = edited
        previous, restored = self.board[ref], board[ref]
        old, new = previous.profile, restored.profile
        if not old or not new or old == new or art_of(previous) != art_of(restored):
            return None
        rail = "Wired rail voltage" if new.rail_v is None else f"{field_text(new.rail_v)} V rail"
        changes = (
            (old.active_ma, new.active_ma, f"{field_text(new.active_ma)} mA active", "Active current"),
            (old.sleep_ma, new.sleep_ma, f"{field_text(new.sleep_ma)} mA sleep", "Sleep current"),
            (old.duty, new.duty, f"{field_text(100 * new.duty)}% active time", "Duty"),
            (old.rail_v, new.rail_v, rail, "Rail voltage"),
        )
        changed = [(value, name) for before, after, value, name in changes if before != after]
        if not changed:
            return None
        detail = " · ".join([ref, *(value for value, _ in changed)])
        compact = " · ".join([ref, *(name for _, name in changed)])
        return ProjectResult(action, detail, action.lower(), False, self.app.canvas.animation_time, compact)

    def history(self, redo=False):
        """Move a design snapshot between the undo and redo stacks."""
        app = self.app
        file_result = app.file_result
        warning = file_result and file_result.failed and file_result.visible(app)
        src, dest = (self.future, self.past) if redo else (self.past, self.future)
        if not src:
            if not warning:
                app.notice = "No more edits to restore."
            return
        board, supply, target, page, refs, view, move = src.pop()
        reverse = MoveViews(move.ref, move.reverse_view, move.view) if move else None
        dest.append(self.snapshot(track_view=view is not None, move=reverse))
        action = "Redo" if redo else "Undo"
        self.history_result = self.load_history_result(board, action)
        notice = self.history_result.message if self.history_result else f"{action} complete."
        if warning:
            notice = file_result.message
        app.supply, app.target = supply, target
        previous = self.bench
        app.set_board(board, notice)
        self.bench.motion = previous.motion
        self.bench.page_to(page)
        self.bench.select(refs)
        if self.app.planner and (view or previous.panels == self.bench.panels):
            self.bench.camera = previous.camera
            if view:
                self.bench.camera.crop, self.bench.camera.zoom = view
            self.bench.camera.pan_start = self.bench.camera.pan_button = None
            self.bench.ink = previous.ink
            self.bench.move_pointer((-100, -100) if view else previous.pointer)
            self.bench.cursor = previous.cursor
            self.bench.cursor.validate(self.bench, keep_in_view=move is not None)
        elif refs:
            area = self.bench.rect(next(iter(sorted(refs))))
            self.bench.camera.move(
                area.centerx - self.bench.camera.crop.centerx,
                area.centery - self.bench.camera.crop.centery,
                self.bench.area,
            )
        self.menu = self.swap = None
        self.join_mode = None
        self.box_mode = False
        self.app.error = ""

    def copy(self, cut=False):
        """Capture selected parts and their internal leads, optionally cutting them."""
        refs = self.bench.refs()
        if not refs:
            self.app.notice = "Select a part first. Tab selects a part on the big board."
            return
        self.clipboard = PartClipboard.capture(self.bench, refs)
        if self.bench.viewport.collidepoint(self.bench.pointer):
            self.bench.move_pointer((-100, -100))
        if cut:
            self.delete()
        else:
            self.bench.motion.copy(self.bench, refs)
        verb = "Cut" if cut else "Copied"
        self.app.notice = f"{verb} {self.clipboard.summary}. Choose Paste or press Ctrl+V."

    @property
    def clipboard_busy(self):
        return bool(self.pending or self.bench.camera.pan_button or self.swap or self.box_mode or self.join_mode)

    def paste(self):
        """Place a separate copy and restore the previous view on Undo."""
        if self.clipboard_busy:
            self.app.notice = "Finish this edit or press Esc before using the clipboard."
            return
        if not self.clipboard:
            self.app.notice = "Select a part and press Ctrl+C to copy it first."
            return
        self.checkpoint(track_view=True)
        self.clipboard.install(self.bench)
        self.app.notice = f"Pasted {self.clipboard.summary} on Board {self.bench.page + 1}. Ctrl+Z undoes the paste."
        if self.app.planner:
            self.app.planner.library.index = None

    def delete(self):
        """Remove a selected wire or the selected parts and their attached leads."""
        if self.bench.selected_wire:
            self.bench.remove_wire(self.bench.selected_wire)
            return
        refs = self.bench.refs()
        if not refs:
            self.app.notice = "Select a part or wire to delete."
            return
        self.checkpoint()
        for ref in refs:
            self.board.wiring.forget(ref)
            del self.board[ref]
        self.bench.cancel()
        self.bench.select([])
        self.bench.refresh()
        self.app.notice = f"Deleted {len(refs)} components. Ctrl+Z restores them."

    def replace(self):
        """Commit the exact footprint and jumper list shown in the preview."""
        preview = self.swap
        if not preview or not preview.name or preview.ref not in self.board:
            return
        preview.close(self)
        preview.install(self)

    def rotate(self):
        """Turn the selection in place if the new footprints fit."""
        if self.bench.armed:
            self.bench.placement.rotate(self.bench)
            return
        refs = self.bench.refs()
        if not refs:
            self.app.notice = "Select a component to rotate."
            return
        layout = self.board.wiring
        turns = dict(layout.turns)
        for ref in sorted(refs):
            start = layout.turns.get(ref, 0)
            art, pos = art_of(self.board[ref]), layout.positions[ref]
            options = [(start + i) % 4 for i in (1, 2, 3)]
            target = next((t for t in options if layout.fits(self.board, art, pos, ref, t)), None)
            if target is None:
                layout.turns = turns
                self.bench.motion.rejected = self.bench.rect(ref)
                self.app.notice = f"No rotation fits at {ref}. Make space first."
                return
            layout.turns[ref] = target
        rotated, layout.turns = layout.turns, turns
        self.checkpoint()
        layout.turns = rotated
        self.bench.refresh()
        self.app.notice = "Rotated in place. Pin jumpers follow their pins."

    def arm_join(self, mode, ref):
        """Preview the link without adding an undo point or touching any leads."""
        preview = JoinPreview(self, mode, ref)
        if not preview.target:
            other = "resistor or LED" if mode == "series" else "two-terminal part"
            self.app.notice = f"Add another {other} to wire in {mode} with {ref}."
            return
        self.join_mode = preview
        if self.app.planner:
            self.app.planner.dock(self.app, False)
            self.app.canvas.targets.clear()
            preview.focus(self)
        else:
            self.app.notice = f"{mode.title()} from {ref} · click the other two-terminal part. Esc cancels."

    def plan_join(self, mode, ref, target):
        """Use the same electrical check for the proposed and committed layout."""
        if (ref not in self.board or target not in self.board or ref == target
                or len(pins(art_of(self.board[target]))) != 2):
            return None, "Choose two different two-terminal parts."
        if mode == "series" and art_of(self.board[target]) not in DISCRETE:
            return None, "Choose a resistor or a discrete LED for the series branch."
        layout = self.board.wiring
        a, b = [pin_end(ref, p.key) for p in pins(art_of(self.board[ref]))]
        c, d = [pin_end(target, p.key) for p in pins(art_of(self.board[target]))]
        draft = deepcopy(layout)
        links = [(a, c), (b, d)]
        if mode == "series":
            links = [(b, c)]
            # Transfer the upstream return leads to the tail of the chain.
            old = [(e, draft.colors.get(w)) for w in draft.wires if b in w for e in w if e not in (b, c, d)]
            draft.remove_wires(w for w in draft.wires if b in w or c in w)
            for e, color in old:
                wire = normalized_wire(d, e)
                draft.wires.add(wire)
                draft.paint(wire, color)
        for first, second in links:
            if strip(self.bench.end_hole(first)) != strip(self.bench.end_hole(second)):
                draft.wires.add(normalized_wire(first, second))
        nets = Nets(self.board, draft, self.app.supply.rail_v)
        if nets.shorted or nets.parallel_sources:
            return draft, "These contacts would short a supply. Move the leads to separate strips first."
        if mode == "series" and nets.root(b) in {nets.root(a), nets.root(d), nets.ground}:
            return draft, "The series midpoint is already tied to an outer terminal. Move it to a free strip."
        if draft.wires == layout.wires:
            return draft, "These contacts are already linked. Choose another part or press Esc."
        return draft, ""

    def finish_join(self, target):
        """Commit the whole branch as one reversible operation."""
        if not self.join_mode:
            return
        mode, ref = self.join_mode.mode, self.join_mode.source
        draft, issue = self.plan_join(mode, ref, target)
        if issue:
            self.app.notice = issue
            if self.app.planner and target in self.board:
                self.bench.motion.rejected = self.bench.rect(target)
            else:
                self.join_mode = None
            return
        preview, self.join_mode = self.join_mode, None
        self.app.canvas.targets.clear()
        self.checkpoint()
        self.board.wiring = draft
        self.bench.refresh()
        if self.app.planner:
            preview.pulse(self, target)
        self.app.notice = f"{ref} and {target} wired in {mode}. Check the outer terminals and run the test."

    def context(self, pos, end, wire):
        """Build the editing menu for the clicked component, wire or board area."""
        self.bench.drag = self.bench.armed = self.bench.pending = None
        self.bench.placement.reset()
        self.bench.cursor.clear()
        self.join_mode = self.swap = None
        self.box_mode = False
        part = end[1] if end and end[0] in ("pin", "body") else None
        actions = [("Box select", self.arm_box)]
        if wire and not part:
            self.bench.select([])
            self.bench.selected_wire = wire
            actions = []
        if part and part not in self.bench.refs():
            self.bench.select([part])
        single = part and len(self.bench.refs()) == 1
        if part:
            self.bench.selected_wire = None
            actions = []
            if single and self.app.planner:
                actions.append(("Move", lambda: self.bench.placement.move_part(self.bench, part)))
            actions.append(("Rotate", self.rotate))
            if single and self.app.planner:
                if self.app.planner.inspectable(self.bench):
                    actions.append(("Pins", lambda: self.app.inspect(part)))
                actions.append(("Edit load", lambda: self.app.dialogs.edit(self.app, part)))
            actions.append(("Copy", self.copy))
        if single and len(pins(art_of(self.board[part]))) == 2:
            if art_of(self.board[part]) in DISCRETE:
                actions.append(("Wire in series…", lambda: self.arm_join("series", part)))
            actions.append(("Wire in parallel…", lambda: self.arm_join("parallel", part)))
        if single:
            actions.append(("Replace…", lambda: self.arm_replace(part)))
        if wire:
            actions.append(("Change color", lambda: self.select_wire(wire)))
        if self.clipboard:
            actions.append(("Paste", self.paste))
        if wire:
            actions.append(("Remove wire", lambda: self.bench.remove_wire(wire)))
        if part:
            actions.extend([("Cut", lambda: self.copy(True)), ("Delete", self.delete)])
        self.menu = (pos, actions)
        self.actions.open(self, pos, part, wire)
        canvas = self.app.canvas
        canvas.targets.clear()
        self.draw_menu(canvas)

    def select_wire(self, wire):
        """Target a jumper for recoloring with the palette."""
        self.bench.selected_wire = wire
        if self.app.planner and not self.app.planner.panels:
            self.app.planner.open(self.app, "wire")
            self.app.notice = "Choose a new color for the selected wire."
        else:
            self.app.notice = "Choose a color in the wire palette below the board."

    def arm_replace(self, ref):
        """Keep the original component wired while browsing the library."""
        self.swap = SwapPreview(self, ref)

    def arm_box(self):
        """Start rectangle selection on the next board drag."""
        self.box_mode = True
        self.bench.cancel()
        self.app.notice = "Drag a rectangle around the components you want to select."

    def draw_menu(self, c):
        """Keep the context menu inside the window and register each action."""
        self.actions.draw(self, c)
