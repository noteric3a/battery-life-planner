"""Use the native directory list and path field with readable game controls."""

from locale import strxfrm
from pathlib import Path

import pygame as pg
from pygame_gui.windows import UIFileDialog

from battery_quest.common import board_buttons
from battery_quest.common.console import INK, MINT, PANEL, TILE, WHITE
from battery_quest.planner.kicad_import import READERS


class ImportBrowser(UIFileDialog):
    def __init__(self, app, directory):
        super().__init__(pg.Rect(215, 85, 850, 614), app.manager, "Choose a KiCad design",
                         allowed_suffixes=set(READERS), initial_file_path=str(directory),
                         allow_existing_files_only=True)
        self.set_blocking(True)
        self.set_minimum_dimensions((500, 330))
        # This screen reads a design. Keep file deletion out of the toolbar.
        self.delete_button.hide()
        self.ok_button.disable()
        self.pointer = (-1, -1)
        self.keys = (
            (self.home_button, "Home", None),
            (self.parent_directory_button, "Up a folder", "back"),
            (self.refresh_button, "Refresh", "replay"),
            (self.cancel_button, "Cancel [Esc]", "back"),
            (self.ok_button, "Preview [Enter]", "parts"),
        )
        for i, (button, _, _) in enumerate(self.keys[:3]):
            button.set_dimensions((148, 34))
            button.set_relative_position((10 + i * 157, 4))
        for button, _, _ in self.keys[3:]:
            button.set_dimensions((181, 39))
            button.set_relative_position((-191, -46))
        if app.canvas.reduced_motion:
            self.file_path_text_line.cursor_blink_delay_after_moving = float("inf")

    def _create_list_of_directories_and_files_on_current_path(self):
        """List the same KiCad extensions accepted by the import action."""
        folders, designs = [], []
        for entry in Path(self.current_directory_path).iterdir():
            if not entry.is_file():
                folders.append(entry.name)
            elif entry.suffix.lower() in self.allowed_suffixes:
                designs.append(entry.name)
        self.current_file_list = (
            [(name, "#directory_list_item") for name in sorted(folders, key=strxfrm)]
            + [(name, "#file_list_item") for name in sorted(designs, key=strxfrm)]
        )

    def draw_keys(self, c):
        for button, label, picture in self.keys:
            pos = button.get_abs_rect()
            enabled = button.is_enabled
            c.box(pos, PANEL)
            accept = button is self.ok_button
            board_buttons.draw(c, pos, label, MINT if accept else TILE, INK if accept else WHITE,
                               picture=picture, muted=not enabled, hot=enabled and pos.collidepoint(self.pointer))
