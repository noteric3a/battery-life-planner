"""An in-place retry that does not take the player out of a circuit or a lab."""

from dataclasses import dataclass

import pygame as pg

from battery_quest.common.button_art import icon
from battery_quest.common.console import GOLD, INK, MINT, RED, WHITE, font
from battery_quest.common.menu_motion import ease
from battery_quest.island.island_progress import retry_progress_save
from battery_quest.workbench.preferences import MODIFIERS


@dataclass
class ProjectResult:
    """Give a project action a turn in the footer, even with library focus."""

    label: str
    message: str
    picture: str
    failed: bool
    start: float
    compact: str = ""

    def visible(self, app):
        return (app.view == "editor" and self.message == app.notice
                and app.canvas.animation_time - self.start < (5 if self.failed else 3)
                and not (app.pin_ref or app.edits.menu or app.lesson or app.dialogs.open
                         or app.edits.join_mode or app.edits.swap or app.planner and app.planner.drawer))

    def message_for(self, width):
        """Use setting names when the exact history values cannot fit."""
        if self.compact and font(15).size(self.message)[0] > width:
            return self.compact
        return self.message

    def draw(self, c, width):
        color = RED if self.failed else MINT
        area = pg.Rect(16, 737, width + 16, 39)
        c.box(area, "#49313a" if self.failed else "#133c40", color)
        phase = 1 if c.reduced_motion else ease(c.animation_time - self.start, .32)
        badge = icon(self.picture)
        c.screen.blit(badge, badge.get_rect(center=(40, 756 - round(7 * (1 - phase)))))
        c.text(self.label, 60, 749, 14, color, True)
        message_width = area.right - 219
        c.text(self.message_for(message_width)[:256], 205, 747, 15, WHITE, width=message_width)
        if phase < 1:
            c.box((area.x + round((area.w - 21) * phase), area.bottom - 4, 21, 3), WHITE)


class SaveStatus:
    """Temporarily use the title line, leaving the objective and all sockets visible."""

    def __init__(self):
        self.owner = self.rect = None
        self.failed = False
        self.changed = -1

    def update(self, game, sandbox):
        if game is not self.owner:
            self.owner = game
            self.failed = False
            self.changed = -1
        self.rect = None
        if game is None:
            return
        self.sandbox = sandbox
        failed = game.unsaved_edits if sandbox else bool(game.drafts.error or game.save_error)
        if failed != self.failed:
            self.changed = game.c.animation_time
            self.failed = failed

    def event(self, event):
        if self.rect is None or not self.failed:
            return False
        if event.type == pg.MOUSEBUTTONDOWN:
            if event.button != 1 or not self.rect.collidepoint(event.pos):
                return False
        elif event.type == pg.KEYDOWN:
            mod = getattr(event, "mod", 0) & MODIFIERS
            if event.key != pg.K_s or not mod & (pg.KMOD_CTRL | pg.KMOD_GUI) or mod & (pg.KMOD_ALT | pg.KMOD_SHIFT):
                return False
            if getattr(event, "repeat", False):
                return True
        else:
            return False
        g = self.owner
        self.changed = g.c.animation_time
        self.failed = not (g.autosave() if self.sandbox else retry_progress_save(g))
        return True

    def draw(self, c, pos, cursor):
        age = c.animation_time - self.changed
        if not self.failed and (self.changed < 0 or age >= 1.4):
            return False
        self.rect = box = pg.Rect(pos)
        if self.failed:
            label = "Unsaved   ·   Retry  [Ctrl+S]" if box.w >= 230 else "Unsaved · Retry" if box.w >= 143 else "Retry save"
        else:
            label = "Saved"
        color = RED if self.failed else MINT
        hot = self.failed and box.collidepoint(cursor)
        c.box(box, color, GOLD if hot else INK)
        text = font(15, True).render(label, True, INK)
        c.screen.blit(text, text.get_rect(center=box.center))
        if not c.reduced_motion and age < .32:
            x = box.x + round((box.w - 16) * ease(age, .32))
            c.box((x, box.bottom - 3, 16, 3), INK)
        return True
