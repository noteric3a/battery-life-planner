"""The Pygame workbench shares one board and one calculation with the headless demo."""

import os
import textwrap
import webbrowser
from copy import deepcopy
from dataclasses import replace
from functools import partial
from html import escape
from math import isfinite
from pathlib import Path

import pygame as pg
import pygame_gui as gui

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
    info_button,
    pager,
    palette,
)
from battery_quest.common.wiring import (
    LOGIC,
    LOWER_MINUS,
    TOP_MINUS,
    TOP_PLUS,
    Wiring,
    art_of,
    hole,
    normalized_wire,
    pin_end,
)
from battery_quest.island.campaign import Campaign
from battery_quest.paths import DATA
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
from battery_quest.workbench.artwork import board_art, pin_positions
from battery_quest.workbench.battery_view import draw_batteries, recommendation_text
from battery_quest.workbench.bench_view import SHELL, BenchView
from battery_quest.workbench.dialogs import Dialogs
from battery_quest.workbench.editing import Edits
from battery_quest.workbench.power_guide import PowerGuide
from battery_quest.workbench.scene_transition import SceneTransition
from battery_quest.workbench.tutorial import Guide, xor_leads
from calculations import watts_to_milliwatts

PINOUTS = BOARDS.keys() | LOGIC.keys()

TEST_SECONDS = 12
PLOT_RECT = pg.Rect(31, 223, 626, 409)
PLAYER_FILES = (
    "signal-island.json", "signal-drafts.json", "signal-arrivals.json",
    "meter-bay.json", "meter-drafts.json", "sandbox.json", "sandbox-recent.json",
    "breadboard.json", "settings.json",
)


class Workbench:
    """Coordinate planner input, dialogs, simulation results and the game."""

    def __init__(self, screen, catalog, output_dir):
        """Prepare the workbench, dialog manager, project storage and view state."""
        self.canvas = Console(screen)
        self.settings_path = output_dir / "settings.json"
        self.settings = preferences.read_settings(self.settings_path)
        self.settings_open = False
        self.settings_error = ""
        self.canvas.reduced_motion = self.settings["reduced_motion"]
        self.manager = gui.UIManager(SIZE, DATA / "theme.json")
        self.dialogs = Dialogs(self.manager)
        self.catalog, self.output_dir = catalog, output_dir
        self.keywords = {name: ui.part_keywords(name, part) for name, part in catalog.items()}
        self.search = gui.elements.UITextEntryLine(
            pg.Rect(33, 208, 161, 32), self.manager, visible=0, placeholder_text="Search parts"
        )
        self.view = "home"
        self.edits = Edits(self)
        self.error = ""
        self.error_time = 0
        self.lesson = None
        self.category = "All"
        self.lower_rails = False
        self.breakdown_page = 0
        self.pack_key = "Adafruit #328"
        self.preview_results = None
        self.preview_error = ""
        self.save_path = output_dir / "breadboard.json"
        self.running = True
        self.quit_open = False
        self.quit_error = ""
        self.board = Board()
        self.board.wiring = Wiring()
        pack = BATTERIES["Adafruit #328"]
        self.supply = Supply(pack["capacity_mah"], pack["battery_v"], product="Adafruit #328")
        self.target = 96
        self.bench = BenchView(self)
        self.pin_ref = None
        self.library_page = 0
        self.chart = None
        self.graph_pointer = None
        self.notice = ""
        self.clean_design = None
        self.campaign = None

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
            )
        return self.campaign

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

    def open_sandbox(self):
        """Open the full-catalog board with its battery setup and runtime test."""
        self.canvas.targets.clear()
        self.create_board()
        if self.save_path.exists():
            self.restore()
        pg.display.set_caption("Signal Island | Sandbox")

    def open_logic_board(self):
        """Visit the autosaved logic board while keeping the current battery circuit."""
        self.bench.cancel()
        self.island().open_logic_board(self.return_to_sandbox)
        self.view = "island"

    def return_to_sandbox(self):
        """Resume the same Sandbox editing session."""
        self.view = "editor"

    def enter(self, board, message):
        """Load a design as a fresh editing session with a clean undo history."""
        self.set_board(board, message)
        self.edits = Edits(self)
        self.view = "editor"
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
        self.enter({}, "Drag a part onto the breadboard. The two supply leads power the top rails.")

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
        pg.display.set_caption("Battery Quest | Circuit Lab")
        self.canvas.targets.clear()
        self.view = "home"
        self.error = self.notice = ""
        self.edits.menu = None

    def go_home(self):
        """Ask before leaving a project that differs from its saved state."""
        if self.design() == self.clean_design:
            self.home_screen()
            return
        self.dialogs.confirm(
            "Leave Sandbox",
            "Return home and discard unsaved edits? Choose Cancel to stay and save this board.",
            self.home_screen,
            "Discard edits",
        )

    def pending_quit_saves(self):
        """Find edits and failed autosaves that need attention before closing."""
        in_sandbox = self.view in ("editor", "graph", "batteries", "feeds") or (
            self.view == "island" and self.campaign.sandbox_return is not None
        )
        saves = []
        if in_sandbox and self.design() != self.clean_design:
            saves.append(("battery board", self.save))
        if self.campaign:
            logic = self.campaign.sandbox
            if logic and logic.unsaved_edits:
                saves.append(("Logic board", partial(logic.autosave, force=True)))
            saves.extend(self.campaign.pending_progress_saves())
        return saves

    def request_quit(self):
        """Protect unsaved work when the window is closed."""
        if self.quit_open:
            return
        if self.pending_quit_saves():
            self.quit_open = True
            self.canvas.targets.clear()
        else:
            self.quit()

    def cancel_quit(self):
        """Return to the current view without changing its board or tools."""
        self.quit_open = False
        self.quit_error = ""
        self.canvas.targets.clear()

    def save_and_quit(self):
        """Close once every pending save reaches disk."""
        failed = [name for name, save in self.pending_quit_saves() if not save()]
        if failed:
            self.quit_error = f"Could not save {', '.join(failed)}. Your work is still here."
        else:
            self.quit()

    def quit(self):
        """End the application loop."""
        self.quit_open = False
        self.running = False

    def restore(self):
        """Load a saved board and restore its battery and target."""
        try:
            board, supply, target = read_board(self.save_path)
            self.enter(board, "Saved breadboard loaded. Click two pins or holes to add a jumper.")
            self.supply, self.target = supply, target
            self.bench.refresh()
            self.clean_design = deepcopy(self.design())
        except FileNotFoundError:
            self.notice = "No saved Sandbox board yet."
        except (ValueError, OSError) as error:
            self.notice = f"Could not open saved board: {error}"

    def save(self):
        """Write the design, record the clean state and report success."""
        try:
            save_board(self.save_path, self.board, self.supply, self.target)
            self.clean_design = deepcopy(self.design())
            self.notice = f"Saved {self.save_path.parent.name}/breadboard.json."
        except (ValueError, OSError) as error:
            self.notice = f"Could not save board: {error}"
            return False
        return True

    def place_part(self, name):
        """Create a socket using the catalog profile when available."""
        return place(self.board, name, self.catalog.get(name))

    def custom(self):
        """Place a custom load and open its editor."""
        self.edits.checkpoint()
        ref = self.place_part("Custom load")
        layout = self.board.wiring
        pos = layout.free_position(self.board, "", self.bench.page)
        layout.positions[ref] = pos
        self.bench.page_to(pos[0])
        self.bench.select([ref])
        self.bench.refresh()
        self.dialogs.edit(self, ref)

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
        self.edits.checkpoint()
        socket = self.board[ref]
        art = profile.art or socket.art_hint
        if art_of(socket) != art:
            self.change_footprint(ref, art)
        socket.label, socket.profile = name, profile
        self.bench.refresh()

    def change_footprint(self, ref, art):
        """Adapt the mounting position and connections for replacement artwork."""
        layout = self.board.wiring
        spot = layout.positions[ref]
        layout.disconnect("pin", ref)
        layout.turns.pop(ref, None)
        if not layout.fits(self.board, art, spot, ref):
            spot = layout.free_position(self.board, art, spot[0], ref)
        layout.positions[ref] = spot
        self.bench.cancel()
        self.bench.page_to(spot[0])
        self.bench.select([ref])
        self.notice = "Footprint changed. Review the connections on the replacement part."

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
        self.edits.checkpoint()
        self.edits.replacing = self.edits.menu = self.edits.join_mode = None
        self.set_board(board, message)

    def import_file(self, path):
        """Parse a KiCad design and confirm replacing the current project."""
        try:
            board = import_board(path, self.catalog)
        except (ValueError, OSError) as error:
            self.notice = f"Import failed: {error}"
            return
        unknown = sum(s.profile is None for s in board.values())
        preview = (
            f"Replace this board with {len(board)} parts from {escape(path.name)}? "
            "Parts start with power jumpers. Use your schematic to wire signals."
        )
        notice = f"Imported {len(board)} parts with starter power jumpers."
        if unknown:
            parts = "part needs" if unknown == 1 else "parts need"
            preview += f" {unknown} {parts} current values."
            notice += " Use Set current to fill in missing values."
        self.dialogs.confirm(
            "Import KiCad parts",
            preview,
            lambda: self.replace_design(board, notice),
            "Import parts",
        )

    def review_current(self):
        """Open the next unresolved load's editor without changing the circuit."""
        ref = next((ref for ref, socket in self.board.items() if socket.profile is None), None)
        if ref is None:
            return
        self.bench.cancel()
        if (position := self.board.wiring.positions.get(ref)) is not None:
            self.bench.page_to(position[0])
        self.bench.select([ref])
        self.dialogs.edit(self, ref)

    def clear(self):
        """Ask before removing all loads from the workbench."""
        self.dialogs.confirm(
            "Clear breadboard",
            "Remove all loads from this breadboard?",
            lambda: self.replace_design({}, "Drag a catalog part onto an open group of holes."),
            "Clear board",
        )

    def start_test(self, *, keep_progress=False):
        """Validate the wiring and prepare runtime playback for the chosen pack."""
        self.bench.cancel()
        try:
            results = simulate(self.board, self.supply, self.target, strict=True)
            self.chart = EnergyChart(results, size=PLOT_RECT.size)
        except ValueError as error:
            self.chart = None
            self.error, self.error_time = str(error), 0
            return
        self.view = "graph"
        self.graph_pointer = None
        self.error = ""
        if not keep_progress:
            self.speed = 2 if self.settings["double_speed"] else 1
            self.breakdown_page = 0
            self.elapsed = 0.0
            self.paused = False
        self.recommendation = recommendation_text(results)
        self.refresh_plot()
        self.notice = f"Simulating {len(results[0].components)} loads. Hover over the graph to see Wh and % left at any time."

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
        if self.settings_open:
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
        self.notice = (
            "Hover over the graph to see Wh and % left at any time. Open Battery fit to compare all packs."
        )
        if self.lesson:
            self.lesson.results_ready()

    def back(self):
        """Return to circuit editing and dismiss the current detail view."""
        self.view = "editor"
        self.chart = None
        self.pin_ref = None
        self.notice = (
            "Drag a part to move it. Click two contacts to wire them. Right-click for edit commands."
        )

    def pause(self):
        """Toggle runtime playback without changing the simulated time."""
        self.paused = not self.paused

    def export(self):
        """Write the current results and display the destination or error."""
        try:
            folder = export_results(self.chart.results, self.output_dir)
        except (ValueError, OSError) as error:
            self.notice = f"Export failed: {error}"
            return
        self.notice = f"Saved {folder.parent.name}/{folder.name}/  •  results.json and comparison.png"

    def filter_parts(self, name):
        """Switch library categories and restart at the first page."""
        self.category, self.library_page = name, 0

    def clear_search(self):
        """Clear the text filter and reset library pagination."""
        self.search.set_text("")
        self.library_page = 0

    def reset_library(self):
        """Show the full component library from the first page."""
        self.clear_search()
        self.filter_parts("All")

    def pick_part(self, name):
        """Route a catalog choice to replacement or drag placement."""
        if self.edits.replacing:
            self.edits.replace(name)
            return
        self.bench.begin_catalog(name)

    def show_batteries(self):
        """Open pack selection with current results or a fresh circuit preview."""
        self.view = "batteries"
        self.preview_error = ""
        if self.chart:
            self.pack_key = pack_name(self.chart.results[-1].supply)
            return
        self.pack_key = pack_name(self.supply)
        self.preview_results = None
        try:
            self.preview_results = simulate(self.board, self.supply, self.target, strict=True)
        except ValueError as problem:
            self.preview_error = str(problem)

    def preview_pack(self, name):
        """Highlight a candidate and tell the guide about the selection."""
        self.pack_key = name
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
        self.view = "graph" if self.chart else "editor"

    def open_power(self):
        """Open the supply view with the upper rail pair selected."""
        self.view = "feeds"
        self.notice = ""
        self.lower_rails = False

    def rail_output(self):
        """Find the selected rails' feed or propose one for unused rails."""
        page, lower = self.bench.page, self.lower_rails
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
        self.bench.refresh()
        self.notice = f"Reconnected both leads for {feed.name}."

    def save_feed(self, key, feed):
        """Validate a proposed rail configuration before updating the project."""
        # Validate on a copy before adding a history entry.
        layout = deepcopy(self.board.wiring)
        layout.set_feed(key, feed)
        self.edits.checkpoint()
        self.board.wiring = layout
        self.bench.refresh()
        self.bench.page_to(feed.page)
        self.lower_rails = feed.lower
        self.notice = f"{feed.name} supplies Board {feed.page + 1}."

    def remove_feed(self, key):
        """Remove the supply and its leads, then refresh the circuit."""
        self.edits.checkpoint()
        self.board.wiring.remove_feed(key)
        self.bench.cancel()
        self.bench.refresh()

    def show_rails(self, page):
        """Focus the workbench on the selected supply's breadboard."""
        self.back()
        self.bench.page_to(page)

    def inspect(self, ref):
        """Show the selected part's pin map or open its load editor."""
        self.bench.drag = self.bench.armed = None
        profile = self.board[ref].profile
        if profile and profile.art in PINOUTS:
            self.pin_ref = ref
            self.notice = f"{ref}  /  Click a header label to start a jumper."
            return
        self.dialogs.edit(self, ref)

    def pinout(self):
        """Draw the header map and make each pin a jumper starting point."""
        c = self.canvas
        socket = self.board[self.pin_ref]
        key = socket.profile.art
        if key in LOGIC:
            ui.logic_pinout(self)
            return
        board = BOARDS[key]
        c.text(board["model"], 24, 128, 18, WHITE, True)
        c.button((818, 115, 158, 36), "<  Sandbox", self.back)
        c.box((24, 166, 620, 458), PANEL, LINE)
        c.text("TOP VIEW", 40, 182, 10, MINT, True)
        pic = board_art(key, self.bench.nets.power_led_on(self.pin_ref))
        rect = pic.get_rect(midtop=(334, 216))
        c.screen.blit(pic, rect)
        for row, y in enumerate(pin_positions(key)):
            cy = rect.top + y
            pg.draw.line(c.screen, LINE, (rect.left - 17, cy), (rect.left + 3, cy))
            pg.draw.line(c.screen, LINE, (rect.right - 3, cy), (rect.right + 17, cy))
            c.text(board["left"][row], rect.left - 168, cy - 8, 13, WHITE)
            c.text(board["right"][row], rect.right + 22, cy - 8, 13, WHITE)
            for side, x in (("left", rect.left - 170), ("right", rect.right - 14)):
                end = pin_end(self.pin_ref, f"{side}{row}")
                c.targets.append((pg.Rect(x, cy - 8, 184, 16), lambda e=end: self.wire_from_pinout(e)))
        c.box((660, 166, 316, 458), PANEL, LINE)
        c.text(board["revision"], 676, 183, 15, WHITE, width=287)
        c.text("Onboard LEDs", 676, 227, 12, MINT, True)
        for i, (name, function, _, _) in enumerate(board["leds"]):
            c.text(name, 677, 257 + i * 24, 13, GOLD)
            c.text(function, 724, 257 + i * 24, 13, WHITE)
        for i, note in enumerate(board["notes"]):
            c.text(note, 677, 371 + i * 21, 13, MUTED, width=285)
        for i, line in enumerate(textwrap.wrap(socket.profile.basis, 35)):
            c.text(line, 677, 470 + i * 18, 13, WHITE)
        c.button((676, 569, 131, 35), "Edit load", lambda: self.dialogs.edit(self, self.pin_ref))
        c.button((820, 569, 138, 35), "Official pinout", lambda: webbrowser.open(board["pinout"]))

    def wire_from_pinout(self, end):
        """Start a jumper on the physical pin selected in the map."""
        self.back()
        self.bench.choose_pin(end)

    def selection_bar(self):
        """Show details and editing commands for the current selection."""
        c, bench = self.canvas, self.bench
        c.box((24, 546, 952, 36), PANEL, LINE)
        ui.board_selector(self, 29, 550)
        missing = sum(socket.profile is None for socket in self.board.values())
        if missing:
            c.button((554, 550, 187, 25), f"Set current  ·  {missing} left", self.review_current, MINT, INK)
        if bench.selected_wire:
            a, b = bench.selected_wire
            c.text(f"{bench.name(a)}  →  {bench.name(b)}", 182, 555, 13, GOLD, width=362 if missing else 590)
            c.button((832, 550, 132, 25), "Remove jumper", lambda: bench.remove_wire(bench.selected_wire))
            return
        if len(bench.refs()) > 1:
            c.text(f"{len(bench.refs())} components selected", 182, 555, 14, MINT)
            return
        if bench.selected not in self.board:
            c.text("Select a component body to edit its load.", 182, 555, 14, MUTED)
            return
        ref = bench.selected
        c.text(bench.describe(ref), 182, 555, 14, MINT, width=362 if missing else 555)
        c.button((857, 550, 107, 25), "Edit load", lambda: self.dialogs.edit(self, ref))
        if art_of(self.board[ref]) in PINOUTS:
            c.button((753, 550, 94, 25), "Pinout", lambda: self.inspect(ref))

    def workbench(self):
        """Draw the guided lesson or the editor with its local wiring checks."""
        if self.lesson is not None:
            self.lesson.draw()
            return
        c = self.canvas
        c.text("Sandbox", 24, 127, 17, WHITE, True)
        c.button((152, 115, 109, 36), "Logic board", self.open_logic_board)
        c.button((973, 57, 135, 32), "Wiring guide", self.start_wiring_guide)
        c.button((445, 115, 99, 36), "Save board", self.save)
        c.button((554, 115, 111, 36), "Clear board", self.clear)
        c.button((677, 115, 140, 36), "Battery setup", lambda: self.dialogs.supply(self))
        c.button((830, 115, 146, 36), "Import KiCad", lambda: self.dialogs.file(self.import_file))
        c.button((273, 115, 157, 36), "Power supplies", self.open_power)
        c.button((994, 115, 153, 36), "Battery overview", self.show_batteries)
        c.button((1159, 115, 97, 36), "Home", self.go_home)
        c.text(
            "Each number shares a–e and f–j separately   ·   Hover to trace a strip   ·   Click two contacts to wire",
            252,
            157,
            12,
            MUTED,
        )
        hover = ui.catalog(self)
        ui.sidebar(self, hover)
        self.bench.draw(c)
        self.selection_bar()
        chosen = self.supply
        c.box((24, 590, 952, 39), TILE, LINE)
        c.text(f"Your pack   {chosen.capacity_mah:g} mAh  /  {chosen.battery_v:g} V", 39, 601, 14, WHITE)
        c.text(f"Target   {self.target:g} h", 360, 601, 14, WHITE)
        local = {r for r, p in self.board.wiring.positions.items() if p[0] == self.bench.page}
        live = self.bench.nets.powered - self.bench.incomplete.keys()
        status = f"Board {self.bench.page + 1}   {len(local & live)} / {len(local)} powered"
        if self.bench.nets.shorted:
            status = "Power short"
        c.text(status, 587, 601, 14, GOLD)
        c.button((807, 595, 153, 27), "Run test   >", self.start_test, MINT, INK)
        info_button(c, (326, 609), self.dialogs.battery_help)
        ui.board_tools(self)
        ui.edit_toolbar(self)
        wire = self.bench.selected_wire
        color = self.bench.layout.colors.get(wire, "Auto") if wire else self.bench.ink
        c.text("Selected wire" if wire else "New wire", 129, 700, 15, MINT)
        palette(c, 255, 694, color, self.bench.pick_color)
        c.text(color, 606, 700)
        c.text(
            "Scroll to zoom  ·  Hold wheel and drag to pan  ·  Shift-drag to select  ·  Ctrl/Cmd+Z undo",
            355,
            662,
            14,
            MUTED,
        )
        local_issues = [msg for r, msg in self.bench.incomplete.items() if r in local]
        if local_issues:
            c.text("Wiring check  ·  " + local_issues[0], 24, 632, 13, GOLD, width=1220)

    def result_card(self, case, index):
        """Show pack specifications, runtime and fit for one simulation."""
        x, y = 681, 169 + index * 169
        c = self.canvas
        color = COLORS[index]
        c.box((x, y, 295, 157), PANEL, LINE)
        c.box((x, y, 5, 157), color)
        c.text(case.name, x + 17, y + 10, 15, color, True)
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
            "Use recommended battery",
            lambda: self.choose_pack(name, BATTERIES[name]),
            MINT,
            INK,
        )

    def hover_hours(self):
        """Convert the hovered plot coordinate to a simulated hour."""
        if self.graph_pointer is None or self.dialogs.open:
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
        _, y = self.graph_pointer
        guide_x, _ = axes.transData.transform((hours, 0))
        x = PLOT_RECT.left + round(guide_x)
        top = PLOT_RECT.bottom - round(axes.bbox.ymax)
        bottom = PLOT_RECT.bottom - round(axes.bbox.ymin)
        pg.draw.line(c.screen, MUTED, (x, top), (x, bottom))
        tip = pg.Rect(0, 0, 212, 42 + 50 * len(self.chart.series))
        tip.midleft = (x + 15, y)
        if tip.right > PLOT_RECT.left + axes.bbox.xmax:
            tip.right = x - 15
        tip.top = max(top + 5, min(tip.top, bottom - tip.height - 5))
        c.box(tip.move(3, 3), "#081421")
        c.box(tip, BG, MUTED)
        title = "Forecast" if self.elapsed < TEST_SECONDS and hours > self.hours else "At"
        c.text(f"{title} {runtime_text(hours)}", tip.x + 12, tip.y + 8, 15, WHITE, True, width=188)
        for index, case in enumerate(self.chart.series):
            color = COLORS[index]
            wh = case.remaining_wh(hours)
            row = tip.y + 37 + index * 50
            c.text(case.name, tip.x + 12, row, 15, color)
            c.text(f"{wh:,.3f} Wh  ·  {wh / case.usable_wh:.1%}", tip.x + 12, row + 20, 15, WHITE)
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
            c.button((1097, 116, 159, 35), "<  Sandbox", self.back)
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
        c.box((24, 651, 1232, 67), TILE, LINE)
        c.text(
            f"SIMULATED   {self.hours:,.1f} / {self.chart.horizon:,.1f} h", 40, 665, 15, WHITE, width=556
        )
        c.box((40, 697, 520, 4), LINE)
        c.box((40, 697, round(520 * self.elapsed / TEST_SECONDS), 4), MINT)
        if self.elapsed < TEST_SECONDS:
            c.button((567, 667, 97, 35), "2× speed" if self.speed == 1 else "1× speed", self.toggle_speed)
            label = "Resume" if self.paused else "Pause"
            c.button((679, 667, 122, 35), label, self.pause)
            return
        if self.lesson:
            c.text("Test complete", 1090, 674, 16, MINT)
            return
        c.button((679, 667, 122, 35), "Run again", self.start_test)
        c.button((817, 667, 158, 35), "Export results", self.export)
        c.button((996, 667, 243, 35), "Battery fit   >", self.show_batteries)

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
        if len(names) > 4:
            pager(
                c,
                1007,
                456,
                len(names),
                4,
                self.breakdown_page,
                lambda n: setattr(self, "breakdown_page", n),
            )

    def draw_quit_prompt(self):
        """Show an explicit save or discard choice over the active view."""
        c = self.canvas
        shade = pg.Surface(SIZE, pg.SRCALPHA)
        shade.fill((4, 12, 21, 175))
        c.screen.blit(shade, (0, 0))
        c.targets.clear()
        c.box((349, 301, 582, 182), PANEL, LINE)
        c.text("Save before quitting?", 375, 328, 19, WHITE, True)
        names = ", ".join(name for name, _ in self.pending_quit_saves())
        c.text(
            self.quit_error or f"Unsaved work in {names}.",
            375, 365, 16, RED if self.quit_error else MUTED, width=530,
        )
        c.button((375, 413, 145, 42), "Keep editing", self.cancel_quit)
        c.button((534, 413, 184, 42), "Quit without saving", self.quit)
        c.button((732, 413, 173, 42), "Save and quit", self.save_and_quit, MINT, INK)

    def draw(self):
        """Render the active view and keep the quit prompt above it."""
        self.draw_view()
        if self.quit_open:
            self.draw_quit_prompt()

    def draw_view(self):
        """Render the active application view and its overlays."""
        c = self.canvas
        if self.view == "island":
            self.campaign.draw()
            if self.campaign.mode == "map" and not (
                self.campaign.entry or self.campaign.travel or self.campaign.hint_visit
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
        screens = {
            "home": lambda: launcher.home(self),
            "characters": lambda: launcher.characters(self),
            "feeds": lambda: ui.supplies_screen(self),
            "editor": self.pinout if self.pin_ref else self.workbench,
            "graph": self.results_screen,
            "batteries": lambda: draw_batteries(self),
        }
        screens[self.view]()
        show_search = self.view == "editor" and not (
            self.pin_ref or self.edits.menu or self.dialogs.open or self.settings_open or self.lesson
        )
        if show_search != bool(self.search.visible):
            if self.search.is_focused:
                self.manager.set_focus_set(None)
            self.search.visible = int(show_search)
            self.manager.update(0)
        c.text(self.notice, 25, 748, 15, MUTED, width=1232)
        if self.error and self.view == "editor":
            flash = not c.reduced_motion and self.error_time < 3 and int(self.error_time * 2) % 2 == 0
            c.box((16, 737, 1248, 39), "#753d40" if flash else "#49313a", "#e87f72")
            c.text("!  RUN BLOCKED", 31, 750, 11, GOLD, True)
            c.text(self.error, 201, 747, 15, WHITE, width=1042)
        if self.edits.menu:
            c.targets.clear()
            self.edits.draw_menu(c)
        if self.dialogs.open:
            shade = pg.Surface(SIZE, pg.SRCALPHA)
            shade.fill((4, 12, 21, 155))
            c.screen.blit(shade, (0, 0))
        self.manager.draw_ui(c.screen)
        if not self.dialogs.open and not self.edits.menu and self.view not in ("home", "characters"):
            preferences.draw(self)
        c.draw_feedback()

    def toggle_settings(self):
        """Switch the preferences panel and discard stale click targets."""
        self.settings_open = not self.settings_open
        self.graph_pointer = None
        if self.lesson and self.view == "editor":
            self.lesson.dragging = self.lesson.armed = False
            self.lesson.hint = ""
        self.bench.camera.pan_start = self.bench.camera.pan_button = None
        self.bench.drag = self.bench.box_start = self.bench.click_contact = None
        self.canvas.targets.clear()

    def menu_event(self, event):
        """Handle clicks and Escape while a context menu has focus."""
        if event.type == pg.MOUSEBUTTONDOWN:
            self.edits.menu = None
            self.canvas.hit(event.pos)
            self.canvas.targets.clear()
        if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE:
            self.edits.menu = None

    def event(self, event):
        """Dispatch window, dialog and application events to the active view."""
        if not self.running:
            return
        if self.quit_open:
            if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE:
                self.cancel_quit()
            elif event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
                self.canvas.hit(event.pos)
            return
        if self.view == "island" and event.type != pg.QUIT:
            if self.settings_open:
                preferences.event(self, event, preferences.MAP_GEAR)
            else:
                self.campaign.event(event)
            return
        modal = self.dialogs.open
        self.manager.process_events(event)
        if self.view == "graph" and event.type == pg.MOUSEMOTION:
            self.graph_pointer = event.pos
        if event.type in (pg.WINDOWLEAVE, pg.WINDOWFOCUSLOST):
            self.graph_pointer = None
        if event.type == gui.UI_BUTTON_PRESSED:
            self.canvas.press(event.ui_element.get_abs_rect().center)
        self.dialogs.event(event)
        if event.type == pg.QUIT:
            self.request_quit()
            return
        if modal or self.dialogs.open:
            return
        if self.edits.menu:
            self.menu_event(event)
            return
        if self.settings_open:
            preferences.event(self, event)
            return
        if self.lesson is not None:
            self.lesson.event(event)
            return
        editing = self.view == "editor" and self.pin_ref is None
        if editing and self.editor_event(event):
            return
        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            self.canvas.hit(event.pos)
        if event.type == pg.DROPFILE and editing:
            self.import_file(Path(event.file))
        if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE and self.view not in ("editor", "home"):
            action = {"batteries": self.leave_batteries, "characters": self.home_screen}.get(self.view, self.back)
            action()
        if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE and self.pin_ref:
            self.back()

    def editor_event(self, event):
        """Handle board gestures, camera movement and editing shortcuts."""
        bench = self.bench
        if event.type == gui.UI_TEXT_ENTRY_CHANGED and event.ui_element == self.search:
            self.library_page = 0
        if event.type == pg.KEYDOWN and self.search.is_focused:
            if event.key == pg.K_ESCAPE:
                self.clear_search()
            if event.key in (pg.K_ESCAPE, pg.K_RETURN, pg.K_KP_ENTER):
                self.manager.set_focus_set(None)
            return True
        if event.type == pg.MOUSEWHEEL:
            anchor = bench.pointer if bench.pointer != (-100, -100) else pg.mouse.get_pos()
            if ui.CATALOG_RECT.collidepoint(anchor):
                last = (len(ui.filtered_parts(self)) - 1) // ui.PAGE_SIZE
                self.library_page = max(0, min(last, self.library_page - event.y))
                return True
            if SHELL.collidepoint(anchor):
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
            bench.up(event.pos)
        if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE:
            bench.cancel()
            self.edits.replacing, self.edits.box_mode, self.edits.join_mode = None, False, None
        if event.type == pg.KEYDOWN and event.key in (pg.K_DELETE, pg.K_BACKSPACE):
            self.edits.delete()
        if event.type == pg.KEYDOWN and getattr(event, "mod", 0) & (pg.KMOD_CTRL | pg.KMOD_GUI):
            shortcuts = {
                pg.K_f: lambda: self.manager.set_focus_set(self.search),
                pg.K_z: lambda: self.edits.history(bool(event.mod & pg.KMOD_SHIFT)),
                pg.K_c: self.edits.copy,
                pg.K_x: lambda: self.edits.copy(True),
                pg.K_v: self.edits.paste,
            }
            shortcuts.get(event.key, lambda: None)()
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
        pg.display.set_caption("Battery Quest | Circuit Lab")
        screen = open_display()
        app = Workbench(screen, catalog, output_dir)
        app.launch()
        transition = SceneTransition()
        clock = pg.time.Clock()
        while app.running:
            seconds = clock.tick(30) / 1000
            for event in pg.event.get():
                transition.handle_input(event)
                app.event(event)
            app.advance(seconds)
            app.manager.update(seconds)
            transition.draw(app, seconds)
            pg.display.flip()
    finally:
        pg.quit()
