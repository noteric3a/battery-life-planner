"""Browse board outputs without disturbing a loose wire, selection or camera."""

import pygame as pg

from battery_quest.common.console import GOLD, INK, LINE, MINT, MUTED, WHITE
from battery_quest.common.contact_motion import draw_contacts
from battery_quest.common.wiring import LOWER_PLUS, TOP_PLUS


BACK = pg.Rect(1084, 115, 172, 36)
ADD = pg.Rect(565, 225, 140, 34)
PREV = pg.Rect(51, 232, 29, 25)
NEXT = pg.Rect(156, 232, 29, 25)
FIND = pg.Rect(782, 638, 202, 36)
RAILS = (pg.Rect(61, 320, 628, 42), pg.Rect(61, 582, 628, 42))
LABELS = (pg.Rect(56, 274, 640, 32), pg.Rect(56, 637, 640, 32))
RAIL_PAGE = pg.Rect(33, 311, 671, 321)


class SupplyPanel:
    """Only an explicit edit changes the project. Find moves the breadboard cursor."""

    def __init__(self):
        self.page = 0
        self.pointer = (-1, -1)
        self.buttons = []
        self.focus = None
        self.changed = -1

    def open(self, app):
        self.page = app.bench.page
        self.pointer = (-1, -1)
        self.reset(app)

    def reset(self, app):
        self.buttons.clear()
        self.focus = None
        self.changed = app.canvas.animation_time
        app.canvas.targets.clear()

    def browse(self, app, direction):
        pages = sorted(app.bench.panels)
        if self.page not in pages:
            return
        index = pages.index(self.page) + direction
        if 0 <= index < len(pages):
            self.page = pages[index]
            self.reset(app)
            app.notice = ""
            app.canvas.press((PREV if direction < 0 else NEXT).center)

    def select(self, app, lower):
        if not app.bench.panels:
            return
        app.lower_rails = lower
        self.reset(app)
        app.notice = ""
        app.canvas.press(LABELS[lower].center)

    def add(self, app):
        app.bench.add_board()
        self.page = app.bench.page
        self.reset(app)

    def key(self, app, event):
        code, mod = event.key, getattr(event, "mod", 0)
        if mod & (pg.KMOD_ALT | pg.KMOD_CTRL | pg.KMOD_GUI) or mod & pg.KMOD_SHIFT and code != pg.K_TAB:
            return
        if getattr(event, "repeat", False) and code != pg.K_TAB:
            return
        self.pointer = (-1, -1)
        if code == pg.K_ESCAPE:
            app.canvas.press(BACK.center)
            app.back()
        elif code in (pg.K_UP, pg.K_DOWN):
            self.select(app, code == pg.K_DOWN)
        elif code in (pg.K_LEFT, pg.K_RIGHT):
            self.browse(app, 1 if code == pg.K_RIGHT else -1)
        elif code == pg.K_f and app.bench.panels:
            app.show_rails(self.page)
        elif code == pg.K_TAB and self.buttons:
            step = -1 if mod & pg.KMOD_SHIFT else 1
            index = self.buttons.index(self.focus) if self.focus in self.buttons else (-1 if step > 0 else 0)
            self.focus = self.buttons[(index + step) % len(self.buttons)]
        elif code in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE):
            if self.focus in self.buttons:
                app.canvas.hit(self.focus.center)
            elif self.buttons:
                self.focus = self.buttons[0]

    def event(self, app, event):
        if event.type == pg.KEYDOWN:
            self.key(app, event)
        elif event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN):
            self.pointer = event.pos
            self.focus = None
            if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
                app.canvas.hit(event.pos)
        elif event.type in (pg.WINDOWLEAVE, pg.WINDOWFOCUSLOST):
            self.pointer = (-1, -1)
            if event.type == pg.WINDOWFOCUSLOST:
                self.focus = None

    def draw_boards(self, app):
        c, b = app.canvas, app.bench
        pages = sorted(b.panels)
        if self.page not in pages:
            self.page = b.page
        if pages:
            i = pages.index(self.page)
            c.text(f"Board {self.page+1}", 87, 236, 14, WHITE)
            if i:
                c.button(PREV, "<", lambda: self.browse(app, -1))
            if i + 1 < len(pages):
                c.button(NEXT, ">", lambda: self.browse(app, 1))
            if len(pages) > 1:
                x = round(c.menu.slide(c, "supply page", 228 + 254 * i / (len(pages) - 1)))
                c.box((228, 242, 271, 4), LINE)
                c.box((x, 239, 17, 10), MINT, INK)
        c.button(ADD, "+ Add board", lambda: self.add(app))

    def draw_rails(self, app, lower, state):
        c = app.canvas
        rect, label = RAILS[lower], LABELS[lower]
        selected = app.lower_rails == lower
        if selected:
            pg.draw.rect(c.screen, "#007361", rect, 3)
            y = round(c.menu.slide(c, "selected rail", rect.centery))
            for i in range(5):
                c.box((34, y - 10 + 4 * i, 16 - 5 * abs(i - 2), 4), GOLD)
            age = (c.animation_time - self.changed) / .2
            if not c.reduced_motion and age < 1:
                draw_contacts(c.screen, age, [(rect, MINT, False)], [])
        elif rect.collidepoint(c.pointer) or label.collidepoint(c.pointer):
            pg.draw.rect(c.screen, "#956329", rect, 3)
        status, color = state
        name = "Bottom rails" if lower else "Top rails"
        c.text(name, 60, label.y + 5, 18, MINT if selected else WHITE)
        c.text(status, 204, label.y + 8, 15, color)
        for area in (rect, label):
            c.targets.append((area, lambda bank=lower: self.select(app, bank)))
        # Check actual networks, including rails powered from another board.
        nets, row = app.bench.nets, LOWER_PLUS if lower else TOP_PLUS
        for i, (sign, good) in enumerate((("+", "#ff957b"), ("−", "#8dd5ff"))):
            net = nets.root(("bus", self.page, row + i))
            short = net == nets.ground and net in nets.drives
            live = net == nets.ground if i else net in nets.drives
            tint = GOLD if short else good if live else MUTED
            x = 450 + i * 119
            c.box((x, label.y + 5, 108, 24), INK, LINE)
            message = "short" if short else "linked" if live else "open"
            c.text(sign + "  " + message, x + 9, label.y + 8, 15, tint)
        # Show only the actual default jumpers. A link via another board lights the
        # status lamp above but must never look like a local supply connection.
        for key, feed in app.bench.layout.feeds.items():
            if (feed.page, feed.lower) != (self.page, lower):
                continue
            for wire in feed.leads(key) & app.bench.layout.wires:
                end = next(e for e in wire if e[0] == "source")
                positive = end[2] == "+"
                y = (597 if lower else 335) + (0 if positive else 17)
                color = "#de514b" if positive else "#448bda"
                c.box((611, y-4, 67, 9), INK)
                c.box((611, y-2, 67, 5), color)
                if not c.reduced_motion and selected:
                    t = min(1, (c.animation_time - self.changed) / .28)
                    if 0 <= t < 1:
                        c.box((668-round(48*t), y-2, 6, 5), WHITE)
                for u in (612, 678):
                    c.box((u-5, y-5, 11, 11), INK)
                    c.box((u-3, y-3, 7, 7), color)
            break

    def finish(self, app):
        """Leave arrow controls out of the Tab order and keep the hit areas still."""
        c = app.canvas
        self.buttons = [r for r, _ in c.targets if r not in (*RAILS, *LABELS, PREV, NEXT, BACK, ADD)]
        self.buttons.sort(key=lambda r: (r.y, r.x))
        self.buttons.extend([ADD, BACK])
        if self.focus not in self.buttons:
            self.focus = None
        if self.focus:
            pg.draw.rect(c.screen, GOLD, self.focus.inflate(4, 4), 2)
            y = round(c.menu.slide(c, "supply action", self.focus.centery))
            x = round(c.menu.slide(c, "supply cursor", self.focus.left))
            c.box((x-8, y-6, 4, 12), GOLD)
        c.text("Tab / Shift+Tab   Choose a button     Enter   Select     Esc   Return to the board",
               26, 706, 16, MUTED)
        if app.bench.panels:
            c.text("F   Find the selected + rail", 995, 706, 16, MINT)
