"""Place a draft or duplicate a group without changing its pitch or joining existing circuits."""

from collections import defaultdict
from copy import deepcopy
from dataclasses import dataclass
from itertools import pairwise

import pygame as pg

from battery_quest.common.wiring import (
    COLUMNS, PITCH_ROW, allowed_rows, art_of, dimensions, locations, normalized_wire, pin_end, strip,
)
from battery_quest.planner.breadboard import Socket, place


@dataclass
class PartGroup:
    """Install distinct parts on unoccupied strips as a single edit."""

    parts: list
    wires: dict

    @classmethod
    def draft(cls, b, name, profile):
        """Start the search at the player's view, even on a wide board."""
        center = b.camera.crop.center
        if b.panels:
            spot = b.snapped(profile.art, center, page=b.page)
        else:
            spot = (0, 0, allowed_rows(profile.art, 0)[0])
        return cls([(None, Socket(name, profile), spot, 0)], {})

    def shifted(self, dy):
        """Moving across the trench must neither split nor join copper strips."""
        rows, moved = [], {}
        for _, socket, pos, turns in self.parts:
            art = art_of(socket)
            step = PITCH_ROW[pos[2]] + dy
            if step not in PITCH_ROW:
                return
            row = PITCH_ROW.index(step)
            if row not in allowed_rows(art, turns):
                return
            rows.append(row)
            before = locations(art, pos, turns)
            after = locations(art, (0, pos[1], row), turns)
            for key, pad in before.items():
                src, dest = strip(pad), strip(after[key])[2:]
                if moved.setdefault(src, dest) != dest:
                    return
        used = set(moved.values())
        if len(used) == len(moved):
            return rows, used

    def destination(self, b):
        """Prefer a nearby, electrically separate spot before adding a board."""
        taken = defaultdict(set)
        obstacles = [b.rect(ref) for ref in b.layout.positions]
        for pad in b.pad_holes.values():
            taken[pad[1]].add(strip(pad)[2:])
        for wire in b.layout.wires:
            for a, z in pairwise(b.wire_path(wire)):
                obstacles.append(pg.Rect(a, (1, 1)).union(pg.Rect(z, (1, 1))))
            for end in wire:
                if end[0] == "hole" and strip(end)[0] == "strip":
                    taken[end[1]].add(strip(end)[2:])

        left = min(pos[1] for _, _, pos, _ in self.parts)
        right = max(pos[1] + dimensions(art_of(s), turns)[0] for _, s, pos, turns in self.parts)
        steps = range(-PITCH_ROW[-1], PITCH_ROW[-1] + 1)
        shifts = {dy: shift for dy in steps if (shift := self.shifted(dy))}
        # Keep a wired branch aligned with its original across the trench when
        # possible. A nearby free strip can put both sets of jumpers on one line.
        lateral = 2 if self.wires else 1
        for page in sorted(b.panels, key=lambda p: (p != b.page, p)):
            fallback = None
            columns = range(-left, b.layout.columns(page) - right + 1)
            options = ((dx, dy) for dx in columns for dy in shifts)
            for dx, dy in sorted(options, key=lambda d: lateral * abs(d[0]) + abs(d[1])):
                rows, used = shifts[dy]
                if not taken[page].isdisjoint((col + dx, half) for col, half in used):
                    continue
                spots = [(page, pos[1] + dx, row) for (_, _, pos, _), row in zip(self.parts, rows)]
                bodies = [b.part_rect(art_of(s), spot, t) for (_, s, _, t), spot in zip(self.parts, spots)]
                area = bodies[0].unionall(bodies[1:]).inflate(20, 20)
                clear = area.collidelist(obstacles) < 0
                if not clear and fallback:
                    continue
                if not all(b.layout.fits(b.board, art_of(s), spot, turns=t)
                           for (_, s, _, t), spot in zip(self.parts, spots)):
                    continue
                if clear:
                    return spots, None
                fallback = spots
            if fallback:
                return fallback, None
        width = ((right - left + COLUMNS - 1) // COLUMNS) * COLUMNS
        page = max(b.panels, default=-1) + 1
        shift = min(0, width - right)
        return [(page, col + shift, row) for _, _, (_, col, row), _ in self.parts], width

    def install(self, b):
        spots, width = self.destination(b)
        page = spots[0][0]
        if width:
            b.layout.panels.add(page)
            if width > COLUMNS:
                b.layout.widths[page] = width
        refs = {}
        for (old, socket, _, turns), pos in zip(self.parts, spots):
            ref = place(b.board, socket.label, socket.profile)
            b.board[ref] = deepcopy(socket)
            refs[old] = ref
            b.layout.positions[ref] = pos
            b.layout.turns[ref] = turns
        for (a, z), color in self.wires.items():
            wire = normalized_wire(pin_end(refs[a[1]], a[2]), pin_end(refs[z[1]], z[2]))
            b.layout.wires.add(wire)
            b.layout.paint(wire, color)
        if page != b.page or not b.panels:
            b.page_to(page)
        b.cursor.clear()
        b.select(refs.values())
        b.refresh()
        b.reveal_selection()
        b.motion.mark_landing(b)


@dataclass
class PartClipboard(PartGroup):
    copied_at: float

    @classmethod
    def capture(cls, bench, refs):
        layout = bench.layout
        parts = [(r, deepcopy(bench.board[r]), layout.positions[r], layout.turns.get(r, 0))
                 for r in sorted(refs)]
        wires = {w: layout.colors.get(w) for w in layout.wires
                 if all(e[0] == "pin" and e[1] in refs for e in w)}
        return cls(parts, wires, bench.app.canvas.animation_time)

    @property
    def count(self):
        return "1 part" if len(self.parts) == 1 else f"{len(self.parts)} parts"

    @property
    def summary(self):
        if not self.wires:
            return self.count
        leads = "1 wire" if len(self.wires) == 1 else f"{len(self.wires)} wires"
        return f"{self.count} + {leads}"
