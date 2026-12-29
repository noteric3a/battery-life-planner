"""A small, interruptible help menu that leaves the meter and both probes alone."""

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.console import INK, MINT, WHITE
from battery_quest.island.island_art import FOAM, center
from battery_quest.island.island_board import BOARD, address, point
from battery_quest.island.island_choices import MODIFIERS
from battery_quest.meter_bay.bench_board import guide_clearance
from battery_quest.meter_bay.meter_bay import BENCH_HINT, FIELD_GUIDE, tip_name
from battery_quest.workbench.drawer_keys import highlight


def placement(bay, frame, panels):
    """Use the instrument footer when docked, otherwise leave the aimed strip clear."""
    rect = pg.Rect(933, 590, 335, 184)
    if panels:
        return rect
    rect.bottomright = 919, frame.bottom - 8
    upper = rect.move(0, frame.top + 94 - rect.y)
    # Three spread-out probe positions can divide the lower half into four
    # narrow gaps. Put the same buttons in a row above the first test points.
    row = pg.Rect(308, frame.top + 6, 650, 94)
    for keep_parts in (True, False):
        for choice in (rect, upper, row):
            option = clear_space(bay, frame, choice, keep_parts=keep_parts)
            if option:
                return option
    return rect


def clear_space(bay, frame, rect, *, keep_parts=True):
    """Leave room for probes and components on both banks, including D and E."""
    s = bay.displayed
    contacts = []

    def project(pos):
        x, y = pos
        return (frame.x + round((x - BOARD.x) * frame.w / BOARD.w),
                frame.y + round((y - BOARD.y) * frame.h / BOARD.h))

    for h in (bay.aim.target, s.red, s.black):
        if h:
            contacts.append(pg.Rect(project(point(h)), (1, 1)).inflate(60, 60))
    # Never prefer an unobstructed component body over an accessible terminal.
    if keep_parts:
        for area in guide_clearance(s).occupied:
            corner = project(area.topleft)
            width, height = pg.Vector2(project(area.bottomright)) - corner
            if corner[1] + height >= rect.top - 5 and corner[1] <= rect.bottom + 13:
                contacts.append(pg.Rect(corner, (width, height)))
    candidates = [rect]
    for area in contacts:
        candidates += [rect.move(edge - rect.x, 0) for edge in (area.left - rect.w - 6, area.right + 6)]
    for edge in (frame.right - rect.w - 8, frame.left + 8):
        candidates.append(rect.move(edge - rect.x, 0))
    for option in candidates:
        if frame.contains(option) and option.inflate(10, 10).collidelist(contacts) == -1:
            return option
    return None


def hint_rect(panel):
    hint = BENCH_HINT.copy()
    hint.midtop = (panel.right - 163, panel.y + 42) if panel.w > 335 else (panel.centerx, panel.y + 95)
    return hint


def context(bay):
    s = bay.displayed
    if bay.aim.target and s.next_tip:
        where = address(bay.aim.target).split(" / ")[-1]
        return f"Aiming {s.next_tip} at {where}"
    if s.moving:
        return f"Moving {s.moving} from {tip_name(s.rig, getattr(s, s.moving))}"
    if s.logged:
        return "Saved   " + s.history[s.index]
    if s.red and s.black:
        return f"Red on {tip_name(s.rig, s.red)}    Black on {tip_name(s.rig, s.black)}"
    return s.lab.title


class LabHelp:
    def __init__(self):
        self.resume = pg.Rect(0, 0, 153, 40)
        self.focus = 0
        self.changed = -1
        self.hint_shown = False

    def select(self, c, index):
        self.focus = index
        self.changed = c.animation_time
        self.hint_shown = False

    def key(self, workspace, bay, event):
        """Consume bench commands until the player resumes or visits a reference."""
        key, mod = event.key, getattr(event, "mod", 0)
        if getattr(event, "repeat", False) or mod & (MODIFIERS & ~pg.KMOD_SHIFT if key == pg.K_TAB else MODIFIERS):
            return
        if key in (pg.K_ESCAPE, pg.K_F4, pg.K_F1, pg.K_F2):
            workspace.toggle("help", bay.c)
            if key == pg.K_F1:
                return event
            if key == pg.K_F2:
                workspace.toggle("guide", bay.c)
            return
        count = 2 if bay.session.logged else 3
        workspace.cursor = (-1, -1)
        if key in (pg.K_HOME, pg.K_END):
            self.select(bay.c, count - 1 if key == pg.K_END else 0)
        elif key in (pg.K_UP, pg.K_LEFT, pg.K_DOWN, pg.K_RIGHT, pg.K_TAB):
            back = key in (pg.K_UP, pg.K_LEFT) or mod & pg.KMOD_SHIFT
            self.select(bay.c, (self.focus + (-1 if back else 1)) % count)
        elif key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE):
            if self.focus == 2 and (not self.hint_shown or bay.session.logged):
                return
            workspace.toggle("help", bay.c)
            if self.focus == 1:
                return pg.event.Event(pg.KEYDOWN, key=pg.K_F1, mod=0)
            if self.focus == 2:
                return pg.event.Event(pg.MOUSEBUTTONDOWN, pos=BENCH_HINT.center, button=1)

    def draw(self, workspace, bay, rect, opened):
        c = bay.c
        x, y = rect.topleft
        row = rect.w > 335
        self.resume.topleft = x + 13, y + 42
        guide = FIELD_GUIDE.move(x + 173 - FIELD_GUIDE.x, y + 42 - FIELD_GUIDE.y)
        hint = hint_rect(rect)
        c.text("Level help", x + 14, y + 12, 16, MINT)
        c.text(context(bay), x + 103, y + 12, 16, WHITE, width=219)
        board_buttons.draw(c, self.resume, "Resume Esc", MINT, INK, picture="back",
                           hot=self.resume.collidepoint(workspace.cursor))
        workspace.fragment(c, FIELD_GUIDE.inflate(4, 6), (guide.x - 2, guide.y - 3), raised=True)
        if bay.session.logged:
            center(c, "Reading logged", hint.center, 17, MINT)
        else:
            workspace.fragment(c, BENCH_HINT.inflate(4, 6), (hint.x - 2, hint.y - 3), raised=True)
        guide_text = (hint.centerx, y + 21) if row else (rect.centerx, y + 160)
        center(c, "Tab or arrows     Enter selects", guide_text, 16, FOAM)
        focus = (self.resume, guide, hint)[self.focus]
        if self.focus == 2 and not bay.session.logged:
            self.hint_shown = opened
        if workspace.cursor == (-1, -1):
            highlight(c, focus, self.changed)
