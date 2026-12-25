"""Keep a gate inspection attached to the same physical chip across Guide and practice."""

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.island import island_board as board
from battery_quest.island.gate_display import SWITCHES
from battery_quest.island.island_parts import chip_label


PRACTICE = pg.Rect(521, 678, 212, 34)
SHEET = pg.Rect(776, 16, 147, 40)


def has_diagram(module):
    return module.enable or module.op in SWITCHES or module.label == "D flip-flop"


def pointed_part(g):
    """Resolve a shortcut on this event, even before the first hover frame."""
    i = board.part_at(g, g.pointer)
    if i is not None:
        return i, None
    contact = board.contact(g.pointer, g.page)
    if contact:
        for j, module in enumerate(g.level.modules):
            for pin in module.terminals:
                if g.pins.get(pin) == contact:
                    return j, pin
    return None, None


class GateFocus:
    """Remember the last deliberate hover while the pointer travels to a control."""

    def __init__(self):
        self.clear()

    def clear(self):
        self.index = self.module = self.pin = None
        self.pinned = False
        self.started = self.until = -1

    def target(self, g):
        i = self.index
        if (i is not None and g.can_inspect and not g.drag and not g.wire_marker
                and i < len(g.slots) and board.on_page(g.slots[i], g.page)
                and g.level.modules[i] is self.module and (self.pinned or g.time <= self.until)):
            return i

    def pin_open(self, g):
        """Keep the live diagram in the side panel through the resize."""
        if self.target(g) is not None:
            self.pinned = True
            self.until = g.time + 1.5

    def release_on_move(self, g, event):
        """Restore the ordinary monitor when the player moves to a reading or a new hole."""
        if event.type in (pg.WINDOWLEAVE, pg.WINDOWFOCUSLOST):
            self.clear()
        elif g.mode == "play" and self.pinned:
            if event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN):
                on_monitor = pg.Rect(930, 0, 350, g.input_y - 12).collidepoint(event.pos)
                if not (event.pos == (-1, -1) or on_monitor or board.BOARD.collidepoint(event.pos)):
                    return
            elif event.type != pg.MOUSEWHEEL:
                return
            self.pinned = False
            g.inspecting = None

    def follow(self, g):
        """A pointer at the old screen coordinate is not a hover on a different gate."""
        if not self.pinned:
            return False
        if self.target(g) is None:
            self.clear()
            return False
        g.inspecting, g.inspect_pin = self.index, self.pin
        g.inspect_until = g.time + .65
        self.until = g.time + 1.5
        return True

    def observe(self, g):
        i = g.inspected_gate
        if i is not None and not g.drag and not g.wire_marker:
            if self.index != i or self.module is not g.level.modules[i]:
                self.started = g.time
                self.index, self.module, self.pin = i, g.level.modules[i], None
            if g.inspect_pin:
                self.pin = g.inspect_pin
            self.until = g.time + 1.5
        elif not g.can_inspect or g.drag or g.wire_marker:
            self.clear()
        elif self.index is not None:
            if PRACTICE.collidepoint(g.pointer) or SHEET.collidepoint(g.pointer):
                self.until = g.time + 1.5
            elif self.target(g) is None:
                self.clear()

    def practice(self, g):
        i = self.target(g)
        if i is not None:
            self.pin_open(g)
            g.practice_gate(i)

    def shortcut(self, g, *, all_parts=False):
        """Resolve D on the current component before falling back to the Try button."""
        i, pin = pointed_part(g)
        if i is not None:
            if not (has_diagram(g.level.modules[i]) and g.can_inspect and not g.drag and not g.wire_marker):
                self.clear()
                return i if all_parts else None
            # A direct request has already confirmed the choice. Skip the hover delay.
            g.inspecting, g.inspect_pin = i, pin
            g.inspect_since = -1
            g.inspect_until = g.time + .65
            self.observe(g)
        return self.target(g)

    def draw(self, g):
        """Return the text width remaining beside the fixed practice key."""
        i = self.target(g)
        if i is None:
            return 704
        m = self.module
        label = f"Try {chip_label(m)} {m.pins[-1]} [D]"
        g.c.button(PRACTICE, label, lambda: self.practice(g), GOLD if self.pinned else MINT,
                   INK, picture="parts")
        elapsed = g.time - self.started
        if not g.c.reduced_motion and 0 <= elapsed < .28:
            x = PRACTICE.x + 6 + round((PRACTICE.w - 28) * elapsed / .28)
            g.c.box((x, PRACTICE.y + 2, 15, 3), WHITE)
        return PRACTICE.left - 42
