"""Reversible breadboard edits, selection commands and local clipboard."""

from copy import deepcopy

import pygame as pg

from battery_quest.common.branches import DISCRETE
from battery_quest.common.console import GOLD, INK, PANEL, WHITE
from battery_quest.common.wiring import (
    COLUMNS,
    PITCH_ROW,
    ROWS,
    Nets,
    art_of,
    dimensions,
    normalized_wire,
    pin_end,
    pins,
    strip,
)
from battery_quest.planner.breadboard import place


class Edits:
    """Track board revisions so the player can undo or redo edits."""

    def __init__(self, app):
        """Set up the undo stacks, part clipboard and pending edit modes."""
        self.app = app
        self.past, self.future = [], []
        self.clipboard = None
        self.menu = self.replacing = None
        self.join_mode = None
        self.box_mode = False

    @property
    def board(self):
        """Resolve the active board even after an undo replaces the project."""
        return self.app.board

    @property
    def bench(self):
        """Get the current workbench view for selection and layout updates."""
        return self.app.bench

    def snapshot(self):
        """Copy the design, supply, target and view state for later restoration."""
        return deepcopy(
            (self.board, self.app.supply, self.app.target, self.bench.page, self.bench.refs())
        )

    def checkpoint(self):
        """Save the pre-edit state and invalidate the previous redo path."""
        self.past.append(self.snapshot())
        self.future.clear()
        self.app.error = ""

    def history(self, redo=False):
        """Move a design snapshot between the undo and redo stacks."""
        src, dest = (self.future, self.past) if redo else (self.past, self.future)
        if not src:
            self.app.notice = "No more edits to restore."
            return
        dest.append(self.snapshot())
        board, self.app.supply, self.app.target, page, refs = src.pop()
        self.app.set_board(board, "Edit restored.")
        self.bench.page_to(page)
        self.bench.select(refs)
        if refs:
            area = self.bench.rect(next(iter(sorted(refs))))
            self.bench.camera.move(
                area.centerx - self.bench.camera.crop.centerx,
                area.centery - self.bench.camera.crop.centery,
                self.bench.area,
            )
        self.menu = self.replacing = None
        self.join_mode = None
        self.box_mode = False
        self.app.error = ""

    def copy(self, cut=False):
        """Capture selected parts and their internal leads, optionally cutting them."""
        refs = self.bench.refs()
        if not refs:
            return
        layout = self.board.wiring
        parts = [
            (r, deepcopy(self.board[r]), layout.positions[r], layout.turns.get(r, 0)) for r in sorted(refs)
        ]
        wires = {w: layout.colors.get(w) for w in layout.wires if all(e[0] == "pin" and e[1] in refs for e in w)}
        self.clipboard = parts, wires
        if cut:
            self.delete()
        self.app.notice = f"{len(parts)} copied. Right-click the board to paste."

    def paste(self):
        """Search nearby positions for the group before allocating a wider page."""
        if not self.clipboard:
            return
        parts, wires = self.clipboard
        layout = self.board.wiring
        # Translate the whole group together. A fresh page always fits its original layout.
        width = max(layout.columns(self.bench.page), max(p[2][1] for p in parts) + 1)
        spots = sorted(
            ((dx, dy) for dx in range(-width + 1, width) for dy in range(-9, 10)),
            key=lambda shift: abs(shift[0]) + abs(shift[1]),
        )
        for page in range(
            self.bench.page, max([self.bench.page, *(p[0] for p in layout.positions.values())]) + 2
        ):
            for dx, dy in spots:
                positions = [(page, pos[1] + dx, pos[2] + dy) for _, _, pos, _ in parts]
                if self.group_fits(parts, positions):
                    self.paste_at(parts, positions, wires)
                    return
        # A copied group can be wider than a fresh board. Preserve its original pitch.
        start = min(p[2][1] for p in parts)
        end = max(pos[1] + dimensions(art_of(socket), turns)[0] for _, socket, pos, turns in parts)
        page = max([self.bench.page, *(p[0] for p in layout.positions.values()), *layout.widths]) + 1
        positions = [(page, col - start, row) for _, _, (_, col, row), _ in parts]
        self.paste_at(parts, positions, wires, ((end - start + COLUMNS - 1) // COLUMNS) * COLUMNS)

    def group_fits(self, parts, positions):
        """Check clearances and preserve physical spacing across the center trench."""
        # Translate by physical pitch to preserve spacing across the center trench.
        if any(not 0 <= p[2] < len(ROWS) for p in positions):
            return False
        steps = {PITCH_ROW[new[2]] - PITCH_ROW[old[2]] for (_, _, old, _), new in zip(parts, positions)}
        return len(steps) == 1 and all(
            self.board.wiring.fits(self.board, art_of(s), new, turns=t)
            for (_, s, _, t), new in zip(parts, positions)
        )

    def paste_at(self, parts, positions, wires, width=None):
        """Duplicate the parts and remap colored jumpers to their new references."""
        self.checkpoint()
        layout, refs = self.board.wiring, {}
        if width:
            layout.widths[positions[0][0]] = width
        for (old, socket, _, turns), pos in zip(parts, positions):
            ref = place(self.board, socket.label, socket.profile)
            self.board[ref] = deepcopy(socket)
            refs[old] = ref
            layout.positions[ref] = pos
            layout.turns[ref] = turns
        for (a, b), color in wires.items():
            wire = normalized_wire(pin_end(refs[a[1]], a[2]), pin_end(refs[b[1]], b[2]))
            layout.wires.add(wire)
            layout.paint(wire, color)
        self.bench.page_to(positions[0][0])
        self.bench.select(refs.values())
        self.bench.refresh()
        self.app.notice = f"Pasted {len(parts)} components."

    def delete(self):
        """Remove a selected wire or the selected parts and their attached leads."""
        if self.bench.selected_wire:
            self.bench.remove_wire(self.bench.selected_wire)
            return
        refs = self.bench.refs()
        if not refs:
            return
        self.checkpoint()
        for ref in refs:
            self.board.wiring.forget(ref)
            del self.board[ref]
        self.bench.cancel()
        self.bench.select([])
        self.bench.refresh()
        self.app.notice = f"Deleted {len(refs)} components. Ctrl+Z restores them."

    def replace(self, name):
        """Swap a part for the chosen catalog item after checking clearance."""
        ref, self.replacing = self.replacing, None
        if ref not in self.board:
            return
        self.checkpoint()
        self.board.wiring.disconnect("pin", ref)
        # Jumpers terminated at the occupied contact also belong to this footprint.
        occupied = {h for end, h in self.bench.pad_holes.items() if end[1] == ref}
        self.board.wiring.remove_wires(w for w in self.board.wiring.wires if not occupied.isdisjoint(w))
        self.app.change_footprint(ref, self.app.catalog[name].art)
        self.board[ref].label, self.board[ref].profile = name, self.app.catalog[name]
        self.bench.select([ref])
        self.bench.refresh()
        self.app.notice = f"Replaced {ref} with {name}. Reconnect its pins."

    def rotate(self):
        """Turn the selection in place if the new footprints fit."""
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
                self.app.notice = f"No rotation fits at {ref}. Make space first."
                return
            layout.turns[ref] = target
        rotated, layout.turns = layout.turns, turns
        self.checkpoint()
        layout.turns = rotated
        self.bench.refresh()
        self.app.notice = "Rotated in place. Pin jumpers follow their pins."

    def arm_join(self, mode, ref):
        """Remember the first part for a series or parallel connection."""
        self.join_mode = mode, ref
        self.app.notice = f"{mode.title()} from {ref} · click the other two-terminal part. Esc cancels."

    def finish_join(self, target):
        """Connect the second part using the requested terminal arrangement."""
        mode, ref = self.join_mode
        self.join_mode = None
        if ref == target or len(pins(art_of(self.board[target]))) != 2:
            self.app.notice = "Choose two different two-terminal parts."
            return
        if mode == "series" and art_of(self.board[target]) not in DISCRETE:
            self.app.notice = "Choose a resistor or a discrete LED for the series branch."
            return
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
            self.app.notice = (
                "These contacts would short a supply. Move the leads to separate strips first."
            )
            return
        if mode == "series" and nets.root(b) in {nets.root(a), nets.root(d), nets.ground}:
            self.app.notice = (
                "The series midpoint is already tied to an outer terminal. Move it to a free strip."
            )
            return
        self.checkpoint()
        self.board.wiring = draft
        self.bench.refresh()
        self.app.notice = f"{ref} and {target} wired in {mode}. Check the outer terminals and run the test."

    def context(self, pos, end, wire):
        """Build the editing menu for the clicked component, wire or board area."""
        self.bench.drag = self.bench.armed = self.bench.pending = None
        part = end[1] if end and end[0] in ("pin", "body") else None
        actions = [("Box select", self.arm_box)]
        if wire and not part:
            self.bench.selected_wire = wire
            actions = [("Remove wire", self.delete)]
        if part and part not in self.bench.refs():
            self.bench.select([part])
        if part:
            actions = [("Copy", self.copy), ("Cut", lambda: self.copy(True)), ("Delete", self.delete)]
        single = part and len(self.bench.refs()) == 1
        if single and len(pins(art_of(self.board[part]))) == 2:
            if art_of(self.board[part]) in DISCRETE:
                actions.append(("Wire in series…", lambda: self.arm_join("series", part)))
            actions.append(("Wire in parallel…", lambda: self.arm_join("parallel", part)))
        if single:
            actions.append(("Replace…", lambda: self.arm_replace(part)))
        if wire and part:
            actions.append(("Remove wire", lambda: self.bench.remove_wire(wire)))
        if wire:
            actions.append(("Change color", lambda: self.select_wire(wire)))
        if self.clipboard:
            actions.append(("Paste", self.paste))
        self.menu = (pos, actions)
        canvas = self.app.canvas
        canvas.targets.clear()
        self.draw_menu(canvas)

    def select_wire(self, wire):
        """Target a jumper for recoloring with the palette."""
        self.bench.selected_wire = wire
        self.app.notice = "Choose a color in the wire palette below the board."

    def arm_replace(self, ref):
        """Make the next library choice replace this component."""
        self.replacing = ref
        self.app.notice = f"Choose a replacement for {ref} from the component library. Esc cancels."

    def arm_box(self):
        """Start rectangle selection on the next board drag."""
        self.box_mode = True
        self.bench.cancel()
        self.app.notice = "Drag a rectangle around the components you want to select."

    def draw_menu(self, c):
        """Keep the context menu inside the window and register each action."""
        pos, actions = self.menu
        rect = pg.Rect(pos, (150, len(actions) * 34 + 8))
        rect.clamp_ip(c.screen.get_rect())
        c.box(rect, PANEL, GOLD)
        for i, (title, action) in enumerate(actions):
            c.button((rect.x + 4, rect.y + 4 + i * 34, 142, 30), title, action, INK, WHITE)
