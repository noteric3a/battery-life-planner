"""Keep practice attached to the same physical chip across the board and Guide."""

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.island import island_board as board
from battery_quest.island.gate_display import SWITCHES
from battery_quest.island.island_parts import chip_label


PRACTICE = pg.Rect(521, 678, 212, 34)
SHEET = pg.Rect(776, 16, 147, 40)
HOVER_DELAY = .32


def has_diagram(module):
    return module.enable or module.op in SWITCHES or module.label == "D flip-flop"


def can_try_nano(g):
    """Leave the toolbar to wiring, placement and power prompts."""
    return (g.drawn_mode == "play" and g.can_inspect and not g.drag and not g.wire_marker
            and not g.installing and not g.view.space and not g.power_aim)


def pointed_part(g):
    """Resolve a shortcut on this event, even before the first hover frame."""
    i = board.part_at(g, g.pointer)
    if i is not None:
        return i, None
    return contact_part(g, board.contact(g.pointer, g.page))


def contact_part(g, contact):
    """Only the exact terminal belongs to a part, even on a shared strip."""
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
        self.nano_since = None
        self.pinned = False
        self.started = self.until = -1

    def target(self, g):
        i = self.index
        if (i is not None and g.can_inspect and not g.drag and not g.wire_marker
                and i < len(g.slots) and board.on_page(g.slots[i], g.page)
                and (not self.module.is_controller or can_try_nano(g))
                and g.level.modules[i] is self.module and (self.pinned or g.time <= self.until)):
            return i

    def pin_open(self, g):
        """Keep the live diagram in the side panel through the resize."""
        if self.target(g) is not None and has_diagram(self.module):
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

    def nano(self, g, i, *, immediate=False):
        """Offer practice without replacing the Nano's live readings with a gate diagram."""
        g.inspecting = g.inspect_pin = None
        if not can_try_nano(g):
            self.clear()
            return
        if self.index != i or self.module is not g.level.modules[i]:
            if self.nano_since is None:
                self.clear()
                self.nano_since = g.time
            if not immediate and g.time - self.nano_since < HOVER_DELAY:
                return
            self.index, self.module, self.started = i, g.level.modules[i], g.time
        self.until = g.time + 1.5

    def observe(self, g, pointed=None):
        self.nano_since = None
        if self.module and self.module.is_controller and pointed is not None:
            # D already belongs to the new part before its hover delay expires.
            self.clear()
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
            if g.level.modules[i].is_controller:
                self.nano(g, i, immediate=True)
                return self.target(g)
            if not (has_diagram(g.level.modules[i]) and g.can_inspect and not g.drag and not g.wire_marker):
                self.clear()
                return i if all_parts else None
            # A direct request has already confirmed the choice. Skip the hover delay.
            g.inspecting, g.inspect_pin = i, pin
            g.inspect_since = -1
            g.inspect_until = g.time + .65
            self.observe(g)
        elif self.module and self.module.is_controller and g.pointer == (-1, -1):
            return None
        return self.target(g)

    def shows_practice(self, g):
        # Aim uses the whole row for the pin reading. The color picker replaces
        # that reading with its own legend, leaving room to click Try again.
        return (not g.c.keyboard_contact or g.c.wire_keys) and self.target(g) is not None

    def draw(self, g):
        """Return the text width remaining beside the fixed practice key."""
        if not self.shows_practice(g):
            return 704
        m = self.module
        label = "Try Nano [D]" if m.is_controller else f"Try {chip_label(m)} {m.pins[-1]} [D]"
        g.c.button(PRACTICE, label, lambda: self.practice(g), GOLD if self.pinned else MINT,
                   INK, picture="parts")
        elapsed = g.time - self.started
        if not g.c.reduced_motion and 0 <= elapsed < .28:
            x = PRACTICE.x + 6 + round((PRACTICE.w - 28) * elapsed / .28)
            g.c.box((x, PRACTICE.y + 2, 15, 3), WHITE)
        return PRACTICE.left - 42
