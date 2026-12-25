"""Inspect the footprint and detached jumpers before replacing a part."""

import pygame as pg
import pygame_gui as gui

from battery_quest.common.console import GOLD, INK, LINE, MINT, PANEL, RED, WHITE
from battery_quest.workbench import workbench_ui as ui
from battery_quest.workbench.library_keys import BUTTONS
from battery_quest.workbench.part_change import PartChange
from battery_quest.workbench.placement import ACCEPT, reveal

CANCEL = pg.Rect(20, 697, 169, 39)
COMPARE = pg.Rect(608, 697, 188, 39)
CHANGE = pg.Rect(807, 697, 218, 39)
SWAP = pg.Rect(1036, 697, 224, 39)
SEARCH = BUTTONS[pg.K_f]
BEFORE = "Before the swap. Press A to see the new part on the board. Your circuit stays intact until you confirm."


class SwapPreview(PartChange):
    def __init__(self, edits, ref):
        a, b = edits.app, edits.bench
        super().__init__(edits, ref)
        a.notice = f"Choose a replacement for {ref} from the component library. Esc cancels."
        if a.planner:
            self.origin = a.planner.panels, a.category, a.search.get_text(), a.library_page, a.planner.library.index
            self.crop, self.zoom = b.camera.crop.copy(), b.camera.zoom
            self.reveal_part(b)
            self.browse(edits)

    def reveal_part(self, b):
        body = b.rect(self.ref)
        if body.w + 24 > b.camera.crop.w or body.h + 24 > b.camera.crop.h:
            b.camera.magnify(min(b.camera.crop.w / (body.w + 24), b.camera.crop.h / (body.h + 24)),
                             b.camera.frame.center, b.area)
        reveal(b, body)

    def browse(self, edits):
        a = edits.app
        a.planner.dock(a, True)
        a.planner.library.start(a)
        if self.name:
            items = ui.filtered_parts(a)
            a.planner.library.index = next(i for i, (name, _) in enumerate(items) if name == self.name)
            a.library_page = a.planner.library.index // ui.PAGE_SIZE
        self.name = self.spot = self.draft = self.after = None
        self.changed = a.canvas.animation_time
        a.canvas.targets.clear()
        a.notice = "Preview shows which wires would come off. F2 keeps the original and returns to the big board."

    def identical(self, edits, name):
        part = edits.board[self.ref]
        return part.label == name and part.profile == edits.app.catalog[name]

    def choose(self, edits, name):
        a = edits.app
        if self.identical(edits, name):
            self.close(edits)
            a.notice = f"Kept {self.ref}. This is already the installed part."
            return
        self.plan(edits, name, a.catalog[name])
        if not a.planner:
            edits.replace()
            return
        self.prepare_views(edits.bench)
        a.planner.dock(a, False)
        self.changed = a.canvas.animation_time
        a.notice = BEFORE

    def flip(self, edits):
        """Compare the proposed circuit and its new nets with the installed part."""
        a = edits.app
        self.flip_view(a.canvas)
        if not self.after:
            a.notice = BEFORE
            return
        a.notice = "After the swap. This is a preview. Press A to compare with your circuit or Enter to install the new part."

    def close(self, edits, *, wide=False):
        a, b = edits.app, edits.bench
        edits.swap = None
        a.canvas.targets.clear()
        if a.planner:
            panels, a.category, text, a.library_page, index = self.origin
            a.manager.set_focus_set(None)
            a.search.set_text(text)
            a.planner.dock(a, panels and not wide)
            a.planner.library.index = index if a.planner.panels else None
            b.camera.crop, b.camera.zoom = self.crop, self.zoom
            b.move_pointer(a.planner.pointer)
        a.notice = f"Kept {self.ref}. Your wiring is unchanged."

    def event(self, edits, event):
        """Only the visible library or the rendered confirmation can own an edit."""
        a, b = edits.app, edits.bench
        c, planner = a.canvas, a.planner
        if event.type == gui.UI_TEXT_ENTRY_CHANGED and event.ui_element == a.search:
            if a.search.is_focused:
                a.library_page = 0
            return True
        if event.type in (pg.MOUSEBUTTONDOWN, pg.MOUSEMOTION, pg.WINDOWLEAVE, pg.WINDOWFOCUSLOST):
            planner.pointer = getattr(event, "pos", (-100, -100))
            b.move_pointer(planner.pointer)
            if not self.name:
                planner.library.point(a, event)
            if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
                c.hit(event.pos)
            return True
        if event.type == pg.MOUSEWHEEL and not self.name and ui.CATALOG_RECT.collidepoint(b.pointer):
            planner.library.index = None
            return False
        if event.type != pg.KEYDOWN:
            return True
        key, mod = event.key, getattr(event, "mod", 0)
        command = mod & (pg.KMOD_CTRL | pg.KMOD_GUI)
        if key == pg.K_F2 and not mod & (pg.KMOD_ALT | pg.KMOD_CTRL | pg.KMOD_GUI):
            if not getattr(event, "repeat", False):
                self.close(edits, wide=True)
            return True
        if not self.name and a.search.is_focused:
            # The native entry has already received this event. Keep project
            # commands such as Save and Import out of an unfinished swap.
            if key in (pg.K_ESCAPE, pg.K_RETURN, pg.K_KP_ENTER):
                planner.library.finish_search(a, clear=key == pg.K_ESCAPE)
            return True
        if key == pg.K_ESCAPE or command and key == pg.K_z:
            c.press(CANCEL.center)
            self.close(edits)
        elif self.name:
            if getattr(event, "repeat", False) or mod & (pg.KMOD_ALT | pg.KMOD_CTRL | pg.KMOD_GUI | pg.KMOD_SHIFT):
                return True
            if key in (pg.K_BACKSPACE, pg.K_TAB):
                c.hit(CHANGE.center)
            elif key == pg.K_a:
                c.hit(COMPARE.center)
            elif key in ACCEPT:
                # A queued second Enter cannot approve an unseen preview.
                c.hit(SWAP.center)
        elif command and key == pg.K_f:
            c.press(SEARCH.center)
            planner.library.search(a)
        elif key in ACCEPT and not c.targets:
            return True
        elif (key in ACCEPT and planner.library.index is None and not a.search.is_focused
              and not ui.CATALOG_RECT.collidepoint(b.pointer)):
            planner.library.start(a)
        else:
            planner.library.key(a, event)
        return True

    def wire_status(self, c, *, installed=False, empty=False):
        """Keep the plugs together until After actually shows a missing wire."""
        n = len(self.removed)
        separated = bool(n and self.after)
        gap = round(c.menu.slide(c, "swap plugs", 13 if separated else 0))
        at_risk = n and not installed and not empty
        tint = RED if separated else GOLD if at_risk else MINT
        for side in (-1, 1):
            tip = 250 + side * gap
            edge = 250 + side * 40
            start = min(tip, edge)
            c.box((start, 711, 40 - gap, 9), LINE)
            c.box((start, 712, 40 - gap, 5), tint)
            x = tip - 14 if side == -1 else tip + 4
            c.box((x, 706, 10, 18), INK)
            c.box((x, 708, 10, 14), tint)
            c.box((x + 2, 708, 6, 3), WHITE)
            c.box((min(tip, tip + 4 * side), 711, 4, 8), WHITE)
        if gap >= 10:
            for i in (-1, 0, 1):
                c.box((248 + 6 * i, 713, 4, 4), RED)
        if installed:
            message = "Already installed. Keep leaves the wires in place."
        elif empty:
            message = "No part selected. Your circuit is unchanged."
        else:
            message = self.warning_text()
        c.text(message, 305, 705, 16, WHITE if at_risk else MINT)

    def draw(self, edits):
        a, b = edits.app, edits.bench
        c = a.canvas
        if self.name:
            self.draw_view(edits, b.camera.frame)
            self.wire_status(c)
            c.button(COMPARE, "Before [A]" if self.after else "After [A]", lambda: self.flip(edits),
                     picture="replay", active=bool(self.after))
            c.button(CHANGE, "Change part [Tab]", lambda: self.browse(edits), picture="parts")
            c.button(SWAP, "Swap [Enter]", edits.replace, GOLD if self.removed else MINT,
                     INK, picture="swap")
        else:
            b.draw(c, show_tooltip=False)
            c.text("Replace part", 24, 123, 18, WHITE, True)
            c.text("Choose a card to preview the swap. Your part stays connected until you confirm.", 266, 125, 16)
            hover = ui.catalog(a)
            ui.sidebar(a, hover)
            c.box((24, 547, 952, 82), PANEL, LINE)
            self.compare(edits, hover, 564, empty=not hover and not ui.filtered_parts(a))
            installed = bool(hover and self.identical(edits, hover[0]))
            self.wire_status(c, installed=installed, empty=not hover)
            a.planner.library.draw(a, installed=installed)
        cancel = "Cancel swap" if a.search.is_focused else "Cancel [Esc]"
        c.button(CANCEL, cancel, lambda: self.close(edits), picture="back")
