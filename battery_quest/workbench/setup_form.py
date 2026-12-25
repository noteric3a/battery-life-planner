"""Game controls around the same native, selectable Pygame GUI text entries."""

from dataclasses import dataclass

import pygame as pg
import pygame_gui as gui
from pygame_gui.elements import UITextEntryLine

from battery_quest.workbench import setup_art
from battery_quest.workbench.preset_picker import PresetPicker

ENTER = pg.K_RETURN, pg.K_KP_ENTER
SHORTCUT = pg.KMOD_CTRL | pg.KMOD_GUI


@dataclass(eq=False)
class Button:
    text: str
    rect: pg.Rect
    icon: str
    role: str
    choices: tuple = ()

    def get_abs_rect(self):
        return self.rect


class FieldError(ValueError):
    def __init__(self, key, message):
        super().__init__(message)
        self.key = key


class SetupForm:
    """Keep the draft, focus and visible actions local to one live form."""

    def __init__(self, app, kind, title, blurb=""):
        self.app = app
        self.title, self.kind, self.blurb = title, kind, blurb
        self.fields, self.actions, self.menus = {}, {}, {}
        self.rows, self.controls = [], []
        self.presets = {}
        self.primary = self.focus = self.picker = self.selector = None
        self.profile = None
        self.original_profile = None
        self.import_preview = None
        self.board_covers = ()
        self.parent = None
        self.discard_prompt = False
        self.issue, self.invalid, self.changed = "", None, None
        self.rejected = self.edited = -1
        self.pointer = (-1, -1)
        self.active = True
        self.painted = False
        self.suspended = False
        self.dismiss = self.kill
        self.start = app.canvas.animation_time
        self.focus_time = self.start
        app.manager.set_focus_set(None)
        app.canvas.targets.clear()

    def alive(self):
        return self.active

    def kill(self):
        self.active = False
        self.app.manager.set_focus_set(None)
        for field in self.fields.values():
            field.kill()
        self.app.canvas.targets.clear()

    def hide(self):
        self.app.manager.set_focus_set(None)
        for field in self.fields.values():
            field.hide()

    def show(self):
        for field in self.fields.values():
            field.show()
        self.select(self.focus)

    def row_rect(self):
        return pg.Rect(436, 189 + len(self.rows) * 51, 294, 37)

    def field(self, key, label, value):
        entry = UITextEntryLine(self.row_rect(), self.app.manager, initial_text=str(value) if value is not None else "")
        if self.app.canvas.reduced_motion:
            entry.cursor_blink_delay_after_moving = float("inf")
        self.fields[key] = entry
        self.rows.append((label, entry))
        self.controls.append(entry)

    def menu(self, label, choices, value, action):
        self.selector = Button(value, self.row_rect(), None, "menu", tuple(choices))
        self.menus[self.selector] = action
        self.rows.append((label, self.selector))
        self.controls.append(self.selector)

    def button(self, text, role, icon, action, *, rect=None):
        rect = rect or setup_art.action_rect(self.kind, role)
        button = Button(text, rect, icon, role)
        self.actions[button] = action
        self.controls.append(button)
        if role == "primary":
            self.primary = button
        return button

    def samples(self, key, values):
        """Match a quick value to the same editable field as a hand-entered value."""
        for index, (label, value) in enumerate(values):
            rect = setup_art.sample_rect(self.kind, index, len(values))
            item = Button(label, rect, None, "sample")
            self.presets[item] = self.fields[key], value
            self.controls.append(item)

    def ready(self):
        self.initial_values = self.values()
        first = self.controls[0]
        if self.kind != "help":
            cancel = self.button("Cancel [Esc]", "cancel", "back", self.dismiss)
            if self.kind in ("confirm", "import", "leave"):
                first = cancel
        self.select(first)

    def values(self):
        return (self.selector.text if self.selector else None, *(f.get_text() for f in self.fields.values()))

    def select(self, item, *, by_mouse=False):
        if self.focus is not item:
            self.focus_time = self.app.canvas.animation_time
        self.focus = item
        field = item if isinstance(item, UITextEntryLine) else None
        self.app.manager.set_focus_set(field)
        if field is not None and not by_mouse:
            field.edit_position = len(field.get_text())
            field.select_range = [0, field.edit_position]
            field.cursor_has_moved_recently = True
            # The native entry resolves caret placement after repainting.
            # Resolve that first so the next displayed frame is already final.
            field.update(0)

    def cycle(self, step):
        i = self.controls.index(self.focus) if self.focus is not None else -1
        self.select(self.controls[(i + step) % len(self.controls)])

    def change(self, control):
        self.changed = control
        self.edited = self.app.canvas.animation_time
        if self.invalid is control or control is self.selector or self.invalid is None:
            self.issue, self.invalid = "", None

    def choose(self, name):
        item = self.selector
        if name not in item.choices:
            return
        self.picker = None
        self.app.canvas.targets.clear()
        item.text = name
        self.menus[item](name)
        self.select(item)
        self.change(item)

    def activate(self, item):
        if not self.active:
            return
        self.select(item)
        c = self.app.canvas
        c.press(item.rect.center)
        if item in self.menus:
            c.targets.clear()
            self.picker = PresetPicker(self)
            return
        if item in self.presets:
            field, value = self.presets[item]
            field.set_text(value)
            self.change(field)
            return
        try:
            self.actions[item]()
        except ValueError as error:
            self.issue = str(error)
            self.invalid = self.fields.get(getattr(error, "key", None), self.selector)
            if self.invalid is not None:
                self.select(self.invalid)
            self.rejected = c.animation_time

    def edit(self, event):
        field = self.focus
        if not isinstance(field, UITextEntryLine):
            return
        value = field.get_text()
        field.process_event(event)
        if field.cursor_has_moved_recently:
            field.update(0)
        if value != field.get_text():
            self.change(field)

    def key(self, event):
        key, mod = event.key, getattr(event, "mod", 0)
        repeat = getattr(event, "repeat", False)
        if mod & pg.KMOD_ALT:
            return
        if mod & SHORTCUT:
            if key in (*ENTER, pg.K_s):
                if not repeat and not mod & pg.KMOD_SHIFT and self.primary and self.rows:
                    self.activate(self.primary)
            else:
                self.edit(event)
            return
        self.pointer = (-1, -1)
        if key == pg.K_ESCAPE and not repeat:
            self.dismiss()
        elif key in (pg.K_TAB, pg.K_UP, pg.K_DOWN):
            self.cycle(-1 if key == pg.K_UP or key == pg.K_TAB and mod & pg.KMOD_SHIFT else 1)
        elif key in (pg.K_LEFT, pg.K_RIGHT) and isinstance(self.focus, Button):
            delta = 1 if key == pg.K_RIGHT else -1
            if self.focus in self.menus:
                choices = self.focus.choices
                self.choose(choices[(choices.index(self.focus.text) + delta) % len(choices)])
            else:
                self.cycle(delta)
        elif key in ENTER:
            if repeat or mod & pg.KMOD_SHIFT:
                return
            if isinstance(self.focus, Button):
                self.activate(self.focus)
            else:
                # Enter from the last entry goes straight to Save. Tab still
                # visits all the quick picks, including the sample resistances.
                next_item = self.controls[self.controls.index(self.focus) + 1]
                self.select(self.primary if next_item in self.presets else next_item)
        else:
            self.edit(event)

    def event(self, event):
        """Route input before the main editor, including clicks between controls."""
        element = getattr(event, "ui_element", None)
        if event.type in (pg.WINDOWLEAVE, pg.WINDOWFOCUSLOST):
            self.pointer = (-1, -1)
            if self.picker:
                self.picker.pointer = self.pointer
            if event.type == pg.WINDOWFOCUSLOST:
                self.suspended = True
                self.app.manager.set_focus_set(None)
        elif event.type == pg.WINDOWFOCUSGAINED:
            self.suspended = False
            if isinstance(self.focus, UITextEntryLine):
                self.select(self.focus, by_mouse=True)
        elif self.suspended:
            return
        elif self.import_preview and not self.painted:
            # Keys and clicks queued on the file picker must not select an unseen import action.
            if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE:
                self.key(event)
        elif self.picker:
            self.picker.event(event)
        elif event.type == gui.UI_BUTTON_PRESSED and element in self.actions:
            self.activate(element)
        elif event.type == gui.UI_DROP_DOWN_MENU_CHANGED and element in self.menus:
            self.choose(event.text)
        elif event.type == gui.UI_WINDOW_CLOSE and element is self:
            self.dismiss()
        elif event.type == pg.KEYDOWN:
            self.key(event)
        elif event.type in (pg.KEYUP, pg.TEXTINPUT, pg.MOUSEBUTTONUP):
            self.edit(event)
        elif event.type == pg.MOUSEMOTION:
            self.pointer = event.pos
            self.edit(event)
        elif event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            self.pointer = event.pos
            for item in self.controls:
                if item.get_abs_rect().collidepoint(event.pos):
                    if isinstance(item, Button):
                        self.activate(item)
                    else:
                        self.select(item, by_mouse=True)
                        self.edit(event)
                    break

    def paint(self, c):
        setup_art.draw(self, c)

    def draw(self, c):
        pointer, buttons = c.pointer_override, c.board_buttons
        c.pointer_override, c.board_buttons = self.pointer, True
        c.targets.clear()
        self.paint(c)
        self.app.manager.draw_ui(c.screen)
        if self.picker:
            c.targets.clear()
            self.picker.draw(c)
        c.pointer_override, c.board_buttons = pointer, buttons
        self.painted = True
