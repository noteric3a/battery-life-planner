"""A full-width battery workbench with a dockable parts library."""

import pygame as pg

from battery_quest.common.console import BG, GOLD, INK, LINE, MINT, MUTED, PANEL, RED, TILE, WHITE, font
from battery_quest.common.wire_picker import WirePicker
from battery_quest.common.wiring import BOARDS, LOGIC, WIRE_COLORS, art_of
from battery_quest.sandbox import sandbox_link
from battery_quest.workbench import workbench_ui as ui
from battery_quest.workbench.bench_view import SHELL
from battery_quest.workbench.library_keys import LibraryKeys
from battery_quest.workbench.placement import MOVE_KEYS, cycle_part

LARGE = pg.Rect(12, 76, 1256, 619)
HOME = pg.Rect(12, 9, 100, 36)
PARTS = pg.Rect(270, 8, 162, 38)
WIRE = pg.Rect(454, 8, 168, 38)
BATTERY = pg.Rect(644, 8, 148, 38)
SAVE = pg.Rect(814, 8, 102, 38)
LOGIC_BOARD = pg.Rect(938, 8, 134, 38)
GUIDE = pg.Rect(1094, 8, 102, 38)
EXPAND = pg.Rect(779, 57, 180, 32)
TEST = pg.Rect(1112, 701, 156, 33)
HISTORY = (pg.Rect(619, 701, 78, 33), pg.Rect(711, 701, 78, 33))
CLIP = pg.Rect(787, 741, 266, 35)
PASTE = pg.Rect(1061, 740, 207, 38)
AIM = pg.Rect(805, 701, 132, 33)
AIM_COMPACT = pg.Rect(AIM.x, AIM.y, 34, AIM.h)
PINOUT = pg.Rect(845, 701, 116, 33)
EDIT = pg.Rect(975, 701, 117, 33)
PLACE_CANCEL = pg.Rect(619, 701, 142, 33)
PLACE_TURN = pg.Rect(779, 701, 137, 33)
PLACE_SEEK = pg.Rect(934, 701, 160, 33)
ADD = pg.Rect(170, 701, 54, 33)
REMOVE = pg.Rect(238, 701, 54, 33)
ZOOM_OUT = pg.Rect(318, 701, 46, 33)
ZOOM_IN = pg.Rect(390, 701, 46, 33)
FIT = pg.Rect(503, 701, 92, 33)
COLORS = pg.Rect(458, 49, 415, 115)
PACK = pg.Rect(646, 49, 272, 176)
DOCKED_PACK = PACK.move(0, 103)
PINOUTS = BOARDS.keys() | LOGIC.keys()


class PlannerWindow:
    """Resize only the board projection. All controls stay at their native resolution."""

    def __init__(self):
        self.panels = False
        self.drawer = None
        self.pointer = (-100, -100)
        self.start = LARGE
        self.changed = self.opened = -1
        self.picker = WirePicker(COLORS)
        self.library = LibraryKeys()
        self.power_index = 0

    def busy(self, bench):
        return bool(bench.drag or bench.box_start or bench.camera.pan_button)

    def close_placement(self, app):
        """An old Place click can arrive after Enter but before the next frame."""
        def ignore_old_key():
            # A queued second click must not run the test or undo the drop.
            app.dismiss_press = self.pointer, app.canvas.animation_time, app.active_dialog()

        toolbar = pg.Rect(24, 652, 320, 38) if self.panels else PLACE_CANCEL.union(TEST)
        arrows = MOVE_KEYS[pg.K_LEFT].union(MOVE_KEYS[pg.K_h])
        app.canvas.targets[:] = [(toolbar, ignore_old_key), (arrows, ignore_old_key)]

    def inspectable(self, b):
        end = b.cursor.target
        if end and end[0] == "pin" and art_of(b.board[end[1]]) in PINOUTS:
            return end[1]
        if len(b.refs()) == 1 and art_of(b.board[b.selected]) in PINOUTS:
            return b.selected

    def dock(self, app, show):
        """A loose jumper, selected part or armed part can travel with the board."""
        if self.busy(app.bench):
            return
        self.drawer = None
        if self.panels == show:
            return
        self.panels = show
        self.library.index = None
        if show and not (app.bench.cursor.target or app.bench.armed or app.bench.pending):
            self.library.start(app)
        self.start = app.bench.camera.frame
        self.changed = app.canvas.animation_time
        app.canvas.targets.clear()
        if not show and app.search.is_focused:
            app.manager.set_focus_set(None)

    def open(self, app, drawer):
        self.drawer = drawer
        self.power_index = 0
        self.picker.focus = None
        self.opened = app.canvas.animation_time
        app.bench.move_pointer((-100, -100) if drawer else self.pointer)
        app.canvas.targets.clear()

    @property
    def power_box(self):
        return DOCKED_PACK if self.panels else PACK

    def power_button(self, index):
        rect = self.power_box
        return pg.Rect(rect.x + 18, rect.y + 10 + 43 * index, rect.w - 30, 36)

    def power_action(self, app, index):
        app.canvas.press(self.power_button(index).center)
        self.open(app, None)
        (lambda: app.dialogs.supply(app), app.show_batteries, app.open_power)[index]()

    def power_key(self, app, event):
        """Keep keyboard focus in the menu, even with a pending jumper."""
        key, mod = event.key, getattr(event, "mod", 0)
        if mod & (pg.KMOD_CTRL | pg.KMOD_ALT | pg.KMOD_GUI) or mod & pg.KMOD_SHIFT and key != pg.K_TAB:
            return
        if key in (pg.K_DOWN, pg.K_UP, pg.K_TAB):
            backward = key == pg.K_UP or mod & pg.KMOD_SHIFT
            self.power_index = (self.power_index + (-1 if backward else 1)) % 3
        elif key in (pg.K_HOME, pg.K_END):
            self.power_index = 0 if key == pg.K_HOME else 2
        elif key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE) and not getattr(event, "repeat", False):
            self.power_action(app, self.power_index)

    def event(self, app, event):
        """A dismissing click or a wheel over a popup must never edit the circuit."""
        bench, c = app.bench, app.canvas
        if app.edits.swap:
            return app.edits.swap.event(app.edits, event)
        if app.edits.join_mode:
            return app.edits.join_mode.event(app.edits, event)
        if event.type == pg.MOUSEWHEEL:
            self.library.index = None
        if event.type in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP, pg.MOUSEMOTION):
            self.pointer = event.pos
            if not self.drawer and event.type != pg.MOUSEBUTTONUP:
                if self.panels:
                    self.library.point(app, event)
                if event.type == pg.MOUSEMOTION and bench.armed and not app.search.is_focused:
                    bench.placement.follow(bench, event.pos)
            if self.drawer and event.type == pg.MOUSEMOTION:
                over_choice = any(box.collidepoint(event.pos) for box, _ in c.targets)
                if self.drawer == "wire":
                    self.picker.point(event.pos if over_choice else (-100, -100))
                elif over_choice:
                    for index in range(3):
                        if self.power_button(index).collidepoint(event.pos):
                            self.power_index = index
        if event.type == pg.WINDOWLEAVE:
            self.pointer = (-100, -100)
            if not self.busy(bench):
                bench.move_pointer(self.pointer)
        if event.type == pg.WINDOWFOCUSLOST:
            self.pointer = (-100, -100)
            bench.cursor.clear()
            self.open(app, None)
            if self.busy(bench):
                bench.drag = bench.box_start = bench.click_contact = None
                bench.camera.pan_start = bench.camera.pan_button = None
                app.notice = "Gesture cancelled. Your circuit is unchanged."
            return False
        if event.type == pg.KEYDOWN:
            mod = getattr(event, "mod", 0)
            if (not self.drawer and not app.search.is_focused and not self.busy(bench)
                    and not mod & (pg.KMOD_ALT | pg.KMOD_CTRL | pg.KMOD_GUI)):
                command = None
                if event.key in (pg.K_PLUS, pg.K_EQUALS, pg.K_KP_PLUS):
                    command = bench.add_board
                elif event.key in (pg.K_MINUS, pg.K_KP_MINUS) and not bench.armed:
                    command = bench.request_remove_board
                elif (event.key in (pg.K_RETURN, pg.K_KP_ENTER) and not bench.panels
                      and not (self.panels and self.library.index is not None)):
                    command = bench.starter_board
                if command:
                    if not getattr(event, "repeat", False):
                        for rect, action in c.targets:
                            if action == command:
                                c.press(rect.center)
                                command()
                                break
                    return True
            if (event.key == pg.K_b and not app.search.is_focused and not self.busy(bench)
                    and not mod & (pg.KMOD_CTRL | pg.KMOD_SHIFT | pg.KMOD_ALT | pg.KMOD_GUI)):
                if not getattr(event, "repeat", False):
                    c.press((747, 133) if self.panels else BATTERY.center)
                    self.open(app, None if self.drawer == "pack" else "pack")
                return True
            if (event.key == pg.K_p and not self.drawer and not app.search.is_focused
                    and not mod & (pg.KMOD_CTRL | pg.KMOD_SHIFT | pg.KMOD_ALT | pg.KMOD_GUI)):
                if (not self.busy(bench) and not getattr(event, "repeat", False)
                        and not (bench.armed or app.edits.join_mode or app.edits.box_mode)):
                    if ref := self.inspectable(bench):
                        app.inspect(ref)
                    else:
                        app.notice = "Select a controller or logic chip, or aim at its pin, then press P."
                return True
            if (event.key in (pg.K_g, pg.K_t, pg.K_i) and not self.drawer and not app.search.is_focused
                    and not mod & (pg.KMOD_CTRL | pg.KMOD_SHIFT | pg.KMOD_ALT | pg.KMOD_GUI)):
                if getattr(event, "repeat", False) or self.busy(bench):
                    return True
                if app.edit_in_progress:
                    app.notice = "Finish the current edit or press Esc first."
                    return True
                command = {pg.K_g: app.start_wiring_guide, pg.K_t: app.start_test, pg.K_i: app.review_current}[event.key]
                for rect, action in c.targets:
                    if action == command:
                        c.press(rect.center)
                        command()
                        break
                return True
            if (event.key == pg.K_c and not mod & (pg.KMOD_CTRL | pg.KMOD_SHIFT | pg.KMOD_ALT | pg.KMOD_GUI)
                    and not self.panels and not app.search.is_focused and not self.busy(bench)):
                if not getattr(event, "repeat", False):
                    c.press(WIRE.center)
                    self.open(app, None if self.drawer == "wire" else "wire")
                return True
            if self.drawer == "wire":
                selected = bench.layout.colors.get(bench.selected_wire, "Auto") if bench.selected_wire else bench.ink
                if self.picker.key(event, selected, lambda name: self.choose_color(app, name)):
                    return True
            if event.key == pg.K_F2 and not mod & (pg.KMOD_CTRL | pg.KMOD_ALT | pg.KMOD_GUI):
                if not getattr(event, "repeat", False):
                    self.dock(app, not self.panels)
                return True
            if event.key == pg.K_f and mod & (pg.KMOD_CTRL | pg.KMOD_GUI):
                if not self.busy(bench):
                    self.library.search(app)
                return True
            if self.drawer and event.key == pg.K_ESCAPE:
                self.open(app, None)
                return True
            if self.drawer == "pack":
                self.power_key(app, event)
                return True
            if self.drawer:
                self.open(app, None)
                if event.key in (pg.K_RETURN, pg.K_KP_ENTER):
                    return True
        if not self.drawer:
            # Crossing the breadboard to reach the footer must not lose Aim.
            if event.type == pg.MOUSEBUTTONDOWN and bench.viewport.collidepoint(event.pos):
                bench.cursor.clear()
            if event.type == pg.KEYDOWN and not app.search.is_focused and not self.busy(bench):
                if self.panels and self.library.index is not None:
                    if self.library.key(app, event):
                        return True
                    if event.key in (pg.K_DELETE, pg.K_BACKSPACE, pg.K_x, pg.K_r, pg.K_m):
                        return True
                    if event.key == pg.K_w:
                        self.library.index = None
                if bench.armed and not mod and not getattr(event, "repeat", False):
                    buttons = {pg.K_r: PLACE_TURN, pg.K_TAB: PLACE_SEEK}
                    if self.panels:
                        buttons = {pg.K_r: ui.edit_rect(0), pg.K_TAB: ui.PLACE_SEEK}
                    if event.key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE):
                        c.press((ui.PLACE if self.panels else TEST).center)
                    elif event.key in buttons:
                        c.press(buttons[event.key].center)
                if bench.armed and bench.placement.key(bench, event):
                    return True
                if bench.cursor.key(bench, event):
                    return True
                if (event.key in (pg.K_PAGEUP, pg.K_PAGEDOWN) and not mod and not self.panels
                        and not (app.edits.join_mode or app.edits.box_mode)):
                    ui.step_board(app, 1 if event.key == pg.K_PAGEDOWN else -1)
                    return True
                if not (bench.cursor.target or bench.pending or bench.armed or app.edits.join_mode or app.edits.box_mode):
                    if self.panels and self.library.index is None and self.library.key(app, event):
                        return True
                    if self.part_key(app, event):
                        return True
            return False
        if event.type == pg.MOUSEBUTTONDOWN:
            rect = COLORS if self.drawer == "wire" else self.power_box
            if event.button == 1 and rect.collidepoint(event.pos):
                c.hit(event.pos)
            elif event.button == 1 and not self.panels and (BATTERY.collidepoint(event.pos) or WIRE.collidepoint(event.pos)):
                c.press(event.pos)
                name = "pack" if BATTERY.collidepoint(event.pos) else "wire"
                self.open(app, None if name == self.drawer else name)
            else:
                self.open(app, None)
        return event.type in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP, pg.MOUSEMOTION, pg.MOUSEWHEEL, pg.DROPFILE)

    def actions(self, app):
        b = app.bench
        if b.selected_wire:
            app.edits.context(b.camera.frame.center, None, b.selected_wire)
        elif b.selected in b.board:
            part = b.selected
            app.edits.context(b.camera.screen(b.rect(part).center), ("body", part), None)
        else:
            app.notice = "Press Tab on the big board or click a part to select it."

    def part_key(self, app, event):
        b = app.bench
        code, mod = event.key, getattr(event, "mod", 0)
        if mod & (pg.KMOD_CTRL | pg.KMOD_GUI | pg.KMOD_ALT) or mod & pg.KMOD_SHIFT and code != pg.K_TAB:
            return False
        if code == pg.K_TAB:
            cycle_part(b, mod & pg.KMOD_SHIFT)
            return True
        if code not in (pg.K_e, pg.K_MENU, pg.K_r, pg.K_m):
            return False
        if getattr(event, "repeat", False):
            return True
        self.library.index = None
        if code in (pg.K_e, pg.K_MENU):
            self.actions(app)
        elif b.selected_wire or not b.refs():
            app.notice = "Click a part or press Tab on the big board to select one."
        elif code == pg.K_r:
            app.edits.rotate()
        elif len(b.refs()) == 1:
            b.placement.move_part(b, b.selected)
        else:
            app.notice = "Select one part to move it. Arrows move it and Enter places it."
        return True

    def prepare(self, app):
        """Ease from the last visible rectangle, including on fast reversals."""
        c, b = app.canvas, app.bench
        c.pointer_override = self.pointer
        target = SHELL if self.panels else LARGE
        phase = min(1, (c.animation_time - self.changed) / .18)
        if self.busy(b) and phase < 1 and not c.reduced_motion:
            # Hold a moving board under a newly pressed finger until release.
            frame = self.start = b.camera.frame
            self.changed = c.animation_time
        elif c.reduced_motion or phase == 1:
            frame = target
        else:
            t = 1 - (1 - phase) ** 3
            frame = pg.Rect(*(round(a + (z - a) * t) for a, z in zip(self.start, target)))
        if b.camera.frame != frame:
            b.camera.frame = frame
            b.move_pointer(b.pointer)
        if b.cursor.target:
            b.cursor.keep_visible(b)

    def draw(self, app):
        """Show the current task, direct editing tools and battery test around the board."""
        self.prepare(app)
        c, b = app.canvas, app.bench
        if app.edits.swap:
            app.edits.swap.draw(app.edits)
            return True
        if self.panels:
            c.button(EXPAND, "Big board   F2", lambda: self.dock(app, False), MINT, INK)
            return False
        c.screen.fill(BG)
        c.box((0, 0, 1280, 49), "#1f3952")
        if app.edits.join_mode:
            app.edits.join_mode.draw(app.edits)
            return True
        c.button(HOME, "< Map" if app.sandbox_from_map else "< Home", app.leave_sandbox)
        c.text("Sandbox", 124, 18, 17, WHITE, True)
        c.button(PARTS, "Parts & tools", lambda: self.dock(app, True), MINT, INK, picture="parts")
        wire = b.selected_wire
        color = b.layout.colors.get(wire, "Auto") if wire else b.ink
        title = "Recolor" if wire else f"Wire {color}"
        c.button(WIRE, title, lambda: self.open(app, "wire"),
                 swatch=WIRE_COLORS.get(color, MINT), active=self.drawer == "wire",
                 fold=-1 if self.drawer == "wire" else 1)
        c.button(BATTERY, "Battery", lambda: self.open(app, "pack"), picture="battery",
                 active=self.drawer == "pack", fold=-1 if self.drawer == "pack" else 1)
        app.save_button(SAVE, "Save")
        sandbox_link.editor_link(app, LOGIC_BOARD, "Logic", picture="parts")
        c.button(GUIDE, "Guide", app.start_wiring_guide, picture="book")
        self.toolbar(app)
        self.status(app, color)
        b.draw(c)
        if self.drawer:
            self.popup(app, color)
        return True

    def status(self, app, color):
        c, b = app.canvas, app.bench
        local = {ref for ref, pos in b.layout.positions.items() if pos[0] == b.page}
        label = f"Board {b.page + 1}   ·   {b.power_summary(local)}" if b.panels else "No boards"
        label = "Power short" if b.nets.shorted else label
        c.text(label, 16, 53, 15, RED if b.nets.shorted else GOLD)
        hint_x = max(253, 28 + font(15).size(label)[0])
        if self.drawer:
            c.text("Esc   Close menu", hint_x + 4, 53, 15, MUTED)
            return
        pack = app.supply
        c.text(f"{pack.capacity_mah:g} mAh  /  {pack.battery_v:g} V     ·     Target {app.target:g} h",
               898, 53, 15, MUTED, width=302)
        hint = ""
        if b.panels and any(rect.collidepoint(self.pointer) for rect in (ZOOM_OUT, ZOOM_IN, FIT)):
            hint = ui.CAMERA_HINT
        if b.incomplete:
            hint = next((msg for ref, msg in b.incomplete.items() if ref in local), hint)
        if len(b.refs()) > 1:
            hint = f"{len(b.refs())} parts selected. Right-click a part for more actions."
        elif b.selected in app.board:
            hint = b.incomplete.get(b.selected) or b.describe(b.selected)
        if b.selected_wire:
            a, z = b.selected_wire
            hint = f"{b.name(a, on_board=True)}  to  {b.name(z, on_board=True)}   ·   Choose Recolor or Remove wire"
        if b.pending:
            hint = f"From {b.name(b.pending, on_board=True)}   ·   Pick the other end   ·   Esc cancels"
        if b.armed:
            hint = b.placement.label(b)
        if not b.panels:
            hint = f"Choose a board for {b.armed}." if b.armed else "Start with the power connected or wire it yourself."
        tone = WHITE
        if b.armed and (target := b.placement.target(b)):
            tone = MINT if b.placement.ready(b, target) else GOLD
        # Secondary shortcuts live in the status strip, never on top of the holes.
        if b.armed:
            for rect, tip in ((PLACE_CANCEL, "Esc   Cancel"), (PLACE_TURN, "R   Rotate"),
                              (PLACE_SEEK, "Tab   Next free spot"), (TEST, "Enter   Place")):
                if rect.collidepoint(self.pointer):
                    hint = f"{tip}     ·     {hint}"
                    break
        elif not (b.pending or b.cursor.target or b.drag):
            logic_tip = "L   Open Logic and choose Retry" if sandbox_link.save_pending(app) else "L   Open the logic board"
            aim_tip = "W   Aim a wire, or click two contacts to connect them"
            for rect, tip in ((PARTS, "F2   Open parts and tools"), (WIRE, f"C   Wire color   ·   {color}"),
                              (AIM, aim_tip), (AIM_COMPACT, aim_tip),
                              (BATTERY, "B   Battery and power supplies"), (SAVE, "Ctrl+S   Save this board"),
                              (LOGIC_BOARD, logic_tip), (GUIDE, "G   Start the wiring guide"),
                              (ADD, "Add a blank board"), (REMOVE, f"Remove Board {b.page + 1}"),
                              (TEST, "T   Run the battery test"), (EDIT, "E   Edit the selected part"),
                              (PINOUT, "P   Inspect the pins")):
                if rect.collidepoint(self.pointer) and any(r == rect for r, _ in c.targets):
                    hint, tone = tip, MINT
                    break
        if hint:
            c.text(hint, hint_x, 53, 15, tone, width=879 - hint_x)

    def contact_bar(self, c, b):
        """A fixed readout keeps the current and next sockets visible at every zoom."""
        x, y, width = (248, 155, 728) if self.panels else (248, 51, 641)
        y = min(y, b.viewport.top - 23)
        c.box((x, y, width, 23), BG)
        accent = b.preview_color
        c.box((x + 3, y + 4, 5, 15), accent)
        space = width - 19
        if b.preview_text:
            tag = font(15).size(b.preview_text)[0] + 16
            right = x + width - tag
            c.box((right, y, tag, 23), accent)
            c.text(b.preview_text, right + 8, y + 2, 15, INK)
            space -= tag
        c.text(b.contact_label, x + 15, y + 2, 15, WHITE, width=space)

    def toolbar(self, app):
        c, b = app.canvas, app.bench
        ui.board_selector(app, 12, 705)
        if not b.panels:
            if b.armed:
                c.button(PLACE_CANCEL, "Cancel [Esc]", b.cancel, picture="back")
            else:
                c.button(HISTORY[0], "Undo", app.edits.undo_or_cancel, muted=not app.edits.past)
                c.button(HISTORY[1], "Redo", lambda: app.edits.history(True), muted=not app.edits.future)
            return
        c.button(ADD, "", b.add_board, picture="plus")
        c.button(REMOVE, "", b.request_remove_board, picture="minus")
        for rect, label, scale in ((ZOOM_OUT, "Zoom out", .8), (ZOOM_IN, "Zoom in", 1.25)):
            ui.tool_button(app, rect, label, lambda s=scale: b.zoom(s))
        c.text(f"{b.camera.zoom:.0%}", 447, 708, 14, MINT)
        c.button(FIT, "Fit all", b.fit_all)
        edits = app.edits
        if b.armed:
            c.button(PLACE_CANCEL, "Cancel", b.cancel, picture="back")
            c.button(PLACE_TURN, "Rotate", lambda: b.placement.rotate(b), picture="replay")
            b.placement.draw_drop(b, PLACE_SEEK, TEST)
            return
        if edits.pending:
            c.button(HISTORY[0], "Cancel", edits.undo_or_cancel)
        else:
            c.button(HISTORY[0], "Undo", edits.undo_or_cancel, muted=not edits.past)
        c.button(HISTORY[1], "Redo", lambda: edits.history(True), muted=not edits.future)
        missing = sum(part.profile is None for part in app.board.values())
        pinout = self.inspectable(b)
        compact = not b.selected_wire and (missing or pinout)
        if b.panels and not (b.armed or app.edits.join_mode or app.edits.box_mode):
            rect = AIM_COMPACT if compact else AIM
            c.button(rect, "W" if compact else "Aim  [W]", lambda: b.cursor.toggle(b),
                     picture=None if compact else "aim", active=bool(b.cursor.target))
        if b.selected_wire:
            c.button((943, 701, 150, 33), "Remove wire", lambda: b.remove_wire(b.selected_wire))
        elif missing:
            c.button((865, 701, 228, 33), f"Set current [I] · {missing} left", app.review_current, MINT, INK)
        else:
            if b.refs():
                c.button(EDIT, "Edit", lambda: self.actions(app), picture="tools")
            if pinout:
                c.button(PINOUT, "Pins", lambda: app.inspect(pinout), picture="aim")
        c.button(TEST, "Run test", app.start_test, MINT, INK, picture="bolt", muted=app.edit_in_progress)

    def clipboard(self, app):
        """Keep Paste beside the copied sprites, below the playable board."""
        c, clip = app.canvas, app.edits.clipboard
        age = c.animation_time - clip.copied_at
        step = 8 if c.reduced_motion else min(8, int(age / .035))
        c.box(CLIP, PANEL, MINT if step < 7 else LINE)
        for i, (_, socket, _, _) in enumerate(clip.parts[:3]):
            lift = (0, -3, -5, -3, 0, 1, 0)[max(0, min(6, step - i))]
            box = pg.Rect(CLIP.x + 7 + 29 * i, CLIP.y + 6 + lift, 25, 23)
            ui.draw_part_icon(c, socket.profile, box, art_hint=socket.art_hint)
        x = CLIP.x + 12 + 29 * min(3, len(clip.parts))
        c.text(clip.summary, x, CLIP.y + 8, 15, WHITE, width=CLIP.right - x - 6)
        c.button(PASTE, "Paste [Ctrl+V]", app.edits.paste, MINT, INK, picture="paste")

    def choose_color(self, app, name):
        self.open(app, None)
        app.canvas.press(WIRE.center)
        app.bench.pick_color(name)

    def popup(self, app, color):
        """Keep the hit area fixed as the drawer unfolds below its handle."""
        c, b = app.canvas, app.bench
        c.targets.clear()
        rect = COLORS if self.drawer == "wire" else self.power_box
        phase = 1 if c.reduced_motion else min(1, (c.animation_time - self.opened) / .14)
        clip = c.screen.get_clip()
        height = round((rect.h + 4) * (1 - (1 - phase) ** 3))
        c.screen.set_clip((rect.x, rect.y, rect.w + 4, height))
        c.box(rect.move(4, 4), BG)
        c.box(rect, PANEL, MINT)

        if self.drawer == "wire":
            self.picker.draw(c, color, bool(b.selected_wire), lambda name: self.choose_color(app, name))
        else:
            actions = (("Battery setup", "tools"), ("Compare batteries", "battery"), ("Power supplies", "bolt"))
            for i, (name, picture) in enumerate(actions):
                c.button(self.power_button(i), name, lambda n=i: self.power_action(app, n),
                         picture=picture, active=self.power_index == i)
            y = round(c.menu.slide(c, "power choice", self.power_button(self.power_index).centery))
            for i in range(5):
                c.box((rect.x + 5, y - 8 + 3 * i, 10 - 3 * abs(i - 2), 3), GOLD)
            c.text("Up / Down    Enter pick    Esc close", rect.x + 9, rect.bottom - 29, 14, MUTED)
        # Clicks follow the pixels drawn this frame. Keyboard choices stay immediate.
        visible = c.screen.get_clip()
        c.targets[:] = [(shown, action) for box, action in c.targets if (shown := box.clip(visible))]
        c.screen.set_clip(clip)
