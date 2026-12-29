"""Keyboard navigation for the task sheet and the row of bench tools."""

from functools import partial

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, MINT
from battery_quest.common.menu_motion import ease
from battery_quest.island.island_check import check_item
from battery_quest.island.island_choices import MODIFIERS
from battery_quest.island.island_hint import EXPLAIN, HELP_BUTTON, REVIEW
from battery_quest.island.island_table import TABLE_BUTTON
from battery_quest.workbench import part_controls

SHORTCUTS = {pg.K_F4: "tasks", pg.K_F5: "tools"}
CHECKLIST = pg.Rect(16, 73, 909, 78)
SPEECH = pg.Rect(16, 720, 909, 57)
SETTINGS = "settings"
TIDY = "tidy"
RESHAPE = "reshape"
CHOOSE = ("TAB/ARROWS", "Choose")
SELECT = ("ENTER", "Select")
CLOSE = ("ESC", "Close")


def highlight(c, focus, changed):
    """Move a bright pixel across the selected button without moving its hit area."""
    progress = 1 if c.reduced_motion else ease(c.animation_time - changed)
    edge = focus.inflate(4, 4)
    pg.draw.rect(c.screen, INK, edge.inflate(2, 2), 2)
    pg.draw.rect(c.screen, GOLD, edge, 2)
    if progress < 1:
        c.box((edge.x + round((edge.w - 20) * progress), edge.top, 20, 3), MINT)


def tool_row(sandbox):
    left = 310 if sandbox else 444
    return pg.Rect(left, 10, 927 - left, 55)


def actions(c, name, sandbox, *, tidy=False, zoom=(), reshape=False):
    """Read the actual current buttons, including optional goals and paid hints."""
    if name == "tools":
        row = tool_row(sandbox)
        tools = [r for r, _ in c.targets if row.contains(r)]
        return [*zoom, *sorted(tools, key=lambda r: r.x), *([TIDY] if tidy else []),
                *([RESHAPE] if reshape else []), SETTINGS]
    goals = [r for r, _ in c.targets if CHECKLIST.contains(r) or SPEECH.contains(r)]
    goals.sort(key=lambda r: (r.y, r.x))
    if not sandbox:
        for button in (TABLE_BUTTON, HELP_BUTTON):
            if any(r == button for r, _ in c.targets):
                goals.append(button)
    return goals


class DrawerKeys:
    def __init__(self):
        self.focus = None
        self.changed = -1
        self.action_shown = False
        self.pressed = None
        self.press_at = -1

    def legend(self, c, keys, area=(128, 31, 648, 30)):
        """Separate the shortcuts, including when arrows review an earlier hint."""
        k = self.pressed
        active = None
        if k in (*part_controls.ACCEPT, pg.K_SPACE):
            active = "ENTER"
        elif k in (pg.K_PAGEUP, pg.K_PAGEDOWN):
            active = "PGUP/DN"
        elif k == pg.K_TAB or k in part_controls.STEPS:
            if keys[0][0] == "LEFT/RIGHT":
                active = "LEFT/RIGHT" if k in (pg.K_LEFT, pg.K_RIGHT) else "TAB"
            else:
                active = "TAB/ARROWS" if keys[0][0] == "TAB/ARROWS" else "ARROWS"
        board_text.key_row(c, area, keys, active, c.animation_time - self.press_at)

    def select(self, c, item):
        self.focus = item
        self.changed = c.animation_time
        self.action_shown = False

    def task_accept(self, g):
        """Describe the focused task check, including its pause notice."""
        for rect, action in g.c.targets:
            if rect == self.focus and isinstance(action, partial) and action.func == check_item:
                if not action.args[1] or g.can_record or g.can_log_reading:
                    return "ENTER", "Check paused" if g.check_paused else g.check_caption
        return SELECT

    def key(self, workspace, app, g, event):
        k, mod = event.key, getattr(event, "mod", 0)
        name = workspace.drawer
        c, sandbox = app.canvas, g is not app.campaign
        repeat = getattr(event, "repeat", False)
        if k == pg.K_l and mod & pg.KMOD_CTRL and (name or workspace.last_drawer):
            if name == "tools" and not repeat and not mod & (MODIFIERS & ~pg.KMOD_CTRL):
                workspace.use_tidy(app, g)
            return True
        if name and not mod & (MODIFIERS & ~pg.KMOD_SHIFT):
            self.pressed, self.press_at = k, c.animation_time
        if k in SHORTCUTS:
            handle = SHORTCUTS[k]
            available = (handle == "tasks" and not sandbox and g.number if workspace.panels
                         else handle in workspace.controls)
            if (not repeat and not mod & MODIFIERS and available and g.mode == "play"
                    and not (g.drag or g.view.pan_button or g.view.space)):
                workspace.toggle(handle, c)
                workspace.cursor = (-1, -1)
                g.pointer = g.view.cursor = (-1, -1)
                g.inspecting = None
                if workspace.drawer and (handle != "tools" or not workspace.zoom_end(g)):
                    items = actions(c, handle, sandbox)
                    if items and items[0] != HELP_BUTTON:
                        self.select(c, items[0])
            return True
        if name not in ("tasks", "tools"):
            return False
        if k in (pg.K_LSHIFT, pg.K_RSHIFT, pg.K_LCTRL, pg.K_RCTRL, pg.K_LALT, pg.K_RALT):
            return True
        if name == "tasks" and not sandbox and g.hints and k in (pg.K_LEFT, pg.K_RIGHT):
            if not repeat and not mod & MODIFIERS:
                button = REVIEW[k == pg.K_RIGHT]
                self.select(c, button)
                c.hit(button.center)
                g.drafts.save(g)
            return True
        accept = k in (*part_controls.ACCEPT, pg.K_SPACE)
        if not accept and k not in (pg.K_TAB, pg.K_HOME, pg.K_END, *part_controls.STEPS):
            return False
        if mod & (MODIFIERS & ~pg.KMOD_SHIFT if k == pg.K_TAB else MODIFIERS):
            return True
        workspace.cursor = (-1, -1)
        zoom = workspace.zoom_buttons(g)
        if name == "tools" and workspace.zoom_end(g) and not zoom:
            return True
        items = actions(c, name, sandbox, tidy=workspace.tidy_available(g), zoom=zoom,
                        reshape=workspace.reshape_available(g))
        if not items:
            if accept and not repeat:
                workspace.toggle(name, c)
            return True
        if not accept:
            back = k in (pg.K_UP, pg.K_LEFT) or k == pg.K_TAB and mod & pg.KMOD_SHIFT
            if k in (pg.K_HOME, pg.K_END) or self.focus not in items:
                index = -1 if back or k == pg.K_END else 0
            else:
                index = (items.index(self.focus) + (-1 if back else 1)) % len(items)
            self.select(c, items[index])
            return True
        if repeat:
            return True
        if self.focus not in items:
            # A ready task can be accepted after opening Tasks with the mouse too.
            # Never infer a hint purchase or discard a loose end.
            record = (self.focus is None and k in part_controls.ACCEPT and name == "tasks"
                      and not sandbox and CHECKLIST.contains(items[0]) and g.can_record
                      and not g.input_pause and g.tips is None and not workspace.contacts.target
                      and workspace.progress(c, workspace.drawer_at) == 1)
            self.select(c, items[0])
            if not record:
                return True
        item = self.focus
        if (name == "tasks" and not sandbox and g.number and (CHECKLIST.contains(item) or item == EXPLAIN)
                and not workspace.task_visible(item)):
            # F4 and Enter can arrive before the first paint, even in reduced motion.
            return True
        if item == SETTINGS:
            app.toggle_settings()
        elif item == TIDY:
            workspace.use_tidy(app, g)
        elif item == RESHAPE:
            workspace.use_reshape(c, g)
        elif item in zoom:
            workspace.use_wire_zoom(c, g, item)
        elif item in REVIEW:
            c.hit(item.center)
            g.drafts.save(g)
        elif item not in (TABLE_BUTTON, HELP_BUTTON) or self.action_shown:
            workspace.toggle(name, c)
            part_controls.select_at(app, item.center)
        return True

    def draw(self, workspace, c):
        if self.focus is None:
            return
        if self.focus == SETTINGS:
            focus = workspace.options
        elif self.focus == TIDY:
            focus = workspace.tidy_control
            if focus is None:
                return
        elif self.focus == RESHAPE:
            focus = workspace.reshape_control
            if focus is None:
                return
        elif any(rect == self.focus for rect, _ in workspace.wire_zoom):
            focus = self.focus
        else:
            pos = workspace.project(self.focus.center)
            if pos is None:
                return
            focus = next((r.window for r in workspace.raised if r.native == self.focus), None)
            if focus is None:
                focus = self.focus.copy()
                focus.center = pos
        highlight(c, focus, self.changed)
        # Input can arrive in a batch before the first draw, even in steady mode.
        if self.focus in (TABLE_BUTTON, HELP_BUTTON) and workspace.progress(c, workspace.drawer_at) == 1:
            self.action_shown = True
