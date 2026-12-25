"""Keyboard and pointer selection of a draft preset, without changing the circuit."""

import pygame as pg

from battery_quest.common.button_art import icon
from battery_quest.common.console import BG, GOLD, INK, LINE, MINT, MUTED, PANEL, TILE, WHITE
from battery_quest.common.part_tiles import part_tile
from battery_quest.workbench.workbench_ui import draw_part_icon, search_text

PANEL_BOX = pg.Rect(218, 165, 528, 404)
PREV = pg.Rect(245, 523, 93, 34)
NEXT = pg.Rect(351, 523, 93, 34)
BACK = pg.Rect(580, 523, 151, 34)
RESET = pg.Rect(263, 350, 253, 41)
COUNT = 7
PRESET_PAGE = pg.Rect(223, 211, 515, 301)


def slot(row):
    return pg.Rect(242, 214 + row * 43, 488, 39)


class PresetPicker:
    def __init__(self, form):
        self.form = form
        self.pointer = (-1, -1)
        self.names = form.selector.choices
        self.index = self.names.index(form.selector.text)
        self.query = ""

    @property
    def selected(self):
        return self.names[self.index] if self.names else None

    @property
    def start(self):
        return self.index // COUNT * COUNT

    def filter(self, text):
        self.query = text[:32]
        query = search_text(self.query)
        app = self.form.app
        self.names = [n for n in self.form.selector.choices
                      if query in search_text(n) or self.form.kind == "load" and query in app.keywords.get(n, "")]
        self.index = 0

    def page(self, step):
        if self.names:
            self.index = min(len(self.names) - 1, max(0, self.index + step * COUNT))

    def close(self):
        self.form.picker = None
        self.form.app.canvas.targets.clear()

    def commands(self):
        if not self.names:
            yield RESET, "Show all [Enter]", lambda: self.filter("")
        if self.start:
            yield PREV, "Prev", lambda: self.page(-1)
        if self.start + COUNT < len(self.names):
            yield NEXT, "Next", lambda: self.page(1)
        yield BACK, "Back [Esc]", self.close

    def click(self, pos):
        """A scroll, filter and click can all arrive before the next draw."""
        c = self.form.app.canvas
        if self.selected and slot(self.index % COUNT).collidepoint(pos):
            c.press(pos)
            self.form.choose(self.selected)
            return
        for rect, _, action in self.commands():
            if rect.collidepoint(pos):
                c.press(pos)
                action()
                return

    def event(self, event):
        c = self.form.app.canvas
        before = self.selected, self.query
        if event.type == pg.TEXTINPUT:
            self.filter(self.query + event.text)
        elif event.type == pg.MOUSEWHEEL:
            self.page(-event.y)
        elif event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN):
            self.pointer = event.pos
            for i in range(min(COUNT, len(self.names) - self.start)):
                if slot(i).collidepoint(event.pos):
                    self.index = self.start + i
                    break
            if event.type == pg.MOUSEBUTTONDOWN:
                if event.button == 3 or event.button == 1 and not PANEL_BOX.collidepoint(event.pos):
                    self.close()
                elif event.button == 1:
                    self.click(event.pos)
        elif event.type == pg.KEYDOWN:
            key, mod = event.key, getattr(event, "mod", 0)
            if mod & (pg.KMOD_CTRL | pg.KMOD_ALT | pg.KMOD_GUI):
                return
            self.pointer = (-1, -1)
            if key == pg.K_ESCAPE:
                self.close()
            elif key == pg.K_BACKSPACE:
                self.filter(self.query[:-1])
            elif key in (pg.K_RETURN, pg.K_KP_ENTER) and not getattr(event, "repeat", False):
                if self.selected:
                    c.press(slot(self.index % COUNT).center)
                    self.form.choose(self.selected)
                else:
                    self.filter("")
            elif self.names:
                if key in (pg.K_UP, pg.K_DOWN, pg.K_TAB):
                    delta = -1 if key == pg.K_UP or key == pg.K_TAB and mod & pg.KMOD_SHIFT else 1
                    self.index = (self.index + delta) % len(self.names)
                elif key in (pg.K_HOME, pg.K_END):
                    self.index = 0 if key == pg.K_HOME else len(self.names) - 1
                elif key in (pg.K_LEFT, pg.K_RIGHT, pg.K_PAGEUP, pg.K_PAGEDOWN):
                    self.page(-1 if key in (pg.K_LEFT, pg.K_PAGEUP) else 1)
        if (self.selected, self.query) != before:
            self.form.edited = c.animation_time

    def draw(self, c):
        c.pointer_override = self.pointer
        c.menu.panel(c, "setup presets", PANEL_BOX, GOLD, (4, 13, 27, 24))
        c.box(PANEL_BOX.move(4, 5), BG)
        c.box(PANEL_BOX, PANEL, GOLD)
        c.box((241, 174, 365, 32), INK, LINE)
        c.text(self.query or "Type to filter presets", 252, 180, 16, WHITE if self.query else MUTED, width=344)
        c.text(f"{self.index+1 if self.names else 0} / {len(self.names)}", 630, 181, 16, MINT)
        if not self.names:
            c.text("No matching preset", 261, 292, 17, GOLD, True)
        for i, name in enumerate(self.names[self.start:self.start + COUNT]):
            rect = slot(i)
            active = self.start + i == self.index
            lift = part_tile(c, rect, 57, active=active)
            if self.form.kind == "load" and name in self.form.app.catalog:
                draw_part_icon(c, self.form.app.catalog[name], pg.Rect(248, rect.y+5+lift, 45, 28))
            else:
                picture = icon({"feed": "bolt", "load": "tools"}.get(self.form.kind, "battery"))
                c.screen.blit(picture, picture.get_rect(center=(270, rect.centery + lift)))
            c.text(name, 309, rect.y + 8, 16, WHITE, width=384)
            if name == self.form.selector.text:
                c.box((705, rect.y + 14, 9, 9), MINT, INK)
            c.targets.append((rect, lambda n=name: self.form.choose(n)))
            if active:
                y = round(c.menu.slide(c, "preset row", rect.centery))
                for j in range(5):
                    c.box((226, y - 7 + j * 3, 11 - 4 * abs(2-j), 3), GOLD)
        for rect, label, action in self.commands():
            fill, ink = (MINT, INK) if rect == RESET else (TILE, WHITE)
            c.button(rect, label, action, fill, ink, picture="back" if rect == BACK else None)
