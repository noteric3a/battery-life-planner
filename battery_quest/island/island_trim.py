"""Let players compare one shorter route on their own working board."""

from collections import defaultdict
from copy import copy
from dataclasses import dataclass
from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, MUTED, TILE, WHITE
from battery_quest.common.wiring import Connections, normalized_wire, strip
from battery_quest.island import island_board as board
from battery_quest.island.fixtures import fixture_name
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, stars, wrap
from battery_quest.island.island_circuit import score
from battery_quest.island.island_gauges import instrument, measurement
from battery_quest.island.island_parts import draw_live_part, ordered_lamps
from battery_quest.island.island_trials import experiment_key

PREVIEW = pg.Rect(423, 408, 434, 43)
BEFORE = pg.Rect(32, 88, 225, 46)
AFTER = pg.Rect(272, 88, 225, 46)
PREV = pg.Rect(674, 88, 46, 46)
NEXT = pg.Rect(862, 88, 46, 46)
USE = pg.Rect(940, 647, 322, 50)
BACK = pg.Rect(940, 712, 322, 51)
COMPARE_TIME = .22


@dataclass(frozen=True)
class Shortcut:
    """Remove a redundant jumper or join two legs of an unused junction."""

    removed: tuple
    reason: str
    replacement: tuple | None = None
    shared: tuple = ()

    def apply(self, wires):
        """Keep the first wire's position and color when shortening a detour."""
        result = {}
        for wire, color in wires.items():
            if wire not in self.removed:
                result[wire] = color
            elif self.replacement and wire == self.removed[0]:
                result[self.replacement] = color
        return result


def candidates(circuit):
    """Prefer a single redundant wire to a reroute. Never move an occupied terminal."""
    links = Connections()
    branches = defaultdict(list)
    loops = []
    for wire in circuit.wires:
        a, b = wire
        left, right = strip(a), strip(b)
        if left == right:
            name = "rail" if left[0] == "bus" else "strip"
            reason = f"The metal {name} under these holes already connects them. You can remove this wire."
            yield Shortcut((wire,), reason, shared=wire)
        elif links.root(left) == links.root(right):
            loops.append(wire)
        else:
            links.join(left, right)
        branches[left].append((wire, b))
        branches[right].append((wire, a))
    for wire in reversed(loops):
        yield Shortcut((wire,), "Another path already connects both ends. This wire closes an extra loop.")

    occupied = {strip(h) for h in circuit.pins.values()}
    for junction, legs in branches.items():
        if junction not in occupied and len(legs) == 1:
            name = "rail" if junction[0] == "bus" else "strip"
            yield Shortcut((legs[0][0],), f"One end stops on an unused {name}. No part needs that branch.")
    for junction, legs in branches.items():
        if junction not in occupied and len(legs) == 2:
            (first, a), (second, b) = legs
            if first != second and strip(a) != strip(b):
                direct = normalized_wire(a, b)
                if direct not in circuit.wires:
                    x, y = (next(h for h in w if strip(h) == junction) for w in (first, second))
                    name = "rail" if junction[0] == "bus" else "strip"
                    reason = f"Both wires use the same metal {name}. One wire can join the far ends directly."
                    yield Shortcut((first, second), reason, direct, (x, y))


def shorter_route(g):
    """Verify the whole circuit, including inactive inputs, supply pins and stored trials."""
    key = experiment_key(g.circuit)
    if key is None or not g.ready or len(g.wires) <= g.circuit.effective_par:
        return
    for edit in candidates(g.circuit):
        wires = edit.apply(g.wires)
        trial = g.evaluate_wiring(wires)
        if experiment_key(trial) == key:
            return WireReview(g, edit, wires, trial)


class WireReview:
    """Compare the working circuit and one optional, undoable change at full board scale."""

    def __init__(self, game, edit, wires, circuit):
        self.game = game
        self.edit = edit
        self.wires = wires
        self.circuit = circuit
        self.pages = sorted({h[1] for wire in edit.removed for h in wire})
        new = edit.replacement
        released = tuple({h for w in edit.removed for h in w if not new or h not in new})
        # A same-strip wire covers the metal. Reveal that link once the wire is gone.
        self.before_focus = board.WireFocus(edit.removed, shared=edit.shared if new else ())
        self.after_focus = board.WireFocus((new,) if new else (), released, () if new else edit.shared)

    def open(self):
        g = self.game
        if g.mode != "confirm" or g.wire_review is not self:
            return
        self.page = g.page if g.page in self.pages else self.pages[0]
        self.after = False
        self.changed_at = -1
        g.mode = "trim"
        g.c.targets.clear()

    def close(self):
        self.game.mode = "confirm"
        self.game.c.targets.clear()

    def choose(self, after):
        if self.after != after:
            self.after = after
            self.changed_at = self.game.time

    def turn(self, direction):
        self.page = self.pages[(self.pages.index(self.page) + direction) % len(self.pages)]

    def use(self):
        """Make a single board edit. The player still finishes with the regular check."""
        g = self.game
        if g.mode != "trim" or g.wire_review is not self:
            return
        g.record()
        g.return_to_board()
        g.reset_tools()
        g.wires = self.wires.copy()
        g.update()
        g.row_release = True
        g.pointer = g.view.cursor = (-1, -1)
        left = len(g.wires) - g.circuit.effective_par
        goal = f"{left} more to reach the target." if left else "Target reached!"
        g.message = f"Saved one wire. {goal} Choose {g.check_caption} or Undo."

    def key(self, key):
        if key == pg.K_ESCAPE:
            self.close()
        elif key in (pg.K_1, pg.K_2):
            after = key == pg.K_2
            self.game.c.press((AFTER if after else BEFORE).center)
            self.choose(after)
        elif key in (pg.K_LEFT, pg.K_RIGHT):
            self.turn(1 if key == pg.K_RIGHT else -1)
        elif key == pg.K_u:
            self.use()

    def draw(self):
        g = self.game
        c = g.c
        c.board_buttons = True
        preview = copy(g)
        preview.page = self.page
        preview.pointer = (-1, -1)
        if self.after:
            preview.wires, preview.circuit = self.wires, self.circuit
        focus = self.after_focus if self.after else self.before_focus
        phase = (g.time - self.changed_at) / COMPARE_TIME
        if not c.reduced_motion and 0 <= phase < 1:
            previous = g.wires if self.after else self.wires
            old_paths = board.wire_paths(g.level.modules, g.slots, self.page, previous)
            focus = focus._replace(
                retractions=tuple(path for wire, path in old_paths.items() if wire not in preview.wires),
                glints=tuple(path for wire, path in board.paths(preview).items() if wire not in previous),
                phase=phase,
            )
        board.draw_board(preview, (), inventory_hover=False, wire_focus=focus)
        c.targets.clear()
        self.draw_header(c)
        self.draw_connections(c, preview, focus)
        self.draw_result(c, preview)

    def draw_header(self, c):
        g = self.game
        c.text("Save a wire", 23, 29, 22, SUN, True)
        c.text(g.level.title, 328, 27, 20, WHITE, width=364)
        center(c, "Free preview", (815, 39), 18, MINT)
        c.box((18, 74, 905, 74), SEA, EDGE)
        for after, rect, name, count in ((False, BEFORE, "Now", len(g.wires)), (True, AFTER, "After", len(self.wires))):
            active = self.after == after
            c.button(rect, f"{name} [{int(after) + 1}]    •    {count} wires", partial(self.choose, after),
                     (MINT if after else GOLD) if active else TILE, INK if active else WHITE)
        center(c, f"Board {self.page + 1} / {g.pages}", (791, 111), 17, FOAM)
        if len(self.pages) > 1:
            center(c, "←  Boards  →", (587, 111), 16, MUTED)
            c.button(PREV, "<", partial(self.turn, -1))
            c.button(NEXT, ">", partial(self.turn, 1))

    def draw_connections(self, c, preview, focus):
        marked = focus.highlight
        c.box((18, 624, 905, 139), SEA, EDGE)
        caption = "New wire" if self.after else "Wires to replace" if self.edit.replacement else "Wire to remove"
        if not marked:
            caption = "Wire removed"
        elif self.after and all(h[1] != self.page for h in marked[0]):
            caption = "New wire on " + " and ".join(f"B{p+1}" for p in sorted({h[1] for h in marked[0]}))
        c.text(caption, 40, 645, 19, MINT if self.after else GOLD)
        if focus.shared and focus.shared[0] != focus.shared[1] and focus.shared[0][1] == self.page:
            ink = MINT if self.after else GOLD
            for x in (273, 283, 293):
                c.box((x, 654, 5, 5), ink)
            c.text("Inside the board", 309, 646, 16, ink)
        elif any(h[1] == self.page for h in focus.released):
            pg.draw.circle(c.screen, MINT, (287, 656), 7, 3)
            c.text("Former wire ends", 309, 646, 16, MINT)
        wrap(c, self.edit.reason, (40, 680, 462, 70), 17)
        for index, wire in enumerate(marked or self.edit.removed):
            y = 693 + (2 * index + 1 - max(1, len(marked))) * 25
            c.box((522, y - 21, 381, 42), DEEP)
            for h, x in zip(wire, (608, 818), strict=True):
                address = board.address(h)
                if strip(h)[0] == "bus":
                    address += f"   #{h[2] + 1}"
                center(c, address, (x, y), 15, FOAM if h[1] == self.page else MUTED)
            color = board.wire_color(preview if marked else self.game, wire)
            pg.draw.line(c.screen, color, (694, y), (730, y), 5)
            for x in (694, 730):
                pg.draw.circle(c.screen, WHITE, (x, y), 6)
                pg.draw.circle(c.screen, color, (x, y), 4)

    def draw_result(self, c, preview):
        g = self.game
        c.box((940, 16, 322, 617), SEA, EDGE)
        target = self.circuit.effective_par
        center(c, f"Target   {target} wires", (1101, 56), 17, SUN, True)
        for index, wires in enumerate((g.wires, self.wires)):
            y = 116 + index * 80
            active = self.after == bool(index)
            c.box((954, y - 34, 294, 68), DEEP, (MINT if index else GOLD) if active else EDGE)
            c.text(("Now", "After")[index], 972, y - 23, 16, WHITE)
            c.text(f"{len(wires)} wires", 972, y + 2, 17, FOAM)
            if g.number:
                stars(c, 1162, y - 2, 21, score(len(wires), target, g.hints))
            else:
                center(c, "Practice", (1162, y), 17, MINT)
        center(c, "Same connections", (1101, 283), 16, MINT, True)
        lamps = ordered_lamps(g.level)
        if lamps:
            for i, lamp in enumerate(lamps):
                y = 366 + (2 * i + 1 - len(lamps)) * 34
                pin = lamp.pins[0]
                on = preview.is_lit(pin)
                draw_live_part(c, lamp, (996, y), (on,))
                c.text(fixture_name(lamp), 1041, y - 22, 16)
                c.text("   ".join(lamp.pins), 1041, y + 3, 15, FOAM)
                center(c, "ON" if on else "OFF", (1210, y), 15, MINT if on else MUTED, True)
        else:
            instrument(c, (956, 325, 290, 108 if g.number == 5 else 64), *measurement(preview))
        more = len(self.wires) - target
        note = "All pins keep their connections. Your checks and readings carry over."
        if more:
            note += f" Save {more} more wire{'s' if more != 1 else ''} to reach the target."
        wrap(c, note, (964, 455, 274, 112), 17)
        center(c, "Undo restores your wires.", (1101, 594), 16, FOAM)
        if g.hints:
            center(c, f"Paid hints   {g.hints}", (1101, 250), 15, SUN)
        c.button(USE, "Use this change   [U]", self.use, MINT, INK)
        c.button(BACK, "Back without changes   [Esc]", self.close)
