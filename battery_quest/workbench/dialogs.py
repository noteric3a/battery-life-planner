"""Validated workbench drafts, game controls and the native KiCad file browser."""

import math
from dataclasses import replace
from html import unescape
from pathlib import Path

import pygame as pg
import pygame_gui as gui

from battery_quest.common.wiring import Feed, art_of
from battery_quest.planner.battery_packs import pack_name
from battery_quest.planner.breadboard import BATTERIES, Profile
from battery_quest.planner.power_model import Supply
from battery_quest.workbench.import_browser import ImportBrowser
from battery_quest.workbench.load_review import LoadReview
from battery_quest.workbench.part_change import attached_wires
from battery_quest.workbench.setup_art import IMPORT, SHADOW_OFFSET, SHORT
from battery_quest.workbench.setup_form import FieldError, SetupForm

CURRENT_FIELDS = (
    "Active current (mA)",
    "Sleep current (mA)",
    "Time active (%)",
    "Profile rail (V, optional)",
)


def field_text(value):
    """Show short numbers without silently rounding when editing a different field."""
    if value is None:
        return ""
    short = f"{value:g}"
    return short if float(short) == value else str(value)


def fraction(percent, original):
    return original if percent == original * 100 else percent / 100


class Dialogs:
    """Own the current form. Only its Save action can commit a draft."""

    def __init__(self, app):
        self.app = app
        self.manager = app.manager
        self.window = None
        self.folder = Path.home()
        self.confirm_action = None

    @property
    def open(self):
        return self.window is not None and self.window.alive()

    @property
    def panel(self):
        return self.window if self.open and isinstance(self.window, SetupForm) else None

    @property
    def actions(self):
        return self.panel.actions if self.panel else {}

    @property
    def fields(self):
        return self.panel.fields if self.panel else {}

    @property
    def menus(self):
        return self.panel.menus if self.panel else {}

    def form(self, kind, title, blurb=""):
        self.confirm_action = None
        self.window = SetupForm(self.app, kind, title, blurb)
        return self.window

    def protect_draft(self):
        """Handle a window close before offering to save the committed circuit."""
        panel = self.panel
        if panel.discard_prompt:
            return True
        draft = panel.parent or panel
        if draft.values() == draft.initial_values:
            return False
        if panel is not draft:
            panel.dismiss()
        draft.hide()

        def discard():
            draft.kill()
            self.app.request_quit()

        def resume():
            self.window = draft
            draft.show()

        self.confirm("Discard this draft?",
                     "These changes have not been applied to the circuit. Choose Cancel to finish editing "
                     "or discard just this draft to continue closing the game.",
                     discard, "Discard draft", on_cancel=resume)
        self.panel.discard_prompt = True
        return True

    def number(self, key, label, *, optional=False, zero=False, maximum=None):
        """Give the failing field focus, including for empty or non-finite input."""
        text = self.fields[key].get_text().strip()
        if not text and optional:
            return None
        try:
            value = float(text)
        except ValueError as error:
            raise FieldError(key, f"Enter a number for {label}.") from error
        if not math.isfinite(value):
            raise FieldError(key, f"Enter a finite number for {label}.")
        if value < 0 or not zero and value == 0:
            rule = "zero or more" if zero else "greater than zero"
            raise FieldError(key, f"{label.capitalize()} must be {rule}.")
        if maximum is not None and value > maximum:
            raise FieldError(key, f"{label.capitalize()} cannot exceed {maximum}%.")
        return value

    def name(self):
        value = self.fields["name"].get_text().strip()
        if not value:
            raise FieldError("name", "Enter a name so you can identify this part on the board.")
        return value

    def supply(self, app):
        """Open the battery, rail and runtime draft."""
        form = self.form("battery", "Battery setup", "The battery powers the rail through a converter. "
                         "Efficiency controls how much pack energy reaches the circuit.")
        old = app.supply
        current = pack_name(old)
        form.menu("Battery preset", ["Custom", *BATTERIES],
                  current if current in BATTERIES else "Custom", self.set_battery)
        for title, key, value in (
            ("Pack capacity (mAh)", "capacity_mah", old.capacity_mah),
            ("Pack voltage (V)", "battery_v", old.battery_v),
            ("Regulated rail (V)", "rail_v", old.rail_v),
            ("Efficiency (%)", "efficiency", old.efficiency * 100),
            ("Runtime target (h)", "target", app.target),
        ):
            form.field(key, title, field_text(value))

        def save():
            supply = Supply(
                self.number("capacity_mah", "capacity"),
                self.number("battery_v", "pack voltage"),
                self.number("rail_v", "rail voltage"),
                fraction(self.number("efficiency", "efficiency", maximum=100), old.efficiency),
                form.selector.text,
            )
            supply.validate()
            if pack_name(supply) == "Custom pack":
                supply = replace(supply, product=None)
            target = self.number("target", "target hours")
            if (supply, target) != (app.supply, app.target):
                app.edits.checkpoint()
                app.supply, app.target = supply, target
                app.bench.refresh()
            app.notice = f"Battery setup saved. {pack_name(supply)}   ·   {supply.rail_v:g} V rail   ·   {target:g} h goal"
            form.kill()

        form.button("Save setup", "primary", "save", save)
        form.button("How batteries are compared", "help", "book", self.battery_help)
        form.ready()

    def set_battery(self, name):
        """Fill in the preset values. Preserve efficiency, rail and target."""
        self.panel.selector.text = name
        if name in BATTERIES:
            for key in ("capacity_mah", "battery_v"):
                self.fields[key].set_text(str(BATTERIES[name][key]))

    def battery_help(self):
        """Restore the same controls and every unsaved value when leaving help."""
        parent = self.panel
        if parent:
            parent.hide()
        form = self.form("help", "How batteries are compared",
                         "Each pack runs the same circuit with your settings.\n"
                         "The game finds the smallest pack by watt-hours that meets your runtime goal "
                         "and supplies your peak current.\n"
                         "Choose Use recommended on the results screen to switch packs. "
                         "If yours already wins, the graph shows one line.")
        form.parent = parent

        def done():
            form.kill()
            self.window = parent
            if parent:
                parent.show()

        form.dismiss = done
        form.button("Got it", "primary", "back", done)
        form.ready()

    def feed(self, app, key, feed):
        """Edit one rail output without rewiring the original board during preview."""
        form = self.form("feed", "Rail output", "Leave voltage blank to follow the battery setup.")
        form.field("name", "Output name", feed.name)
        form.field("page", "Board number", feed.page + 1)
        form.field("voltage", "Voltage (V)", feed.voltage)
        form.menu("Rail pair", ("Top", "Bottom"), "Bottom" if feed.lower else "Top", lambda name: None)
        form.samples("voltage", (("Use default", ""), ("3.3 V", "3.3"), ("5 V", "5")))

        def save():
            name = self.name()
            page = self.number("page", "board number")
            if not page.is_integer():
                raise FieldError("page", "Choose a whole board number.")
            voltage = self.number("voltage", "output voltage", optional=True)
            draft = Feed(name, int(page)-1, form.selector.text == "Bottom", voltage)
            if draft != app.board.wiring.feeds.get(key):
                app.save_feed(key, draft)
            form.kill()

        form.button("Save output", "primary", "save", save)
        form.ready()

    def resistor(self, app, ref):
        socket = app.board[ref]
        form = self.form("resistor", f"{ref}  Resistor", "The voltage across the part determines the current. "
                         "The bands show its resistance and tolerance.")
        form.field("ohms", "Resistance (Ω)", field_text(socket.profile.ohms))
        form.samples("ohms", (("220 Ω", "220"), ("330 Ω", "330"), ("1 kΩ", "1000"), ("4.7 kΩ", "4700")))

        def save():
            value = self.number("ohms", "resistance")
            if value != socket.profile.ohms:
                app.update_part(ref, f"{value:g} Ω resistor", replace(socket.profile, ohms=value))
            app.notice = f"{ref} now has {value:g} Ω resistance."
            form.kill()

        form.button("Save resistance", "primary", "save", save)
        form.ready()

    def edit(self, app, ref=None, *, on_cancel=None):
        """Open an existing load or a new, still unplaced custom load."""
        socket = app.board[ref] if ref else None
        if socket and getattr(socket.profile, "art", "") == "resistor":
            self.resistor(app, ref)
            return
        form = self.form("load", f"Edit load  /  {ref}" if ref else "Custom load")
        if on_cancel:
            def back():
                form.kill()
                on_cancel()

            form.dismiss = back
        form.original_profile = socket.profile if socket else None
        initial_name = socket.label if socket else "Custom load"
        form.field("name", "Load name", initial_name)
        auto_name = initial_name if not socket or initial_name in app.catalog else None

        def fill(name):
            nonlocal auto_name
            original = name not in app.catalog
            profile = form.original_profile if original else app.catalog[name]
            form.profile = profile
            if form.fields["name"].get_text() == auto_name:
                auto_name = initial_name if original else name
                form.fields["name"].set_text(auto_name)
            changing = socket and profile and (profile.art or socket.art_hint) != art_of(socket)
            if form.primary:
                form.primary.text = "Review change" if changing else "Save load"
                form.primary.icon = "swap" if changing else "save"
            if profile:
                values = (profile.active_ma, profile.sleep_ma, profile.duty * 100, profile.rail_v)
                if changing:
                    count = len(attached_wires(app.bench, ref))
                    leads = "1 wire" if count == 1 else f"{count} wires"
                    form.blurb = (f"Changing this part will disconnect {leads}. Review the highlighted connections first."
                                  if count else "This part uses different pins. Preview where it will land before you apply.")
                else:
                    form.blurb = profile.basis or "Wired loads use the voltage of the connected output."
            else:
                values = (None, 0, 100, None)
                form.blurb = "For an always-on part, enter its active current. Leave the profile rail blank to use the wired voltage."
            for key, value in zip(CURRENT_FIELDS, values):
                form.fields[key].set_text(field_text(value))

        form.menu("Fill from catalog", ["Original values", *app.catalog], "Original values", fill)
        labels = ("Active current (mA)", "Sleep current (mA)", "Time active (%)", "Optional rail (V)")
        for key, label in zip(CURRENT_FIELDS, labels):
            form.field(key, label, None)
        fill("Original values")

        def save():
            name = self.name()
            active = self.number(CURRENT_FIELDS[0], "active current", zero=True)
            sleep = self.number(CURRENT_FIELDS[1], "sleep current", zero=True)
            duty = self.number(CURRENT_FIELDS[2], "time active", zero=True, maximum=100)
            rail = self.number(CURRENT_FIELDS[3], "profile rail voltage", optional=True)
            template = form.profile or Profile(0, 0, 0)
            profile = replace(template, active_ma=active, sleep_ma=sleep,
                              duty=fraction(duty, template.duty), rail_v=rail)
            profile.validate()
            if not ref:
                app.add_custom(name, profile)
            elif (name, profile) != (socket.label, socket.profile):
                if (profile.art or socket.art_hint) != art_of(socket):
                    self.window = LoadReview(form, ref, name, profile)
                    return
                app.update_part(ref, name, profile)
                app.notice = f"{ref}   {name} saved. Average draw is {profile.component(name).average_ma():g} mA."
            form.kill()

        def remove():
            form.hide()

            def accept():
                form.kill()
                app.remove_part(ref)
                app.notice = f"{ref} removed. Ctrl+Z restores the part and its wires."

            def cancel():
                self.window = form
                form.show()

            self.confirm("Remove load?", f"Remove {ref} and its jumpers from the board? Undo restores them.",
                         accept, "Remove load", on_cancel=cancel)
            self.panel.parent = form

        form.button("Save load", "primary", "save", save)
        if ref:
            form.button("Remove load", "danger", "trash", remove)
        form.ready()
        if socket and socket.profile is None:
            form.select(form.fields[CURRENT_FIELDS[0]])

    def file(self, accept_path):
        """Use the native browser for files and remember the import callback."""
        self.app.interrupt_gesture()
        self.app.canvas.targets.clear()
        self.window = ImportBrowser(self.app, self.folder)
        self.pick_path = accept_path

    def picked(self, path):
        self.folder = path.parent
        self.window = None
        self.pick_path(path)

    def confirm(self, title, message, action, caption, *, on_cancel=None, import_preview=None, save_first=None,
                protect_board=False):
        """Always start on Cancel when an action replaces or removes work."""
        kind = "import" if import_preview else "leave" if save_first else "confirm"
        form = self.form(kind, title, unescape(message))
        form.import_preview = import_preview
        if import_preview:
            form.board_covers = IMPORT, IMPORT.move(SHADOW_OFFSET)
        elif protect_board:
            form.board_covers = (SHORT,)

        def accept():
            if import_preview and not form.painted:
                return
            self.confirm_action = None
            form.kill()
            action()

        def cancel():
            self.confirm_action = None
            form.kill()
            if on_cancel:
                on_cancel()

        form.dismiss = cancel
        self.confirm_action = accept
        if save_first:
            def save_and_leave():
                if save_first():
                    accept()
                else:
                    form.issue = "Could not save. Your circuit is still open. Retry or cancel to keep editing."
                    form.rejected = self.app.canvas.animation_time
                    form.primary.text = "Retry save"

            form.button("Save & leave", "primary", "save", save_and_leave)
        form.button(caption, "danger", "trash" if caption.startswith(("Remove", "Clear", "Discard")) else "play", accept)
        form.ready()

    def event(self, event):
        """Also support UI events emitted after the file browser closes."""
        element = getattr(event, "ui_element", None)
        if (isinstance(self.window, ImportBrowser) and element is self.window
                and event.type == gui.UI_FILE_DIALOG_PATH_PICKED):
            self.picked(Path(event.text))
        elif element is self.window and event.type == gui.UI_CONFIRMATION_DIALOG_CONFIRMED and self.confirm_action:
            self.confirm_action()
        elif self.panel:
            self.panel.event(event)
        elif self.open and isinstance(self.window, ImportBrowser):
            if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE:
                self.app.canvas.press(self.window.cancel_button.get_abs_rect().center)
                self.window.kill()
                self.window = None
                self.app.canvas.targets.clear()
            elif event.type == pg.KEYDOWN and event.key in (pg.K_RETURN, pg.K_KP_ENTER):
                browser = self.window
                path = browser.current_file_path
                # A text entry can still have a pending selection-change event.
                if path and browser.ok_button.is_enabled and str(path) == browser.file_path_text_line.get_text():
                    self.app.canvas.press(browser.ok_button.get_abs_rect().center)
                    browser.kill()
                    self.picked(path)
            elif event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN):
                self.window.pointer = event.pos
            elif event.type in (pg.WINDOWLEAVE, pg.WINDOWFOCUSLOST):
                self.window.pointer = (-1, -1)
