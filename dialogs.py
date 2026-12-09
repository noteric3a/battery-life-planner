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

from breadboard import BATTERIES, SCENARIOS, Profile
from console import SIZE
from kicad_import import READERS
from power_model import Supply, positive
from wiring import Feed

CURRENT_FIELDS = (
    "Active current (mA)",
    "Sleep current (mA)",
    "Baseline active (%)",
    "Alternative active (%)",
    "Profile rail (V, optional)",
)


class Dialogs:
    def __init__(self, manager):
        self.manager = manager
        self.info_close = None
        self.window = None
        self.fields = {}
        self.actions = {}
        self.menus = {}
        self.folder = Path.home()

    @property
    def open(self):
        return self.window is not None and self.window.alive()

    def form(self, title, height):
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
        label = UILabel(pg.Rect(rect), text, self.manager, self.container, object_id="#field_label")
        if error:
            self.error = label
        return label

    def field(self, key, rect, value):
        text = "" if value is None else str(value)
        self.fields[key] = UITextEntryLine(pg.Rect(rect), self.manager, self.container, initial_text=text)

    def button(self, rect, text, action):
        button = UIButton(pg.Rect(rect), text, self.manager, self.container)
        self.actions[button] = action

    def number(self, key):
        try:
            value = float(self.fields[key].get_text().strip())
        except ValueError as error:
            raise ValueError("Enter a number in each required field.") from error
        if not math.isfinite(value):
            raise ValueError("Enter finite numbers.")
        return value

    def supply(self, app):
        self.form("Battery setup", 466)
        self.label((16, 42, 143, 32), "Battery preset")
        for col, (name, supply) in enumerate(zip(SCENARIOS, app.supplies)):
            x = 173 + col * 161
            self.label((x, 4, 150, 28), name)
            selected = next(
                (
                    name
                    for name, pack in BATTERIES.items()
                    if (supply.capacity_mah, supply.battery_v) == (pack["capacity_mah"], pack["battery_v"])
                ),
                "Custom",
            )
            menu = UIDropDownMenu(
                ["Custom", *BATTERIES], selected, pg.Rect(x, 42, 155, 32), self.manager, self.container
            )
            self.menus[menu] = lambda key, i=col: self.set_battery(i, key)
        rows = [
            ("Pack capacity (mAh)", "capacity_mah"),
            ("Pack voltage (V)", "battery_v"),
            ("Default rail (V)", "rail_v"),
            ("Efficiency (%)", "efficiency"),
        ]
        for row, (title, key) in enumerate(rows):
            y = 90 + row * 42
            self.label((16, y, 154, 32), title)
            for col, supply in enumerate(app.supplies):
                scale = 100 if key == "efficiency" else 1
                self.field((col, key), (173 + col * 161, y, 146, 32), f"{getattr(supply, key) * scale:g}")
        self.label((16, 270, 154, 32), "Shared target (h)")
        self.field("target", (173, 270, 146, 32), f"{app.target:g}")

        def save():
            supplies = [
                Supply(
                    self.number((i, "capacity_mah")),
                    self.number((i, "battery_v")),
                    self.number((i, "rail_v")),
                    self.number((i, "efficiency")) / 100,
                )
                for i in range(2)
            ]
            for supply in supplies:
                supply.validate()
            target = self.number("target")
            positive("Target hours", target)
            app.edits.checkpoint()
            app.supplies, app.target = supplies, target
            app.bench.refresh()
            self.window.kill()

        self.button((355, 376, 132, 34), "Save setup", save)

        self.button((16, 376, 180, 34), "ⓘ  Compare scenarios", self.scenarios)

    def scenarios(self):
        parent = self.window if self.open else None

        def close():
            self.window.kill()
            self.window = parent

        # Keep unsaved setup fields and callbacks intact when opened from the form.
        saved = (self.fields, self.actions, self.menus, getattr(self, "error", None))
        if parent:
            parent.hide()
        self.form("Baseline and Alternative", 370)
        UITextBox(
            "Both scenarios use the same breadboard and wiring.<br><br>"
            "Baseline uses your starting battery, efficiency and active-time percentages.<br><br>"
            "Alternative tries a second battery or different active times for the same parts.<br><br>"
            "Change the pack under Battery setup. Use Edit load on a part to change its active time in each scenario.",
            pg.Rect(14, 6, 474, 218),
            self.manager,
            container=self.container,
        )

        def done():
            self.info_close = None
            close()
            self.fields, self.actions, self.menus, self.error = saved
            if parent:
                parent.show()

        self.info_close = done
        self.button((351, 280, 133, 35), "Got it", done)

    def feed(self, app, key, feed):
        self.form("Configure rail output", 398)
        for i, (label, field, value) in enumerate(
            (
                ("Output name", "name", feed.name),
                ("Board number", "page", feed.page + 1),
                ("Voltage (blank = scenario rail)", "voltage", feed.voltage),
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
            page = self.number("page")
            if not page.is_integer():
                raise ValueError("Choose a whole board number.")
            voltage = self.number("voltage") if self.fields["voltage"].get_text().strip() else None
            lower = menu.selected_option[0] == "Bottom"
            app.save_feed(key, Feed(self.fields["name"].get_text().strip(), int(page) - 1, lower, voltage))
            self.window.kill()

        self.button((339, 307, 145, 35), "Save output", save)

    def set_battery(self, column, name):
        if name not in BATTERIES:
            return
        for key in ("capacity_mah", "battery_v"):
            self.fields[column, key].set_text(str(BATTERIES[name][key]))

    def resistor(self, app, ref):
        socket = app.board[ref]
        self.form(f"{ref} · Resistor", 295)
        self.label((12, 13, 190, 34), "Resistance (Ω)")
        self.field("ohms", (212, 13, 270, 34), f"{socket.profile.ohms:g}")
        self.label((12, 72, 468, 34), "The circuit voltage determines current through this part.")

        def save():
            value = self.number("ohms")
            positive("Resistance", value)
            app.update_part(ref, f"{value:g} Ω resistor", replace(socket.profile, ohms=value))
            self.window.kill()

        self.button((342, 204, 140, 35), "Save resistance", save)

    def edit(self, app, ref):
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
            "Enter active and sleep current for this load.",
            pg.Rect(16, 315, 468, 67),
            self.manager,
            container=self.container,
        )

        def fill(profile):
            self.profile = profile
            info.set_text(
                escape(profile.basis or "Custom load profile.")
                + " Wired loads use the connected output voltage."
            )
            values = (
                profile.active_ma,
                profile.sleep_ma,
                profile.baseline_duty * 100,
                profile.alternative_duty * 100,
                profile.rail_v,
            )
            for key, value in zip(CURRENT_FIELDS, values):
                self.fields[key].set_text("" if value is None else f"{value:g}")

        self.menus[preset_menu] = lambda name: fill(app.catalog[name]) if name in app.catalog else None
        if socket.profile:
            fill(socket.profile)

        def save():
            active, sleep, base, alt = [self.number(key) for key in CURRENT_FIELDS[:4]]
            rail_key = CURRENT_FIELDS[-1]
            rail = self.number(rail_key) if self.fields[rail_key].get_text().strip() else None
            template = self.profile or Profile(0, 0, 0, 0)
            profile = replace(
                template,
                active_ma=active,
                sleep_ma=sleep,
                baseline_duty=base / 100,
                alternative_duty=alt / 100,
                rail_v=rail,
            )
            name = self.fields["name"].get_text().strip()
            if not name:
                raise ValueError("Enter a load name.")
            profile.validate()
            app.update_part(ref, name, profile)
            self.window.kill()

        def remove():
            app.remove_part(ref)
            self.window.kill()

        self.button((16, 449, 126, 36), "Remove load", remove)
        self.button((354, 449, 132, 36), "Save load", save)

    def file(self, accept_path):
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
        self.window = UIConfirmationDialog(
            pg.Rect(240, 185, 520, 260), message, self.manager, window_title=title, action_short_name=caption
        )
        self.confirm_action = action

    def event(self, event):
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
