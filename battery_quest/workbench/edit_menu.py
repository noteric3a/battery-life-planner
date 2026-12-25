"""A small controller-friendly action menu beside the selection."""

import pygame as pg

from battery_quest.common.console import GOLD, MINT, MUTED, PANEL, TILE, WHITE
from battery_quest.common.contact_motion import draw_contacts

ICONS = {
    "Move": "move", "Rotate": "replay", "Pins": "probe", "Edit load": "tools", "Copy": "copy",
    "Replace…": "swap", "Delete": "trash", "Remove wire": "erase", "Box select": "aim",
    "Wire in parallel…": "parallel", "Wire in series…": "series", "Paste": "paste",
    "Cut": "cut", "Change color": "colors",
}
HOTKEYS = {pg.K_m: "Move", pg.K_r: "Rotate", pg.K_p: "Pins"}
CAPTIONS = {"Move": "Move [M]", "Rotate": "Rotate [R]", "Pins": "Pins [P]"}


class EditMenu:
    def open(self, edits, point, ref, wire):
        app, b = edits.app, edits.bench
        b.move_pointer((-100, -100))
        self.index = 0
        self.pointer = (-1, -1)
        self.started = app.canvas.animation_time
        self.title = "Board tools"
        target = pg.Rect(point, (1, 1))
        if ref:
            selection = b.refs()
            self.title = f"{ref}   {b.board[ref].label}" if len(selection) == 1 else f"{len(selection)} parts"
            rect = b.rect(ref)
            x, y = b.camera.screen(rect.topleft)
            right, bottom = b.camera.screen(rect.bottomright)
            target = pg.Rect(x, y, right - x, bottom - y).clip(b.camera.frame)
        elif wire:
            self.title = "Jumper"
        width = 251
        bounds = pg.Rect(10, 77, app.canvas.screen.get_width() - 20, 612)
        # Favor the side with space, then avoid the contact that opened the menu.
        x = target.right + 12 if target.centerx < bounds.centerx else target.left - width - 12
        if x < bounds.left or x + width > bounds.right:
            x = point[0] + 16 if point[0] < bounds.centerx else point[0] - width - 16
        self.rect = pg.Rect(x, point[1] - 47, width, 70 + len(edits.menu[1]) * 36).clamp(bounds)
        self.buttons = [pg.Rect(self.rect.left + 22, self.rect.top + 34 + 36 * i, width - 32, 33)
                        for i in range(len(edits.menu[1]))]

    def choose(self, edits, index=None):
        actions = edits.menu[1]
        edits.menu = None
        c = edits.app.canvas
        c.targets.clear()
        if index is not None:
            c.press(self.buttons[index].center)
            actions[index][1]()

    def event(self, edits, event):
        if event.type == pg.WINDOWFOCUSLOST:
            self.choose(edits)
        elif event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN):
            self.pointer = event.pos
            index = next((i for i, box in enumerate(self.buttons) if box.collidepoint(event.pos)), None)
            if index is not None:
                self.index = index
            if event.type == pg.MOUSEBUTTONDOWN:
                if event.button == 1 and index is not None:
                    self.choose(edits, index)
                elif event.button == 3 or event.button == 1 and not self.rect.collidepoint(event.pos):
                    self.choose(edits)
        elif event.type == pg.KEYDOWN:
            code, mod = event.key, getattr(event, "mod", 0)
            if mod & (pg.KMOD_ALT | pg.KMOD_CTRL | pg.KMOD_GUI) or mod & pg.KMOD_SHIFT and code != pg.K_TAB:
                return
            self.pointer = (-1, -1)
            if code in (pg.K_UP, pg.K_DOWN, pg.K_TAB):
                step = -1 if code == pg.K_UP or mod & pg.KMOD_SHIFT else 1
                self.index = (self.index + step) % len(self.buttons)
            elif code in (pg.K_HOME, pg.K_END):
                self.index = 0 if code == pg.K_HOME else len(self.buttons) - 1
            elif not getattr(event, "repeat", False):
                if code in (pg.K_ESCAPE, pg.K_e, pg.K_MENU):
                    self.choose(edits)
                elif code in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE):
                    self.choose(edits, self.index)
                elif code in HOTKEYS:
                    for i, (title, _) in enumerate(edits.menu[1]):
                        if title == HOTKEYS[code]:
                            self.choose(edits, i)
                            break

    def draw(self, edits, c):
        r = self.rect
        c.box(r.move(4, 5), "#071528")
        c.box(r, PANEL, GOLD)
        c.text(self.title, r.x + 12, r.y + 7, 15, MINT, width=r.w - 22)
        c.text("Up/Down   Enter   Esc to close", r.x + 12, r.bottom - 26, 14, MUTED)
        pointer, c.pointer_override = c.pointer_override, self.pointer
        for i, (title, _) in enumerate(edits.menu[1]):
            danger = title in ("Cut", "Delete", "Remove wire")
            selected = i == self.index
            color = ("#ad4050" if selected else "#843b4a") if danger else TILE
            c.button(self.buttons[i], CAPTIONS.get(title, title.rstrip("…")), lambda n=i: self.choose(edits, n),
                     color, WHITE, picture=ICONS.get(title), active=selected and not danger)
            if selected and danger:
                c.box((self.buttons[i].x + 8, self.buttons[i].top + 2, self.buttons[i].w - 16, 2), GOLD)
        c.pointer_override = pointer
        y = round(c.menu.slide(c, "edit choice", self.buttons[self.index].centery))
        for i in range(5):
            c.box((r.x + 7, y - 8 + i * 3, 10 - 3 * abs(i - 2), 3), GOLD)
        phase = (c.animation_time - self.started) / .17
        if not c.reduced_motion and phase < 1:
            draw_contacts(c.screen, phase, [(r, GOLD, False)], [])
