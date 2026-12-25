"""Compare the proposed pin layout while preserving the live Edit load draft."""

import pygame as pg

from battery_quest.common.console import GOLD, MINT, MUTED
from battery_quest.workbench.part_change import PartChange
from battery_quest.workbench.planner_window import LARGE
from battery_quest.workbench.setup_art import draw_actions
from battery_quest.workbench.setup_form import SHORTCUT, SetupForm


class LoadReview(SetupForm):
    """Esc returns to the draft. Only Apply can change the board or its history."""

    def __init__(self, parent, ref, name, profile):
        app = parent.app
        super().__init__(app, "footprint", "Review part")
        self.parent = parent
        self.change = PartChange(app.edits, ref)
        self.change.plan(app.edits, name, profile)
        self.change.prepare_views(app.bench)
        parent.hide()
        self.dismiss = self.back
        self.presented = False
        self.button("Back to draft [Esc]", "cancel", "back", self.back, rect=pg.Rect(26, 703, 258, 42))
        self.compare = self.button("After [A]", "compare", "replay", self.flip, rect=pg.Rect(751, 703, 212, 42))
        self.button("Apply change", "primary", "swap", self.apply, rect=pg.Rect(986, 703, 268, 42))
        self.select(self.compare)

    def back(self):
        self.kill()
        self.app.dialogs.window = self.parent
        self.parent.show()

    def flip(self):
        self.change.flip_view(self.app.canvas)
        self.compare.text = "Before [A]" if self.change.after else "After [A]"

    def apply(self):
        if self.presented:
            self.change.install(self.app.edits)
            self.kill()
            self.parent.kill()

    def key(self, event):
        mod = getattr(event, "mod", 0)
        if not self.presented and event.key != pg.K_ESCAPE:
            return
        if event.key == pg.K_a and not mod & (SHORTCUT | pg.KMOD_SHIFT | pg.KMOD_ALT):
            if not getattr(event, "repeat", False):
                self.activate(self.compare)
        elif event.key == pg.K_z and mod & SHORTCUT:
            self.back()
        else:
            super().key(event)

    def paint(self, c):
        self.change.draw_view(self.app.edits, LARGE)
        self.change.warning(c, 311, 714)
        after = bool(self.change.after)
        c.text("AFTER" if after else "BEFORE", 28, 758, 14, MINT if after else GOLD, True)
        c.text("A   Compare     Left / Right   Choose     Enter   Select     Esc   Return to the draft without changing the board.",
               150, 756, 15, MUTED, width=1090)
        draw_actions(self, c)
        self.presented = True
