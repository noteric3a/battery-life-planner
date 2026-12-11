"""Pygame GUI supplies standard text fields, keyboard editing and file browsing."""

import math
from dataclasses import replace
from html import escape
from pathlib import Path

import pygame as pg
import pygame_gui as gui
from pygame_gui.elements import (
    UIButton,
    UIDropDownMenu,
    UILabel,
    UITextBox,
    UITextEntryLine,
    UIWindow,
)
from pygame_gui.windows import UIConfirmationDialog, UIFileDialog

from battery_quest.common.console import SIZE
from battery_quest.common.wiring import Feed
from battery_quest.planner.battery_packs import pack_name
from battery_quest.planner.breadboard import BATTERIES, Profile
from battery_quest.planner.kicad_import import READERS
from battery_quest.planner.power_model import Supply, positive

CURRENT_FIELDS = (
    "Active current (mA)",
    "Sleep current (mA)",
    "Time active (%)",
    "Profile rail (V, optional)",
)


class Dialogs:
    """Build and manage the workbench's input windows."""

    def __init__(self, manager):
        """Track the active form, callbacks and last file picker location."""
        self.manager = manager
        self.info_close = None
        self.window = None
        self.fields = {}
        self.actions = {}
        self.menus = {}
        self.folder = Path.home()

    @property
    def open(self):
        """Report whether the current dialog window is still alive."""
        return self.window is not None and self.window.alive()

    def form(self, title, height):
        """Open a centered form with fresh controls and a validation message area."""
        self.window = UIWindow(
            pg.Rect((SIZE[0] - 520) // 2, (SIZE[1] - height) // 2, 520, height), self.manager, title
        )
        self.window.set_blocking(True)
        self.container = self.window.get_container()
        self.fields = {}
        self.actions = {}
        self.menus = {}
        self.label((12, height - 117, 480, 26), "", error=True)

    def label(self, rect, text, error=False):
        """Add text to the form and optionally reserve it for error messages."""
        label = UILabel(pg.Rect(rect), text, self.manager, self.container, object_id="#field_label")
        if error:
            self.error = label
        return label

    def field(self, key, rect, value):
        """Initialize a named text input, leaving missing values blank."""
        text = "" if value is None else str(value)
        self.fields[key] = UITextEntryLine(pg.Rect(rect), self.manager, self.container, initial_text=text)

    def button(self, rect, text, action):
        """Associate a form button with its event callback."""
        button = UIButton(pg.Rect(rect), text, self.manager, self.container)
        self.actions[button] = action

    def number(self, key):
        """Read a finite numeric value from a named input."""
        try:
            value = float(self.fields[key].get_text().strip())
        except ValueError as error:
            raise ValueError("Enter a number in each required field.") from error
        if not math.isfinite(value):
            raise ValueError("Enter finite numbers.")
        return value

    def supply(self, app):
        """Open the editor for the battery, rail voltage and runtime goal."""
        self.form("Your battery", 462)
        supply = app.supply
        current = pack_name(supply)
        self.battery_product = current if current in BATTERIES else "Custom"
        self.label((16, 8, 194, 32), "Battery preset")
        menu = UIDropDownMenu(
            ["Custom", *BATTERIES],
            self.battery_product,
            pg.Rect(218, 8, 266, 32),
            self.manager,
            self.container,
        )
        self.menus[menu] = self.set_battery
        for row, (title, key, value) in enumerate(
            (
                ("Pack capacity (mAh)", "capacity_mah", supply.capacity_mah),
                ("Pack voltage (V)", "battery_v", supply.battery_v),
                ("Regulated rail (V)", "rail_v", supply.rail_v),
                ("Efficiency (%)", "efficiency", supply.efficiency * 100),
                ("Runtime target (h)", "target", app.target),
            )
        ):
            y = 58 + row * 43
            self.label((16, y, 194, 32), title)
            self.field(key, (218, y, 266, 32), f"{value:g}")
        self.label((16, 286, 468, 30), "Run the circuit to find a battery that meets your target.")

        def save():
            """Validate the battery settings and apply the requested runtime goal."""
            supply = Supply(
                self.number("capacity_mah"),
                self.number("battery_v"),
                self.number("rail_v"),
                self.number("efficiency") / 100,
                self.battery_product,
            )
            supply.validate()
            if pack_name(supply) == "Custom pack":
                supply = replace(supply, product=None)
            target = self.number("target")
            positive("Target hours", target)
            app.edits.checkpoint()
            app.supply, app.target = supply, target
            app.bench.refresh()
            self.window.kill()

        self.button((330, 372, 154, 34), "Save setup", save)
        self.button((16, 372, 227, 34), "How batteries are compared", self.battery_help)

    def battery_help(self):
        """Explain pack selection while retaining the current form's unsaved edits."""
        parent = self.window if self.open else None

        def close():
            """Dismiss the explanation and restore the parent window reference."""
            self.window.kill()
            self.window = parent

        # Keep unsaved setup fields and callbacks intact when opened from the form.
        saved = (self.fields, self.actions, self.menus, getattr(self, "error", None))
        if parent:
            parent.hide()
        self.form("How batteries are compared", 370)
        UITextBox(
            "Every pack runs the same circuit with your settings.<br><br>"
            "The planner picks the pack with the fewest watt-hours that lasts long enough "
            "and can supply your peak current.<br><br>"
            "Click Use recommended battery on the results screen to switch packs. "
            "If yours already wins, the graph shows one line.",
            pg.Rect(14, 6, 474, 254),
            self.manager,
            container=self.container,
        )

        def done():
            """Restore the hidden form's controls and event handlers."""
            self.info_close = None
            close()
            self.fields, self.actions, self.menus, self.error = saved
            if parent:
                parent.show()

        self.info_close = done
        self.button((351, 280, 133, 35), "Got it", done)

    def feed(self, app, key, feed):
        """Edit which board and rail pair receive a supply output."""
        self.form("Configure rail output", 398)
        for i, (label, field, value) in enumerate(
            (
                ("Output name", "name", feed.name),
                ("Board number", "page", feed.page + 1),
                ("Voltage (blank = setup default)", "voltage", feed.voltage),
            )
        ):
            y = 14 + i * 47
            self.label((12, y, 238, 35), label)
            self.field(field, (256, y, 228, 35), value)
        self.label((12, 157, 238, 33), "Rail pair")
        menu = UIDropDownMenu(
            ["Top", "Bottom"],
            "Bottom" if feed.lower else "Top",
            pg.Rect(256, 157, 228, 33),
            self.manager,
            self.container,
        )

        def save():
            """Convert the displayed board number to a page index and save the output."""
            page = self.number("page")
            if not page.is_integer():
                raise ValueError("Choose a whole board number.")
            voltage = self.number("voltage") if self.fields["voltage"].get_text().strip() else None
            lower = menu.selected_option[0] == "Bottom"
            app.save_feed(key, Feed(self.fields["name"].get_text().strip(), int(page) - 1, lower, voltage))
            self.window.kill()

        self.button((339, 307, 145, 35), "Save output", save)

    def set_battery(self, name):
        """Fill in preset capacity and voltage when a catalog pack is chosen."""
        self.battery_product = name
        if name not in BATTERIES:
            return
        for key in ("capacity_mah", "battery_v"):
            self.fields[key].set_text(str(BATTERIES[name][key]))

    def resistor(self, app, ref):
        """Open a resistance editor for the selected resistor."""
        socket = app.board[ref]
        self.form(f"{ref} · Resistor", 295)
        self.label((12, 13, 190, 34), "Resistance (Ω)")
        self.field("ohms", (212, 13, 270, 34), f"{socket.profile.ohms:g}")
        self.label((12, 72, 468, 34), "The circuit voltage determines current through this part.")

        def save():
            """Validate and apply the new resistance before closing the form."""
            value = self.number("ohms")
            positive("Resistance", value)
            app.update_part(ref, f"{value:g} Ω resistor", replace(socket.profile, ohms=value))
            self.window.kill()

        self.button((342, 204, 140, 35), "Save resistance", save)

    def edit(self, app, ref):
        """Choose the appropriate editor for a resistor or general load."""
        if getattr(app.board[ref].profile, "art", "") == "resistor":
            self.resistor(app, ref)
            return
        socket = app.board[ref]
        self.form(f"Edit load  /  {ref}", 545)
        self.label((16, 4, 195, 32), "Load name")
        self.field("name", (220, 4, 264, 32), socket.label)
        self.label((16, 45, 195, 32), "Fill from catalog")
        preset_menu = UIDropDownMenu(
            ["Choose preset", *app.catalog],
            "Choose preset",
            pg.Rect(220, 45, 264, 32),
            self.manager,
            self.container,
            expansion_height_limit=210,
        )
        for row, title in enumerate(CURRENT_FIELDS):
            y = 96 + row * 43
            self.label((16, y, 255, 32), title)
            self.field(title, (294, y, 190, 32), None)

        self.profile = socket.profile
        info = UITextBox(
            "Use typical current for your setup. For an always-on part, enter 100% time active and 0 mA sleep current.",
            pg.Rect(16, 315, 468, 67),
            self.manager,
            container=self.container,
        )

        def fill(profile):
            """Populate the load fields from the selected component profile."""
            self.profile = profile
            info.set_text(
                escape(profile.basis or "Custom load profile.")
                + " Wired loads use the connected output voltage."
            )
            values = (
                profile.active_ma,
                profile.sleep_ma,
                profile.duty * 100,
                profile.rail_v,
            )
            for key, value in zip(CURRENT_FIELDS, values):
                self.fields[key].set_text("" if value is None else f"{value:g}")

        self.menus[preset_menu] = lambda name: fill(app.catalog[name]) if name in app.catalog else None
        if socket.profile:
            fill(socket.profile)

        def save():
            """Read the current schedule and apply the edited load profile."""
            active, sleep, duty = [self.number(key) for key in CURRENT_FIELDS[:3]]
            rail_key = CURRENT_FIELDS[-1]
            rail = self.number(rail_key) if self.fields[rail_key].get_text().strip() else None
            template = self.profile or Profile(0, 0, 0)
            profile = replace(
                template,
                active_ma=active,
                sleep_ma=sleep,
                duty=duty / 100,
                rail_v=rail,
            )
            name = self.fields["name"].get_text().strip()
            if not name:
                raise ValueError("Enter a load name.")
            profile.validate()
            app.update_part(ref, name, profile)
            self.window.kill()

        def remove():
            """Delete the part being edited and dismiss its dialog."""
            app.remove_part(ref)
            self.window.kill()

        self.button((16, 449, 126, 36), "Remove load", remove)
        self.button((354, 449, 132, 36), "Save load", save)

    def file(self, accept_path):
        """Open a KiCad file picker and remember the import callback."""
        self.window = UIFileDialog(
            pg.Rect(190, 55, 620, 550),
            self.manager,
            "Import KiCad design",
            allowed_suffixes=set(READERS),
            initial_file_path=str(self.folder),
            allow_existing_files_only=True,
        )
        self.window.set_blocking(True)
        self.pick_path = accept_path

    def confirm(self, title, message, action, caption):
        """Defer the supplied action until the user accepts the prompt."""
        self.window = UIConfirmationDialog(
            pg.Rect(240, 185, 520, 260),
            message,
            self.manager,
            window_title=title,
            action_short_name=caption,
        )
        self.confirm_action = action

    def event(self, event):
        """Route dialog events to form actions and display validation failures."""
        element = getattr(event, "ui_element", None)
        if event.type == gui.UI_BUTTON_PRESSED and element in self.actions and element.alive():
            try:
                self.actions[element]()
            except ValueError as error:
                self.error.set_text(str(error))
            return
        if event.type == gui.UI_DROP_DOWN_MENU_CHANGED and element in self.menus:
            self.menus[element](event.text)
            return
        if event.type == gui.UI_WINDOW_CLOSE and element is self.window and self.info_close:
            self.info_close()
            return
        if element is not self.window:
            return
        if event.type == gui.UI_FILE_DIALOG_PATH_PICKED:
            self.folder = Path(event.text).parent
            self.pick_path(Path(event.text))
        if event.type == gui.UI_CONFIRMATION_DIALOG_CONFIRMED:
            self.confirm_action()
