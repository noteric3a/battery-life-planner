"""Controls for browsing the six visible parts, including search and placement."""

from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.common.menu_keys import ARROWS
from battery_quest.workbench import workbench_ui as ui


ROW = pg.Rect(348, 652, 908, 37)
BUTTONS = {
    pg.K_UP: pg.Rect(404, 652, 43, 37), pg.K_DOWN: pg.Rect(452, 652, 43, 37),
    pg.K_LEFT: pg.Rect(603, 652, 43, 37), pg.K_RIGHT: pg.Rect(651, 652, 43, 37),
    pg.K_RETURN: pg.Rect(708, 652, 179, 37), pg.K_f: pg.Rect(895, 652, 197, 37),
    pg.K_F2: pg.Rect(1100, 652, 156, 37),
}


class LibraryKeys:
    def __init__(self):
        self.index = None
        self.pressed = None
        self.since = -1
        self.query = None
        self.typed_at = -1

    @staticmethod
    def holding(app):
        b = app.bench
        return bool(b.pending or b.armed or app.edits.box_mode or app.edits.join_mode)

    def browsing(self, app):
        # Searching takes focus from an idle wire cursor. A loose end or
        # a part already in hand keeps the next Enter for its original task.
        return not self.holding(app) and (not app.bench.cursor.target or self.index is not None)

    def point(self, app, event):
        """Keep the highlighted row on the trip from its card to Pick."""
        if event.type == pg.MOUSEBUTTONDOWN and not ROW.collidepoint(event.pos) and not app.edits.swap:
            self.index = None
        if app.edits.swap and self.index is None and not app.search.is_focused:
            self.start(app)
        if (event.type != pg.MOUSEMOTION or not ui.CATALOG_RECT.collidepoint(event.pos)
                or not self.browsing(app) or app.search.is_focused or app.planner.busy(app.bench)):
            return
        for row in range(ui.PAGE_SIZE):
            if ui.card_rect(row).collidepoint(event.pos):
                i = app.library_page * ui.PAGE_SIZE + row
                if i < len(ui.filtered_parts(app)):
                    self.index = i
                break

    def press(self, app, key):
        self.pressed = key
        self.since = app.canvas.animation_time

    def search(self, app):
        app.planner.dock(app, True)
        self.index = None
        app.search.show()
        app.manager.set_focus_set(app.search)
        self.press(app, pg.K_f)

    def sync_query(self, app):
        """The native field changes before its deferred text-change event arrives."""
        query = app.search.get_text() if app.search.is_focused else None
        if query != self.query:
            self.query = query
            if query is not None:
                app.library_page = 0
                self.index = None
                self.typed_at = app.canvas.animation_time

    def finish_search(self, app, clear=False):
        app.manager.set_focus_set(None)
        app.library_page = 0
        self.index = None
        if clear:
            app.clear_search()
        elif not self.holding(app):
            if not app.edits.replacing and not ui.filtered_parts(app):
                app.reset_library()
            self.start(app)
        self.press(app, pg.K_f if clear else pg.K_RETURN)

    def click(self, app, key, searching):
        if not app.planner.panels or app.planner.busy(app.bench):
            return
        if key == pg.K_F2:
            if app.edits.swap:
                app.edits.swap.close(app.edits, wide=True)
            else:
                app.planner.dock(app, False)
        elif searching:
            # The native entry releases focus on mouse-down, before the
            # game receives the click. Use the action the player could see.
            self.finish_search(app, clear=key == pg.K_f)
            app.canvas.targets.clear()
        elif key == pg.K_f:
            self.search(app)
            app.canvas.targets.clear()
        elif self.browsing(app):
            self.navigate(app, key)
        if key not in ARROWS:
            # Pick and Board expose sockets. Results exposes Pick, and the
            # same spot starts a new search or clears the previous filter.
            self.guard_click(app)

    @staticmethod
    def guard_click(app):
        app.dismiss_press = app.planner.pointer, app.canvas.animation_time, app.active_dialog()

    def show_all(self, app):
        """Don't let a second press pick up the card under Show all."""
        app.reset_library()
        self.guard_click(app)

    def draw(self, app, *, installed=False):
        c = app.canvas
        searching = app.search.is_focused
        count = len(ui.filtered_parts(app))
        if searching:
            self.draw_search(app, count)
            confirm = "Resume" if self.holding(app) else "Results"
        else:
            c.text("Part", 354, 661, 16, WHITE)
            c.text("Category", 518, 661, 16, WHITE)
            confirm = "Preview" if app.edits.swap else "Pick"
            if installed:
                confirm = "Keep"
        if not count and not self.holding(app):
            confirm = "Done" if searching and app.edits.swap else "Show all"
        for key, rect in BUTTONS.items():
            if searching and key in ARROWS:
                continue
            fill, ink, picture, label = TILE, WHITE, ARROWS.get(key), ""
            if key == pg.K_RETURN:
                fill, ink, label = GOLD, INK, confirm + " [Enter]"
                picture = {"Pick": "parts", "Keep": "back", "Preview": "preview"}.get(confirm)
            elif key == pg.K_f:
                fill, ink = MINT, INK
                picture, label = ("erase", "Clear [Esc]") if searching else ("lens", "Search [Ctrl+F]")
            elif key == pg.K_F2:
                picture, label = "board", "Board [F2]"
            age = c.animation_time - self.since if key == self.pressed else -1
            c.game_button(rect, label, partial(self.click, app, key, searching), fill, ink,
                          picture=picture, age=age, muted=not count and key in (pg.K_UP, pg.K_DOWN))

    def draw_search(self, app, count):
        """Sweep below the input without covering the caret or the first card."""
        c = app.canvas
        tint = MINT if count else GOLD
        label = "1 match" if count == 1 else f"{count} matches"
        group = "all parts" if app.category == "All" else app.category
        c.text("Search", 356, 661, 16, tint)
        c.text(f"{label} in {group}", 437, 661, 16, WHITE)
        c.box((35, 241, 157, 3), tint)
        t = (c.animation_time - self.typed_at) / .23
        if not c.reduced_motion and 0 <= t < 1:
            x = 36 + round(142 * (1 - (1 - t) ** 2))
            c.box((x, 241, 13, 3), INK)
            c.box((x + 5, 240, 7, 5), WHITE)

    def start(self, app):
        self.index = app.library_page * ui.PAGE_SIZE

    def key(self, app, event):
        key, mod = event.key, getattr(event, "mod", 0)
        if mod & (pg.KMOD_CTRL | pg.KMOD_GUI | pg.KMOD_ALT) or mod & pg.KMOD_SHIFT and key != pg.K_TAB:
            return False
        if key == pg.K_ESCAPE and not app.edits.replacing:
            app.planner.dock(app, False)
            return True
        if getattr(event, "repeat", False) and key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE):
            return True
        return self.navigate(app, key, reverse=bool(mod & pg.KMOD_SHIFT))

    def navigate(self, app, key, *, reverse=False):
        if key in (pg.K_KP_ENTER, pg.K_SPACE):
            key = pg.K_RETURN
        if key in BUTTONS or key == pg.K_TAB:
            self.press(app, (pg.K_UP if reverse else pg.K_DOWN) if key == pg.K_TAB else key)
        if key in (pg.K_LEFT, pg.K_RIGHT):
            i = ui.CATEGORIES.index(app.category)
            i = (i + (1 if key == pg.K_RIGHT else -1)) % len(ui.CATEGORIES)
            app.filter_parts(ui.CATEGORIES[i])
            app.canvas.press(ui.category_rect(i).center)
            self.start(app)
            return True
        accept = key == pg.K_RETURN
        if key not in (pg.K_DOWN, pg.K_UP, pg.K_TAB, pg.K_HOME, pg.K_END, pg.K_PAGEUP, pg.K_PAGEDOWN) and not accept:
            return False
        items = ui.filtered_parts(app)
        app.library_page = min(app.library_page, max(0, (len(items) - 1) // ui.PAGE_SIZE))
        if not items:
            if accept:
                app.canvas.press((131, 334))
                app.reset_library()
                self.start(app)
            return True
        if self.index is None or self.index >= len(items) or self.index // ui.PAGE_SIZE != app.library_page:
            self.start(app)
            for row in range(min(ui.PAGE_SIZE, len(items) - self.index)):
                if ui.card_rect(row).collidepoint(app.bench.pointer):
                    self.index += row
                    break
        if accept:
            name = items[self.index][0]
            app.canvas.press(ui.card_rect(self.index % ui.PAGE_SIZE).center)
            if app.edits.replacing:
                app.pick_part(name)
            else:
                app.bench.placement.start(app.bench, name)
                app.planner.dock(app, False)
            return True
        if key in (pg.K_HOME, pg.K_END):
            self.index = 0 if key == pg.K_HOME else len(items) - 1
        elif key in (pg.K_PAGEUP, pg.K_PAGEDOWN):
            step = -ui.PAGE_SIZE if key == pg.K_PAGEUP else ui.PAGE_SIZE
            self.index = max(0, min(self.index + step, len(items) - 1))
        else:
            step = -1 if key == pg.K_UP or reverse else 1
            self.index = (self.index + step) % len(items)
        app.library_page = self.index // ui.PAGE_SIZE
        return True
