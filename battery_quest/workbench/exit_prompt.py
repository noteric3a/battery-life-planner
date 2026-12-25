"""Save choices over the exact screen that was visible at the close request."""

import pygame as pg

from battery_quest.common.console import GOLD, INK, LINE, MINT, MUTED, PANEL, RED, TILE, WHITE
from battery_quest.common.menu_motion import ease
from battery_quest.workbench.preferences import MODIFIERS


CHOICES = (pg.Rect(365, 413, 155, 42), pg.Rect(534, 413, 184, 42), pg.Rect(732, 413, 183, 42))
PANEL_BOX = pg.Rect(339, 255, 602, 252)


class QuitPrompt:
    """Keep a record of partial saves, so a retry only writes outstanding work."""

    def __init__(self, c, pending):
        self.scene = c.screen.copy()
        self.names = tuple(name for name, _ in pending)
        self.failed = ()
        self.tried = None
        self.index = 0
        self.pointer = (-1, -1)
        c.press_point = None
        c.targets.clear()

    def retry(self, app):
        self.index = 2
        self.failed = tuple(name for name, save in app.pending_quit_saves() if not save())
        if not self.failed:
            app.quit()
            return
        self.tried = app.canvas.animation_time
        app.quit_error = f"Could not save {', '.join(self.failed)}. Your work is still here."

    def event(self, app, event):
        """Hover cannot select the discard action for a keyboard user."""
        if event.type == pg.WINDOWFOCUSLOST:
            self.index = 0
            self.pointer = (-1, -1)
        elif event.type == pg.MOUSEMOTION:
            self.pointer = event.pos
        elif event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            self.pointer = event.pos
            app.canvas.hit(event.pos)
        elif event.type == pg.KEYDOWN:
            key = event.key
            mod = getattr(event, "mod", 0) & MODIFIERS
            if getattr(event, "repeat", False) or mod and not (key == pg.K_TAB and not mod & ~pg.KMOD_SHIFT):
                return
            self.pointer = (-1, -1)
            if key == pg.K_ESCAPE:
                app.cancel_quit()
            elif key in (pg.K_LEFT, pg.K_RIGHT, pg.K_TAB):
                direction = -1 if key == pg.K_LEFT or mod & pg.KMOD_SHIFT else 1
                self.index = (self.index + direction) % len(CHOICES)
            elif key in (pg.K_HOME, pg.K_END):
                self.index = 0 if key == pg.K_HOME else len(CHOICES) - 1
            elif key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE):
                app.canvas.hit(CHOICES[self.index].center)

    def file_badge(self, c, phase):
        """Slide a label into the disk and mark a failed write at the drive light."""
        x, y = 366, 273
        c.box((x, y, 48, 48), INK)
        c.box((x + 4, y + 4, 40, 40), TILE if self.failed else "#3e6680")
        c.box((x + 12, y + 4, 24, 13), MUTED)
        c.box((x + 26, y + 4, 5, 10), INK)
        y += round((1 - phase) * 8)
        c.box((x + 9, y + 23, 30, 21), WHITE)
        c.box((x + 13, y + 28, 22, 3), LINE)
        c.box((x + 13, y + 35, 13, 3), LINE)
        if self.failed:
            c.box((x + 32, y + 25, 19, 23), RED, INK)
            c.box((x + 40, y + 29, 4, 9), INK)
            c.box((x + 40, y + 40, 4, 4), INK)

    def draw(self, app):
        c = app.canvas
        c.screen.blit(self.scene, (0, 0))
        c.targets.clear()
        c.pointer_override = self.pointer
        accent = RED if self.failed else GOLD
        opening = c.menu.panel(c, "quit", PANEL_BOX, accent, (4, 12, 21, 161))
        phase = opening if self.tried is None else ease(c.animation_time - self.tried, .25)
        if c.reduced_motion:
            phase = 1
        c.box(PANEL_BOX.move(4, 5), "#071524")
        c.box(PANEL_BOX, PANEL, LINE)
        c.box((PANEL_BOX.x, PANEL_BOX.y, PANEL_BOX.w, 4), accent)
        self.file_badge(c, phase)
        heading = "Save incomplete" if self.failed else "Save before quitting?"
        c.text(heading, 428, 274, 18, WHITE, True)
        note = "Your work is still here. Retry or keep editing." if self.failed else "Quitting without saving discards unsaved changes."
        c.text(note, 428, 301, 16, MUTED)
        for i, name in enumerate(self.names):
            saved = self.tried is not None and name not in self.failed
            label = "Saved" if saved else "Failed" if self.failed else "Unsaved"
            ink = MINT if saved else accent
            rect = pg.Rect(365 + 280 * (i % 2), 332 + 34 * (i // 2), 270, 30)
            if len(self.names) == 1:
                rect.width = 550
            if len(self.names) <= 2:
                rect.y += 14
            c.box(rect, INK, LINE)
            c.box((rect.x, rect.y, 4, round(rect.h * phase)), ink)
            c.text(name[0].upper() + name[1:], rect.x + 13, rect.y + 5, 16, WHITE)
            c.text(label, rect.right - 85, rect.y + 5, 16, ink)
        c.button(CHOICES[0], "Keep editing", app.cancel_quit)
        c.button(CHOICES[1], "Quit without saving", app.quit, TILE, "#ffd7cb")
        c.button(CHOICES[2], "Retry and quit" if self.failed else "Save and quit", app.save_and_quit, MINT, INK)
        focus = CHOICES[self.index]
        pg.draw.rect(c.screen, GOLD, focus.inflate(6, 6), 2)
        x = round(c.menu.slide(c, "quit selection", focus.centerx))
        for i, width in enumerate((4, 10, 16)):
            c.box((x - width // 2, 461 + 3 * i, width, 3), GOLD)
        c.text("Left / Right or Tab to choose     ·     Enter to select     ·     Esc to return", 366, 476, 15, MUTED)
        c.draw_feedback()
        c.pointer_override = None
