"""The Pygame workbench shares one board and one calculation with the headless demo."""

import os
from copy import deepcopy
from dataclasses import replace
from functools import partial
from math import isfinite
from pathlib import Path

import pygame as pg
import pygame_gui as gui

from battery_quest.common import board_text
from battery_quest.common.console import (
    BG,
    GOLD,
    INK,
    LINE,
    MINT,
    MUTED,
    PANEL,
    RED,
    SIZE,
    TILE,
    WHITE,
    Console,
    font,
    info_button,
    pager,
    palette,
)
from battery_quest.common.menu_keys import MenuKeys
from battery_quest.common.wiring import (
    LOGIC,
    LOWER_MINUS,
    LOWER_PLUS,
    TOP_MINUS,
    TOP_PLUS,
    Wiring,
    art_of,
    hole,
    normalized_wire,
    pin_end,
)
from battery_quest.island.campaign import Campaign
from battery_quest.island.ferry_lantern_activity import FERRY_SAVE, FerryLanternActivity
from battery_quest.island.ferry_lanterns import FERRY
from battery_quest.island.island_drafts import capture
from battery_quest.paths import DATA
from battery_quest.sandbox import sandbox_link
from battery_quest.planner.battery_packs import pack_name
from battery_quest.planner.breadboard import (
    BATTERIES,
    BOARDS,
    Board,
    demo_board,
    place,
    read_board,
    save_board,
    simulate,
)
from battery_quest.planner.charts import COLORS, EnergyChart, export_results, runtime_text
from battery_quest.planner.kicad_import import import_board
from battery_quest.planner.power_model import Supply
from battery_quest.workbench import launcher, preferences
from battery_quest.workbench import workbench_ui as ui
from battery_quest.workbench.battery_view import draw_batteries, recommendation_text
from battery_quest.workbench.battery_watch import BatteryWatch
from battery_quest.workbench.bench_view import BenchView
from battery_quest.workbench.dialogs import Dialogs
from battery_quest.workbench.editing import Edits
from battery_quest.workbench.exit_prompt import QuitPrompt
from battery_quest.workbench.join_preview import undo_key as join_undo_key
from battery_quest.workbench.part_change import PartChange
from battery_quest.workbench.part_clipboard import PartGroup
from battery_quest.workbench.pin_map import PinMap
from battery_quest.workbench.placement import ACCEPT as PLACE_KEYS
from battery_quest.workbench.power_guide import PowerGuide
from battery_quest.workbench.runtime_controls import (
    BACK, LOAD_ORIGIN, PLOT_RECT, TEST_SECONDS, draw_transport, reading_label, runtime_key,
)
from battery_quest.workbench.save_status import ProjectResult
from battery_quest.workbench.scene_transition import SceneTransition
from battery_quest.workbench.supply_controls import SupplyPanel
from battery_quest.workbench.tutorial import Guide, xor_leads
from battery_quest.workbench.watch_save import WATCH_PLANS
from calculations import watts_to_milliwatts

PINOUTS = BOARDS.keys() | LOGIC.keys()
WINDOW_TITLE = "Battery Quest | Signal Island"

PLAYER_FILES = (
    "signal-island.json", "signal-drafts.json", "signal-arrivals.json",
    "meter-bay.json", "meter-drafts.json", "sandbox.json", "sandbox-recent.json",
    "breadboard.json", "settings.json", "fpga-workshop.json", WATCH_PLANS,
)


class Workbench:
    """Coordinate planner input, dialogs, simulation results and the game."""

    def __init__(self, screen, catalog, output_dir):
        """Prepare the workbench, dialog manager, project storage and view state."""
        self.canvas = Console(screen)
        self.settings_path = output_dir / "settings.json"
        self.settings = preferences.read_settings(self.settings_path)
        self.settings_open = False
        self.settings_scene = None
        self.settings_covers = ()
        self.drawn_board = None
        self.settings_pointer = None
        self.setting_index = 0
        self.settings_error = ""
        self.canvas.reduced_motion = self.settings["reduced_motion"]
        self.manager = gui.UIManager(SIZE, DATA / "theme.json")
        self.dialogs = Dialogs(self)
        self.catalog, self.output_dir = catalog, output_dir
        self.keywords = {name: ui.part_keywords(name, part) for name, part in catalog.items()}
        self.search = gui.elements.UITextEntryLine(
            pg.Rect(33, 208, 161, 32), self.manager, visible=0, placeholder_text="Search parts"
        )
        self.view = "home"
        self.watch = None
        self.home_index = 0
        self.home_keys = MenuKeys()
        self.guide_index = 0
        self.guide_column = 0
        self.guide_keys = MenuKeys()
        self.guide_inputs = [False] * len(launcher.GUIDE_CARDS)
        self.guide_changed = {}
        self.edits = Edits(self)
        self.error = ""
        self.error_time = 0
        self.lesson = None
        self.category = "All"
        self.lower_rails = False
        self.power_panel = SupplyPanel()
        self.breakdown_page = 0
        self.pack_key = "Adafruit #328"
        self.preview_results = None
        self.preview_error = ""
        self.save_path = output_dir / "breadboard.json"
        self.battery_write_error = False
        self.battery_saved_at = None
        self.file_result = None
        self.logic_visit = None
        self.sandbox_from_map = False
        self.has_battery_save = self.save_path.is_file()
        self.running = True
        self.quit_prompt = None
        self.quit_error = ""
        self.dismiss_press = None
        self.dismiss_up = False
        self.board = Board()
        self.board.wiring = Wiring()
        pack = BATTERIES["Adafruit #328"]
        self.supply = Supply(pack["capacity_mah"], pack["battery_v"], product="Adafruit #328")
        self.target = 96
        self.bench = BenchView(self)
        self.pin_ref = None
        self.pin_map = PinMap()
        self.board_reference_drawn = None
        self.drawn_hint = None
        self.drawn_join = None
        self.board_input_covers = ()
        self.library_page = 0
        self.chart = None
        self.graph_pointer = None
        self.read_hour = None
        self.notice = ""
        self.clean_design = None
        self.campaign = None
        self.ferry_parent = self.ferry_activity = None
        self.ferry_return_pending = False
        self.workspace = None
        self.before_tidy_flip = []
        self.planner = None
        self.transition = None

    def attach_window(self):
        """Present the native editor in the playable window or a recording."""
        from battery_quest.workbench.board_workspace import BoardWorkspace
        from battery_quest.workbench.planner_window import PlannerWindow

        self.workspace = BoardWorkspace()
        self.planner = PlannerWindow()
        self.transition = SceneTransition()

    def present(self, seconds):
        """Use the same scene transitions in the game window and the playthrough."""
        editor = self.workspace and self.workspace.active
        tidying = getattr(editor, "tidy_pending_paint", False)
        if self.transition:
            self.transition.draw(self, seconds)
        else:
            self.draw()
        if tidying and not editor.tidy_pending_paint:
            # Even while the new board is being drawn the window shows the old
            # one. Keep these events ahead of fresh input on the next frame.
            for event in pg.event.get():
                if event.type == pg.MOUSEBUTTONDOWN:
                    event = pg.event.Event(event.type, {**event.dict, "before_tidy_flip": True})
                self.before_tidy_flip.append(event)

    def launch(self):
        """Show the menu once and open Campaign directly on later launches."""
        marker = self.output_dir / ".launched"
        returning = any((self.output_dir / name).is_file() for name in PLAYER_FILES)
        try:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            marker.touch(exist_ok=False)
        except FileExistsError:
            returning = True
        except OSError:
            self.notice = "Launch preference could not be saved."
        if returning:
            self.play_island()
            self.campaign.resume_saved_lab()

    def island(self):
        """Get the shared campaign for the map and the logic board."""
        if self.campaign is None:
            self.campaign = Campaign(
                self.canvas, self.output_dir, self.home_screen,
                settings=self.settings, sandbox_entry=self.open_sandbox,
                ferry_entry=self.open_ferry_lanterns,
                ferry_resume=(Path(self.output_dir) / FERRY_SAVE).is_file(),
            )
        return self.campaign

    def open_ferry_lanterns(self, parent):
        """Park the campaign and open an independently saved build."""
        if self.campaign is not parent:
            return
        if self.ferry_activity is None:
            finished = (capture(parent) if parent.number == FERRY and parent.won
                        else parent.drafts.completed.get(FERRY))
            self.ferry_activity = FerryLanternActivity.open(
                self.canvas, self.output_dir, self.settings, finished, self.leave_ferry_lanterns,
            )
        if self.ferry_activity is None:
            self.dialogs.confirm(
                "Two ferry lanterns", "Finish Ferry bell and save a working board to open this job.",
                lambda: None, "OK",
            )
            return
        parent.ferry_resume = True
        self.ferry_parent, self.campaign = parent, self.ferry_activity
        self.ferry_activity.resume()
        self.canvas.targets.clear()

    def leave_ferry_lanterns(self, activity):
        if self.campaign is activity and self.ferry_parent is not None:
            self.campaign, self.ferry_parent = self.ferry_parent, None
            self.campaign.drawn_mode = None
            self.ferry_return_pending = True
            self.canvas.targets.clear()

    def play_island(self):
        """Open the adventure map and reuse the campaign between visits."""
        self.view = "island"
        campaign = self.island()
        if campaign.mode == "map":
            self.canvas.targets.clear()
        else:
            campaign.show_map()
        pg.display.set_caption("Signal Island | Breadboard adventure")

    def show_characters(self):
        """Visit the guide gallery from the main menu."""
        self.canvas.targets.clear()
        self.view = "characters"
        self.guide_changed.clear()

    def open_watch(self):
        """Resume beacon plans without opening a project or campaign."""
        self.canvas.targets.clear()
        if self.watch is None:
            self.watch = BatteryWatch(self.canvas, self.home_screen, self.output_dir / WATCH_PLANS)
        self.view = "watch"

    def open_sandbox(self):
        """Open the full-catalog board with its battery setup and runtime test."""
        self.sandbox_from_map = self.view == "island" and self.campaign is not None
        self.canvas.targets.clear()
        self.create_board()
        if self.save_path.exists():
            self.restore()
        pg.display.set_caption("Signal Island | Sandbox")

    def open_logic_board(self):
        """Return to the originating screen without creating or reloading a battery design."""
        if self.view == "home":
            self.island().open_logic_board(self.home_screen, back_label="< Home")
        elif self.view == "editor":
            self.bench.cancel()
            campaign = self.island()
            campaign.open_logic_board(self.return_to_sandbox, back_label="< Sandbox")
            self.logic_visit = campaign.sandbox.saved, self.file_result
        else:
            return
        self.view = "island"

    def return_to_sandbox(self):
        """Resume the same Sandbox editing session."""
        self.view = "editor"

    def logic_return_notice(self):
        """Report the Logic save after the exit event has had a chance to write it."""
        before, previous_result = self.logic_visit
        self.logic_visit = None
        if self.file_result is not previous_result:
            return
        logic = self.campaign.sandbox
        if logic.unsaved_edits:
            self.project_result("Logic unsaved", "Open Logic and choose Retry to save its circuit.",
                                picture="warning", failed=True)
        elif logic.saved != before:
            self.project_result("Logic saved", "Press L to reopen the saved Logic board.", picture="save")

    def enter(self, board, message):
        """Load a design as a fresh editing session with a clean undo history."""
        self.battery_write_error = False
        self.battery_saved_at = None
        self.file_result = None
        self.logic_visit = None
        self.set_board(board, message)
        self.edits = Edits(self)
        self.view = "editor"
        if self.planner:
            self.planner.dock(self, False)
        self.lesson = self.chart = None
        self.error = ""
        self.reset_library()
        self.clean_design = deepcopy(self.design())

    def defaults(self):
        """Reset the project to the starter pack and a 96-hour target."""
        pack = BATTERIES["Adafruit #328"]
        self.supply = Supply(pack["capacity_mah"], pack["battery_v"], product="Adafruit #328")
        self.target = 96

    def create_board(self):
        """Open an empty breadboard with the default supply."""
        self.defaults()
        self.enter({}, "")

    def demo(self):
        """Start the guided wiring lesson on a clean workbench."""
        self.defaults()
        self.enter({}, "")
        self.lesson = Guide(self)

    def start_wiring_guide(self):
        """Run the guided example after confirming a replacement when needed."""
        if not self.board and self.design() == self.clean_design:
            self.demo()
            return
        self.dialogs.confirm(
            "Start wiring guide",
            "Start the guide on a fresh breadboard? Save your current circuit first to reopen it later.",
            self.demo,
            "Start guide",
        )

    def guide_battery(self):
        """Hand the wired project to the battery lesson after a valid preview."""
        self.lesson.finish()
        self.show_batteries()
        if self.preview_error:
            self.back()
            self.error, self.error_time = self.preview_error, 0
            return
        self.lesson = PowerGuide(self)
        self.notice = "Pack energy in Wh = capacity in mAh ÷ 1,000 × pack voltage. Both boards share the same battery."

    def pico_example(self):
        """Install the sample circuit where GP15 drives a red LED."""
        self.back()
        board = demo_board(self.catalog, ("Raspberry Pi Pico", "Kingbright WP7113ID"))
        board.wiring = Wiring({"P1": (0, 2, 2), "P2": (0, 25, 7)})
        for a, b in (
            (hole(0, 1, TOP_PLUS), pin_end("P1", "right0")),
            (hole(0, 4, TOP_MINUS), pin_end("P1", "right2")),
            (pin_end("P1", "left19"), pin_end("P2", "A")),
            (hole(0, 26, TOP_MINUS), pin_end("P2", "K")),
        ):
            board.wiring.wires.add(normalized_wire(a, b))
        self.replace_design(board, "GP15 drives the red LED branch.")
        self.bench.select(["P1"])

    def try_xor(self):
        """Start on an empty board, with all unused gate inputs tied low."""
        board = demo_board(self.catalog, ("74HC86 XOR", "1,000 Ω resistor", "Green LED · WP7113GD"))
        board.wiring = Wiring({"P1": (0, 9, 4), "P2": (0, 18, 7), "P3": (0, 21, 8)})
        connections = [
            *xor_leads(0, "P1"),
            (pin_end("P1", "1Y"), pin_end("P2", "1")),
            (pin_end("P3", "K"), hole(0, 22, LOWER_MINUS)),
        ]
        board.wiring.wires.update(normalized_wire(a, b) for a, b in connections)
        self.replace_design(
            board, "XOR demo   ·   1A is HIGH and 1B is LOW. Move 1A to ground to turn the LED off."
        )
        self.bench.select(["P1"])

    def design(self):
        """Collect the editable project fields used to detect unsaved changes."""
        return dict(self.board), self.board.wiring, self.supply, self.target

    def home_screen(self):
        """Return to the launcher and dismiss transient editing controls."""
        pg.display.set_caption(WINDOW_TITLE)
        self.has_battery_save = self.save_path.is_file()
        self.canvas.targets.clear()
        self.view = "home"
        self.logic_visit = None
        self.error = self.notice = ""
        self.edits.menu = None

    def leave_sandbox(self):
        """Return to the screen that launched the project, with the same map selection."""
        leave = self.play_island if self.sandbox_from_map else self.home_screen
        if self.design() == self.clean_design:
            leave()
            return
        destination = "to the map" if self.sandbox_from_map else "home"
        self.dialogs.confirm(
            "Leave Sandbox",
            f"Save this board before returning {destination}? Saving replaces the previous battery board. "
            "Choose Discard edits to keep the previous save.",
            leave,
            "Discard edits",
            save_first=self.save,
        )

    def pending_quit_saves(self):
        """Find edits and failed autosaves that need attention before closing."""
        campaign = self.ferry_parent or self.campaign
        in_sandbox = self.view in ("editor", "graph", "batteries", "feeds") or (
            self.view == "island" and campaign.sandbox_return == self.return_to_sandbox
        )
        saves = []
        if in_sandbox and self.design() != self.clean_design:
            saves.append(("battery board", self.save))
        if self.watch and self.watch.save_error:
            saves.append(("Battery Watch plans", self.watch.save))
        if campaign:
            logic = campaign.sandbox
            if logic and logic.unsaved_edits:
                saves.append(("Logic board", partial(logic.autosave, force=True)))
            saves.extend(campaign.pending_progress_saves())
        if self.ferry_activity:
            saves.extend(self.ferry_activity.pending_progress_saves())
        return saves

    @property
    def quit_open(self):
        return self.quit_prompt is not None

    def interrupt_gesture(self):
        """Stop a drag or pending preview when a modal takes the pointer."""
        if self.view == "island":
            game = self.campaign
            game.map_view.grab = None
            if game.mode == "fpga" and game.deck.workshop_page == "yard":
                game.deck.workshop.hover = None
            if game.mode == "bay":
                game.bay.motion.returning = True
            editor = game.sandbox if game.mode == "sandbox" else game
            if editor and editor.mode == "play":
                editor.view.release()
                if editor.drag is not None or editor.switch_press is not None:
                    editor.accept_event(pg.event.Event(pg.WINDOWFOCUSLOST))
            if self.workspace:
                self.workspace.tray_press = None
                self.workspace.swallow_up = False
                self.workspace.wire_pointer = (-1, -1)
                self.workspace.part_lens.suspend()
            return
        if self.lesson and self.view == "editor":
            self.lesson.dragging = self.lesson.armed = False
            self.lesson.hint = ""
        self.bench.camera.pan_start = self.bench.camera.pan_button = None
        self.bench.drag = self.bench.box_start = self.bench.click_contact = None

    def request_quit(self):
        """Protect unsaved work when the window is closed."""
        if self.quit_open:
            return
        if self.dialogs.panel and self.dialogs.protect_draft():
            return
        if pending := self.pending_quit_saves():
            self.interrupt_gesture()
            self.quit_prompt = QuitPrompt(self.canvas, pending)
        else:
            self.quit()

    def cancel_quit(self):
        """Return to the current view without changing its board or tools."""
        self.quit_prompt = None
        self.quit_error = ""
        self.canvas.targets.clear()

    def save_and_quit(self):
        """Close once every pending save reaches disk."""
        self.quit_prompt.retry(self)

    def quit(self):
        """End the application loop."""
        self.quit_prompt = None
        self.running = False

    def restore(self):
        """Load a saved board and restore its battery and target."""
        try:
            board, supply, target = read_board(self.save_path)
            self.enter(board, "Saved breadboard loaded.")
            self.supply, self.target = supply, target
            self.bench.refresh()
            self.clean_design = deepcopy(self.design())
        except FileNotFoundError:
            self.notice = "No saved Sandbox board yet."
        except (ValueError, OSError) as error:
            self.notice = f"Could not open saved board: {error}"

    def project_result(self, label, message, *, picture="parts", failed=False):
        self.notice = message
        self.file_result = ProjectResult(label, message, picture, failed, self.canvas.animation_time)

    def save(self):
        """Write the design, record the clean state and report success."""
        try:
            save_board(self.save_path, self.board, self.supply, self.target)
            self.clean_design = deepcopy(self.design())
            self.project_result("Saved", "Your circuit is in breadboard.json.", picture="save")
        except (ValueError, OSError) as error:
            self.battery_write_error = True
            reason = getattr(error, "strerror", None) or str(error) or "Check the save folder."
            self.project_result("Unsaved", f"Retry with Ctrl+S. {reason}", picture="save", failed=True)
            return False
        self.battery_write_error = False
        self.battery_saved_at = self.canvas.animation_time
        return True

    def save_button(self, rect, caption):
        """Show the outcome on the same control, including after a keyboard save."""
        c = self.canvas
        recent = self.battery_saved_at is not None and c.animation_time - self.battery_saved_at < 1.4
        if self.battery_write_error:
            c.button(rect, "Retry save" if rect.w >= 95 else "Retry", self.save, RED, INK)
        elif recent and self.design() == self.clean_design:
            c.button(rect, "Saved", self.save, MINT, INK, picture="save")
        else:
            c.button(rect, caption, self.save)

    def place_part(self, name):
        """Create a socket using the catalog profile when available."""
        return place(self.board, name, self.catalog.get(name))

    def custom(self):
        """Do not allocate a socket or an Undo step until the load is saved."""
        self.dialogs.edit(self)

    def add_custom(self, name, profile):
        """Install the complete, validated draft as one reversible edit."""
        self.bench.cancel()
        self.edits.swap = self.edits.join_mode = None
        self.edits.box_mode = False
        self.edits.checkpoint(track_view=True)
        PartGroup.draft(self.bench, name, profile).install(self.bench)
        if self.planner:
            self.planner.dock(self, False)
        self.notice = (f"{self.bench.selected}   {name} placed on Board {self.bench.page + 1}. "
                       "Press M to move it or E to edit.")

    def remove_part(self, ref):
        """Remove a socket and its wiring as one undoable operation."""
        self.edits.checkpoint()
        self.board.wiring.forget(ref)
        del self.board[ref]
        self.bench.cancel()
        self.bench.select([])
        self.bench.refresh()

    def update_part(self, ref, name, profile):
        """Update the label and load data, accounting for footprint changes."""
        socket = self.board[ref]
        art = profile.art or socket.art_hint
        if art_of(socket) != art:
            change = PartChange(self.edits, ref)
            change.plan(self.edits, name, profile)
            change.install(self.edits)
            return
        self.edits.checkpoint()
        socket.label, socket.profile = name, profile
        self.bench.refresh()
        if self.bench.refs() == {ref}:
            self.bench.motion.mark_landing(self.bench)

    def footprint_position(self, ref, art):
        """Find a home for an upright replacement without moving the old part."""
        layout = self.board.wiring
        spot = layout.positions[ref]
        if layout.fits(self.board, art, spot, ref, turns=0):
            return spot
        upright = replace(layout, turns={**layout.turns, ref: 0})
        return upright.free_position(self.board, art, spot[0], ref)

    def set_board(self, board, message):
        """Bind the replacement design to a fresh breadboard view."""
        design = Board(board)
        design.wiring = getattr(board, "wiring", None) or Wiring.from_parallel(design)
        self.board = design
        self.bench = BenchView(self)
        self.pin_ref = None
        self.notice = message

    def replace_design(self, board, message):
        """Make a whole-project replacement reversible through undo."""
        self.edits.checkpoint(track_view=True)
        self.edits.swap = self.edits.menu = self.edits.join_mode = None
        self.set_board(board, message)

    def import_file(self, path):
        """Parse a KiCad design and confirm replacing the current project."""
        try:
            board = import_board(path, self.catalog)
        except (ValueError, OSError) as error:
            self.project_result("Try again", f"Import failed: {error}", failed=True)
            return
        unknown = sum(s.profile is None for s in board.values())
        parts = "1 part" if len(board) == 1 else f"{len(board)} parts"
        notice = f"Imported {parts} with starter power jumpers."
        if unknown:
            notice += " Use Set current to fill in missing values."

        def accept():
            self.replace_design(board, notice)
            if self.planner:
                self.planner.library.index = None
            self.project_result("KiCad", notice)

        self.interrupt_gesture()
        self.dialogs.confirm(
            "KiCad parts",
            "Parts start with power jumpers. Use your schematic to wire signals. "
            "Ctrl+Z brings back the previous board and zoom.",
            accept,
            "Import parts",
            import_preview=(path.name, board, unknown),
        )

    def browse_import(self):
        self.dialogs.file(self.import_file)

    def review_current(self):
        """Open the next unresolved load's editor without changing the circuit."""
        ref = next((ref for ref, socket in self.board.items() if socket.profile is None), None)
        if ref is None:
            return
        if self.edits.clipboard_busy:
            self.notice = "Finish this edit or press Esc before setting current."
            return
        b = self.bench
        page, refs, wire = b.page, b.refs(), b.selected_wire
        crop, zoom, cursor = b.camera.crop.copy(), b.camera.zoom, deepcopy(b.cursor)
        index = self.planner.library.index if self.planner else None

        def restore():
            b.page, b.camera.crop, b.camera.zoom, b.cursor = page, crop, zoom, cursor
            b.select(refs)
            b.selected_wire = wire
            b.move_pointer((-100, -100))
            if self.planner:
                self.planner.library.index = index

        if self.planner:
            self.planner.library.index = None
        b.cursor.clear()
        position = b.layout.positions[ref]
        if position[0] != page:
            b.page_to(position[0])
        b.select([ref])
        b.reveal_selection()
        self.dialogs.edit(self, ref, on_cancel=restore)

    def clear(self):
        """Ask before removing all loads from the workbench."""
        self.dialogs.confirm(
            "Clear breadboard",
            "Remove all loads from this breadboard?",
            lambda: self.replace_design({}, "Drag a catalog part onto an open group of holes."),
            "Clear board",
        )

    @property
    def edit_in_progress(self):
        """Tell the editor when testing would interrupt a build gesture."""
        return self.edits.pending or self.edits.join_mode is not None or self.edits.box_mode

    def start_test(self, *, keep_progress=False):
        """Validate the wiring and prepare runtime playback for the chosen pack."""
        if self.planner and self.view == "editor" and self.edit_in_progress:
            self.notice = "Finish the current edit or press Esc first."
            return
        self.bench.cancel()
        try:
            results = simulate(self.board, self.supply, self.target, strict=True)
            self.chart = EnergyChart(results, size=PLOT_RECT.size)
        except ValueError as error:
            self.chart = None
            self.error, self.error_time = str(error), 0
            return
        self.view = "graph"
        self.graph_pointer = self.read_hour = None
        self.canvas.targets.clear()
        self.error = ""
        if not keep_progress:
            self.speed = 2 if self.settings["double_speed"] else 1
            self.breakdown_page = 0
            self.elapsed = 0.0
            self.paused = False
        self.recommendation = recommendation_text(results)
        self.refresh_plot()
        self.notice = f"Testing {len(results[0].components)} loads. Hover or use Left / Right to read the graph. Tab jumps to a cutoff or the goal."

    def refresh_plot(self):
        """Map elapsed playback time to simulated hours and redraw the graph."""
        self.hours = self.chart.horizon * (self.elapsed / TEST_SECONDS)
        self.chart.update(self.hours)
        buffer = self.chart.canvas.buffer_rgba()
        self.plot = pg.image.frombuffer(buffer, self.chart.canvas.get_width_height(), "RGBA").copy()
        self.last_frame = self.elapsed

    def advance(self, seconds):
        """Tick interface animations and throttle runtime plot updates."""
        self.canvas.advance(seconds)
        if self.quit_open:
            return
        if self.settings_open or self.dialogs.open:
            return
        if self.view == "island":
            self.campaign.advance(seconds)
            return
        if self.lesson is not None:
            self.lesson.advance(seconds)
        self.error_time += seconds
        if self.view != "graph" or self.chart is None or self.paused or self.elapsed >= TEST_SECONDS:
            return
        self.elapsed = min(TEST_SECONDS, self.elapsed + seconds * self.speed)
        if self.elapsed == TEST_SECONDS:
            self.finish_playback()
        elif self.elapsed - self.last_frame >= 0.10:
            self.refresh_plot()

    def finish_playback(self):
        """Show the final readings and notify the active lesson."""
        self.elapsed = TEST_SECONDS
        self.paused = False
        self.refresh_plot()
        self.notice = "Hover or use Left / Right to read the graph. Tab jumps to a cutoff or the goal. Space runs the test again."
        if self.lesson:
            self.lesson.results_ready()

    def back(self):
        """Return to circuit editing and dismiss the current detail view."""
        self.view = "editor"
        self.chart = None
        self.graph_pointer = self.read_hour = None
        self.canvas.targets.clear()
        self.pin_ref = None
        self.notice = ""

    def pause(self):
        """Toggle runtime playback without changing the simulated time."""
        self.paused = not self.paused
        if self.paused and self.last_frame != self.elapsed:
            self.refresh_plot()

    def export(self):
        """Write the current results and display the destination or error."""
        try:
            folder = export_results(self.chart.results, self.output_dir)
        except (ValueError, OSError) as error:
            self.notice = f"Export failed: {error}"
            return
        self.notice = f"Saved {folder.parent.name}/{folder.name}/  •  results.json and comparison.png"

    def catalog_page(self, page):
        """Match the next Pick to the first visible card after paging or filtering."""
        self.library_page = page
        if (self.planner and self.planner.panels and not self.search.is_focused
                and not self.lesson and self.planner.library.browsing(self)):
            self.planner.library.start(self)

    def filter_parts(self, name):
        """Switch library categories and restart at the first page."""
        self.category = name
        self.catalog_page(0)

    def clear_search(self):
        """Clear the text filter and reset library pagination."""
        self.search.set_text("")
        self.catalog_page(0)

    def reset_library(self):
        """Show the full component library from the first page."""
        self.clear_search()
        self.filter_parts("All")

    def pick_part(self, name):
        """Route a catalog choice to replacement or drag placement."""
        if self.edits.swap:
            self.edits.swap.choose(self.edits, name)
            return
        self.bench.begin_catalog(name)

    def show_batteries(self):
        """Open pack selection with current results or a fresh circuit preview."""
        self.view = "batteries"
        self.graph_pointer = None
        self.canvas.targets.clear()
        self.preview_error = ""
        self.pack_key = pack_name(self.supply)
        if self.chart:
            return
        self.preview_results = None
        try:
            self.preview_results = simulate(self.board, self.supply, self.target, strict=True)
        except ValueError as problem:
            self.preview_error = str(problem)

    def preview_pack(self, name):
        """Highlight a candidate and tell the guide about the selection."""
        self.pack_key = name
        self.canvas.targets.clear()
        if self.lesson:
            self.lesson.pack_selected()

    def choose_pack(self, name, pack):
        """Apply the pack and recompute any displayed estimates."""
        self.edits.checkpoint()
        self.supply = replace(
            self.supply, product=name, capacity_mah=pack["capacity_mah"], battery_v=pack["battery_v"]
        )
        if self.chart:
            self.lesson = None
            self.start_test(keep_progress=self.view == "graph")
            self.notice = f"Selected {name}. Save the board to keep this battery."
            return
        self.show_batteries()
        self.notice = f"Selected {name} for your circuit."

    def leave_batteries(self):
        """Return to the results if available, otherwise reopen the editor."""
        self.graph_pointer = None
        self.canvas.targets.clear()
        self.view = "graph" if self.chart else "editor"

    def open_power(self):
        """Open the supply view with the upper rail pair selected."""
        self.view = "feeds"
        self.notice = ""
        self.lower_rails = False
        self.power_panel.open(self)

    def rail_output(self):
        """Find the selected rails' feed or propose one for unused rails."""
        page = self.power_panel.page if self.view == "feeds" else self.bench.page
        lower = self.lower_rails
        for key, feed in self.board.wiring.feeds.items():
            if (feed.page, feed.lower) == (page, lower):
                return key, feed
        return ui.next_feed(self.board.wiring, page, lower)

    def set_rail_voltage(self, voltage):
        """Apply a voltage choice to the selected rail pair."""
        key, feed = self.rail_output()
        self.save_feed(key, replace(feed, voltage=voltage))

    def edit_feed(self):
        """Open the output editor for the selected rails."""
        self.dialogs.feed(self, *self.rail_output())

    def reconnect_feed(self, key):
        """Replace the output's current wiring with both default rail leads."""
        self.edits.checkpoint()
        feed = self.board.wiring.feeds[key]
        self.board.wiring.disconnect("source", key)
        self.board.wiring.wires.update(feed.leads(key))
        if self.bench.selected_wire not in self.board.wiring.wires:
            self.bench.selected_wire = None
        self.bench.refresh()
        self.power_panel.reset(self)
        self.notice = f"Reconnected both leads for {feed.name}."

    def save_feed(self, key, feed):
        """Validate a proposed rail configuration before updating the project."""
        # Validate on a copy before adding a history entry.
        layout = deepcopy(self.board.wiring)
        layout.set_feed(key, feed)
        self.edits.checkpoint()
        self.board.wiring = layout
        self.bench.refresh()
        if self.view == "feeds":
            self.power_panel.page = feed.page
            self.power_panel.reset(self)
        else:
            self.bench.page_to(feed.page)
        if self.bench.selected_wire not in self.board.wiring.wires:
            self.bench.selected_wire = None
        self.lower_rails = feed.lower
        self.notice = f"{feed.name} supplies Board {feed.page + 1}."

    def remove_feed(self, key):
        """Remove the supply and its leads, then refresh the circuit."""
        self.edits.checkpoint()
        self.board.wiring.remove_feed(key)
        if self.bench.pending and self.bench.pending[:2] == ("source", key):
            self.bench.cancel()
        if self.bench.selected_wire not in self.board.wiring.wires:
            self.bench.selected_wire = None
        self.bench.refresh()
        self.power_panel.reset(self)
        self.notice = "Output removed. Undo on the board restores its leads."

    def show_rails(self, page):
        """Focus the workbench on the selected supply's breadboard."""
        self.back()
        if page != self.bench.page:
            self.bench.page_to(page)
        b = self.bench
        target = hole(page, 28, LOWER_PLUS if self.lower_rails else TOP_PLUS)
        b.cursor.aim(b, target)
        self.canvas.press(b.camera.screen(b.point(target)))
        self.notice = ""
        b.cursor.location = f"Board {page + 1}   ·   {b.name(target)}. Follow the highlighted rail."

    def inspect(self, ref):
        """Show the selected part's pin map or open its load editor."""
        self.bench.drag = self.bench.armed = None
        profile = self.board[ref].profile
        if profile and profile.art in PINOUTS:
            self.pin_map.open(self, ref)
            return
        self.dialogs.edit(self, ref)

    def selection_bar(self):
        """Show details and editing commands for the current selection."""
        c, bench = self.canvas, self.bench
        c.box((24, 546, 952, 36), PANEL, LINE)
        ui.board_selector(self, 29, 550)
        missing = sum(socket.profile is None for socket in self.board.values())
        if not bench.panels:
            c.text("F2   Return to the big board and choose a power setup.", 182, 555, 14, MUTED)
            return
        if missing:
            c.button((554, 550, 187, 25), f"Set current [I] · {missing}", self.review_current, MINT, INK)
        if bench.selected_wire:
            a, b = bench.selected_wire
            c.text(f"{bench.name(a, on_board=True)}  to  {bench.name(b, on_board=True)}",
                   182, 555, 13, GOLD, width=362 if missing else 590)
            c.button((832, 550, 132, 25), "Remove jumper", lambda: bench.remove_wire(bench.selected_wire))
            return
        if len(bench.refs()) > 1:
            c.text(f"{len(bench.refs())} components selected", 182, 555, 14, MINT)
            return
        if bench.selected not in self.board:
            return
        ref = bench.selected
        c.text(bench.describe(ref), 182, 555, 14, MINT, width=362 if missing else 555)
        c.button((857, 550, 107, 25), "Edit load", lambda: self.dialogs.edit(self, ref))
        if art_of(self.board[ref]) in PINOUTS:
            c.button((753, 550, 94, 25), "Pins [P]", lambda: self.inspect(ref))

    def workbench(self):
        """Draw the guided lesson or the editor with its local wiring checks."""
        if self.lesson is not None:
            self.lesson.draw()
            return
        if self.planner and self.planner.draw(self):
            return
        c = self.canvas
        c.text("Sandbox", 24, 127, 17, WHITE, True)
        sandbox_link.editor_link(self, (148, 115, 121, 36), "Logic [L]" if self.planner else "Logic board [L]", MINT, INK)
        c.button((973, 57, 135, 32), "Guide [G]" if self.planner else "Wiring guide",
                 self.start_wiring_guide, picture="book")
        self.save_button(pg.Rect(445, 115, 99, 36), "Save board")
        c.button((554, 115, 111, 36), "Clear board", self.clear)
        c.button((677, 115, 140, 36), "Battery setup", lambda: self.dialogs.supply(self))
        c.button((830, 115, 146, 36), "Import KiCad", self.browse_import, picture="parts")
        c.button((273, 115, 157, 36), "Power supplies", self.open_power)
        c.button((994, 115, 153, 36), "Compare packs" if self.planner else "Battery overview", self.show_batteries)
        c.button((1159, 115, 97, 36), "< Map" if self.sandbox_from_map else "< Home", self.leave_sandbox)
        hover = ui.catalog(self)
        ui.sidebar(self, hover)
        self.selection_bar()
        chosen = self.supply
        c.box((24, 590, 952, 39), TILE, LINE)
        c.text(f"Your pack   {chosen.capacity_mah:g} mAh  /  {chosen.battery_v:g} V", 39, 601, 14, WHITE)
        c.text(f"Target   {self.target:g} h", 360, 601, 14, WHITE)
        local = {r for r, p in self.board.wiring.positions.items() if p[0] == self.bench.page}
        status = f"Board {self.bench.page + 1}   {self.bench.power_summary(local)}"
        if self.bench.nets.shorted:
            status = "Power short"
        if self.bench.panels:
            c.text(status, min(587, 795 - font(14).size(status)[0]), 601, 14, GOLD)
            c.button((807, 595, 153, 27), "Run test [T]" if self.planner else "Run test   >",
                     self.start_test, MINT, INK, picture="bolt",
                     muted=bool(self.planner and self.edit_in_progress))
        info_button(c, (326, 609), self.dialogs.battery_help)
        ui.board_tools(self)
        ui.edit_toolbar(self)
        wire = self.bench.selected_wire
        color = self.bench.layout.colors.get(wire, "Auto") if wire else self.bench.ink
        c.text("Selected wire" if wire else "New wire", 129, 700, 15, MINT)
        library = self.planner.library if self.planner else None
        browsing = library and (self.search.is_focused or library.browsing(self))
        hovered = palette(c, 255, 694, color, self.bench.pick_color, inline=bool(browsing))
        c.text(hovered or color, 606, 700, 15, GOLD if hovered else WHITE)
        if browsing:
            library.draw(self)
        elif self.planner and self.bench.armed:
            c.text(self.bench.placement.label(self.bench), 355, 662, 14, MUTED)
        local_issues = [msg for r, msg in self.bench.incomplete.items() if r in local]
        if local_issues:
            c.text("Wiring check  ·  " + local_issues[0], 24, 632, 13, GOLD, width=1220)
        # While docking, the board scales inside its new viewport.
        self.bench.draw(c)
        if self.planner and self.planner.drawer:
            self.planner.popup(self, color)

    def result_card(self, case, index):
        """Show pack specifications, runtime and fit for one simulation."""
        x, y = 681, 169 + index * 169
        c = self.canvas
        color = COLORS[index]
        c.box((x, y, 295, 157), PANEL, LINE)
        c.box((x, y, 5, 157), color)
        c.text(case.name, x + 17, y + 10, 15, color, True)
        # Battery cells show the live reading even when inspecting a future hour.
        charge = case.remaining_wh(self.hours) / case.usable_wh
        c.box((x + 240, y + 10, 36, 15), INK, color)
        c.box((x + 276, y + 14, 3, 7), color)
        for cell in range(4):
            fraction = min(1, max(0, 4 * charge - cell))
            c.box((x + 243 + cell * 8, y + 13, 6, 9), LINE)
            if fraction:
                c.box((x + 243 + cell * 8, y + 13, max(1, round(6 * fraction)), 9), color)
        c.text(pack_name(case.supply), x + 17, y + 35, 18, WHITE, width=264)
        specs = f"{case.supply.capacity_mah:g} mAh   ·   {case.supply.battery_v:g} V"
        c.text(specs, x + 17, y + 60, 15, MUTED, width=264)
        c.text(runtime_text(case.runtime_h), x + 17, y + 81, 26, WHITE, width=264)
        status = {
            "Meets target": f"Meets {case.target_h:g} h target",
            "Too little energy": f"Misses {case.target_h:g} h target",
        }.get(case.fit_status, case.fit_status)
        c.text(status, x + 17, y + 124, 15, color if case.fit_status == "Meets target" else RED, width=264)

    def target_card(self, case):
        """Report remaining energy and the runtime margin at the target."""
        c = self.canvas
        c.box((681, 338, 295, 157), PANEL, LINE)
        c.text(f"At the {case.target_h:g} h target", 699, 351, 15, GOLD, True, width=262)
        c.text("Energy remaining", 699, 383, 15, MUTED)
        c.text(f"{case.remaining_wh(case.target_h):,.3f} Wh", 699, 406, 25, WHITE, width=262)
        margin = case.runtime_h - case.target_h
        label = "No depletion at this load"
        if isfinite(margin):
            label = f"{abs(margin):,.2f} h " + ("to spare" if margin >= 0 else "short")
        c.text(label, 699, 457, 15, MINT if margin >= 0 else RED, width=262)

    def recommendation_panel(self):
        """Explain the pack decision and offer to apply an eligible choice."""
        c = self.canvas
        results = self.chart.results
        reason, runtime, current = self.recommendation
        c.box((681, 507, 575, 128), PANEL, LINE)
        if len(results) == 1:
            c.text(reason, 699, 524, 15, GOLD, True)
            c.text(runtime, 699, 563, 15, WHITE, width=540)
            c.text(current, 699, 593, 15, MUTED, width=540)
            return
        name = results[1].supply.product
        c.text(f"Why {name}?", 699, 518, 15, GOLD, True)
        c.text(reason, 699, 544, 15, WHITE, width=540)
        c.text(runtime, 699, 575, 15, MUTED, width=296)
        c.text(current, 699, 599, 15, MUTED, width=296)
        if self.supply == results[1].supply:
            c.text("Already selected", 1032, 585, 15, MINT, True)
            return
        if self.lesson and not self.lesson.comparing:
            c.text("Compare in the last step", 1021, 585, 15, MUTED)
            return
        c.button(
            (999, 575, 241, 42),
            "Use recommended",
            lambda: self.choose_pack(name, BATTERIES[name]),
            MINT,
            INK,
            picture="battery",
        )

    def hover_hours(self):
        """Convert the hovered plot coordinate to a simulated hour."""
        if self.dialogs.open or self.settings_open:
            return None
        if self.read_hour is not None:
            return self.read_hour
        if self.graph_pointer is None:
            return None
        # Matplotlib measures from the lower left, Pygame from the upper left.
        x, y = self.graph_pointer
        return self.chart.time_at(x - PLOT_RECT.left, PLOT_RECT.bottom - y)

    def draw_runtime_plot(self):
        """Draw runtime traces with energy readings at the inspected time."""
        c = self.canvas
        c.screen.blit(self.plot, PLOT_RECT)
        hours = self.hover_hours()
        if hours is None:
            return
        axes = self.chart.axes
        y = self.graph_pointer[1] if self.read_hour is None else PLOT_RECT.centery
        guide_x, _ = axes.transData.transform((hours, 0))
        x = PLOT_RECT.left + round(guide_x)
        top = PLOT_RECT.bottom - round(axes.bbox.ymax)
        bottom = PLOT_RECT.bottom - round(axes.bbox.ymin)
        accent = GOLD if self.read_hour is not None else MUTED
        pg.draw.line(c.screen, accent, (x, top), (x, bottom))
        cursor = round(c.menu.slide(c, "runtime point", x))
        for i in range(4):
            c.box((cursor - 7 + 2 * i, top + 2 * i, 15 - 4 * i, 2), accent)
        landmark = reading_label(self.chart, hours)
        inset = 22 if landmark else 0
        tip = pg.Rect(0, 0, 212, 42 + inset + 50 * len(self.chart.series))
        tip.midleft = (x + 15, y)
        if tip.right > PLOT_RECT.left + axes.bbox.xmax:
            tip.right = x - 15
        tip.top = max(top + 5, min(tip.top, bottom - tip.height - 5))
        c.box(tip.move(3, 3), "#081421")
        c.box(tip, BG, accent)
        title = "Forecast" if self.elapsed < TEST_SECONDS and hours > self.hours else "At"
        c.text(f"{title} {runtime_text(hours)}", tip.x + 12, tip.y + 8, 15, WHITE, True, width=188)
        if landmark:
            c.text(landmark, tip.x + 12, tip.y + 30, 15, GOLD, width=188)
        for index, case in enumerate(self.chart.series):
            color = COLORS[index]
            wh = case.remaining_wh(hours)
            row = tip.y + 37 + inset + index * 50
            c.text(case.name, tip.x + 12, row, 15, color)
            c.text(f"{wh:,.3f} Wh  ·  {wh / case.usable_wh:.1%}", tip.x + 12, row + 20, 15, WHITE, width=190)
            if hours <= case.runtime_h:
                _, py = axes.transData.transform((hours, wh))
                point = x, PLOT_RECT.bottom - round(py)
                pg.draw.circle(c.screen, INK, point, 7)
                pg.draw.circle(c.screen, color, point, 5)

    def results_screen(self):
        """Present the energy plot, comparison cards and playback controls."""
        c = self.canvas
        if not self.lesson:
            c.text("Runtime test", 24, 127, 20, WHITE, True)
            command = "Esc   Clear reading" if self.read_hour is not None else "Esc   Sandbox"
            c.text("Left / Right   Read time      Home / End   First / last      " + command, 352, 125, 16, MUTED, width=728)
            c.button(BACK, "Sandbox", self.back, picture="back")
        c.box((24, 169, 641, 466), PANEL, LINE)
        c.text("Energy remaining", 40, 176, 15, WHITE, True)
        c.text(f"At {runtime_text(self.hours)}", 40, 197, 14, MUTED, width=199)
        for index, case in enumerate(self.chart.series):
            x = 251 + index * 188
            c.text(case.name, x, 176, 15, COLORS[index])
            left = case.remaining_wh(self.hours)
            reading = f"{left:,.3f} Wh  ·  {left / case.usable_wh:.1%}"
            if self.hours >= case.runtime_h:
                reading = f"Empty at {runtime_text(case.runtime_h)}"
            c.text(reading, x, 197, 14, WHITE, width=173)
            self.result_card(case, index)
        if len(self.chart.series) == 1:
            self.target_card(self.chart.results[0])
        info_button(c, (643, 193), self.dialogs.battery_help)
        self.load_breakdown()
        self.recommendation_panel()
        self.draw_runtime_plot()
        if self.lesson:
            self.lesson.draw()
        draw_transport(self)

    def toggle_speed(self):
        """Switch between normal and double-speed playback."""
        self.speed = 3 - self.speed

    def load_breakdown(self):
        """Page through the average power drawn by individual components."""
        c = self.canvas
        first = self.chart.results[0]
        c.box((992, 169, 264, 326), PANEL, LINE)
        c.text("Load breakdown", 1007, 180, 15, MINT, True)
        c.text(f"{watts_to_milliwatts(first.load_w):,.2f} mW average", 1007, 207, 16, WHITE, width=234)
        names = sorted(first.power_w, key=first.power_w.get, reverse=True)
        start = self.breakdown_page * 4
        for i, name in enumerate(names[start : start + 4]):
            y = 243 + i * 53
            c.text(name, 1007, y, 15, WHITE, width=234)
            c.text(f"{watts_to_milliwatts(first.power_w[name]):.4g} mW", 1007, y + 20, 15, GOLD)
            if first.load_w:
                c.box((1007, y + 42, 230, 3), LINE)
                c.box((1007, y + 42, round(230 * first.power_w[name] / first.load_w), 3), MINT)
        if len(names) > 4:
            c.text("PgUp / PgDn", 1143, 461, 14, MUTED)
            pager(
                c,
                *LOAD_ORIGIN,
                len(names),
                4,
                self.breakdown_page,
                lambda n: setattr(self, "breakdown_page", n),
            )

    def draw(self):
        """Render the active view and keep the quit prompt above it."""
        self.settings_covers = ()
        if not self.settings_open:
            self.settings_pointer = None
        self.canvas.menu.begin()
        self.canvas.board_buttons = False
        if self.quit_open:
            # Redrawing the editor here can fold away an open drawer, discard
            # its hit areas or replace a wide board with the docked view.
            self.quit_prompt.draw(self)
            self.canvas.menu.finish(self.canvas)
            return
        if self.settings_scene is not None:
            self.canvas.screen.blit(self.settings_scene, (0, 0))
            preferences.draw(self, preferences.MAP_GEAR)
            self.canvas.draw_feedback()
            self.canvas.menu.finish(self.canvas)
            return
        if self.workspace:
            self.workspace.prepare(self)
        self.draw_view()
        if self.workspace:
            self.workspace.draw(self)
        self.drawn_board = self.board_projection()
        g = self.campaign if self.view == "island" else None
        wipe = g and (g.travel or (g.entry and g.entry.elapsed is not None))
        self.canvas.menu.finish(self.canvas, skip=wipe or (self.transition and self.transition.outgoing is not None))

    def draw_view(self):
        """Render the active application view and its overlays."""
        c = self.canvas
        self.drawn_hint = None
        self.drawn_join = None
        self.board_input_covers = ()
        if self.view == "editor" and self.logic_visit is not None:
            self.logic_return_notice()
        if self.view == "island":
            self.board_reference_drawn = None
            self.campaign.draw(self.workspace.under_panel if self.workspace else None)
            self.ferry_return_pending = False
            if not self.campaign.travel:
                # Meter Bay can start a visit while drawing the new reading.
                self.drawn_hint = self.campaign.hint_visit
            field_test = self.campaign.mode == "bay" and self.campaign.bay.screen in (
                "sensor_check", "filter_tune", "power_audit", "recorder_feed", "cargo_camera", "sensor_cartridge",
                "display_voltage", "dock_polarity", "pedal_resistors", "receiver_calibration",
            )
            if (self.campaign.mode in ("map", "reef_check", "rescue_clock") or field_test) and not (
                self.campaign.entry or self.campaign.travel or self.campaign.star_book
            ):
                preferences.draw(self, preferences.MAP_GEAR)
            return
        charge = 1.0
        if self.view == "graph":
            selected = self.chart.results[0]
            charge = selected.remaining_wh(self.hours) / selected.usable_wh
        c.start_frame(charge, guided=self.lesson is not None and self.view != "editor")
        if (
            self.pin_ref not in self.board
            or getattr(self.board[self.pin_ref].profile, "art", "") not in PINOUTS
        ):
            self.pin_ref = None
        self.board_reference_drawn = None
        if self.view in ("feeds", "graph"):
            self.board_reference_drawn = self.view
        elif self.view == "editor" and self.pin_ref is not None:
            self.board_reference_drawn = "pin map"
        screens = {
            "home": lambda: launcher.home(self),
            "characters": lambda: launcher.characters(self),
            "watch": lambda: self.watch.draw(),
            "feeds": lambda: ui.supplies_screen(self),
            "editor": (lambda: self.pin_map.draw(self)) if self.pin_ref else self.workbench,
            "graph": self.results_screen,
            "batteries": lambda: draw_batteries(self),
        }
        if self.view in ("graph", "batteries", "feeds") or self.view == "editor" and self.pin_ref:
            c.board_buttons = True
            if self.view == "editor":
                c.pointer_override = self.pin_map.pointer
            elif self.view == "feeds":
                c.pointer_override = self.power_panel.pointer
            else:
                c.pointer_override = self.graph_pointer or (-1, -1)
            screens[self.view]()
            if self.view == "feeds":
                self.power_panel.finish(self)
            c.board_buttons = False
            c.pointer_override = None
        else:
            screens[self.view]()
        show_search = self.view == "editor" and not (
            self.pin_ref or self.edits.menu or self.dialogs.open or self.settings_open or self.lesson
        ) and (not self.planner or self.planner.panels)
        if show_search != bool(self.search.visible):
            if self.search.is_focused:
                self.manager.set_focus_set(None)
            self.search.visible = int(show_search)
            self.manager.update(0)
        aiming = self.view == "editor" and self.bench.cursor.target and not self.pin_ref and not self.lesson
        notice = self.notice
        if aiming and not notice:
            notice = self.bench.cursor.location
        if self.view == "editor" and self.planner and not (self.pin_ref or self.lesson or self.planner.drawer):
            if self.edits.menu:
                notice = "Use the arrows to choose an action. Press Enter to confirm or Esc to return to the board."
            elif self.planner.panels and self.search.is_focused:
                if self.planner.library.holding(self):
                    notice = "Enter returns to your edit and keeps the filter. Esc clears the search."
                elif ui.filtered_parts(self):
                    notice = "Type a part name or value. Enter shows the first result. Esc clears the search."
                elif self.edits.replacing:
                    notice = "No matching parts. Change the search or press Enter, then choose Show all."
                else:
                    notice = "No matching parts. Change the search or press Enter to show all parts."
            elif self.planner.panels and self.planner.library.index is not None and not ui.filtered_parts(self):
                notice = "Enter shows all parts. Ctrl+F returns to search. Left and Right change category."
            elif self.planner.panels and self.planner.library.index is not None and not self.edits.replacing:
                notice = "Enter picks up the highlighted part. Page Up and Page Down turn pages. Or drag a card onto the board."
        if self.view == "batteries" and not self.lesson:
            current = pack_name(self.supply)
            notice = f"Using {current}. Preview any pack without changing the circuit. Esc leaves your choice as it was."
        move_keys = (self.view == "editor" and self.planner and self.bench.armed and self.bench.panels and not (
            self.planner.drawer or self.pin_ref or self.lesson or self.edits.menu or self.edits.swap or
            self.dialogs.open or self.settings_open or self.search.is_focused or self.planner.busy(self.bench)
        ))
        notice_width = 630 if aiming else 755 if move_keys else 1232
        if (self.view == "editor" and self.planner and not self.planner.panels and self.edits.clipboard
                and not (self.planner.drawer or aiming or self.pin_ref or self.lesson or self.edits.menu
                         or self.edits.clipboard_busy or self.error or self.dialogs.open or self.settings_open)):
            self.planner.clipboard(self)
            notice_width = 750
        history = self.edits.history_result
        result = next((entry for entry in (self.file_result, history) if entry and entry.visible(self)), None)
        if result:
            result.draw(c, notice_width)
        else:
            if history and notice == history.message:
                notice = history.message_for(notice_width)
            c.text(notice, 25, 748, 15, MUTED, width=notice_width)
        wire_keys = (aiming and self.planner and not (
            self.planner.drawer or self.edits.menu or self.edits.swap or self.edits.join_mode or
            self.dialogs.open or self.settings_open or self.search.is_focused or self.planner.library.index is not None
        ))
        if wire_keys:
            self.bench.cursor.draw_keys(self.bench)
        elif move_keys:
            self.bench.placement.draw_keys(self.bench)
        elif aiming and not self.planner:
            c.text(self.bench.cursor.hint(self.bench), 668, 748, 15, MINT, width=590)
        if self.error and self.view == "editor" and not (result or self.pin_ref or self.edits.join_mode or self.edits.swap):
            flash = not c.reduced_motion and self.error_time < 3 and int(self.error_time * 2) % 2 == 0
            width = 638 if wire_keys else 770 if move_keys else 1248
            c.box((16, 737, width, 39), "#753d40" if flash else "#49313a", "#e87f72")
            c.text("!  RUN BLOCKED", 31, 750, 11, GOLD, True)
            if wire_keys or move_keys:
                board_text.show(c, (192, 739, width - 186, 35), self.error, WHITE, 15, rows=2)
            else:
                c.text(self.error, 201, 747, 15, WHITE, width=1042)
        if self.edits.menu:
            c.targets.clear()
            self.edits.draw_menu(c)
        if self.dialogs.open and not self.dialogs.panel:
            shade = pg.Surface(SIZE, pg.SRCALPHA)
            shade.fill((4, 12, 21, 155))
            c.screen.blit(shade, (0, 0))
        if self.dialogs.panel:
            panel = self.dialogs.panel
            self.board_input_covers = panel.board_covers
            panel.draw(c)
        else:
            self.manager.draw_ui(c.screen)
            if self.dialogs.open:
                browser = self.dialogs.window
                self.board_input_covers = (browser.rect.copy(),)
                c.targets.clear()
                browser.draw_keys(c)
        if not self.dialogs.open and not self.edits.menu and self.view not in ("characters", "watch"):
            preferences.draw(self)
        c.draw_feedback()

    def toggle_settings(self):
        """Switch the preferences panel and discard stale click targets."""
        # A native search field resets its caret and selection on blur.
        # Pause that frame as we do for a circuit, leaving the field intact.
        freeze = not self.settings_open and (
            self.view == "editor" and self.search.is_focused or self.workspace and self.workspace.can_pause(self)
        )
        self.settings_open = not self.settings_open
        self.settings_scene = self.canvas.screen.copy() if freeze else None
        if self.settings_open:
            self.settings_pointer = None
        self.canvas.pointer_override = None
        self.setting_index = 0
        self.graph_pointer = None
        self.interrupt_gesture()
        self.canvas.targets.clear()

    def menu_event(self, event):
        """Keep all editing commands in the menu until a choice or dismissal."""
        self.edits.actions.event(self.edits, event)

    def active_dialog(self):
        """Identify controls that disappear on a press and expose the board beneath."""
        if self.quit_open:
            return "quit"
        if self.settings_open:
            return "settings"
        if self.workspace and getattr(self.workspace.active, "bend_tool", None):
            return "wire reshape"
        if self.dialogs.panel:
            return self.dialogs.panel.picker or self.dialogs.panel
        if self.view in ("home", "characters", "watch"):
            # The fifth guide's switch sits right under the Characters card.
            return self.view
        if self.view == "editor" and self.edits.menu:
            return "part actions"
        if self.view == "editor" and self.planner and self.edits.join_mode:
            return "branch preview"
        if self.view == "editor" and self.planner and self.edits.swap:
            return "swap preview" if self.edits.swap.name else "swap library"
        if self.view == "editor" and self.planner and self.planner.drawer:
            return self.planner.drawer
        if self.view == "editor" and self.pin_ref:
            return "pinout"
        if self.view == "editor" and not self.bench.panels and not self.lesson:
            return "empty board"
        if self.view == "editor" and self.bench.armed and not self.lesson:
            return "placement"
        if self.view in ("feeds", "batteries"):
            return self.view
        if self.view != "island":
            return
        if self.workspace and self.workspace.drawer == "colors":
            return "colors"
        game = self.campaign
        if game.travel:
            return "voyage"
        if game.hint_visit or (game.mode == "bay" and game.bay.pending_dialogue):
            return "hint"
        if game.entry:
            return "preview"
        if game.star_book:
            return "star book"
        if game.mode == "selector":
            # A double click on Check must not also trigger Finish at the same spot.
            return "selector", game.ready
        if game.mode == "dock_inspection":
            return "dock inspection", game.inspection.stage
        if game.mode == "dock_transfer":
            return "dock transfer", game.dock_transfer.lit
        if game.mode == "selector_diagnosis":
            return "selector diagnosis", game.selector_diagnosis.phase
        if game.mode == "rescue_clock":
            return "rescue clock", game.rescue_clock.phase
        if game.mode == "reef_check":
            return "reef check", game.reef_check.state
        if game.mode == "ferry_goal":
            return "ferry goal"
        if game.mode == "parcel_sorter":
            return "parcel sorter"
        if game.mode == "scale_bench":
            bench = game.scale_bench
            return "scale bench", bench.job, bench.phase
        if game.mode == "fpga":
            # A station sign may cover the next screen's Tick button.
            page = game.deck.workshop_page
            if page == "yard":
                # Changing stops gives Visit a new destination in the same place.
                return "FPGA practice", page, game.deck.workshop.focus
            return "FPGA practice", page
        if game is self.ferry_activity and game.mode == "win":
            return "ferry victory"
        if game.mode == "win" or (game.mode == "bay" and game.bay.screen == "win"):
            return "victory"
        if game.mode == "confirm" and game.drawbridge_checked:
            return "drawbridge confirmation"
        if game.mode == "story":
            # A second tap on the final speech bubble can otherwise toggle
            # the input or clock that has just appeared underneath it.
            return "story"
        if game.mode == "lesson":
            # Zoom changes the hit areas. Moving to another step does not.
            return "lesson", game.example, game.example.controls
        if game.mode == "part_picker":
            return "part picker", game.part_picker.page
        if game.mode == "gate_lab":
            # Back uncovers the sheet's own Back button under the same pointer.
            return "gate lab"
        if game.mode == "bay" and game.bay.screen == "guide":
            return "field guide"
        if game.mode == "bay" and game.bay.screen == "question":
            return "lab notes"
        if game.mode == "bay" and game.bay.screen == "sensor_check":
            return "sensor check", game.bay.sensor.phase
        if game.mode == "bay" and game.bay.screen == "filter_tune":
            return "filter test", game.bay.tuning.phase
        if game.mode == "bay" and game.bay.screen == "power_audit":
            return "power audit", game.bay.audit.phase
        if game.mode == "bay" and game.bay.screen == "recorder_feed":
            return "recorder feed", game.bay.recorder.phase
        if game.mode == "bay" and game.bay.screen == "cargo_camera":
            return "cargo camera", game.bay.camera.phase
        if game.mode == "bay" and game.bay.screen == "sensor_cartridge":
            return "sensor cartridge", game.bay.cartridge.phase
        if game.mode == "bay" and game.bay.screen == "display_voltage":
            return "display voltage", game.bay.display_job.phase
        if game.mode == "bay" and game.bay.screen == "dock_polarity":
            return "dock polarity", game.bay.dock_job.phase
        if game.mode == "bay" and game.bay.screen == "pedal_resistors":
            return "pedal resistors", game.bay.pedal_job.phase
        if game.mode == "bay" and game.bay.screen == "receiver_calibration":
            return "receiver calibration", game.bay.receiver.phase
        if game.mode == "bay" and (not self.workspace or self.workspace.panels) and game.bay.note_row:
            # A newly seated probe can expose Clear where a pad key just was.
            return "bench keys", game.bay.note_row
        # Map restart is an in-place toggle. Cancel reveals only Start over
        # at this position, never a board socket or the discard action.
        # Picking a truth-table row uncovers the live sockets, including
        # the two meter tips that produced the displayed reading.
        if game.mode == "table":
            return "table"
        if game.mode == "trim":
            # Applying a shorter route can uncover a live socket under the button.
            return "wire review"
        if game.mode == "sandbox" and game.sandbox.mode in ("reset", "examples", "recent", "truth"):
            return game.sandbox.mode
        owner = game.sandbox if game.mode == "sandbox" else game
        if self.workspace and self.workspace.practice_open(owner):
            # Keep a double click on Go to board from starting a jumper at
            # the newly revealed socket. Consecutive lesson pages stay live.
            return "practice"

    def skip_hint_exit(self, event):
        """Keep repeated dismissal with the visit and restore live hit areas for other actions."""
        if self.view != "island" or self.quit_open or self.settings_open:
            return False
        visit = self.campaign.hint_visit
        if visit is None:
            shown = self.drawn_hint
            return shown is not None and shown.consumes_exit_input(event)
        if not visit.interrupts_exit(event):
            return False
        consume = visit.consumes_exit_input(event)
        self.campaign.close_hint()
        drawn_hint = self.drawn_hint
        self.draw()  # Restore the probe or wire cursor and the current window coordinates.
        self.drawn_hint = drawn_hint  # This refresh updates hit areas before the next visible frame.
        if visit.close_click:
            pos, since = visit.close_click
            self.dismiss_press = pos, since, self.active_dialog()
        if consume and event.type == pg.MOUSEBUTTONDOWN:
            if event.button == 1:
                self.dismiss_press = event.pos, self.canvas.animation_time, self.active_dialog()
                self.dismiss_up = True
            elif self.workspace:
                self.workspace.swallow_up = event.button
        return consume

    def board_projection(self):
        """Keep the board view that was actually painted before freezing Settings."""
        if self.view == "editor" and not (self.pin_ref or self.lesson):
            bench = self.bench
            return bench, bench.page, bench.camera.crop.copy(), bench.viewport.copy()
        if self.workspace:
            return self.workspace.board_projection(self)

    def settings_key_targets(self, event):
        """Resolve physical targets for board edits and pointed practice shortcuts."""
        key = event.key
        if self.view != "editor":
            if key in (pg.K_RETURN, pg.K_KP_ENTER) and self.workspace:
                if (socket := self.workspace.aimed_socket(self)) is not None:
                    yield socket
            elif key == pg.K_d and self.view == "island" and self.workspace and self.campaign.mode == "play":
                g = self.campaign
                if g.view.crop.collidepoint(g.pointer):
                    point = self.workspace.project(g.view.screen(g.pointer))
                    if point is not None:
                        yield point
            return
        if self.active_dialog() not in (None, "placement") or self.search.is_focused or self.lesson:
            return
        bench = self.bench
        if key in PLACE_KEYS:
            if bench.armed and (spot := bench.placement.target(bench)):
                placement = bench.placement
                rect = bench.part_rect(placement.art(bench), spot, placement.turns)
                yield bench.camera.screen(rect.center)
            elif key != pg.K_SPACE and bench.cursor.target:
                yield bench.camera.screen(bench.point(bench.end_hole(bench.cursor.target)))
        elif key in (pg.K_DELETE, pg.K_BACKSPACE) or (
            key == pg.K_x and getattr(event, "mod", 0) & (pg.KMOD_CTRL | pg.KMOD_GUI)
        ):
            if bench.selected_wire:
                for point in bench.wire_path(bench.selected_wire):
                    yield bench.camera.screen(point)
            else:
                for ref in bench.refs():
                    yield bench.camera.screen(bench.rect(ref).center)

    def settings_cover_input(self, event):
        """Block clicks and board shortcuts covered by the last Settings frame."""
        if self.settings_open or not self.settings_covers:
            return False
        game = self.campaign
        field_test = game and game.mode == "bay" and game.bay.screen in (
            "sensor_check", "filter_tune", "power_audit", "recorder_feed", "cargo_camera", "sensor_cartridge",
            "display_voltage", "dock_polarity", "pedal_resistors", "receiver_calibration",
        )
        if self.view == "island" and (field_test or game.mode in (
                "fpga", "selector", "selector_diagnosis", "part_picker", "dock_inspection", "dock_transfer",
                "parcel_sorter", "reef_check", "rescue_clock", "scale_bench")):
            # Wait for the visible trainer before accepting its keys or clicks.
            return event.type in (pg.KEYDOWN, pg.MOUSEBUTTONDOWN, pg.MOUSEMOTION)
        if event.type == pg.MOUSEBUTTONDOWN:
            points = (event.pos,)
        elif event.type == pg.MOUSEWHEEL:
            point = self.settings_wheel_point(event)
            points = () if point is None else (point,)
        elif event.type == pg.KEYDOWN:
            points = self.settings_key_targets(event)
        else:
            return False
        covers = self.settings_covers
        current = self.board_projection()
        if self.drawn_board and current and self.drawn_board != current:
            # A queued page or camera change can leave a different board visible behind Settings.
            covers += (self.drawn_board[3], current[3])
        return any(area.collidepoint(point) for point in points for area in covers)

    def settings_wheel_point(self, event):
        """Use the real modal pointer until the live board receives another frame."""
        if (point := getattr(event, "pos", None)) is not None:
            return point
        if self.settings_pointer is not None:
            return self.settings_pointer
        if self.view == "editor":
            point = self.bench.pointer
            return pg.mouse.get_pos() if point == (-100, -100) else point
        if self.workspace:
            return self.workspace.cursor

    def poll_input(self):
        """Handle presses against the board that was visible when they arrived."""
        for event in self.before_tidy_flip:
            self.event(event)
        self.before_tidy_flip.clear()
        for event in pg.event.get():
            self.event(event)
        # Tidy can take a noticeable fraction of a second. Pick up events queued
        # during routing once, while stale board presses are still guarded.
        # Keep the order of keyboard, pan, window and quit events intact.
        if self.workspace and getattr(self.workspace.active, "tidy_pending_paint", False):
            for event in pg.event.get():
                self.event(event)

    def event(self, event):
        """Dispatch window, dialog and application events to the active view."""
        if not self.running:
            return
        if self.drawn_join and self.drawn_join.closed_by_undo:
            if event.type == pg.WINDOWFOCUSLOST:
                self.drawn_join = None
            elif join_undo_key(event):
                # The visible preview already used Undo as Cancel.
                return
        if (event.type == pg.KEYDOWN and getattr(event, "repeat", False)
                and event.key in (pg.K_ESCAPE, pg.K_RETURN, pg.K_KP_ENTER, pg.K_F10)):
            return
        if event.type == pg.MOUSEBUTTONUP and event.button == 1 and self.dismiss_up:
            self.dismiss_up = False
            return
        if self.settings_cover_input(event):
            if event.type == pg.MOUSEBUTTONDOWN:
                if event.button == 1:
                    self.dismiss_up = True
                elif self.workspace:
                    self.workspace.swallow_up = event.button
            return
        if event.type == pg.MOUSEMOTION and not self.settings_open and self.settings_covers:
            self.settings_pointer = event.pos
        if self.skip_hint_exit(event):
            return
        left_press = event.type == pg.MOUSEBUTTONDOWN and event.button == 1
        if left_press:
            self.dismiss_up = False
            dialog = self.active_dialog()
            fpga_page = isinstance(dialog, tuple) and dialog[0] == "FPGA practice"
            if fpga_page:
                deck = self.campaign.deck
                shown = deck.workshop.shown if dialog[1] is not None else deck.drawn_stage == deck.stage
                # Ignore presses on the old page without discarding its repeat guard.
                if not shown:
                    self.dismiss_up = True
                    return
            from_map = dialog is None and self.view == "island" and self.campaign.mode == "map"
            if self.dismiss_press:
                pos, since, exposed, *applied_circuit = self.dismiss_press
                # A real edit or Undo/Redo after Apply makes this a new click.
                same_circuit = not applied_circuit or self.campaign.circuit is applied_circuit[0]
                clicks = getattr(event, "clicks", None)
                repeated = clicks is not None and clicks > 1
                drawbridge_repeat = (
                    repeated and self.view == "island" and self.campaign.drawbridge_checked
                    and (exposed in ("drawbridge confirmation", "victory") or bool(applied_circuit))
                )
                # A rapid repeat can drift a few physical pixels at small window sizes.
                wide_repeat = drawbridge_repeat or (fpga_page and (clicks is None or repeated))
                radius = 12 if wide_repeat else 5
                if (dialog == exposed and same_circuit and self.canvas.animation_time - since < .25
                        and pg.Vector2(pos).distance_squared_to(event.pos) <= radius ** 2):
                    # More than one press can queue before the first exposed frame.
                    self.dismiss_up = True
                    return
                self.dismiss_press = None
        # A duplicate press consumed by the previous panel leaves the wipe running.
        if self.transition:
            self.transition.handle_input(event)
        if event.type == pg.MOUSEWHEEL and not self.settings_open and self.settings_covers:
            if (point := self.settings_wheel_point(event)) is not None:
                self.dispatch(pg.event.Event(pg.MOUSEMOTION, pos=point, rel=(0, 0), buttons=(0, 0, 0)))
        self.dispatch(event)
        if left_press:
            exposed = self.active_dialog()
            map_to_home = from_map and exposed == "home"
            drawbridge_finish = (self.view == "island" and exposed in ("drawbridge confirmation", "victory")
                                 and self.campaign.drawn_mode == "play" and self.campaign.drawbridge_checked)
            if dialog != exposed and (dialog or exposed == "preview" or map_to_home or drawbridge_finish):
                # Keep a double click on Cancel or Got it from wiring the
                # newly exposed socket. A new lesson can reuse this position.
                # A marker or book row can also sit under the next Play button.
                # The map's Home button overlaps Settings on the launcher.
                self.dismiss_press = event.pos, self.canvas.animation_time, exposed
                if dialog in ("wire review", "drawbridge confirmation") and self.campaign.mode == "play":
                    self.dismiss_press += (self.campaign.circuit,)
                self.dismiss_up = True
            elif exposed == "hint":
                visit = self.campaign.hint_visit
                if visit and visit.close_click:
                    self.dismiss_up = True

    def dispatch(self, event):
        """Route one event after handling repeated clicks and keys at the window."""
        if self.quit_open:
            self.quit_prompt.event(self, event)
            return
        if self.settings_open and event.type != pg.QUIT:
            preferences.event(self, event, preferences.MAP_GEAR if self.view == "island" else preferences.GEAR)
            return
        if self.dialogs.panel:
            if event.type == pg.QUIT:
                self.request_quit()
            else:
                self.dialogs.event(event)
            return
        if self.ferry_return_pending and event.type in (pg.KEYDOWN, pg.MOUSEBUTTONDOWN, pg.MOUSEWHEEL):
            return
        if (event.type == pg.KEYDOWN and event.key == pg.K_F10
                and not getattr(event, "mod", 0) & preferences.MODIFIERS
                and (self.view != "island" or self.campaign.map_view.grab is None)
                and (any(action == self.toggle_settings for _, action in self.canvas.targets)
                     or self.workspace and self.workspace.can_pause(self))):
            self.toggle_settings()
            return
        if (self.view == "island" and self.campaign.mode == "bay"
                and self.campaign.bay.blocks_unseen_bench(event)):
            # A Scope shortcut must wait before it can also change the board layout.
            return
        if self.workspace:
            event = self.workspace.event(self, event)
            if event is None:
                return
        if self.view == "island" and event.type != pg.QUIT:
            self.campaign.event(event)
            return
        if (self.view == "editor" and self.search.is_focused and event.type == pg.MOUSEBUTTONDOWN
                and event.button == 1 and any(action == self.toggle_settings and rect.collidepoint(event.pos)
                                              for rect, action in self.canvas.targets)):
            # Handle the gear before the native field can lose focus.
            self.canvas.hit(event.pos)
            return
        modal = self.dialogs.open
        self.manager.process_events(event)
        if event.type in (pg.WINDOWLEAVE, pg.WINDOWFOCUSLOST):
            self.graph_pointer = None
        if event.type == gui.UI_BUTTON_PRESSED:
            self.canvas.press(event.ui_element.get_abs_rect().center)
            if modal and not self.dialogs.open:
                # A native picker button closes on release, several events
                # after the physical press that may have started a double click.
                self.dismiss_press = self.dialogs.window.pointer, self.canvas.animation_time, self.active_dialog()
        self.dialogs.event(event)
        if event.type == pg.QUIT:
            self.request_quit()
            return
        if modal or self.dialogs.open:
            return
        if self.edits.menu:
            self.menu_event(event)
            return
        if self.view == "feeds":
            self.power_panel.event(self, event)
            return
        if self.view in ("graph", "batteries"):
            if event.type == pg.MOUSEMOTION:
                self.graph_pointer = event.pos
                if self.view == "graph" and PLOT_RECT.collidepoint(event.pos):
                    self.read_hour = None
            if event.type == pg.KEYDOWN:
                runtime_key(self, event)
                return
        if self.lesson is not None:
            self.lesson.event(event)
            return
        if self.view == "home":
            if event.type == pg.KEYDOWN:
                launcher.home_key(self, event)
                return
            if event.type == pg.MOUSEMOTION or (event.type == pg.MOUSEBUTTONDOWN and event.button == 1):
                for i, card in enumerate(launcher.HOME_CARDS):
                    if card.collidepoint(event.pos):
                        self.home_index = i
                        break
        if self.view == "watch" and event.type == pg.KEYDOWN:
            self.watch.key(event)
            return
        if self.view == "characters" and event.type == pg.KEYDOWN:
            if launcher.guide_key(self, event):
                return
        if self.view == "editor" and self.pin_ref:
            self.pin_map.event(self, event)
            if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
                self.canvas.hit(event.pos)
            return
        editing = self.view == "editor"
        key = event.key if event.type == pg.KEYDOWN else None
        board_key = key in (pg.K_ESCAPE, pg.K_RETURN, pg.K_KP_ENTER)
        history_key = key in (pg.K_z, pg.K_y) and getattr(event, "mod", 0) & (pg.KMOD_CTRL | pg.KMOD_GUI)
        if editing and self.board_reference_drawn and (
            event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP, pg.MOUSEWHEEL)
            or board_key
            or (self.board_reference_drawn == "graph"
                and (event.type == pg.DROPFILE or (key is not None and not history_key)))
        ):
            # The last reference still covers the board and its editing controls.
            return
        if editing and self.board_input_covers and (
            board_key or event.type == pg.MOUSEBUTTONDOWN
            and any(area.collidepoint(event.pos) for area in self.board_input_covers)
        ):
            # The last frame still shows the confirmation or the board before it was refitted.
            return
        if editing and self.editor_event(event):
            return
        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            self.canvas.hit(event.pos)
        if event.type == pg.DROPFILE and editing:
            self.import_file(Path(event.file))
        if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE and self.view not in ("editor", "home"):
            (self.home_screen if self.view == "characters" else self.back)()

    def editor_event(self, event):
        """Handle board gestures, camera movement and editing shortcuts."""
        bench = self.bench
        if self.planner and self.planner.event(self, event):
            return True
        if (event.type == pg.KEYDOWN and event.key in (pg.K_s, pg.K_o)
                and getattr(event, "mod", 0) & (pg.KMOD_CTRL | pg.KMOD_GUI)
                and not event.mod & (pg.KMOD_ALT | pg.KMOD_SHIFT)):
            if not getattr(event, "repeat", False) and not (bench.drag or bench.box_start or bench.camera.pan_button):
                command = self.save if event.key == pg.K_s else self.browse_import
                for rect, action in self.canvas.targets:
                    if action == command:
                        self.canvas.press(rect.center)
                        break
                command()
            return True
        if not self.planner and event.type == gui.UI_TEXT_ENTRY_CHANGED and event.ui_element == self.search:
            self.library_page = 0
        if event.type == pg.KEYDOWN and self.search.is_focused:
            if event.key in (pg.K_ESCAPE, pg.K_RETURN, pg.K_KP_ENTER):
                if self.planner:
                    self.planner.library.finish_search(self, clear=event.key == pg.K_ESCAPE)
                else:
                    if event.key == pg.K_ESCAPE:
                        self.clear_search()
                    self.manager.set_focus_set(None)
            return True
        if (event.type == pg.KEYDOWN and event.key in (pg.K_c, pg.K_x, pg.K_v)
                and getattr(event, "mod", 0) & (pg.KMOD_CTRL | pg.KMOD_GUI)):
            if getattr(event, "repeat", False) or event.mod & (pg.KMOD_ALT | pg.KMOD_SHIFT):
                return True
            if self.edits.clipboard_busy:
                self.notice = "Finish this edit or press Esc before using the clipboard."
                return True
            if event.key == pg.K_v:
                for rect, action in self.canvas.targets:
                    if action == self.edits.paste:
                        self.canvas.press(rect.center)
                        break
                self.edits.paste()
            else:
                self.edits.copy(cut=event.key == pg.K_x)
            return True
        if sandbox_link.shortcut(event):
            if not (bench.pending or bench.drag or bench.armed or bench.box_start or bench.camera.pan_button):
                self.open_logic_board()
            return True
        if event.type == pg.MOUSEWHEEL:
            anchor = bench.pointer if bench.pointer != (-100, -100) else pg.mouse.get_pos()
            if (not self.planner or self.planner.panels) and ui.CATALOG_RECT.collidepoint(anchor):
                last = (len(ui.filtered_parts(self)) - 1) // ui.PAGE_SIZE
                self.catalog_page(max(0, min(last, self.library_page - event.y)))
                return True
            if bench.viewport.collidepoint(anchor):
                steps = getattr(event, "precise_y", event.y)
                bench.zoom(1.25 ** max(-4, min(4, steps)), anchor)
                return True
        camera = bench.camera
        if event.type == pg.WINDOWFOCUSLOST:
            camera.pan_start = camera.pan_button = None
        if event.type == pg.MOUSEBUTTONUP and event.button == camera.pan_button:
            camera.pan_start = camera.pan_button = None
            return True
        if event.type == pg.MOUSEMOTION:
            if camera.pan_start is not None:
                prev = camera.world(camera.pan_start)
                now = camera.world(event.pos)
                camera.move(prev[0] - now[0], prev[1] - now[1], bench.area)
                camera.pan_start = event.pos
            bench.move_pointer(event.pos)
        if event.type == pg.MOUSEBUTTONDOWN:
            return bench.down(event.pos, event.button)
        if event.type == pg.MOUSEBUTTONUP and event.button == 1:
            from_library = bench.drag and bench.drag[1] is None
            bench.up(event.pos)
            if self.planner and from_library and bench.armed:
                self.planner.dock(self, False)
        if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE:
            bench.cancel()
            self.edits.swap, self.edits.box_mode, self.edits.join_mode = None, False, None
        if event.type == pg.KEYDOWN and event.key in (pg.K_DELETE, pg.K_BACKSPACE):
            for rect, action in self.canvas.targets:
                if action == self.edits.delete:
                    self.canvas.press(rect.center)
                    break
            self.edits.delete()
        if event.type == pg.KEYDOWN and getattr(event, "mod", 0) & (pg.KMOD_CTRL | pg.KMOD_GUI):
            if event.key in (pg.K_z, pg.K_y):
                redo = event.key == pg.K_y or bool(event.mod & pg.KMOD_SHIFT)
                if self.planner and bench.armed and not redo:
                    from battery_quest.workbench.planner_window import PLACE_CANCEL
                    button = pg.Rect(73, 652, 82, 38) if self.planner.panels else PLACE_CANCEL
                elif self.planner and not self.planner.panels:
                    from battery_quest.workbench.planner_window import HISTORY
                    button = HISTORY[redo]
                else:
                    button = ui.edit_rect(3 + redo)
                self.canvas.press(button.center)
                if redo:
                    self.edits.history(True)
                else:
                    self.edits.undo_or_cancel()
                return True
            if event.key == pg.K_f:
                self.manager.set_focus_set(self.search)
            return True
        return False


def open_display():
    """Create a scalable game window that fits the current desktop."""
    # pygame-ce uses this SDL hint to allow fractional scaling of a logical canvas.
    os.environ.setdefault("SDL_HINT_RENDER_SCALE_QUALITY", "1")
    # SDL's texture filter preserves thin strokes when the window is resized.
    os.environ.setdefault("SDL_RENDER_SCALE_QUALITY", "linear")
    screen = pg.display.set_mode(SIZE, pg.SCALED | pg.RESIZABLE)
    window = pg.Window.from_display_module()
    window.minimum_size = (640, 392)
    width, height = pg.display.get_desktop_sizes()[0]
    if window.size[0] > width or window.size[1] > height - 48:
        window.size = pg.Rect((0, 0), SIZE).fit((0, 0, width, height - 48)).size
    return screen


def play(catalog, output_dir):
    """Run the application event and rendering loop and release Pygame on exit."""
    pg.init()
    try:
        pg.display.set_caption(WINDOW_TITLE)
        screen = open_display()
        app = Workbench(screen, catalog, output_dir)
        app.attach_window()
        app.launch()
        clock = pg.time.Clock()
        while app.running:
            seconds = clock.tick(30) / 1000
            app.poll_input()
            app.advance(seconds)
            app.manager.update(seconds)
            app.present(seconds)
            pg.display.flip()
    finally:
        pg.quit()
