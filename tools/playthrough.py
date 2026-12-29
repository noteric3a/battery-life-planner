"""Play every scored level, story page and digital practice activity with real UI events.

Run with no arguments for verification only. Pass --video PATH.mp4 to capture
the game surface (requires imageio-ffmpeg in the developer environment).
Use --fpga for Signal Deck and Signal Yard, or --watch for Battery Watch.
No desktop capture, audio device, player's save or pre-awarded stars are used.
"""

import argparse
from copy import deepcopy
from itertools import pairwise
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch
from urllib.parse import quote

os.environ.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", PYGAME_HIDE_SUPPORT_PROMPT="1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pygame as pg

from battery_quest.common.console import SIZE
from battery_quest.common.wiring import LOWER_MINUS, TOP_MINUS, TOP_PLUS, hole, normalized_wire, pin_end, strip
from battery_quest.island import island_board as board
from battery_quest.island import (
    bridge_hint, capture_display, capture_hint, capture_pair, dock_inspection, lamp_hint, lesson_zoom, nano_hint, nano_lab,
    island_sheet, memory_sheet, nano_sheet, not_sheet, open_hint,
    probe_hint, probe_practice, short_hint, wire_practice,
)
from battery_quest.island.campaign import progress, stop_name
from battery_quest.island.gate_focus import PRACTICE
from battery_quest.island.island_binary import ONES_BIT, TWOS_BIT
from battery_quest.island.island_branches import BACK as BREAK_BACK
from battery_quest.island.island_branches import EXPLORE, RESTORE, TOGGLE, pier_links, safe_passage_preview
from battery_quest.island.island_choices import GATE_ROWS, PROGRAM_ROWS
from battery_quest.island.island_editor import FIND_END, FIND_POWER, FIND_SUPPLY, MOVE_MARKED, MOVE_TIP, WIRE_ENDS
from battery_quest.island.wire_controls import FIND_MOVE, OTHER_END, REMOVE_MARKED
from battery_quest.island.island_entry import CANCEL, ENTER
from battery_quest.island.island_guide import LESSON_NEXT, LESSON_RETRY, LESSON_SKIP, PIER_SWITCHES, practice_area
from battery_quest.island.island_hint import EXPLAIN, OTHER_END as ZOOM_END, STRIP_ZOOM
from battery_quest.island.island_lab_view import (
    AMPLIFIER, BRIDGE_CENTER, BRIDGE_LINKS, BRIDGE_LOAD, BRIDGE_REFERENCE, MIXER_CASES, REEF_LINK, SCOPE_LIVE,
    TIDE_BRANCH, TIDE_WIRE,
)
from battery_quest.island.island_labs import ALL_LEVELS
from battery_quest.island.island_map import VIEWPORT
from battery_quest.island.island_meter import readout
from battery_quest.island.island_monitor import (
    AMP_CELLS, CARRY, FLIGHT, STATION_ROWS, divider_cells, grove_cells, lamp_cell, lamp_paths, launch_cells,
    nano_cells, pair_window, relay_cells, relay_columns, relay_link, tick_panel,
)
from battery_quest.island.island_problem import BUILD, BUTTONS as GOAL_BUTTONS, RESET as GOAL_RESET
from battery_quest.island.island_results import RESULT_KEYS
from battery_quest.island.island_victory import score_visible
from battery_quest.island.island_route import (
    AURORA, COVE, DUAL_LAMPS, INVERTER_PAIRS, LAGOON, MEMORY, PIER, PIER_LABS, SINGLE_MEMORY, STORY, TOTAL_STARS,
)
from battery_quest.island.island_signals import (
    NOT_INPUT, NOT_POWER, RELAY_ENABLE, SIGNAL_BUTTON, SIGNAL_LATCH, SIGNAL_LEAD, practice_button,
)
from battery_quest.island.island_stars import BOOK_KEYS, COUNTER, TABS
from battery_quest.island.island_stars import NEXT as BOOK_NEXT, PREV as BOOK_PREV, ROWS_AREA as BOOK_ROWS
from battery_quest.island.island_story import CHARACTERS_PER_SECOND
from battery_quest.island.island_table import PRACTICE_ROWS, TEST_CASE_TIME, reviewed_row, table_layout
from battery_quest.island.island_trim import AFTER, PREVIEW, USE
from battery_quest.island.island_troubleshooting import checked_contact, marked_contact
from battery_quest.island.packing_counter import packing_state
from battery_quest.island.pump_station import pump_status
from battery_quest.island import board_pages, button_sheet, contact_bar, gate_lab, gate_practice, island_polarity
from battery_quest.island import (
    extractor_station, feeder_station, ferry_lantern_goal, mooring_harness, optical_bench, part_picker, radio_scanner,
    reef_check, replay_gates, rescue_clock,
)
from battery_quest.island import parcel_sorter, scale_bench, selector_xray, switch_control
from battery_quest.island.scale_circuit import BALANCE_BRIDGE
from battery_quest.meter_bay import (
    bench_keys, cargo_camera, display_voltage, dock_polarity, filter_tuning, pedal_resistors, power_audit,
    receiver_calibration, recorder_feed,
    sensor_cartridge,
    sensor_check,
)
from battery_quest.meter_bay.bench_board import pad
from battery_quest.meter_bay.bench_demo import END_DEMO
from battery_quest.meter_bay.bench_compare import REFERENCE, comparison
from battery_quest.meter_bay.bench_instruments import scope_marks
from battery_quest.meter_bay.bench_lessons import LABS
from battery_quest.meter_bay.meter_bay import MARK_TIME, PEAK_BUTTONS, SWAP_TIPS
from battery_quest.planner.breadboard import load_catalog
from battery_quest.sandbox import sandbox_builds, sandbox_library
from battery_quest.sandbox.sandbox import TRY_NOT
from battery_quest.workbench.board_workspace import (
    BENCH_HELP, BENCH_HINT, BIG_BENCH, COLOR, EXTRA, FORECAST, HELP_BUTTON, INSTRUMENT, PARTS, PRIMARY, REPLAY_GUIDE,
    RESUME_AIM, TASKS, TOOLS,
)
from battery_quest.workbench import battery_watch as watch, planner_window as planner
from battery_quest.workbench.library_keys import BUTTONS as PART_KEYS
from battery_quest.workbench.placement import MOVE_KEYS
from battery_quest.workbench.wire_cursor import BUTTONS as WIRE_KEYS
from battery_quest.workbench.tutorial import CARD as BUILD_PART, LIST as BUILD_LIST
from battery_quest.workbench.game import PLAYER_FILES, TEST_SECONDS, Workbench
from battery_quest.workbench.launcher import GUIDE_KEYS, HOME_CARDS, HOME_KEYS, WATCH
from battery_quest.workbench.watch_plan import EAST, FERRY, PRACTICE as FLASH_TEST, REEF, WEST
from battery_quest.workbench.watch_save import WATCH_PLANS
from battery_quest.workbench.preset_picker import COUNT as PRESETS_PER_PAGE
from battery_quest.workbench.preset_picker import PRESET_PAGE
from battery_quest.workbench.runtime_controls import PACKS, PLAY, POINT, SPEED
from tests.island.test_island import BUILDS, build
from tests.meter_bay.test_meter_bay_play import ANSWERS, BUTTONS, LAB_RUNS, LOG_OR_NEXT
from tools.practice_playthrough import PracticeTour

FPS = 15
STORY_WORDS_PER_SECOND = 3.5


def chapter_seek(start, end, show_hours):
    """Format a seek time within the chapter's recorded frame interval."""
    seconds = (start + FPS - 1) // FPS
    fraction = ""
    if seconds * FPS >= end:
        # A short chapter may have no whole second between its first and last frames.
        milliseconds = (start * 1000 + FPS - 1) // FPS
        seconds, milliseconds = divmod(milliseconds, 1000)
        fraction = f".{milliseconds:03d}"
    hours = f"{seconds // 3600}:" if show_hours else ""
    return f"{hours}{seconds // 60 % 60:02d}:{seconds % 60:02d}{fraction}"


class Capture:
    def __init__(self, screen, target, scratch):
        self.screen, self.target, self.scratch = screen, target, scratch
        self.frames = 0
        self.chapters = []
        self.sections = {}
        self.encoder = None
        if target:
            from imageio_ffmpeg import get_ffmpeg_exe

            self.ffmpeg = get_ffmpeg_exe()
            self.raw = scratch / "game.mp4"
            self.encoder = subprocess.Popen([
                self.ffmpeg, "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                "-s", f"{SIZE[0]}x{SIZE[1]}", "-framerate", str(FPS), "-i", "pipe:0",
                "-an", "-c:v", "libx264", "-threads", "4", "-preset", "veryfast", "-crf", "17",
                "-pix_fmt", "yuv420p", str(self.raw),
            ], stdin=subprocess.PIPE)

    def mark(self, title):
        t = self.frames // FPS
        print(f"{t // 60:02d}:{t % 60:02d}  {title}", flush=True)
        self.chapters.append((self.frames, title))

    def section(self, title):
        """Group the next chapters in the written index without adding an MP4 chapter."""
        self.sections[len(self.chapters)] = title

    def frame(self, cursor=None):
        # The pointer belongs to this frame only, never to the outgoing wave wipe.
        frame = self.screen
        if cursor:
            frame = self.screen.copy()
            x, y = cursor
            outline = [(x, y), (x+3, y+22), (x+8, y+17), (x+14, y+26), (x+19, y+23),
                       (x+13, y+14), (x+21, y+12)]
            pg.draw.polygon(frame, "#fffbc7", outline)
            pg.draw.polygon(frame, "#101330", outline, 2)
        self.encoder.stdin.write(pg.image.tobytes(frame, "RGB"))

    def chapter_index(self, title):
        index = [
            f"# {title}", "", "Silent, automated playthrough using a new profile.", "",
            f"[Open the video]({quote(self.target.name)}) and use the chapter menu or seek to a time below.", "",
        ]
        show_hours = self.frames >= 3600 * FPS
        times = [chapter_seek(start, end, show_hours) for (start, _), end in zip(
            self.chapters, [start for start, _ in self.chapters[1:]] + [self.frames], strict=True,
        )]
        if self.sections:
            index.extend(("## Contents", ""))
            for j, section in self.sections.items():
                anchor = section.lower().replace(" ", "-")
                index.append(f"- [{section}](#{anchor}) · `{times[j]}`")
            index.append("")
        for j, ((_, chapter), time) in enumerate(zip(self.chapters, times, strict=True)):
            if j in self.sections:
                index.extend((f"## {self.sections[j]}", ""))
            index.append(f"- `{time}`  {chapter}")
            if j + 1 in self.sections:
                index.append("")
        return "\n".join(index) + "\n"

    def finish(self, title="Signal Island • Full playthrough"):
        if not self.encoder:
            return
        self.encoder.stdin.close()
        if self.encoder.wait():
            raise RuntimeError("Error encoding gameplay")
        metadata = [";FFMETADATA1", f"title={title}"]
        for j, (start, chapter) in enumerate(self.chapters):
            end = self.chapters[j+1][0] if j+1 < len(self.chapters) else self.frames
            metadata.extend(("[CHAPTER]", f"TIMEBASE=1/{FPS}", f"START={start}", f"END={end}", f"title={chapter}"))
        meta = self.scratch / "chapters.txt"
        meta.write_text("\n".join(metadata) + "\n", encoding="utf8")
        ready = self.scratch / "complete.mp4"
        subprocess.run([self.ffmpeg, "-loglevel", "error", "-i", str(self.raw), "-i", str(meta),
                        "-map", "0:v", "-map_metadata", "1", "-map_chapters", "1",
                        "-c", "copy", "-movflags", "+faststart", str(ready)], check=True)
        subprocess.run([self.ffmpeg, "-xerror", "-loglevel", "error", "-i", str(ready),
                        "-map", "0:v", "-f", "null", "-"], check=True)
        ready.replace(self.target)
        self.target.with_suffix(".md").write_text(self.chapter_index(title), encoding="utf8")


class Run:
    def __init__(self, directory, video):
        pg.init()
        screen = pg.display.set_mode(SIZE)
        self.app = Workbench(screen, load_catalog(), directory)
        self.app.launch()
        self.video = Capture(screen, video, directory)
        self.cursor = None

    def wait(self, seconds, *, speed=1, cursor=None):
        frames = max(1, round(seconds * FPS))
        self.video.frames += frames
        # Match the game loop even on the first frame after a dialog closes.
        # The UI manager drops cached images of removed text fields on update.
        step = 1 if self.video.encoder else frames
        for _ in range(0, frames, step):
            self.app.advance(step * speed / FPS)
            self.app.manager.update(step / FPS)
            self.app.present(step / FPS)
            if self.video.encoder:
                self.video.frame(cursor)

    def key(self, key, mod=0):
        self.app.event(pg.event.Event(pg.KEYDOWN, key=key, mod=mod))

    def point_at(self, pos, delay):
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
        self.wait(delay, cursor=pos)

    def window_click(self, pos, pause=.22, lead=.12):
        """Operate the same visible buttons as a player, including menu handles."""
        self.point_at(pos, lead)
        for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.app.event(pg.event.Event(kind, pos=pos, button=1))
        self.wait(pause, cursor=pos if pause < .6 else None)

    def frame_board(self, expanded):
        workspace = self.app.workspace
        if workspace and workspace.active and workspace.panels == expanded:
            self.key(pg.K_F2)
            self.wait(.54)

    def visible(self, pos):
        """Find a board socket or reveal a tucked-away control before using it."""
        workspace = self.app.workspace
        if not workspace or not workspace.active:
            return pos
        if workspace.progress(self.app.canvas, workspace.change_at) < 1:
            self.wait(.22)
        point = workspace.project(pos)
        if point is None:
            if 10 <= pos[1] < 65 and 310 <= pos[0] < 927:
                self.window_click(TOOLS.center, .65)
            elif 75 <= pos[1] < 148 and 18 <= pos[0] < 923:
                self.window_click(TASKS.center, .65)
            else:
                self.frame_board(False)
            point = workspace.project(pos)
        assert point is not None, (pos, workspace.drawer, workspace.panels)
        return point

    def hover(self, pos, delay):
        self.point_at(self.visible(pos), delay)

    def click(self, pos, pause=.22, lead=.12):
        self.window_click(self.visible(pos), pause, lead)

    def compare_branches(self):
        """Place two LEDs, compare proposed leads and undo the complete branch."""
        b = self.app.bench
        self.click(planner.ui.category_rect(3).center, .75)
        for index, column in enumerate((3, 14)):
            if index:
                self.key(pg.K_F2)
                self.wait(.7)
            self.click(planner.ui.card_rect(index).center, .72)
            assert b.armed
            x, y = b.point(hole(0, column, 2))
            self.click(b.camera.screen((x + 10, y)), .93)
        assert b.layout.positions == {"P1": (0, 3, 2), "P2": (0, 14, 2)}
        for row, pin in ((TOP_PLUS, "A"), (TOP_MINUS, "K")):
            self.click(b.camera.screen(b.point(hole(0, 3, row))), .65)
            self.click(b.camera.screen(b.point(b.end_hole(pin_end("P1", pin)))), .8)
        self.key(pg.K_TAB)
        self.wait(.55)
        assert b.selected == "P1"
        self.compare_replacement()
        self.key(pg.K_e)
        self.wait(.7)
        actions = self.app.edits.menu[1]
        index = next(i for i, (label, _) in enumerate(actions) if label.startswith("Wire in series"))
        self.click(self.app.edits.actions.buttons[index].center, 1.85)
        assert self.app.edits.join_mode.removed
        self.key(pg.K_DOWN)
        self.wait(1.85)
        assert len(self.app.edits.join_mode.added) == 2
        self.key(pg.K_RETURN)
        self.wait(1.8)
        assert {"P1", "P2"} <= b.nets.powered
        self.copy_branch()
        for _ in range(5):
            self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_z, mod=pg.KMOD_CTRL))
            self.wait(.46)
        assert not self.app.board
        self.key(pg.K_F2)
        self.wait(.65)
        self.click(planner.ui.category_rect(0).center, .6)

    def copy_branch(self):
        """Show that a copy keeps both internal jumpers without taking power."""
        b = self.app.bench
        start = b.camera.screen(b.point(hole(0, 1, 1)))
        stop = b.camera.screen(b.point(hole(0, 17, 3)))
        self.point_at(start, .4)
        self.app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=start, button=1))
        for step in range(1, 13):
            point = tuple(round(a + (z - a) * step / 12) for a, z in zip(start, stop))
            self.point_at(point, .07)
        self.app.event(pg.event.Event(pg.MOUSEBUTTONUP, pos=stop, button=1))
        self.wait(.75)
        assert b.refs() == {"P1", "P2"}
        self.key(pg.K_c, pg.KMOD_CTRL)
        self.wait(1.35)
        assert len(self.app.edits.clipboard.wires) == 2
        self.click(planner.PASTE.center, 2.35, lead=.65)
        assert b.refs() == {"P3", "P4"} and not b.refs() & b.nets.powered
        assert {"P1", "P2"} <= b.nets.powered
        self.click(planner.HISTORY[0].center, .95)
        assert self.app.bench.refs() == {"P1", "P2"} and len(self.app.board) == 2

    def compare_replacement(self):
        """Compare the mounted red LED with a green one, then keep its wiring."""
        b = self.app.bench
        saved = b.layout.wires.copy()
        self.key(pg.K_e)
        self.wait(.75)
        actions = self.app.edits.menu[1]
        index = next(i for i, (label, _) in enumerate(actions) if label.startswith("Replace"))
        self.click(self.app.edits.actions.buttons[index].center, 1.3)
        self.window_click(PART_KEYS[pg.K_DOWN].center, 1.15, .38)
        assert self.app.planner.library.index == 1
        self.window_click(PART_KEYS[pg.K_RETURN].center, 1.9, .45)
        swap = self.app.edits.swap
        assert swap and len(swap.removed) == 2 and swap.name == "Green LED · WP7113GD"
        self.key(pg.K_a)
        self.wait(1.95)
        assert swap.after and swap.after.layout.wires == saved - set(swap.removed)
        assert b.layout.wires == saved and "P1" in b.nets.powered
        self.key(pg.K_ESCAPE)
        self.wait(.85)
        assert not self.app.edits.swap and b.layout.wires == saved and "P1" in b.nets.powered
        self.review_load()

    def review_load(self):
        """Try a different footprint, compare the two views and keep the installed lamp."""
        a = self.app
        saved = a.bench.layout.wires.copy()
        depth = len(a.edits.past)
        self.key(pg.K_e)
        self.wait(.65)
        index = next(i for i, (label, _) in enumerate(a.edits.menu[1]) if label == "Edit load")
        self.click(a.edits.actions.buttons[index].center, .95)
        draft = a.dialogs.panel
        self.click(draft.selector.rect.center, .8)
        for key, is_first in ((pg.K_PAGEDOWN, False), (pg.K_PAGEUP, True)):
            self.key(key)
            self.wait(1.15)
            assert (draft.picker.start == 0) == is_first
        for digit in "330":
            a.event(pg.event.Event(pg.TEXTINPUT, text=digit))
            self.wait(.32)
        self.wait(.55)
        self.key(pg.K_RETURN)
        self.wait(1.45)
        assert draft.primary.text == "Review change"
        self.click(draft.primary.rect.center, 1.8)
        panel = a.dialogs.panel
        assert panel.kind == "footprint" and len(panel.change.removed) == 2
        self.click(panel.compare.rect.center, 1.85)
        assert panel.change.after.board["P1"].profile.ohms == 330
        self.click(panel.controls[0].rect.center, 1.25)
        assert a.dialogs.panel is draft and draft.selector.text == "330 Ω resistor"
        self.key(pg.K_ESCAPE)
        self.wait(.65)
        assert not a.dialogs.open and len(a.edits.past) == depth
        assert a.bench.layout.wires == saved and "P1" in a.bench.nets.powered

    def cross_battery_boards(self):
        """Wire two visible boards without covering either contact with a page turn."""
        a, b = self.app, self.app.bench
        before = deepcopy(a.design())
        self.window_click(planner.ADD.center, 1.35, .55)
        bounds = b.camera.crop.copy()
        start, end = hole(0, 7, 1), hole(1, 6, 2)
        for contact, pending in ((start, start), (end, None)):
            point = b.camera.screen(b.point(contact))
            self.window_click(point, .1, .7)
            assert b.pending == pending and b.page == contact[1]
            assert b.camera.crop == bounds and a.transition.outgoing is None
            self.wait(.95, cursor=point)
        assert normalized_wire(start, end) in b.layout.wires
        for _ in range(2):
            self.key(pg.K_z, pg.KMOD_CTRL)
            self.wait(.8)
        assert a.design() == before

    def preview_pack(self):
        """Pick a pack, correct a field and return to the unmodified board."""
        previous = self.app.supply
        for key in (pg.K_b, pg.K_RETURN, pg.K_RETURN, pg.K_DOWN, pg.K_RETURN):
            self.key(key)
            self.wait(.85)
        form = self.app.dialogs.panel
        assert form.kind == "battery"
        for _ in range(4):
            self.key(pg.K_TAB)
            self.wait(.35)
        assert form.focus is form.fields["efficiency"]
        self.app.event(pg.event.Event(pg.TEXTINPUT, text="111"))
        self.wait(.8)
        self.key(pg.K_RETURN, pg.KMOD_CTRL)
        self.wait(1.5)
        assert form.issue and form.invalid is form.fields["efficiency"]
        self.app.event(pg.event.Event(pg.TEXTINPUT, text="75"))
        self.wait(1.6)
        assert not form.issue and form.focus.get_text() == "75"
        self.key(pg.K_ESCAPE)
        self.wait(.7)
        assert not self.app.dialogs.open and self.app.supply == previous

    def preview_import(self):
        """Review the sample inventory, supply the timer's current, then undo both edits."""
        a = self.app
        sample = Path(__file__).resolve().parents[1] / "examples" / "harbor-light.xml"
        a.event(pg.event.Event(pg.DROPFILE, file=str(sample)))
        self.wait(2.2)
        form = a.dialogs.panel
        assert form.kind == "import" and form.focus.role == "cancel"
        self.click(next(b.rect.center for b in form.actions if b.role == "danger"), 1.8)
        assert set(a.board) == {"D1", "U1", "U2"} and a.board["U2"].profile is None
        self.click(next(r.center for r, action in a.canvas.targets if action == a.review_current), 1.2)
        for digit in "5.4":
            a.event(pg.event.Event(pg.TEXTINPUT, text=digit))
            self.wait(.4)
        self.wait(.85)
        self.click(a.dialogs.panel.primary.rect.center, 1.6)
        assert a.board["U2"].profile.active_ma == 5.4 and set(a.board) == a.bench.nets.powered
        # No input field should remain over the board after applying the load.
        overlay = pg.Surface(SIZE, pg.SRCALPHA)
        a.manager.draw_ui(overlay)
        assert not overlay.get_bounding_rect(), "A dismissed form is still visible"
        self.click(planner.HISTORY[0].center, .75)
        self.click(planner.HISTORY[0].center, .85)
        assert not a.board and a.design() == a.clean_design

    def intro(self):
        self.video.mark("Home and guides")
        self.wait(1.4)
        self.click(HOME_KEYS[pg.K_F10].center, .35)
        self.wait(2.2)
        assert self.app.settings_open and not self.app.canvas.reduced_motion
        self.key(pg.K_ESCAPE)
        self.wait(.5)
        self.click(HOME_KEYS[pg.K_LEFT].center, .7)
        assert self.app.home_index == 2
        self.click(HOME_KEYS[pg.K_RETURN].center, 1.5)
        self.click(GUIDE_KEYS[pg.K_SPACE].center, 1.15)
        self.click(GUIDE_KEYS[pg.K_RIGHT].center, .65)
        self.click(GUIDE_KEYS[pg.K_SPACE].center, 1.55)
        for point in ((555, 374), (1125, 374), (1125, 568)):
            self.click(point, 1.15)
        assert all(self.app.guide_inputs)
        self.click((130, 91))
        self.video.mark("Sandbox • Find and place parts")
        self.click((640, 580), 1.1)
        if self.app.planner:
            self.turn_parts_pages()
            self.click(planner.PARTS.center, 1.2)
            self.window_click(PART_KEYS[pg.K_RIGHT].center, .85, .42)
            assert self.app.category == "Boards"
            self.window_click(PART_KEYS[pg.K_f].center, .75, .42)
            assert self.app.search.is_focused
            for character in "Nano":
                self.app.event(pg.event.Event(pg.TEXTINPUT, text=character))
                self.wait(.32)
            self.wait(.9)
            self.window_click(PART_KEYS[pg.K_RETURN].center, 1.25, .44)
            assert self.app.planner.library.index == 0 and not self.app.bench.armed
            self.window_click(PART_KEYS[pg.K_RETURN].center, 1.2, .35)
            assert self.app.bench.armed == "Arduino Nano Classic"
            self.key(pg.K_r)
            self.wait(.85)
            self.window_click(MOVE_KEYS[pg.K_RIGHT].center, .6, .36)
            self.window_click(planner.PLACE_SEEK.center, .72, .38)
            position = self.app.bench.placement.spot
            for point in ((824, 540), (716, 328), (973, 490)):
                self.point_at(point, .25)
                assert self.app.bench.placement.spot == position
            self.window_click(planner.TEST.center, .85, .36)
            assert self.app.bench.layout.positions["P1"] == position and self.app.bench.layout.turns["P1"] == 2
            self.key(pg.K_e)
            self.wait(1.15)
            assert self.app.edits.menu
            for key in (pg.K_DOWN, pg.K_UP, pg.K_RETURN, pg.K_RIGHT, pg.K_ESCAPE):
                self.key(key)
                self.wait(.65)
            assert not self.app.bench.armed and len(self.app.board) == 1
            self.key(pg.K_c, pg.KMOD_CTRL)
            self.wait(.85)
            self.key(pg.K_v, pg.KMOD_CTRL)
            self.wait(1.15)
            assert len(self.app.board) == 2 and self.app.bench.layout.turns["P2"] == 2
            self.key(pg.K_z, pg.KMOD_CTRL)
            self.wait(.85)
            assert len(self.app.board) == 1
            self.key(pg.K_z, pg.KMOD_CTRL)
            self.wait(.85)
            assert not self.app.board
            self.key(pg.K_F2)
            self.wait(.65)
            self.window_click((211, 224), .7, .48)
            assert not self.app.search.get_text()
            self.compare_branches()
            self.click(planner.EXPAND.center, .9)
            self.cross_battery_boards()
            self.click(planner.WIRE.center, .95)
            self.key(pg.K_ESCAPE)
            self.wait(.42)
            self.preview_pack()
            self.preview_import()
        self.video.mark("Sandbox • Wire the guided build")
        self.click(planner.GUIDE.center if self.app.planner else (1030, 72), .8)
        assert self.app.lesson
        guide = self.app.lesson
        self.click(BUILD_LIST.center, .85)
        self.key(pg.K_ESCAPE)
        self.wait(.35)
        self.click(BUILD_PART.center, .7)
        self.click(guide.target.center, .85)
        while guide.index == 0:
            assert guide.wiring
            before = guide.wire_index
            self.click(guide.point(guide.next_end), .6)
            self.click(guide.point(guide.next_end), .75)
            assert guide.index or guide.wire_index > before
        bench = self.app.bench
        while not guide.finished:
            before = guide.index
            self.key(pg.K_RETURN)
            self.wait(.85)
            assert guide.armed
            self.key(pg.K_RETURN)
            self.wait(1.2)
            while guide.wiring:
                a, z = guide.lead
                if guide.wire_index == 0:
                    self.key(pg.K_w)
                    self.wait(.65)
                    self.key(pg.K_RETURN)
                    self.wait(.55)
                    self.key(pg.K_TAB)
                    self.wait(1)
                    assert bench.pending == a and bench.cursor.target == z
                    self.key(pg.K_RETURN)
                else:
                    self.key(pg.K_1)
                    self.wait(.72)
                    assert bench.pending == a
                    self.key(pg.K_2)
                self.wait(.88)
                assert normalized_wire(a, z) in bench.layout.wires
            assert guide.index == before + 1
        assert len(bench.nets.powered) == 8
        self.wait(1.6)
        self.key(pg.K_RETURN)
        self.wait(1.3)
        if self.app.planner:
            # Preview a link between the two positive supplies, then leave them separate.
            self.video.mark("Sandbox • Check a wire before joining two boards")
            saved = bench.layout.wires.copy()
            self.point_at(bench.camera.screen(bench.point(hole(1, 0, TOP_PLUS))), .6)
            self.key(pg.K_w)
            self.wait(.85)
            self.window_click(WIRE_KEYS[pg.K_RETURN].center, .65, .36)
            assert bench.pending == hole(1, 0, TOP_PLUS)
            self.key(pg.K_PAGEUP)
            self.wait(2.4)
            assert bench.preview_text == "Would join two supplies"
            self.window_click(WIRE_KEYS[pg.K_ESCAPE].center, .85, .32)
            assert bench.layout.wires == saved and not bench.pending and not bench.cursor.target
            # The Pico uses H20. The copper strip also reaches a free hole at I20.
            self.point_at(bench.camera.screen(bench.point(bench.end_hole(pin_end("P1", "left18")))), .8)
            self.key(pg.K_w)
            self.wait(.65)
            self.key(pg.K_p)
            self.wait(2.1)
            assert self.app.pin_ref == "P1" and self.app.pin_map.key == "left18"
            self.key(pg.K_s)
            self.wait(1.45)
            assert bench.cursor.target == hole(0, 19, 8) and not bench.pending
            self.key(pg.K_ESCAPE)
            self.wait(.55)
            # Read a live gate, start a lead from its output and back out of the preview.
            self.point_at(bench.camera.screen(bench.point(bench.end_hole(pin_end("P5", "1A")))), .85)
            self.key(pg.K_w)
            self.wait(.75)
            self.key(pg.K_p)
            self.wait(2.4)
            assert self.app.pin_ref == "P5"
            self.key(pg.K_RIGHT)
            self.wait(.94)
            self.key(pg.K_RIGHT)
            self.wait(1.4)
            self.key(pg.K_RETURN)
            self.wait(.78)
            assert bench.pending == pin_end("P5", "1Y")
            self.window_click(WIRE_KEYS[pg.K_DOWN].center, 1.1, .38)
            assert bench.cursor.target != bench.pending
            self.key(pg.K_ESCAPE)
            self.wait(.58)
            self.key(pg.K_b)
            self.wait(1)
            self.key(pg.K_END)
            self.wait(.8)
            self.key(pg.K_RETURN)
            self.wait(1.6)
            bounds = bench.camera.crop.copy()
            for key, page in ((pg.K_LEFT, 0), (pg.K_RIGHT, 1)):
                self.key(key)
                self.wait(1.25)
                assert self.app.power_panel.page == page and bench.camera.crop == bounds
            self.key(pg.K_DOWN)
            self.wait(1.4)
            self.key(pg.K_UP)
            self.wait(.86)
            self.key(pg.K_f)
            self.wait(1.3)
            assert bench.cursor.target == hole(1, 28, TOP_PLUS)
            self.key(pg.K_ESCAPE)
            self.wait(.5)
            assert bench.layout.wires == saved and not bench.pending
        self.video.mark("Sandbox • Read the battery graph and compare packs")
        self.click(planner.TEST.center if self.app.planner else (885, 610), 1)
        assert self.app.view == "graph", self.app.error
        self.click(PLAY.center, .78)
        now = self.app.elapsed
        self.click(POINT.center, 1.85)
        assert self.app.hover_hours() == self.app.chart.series[0].runtime_h
        self.key(pg.K_TAB)
        self.wait(2.0)
        assert self.app.hover_hours() == self.app.target and self.app.elapsed == now
        self.key(pg.K_ESCAPE)
        self.wait(.65)
        self.click(PLAY.center, .64)
        self.click(SPEED.center)
        self.wait(TEST_SECONDS / 2 + 1)
        assert self.app.elapsed == TEST_SECONDS
        self.click((1105, 469), 1.05)
        assert self.app.breakdown_page == 1
        self.key(pg.K_PAGEUP)
        self.wait(.95)
        installed = self.app.supply
        self.click(PACKS.center, 1.35)
        self.key(pg.K_END)
        self.wait(2.2)
        assert self.app.pack_key == "Spektrum 3S Pro"
        self.key(pg.K_ESCAPE)
        self.wait(1.1)
        assert self.app.view == "graph" and self.app.supply == installed
        self.click((1160, 132))
        if self.app.planner:
            # Show how a close request preserves an unfinished battery board.
            self.wait(.62)
            assert self.app.view == "editor" and self.app.pending_quit_saves()
            self.app.event(pg.event.Event(pg.QUIT))
            self.wait(1.55)
            assert self.app.quit_open
            self.key(pg.K_END)
            self.wait(.85)
            self.key(pg.K_HOME)
            self.wait(.6)
            self.key(pg.K_RETURN)
            self.wait(.65)
            assert self.app.running and not self.app.quit_open and self.app.pending_quit_saves()
        self.click(planner.SAVE.center if self.app.planner else (485, 130), .95)
        assert not self.app.pending_quit_saves()
        self.video.mark("Logic board • Try NOT with enable")
        self.logic_demo()
        if self.app.planner:
            written = self.app.save_path.read_bytes()
            self.click(planner.ADD.center, .75)
            self.click(planner.HOME.center, 1.15)
            assert self.app.dialogs.panel.kind == "leave"
            self.key(pg.K_ESCAPE)
            self.wait(.7)
            assert self.app.view == "editor" and self.app.design() != self.app.clean_design
            self.click(planner.HOME.center, .9)
            prompt = self.app.dialogs.panel
            discard = next(button for button in prompt.actions if button.role == "danger")
            self.click(discard.rect.center, .13, .6)
            outgoing = self.app.transition.outgoing
            assert outgoing is not None
            self.click(discard.rect.center, .13, .05)
            assert self.app.transition.outgoing is outgoing
            assert self.app.save_path.read_bytes() == written
        else:
            self.click((1200, 130))
        assert self.app.view == "home", self.app.view
        # Reopen the same free build directly from Home. Compare the saved low and high readings.
        self.video.mark("Logic board • Compare the saved meter readings")
        self.wait(1.65)
        self.key(pg.K_l)
        self.wait(1.2)
        s = self.app.campaign.sandbox
        assert s.back_label == "< Home" and s.can_retest
        self.key(pg.K_v)
        self.wait(1.3)
        self.click((380, 34), .7)
        self.click((920, 113), 2.85)
        assert [p.reading for p in s.previews] == ["5.00 V", "0.00 V"]
        self.click((347, 413), 1.15, .45)
        assert s.mode == "recent" and s.recent_index == 1 and s.manual_reading == "5.00 V"
        self.click((930, 406), 1.9, .65)
        assert s.manual_reading == "0.00 V" and not s.circuit.disabled
        if self.app.workspace:
            self.turn_recent_pages(s)
        self.click((65, 36), .5)
        assert self.app.view == "home"
        assert self.app.home_index == 1
        self.key(pg.K_LEFT)
        self.wait(.8)
        self.key(pg.K_RETURN)
        self.wait(1.6)
        assert self.app.view == "island" and self.app.campaign.mode == "map"
        self.g = self.app.campaign
        assert not self.g.best and not self.g.bay.best

    def turn_parts_pages(self):
        """Show both parts lists changing pages and draft a preset without placing it."""
        self.key(pg.K_F2)
        self.wait(.65)
        cards = planner.ui.card_rect(0).union(planner.ui.card_rect(planner.ui.PAGE_SIZE - 1))
        turn = self.app.transition
        for key, page, direction in ((pg.K_PAGEDOWN, 1, 1), (pg.K_PAGEUP, 0, -1)):
            self.key(key)
            self.wait(.13)
            assert (self.app.library_page, turn.area, turn.direction) == (page, cards, direction)
            assert turn.outgoing.get_alpha() == 64
        self.wait(.7)
        self.window_click((184, 509), .7)
        form = self.app.dialogs.panel
        self.window_click(form.selector.rect.center, .8)
        assert form.kind == "load" and form.picker.start == 0
        for key, start, direction in ((pg.K_PAGEDOWN, PRESETS_PER_PAGE, 1), (pg.K_PAGEUP, 0, -1)):
            self.key(key)
            self.wait(.13)
            assert (form.picker.start, turn.area, turn.direction) == (start, PRESET_PAGE, direction)
            assert turn.outgoing.get_alpha() == 64
        self.app.event(pg.event.Event(pg.TEXTINPUT, text="330"))
        self.wait(.8)
        assert turn.outgoing is None and form.picker.query == "330"
        self.key(pg.K_RETURN)
        self.wait(.8)
        assert form.picker is None and form.profile.ohms == 330
        self.key(pg.K_ESCAPE)
        self.wait(.55)
        assert not self.app.dialogs.open and not self.app.board
        self.key(pg.K_F2)
        self.wait(.6)

    def turn_recent_pages(self, sandbox):
        """Save two more switch positions and compare the active rows on both pages."""
        original = sandbox.snapshot(), tuple(sandbox.tips)
        for key in (pg.K_2, pg.K_1):
            self.key(key)
            self.wait(.55)
            self.key(pg.K_b)
            self.wait(.55)
            self.key(pg.K_s)
            self.wait(.72)
            self.key(pg.K_ESCAPE)
            self.wait(.4)
        self.key(pg.K_b)
        self.wait(.85)
        assert len(sandbox.copies) > sandbox_builds.PER_PAGE and sandbox.recent_page == 0
        turn = self.app.transition
        for key, page, direction in ((pg.K_PAGEDOWN, 1, 1), (pg.K_PAGEUP, 0, -1)):
            self.key(key)
            self.wait(.13)
            assert (sandbox.recent_page, turn.area, turn.direction) == (page, sandbox_builds.COPY_LIST, direction)
            assert turn.outgoing.get_alpha() == 64
        self.wait(.7)
        self.key(pg.K_ESCAPE)
        self.wait(.47)
        for key in (pg.K_1, pg.K_2):
            self.key(key)
            self.wait(.5)
        assert (sandbox.snapshot(), tuple(sandbox.tips)) == original

    def first_stop(self):
        """Show how to get back to the tutorial from a locked stop on a new save."""
        self.key(pg.K_RIGHT)
        self.wait(1.9)
        assert self.g.focus == 1 and not self.g.entry
        self.key(pg.K_RETURN)
        self.wait(1.2)
        assert self.g.focus == 0 and not self.g.entry
        self.key(pg.K_RETURN)
        self.wait(1.5)
        assert self.g.entry and self.g.entry.label == "Tutorial"
        self.enter()

    def cross_board_probe(self, s):
        """Compare two visually identical rails, then undo the extra board."""
        before, pair = s.snapshot(), s.tips.copy()
        self.click(board_pages.ADD.center, 1, .42)
        self.click(board_pages.PREVIOUS.center, .92, .34)
        for direction, page in ((board_pages.NEXT, 1), (board_pages.PREVIOUS, 0)):
            self.click(MOVE_TIP[1].center, .54, .35)
            self.hover(board.point(s.tips[1]), .52)
            self.key(pg.K_w)
            self.wait(.54)
            held = s.manual_reading
            self.click(direction.center, .13, .38)
            turn = self.app.transition
            assert (turn.area, turn.direction) == (self.app.workspace.board_frame(), 1 if page else -1)
            assert turn.outgoing.get_alpha() == 64
            self.wait(1.22)
            target = self.app.workspace.contacts.target
            assert s.page == target[1] == page and target[2:] == pair[1][2:]
            assert s.moving_tip == 1 and s.manual_reading == held
            self.click(contact_bar.KEYS[pg.K_RETURN].center, 1.85, .4)
            assert s.tips == [pair[0], target] and s.moving_tip is None
            assert ("Floating black" in s.manual_reading) == bool(page)
            self.click(contact_bar.KEYS[pg.K_ESCAPE].center, .48, .22)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.wait(1.05)
        assert s.snapshot() == before and s.tips == pair and s.manual_reading == "5.00 V"

    def logic_demo(self):
        """Show the separate input and enable controls with a meter across OUT and ground."""
        self.click(planner.LOGIC_BOARD.center if self.app.planner else (202, 134), .8)
        s = self.app.campaign.sandbox
        assert s.can_try_example
        self.wait(1.1)
        self.click(TRY_NOT.center, 2.15, .7)
        assert s.tips == [s.pins["O1"], s.pins["-"]]
        assert s.manual_reading == "5.00 V" and s.is_lit("A1")
        if self.app.workspace:
            self.cross_board_probe(s)
            # Choose the color of the later ground jumper with the meter still attached.
            pair = s.tips.copy()
            self.key(pg.K_c)
            self.wait(1.65)
            self.key(pg.K_RIGHT)
            self.wait(1.05)
            self.key(pg.K_5)
            self.wait(1.45)
            assert s.ink == "Blue" and s.tips == pair and s.manual_reading == "5.00 V"
        self.point_at((450, 36), 1.5)
        self.click(sandbox_library.button_rect(0).center, 2.3)
        assert s.manual_reading == "0.00 V" and not s.circuit.disabled
        self.click((380, 34), .75)
        self.click((920, 113), 1.6)
        assert s.previews[0].reading == "0.00 V"
        self.key(pg.K_ESCAPE)
        self.wait(.55)
        self.key(pg.K_2)
        self.wait(2.6)
        assert "O1" in s.circuit.disabled and "Floating" in s.manual_reading
        self.key(pg.K_t)
        self.wait(2.4)
        assert s.mode == "truth" and s.truth_index == 3
        self.key(pg.K_UP)
        self.wait(2.3)
        assert s.samples[s.truth_index].reading == "0.00 V" and "O1" in s.circuit.disabled
        self.key(pg.K_RETURN)
        self.wait(1.9)
        assert s.manual_reading == "0.00 V" and not s.circuit.disabled
        pair = s.tips.copy()
        self.key(pg.K_m)
        self.wait(1.7)
        if self.app.workspace:
            self.practice_inverter(s)
        # Remove the enable wire and retest the very same holes, without lifting either probe by hand.
        for pin in ("B", "O1-"):
            self.click(board.point(s.pins[pin]), .65, .4)
        assert s.selected
        self.click(FIND_END.center, 1.1)
        first = s.located_end
        self.key(pg.K_TAB)
        self.wait(1.25)
        assert {first, s.located_end} == set(s.selected) and s.manual_reading is None
        self.click((820, 694), 1.6, .55)
        self.click(s.retest_button.center, 2.45, .6)
        assert s.tips == pair and s.probe_issue.gate.enable == "O1-"
        self.click(sandbox_library.RUN.center)
        if s.mode == "flow":
            self.wait(s.flow_duration + .85)
        assert s.alert and s.circuit.fault_hole == s.pins["O1-"]
        self.wait(2.1)
        self.click(board.point(s.pins["O1-"]), 1.35, .7)
        self.click(board.RAIL_PADS[TOP_MINUS].center, 1.95, 1.25)
        self.key(pg.K_v)
        self.wait(2.1)
        assert s.tips == pair and s.manual_reading == "0.00 V" and not s.circuit.disabled
        self.key(pg.K_1)
        self.wait(1.8)
        assert s.manual_reading == "5.00 V"
        self.click((65, 36), .55)
        assert self.app.view == "editor"
        assert self.app.file_result and self.app.file_result.label == "Logic saved"
        self.wait(1.05)

    def practice_inverter(self, s):
        """Compare a live zero with high and disconnected outputs on the practice chip."""
        original, history = s.snapshot(), len(s.past)
        self.hover(board.point(s.pins["X1"]), .12)
        self.wait(1.28)
        assert s.inspected_gate is not None and s.live.levels["O1"] == 0
        self.click(PRACTICE.center, 1.7, .45)
        assert s.mode == "sheet" and s.sheet.source == ("1", True) and not s.sheet.row.lit
        self.click((430, 496), 2.95, .46)
        assert s.sheet.row.lit
        self.click((425, 431), 2.25, .6)
        assert not s.sheet.enabled and "O1" not in s.sheet.row.levels
        self.click((942, 79), 1.8, .58)
        assert s.sheet.enabled and s.sheet.row.inputs == "1" and not s.sheet.row.lit
        self.key(pg.K_ESCAPE)
        self.wait(1.2)
        assert s.mode == "play" and (s.snapshot(), len(s.past)) == (original, history)

    def enter(self):
        if self.g.entry and self.g.entry.elapsed is None:
            self.wait(.95)
            self.click(ENTER.center)
        if self.g.travel and self.g.c.reduced_motion:
            # A still welcome waits for the player to continue.
            self.key(pg.K_RETURN)
            self.wait(.35)
        elif self.g.travel:
            self.wait(self.g.travel.duration + .1)
        if self.g.entry:
            self.wait(1)
        assert not (self.g.travel or self.g.entry)

    def resume_board(self, saved, action, *, show_map_turns=False):
        """Read the saved task card, then return to the same point through the map."""
        mode = self.g.mode
        self.click((58, 36), 1.65, .5)
        assert self.g.mode == "map"
        if show_map_turns:
            world, stop = self.g.world, self.g.focus
            self.key(pg.K_TAB)
            self.wait(.13)
            assert self.g.world == 0 and not self.g.travel
            outgoing = self.app.transition.outgoing
            assert outgoing is not None
            self.key(pg.K_LSHIFT, pg.KMOD_LSHIFT)
            self.wait(.06)
            assert self.app.transition.outgoing is outgoing
            self.key(pg.K_TAB, pg.KMOD_LSHIFT)
            self.app.event(pg.event.Event(pg.KEYUP, key=pg.K_LSHIFT, mod=0))
            self.wait(1.05)
            assert (self.g.world, self.g.focus) == (world, stop) and not self.g.travel
        self.key(pg.K_RETURN)
        self.wait(1.45)
        card = self.g.entry
        assert card and card.verb == "Resume" and saved in card.held and action in card.goal
        self.enter()
        assert self.g.mode == mode
        return card

    def resume_orbit(self):
        """Resume a checked open lead, cancel a lift, then move the same plug."""
        g = self.g
        self.video.mark("Polar orbit • Resume and move an open lead")
        self.frame_board(True)
        held = g.memory_value(g.bits)
        data = g.pins["D1"]
        wire = next(w for w in g.wires if data in w)
        for end in wire:
            self.click(board.point(end), .55)
        assert g.selected == wire
        old_source = next(h for h in wire if h != data)
        dead_end = hole(g.page, 10, 9)
        self.click(WIRE_ENDS[wire.index(old_source)].center, .95)
        assert g.moving_wire == wire and g.start == data
        self.click(board.point(dead_end), 1.2)
        open_wire = normalized_wire(data, dead_end)
        assert open_wire in g.wires and wire not in g.wires
        assert g.next_memory is None and g.missing_data == "D1"
        self.check(keyboard=True)
        self.wait(2.35)
        assert checked_contact(g) == data and g.open_repair_lead.wire == open_wire
        self.resume_board("Wiring check", "D1", show_map_turns=True)
        self.frame_board(True)
        assert checked_contact(g) == data and g.open_repair_lead.wire == open_wire
        assert not g.stage and g.memory_value(g.bits) == held == 1 and not g.start
        before_wires = g.wires.copy()
        before = g.snapshot(), g.stage, g.hints, g.drafts.path.read_bytes(), g.path.read_bytes()
        _, page, column, _ = g.pins["Q0"]
        spare = hole(page, column, 2)
        assert strip(spare) == strip(g.pins["Q0"]) and spare != old_source and spare not in g.pins.values()
        for landing in (None, spare):
            self.key(pg.K_s)
            self.wait(1.95)
            assert g.selected == open_wire and not g.start and not g.moving_wire
            assert before == (g.snapshot(), g.stage, g.hints, g.drafts.path.read_bytes(), g.path.read_bytes())
            self.click(WIRE_ENDS[open_wire.index(dead_end)].center, 1.7, .45)
            assert g.start == data and g.moving_wire == open_wire and g.memory_value(g.bits) == held
            if landing is None:
                self.key(pg.K_ESCAPE)
                self.wait(2.25)
                assert not g.start and checked_contact(g) == data and g.open_repair_lead.wire == open_wire
                assert before == (g.snapshot(), g.stage, g.hints, g.drafts.path.read_bytes(), g.path.read_bytes())
            else:
                self.click(board.point(landing), 2.35, .7)
        fixed = normalized_wire(data, spare)
        assert g.wires.keys() == (before_wires.keys() - {open_wire}) | {fixed}
        assert not g.circuit.error and g.stage == 1 and g.memory_value(g.bits) == held and not g.hints
        assert g.next_memory == {"Q1": 1, "Q0": 1}

    def resume_tag_reader(self):
        """Reopen a completed reader, then save and repair its open drive."""
        g = self.g
        score = progress(g.path)
        assert score[47] == g.best[47] == 3
        self.video.mark("Dock tag reader • Resume and repair an open read signal")
        to_map = next(button for button in g.victory_buttons() if button.label == "Map")
        self.window_click(to_map.rect.center, 1.65, .5)
        assert g.mode == "map" and g.focus == 48
        self.key(pg.K_LEFT)
        self.wait(1.1)
        assert g.focus == 47
        self.key(pg.K_RETURN)
        self.wait(1.65)
        assert g.entry and g.entry.verb == "Replay"
        self.enter()
        self.frame_board(True)
        assert g.mode == "play" and g.stage == len(g.trials) and not g.hints
        assert (g.bits["A"], g.bits["Q0"]) == (1, 1)

        self.key(pg.K_1)
        self.wait(1.2)
        self.key(pg.K_t)
        self.wait(1.35)
        assert (g.bits["A"], g.bits["Q0"]) == (0, 0)
        self.key(pg.K_1)
        self.wait(1.75)
        assert (g.bits["A"], g.bits["Q0"], g.live.actual) == (1, 0, "11")

        wire = normalized_wire(g.pins["P"], g.pins["L"])
        for end in wire:
            self.click(board.point(end), .7)
        assert g.selected == wire
        self.key(pg.K_DELETE)
        self.wait(1.85)
        assert wire not in g.wires and g.live.actual == "?1"
        saved = g.snapshot(), g.bits.copy(), g.stage
        card = self.resume_board("No L signal", "Send a read pulse")
        assert "Best 3 / 3 stars" in card.held
        assert (g.snapshot(), g.bits, g.stage) == saved and g.live.actual == "?1"
        assert progress(g.path) == score
        self.wait(1.4)

        out = g.pins["P"]
        rows = range(5) if out[3] < 5 else range(9, 4, -1)
        occupied = {h for wire in g.wires for h in wire} | set(g.pins.values())
        spare = next(h for h in (hole(out[1], out[2], row) for row in rows)
                     if h not in occupied and board.target_at(g, board.point(h))[0] == h)
        self.click(board.point(spare), 1.15, .65)
        assert g.start == spare
        self.click(board.point(g.pins["L"]), 2.75, .8)
        assert normalized_wire(spare, g.pins["L"]) in g.wires
        assert g.live.actual == "11" and g.stage == len(g.trials) and g.ready and not g.hints
        self.check()
        assert g.mode == "win" and g.rating == g.best[47] == 3 and progress(g.path) == score
        self.wait(2.35)

    def repair_radio_check(self):
        """Compare the receiver's checked decision with a one-bit practice change."""
        g = self.g
        self.video.mark("Radio check • Find why the receiver asks for a resend")
        # A message with one high bit looked right even with the check input tied low.
        self.frame_board(True)
        self.key(pg.K_1)
        self.wait(2.4)
        assert g.live.inputs == "100" and g.live.actual == "1"
        self.key(pg.K_2)
        self.wait(1.4)
        self.key(pg.K_3)
        self.wait(2.55)
        assert g.live.inputs == "111" and g.live.actual == "0" and g.live.target == "1"
        self.check(keyboard=True)
        self.wait(2.2)
        assert g.mode == "play" and not g.stage and g.marked_case.inputs == "111"
        before = self.board_state()
        self.key(pg.K_h)
        self.wait(3.4)
        visit = g.hint_visit
        assert visit and not visit.paid
        practice = visit.illustration
        assert practice.checked.inputs == "111" and not practice.checked.passed
        self.window_click(visit.controls[2].center, 2.85, .55)
        self.window_click(practice.controls[2].center, 3.6, .65)
        assert practice.checked.inputs == "111" and not practice.checked.passed
        assert practice.preview.inputs == "110" and practice.preview.actual == "0" and practice.preview.passed
        self.key(pg.K_ESCAPE)
        self.wait(1.2)
        assert self.board_state() == before

        wrong = normalized_wire(g.pins["-"], g.pins["Y2"])
        for end in wrong:
            self.click(board.point(end), .65)
        assert g.selected == wrong
        self.key(pg.K_DELETE)
        self.wait(1.35)
        assert wrong not in g.wires and g.live.actual == "?"
        for pin in ("C", "Y2"):
            self.click(board.point(g.pins[pin]), 1.1, .6)
        self.wait(2.1)
        assert g.live.inputs == "111" and g.live.actual == "1" and not g.hints and not g.stage
        # Return the data switches to the first accepted message before the scored checks.
        self.point_at((925, 42), .55)
        self.key(pg.K_2)
        self.key(pg.K_3)
        self.wait(.7)
        assert g.live.inputs == "100" and g.live.actual == "1"

    def stop(self, i):
        v = self.g.map_view
        for _ in range(28):
            if VIEWPORT.inflate(0, -106).collidepoint(v.point(i)):
                break
            dy = 1 if v.point(i)[1] < VIEWPORT.centery else -1
            self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=dy))
            self.wait(.13)
        self.click(v.point(i))
        self.enter()

    def read_story_line(self, story, *, scene_hold=0):
        """Give the whole line time to type, then leave time to read it."""
        line = story.lines[story.page]
        remaining = len(line) - story.visible_characters
        if remaining:
            # One frame of slack covers rounding to the capture's frame rate.
            self.wait(remaining / CHARACTERS_PER_SECOND + 1 / FPS)
        assert story.visible_characters == len(line)
        self.wait(max(2, len(line.split()) / STORY_WORDS_PER_SECOND, scene_hold - (self.g.time - story.since)))

    def story(self, full=False):
        while self.g.mode == "story":
            if not full:
                self.wait(2.3)
                self.key(pg.K_ESCAPE)
                self.wait(.15)
                continue
            story = self.g.story
            reread = None
            if self.g.number == 0 and story.page == 0 and not self.app.canvas.reduced_motion:
                self.wait(.52)
                assert 0 < story.visible_characters < len(story.lines[0])
                self.key(pg.K_SPACE)
                assert self.g.story is story and story.page == 0
                assert story.visible_characters == len(story.lines[0])
            elif self.g.number == 0 and story.page == 1 and not self.app.canvas.reduced_motion:
                # Present this page before showing how Back can reopen it fully revealed.
                self.read_story_line(story)
                complete = self.video.frames - 1
                self.key(pg.K_LEFT)
                self.wait(.9)
                previous = self.video.frames - 1
                assert story.page == 0 and story.visible_characters == len(story.lines[0])
                reopened = self.video.frames + 3
                self.click((story.bubble.left + 568, 542), 1 / FPS, 3 / FPS)
                assert self.video.frames == reopened + 1
                assert story.page == 1 and story.visible_characters == len(story.lines[1])
                reread = complete, previous, reopened
            scene_hold = 0
            if story.kind == "finale" and story.page == 0:
                scene_hold = 5.2  # Hold the landed ferry after the thrusters stop.
            elif self.g.number in (49, 50):
                scene_hold = 4.45  # Let Six Seven finish the four signals.
            self.read_story_line(story, scene_hold=scene_hold)
            if reread:
                complete, previous, reopened = reread
                print(f"Tutorial reread frames complete {complete}, Back {previous}, reopened {reopened}, "
                      f"new line {self.video.frames}", flush=True)
            self.key(pg.K_RETURN)
            self.wait(.15)

    def brief(self, i):
        self.story(True)
        if self.g.mode == "brief":
            bits = self.g.bits.copy()
            self.wait(2.8)
            self.click(GOAL_BUTTONS[2 if i in (27, 20) else 1].center, 2.3, .65)
            result = self.g.preview.outputs
            if i == 20:
                assert result["L1"] + result["L0"] == "01"
                # Pause at one, then let the second lighthouse take over.
                for value, held in (("01", True), ("10", False)):
                    self.key(pg.K_2)
                    self.wait(1.3)
                    self.key(pg.K_t)
                    self.wait(1.7)
                    result = self.g.preview.outputs
                    assert result["L1"] + result["L0"] == value
                    assert self.g.preview.held == held
            else:
                assert result["L"] == "1"
            if i == 27:
                self.click(GOAL_RESET.center, 1.55, .45)
                assert self.g.preview.outputs["L"] == "0"
                for key in (pg.K_2, pg.K_3):
                    self.key(key)
                    self.wait(1.6)
                assert self.g.preview.outputs["L"] == "1"
            elif i == 34:
                for key, light in ((pg.K_1, "0"), (pg.K_2, "1")):
                    self.key(key)
                    self.wait(1.85)
                    assert self.g.preview.outputs["L"] == light
            elif i == 39:
                self.key(pg.K_3)
                self.wait(2)
                assert self.g.preview.outputs["L"] == "0"
                self.key(pg.K_3)
                self.wait(1.6)
                assert self.g.preview.outputs["L"] == "1"
            assert self.g.bits == bits
            self.click(BUILD.center)
        elif self.g.mode == "lab":
            before = self.g.snapshot()
            self.wait(2.2)
            if i == 21:
                self.click(REEF_LINK.center, 3.4, .55)
                assert self.g.reef_gap
            elif i == 22:
                self.click(TIDE_WIRE.center, 3.1, .45)
                assert self.g.tide_bypass
                self.click(TIDE_BRANCH.center, 2.15, .6)
                assert not self.g.tide_bypass
                self.click((515, 403), 2.2, .5)
                assert self.g.lesson_probe == self.g.probes[1] and not self.g.measured
                self.key(pg.K_v)
                self.wait(1.6)
                assert self.g.lesson_probe == self.g.probes[0]
            elif i == 23:
                for stage, rect in enumerate(MIXER_CASES):
                    self.click(rect.center, 2.65, .45)
                    assert self.g.mixer_stage == stage and not self.g.measured
                for index, peak in enumerate(((568, 463), (658, 527)), 1):
                    self.click(peak, 1.9, .48)
                    assert self.g.lesson_probe == self.g.probes[index] and not self.g.measured
            elif i == 24:
                # Discover what a zero across the link can hide from the meter.
                demo = self.g.bridge_example
                self.video.mark("Bridge scale • Choose where to measure a load")
                self.click(BRIDGE_LOAD.center, 2.8, .4)
                left, right, current = demo.readings()
                assert round(left - right, 2) == .11 and round(current, 2) == .33
                self.click(BRIDGE_LINKS[2].center, 2.5, .5)
                left, right, current = demo.readings()
                assert round(left - right, 2) == 2.05 and not current
                self.click(BRIDGE_LINKS[1].center, 3.2, .5)
                left, right, current = demo.readings()
                assert left == right and round(current, 2) == .35
                self.click(BRIDGE_REFERENCE[1].center, 2.8, .5)
                assert demo.ground and round(demo.measure(left, right), 2) == 4.23
                self.key(pg.K_t)
                self.wait(1.8)
                assert demo.readings() == (2.5, 2.5, 0) and demo.measure(2.5, 2.5) == 2.5
                self.key(pg.K_t)
                self.key(pg.K_v)
                self.wait(1.8)
                assert demo.changed and not demo.ground and demo.measure(*demo.readings()[:2]) == 0
                self.click(BRIDGE_CENTER.center, 1.8, .4)
                assert demo.link == 2 and demo.readings()[-1] == 0
                self.key(pg.K_1)
                self.key(pg.K_t)
                self.wait(1.65)
                assert demo.readings() == (2.5, 2.5, 0) and not self.g.measured
            elif i == 25:
                self.click(AMPLIFIER.center, 2.6, .5)
                assert self.g.gain_demo and not self.g.measured
                self.key(pg.K_g)
                self.wait(2.05)
                assert not self.g.gain_demo
            assert self.g.snapshot() == before
            self.click((862, 93) if i in (21, 22) else (1048, 95))
        elif self.g.mode == "lesson":
            self.wait(2)
            if i == 0:
                demo = self.g.example
                self.click((965, 380), 1.1)
                self.key(pg.K_SPACE)
                self.wait(1.8)
                assert demo.connected(hole(0, 5, 8))
                self.key(pg.K_RIGHT)
                self.wait(2.15)
                assert demo.bridge_column == 5 and not demo.connected(hole(0, 6, 8))
                self.key(pg.K_LEFT)
                self.wait(1.4)
                self.click((679, 519), 1.1)
                assert not demo.alternate
                self.click(LESSON_NEXT.center, 1.55)
                self.click(LESSON_NEXT.center)
            elif i == 1:
                self.video.mark("Light the pier • Reverse the practice LED, then relight it")
                g = self.g
                demo = g.example
                board_before = g.snapshot(), g.past.copy(), g.hints
                self.click((905, 408), 2.25, .5)
                assert demo.alternate and demo.step == 0
                self.click(LESSON_NEXT.center, 2.5, .55)
                assert demo.alternate and demo.step == demo.last_step
                self.key(pg.K_SPACE)
                self.wait(3)
                assert not demo.alternate and demo.step == demo.last_step
                self.click(LESSON_NEXT.center)
                assert g.mode == "play" and (g.snapshot(), g.past, g.hints) == board_before
            elif i == 2:
                self.click((684, 519), 2.25, .55)
                assert self.g.example.alternate
                self.click(LESSON_SKIP.center)
            elif i == 3:
                self.click(PIER_SWITCHES[3][0].center, 1.45, .5)
                self.key(pg.K_1)
                self.wait(1.45)
                assert not self.g.example.alternate
                self.click(LESSON_SKIP.center)
            elif i == 4:
                # Isolate each buoy. The lower branch stays open when the top returns.
                demo = self.g.example
                self.click(PIER_SWITCHES[4][0].center, 2.15, .55)
                assert demo.alternate and not demo.second_open
                self.key(pg.K_2)
                self.wait(1.6)
                self.key(pg.K_1)
                self.wait(2)
                assert not demo.alternate and demo.second_open
                self.click(PIER_SWITCHES[4][1].center, 1.7)
                assert not demo.second_open
                self.click(LESSON_SKIP.center)
            elif i in (5, 6):
                self.key(pg.K_SPACE)
                self.wait(2.85)
                assert self.g.example.alternate
                self.click((684, 519), 2.2, .55)
                assert not self.g.example.alternate
                self.click(LESSON_SKIP.center)
            elif i == 26:
                # A driven zero and a missing wire both look dark. Compare
                # them with the button released, then carry a 1 across the gap.
                demo = self.g.example
                self.click(SIGNAL_BUTTON.center, 2.55, .5)
                assert demo.signal_tip and demo.result["L"] == 0
                self.click(SIGNAL_LATCH.center, 2.8, .65)
                assert demo.result["L"] == 1
                self.key(pg.K_RETURN)
                self.wait(1.3)
                self.key(pg.K_1)
                self.wait(2.45)
                assert demo.result["L"] == 0
                self.key(pg.K_RETURN)
                self.wait(2.5)
                self.key(pg.K_1)
                self.wait(2.2)
                assert demo.result["L"] is None and demo.bits["A"]
                self.click(SIGNAL_LEAD.center, 2.8, .55)
                assert demo.result["L"] == 1 and not self.g.bits["A"]
                self.click(LESSON_NEXT.center)
            elif i == 7:
                demo = self.g.example
                assert demo.result["L"] is None
                self.click(NOT_POWER.center, 2.8)
                assert demo.result["L"] == 1
                self.click(demo.controls.zoom.center, 1.9, .55)
                assert demo.controls is lesson_zoom.LARGE and demo.result["L"] == 1
                self.key(pg.K_RIGHT)
                self.wait(2.5)
                assert demo.result["L"] == 0
                self.click(lesson_zoom.point(demo, NOT_INPUT.center), 2.2)
                assert demo.result["L"] == 1
                self.click(demo.controls.zoom.center, 1.25)
                assert demo.controls is lesson_zoom.GUIDE
                assert demo.result["L"] == 1
                self.record_not_part_practice()
                self.click(LESSON_SKIP.center)
            elif i == 8:
                # The practice row and number keys operate the same two switches.
                demo = self.g.example
                self.click(PRACTICE_ROWS[2].center, 2.45)
                assert demo.table_practice and demo.result["L"] == 0
                self.key(pg.K_2)
                self.wait(2.85)
                assert demo.result["L"] == 1 and not any(self.g.bits.values())
                self.key(pg.K_UP)
                self.wait(1.85)
                assert demo.result["L"] == 0
                for _ in range(demo.step, demo.last_step):
                    self.click(LESSON_NEXT.center, .65)
                self.play_dock_inspection()
                self.click(LESSON_NEXT.center)
            elif i == 31:
                demo = self.g.example
                self.key(pg.K_1)
                self.wait(2.65)
                assert demo.result == {"L": 0, "L1": 1}
                self.click(LESSON_NEXT.center, 1.45)
                self.key(pg.K_1)
                self.wait(2.65)
                assert demo.result == {"L": 1, "L1": 0}
                self.click(LESSON_NEXT.center, 1.85)
                self.click(RELAY_ENABLE.center, 2.35)
                self.key(pg.K_1)
                self.wait(1.9)
                assert demo.result == {"L": 0, "L1": None}
                self.key(pg.K_e)
                self.wait(2.7)
                assert demo.result == {"L": 0, "L1": 1} and not self.g.bits["A"]
                self.click(LESSON_NEXT.center)
            elif i in (9, 10):
                # Compare the exact same A+B setting. OR stays high while XOR drops to zero.
                demo = self.g.example
                for j, key in enumerate((pg.K_1, pg.K_2, pg.K_3)):
                    self.key(key)
                    self.wait(2.75)
                    assert demo.result["L"] == int(i == 9 or j != 1)
                    self.click(LESSON_NEXT.center, 1.2)
                assert not any(self.g.bits.values())
                self.click(LESSON_NEXT.center)
            elif i in (*INVERTER_PAIRS, *DUAL_LAMPS, *COVE, 12, 37, 14, 28, 29, 30):
                demo = self.g.example
                before_mooring = (self.g.bits.copy(), self.g.live.levels.copy()) if i == mooring_harness.STOP else None
                if i == 15:
                    assert demo.result["L"] is None
                    self.key(pg.K_RETURN)
                    self.wait(2.7)
                    assert demo.powered and demo.result["L"] == 0
                    self.click(LESSON_NEXT.center, 1.6)
                if i == 38:
                    # A fixed input makes the different programs easy to compare.
                    self.key(pg.K_p)
                    self.wait(2.75)
                    assert demo.program == "Invert" and demo.result["L"] == 1
                    self.key(pg.K_1)
                    self.wait(2.65)
                    self.key(pg.K_p)
                    self.wait(2.65)
                    assert demo.program == "Always on" and demo.result["L"] == 1
                    self.click(LESSON_NEXT.center, 1.75)
                    assert demo.program == "Invert" and self.g.program == "Copy"
                if i == 13:
                    # Count to three, then correct 01 to 10 in the two-crate challenge.
                    for _ in range(4):
                        self.click(LESSON_NEXT.center, 2.2)
                    self.click(ONES_BIT.center, 1.2)
                    self.click(LESSON_NEXT.center, 2.45)
                    assert demo.counting.checked and not demo.counting.solved
                    self.key(pg.K_RIGHT)
                    self.wait(.85)
                    self.click(TWOS_BIT.center, 1.55)
                    self.key(pg.K_KP_ENTER)
                    self.wait(2.4)
                    assert demo.counting.solved
                    self.click(LESSON_NEXT.center, 2.4)
                    assert not demo.counting_active
                for pattern, _ in demo.exercises:
                    for j, (pin, bit) in enumerate(zip(demo.buttons, pattern, strict=True)):
                        if demo.bits[pin] != int(bit):
                            self.key((pg.K_1, pg.K_2, pg.K_3)[j])
                    self.wait(2.7)
                    assert "".join(map(str, demo.result.values())) == self.g.level.table[int(pattern, 2)]
                    if i == 14 and pattern == "101":
                        # B is selected. Changes to A must leave the output alone.
                        for _ in range(2):
                            self.key(pg.K_1)
                            self.wait(1.5)
                            assert demo.result["L"] == demo.bits["B"] == 0
                    if i == 36 and pattern == "11":
                        # EN on one branch cannot stop a call on the other.
                        self.key(pg.K_e)
                        self.wait(2.6)
                        assert demo.result == {"L1": 1, "L0": None}
                        self.key(pg.K_e)
                        self.wait(2.5)
                        assert demo.result == {"L1": 1, "L0": 0}
                    if i == 33 and pattern == "11":
                        # Hold the same high tide. A zero on the green case differs from a floating N.
                        self.key(pg.K_e)
                        self.wait(2.6)
                        assert demo.result["L"] is None
                        self.key(pg.K_e)
                        self.wait(2.65)
                        assert demo.result["L"] == 0
                    self.click(LESSON_NEXT.center, .8)
                if i == 29:
                    # The isolated guide compares an open input with a driven zero.
                    self.key(pg.K_1)
                    self.wait(2.45)
                    assert demo.result == {"L": 0, "L1": None}
                    self.key(pg.K_j)
                    self.wait(2.7)
                    assert demo.result == {"L": 0, "L1": 1}
                    assert (self.g.bits, self.g.live.levels) == before_mooring
                else:
                    assert not any(self.g.bits.values())
                self.click(LESSON_NEXT.center)
            elif i in MEMORY or i >= 46:
                demo = self.g.example
                if i == 50:
                    self.video.mark("Aurora launch • Reset a lit rocket during a storm")
                    self.click(practice_button(demo.buttons, "A").center, 1.2, .35)
                    self.click(practice_button(demo.buttons, "Tick").center, 2.6, .35)
                    assert demo.stored == "01" and demo.result["L0"] == 1 and not demo.step_matched
                for pattern, _ in demo.exercises:
                    storm_reset = i == 50 and demo.step == demo.first_exercise
                    for j, pin in enumerate(demo.buttons):
                        if int(pattern[j]) != demo.bits[pin]:
                            if i in MEMORY:
                                self.key((pg.K_1, pg.K_2)[j])
                            else:
                                self.click((640, 409 + (2*j-len(demo.buttons)+1)*26), .45)
                    incoming = "".join(str(v) for p, v in demo.result.items() if p.startswith("D"))
                    if i in MEMORY:
                        self.wait(2.5 if demo.buttons else 1.6)
                        self.key(pg.K_t)
                        self.wait(2.5 if i in SINGLE_MEMORY else 2)
                    else:
                        # Hold on the waiting D and the saved Q before sampling the Atoll lights.
                        if storm_reset:
                            assert demo.bits["B"] and demo.stored == "01" and incoming == "00"
                            assert (demo.result["L1"], demo.result["L0"]) == (0, 1)
                            self.wait(2.65)
                        else:
                            self.wait(1.55 if i < 49 else .9)
                        self.click((640, 518), 1.95, .35)
                    assert demo.stored == incoming
                    assert demo.step_matched
                    if storm_reset:
                        assert demo.before_tick == "01"
                        assert (demo.result["L1"], demo.result["L0"]) == (0, 0)
                        self.wait(1.25)
                    if i == 49 and demo.step == 0:
                        # Overshoot 01 and replay just this observation from 00.
                        self.click((640, 518), 2.1)
                        assert demo.needs_retry and demo.stored == "11"
                        self.click(LESSON_RETRY.center, 1.1, .55)
                        assert demo.stored == "00"
                        self.click((640, 518), 1.5, .35)
                        assert demo.step_matched
                    if i == 40 and demo.step == demo.last_step - 1:
                        self.video.mark("Freeze frame • Does Next change the saved bit?")
                        self.click(practice_button(demo.buttons, "A").center, 2.8, .45)
                        assert demo.step_matched
                        assert (demo.result["D0"], demo.stored, demo.result["L"]) == (1, "0", 0)
                    self.click(LESSON_NEXT.center)
                if i == 40:
                    assert demo.step == demo.last_step and not demo.clocked
                    assert (demo.result["D0"], demo.stored, demo.result["L"]) == (1, "0", 0)
                    self.wait(2.8)
                    self.click(practice_button(demo.buttons, "Tick").center, 3.6, .45)
                    assert (demo.before_tick, demo.stored, demo.result["L"]) == ("0", "1", 1)
                    self.record_freeze_part_practice()
                if i in AURORA:
                    self.wait(2.35)
                if i == 50:
                    # Compare a storm that passes before Tick with one sampled on the real board.
                    for pair in ("00", "01"):
                        self.click((640, 518), 1.75, .35)
                        assert demo.stored == pair
                    self.click((640, 435), 2.65, .5)
                    assert demo.stored == "01" and not demo.result["D1"] and not demo.result["D0"]
                    self.click((640, 435), 1.8)
                    self.click((640, 518), 2, .35)
                    assert demo.stored == "11" and not any(self.g.bits.values())
                self.click(LESSON_NEXT.center)
            else:
                self.click(LESSON_SKIP.center)
        assert self.g.mode == "play", (i, self.g.mode)

    def record_freeze_part_practice(self):
        """Show the stored result, look up its contacts, then return to the same lesson."""
        g, demo = self.g, self.g.example
        before = g.snapshot(), demo.bits.copy(), demo.step, demo.stored, tuple(g.past)
        self.video.mark("Freeze frame • Keep the last stored bit")
        self.wait(.7)
        self.key(pg.K_d)
        self.wait(1.5)
        assert g.mode == "sheet" and g.sheet_practice
        assert (g.pin_setting, g.pin_stored) == (0, 0)
        self.click(memory_sheet.FOCUSED_TICK.center, 2.1, .7)
        assert (g.pin_setting, g.pin_stored) == (0, 0)
        self.click(memory_sheet.FOCUSED_FLIP.center, 2.4, .65)
        assert (g.pin_setting, g.pin_stored) == (1, 0)
        self.click(memory_sheet.FOCUSED_TICK.center, 2.35, .65)
        assert (g.pin_setting, g.pin_stored) == (1, 1)
        self.click(memory_sheet.FOCUSED_FLIP.center, 2.45, .65)
        assert (g.pin_setting, g.pin_stored) == (0, 1)
        steps = tuple(g.pin_steps)
        self.click(memory_sheet.FULL_REFERENCE.center, 2.65, .65)
        assert not g.sheet_practice
        self.click(memory_sheet.PART_PRACTICE.center, 2.5, .65)
        assert g.sheet_practice and tuple(g.pin_steps) == steps
        self.key(pg.K_ESCAPE)
        self.wait(2.1)
        assert g.mode == "lesson"
        assert (g.snapshot(), demo.bits, demo.step, demo.stored, tuple(g.past)) == before

    def record_not_part_practice(self):
        """Compare a driven 0 with high and open enable in the isolated part sheet."""
        g, demo = self.g, self.g.example
        before = g.snapshot(), demo.bits.copy(), demo.result.copy(), demo.step, tuple(g.past)
        self.video.mark("Night watch • Compare three enable settings")
        self.wait(.7)
        self.key(pg.K_d)
        self.wait(1.5)
        assert g.mode == "sheet" and g.sheet_practice and g.sheet_module.enable == "N-"
        assert (g.pin_setting, g.pin_enable_level, g.pin_enabled) == (0, 0, True)
        self.click(not_sheet.FLIP.center, 2.45, .65)
        assert (g.pin_setting, g.pin_enable_level, g.pin_enabled) == (1, 0, True)
        self.click(not_sheet.ENABLE[1].center, 2.7, .65)
        assert (g.pin_setting, g.pin_enable_level, g.pin_enabled) == (1, 1, False)
        self.click(island_sheet.FULL_REFERENCE.center, 2.3, .65)
        assert not g.sheet_practice and g.pin_enable_level == 1
        self.click(island_sheet.PART_PRACTICE.center, 2.2, .65)
        assert g.sheet_practice and g.pin_enable_level == 1
        self.click(not_sheet.ENABLE[2].center, 2.65, .65)
        assert (g.pin_setting, g.pin_enable_level, g.pin_enabled) == (1, None, False)
        self.click(not_sheet.FLIP.center, 2.3, .65)
        assert (g.pin_setting, g.pin_enable_level, g.pin_enabled) == (0, None, False)
        self.click(not_sheet.ENABLE[0].center, 2.65, .65)
        assert (g.pin_setting, g.pin_enable_level, g.pin_enabled) == (0, 0, True)
        self.key(pg.K_ESCAPE)
        self.wait(2.1)
        assert g.mode == "lesson"
        assert (g.snapshot(), demo.bits, demo.result, demo.step, tuple(g.past)) == before

    def compare_contact(self, visit, chapter):
        """Show the actual contact beside its diagram, then return to the same clue."""
        g = self.g
        assert g.hint_visit is visit and visit.can_zoom and not visit.zoomed
        assert visit.painted_page == visit.page and STRIP_ZOOM in (r for r, _ in g.c.targets)
        before = visit.page, visit.current_line, visit.target, g.page, g.view.crop.copy(), g.view.zoom
        self.video.mark(chapter)
        self.window_click(STRIP_ZOOM.center, 4.8, .75)
        closeup = visit.zoom_view
        assert closeup and closeup.address == board.address(visit.target)
        assert visit.illustrated_page == visit.page and STRIP_ZOOM in (r for r, _ in g.c.targets)
        if closeup.other_end:
            self.window_click(ZOOM_END.center, 4.1, .65)
            assert closeup.swapped and closeup.address == board.address(closeup.other_end.target)
            assert {visit.target, closeup.other_end.target} == set(g.marked_wire)
            self.key(pg.K_TAB)
            self.wait(2.35)
            assert not closeup.swapped and closeup.address == board.address(visit.target)
        self.window_click(STRIP_ZOOM.center, 1.8, .6)
        assert g.hint_visit is visit and not visit.zoomed and visit.painted_page == visit.page
        assert before == (visit.page, visit.current_line, visit.target, g.page, g.view.crop, g.view.zoom)
        return closeup.part_map or closeup.detail

    def explain_open_probe(self):
        """Compare a known zero with the parked tip on an isolated power row."""
        g = self.g
        self.video.mark("Balance bridge • OPEN or zero?")
        before = g.snapshot(), tuple(g.tips), g.drafts.path.read_bytes(), len(g.past), g.hints
        expanded = not self.app.workspace.panels
        self.frame_board(False)
        self.key(pg.K_h)
        self.wait(3.9)
        visit = g.hint_visit
        assert visit.target == g.tips[1] and not visit.paid
        self.window_click(visit.controls[2].center, 3.1, .55)
        assert visit.illustration.signal is None
        self.key(pg.K_2)
        self.wait(3.25)
        assert visit.illustration.signal == (0, 0)
        self.window_click(visit.controls[2].center, 4.25, .55)
        detail = visit.illustration.detail
        assert visit.page == 2 and detail.box and detail.target == g.tips[1]
        enlarged = self.compare_contact(visit, "Zoom • Find the black probe on the free row")
        assert enlarged.target == g.tips[1] and enlarged.open_probe == probe_hint.PROBES[1]
        assert visit.illustration.choice == 1
        assert visit.illustration.signal == (0, 0) and g.open_tips == (1,) and g.manual_reading is None
        self.window_click(visit.controls[2].center, 1.7, .55)
        assert not g.hint_visit and not g.measured and g.manual_reading is None and g.open_tips == (1,)
        assert before == (g.snapshot(), tuple(g.tips), g.drafts.path.read_bytes(), len(g.past), g.hints)
        self.frame_board(expanded)

    def hand_meter_practice(self):
        """Try the four readings, then return to the unfinished black probe move."""
        g = self.g
        before = g.snapshot(), tuple(g.tips), g.moving_tip, g.manual_reading, g.measured, len(g.past)
        self.key(pg.K_F1)
        self.wait(2.1)
        assert g.mode == "controls" and not g.practice.tips
        self.click(probe_practice.ACTION.center, 1.8, .6)
        assert g.practice.value == 5
        self.click(probe_practice.SWAP.center, 2.3, .55)
        assert g.practice.value == -5
        for pad, expected in ((probe_practice.SPARE, None), (probe_practice.GROUND, 0)):
            self.click(probe_practice.MOVE[1].center, .85, .4)
            assert g.practice.moving == 1
            self.click(probe_practice.point(pad), 2.35, .85)
            assert g.practice.value == expected and g.practice.tips == (probe_practice.LOW, pad)
        assert g.practice.end
        self.click(probe_practice.ACTION.center, 1.45, .55)
        assert g.mode == "play"
        assert (g.snapshot(), tuple(g.tips), g.moving_tip, g.manual_reading, g.measured, len(g.past)) == before

    def bridge_practice(self):
        """See both halves of a strip while a live jumper is parked."""
        g, workspace = self.g, self.app.workspace

        def parked():
            draft = g.drafts.path
            return (g.start, workspace.contacts.target, g.snapshot(), tuple(g.past), tuple(g.future),
                    g.hints, g.stage, g.page, g.view.crop.copy(), draft.read_bytes() if draft.exists() else None)

        pending = parked()
        self.key(pg.K_F1)
        self.wait(1.9)
        assert g.mode == "controls" and not workspace.contacts.target
        sample = g.practice
        for row, pause in ((1, 1.55), (4, 1.65), (5, 2.85)):
            self.window_click(wire_practice.point(wire_practice.PADS[row]), pause, .56)
            assert bool(sample.miss) == (row == 4)
        assert sample.end and sample.start == wire_practice.PADS[1]

        self.key(pg.K_ESCAPE)
        self.wait(1.35)
        assert g.mode == "play" and parked() == pending

    def play_dock_transfer(self):
        """Try the wrong side of the same column, then move to a free hole that works."""
        from battery_quest.island import dock_transfer as transfer

        g = self.g
        assert g.mode == "dock_transfer" and g.ready and not g.unlocked(1)
        before = g.snapshot()
        repair = g.dock_transfer.repair
        first, wrong, corrected = hole(0, 6, 6), hole(0, 8, 6), hole(0, 8, 3)
        self.video.mark("First Jumper • Relight the spare lantern")
        self.wait(1.5)
        self.window_click(transfer.point(first), 1.15, .45)
        assert repair.start == first and not repair.end
        self.window_click(transfer.point(wrong), 2.3, .55)
        assert repair.end == wrong and not repair.lit
        assert not repair.outcome.short and not repair.outcome.bare_leds
        self.window_click(transfer.point(wrong), 1.1, .5)
        assert repair.start == first and not repair.end
        self.key(pg.K_h)
        self.point_at(transfer.point(wrong), 1.55)
        self.point_at(transfer.point(corrected), 1.55)
        assert g.dock_transfer.show_strip and repair.hover == corrected
        self.key(pg.K_h)
        self.window_click(transfer.point(corrected), 2.8, .55)
        assert repair.lit and not g.unlocked(1) and g.snapshot() == before
        self.window_click(transfer.ACTION.center, 1 / FPS, .55)
        assert g.mode == "win" and g.unlocked(1)

    def recover_button_feed(self):
        """Show the warning and remove the short while leaving 5 V attached."""
        g = self.g
        signal, power, red = (g.pins[pin] for pin in ("A", "PWR", "+"))
        bridge = normalized_wire(signal, power)
        feed = normalized_wire(power, red)
        before = g.wires.copy()
        self.video.mark("Night watch • Repair a short without losing button power")
        self.click(board.point(signal), .9, .5)
        self.hover(board.point(power), 2.35)
        self.click(board.point(power), 1.55, .55)
        assert bridge in g.wires and not g.circuit.short
        self.click(board.point(power), .65, .55)
        self.hover(board.point(red), 3.1)
        assert g.start == power and "short" in g.circuit.button_power_note(power, red)
        self.click(board.point(red), 2.05, .55)
        assert set(g.circuit.short_drivers) == {"+", "A"}
        self.check(keyboard=True)
        assert g.wire_marker == bridge and g.alert
        self.wait(3.1)
        self.click(REMOVE_MARKED.center, 3.1, .65)
        assert g.wires.keys() == before.keys() | {feed} and not g.circuit.short
        assert all(g.wires[wire] == color for wire, color in before.items())
        assert g.live.levels["A"] == int(g.bits["A"]) and not g.hints

    def recover_tutorial_bypass(self):
        """Follow two successive checks, then keep the two correct connections."""
        g = self.g
        self.video.mark("First Jumper • Find the path that skips the resistor")
        for first, second in (("+", "A"), ("K", "-"), ("+", "-")):
            self.click(board.point(g.pins[first]), .7, .5)
            self.click(board.point(g.pins[second]), .95, .6)
        rail = normalized_wire(g.pins["+"], g.pins["-"])
        bypass = normalized_wire(g.pins["+"], g.pins["A"])
        self.check()
        assert g.circuit.short and g.wire_marker == rail
        self.wait(1.7)
        self.key(pg.K_DELETE)
        self.wait(1.45)
        assert rail not in g.wires and not g.circuit.short and g.circuit.bare_leds == {"A"}
        self.check(keyboard=True)
        assert g.wire_marker == bypass
        self.wait(2.3)
        self.click(REMOVE_MARKED.center, 1.9, .65)
        protected = {normalized_wire(g.pins["+"], g.pins["R1"]),
                     normalized_wire(g.pins["K"], g.pins["-"])}
        assert g.wires.keys() == protected and not g.circuit.bare_leds and not g.ready

    def wire(self, i):
        g = self.g
        self.wait(.6)
        if i == 0:
            assert not g.installing and not g.wires and not g.past
            self.video.mark("First wire • Pick a contact, then connect the loose end")
            self.click(board.point(g.pins["+"]), 1.8, 1)
            assert g.start == g.pins["+"] and not g.wires and not g.past
            self.click(board.point(g.pins["R1"]), 2.1, 1.65)
            first = normalized_wire(g.pins["+"], g.pins["R1"])
            assert not g.start and list(g.wires) == [first] and len(g.past) == 1
            self.video.mark("First wire • Find and remove a crossed connection")
            # Start at the lamp so its polarity warning is visible before the mistake.
            self.click(board.point(g.pins["K"]), .9)
            self.click(board.point(g.pins["+"]), 1.45, 1.75)
            self.check()
            assert g.wire_marker and len(g.wires) == 2
            self.wait(2.1)
            self.click(WIRE_ENDS[0].center, 1.45)
            assert g.indication[0] == board.point(g.pins["+"]) and len(g.wires) == 2
            self.click((820, 694), 1.3)
            assert list(g.wires) == [first] and not g.installing
            self.recover_tutorial_bypass()
        elif i == 1 and self.app.workspace:
            # Browse the two pictures, then place both parts without a pointer.
            self.frame_board(True)
            self.key(pg.K_F3)
            self.wait(.8)
            for key in (pg.K_RIGHT, pg.K_LEFT):
                self.key(key)
                self.wait(.62)
            for j, slot in enumerate((1, 4)):
                if j:
                    self.key(pg.K_F3)
                    self.wait(.75)
                assert self.app.workspace.drawer == "parts"
                self.key(pg.K_RETURN)
                self.wait(.95)
                if not j:
                    for key in (pg.K_RIGHT, pg.K_LEFT):
                        self.key(key)
                        self.wait(.52)
                assert g.slots[j] is None and g.drop_at(g.pointer) == slot
                self.key(pg.K_RETURN)
                self.wait(.75)
                assert g.slots[j] == slot and g.mode == "play"
        elif i == 27:
            # Compare the tables, then choose the OR and AND chips from the library.
            for j, slot in ((0, 1), (2, 7), (3, 10), (4, 2)):
                self.click(board.card(g, j).center, .36)
                self.click(board.block(slot).center, .45, .49)
            self.key(pg.K_g)
            self.wait(1.7)
            self.hover(GATE_ROWS[5].center, 2.3)
            self.hover(GATE_ROWS[1].center, 2.4)
            self.key(pg.K_RETURN)
            self.click(board.block(4).center, .8, 1.4)
            self.key(pg.K_g)
            self.click(GATE_ROWS[0].center, .35, 2)
            self.click(board.block(9).center, 1.2, 1.4)
            assert g.slots == [1, 4, 7, 10, 2, 9] and not g.extra_gates
        elif i == 28:
            # Pick cards without shrinking the board, including a blocked drop and retry.
            for j, slot in enumerate((1, 4, 7, 10, 2, 9)):
                if self.app.workspace:
                    self.window_click(PARTS.center, .6 if not j else .32)
                    assert self.app.workspace.drawer == "parts"
                self.click(board.card(g, j).center, .36)
                assert g.moving == j and not (self.app.workspace and self.app.workspace.panels)
                if j == 1:
                    self.click(board.block(1).center, 1.4, .92)
                    assert g.alert and g.slots[j] is None
                self.click(board.block(slot).center, .45, 1.2 if j == 1 else .49)
                assert g.slots[j] == slot and not g.alert
        elif g.installing:
            self.click((1171, 44), .7)
        assert not g.installing
        if i and self.app.workspace:
            self.frame_board(True)
            if i == 1:
                # Inspect the cost without buying a hint or changing the score.
                self.window_click(EXTRA.center, 1.95)
                assert self.app.workspace.drawer == "tasks" and not g.hints
                self.hover(HELP_BUTTON.center, .85)
                self.key(pg.K_ESCAPE)
                self.wait(.35)
                before = g.snapshot()
                self.window_click(TOOLS.center, .9)
                self.window_click(self.app.workspace.options.center, 1.55, .45)
                assert self.app.settings_open and self.app.settings_scene is not None
                self.key(pg.K_F10)
                self.wait(.45)
                assert self.app.workspace.drawer == "tools" and g.snapshot() == before
                self.key(pg.K_ESCAPE)
                self.wait(.35)
                self.window_click(COLOR.center, 1.2)
                self.hover((603, 642), .84)
                assert g.ink == "Auto" and self.app.workspace.picker.focus == 5
                self.click((412, 642), .65)
                assert g.ink == "Auto" and not self.app.workspace.drawer
                self.video.mark("Light the pier • Compare two contacts before wiring")
                saved = g.snapshot(), g.past.copy(), g.hints
                self.click(board.point(g.pins["K"]), .65)
                self.hover(board.point(g.pins["+"]), 2.3)
                assert g.pier_preview_conflict(g.pins["+"])
                self.hover(board.point(g.pins["R1"]), 1.55)
                assert not g.pier_preview_conflict(g.pins["R1"])
                self.key(pg.K_ESCAPE)
                self.wait(.5)
                assert not g.start and (g.snapshot(), g.past, g.hints) == saved
        if i == 4:
            # Identify the first branch before wiring, then follow the other in the live view.
            port = next(j for j, m in enumerate(g.level.modules) if m.fixture == "port")
            self.hover(board.card(g, port).center, 2.2)
            assert board.lamp_at(g) == port
            self.frame_board(True)
        if i == 5:
            self.repair_half_tide_lead()
            return
        if i == 21:
            # A glowing pearl can hide the missing path. Match the drawing to the board.
            assert g.is_lit("A") and g.branch_picture[0].caption(21) == "570 Ω"
            self.hover(board.point(g.pins["U1"]), 1.45)
            self.click(board.point(g.pins["U1"]), .7)
            self.click(board.point(g.pins["T1"]), 1.8, .95)
            assert not g.circuit.error and g.branch_picture[0].caption(21) == "419.73 Ω"
            self.reef_break()
        elif i == 22:
            # Find the same bypass on the repair board. Move just the S2 end to M.
            assert math.isclose(g.reading[0], 5 / 3)
            last = dict(divider_cells(g, board.library_bottom(g)))["S1", "S2"]
            self.hover((last.centerx + 14, last.centery), 1.85)
            self.check()
            self.wait(2.1)
            self.frame_board(True)
            j = next(j for j, h in enumerate(g.wire_marker) if strip(h) == strip(g.pins["S2"]))
            self.click(WIRE_ENDS[1 - j].center, 1.2)
            assert g.marked_end == g.wire_marker[1 - j]
            self.key(pg.K_TAB)
            self.wait(1.25)
            assert g.marked_end == g.wire_marker[j]
            self.click(MOVE_MARKED[j].center, 1.45, .6)
            assert strip(g.start) == strip(g.pins["S1"])
            self.key(pg.K_ESCAPE)
            self.wait(1.05)
            assert g.marked_end == g.wire_marker[j] and math.isclose(g.reading[0], 5 / 3)
            self.click(MOVE_MARKED[j].center, 1.05, .4)
            self.click(g.view.screen(board.point(g.pins["M"])), 1.85, 1.2)
            self.wait(.65)
            assert math.isclose(g.reading[0], 1) and not g.hints
        elif i == mooring_harness.STOP:
            self.repair_mooring_feed()
        else:
            pause = .45 if i in (0, 1, 4) else .14
            # At the first Super hard stop, bypass the captain's signal on purpose.
            plan = BUILDS[i].replace("C P2", "+ P2") if i == 27 else BUILDS[i]
            if i == 1:
                # Connect both lamp legs straight to the rails, then make room for 330 Ω.
                plan = "+ A, K -"
            if i == 2:
                plan = "+ R1, R2 A, K -"
            if i == 4:
                # Both lamps glow even if a single break could extinguish them both.
                plan = "+ R1, R2 A1, K1 T1, T2 A2, K2 -"
            if i == 10:
                # The receiver initially ignores the actual check bit.
                plan = plan.replace("C Y2", "- Y2")
            if i == feeder_station.STOP:
                # Start the feeder from the request signal before the tray cutoff.
                plan = plan.replace("P L", "O L")
            if i == 26:
                # Put the resistor before the lamp and leave a long ground return.
                plan = "A R2, R1 L, K -"
            if i == 41:
                # Repeat the saved bit instead of sending it through NOT.
                plan = plan.replace("N D0", "Q0 D0")
            if i == 49:
                # Start with a self-feed that is indistinguishable on the first edge.
                plan = plan.replace("Q0 D1 L0", "Q0 L0").replace("Q1 N1 L1", "Q1 N1 L1 D1")
            if i == 50:
                # Let one branch respond to A even during a storm.
                plan = plan.replace("E P1 T1", "A P1, E T1")
            for wire in build(g.pins, plan):
                if i == 0 and wire in g.wires:
                    continue
                if i == 0 and self.app.workspace and g.pins["R2"] in wire:
                    # The guide can aim at a pin without making a connection.
                    self.frame_board(True)
                    self.window_click(EXTRA.center, 1.45, .6)
                    assert self.app.workspace.contacts.target == g.pins["R2"] and not g.start
                    before = self.video.frames
                    saved = g.snapshot(), g.past.copy(), g.hints
                    self.key(pg.K_RETURN)
                    self.wait(6 / FPS)
                    lamp = board.body(g, 1).center
                    self.click(lamp, 8 / FPS, 4 / FPS)
                    miss = self.video.frames - 1
                    assert g.start == g.pins["R2"] and g.alert and "part body" in g.message
                    self.key(pg.K_ESCAPE)
                    canceled = self.video.frames
                    self.wait(11 / FPS, cursor=self.visible(lamp))
                    assert not g.start and g.input_message == "Wire canceled. Your parts and wires are unchanged."
                    assert (g.snapshot(), g.past, g.hints) == saved
                    self.key(pg.K_j)
                    self.wait(3 / FPS)
                    assert self.app.workspace.contacts.target == g.pins["R2"]
                    self.key(pg.K_RETURN)
                    self.wait(3 / FPS)
                    self.key(pg.K_j)
                    self.wait(8 / FPS)
                    assert self.video.frames - before == 43
                    assert self.app.workspace.contacts.target == g.pins["A"] and g.start == g.pins["R2"]
                    print(f"Tutorial wire cancel frames miss {miss}, Escape {canceled}", flush=True)
                    assert wire not in g.wires
                    self.video.mark("First Jumper • Finish the loose wire before Check")
                    self.window_click(PRIMARY.center, 2.8, .55)
                    assert g.mode == "play" and g.check_paused and g.start == g.pins["R2"]
                    assert "other end" in g.message and (g.snapshot(), g.past, g.hints) == saved
                    assert self.app.workspace.contacts.target == g.pins["A"]
                    self.key(pg.K_RETURN)
                    self.wait(1.1)
                    self.key(pg.K_ESCAPE)
                    self.wait(1)
                    assert wire in g.wires
                    continue
                if i == 1 and self.app.workspace and g.pins["+"] in wire:
                    # Jump between pins, then step along the top rail. The
                    # dashed feed is only a preview until the second Enter.
                    self.click(contact_bar.AIM[pg.K_w].center, 1, .4)
                    assert self.app.workspace.contacts.target == g.pins["A"]
                    self.click(contact_bar.KEYS[pg.K_RETURN].center, .6, .25)
                    for _ in range(2):
                        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_TAB, mod=pg.KMOD_SHIFT))
                        self.wait(.63)
                    assert self.app.workspace.contacts.target == g.pins["+"] and not g.wires
                    self.bridge_practice()
                    # The task sheet moves aside and remembers both ends.
                    self.key(pg.K_F4)
                    self.wait(1.45)
                    assert self.app.workspace.drawer == "tasks" and not g.hints
                    self.window_click(RESUME_AIM.center, .85, .4)
                    assert g.start == g.pins["A"] and self.app.workspace.contacts.target == g.pins["+"]
                    assert not g.wires and not self.app.workspace.drawer
                    for key in (pg.K_RIGHT, pg.K_LEFT):
                        self.click(contact_bar.KEYS[key].center, .37, .15)
                    self.click(contact_bar.KEYS[pg.K_RETURN].center, .75, .30)
                    assert wire in g.wires and g.mode == "play"
                    self.click(contact_bar.KEYS[pg.K_ESCAPE].center, .25, .10)
                    continue
                if i == 3 and g.pins["K"] in wire:
                    # Route the bridge through two holes in one spare strip.
                    for h in (g.pins["K"], hole(0, 16, 8), hole(0, 16, 5), g.pins["R1"]):
                        self.click(board.point(h), .57, .32)
                    assert wire not in g.wires and g.circuit.nodes["K"] == g.circuit.nodes["R1"]
                    continue
                if i == 7 and g.pins["N"] in wire:
                    # Power the gate before asking the moon to follow it.
                    continue
                if i == 7 and g.pins["PWR"] in wire:
                    self.recover_button_feed()
                    continue
                if i == 8 and any(g.pins[p] in wire for p in ("P1", "P2")):
                    # Try both inputs on the practice copy before connecting either one.
                    continue
                if i == 40 and g.pins["D0"] in wire:
                    continue
                if i == 42 and g.pins["V"] in wire:
                    # Demonstrate a blocked clock before supplying the controller.
                    continue
                if i == 43 and g.pins["D1"] in wire:
                    continue
                if i == 48 and g.pins["D0"] in wire:
                    continue
                if i == 15 and g.pins["G"] in wire:
                    continue
                if i == 16 and any(g.pins[p] in wire for p in ("I", "J")):
                    continue
                if i == 13 and (g.pins["L0"] in wire or g.pins["L1"] in wire):
                    # Connect the two outputs last, in the wrong order first.
                    continue
                if i == 37 and g.pins["H1"] in wire:
                    continue
                if i == 34 and g.pins["C+"] in wire:
                    # Leave the watcher's supply for last. A and B share another button bank.
                    continue
                if i == 32 and g.pins["N1"] in wire:
                    # Bypass OR on the last jumper, after both chips have power.
                    continue
                if i == 31 and g.pins["F-"] in wire:
                    # A high enable disables only the second inverter. Keep the first gate running.
                    self.click(board.point(g.pins["F-"]), .55)
                    self.click(board.point(g.pins["+"]), 1.6, 1.7)
                    continue
                if i == 25 and g.pins["4"] in wire:
                    # A blue rail is 0 V. Let the panel flag it before fitting the negative supply.
                    self.click(board.point(g.pins["4"]), .6)
                    self.click(board.point(g.pins["-"]), 2.2, .6)
                    assert g.amplifier.negative == "-" and not g.amplifier.following
                    self.click((55, 642), .75)
                    self.click(board.point(g.pins["Z"]), .6)
                    self.click(AMP_CELLS[1].center, 1.6, .6)
                    self.click(g.view.screen(board.point(g.pins["4"])), 1.5, 1)
                    self.click((830, 694), .6)
                    assert g.amplifier.negative == "Z" and wire in g.wires
                    continue
                if i == 26 and g.pins["PWR"] in wire:
                    # The lock can hold A down while the unpowered button still shows ?.
                    self.click((983, 532), .55)
                    self.hover(board.body(g, 0).center, 2.1)
                    assert g.bits["A"] and g.live.actual == "?" and not g.is_lit("L")
                    self.video.mark("First signal • Find the unwired power pin")
                    before, clue = g.wires.copy(), g.input_message
                    self.frame_board(True)
                    self.window_click(TOOLS.center, 1.45)
                    self.window_click(self.app.workspace.tidy_control.center, 3.9, .7)
                    assert g.wires != before and g.bits["A"] and g.live.actual == "?"
                    assert g.power_aim == g.pins["PWR"] and g.input_message == clue
                    original = g.snapshot(), len(g.past)
                    self.click(FIND_POWER.center, 1.4, .65)
                    assert self.app.workspace.contacts.target == g.pins["PWR"] and not g.start
                    self.key(pg.K_RETURN)
                    self.wait(1.2)
                    self.click(FIND_SUPPLY.center, 1.7, .65)
                    assert g.start == g.pins["PWR"] and self.app.workspace.contacts.target == g.pins["+"]
                    assert (g.snapshot(), len(g.past)) == original and not g.is_lit("L")
                    self.key(pg.K_RETURN)
                    self.wait(1.1)
                    assert wire in g.wires and len(g.past) == original[1] + 1
                    self.key(pg.K_ESCAPE)
                    self.wait(.45)
                    continue
                if i == 7 and g.pins["N-"] in wire:
                    # Let the viewer see the unlit gate before connecting its enable lead.
                    j = next(j for j, m in enumerate(g.level.modules) if m.enable)
                    self.hover(board.point(g.pins["N-"]), .13)
                    self.wait(2.07)
                    assert g.inspected_gate == j and g.inspect_pin == "N-" and "N" not in g.live.levels
                    # Keep the loose ground lead and locate the fourth pad from its card.
                    self.click(board.point(g.pins["-"]), .78)
                    self.click(board.card(g, j).center, 1.4, .95)
                    assert g.start == g.pins["-"] and g.view.framed == j
                    self.click(g.view.screen(board.point(g.pins["N-"])), 1.56, 1.2)
                    assert wire in g.wires and g.live.levels["N"] == 1
                    self.click((830, 694), .4)
                    continue
                for h in wire:
                    lead = .15 if i <= 4 else .07
                    if i == 1 and g.start and g.pins["-"] in wire:
                        assert pier_links(g.circuit, g.start, h).conflict
                        lead = 2
                    if i == 2 and g.start and g.pins["-"] in wire:
                        self.video.mark("Optical link • Compare the proposed path with 320 Ω")
                        assert safe_passage_preview(g.wiring_circuit, g.start, h) == 100
                        lead = 2.3
                    if i == 0 and g.start:
                        if g.start == g.pins["-"]:
                            # Preview a short on the return wire, then finish safely at K.
                            self.hover(board.point(g.pins["+"]), 2.6)
                            assert g.dock.next_step().conflict == "+" and not g.circuit.short and wire not in g.wires
                        lead = 1.4
                    self.click(board.point(h), pause, lead)
                assert wire in g.wires, (i, wire, g.message)
                if i == 0:
                    self.wait(.8)
            if i == 1:
                self.wait(1.2)
                self.check()
                assert g.circuit.bare_leds and g.pins["K"] in g.wire_marker
                self.wait(2.3)
                self.compare_lamp_paths()
                # Keep K connected and move just the marked ground end onto the resistor.
                self.click(MOVE_MARKED[g.wire_marker.index(g.pins["-"])].center, 1.55, .8)
                assert g.moving_wire and g.start == g.pins["K"]
                assert pier_links(g.wiring_circuit, g.start, g.pins["R1"]).preview == 1
                self.click(board.point(g.pins["R1"]), 1.5, 1.9)
                assert sum(pier_links(g.circuit).joined) == 2
                self.click(board.point(g.pins["R2"]), .55, .55)
                self.click(board.point(g.pins["-"]), .65, 1.25)
                assert g.can_explore_paths and g.is_lit("A")
                self.inspect_bridge()
                self.inspect_shared_row()
            elif i == 2:
                # The optical emitter can shine while its drive exceeds the target.
                self.wait(1.3)
                self.check()
                self.wait(2.3)
                assert g.first_path and g.pins["A"] in g.wire_marker
                self.resume_board("Drive too high · 31.00 mA", "Missing 220 Ω")
                assert g.first_path and g.pins["A"] in g.wire_marker
                assert optical_bench.reading(g.circuit)[0] == "Drive too high"
                self.wait(1.3)
                self.try_optical_parallel()
                self.video.mark("Optical link • Compare the beam before and after repair")
                saved = g.snapshot(), g.past.copy(), g.wire_marker, g.hints
                self.key(pg.K_h)
                self.wait(4.85)
                visit = g.hint_visit
                assert not visit.paid and visit.page == 0 and "100 Ω" in visit.current_line
                for page, pause in ((1, 4.55), (2, 4.65)):
                    self.key(pg.K_RETURN)
                    self.wait(pause)
                    assert visit.painted_page == page
                assert "while an end is open" in visit.current_line
                self.key(pg.K_ESCAPE)
                self.wait(.95)
                assert g.hint_visit is None and (g.snapshot(), g.past, g.wire_marker, g.hints) == saved
                self.click(MOVE_MARKED[g.wire_marker.index(g.pins["A"])].center, 1.55, .65)
                self.click(board.point(g.pins["S1"]), 1.6, 1.1)
                assert g.series_gap == ("S2", "A") and not g.is_lit("A")
                assert optical_bench.reading(g.circuit)[0] == "No beam"
                self.click(board.point(g.pins["S2"]), .75)
                self.click((1176, 569), 1.25, .65)
                assert g.start == g.pins["S2"] and g.view.zoom > 1
                self.click(g.view.screen(board.point(g.pins["A"])), 1.6, .85)
                self.click((830, 694), .5)
                assert not g.series_gap and g.can_explore_paths and not g.hints
                assert optical_bench.reading(g.circuit)[0] == "On target"
            elif i == 4:
                self.separate_buoys()
                self.try_shared_buoy_resistors()
            elif i == 6:
                self.wait(1.05)
                self.key(pg.K_b)
                assert g.mode == "paths" and g.preview.current.caption(6, g.preview.opened) == "680 Ω"
                self.wait(3.4)
                self.click(RESTORE.center, 2.4)
                self.key(pg.K_ESCAPE)
            elif i == 7:
                self.check()
                assert g.circuit.open_gate_path(g.live) == ("N", "L") and not g.is_lit("L")
                self.wait(2.1)
                self.click(g.case_wire_button.center, 1.45, .65)
                assert g.start == g.pins["L"] and g.lamp_gap == ("N", "L")
                self.click(g.case_wire_button.center, 1.2)
                assert g.start == g.pins["L"] and g.view.zoom > 1
                self.click(g.view.screen(board.point(g.pins["N"])), 1.05, .9)
                self.click((830, 694), 1.45)
                assert g.is_lit("L") and not g.circuit.error
                self.recover_night_watch_enable()
            elif i == 8:
                self.compare_gate_inputs()
                self.video.mark("Two keys • Connect one input at a time")
                self.click(board.point(g.pins["A"]), .65)
                self.click(board.point(g.pins["P1"]), 1.6, .8)
                self.click((983, 532), .85)
                chip = next(j for j, m in enumerate(g.level.modules) if m.op == "AND")
                self.hover(board.point(g.pins["P2"]), .42)
                self.wait(3.1)
                assert g.inspected_gate == chip and g.inspect_pin == "P2" and g.live.levels["P1"] == 1
                assert g.circuit.floating_input == "P2" and "P" not in g.live.levels
                self.click(board.point(g.pins["B"]), .63)
                self.click(board.point(g.pins["P2"]), 1.3, .9)
                assert g.live.levels["P2"] == g.live.levels["P"] == 0
                self.compare_button_outputs()
            elif i == 13:
                self.repair_cargo()
            elif i == 15:
                # Carry ground from the rail and use its readout to find the correct header.
                self.check()
                self.wait(2.25)
                assert g.circuit.controller_fault == ("G", "-")
                self.trace_nano_pin("G")
                self.click(board.point(g.pins["-"]), .8)
                self.find_nano("G", zoom=True)
                assert g.start == g.pins["-"]
                self.click(g.view.screen(board.point(g.pins["G"])), 1.8, 1.2)
                assert g.live.levels["E"] == 0
                self.click((828, 694), .55)
            elif i == 16:
                # A quiet 00 hides a crossed request and stop. Restore only the last two leads.
                for pin in ("A", "J", "B", "I"):
                    self.click(board.point(g.pins[pin]), .55, .45)
                self.check()
                self.wait(2.5)
                assert g.marked_case.pin == "I" and g.live.actual == "0"
                self.click((640, 692), 2.1)
                assert g.live.actual == "1"
                self.trace_nano_pin("I")
                self.find_nano("I")
                self.find_nano("J")
                self.key(pg.K_ESCAPE)
                for _ in range(2):
                    self.click((55, 641), .9)
                for pin in ("A", "I", "B", "J"):
                    self.click(board.point(g.pins[pin]), .6, .45)
                assert g.live.actual == "0"
                if g.bits["B"]:
                    self.click((1059, 532), .7)
            elif i == 26:
                assert g.bits["A"] and g.live.actual == "1" and g.is_lit("L")
                self.wait(1.3)
                self.recover_first_signal_power()
            elif i == 27:
                self.repair_ferry()
            elif i == 31:
                self.check()
                self.wait(2.85)
                assert g.live.actual == "1?" and g.rail_move == (g.pins["+"], g.pins["-"])
                # Recover from lifting the gate end. Leave the live circuit intact until Enter.
                initial = g.snapshot(), len(g.past)
                marker = g.wire_marker
                self.click(g.input_rect(0).center, 1.8, .55)
                assert g.wire_marker == marker and g.input_message and g.live.actual == "1?"
                assert (g.snapshot(), len(g.past)) == initial
                self.click(MOVE_MARKED[g.wire_marker.index(g.pins["F-"])].center, 2.4, .65)
                assert g.wrong_supply_end and g.move_destination is None
                self.click(OTHER_END.center, 1.8, .55)
                assert g.start == g.pins["F-"]
                self.click(FIND_MOVE.center, 2.35, .65)
                assert self.app.workspace.contacts.target == g.pins["-"]
                assert (g.snapshot(), len(g.past)) == initial and g.live.actual == "1?"
                self.key(pg.K_RETURN)
                self.wait(1.9)
                assert len(g.past) == initial[1] + 1
                assert not self.app.workspace.contacts.target
                assert g.live.actual == "10" and g.live.levels["F"] == 0
            elif i == 32:
                self.repair_berth()
            elif i == 34:
                # A held button has no signal until its supply is connected.
                self.click((1138, 532), 1.4)
                assert g.bits["C"] and "C" not in g.live.levels
                self.check()
                self.wait(2.4)
                assert g.marked_hole == g.pins["C+"]
                self.click(board.point(g.pins["C+"]), .85, .85)
                self.click(board.point(g.pins["+"]), 1.6, 1.2)
                assert g.is_lit("L")
                for key, lit in ((pg.K_1, False), (pg.K_2, True), (pg.K_3, False)):
                    self.hover((490, 64), .15)
                    self.key(key)
                    self.wait(1.75)
                    assert g.is_lit("L") == lit
            elif i == 37:
                # One voter accidentally wins. Find the AND that was skipped, then reconnect it.
                for pin in ("C", "H1"):
                    self.click(board.point(g.pins[pin]), .6, .6)
                self.click((1138, 532), 1.4)
                self.check()
                self.wait(2.45)
                assert g.marked_hole == g.pins["P"] and g.is_lit("L") and sum(g.bits.values()) == 1
                gate, rect = grove_cells(g)[0]
                self.hover(rect.center, 1.8)
                assert board.signal_at(g, g.pointer) == (gate, "P")
                self.key(pg.K_ESCAPE)
                self.click((55, 641), .95)
                for pin in ("P", "H1"):
                    self.click(board.point(g.pins[pin]), .75, .65)
                self.wait(1.2)
                assert not g.is_lit("L") and not g.hints
            elif i == 39:
                # Stop takes priority over a clear stage. Show both on the real board.
                for j, lit in ((0, False), (1, False), (2, False), (1, True)):
                    self.click((983 + j * 76, 532), 1.6)
                    assert g.is_lit("L") == lit
                self.find_nano("P", zoom=True)
                self.click((828, 694), .5)
            elif i == 40:
                # Q0 still holds zero while D0 is open. Find the input without dropping A.
                self.check()
                self.wait(2.2)
                assert g.next_memory is None and g.marked_hole == g.pins["D0"]
                self.find_checked_pin()
                self.key(pg.K_ESCAPE)
                self.click(board.point(g.pins["A"]), .8)
                self.find_memory("D0", zoom=True)
                assert g.start == g.pins["A"]
                self.click(g.view.screen(board.point(g.pins["D0"])), 1.7, 1.05)
                assert g.next_memory == {"Q0": 0}
                self.click((829, 694), .55)
            elif i == 41:
                self.repair_backbeat()
            elif i == 42:
                self.frame_board(True)
                self.click((1141, 532), 2.2, .55)
                assert g.tick_at is None and g.repair_socket == g.pins["V"] and not g.bits["Q0"]
                self.click(g.case_wire_button.center, 1.05, .75)
                assert g.start == g.pins["V"]
                self.click(board.point(g.pins["+"]), 1.45, 1.2)
                assert g.next_memory == {"Q0": 0} and not g.hints
                assert not self.app.workspace or not self.app.workspace.panels
            elif i == 43:
                self.compare_memory_pair()
                # Two chips accidentally sample A. Correct only the second wire and keep the stored pair.
                for pin in ("A", "D1"):
                    self.click(board.point(g.pins[pin]), .6, .6)
                self.click((983, 532), 1.3)
                self.click((1141, 532), 2.6)
                assert g.missed_tick and g.memory_value(g.bits) == 3 and not g.stage and not pair_window(g)
                self.click((52, 641), .7)
                self.click(board.point(g.pins["B"]), .65)
                self.find_memory("D1", zoom=True)
                _, page, col, row = g.pins["D1"]
                spare = hole(page, col, 0 if row < 5 else 9)
                self.click(g.view.screen(board.point(spare)), 1.4, .8)
                assert pair_window(g) and g.memory_value(g.bits) == 3 and not g.hints
                self.click((829, 694), .55)
            elif i == 48:
                # Grounding D0 leaves the SOS off despite a high signal from the Nano.
                self.click(board.point(g.pins["-"]), .4)
                self.click(board.point(g.pins["D0"]), .75)
                self.click((983, 532), .8)
                self.hover((1141, 532), .65)
                assert g.tick_key_target and g.live.levels["E"] == 1
                self.key(pg.K_t)
                self.wait(2.5)
                assert g.missed_tick and g.circuit.unused_output == "E" and not g.stage
                self.click(g.trace_tick_button.center, 2.1)
                assert g.marked_hole == g.pins["E"]
                self.key(pg.K_ESCAPE)
                self.click((52, 641), .65)
                assert g.next_memory is None
                self.click(board.point(g.pins["E"]), .8, .6)
                self.click(board.point(g.pins["D0"]), 1.15, .55)
                assert g.next_memory == {"Q0": 1} and not g.hints
            elif i == 49:
                self.repair_orbit()
            elif i == 50:
                self.repair_launch()
        if i == 10:
            self.repair_radio_check()
        if i == feeder_station.STOP:
            self.repair_sample_feeder()
        if g.level.programmable:
            # A reaches I, but Copy gives the opposite of the requested sign.
            self.check()
            assert g.circuit.program_fault and g.marked_case.pin == "E"
            self.wait(2)
            self.click((847, 36), 2.65, .35)
            assert g.mode == "sheet" and g.sheet_module.is_controller and g.live.actual == "0"
            self.key(pg.K_ESCAPE)
            self.wait(.4)
            self.key(pg.K_p)
            self.wait(2.2)
            self.hover(PROGRAM_ROWS[1].center, 2.6)
            self.key(pg.K_RETURN)
            self.wait(2)
            assert g.program == "Invert" and g.is_lit("L")
            self.click((847, 36), 1.95, .35)
            assert g.mode == "sheet" and g.live.actual == "1"
            self.key(pg.K_ESCAPE)
            self.wait(.35)
        assert not g.circuit.error, (i, g.circuit.error)
        if i == 4:
            self.hover((1120, 342), 2.2)
            assert g.level.modules[board.lamp_at(g)].fixture == "starboard"
            assert g.is_lit("A1") and g.is_lit("A2")
        if i in (5, 22, 24, 25):
            self.wait(1.55)
        if i == 23:
            # Put the source and the actual meter on one voltage scale for a full cycle.
            self.hover(board.card(g, 0).center, 4.15)
            assert g.comparing_wave and not g.measured
            self.hover((450, 62), .5)
        self.wait(.65)

    def play_dock_inspection(self):
        """Make a useful test, fit a wrong replacement, then verify the repair."""
        g = self.g
        before = g.snapshot(), g.example, g.example.step, g.bits.copy()
        self.video.mark("Dock inspection • Compare the two doors")
        self.window_click(dock_inspection.entry_rect(g.example).center, 3.2, .55)
        assert g.mode == "dock_inspection"
        panel = g.inspection
        self.window_click(dock_inspection.ACTION.center, 2.1, .5)
        assert panel.stage == "inspect" and "00" in panel.tests
        self.key(pg.K_a)
        self.wait(2.3)
        assert panel.bits == 2 and not panel.feedback
        self.window_click(dock_inspection.ACTION.center, 3.2, .55)
        assert panel.stage == "repair" and panel.difference[0].inputs == "10"
        self.video.mark("Dock inspection • Verify the replacement")
        self.window_click(dock_inspection.FITS[1].center, 1.6, .55)
        self.window_click(dock_inspection.ACTION.center, 3.2, .55)
        assert [row.passed for row in panel.verified] == [True, False, False, True]
        self.video.mark("Dock inspection • Follow a failed row to the live doors")
        rejected, difference = panel.verified, panel.difference
        self.window_click((220, 394), 2.7, .55)
        assert panel.show_results and panel.bits == 1 and panel.verified is rejected
        self.key(pg.K_v)
        self.wait(3.25)
        assert not panel.show_results and panel.bits == 1
        assert rejected[panel.bits].actual == "1" and panel.circuits["AND"].rows[panel.bits].actual == "0"
        self.key(pg.K_v)
        self.wait(1.8)
        assert panel.show_results and panel.verified is rejected and panel.difference is difference
        self.key(pg.K_1)
        self.wait(1.65)
        assert not panel.verified
        self.window_click(dock_inspection.ACTION.center, 3.4, .55)
        assert panel.stage == "complete" and all(row.passed for row in panel.verified)
        self.video.mark("Dock inspection • Try the repaired doors")
        verified = panel.verified
        self.window_click(dock_inspection.VIEW.center, 2.4, .55)
        assert not panel.show_results and panel.bits == 1
        assert verified[panel.bits].actual == "0"
        self.key(pg.K_a)
        self.wait(2.6)
        assert panel.bits == 3 and verified[panel.bits].actual == "1"
        self.key(pg.K_v)
        self.wait(1.7)
        assert panel.show_results and panel.verified is verified
        self.window_click(dock_inspection.BACK.center, 1.2, .55)
        assert g.mode == "lesson" and before == (g.snapshot(), g.example, g.example.step, g.bits)

    def compare_gate_inputs(self):
        """Follow the character from two open contacts to a working example and back."""
        g = self.g
        self.video.mark("Two keys • What does the question mark mean?")
        self.check()
        self.wait(1.9)
        assert g.circuit.floating_input == "P1"
        before = g.snapshot(), g.bits.copy(), g.stage, g.hints, g.past[:], g.drafts.path.read_bytes()
        self.click(EXPLAIN.center, 4, .65)
        visit = g.hint_visit
        assert visit and not visit.paid and visit.target == g.pins["P1"]
        self.window_click(visit.controls[2].center, 3.8, .55)
        practice = visit.illustration
        assert isinstance(practice, open_hint.OpenPractice) and practice.values == (None, None)
        assert (practice.bit, practice.other_bit, practice.output) == (None, None, None)
        self.window_click(open_hint.OPTIONS[2].center, 3.4, .6)
        assert practice.bit == 1 and practice.other_bit is None and practice.output is None
        self.video.mark("Two keys • Try 0 and 1 on the second input")
        self.window_click(open_hint.TRY_OTHER.center, 3.8, .7)
        assert (practice.bit, practice.other_bit, practice.output) == (1, 0, 0)
        self.window_click(open_hint.OTHER_CHOICES[2].center, 3.8, .6)
        assert (practice.bit, practice.other_bit, practice.output) == (1, 1, 1)
        self.window_click(visit.controls[2].center, 3.8, .55)
        pins = self.compare_contact(visit, "Zoom • Compare the real AND gate with the copy")
        assert pins.pin == "P1" and all(pins.readings[p] is None for p in ("P1", "P2", "P"))
        assert (practice.bit, practice.other_bit, practice.output) == (1, 1, 1)
        self.window_click(visit.controls[2].center, 1.3, .55)
        assert not g.hint_visit and g.circuit.floating_input == "P1"
        assert before == (g.snapshot(), g.bits, g.stage, g.hints, g.past, g.drafts.path.read_bytes())

    def compare_button_outputs(self):
        """See both possible disagreements, then repair the real lead."""
        g = self.g
        original = g.snapshot(), g.bits.copy(), g.stage, g.hints
        ends = g.pins["A"], g.pins["B"]
        self.video.mark("Two keys • Why outputs stay apart")
        for end in ends:
            self.click(board.point(end), .82, .55)
        self.check()
        self.wait(1.5)
        assert g.circuit.short and g.wire_marker == normalized_wire(*ends)
        before = g.snapshot(), g.bits.copy(), g.past[:], g.drafts.path.read_bytes()
        self.click(EXPLAIN.center, 3.9, .6)
        visit = g.hint_visit
        assert visit and visit.target in ends and not visit.paid
        self.window_click(visit.controls[2].center, 3.7, .55)
        pair = visit.illustration.signals
        assert pair.pins == ("A", "B") and pair.bits == (1, 0)
        self.window_click(pair.contacts[0].center, 2.9, .5)
        assert pair.bits == (0, 0)
        self.window_click(pair.controls[1].center, 3.2, .5)
        assert pair.bits == (0, 1) and pair.seen == {(0, 1), (1, 0)}
        self.window_click(pair.contacts[0].center, 3.1, .5)
        assert pair.bits == (1, 1)
        self.window_click(visit.controls[2].center, 3.7, .55)
        assert visit.page == 2
        self.window_click(visit.controls[2].center, 1.3, .55)
        assert not g.hint_visit and g.circuit.short
        assert before == (g.snapshot(), g.bits, g.past, g.drafts.path.read_bytes())
        self.click((820, 694), 2.3, .75)
        assert not g.circuit.short and g.short_result.title == "Conflict cleared"
        assert original == (g.snapshot(), g.bits, g.stage, g.hints)

    def compare_lamp_paths(self):
        """Try the bypass and both working orders before repairing the actual pier light."""
        g = self.g
        self.video.mark("Light the pier • Which path protects the lamp?")
        before = g.snapshot(), g.wire_marker, g.past[:], g.drafts.path.read_bytes()
        self.click(EXPLAIN.center, 4, .6)
        visit = g.hint_visit
        assert visit and not visit.paid and visit.illustration.protection
        self.window_click(visit.controls[2].center, 3.8, .55)
        assert visit.page == 1
        for i, row in enumerate(lamp_hint.SERIES_PATHS):
            self.window_click(row.center, 3.6, .5)
            assert visit.illustration.selection == i
        self.window_click(visit.controls[2].center, 4.4, .55)
        assert visit.page == 2 and visit.target == g.pins["K"]
        lamp = self.compare_contact(visit, "Zoom • Match the pier light to its + and − legs")
        assert lamp.pin == "K" and lamp.holes == {p: g.pins[p] for p in ("A", "K")}
        assert visit.illustration.selection == 2 and g.circuit.bare_leds
        self.window_click(visit.controls[2].center, 1.3, .55)
        assert not g.hint_visit and not g.hints and g.circuit.bare_leds
        assert before == (g.snapshot(), g.wire_marker, g.past, g.drafts.path.read_bytes())

    def repair_half_tide_lead(self):
        """Compare a rail and unused strip before moving the meter lead to the divider."""
        g = self.g
        meter = next(i for i, part in enumerate(g.level.modules) if part.pins == ("M",))
        body = g.view.screen(board.body(g, meter).center)
        saved = g.snapshot()
        self.video.mark("Half Tide • Find the meter input and move its lead")
        self.hover(body, 1.8)
        self.click(body, 1, .35)
        assert g.moving == meter and g.start is None and not g.wires
        self.key(pg.K_ESCAPE)
        self.wait(1)
        assert g.moving is None and g.snapshot() == saved

        self.key(pg.K_m)
        self.wait(.65)
        self.click(board.RAIL_PADS[LOWER_MINUS].center, 1.5, .4)
        assert g.red_open and g.manual_reading is None
        self.key(pg.K_BACKSPACE)
        self.wait(.5)
        self.click(board.RAIL_PADS[TOP_MINUS].center, .7, .5)
        self.click(board.RAIL_PADS[TOP_PLUS].center, 1.8, .6)
        assert g.manual_reading[0] == -5
        self.key(pg.K_m)
        self.wait(.55)
        assert g.tips is None

        for a, b in (("+", "R1"), ("R2", "T1"), ("T2", "-"), ("M", "+")):
            self.click(board.point(g.pins[a]), .35)
            self.click(board.point(g.pins[b]), .5, .43)
        meter_pin, rail = g.pins["M"], g.pins["+"]
        wire = normalized_wire(meter_pin, rail)
        assert len(g.wires) == 4 and wire in g.wires and g.reading[0] == 5
        self.check()
        assert g.checked_tide_lead and g.mode == "play" and 5 not in g.best
        self.wait(2)
        before = g.snapshot(), g.message
        rail_end = WIRE_ENDS[wire.index(rail)].center
        self.key(pg.K_s)
        self.wait(1.35)
        assert g.selected == wire and g.moving_wire is None
        self.click(rail_end, 1.35, .5)
        assert g.moving_wire == wire and g.moving_end == rail and g.start == meter_pin
        self.key(pg.K_ESCAPE)
        self.wait(1.2)
        assert (g.snapshot(), g.message) == before and g.reading[0] == 5
        self.key(pg.K_s)
        self.wait(.45)
        self.click(rail_end, .55)
        assert g.moving_wire == wire and g.moving_end == rail

        # The matching column across the trench is a separate, unpowered strip.
        _, page, col, row = meter_pin
        empty = hole(page, col, 7 if row < 5 else 2)
        other_wires = set(g.wires) - {wire}
        self.click(g.view.screen(board.point(empty)), 1.55, .6)
        open_wire = normalized_wire(meter_pin, empty)
        assert set(g.wires) == other_wires | {open_wire} and g.reading is None
        self.check()
        assert g.mode == "play" and g.checked_tide_lead.wire == open_wire and "unused strip" in g.message
        self.wait(1.8)
        self.key(pg.K_s)
        self.wait(1)
        assert g.selected == open_wire and g.moving_wire is None and g.start is None
        self.click(WIRE_ENDS[open_wire.index(empty)].center, 1.15, .45)
        assert g.moving_wire == open_wire and g.moving_end == empty and g.start == meter_pin

        _, page, col, row = g.pins["R2"]
        start = row // 5 * 5
        midpoint = next(hole(page, col, r) for r in range(start, start + 5)
                        if hole(page, col, r) not in g.pins.values())
        self.click(g.view.screen(board.point(midpoint)), 2.35, .9)
        assert (g.ready and g.reading[0] == 2.5 and not g.hints
                and set(g.wires) == other_wires | {normalized_wire(meter_pin, midpoint)})

    def inspect_bridge(self):
        """Trace a single jumper across the power rows, then relight the pier."""
        g = self.g
        original = g.snapshot()
        ends = (hole(0, 14, TOP_PLUS), hole(0, 14, TOP_MINUS))
        self.video.mark("Light the pier • Which rows meet?")
        for h in ends:
            self.click(board.point(h), .82, .75)
        self.check()
        self.wait(1.8)
        assert g.circuit.short and g.wire_marker == normalized_wire(*ends)
        before = g.snapshot(), g.past[:], g.drafts.path.read_bytes()
        self.click(EXPLAIN.center, 4.2, .6)
        visit = g.hint_visit
        assert visit and visit.target in ends and not visit.paid
        self.window_click(visit.controls[2].center, 3.7, .55)
        practice = visit.illustration
        assert practice.closeup and practice.joined
        self.window_click(practice.contacts[0].center, 2.9, .5)
        assert practice.joined and not practice.found
        self.window_click(practice.contacts[1].center, 3.2, .5)
        assert not practice.joined and practice.found == {1}
        self.window_click(short_hint.CONTROLS[2].center, 2.9, .5)
        assert practice.found == {1, 2}
        self.window_click(visit.controls[2].center, 4.3, .6)
        detail = visit.illustration.closeup
        assert visit.page == 2 and detail.box and detail.ends == ends
        enlarged = self.compare_contact(visit, "Zoom • Trace both ends of the pier jumper")
        assert practice.choice == 2
        assert enlarged.ends == ends and enlarged.ends[enlarged.focus] == visit.target
        assert enlarged.color == board.wire_color(g, g.wire_marker) and g.circuit.short
        self.window_click(visit.controls[2].center, 1.3, .6)
        assert not g.hint_visit and not g.hints and g.circuit.short
        assert before == (g.snapshot(), g.past, g.drafts.path.read_bytes())
        self.click((820, 694), 2.1, .85)
        assert g.snapshot() == original and g.is_lit("A")

    def recover_first_signal_power(self):
        """Compare two nearby holes, then keep the original plug at the button."""
        g = self.g
        self.frame_board(True)
        self.video.mark("First signal • Move the existing power lead")
        pin, supply = g.pins["PWR"], g.pins["+"]
        original = normalized_wire(pin, supply)
        before_wires = g.wires.copy()
        route = board.paths(g)[original]
        midpoints = (((a[0] + b[0]) // 2, (a[1] + b[1]) // 2) for a, b in pairwise(route))
        select = next(point for point in midpoints if board.target_at(g, point) == (None, original))
        self.click(g.view.screen(select), .9, .55)
        assert g.selected == original
        self.click(WIRE_ENDS[original.index(supply)].center, .9, .55)
        empty, rail = hole(0, 20, 0), hole(0, 20, TOP_PLUS)
        self.click(g.view.screen(board.point(empty)), 1.65, .7)
        dangling = normalized_wire(pin, empty)
        assert dangling in g.wires and not g.is_lit("L") and g.live.actual == "?" and g.bits["A"]

        self.check(keyboard=True)
        self.wait(2.55)
        assert g.checked_repair_lead.wire == dangling and not g.stage and not g.hints
        saved = g.snapshot(), g.past.copy(), g.drafts.path.read_bytes()
        self.key(pg.K_s)
        self.wait(1.3)
        assert g.selected == dangling and not g.moving_wire
        end = WIRE_ENDS[dangling.index(empty)].center
        self.click(end, 1.3, .55)
        assert g.moving_end == empty and g.start == pin
        self.key(pg.K_ESCAPE)
        self.wait(1.25)
        assert not g.moving_wire and g.checked_repair_lead.wire == dangling
        assert saved == (g.snapshot(), g.past, g.drafts.path.read_bytes())

        self.click(g.case_wire_button.center, .85, .55)
        assert g.selected == dangling and not g.moving_wire
        self.click(end, .95, .5)
        assert g.moving_end == empty and g.start == pin and rail != supply
        self.click(g.view.screen(board.point(rail)), 2.25, .85)
        repaired = normalized_wire(pin, rail)
        before_wires[repaired] = before_wires.pop(original)
        assert g.wires == before_wires
        assert g.live.actual == "1" and g.is_lit("L") and not g.hints

    def recover_night_watch_enable(self):
        """Move the loose enable end while leaving the gate's end seated."""
        g = self.g
        self.frame_board(True)
        self.video.mark("Night watch • Recover an enable lead on an empty strip")
        pin, ground = g.pins["N-"], g.pins["-"]
        original = normalized_wire(pin, ground)
        route = board.paths(g)[original]
        midpoints = (((a[0] + b[0]) // 2, (a[1] + b[1]) // 2) for a, b in pairwise(route))
        select = next(point for point in midpoints if board.target_at(g, point) == (None, original))
        count = len(g.wires)
        empty = hole(0, 29, 0)
        self.click(g.view.screen(select), .95, .55)
        assert g.selected == original
        self.click(WIRE_ENDS[original.index(ground)].center, 1.1, .55)
        self.click(g.view.screen(board.point(empty)), 1.45, .75)
        dangling = normalized_wire(pin, empty)
        assert dangling in g.wires and len(g.wires) == count and not g.is_lit("L")
        self.check(keyboard=True)
        self.wait(2.55)
        assert g.checked_repair_lead.wire == dangling and not g.stage and not g.hints
        point, _, cue = g.indication
        saved = g.snapshot(), g.past.copy(), g.drafts.path.read_bytes()

        self.key(pg.K_s)
        self.wait(1.55)
        assert g.selected == dangling and not g.moving_wire
        move = WIRE_ENDS[dangling.index(empty)].center
        self.click(move, 1.6, .65)
        assert g.moving_end == empty and g.start == pin and g.move_destination is None
        self.key(pg.K_ESCAPE)
        self.wait(1.35)
        assert not g.moving_wire and g.checked_repair_lead.wire == dangling
        assert (g.indication[0], g.indication[2]) == (point, cue)
        assert saved == (g.snapshot(), g.past, g.drafts.path.read_bytes())

        self.key(pg.K_s)
        self.wait(.8)
        self.click(move, 1.1, .4)
        safe = hole(0, 12, TOP_MINUS)
        self.click(g.view.screen(board.point(safe)), 2.05, .75)
        assert not g.circuit.error and g.is_lit("L") and len(g.wires) == count
        assert dangling not in g.wires and normalized_wire(pin, safe) in g.wires and not g.hints

    def try_optical_parallel(self):
        """Try a second path and compare its breaks before making a one-path repair."""
        g = self.g
        original = g.snapshot()
        self.video.mark("Optical link • What stays lit when a path opens?")
        for left, right in (("R1", "S1"), ("R2", "S2")):
            for pin in (left, right):
                self.click(g.view.screen(board.point(g.pins[pin])), .62, .65)
        self.check()
        self.wait(2.55)
        drive = optical_bench.reading(g.circuit)
        assert g.checked_optical_parallel and round(drive[1], 2) == 45.09 and g.is_lit("A")
        assert 2 not in g.best and not g.hints
        before = g.snapshot(), g.past.copy(), g.indication, g.drafts.path.read_bytes()

        self.click(EXPLORE.center, 2.25, .55)
        comparison = g.preview
        assert g.mode == "paths" and not comparison.opened
        self.key(pg.K_1)
        self.wait(2.65)
        assert comparison.current.caption(2, comparison.opened) == "220 Ω"
        assert comparison.goal.caption(2, comparison.opened) == "No path"
        self.key(pg.K_r)
        self.wait(.65)
        self.key(pg.K_2)
        self.wait(2.65)
        assert comparison.current.caption(2, comparison.opened) == "100 Ω"
        assert comparison.goal.caption(2, comparison.opened) == "No path"
        self.key(pg.K_ESCAPE)
        self.wait(1.15)
        assert g.mode == "play" and g.checked_optical_parallel and not g.hints
        assert before == (g.snapshot(), g.past, g.indication, g.drafts.path.read_bytes())

        for _ in range(2):
            self.key(pg.K_z, pg.KMOD_CTRL)
            self.wait(.65)
        assert g.snapshot() == original and round(optical_bench.reading(g.circuit)[1], 2) == 31.00
        self.check()
        self.wait(1.1)
        assert g.first_path and g.pins["A"] in g.wire_marker

    def try_drawbridge_copy(self):
        """Test the checked bypass, then repair the original without carrying over the copy."""
        g = self.g
        original = g.snapshot()
        ends = g.pins["+"], g.pins["S2"]
        bypass = normalized_wire(*ends)
        self.video.mark("Drawbridge • Test why the lamp stays on")
        for end in ends:
            self.click(g.view.screen(board.point(end)), .75, .6)
        assert not g.switch_open and g.is_lit("A") and bypass in g.wires
        self.check()
        self.wait(2.2)
        assert g.marked_wire == bypass and g.switch_pause and not g.stage and 3 not in g.best
        checked = g.snapshot(), g.switch_open, g.stage, g.hints, g.marked_wire, g.drafts.path.read_bytes()

        self.click(EXPLAIN.center, 2.65, .55)
        visit = g.hint_visit
        assert visit and not visit.paid and visit.illustration.copies
        copy = visit.illustration
        assert not copy.shown_open and "A" in copy.copies[False].lit
        self.window_click(bridge_hint.PRACTICE_SWITCH.center, 3.25, .6)
        assert copy.shown_open and "A" in copy.copies[True].lit and not g.switch_open
        self.key(pg.K_ESCAPE)
        self.wait(1.35)
        assert g.hint_visit is None and g.switch_pause
        assert checked == (g.snapshot(), g.switch_open, g.stage, g.hints, g.marked_wire, g.drafts.path.read_bytes())

        self.click(REMOVE_MARKED.center, 1.6, .65)
        assert g.snapshot() == original and g.is_lit("A") and not g.circuit.error

    def inspect_shared_row(self):
        """Two wires can meet through a column even though their plugs are apart."""
        g = self.g
        original = g.snapshot()
        self.video.mark("Light the pier • Can two wires meet under the holes?")
        negative = hole(0, 1, TOP_MINUS)
        for h in (hole(0, 2, TOP_PLUS), hole(0, 10, 0), hole(0, 10, 4), negative):
            self.click(board.point(h), .8, .6)
        self.check()
        self.wait(2.05)
        if checked_contact(g) != negative:
            self.key(pg.K_TAB)
            self.wait(1.65)
        assert g.circuit.short and checked_contact(g) == negative
        before = g.snapshot(), g.past[:], g.drafts.path.read_bytes()
        self.click(EXPLAIN.center, 3.75, .75)
        visit = g.hint_visit
        assert visit and not visit.paid and visit.target == negative
        self.window_click(visit.controls[2].center, 3.6, .6)
        practice = visit.illustration
        assert practice.power_rows and practice.row_detail and practice.joined
        self.window_click(practice.contacts[1].center, 2.75, .65)
        assert not practice.joined and practice.found == {1}
        self.window_click(practice.contacts[2].center, 3.15, .65)
        assert not practice.joined and practice.found == {1, 2}
        self.window_click(visit.controls[2].center, 3.6, .55)
        row = self.compare_contact(visit, "Zoom • Follow the blue row across the gaps")
        assert row.target == negative and row.columns == practice.row_detail.columns
        self.window_click(visit.controls[2].center, 1.3, .55)
        assert before == (g.snapshot(), g.past, g.drafts.path.read_bytes())
        for _ in range(2):
            self.click((55, 641), 1.35, .55)
            assert g.is_lit("A") and not g.circuit.short
        assert g.snapshot() == original and not g.hints

    def repair_mooring_feed(self):
        """Find a setting that exposes the crossed ramp feed, then move one end."""
        g = self.g
        self.video.mark("Mooring repair • Trace the loading ramp interlock")
        assert len(g.wires) == 14 and not g.stage
        wires = g.wires.copy()
        score = g.path.read_bytes()
        matching = next(row for row in g.circuit.rows if row.inputs in ("10", "01") and row.passed)
        keys = (pg.K_1, pg.K_2)
        tied = matching.inputs.index("1")

        self.point_at((490, 64), .15)
        for key, now, goal in zip(keys, g.live.inputs, matching.inputs, strict=True):
            if now != goal:
                self.key(key)
                self.wait(.65)
        self.wait(2.1)
        assert g.live.inputs == matching.inputs and g.live.actual == "10"
        self.check()
        self.wait(2.3)
        reading = g.mooring_reading
        assert reading.agrees and not g.wire_marker and not g.stage and g.number not in g.best
        assert g.wires == wires and g.path.read_bytes() == score

        self.key(keys[1 - tied])
        self.wait(2.1)
        assert g.live.inputs == "11" and g.live.actual == "00"
        self.check()
        self.wait(2.35)
        reading = mooring_harness.trace(g.circuit, g.live)
        assert reading == g.mooring_reading and (reading.warning, reading.ramp_input) == (0, 1)
        assert g.wire_marker == reading.wire and g.marked_end == reading.loose and not g.stage

        self.frame_board(True)
        self.click(MOVE_MARKED[reading.wire.index(reading.loose)].center, 1.6, .6)
        fixed = g.start
        assert g.moving_wire == reading.wire and strip(fixed) == strip(g.pins["N1"])
        destination = g.pins["P"]
        self.click(g.view.screen(board.point(destination)), 2.2, 1.0)
        replacement = normalized_wire(fixed, destination)
        assert g.wires.keys() == (wires.keys() - {reading.wire}) | {replacement}
        # The pointer can open a chip diagram in the rendered run and hide the relay cards.
        assert g.circuit.signal_source(g.circuit.nodes["N1"]) == "P"
        assert g.live.actual == "01" and all(row.passed for row in g.circuit.rows) and not g.hints
        assert len(g.wires) == 14 and g.path.read_bytes() == score

    def board_state(self):
        """Practice must leave the player's circuit, readings, history and saved work intact."""
        g = self.g
        return (g.snapshot(), g.bits.copy(), g.stage, g.hints, g.past[:], g.future[:], g.page,
                g.view.crop.copy(), g.marked_case, g.live.levels.copy(), g.drafts.path.read_bytes())

    def trace_nano_pin(self, pin):
        """Compare two real header positions, then match the marked socket to the close-up."""
        g = self.g
        before = self.board_state()
        if pin == "G":
            self.video.mark("Boot camp • Which pin is the way back?")
            other, readings = "V", {"V": 1, "G": None}
        else:
            self.video.mark("Greenhouse pump • Catch a dry run and trace the crossed input")
            assert g.marked_case.inputs == g.live.inputs == "01"
            assert g.circuit.signal_source(g.circuit.nodes["I"]) == "B"
            assert pump_status(g.live.actual, g.bits["B"]) == "Dry run"
            other, readings = "J", {"E": 1, "J": 0, "I": 1}
        self.click(EXPLAIN.center, 3.8, .8)
        visit = g.hint_visit
        assert visit and not visit.paid and visit.target == g.pins[pin]
        self.window_click(visit.controls[2].center, 3.5, .6)
        practice = visit.illustration
        assert isinstance(practice, nano_hint.NanoPractice) and practice.pin == pin
        for name, reaction in ((other, "?"), (pin, "bulb")):
            index = practice.pins.index(name)
            self.window_click(practice.contacts[index].center, 3.55, .7)
            assert practice.choice == index and visit.reaction.mark == reaction
        self.window_click(visit.controls[2].center, 3.4, .6)
        title = "Find the missing ground" if pin == "G" else "Follow B to the crossed input"
        view = self.compare_contact(visit, f"Zoom • {title}")
        assert view.pin == pin and view.readings == readings
        self.window_click(visit.controls[2].center, 1.55, .55)
        assert not g.hint_visit and checked_contact(g) == g.pins[pin]
        assert self.board_state() == before

    def compare_nano(self):
        """Keep the pump running while the student tries faults on the practice controller."""
        g = self.g
        before = self.board_state()
        assert g.live.inputs == "10" and g.is_lit("L")
        self.video.mark("Greenhouse pump • Try a dry tank on the practice controller")
        self.hover(g.view.screen(board.point(g.pins["I"])), .55)
        self.wait(1.6)
        assert PRACTICE in (r for r, _ in g.c.targets)
        self.click(PRACTICE.center, 3.6, .8)
        assert g.mode == "sheet" and g.sheet_module.op == "MASK" and g.pin_setting == 2
        top = practice_area(g.level).top + 64
        self.window_click(nano_sheet.card(top, "J").center, 3.8, .7)
        assert g.pin_setting == 3 and g.live.levels["E"] == 1 and g.is_lit("L")
        self.window_click(nano_sheet.copy_button(top).center, 2.6, .65)
        assert g.pin_setting == 2

        self.video.mark("Nano pin map • Is zero the same as no signal?")
        self.point_at(nano_lab.OPEN.center, .85)
        self.key(pg.K_n)
        self.wait(3.7)
        lab = g.nano_lab
        assert g.mode == "nano_lab" and lab.mounted and not lab.practice
        self.window_click(nano_lab.TRY.center, 3.6, .7)
        assert lab.practice and lab.readings(g)["E"] == 1
        for pin, value in (("J", 0), ("G", None), ("G", 0)):
            self.window_click(nano_lab.CARDS[pin].center, 3.7, .75)
            assert lab.readings(g)["E"] == value and g.is_lit("L")
        assert lab.finished
        self.window_click(nano_lab.BOARD.center, 3.1, .6)
        assert not lab.practice and lab.readings(g)["E"] == 1
        self.window_click(nano_lab.BACK.center, 1.9, .5)
        assert g.mode == "sheet" and g.pin_setting == 2
        self.key(pg.K_ESCAPE)
        self.wait(1.4)
        assert g.mode == "play" and self.board_state() == before

    def find_checked_pin(self):
        """Lose the checked mark, find it and try a Tick on the guide's separate chip."""
        g = self.g
        target = g.pins["D0"]
        before = self.board_state()
        self.video.mark("Freeze frame • Find the missing pin")
        self.frame_board(True)
        self.hover((55, 572), .8)
        for _ in range(4):
            self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=1))
            self.wait(.28)
        assert marked_contact(g) == target and checked_contact(g) is None
        zoom = g.view.zoom
        self.wait(1.25)
        self.window_click(TASKS.center, 2.1, .55)
        self.click(EXPLAIN.center, 2.3, .85)
        assert checked_contact(g) == target and not g.start and not g.hint_visit and g.view.zoom == zoom
        crop = g.view.crop.copy()
        self.video.mark("Freeze frame • Test a copy with the guide")
        self.click(EXPLAIN.center, 3.9, .85)
        visit = g.hint_visit
        assert visit and not visit.paid and visit.target == target
        self.window_click(visit.controls[2].center, 3.25, .5)
        assert visit.page == 1
        practice = visit.illustration
        self.window_click(capture_hint.TICK.center, 3.2, .6)
        assert practice.history[-1].action == "Paused" and practice.saved == 0
        for button in (capture_hint.CHOICES[2], capture_hint.TICK, capture_hint.CHOICES[1]):
            self.window_click(button.center, 3.1, .55)
        assert (practice.data, practice.saved) == (0, 1)
        self.video.mark("Freeze frame • Which move changed the saved bit?")
        history = practice.history[:]
        self.window_click(capture_display.REVIEW.center, 3.2, .7)
        assert practice.review == 4 and history[4].action == "Set 0"
        column = capture_display.COLUMN
        self.window_click(column.move(3 * column.width, 0).center, 3.65, .65)
        assert practice.review == 3 and history[3].action == "Tick" and practice.history == history
        self.window_click(visit.controls[2].center, 3.6, .6)
        pins = self.compare_contact(visit, "Zoom • What did the real chip keep?")
        assert pins.pin == "D0" and pins.readings == {"D0": None, "Q0": 0}
        self.window_click(visit.controls[2].center, 1.45, .5)
        assert not g.hint_visit and g.view.crop == crop and checked_contact(g) == target
        self.video.mark("Freeze frame • Return to the real chip")
        self.click((829, 694), 1.25, .6)
        assert g.view.crop == board.BOARD and self.board_state() == before

    def compare_memory_pair(self):
        """A ready input waits for its neighbor in the game's shared Tick exercise."""
        g = self.g
        self.video.mark("Duet • Can one chip save a bit while the other waits?")
        self.key(pg.K_t)
        self.wait(2.65)
        assert g.next_memory is None and checked_contact(g) == g.pins["D1"]
        before = self.board_state()
        self.click(EXPLAIN.center, 3.8, .7)
        visit = g.hint_visit
        assert visit and not visit.paid and visit.target == g.pins["D1"]
        self.window_click(visit.controls[2].center, 3.6, .6)
        practice = visit.illustration
        left, right = practice.cells
        assert (left.data, right.data) == (None, 0)
        self.window_click(capture_pair.BUTTONS[5].center, 3.2, .65)
        self.window_click(capture_hint.TICK.center, 3.5, .6)
        assert right.data == 1 and right.history[-1].action == "Paused"
        assert (left.saved, right.saved) == (0, 0)
        self.window_click(capture_pair.BUTTONS[1].center, 3.2, .65)
        self.window_click(capture_hint.TICK.center, 3.6, .7)
        assert (left.saved, right.saved) == (0, 1)
        self.window_click(visit.controls[2].center, 3.45, .65)
        pins = self.compare_contact(visit, "Zoom • Read both chips before repairing D1")
        assert pins.pin == "D1" and pins.readings == {"D1": None, "Q1": 0, "D0": 0, "Q0": 0}
        self.window_click(visit.controls[2].center, 1.65, .6)
        assert not g.hint_visit and self.board_state() == before
        self.key(pg.K_ESCAPE)
        self.wait(.8)

    def find_memory(self, pin, *, zoom=False):
        """Use the card's input or stored value to trace the corresponding wire."""
        g = self.g
        i = next(j for j, part in enumerate(g.level.modules) if pin in part.pins)
        column = dict(board.memory_columns(g, i))[i]
        position = column.centerx, column.centery + (-9 if pin.startswith("D") else 9)
        self.hover(position, 1.55)
        assert board.memory_at(g, g.pointer) == (i, pin)
        if zoom:
            self.click(position, 1.45)
            assert g.view.framed == i

    def find_nano(self, pin, *, zoom=False):
        """Trace a live controller reading to its actual pad or downstream gate."""
        i, cell = next((i, rect) for i, name, rect in nano_cells(self.g) if name == pin)
        self.hover(cell.center, 1.4)
        assert board.signal_at(self.g, self.g.pointer) == (i, pin)
        if zoom:
            self.click(cell.center, 2.15)
            assert self.g.view.framed == i

    def repair_cargo(self):
        """A quiet 00 row can hide crossed leads. Recreate the failing row before rewiring."""
        g = self.g
        for pin in ("X", "L1", "P", "L0"):
            self.click(board.point(g.pins[pin]), .52, .52)
        self.check()
        self.wait(2.95)
        assert "swapped" in g.marked_case.advice and g.live.actual == "00"
        self.click((58, 36), .7)
        self.key(pg.K_RETURN)
        self.wait(1.6)
        assert g.entry and "Last test" in g.entry.held and "L1 was 1" in g.entry.held
        self.enter()
        assert g.marked_case and g.live.actual == "00"
        self.key(pg.K_i)
        self.wait(2.35)
        twos, ones = lamp_paths(g)
        self.hover(twos.reading.center, 2)
        assert g.live.actual == "10" and twos.source[1] == "X" and ones.source[1] == "P"
        self.frame_board(True)
        self.key(pg.K_s)
        self.wait(2.05)
        assert g.selected and g.pins["L1"] in g.selected
        self.key((pg.K_LEFT, pg.K_RIGHT)[g.selected.index(g.pins["L1"])])
        self.wait(2.25)
        assert g.swap_offer and g.live.actual == "10"
        assert not self.app.workspace or not self.app.workspace.panels
        self.hover(g.case_wire_button.center, 1.7)
        self.key(pg.K_s)
        self.wait(2.2)
        assert g.live.actual == "01" and not g.hints
        self.hover(ones.picture.center, 1.65)

    def repair_berth(self):
        """Catch a wrong source even though the two readings agree, then finish the wire up close."""
        g = self.g
        for pin in ("A", "N1"):
            self.click(board.point(g.pins[pin]), .7, .45)
        self.check()
        self.wait(2.55)
        _, (i, cell) = cells = relay_cells(g)
        pos = relay_columns(g.level.modules[i], cell)[0], cell.centery
        assert g.alert and relay_link(g, cells) is None and g.live.levels["O"] == g.live.levels["N1"] == 0
        self.hover(pos, 2.15)
        assert board.signal_at(g, pos) == (i, "N1")
        self.key(pg.K_ESCAPE)
        self.click((54, 640), 1.25)
        self.click(board.point(g.pins["O"]), .8, .65)
        self.click(pos, 1.6, .75)
        assert (g.view.framed, g.start) == (i, g.pins["O"])
        self.click(g.view.screen(board.point(g.pins["N1"])), 1.55, 1.1)
        self.click((830, 694), .6)
        self.hover(pos, 1.7)
        assert relay_link(g, cells) == "N1" and g.is_lit("L") and not g.hints

    def repair_sample_feeder(self):
        """Keep a request on while checking and fixing the full-tray cutoff."""
        g = self.g
        self.video.mark("Sample feeder • Stop a feeder that runs with a full tray")
        self.frame_board(False)
        self.point_at((932, 390), .32)
        self.key(pg.K_1)
        self.wait(1.55)
        assert (g.live.inputs, g.live.actual) == ("100", "1")
        self.key(pg.K_3)
        self.wait(1.8)
        assert (g.live.inputs, g.live.actual, g.live.target) == ("101", "1", "0")
        self.check(keyboard=True)
        self.wait(2.5)
        assert g.mode == "play" and g.alert and not g.stage
        assert (g.live.inputs, g.live.actual) == ("101", "1")

        lamp, request, cutoff = (g.pins[pin] for pin in ("L", "O", "P"))
        wrong = normalized_wire(lamp, request)
        rating = g.rating
        for end in wrong:
            self.click(board.point(end), .55, .35)
        assert g.selected == wrong
        self.key(pg.K_DELETE)
        self.wait(1.3)
        assert wrong not in g.wires and g.live.actual == "?"

        _, page, column, row = cutoff
        spare = hole(page, column, 0 if row < 5 else 9)
        assert spare != cutoff and strip(spare) == strip(cutoff)
        for end in (lamp, spare):
            self.click(board.point(end), .7, .5)
        assert normalized_wire(lamp, spare) in g.wires
        assert (g.live.inputs, g.live.actual) == ("101", "0")
        self.point_at((932, 390), 2.5)
        self.key(pg.K_3)
        self.wait(2.5)
        assert (g.live.inputs, g.live.actual) == ("100", "1")
        assert g.rating == rating and not g.hints and not g.stage
        self.key(pg.K_1)
        self.wait(.45)
        assert g.live.inputs == "000"

    def repair_backbeat(self):
        """Show why copying the saved bit never alternates the lamp."""
        g = self.g
        data, saved, output = (g.pins[pin] for pin in ("D0", "Q0", "N"))
        bypass = normalized_wire(data, saved)
        self.video.mark("Backbeat • Find the wire that keeps the same bit")
        self.frame_board(False)
        self.key(pg.K_t)
        self.wait(2.35)
        assert g.missed_tick and g.bits["Q0"] == g.live.levels["D0"] == 0 and not g.stage
        self.check(keyboard=True)
        assert g.wire_marker == bypass and g.marked_hole == data and g.circuit.memory_bypass
        self.wait(2.2)
        before = g.snapshot(), g.wires.copy(), g.bits.copy()
        self.key(pg.K_h)
        self.wait(4.2)
        visit = g.hint_visit
        assert visit and not visit.paid and visit.target == data and "back to D0" in visit.current_line
        self.key(pg.K_ESCAPE)
        self.wait(.8)
        assert not g.hint_visit and (g.snapshot(), g.wires, g.bits) == before

        self.click(MOVE_MARKED[bypass.index(saved)].center, 1.1, .55)
        assert g.start == data and g.moving_wire == bypass
        self.click(board.point(output), 1.8, .85)
        assert normalized_wire(data, output) in g.wires and g.next_memory == {"Q0": 1}
        self.click((56, 642), .48, 1.05)
        self.hover((56, 642), .85)
        assert (g.snapshot(), g.wires, g.bits) == before and g.next_memory == {"Q0": 0}

        self.check(keyboard=True)
        assert g.wire_marker == bypass
        self.click(MOVE_MARKED[bypass.index(saved)].center, .95, .45)
        _, page, column, row = output
        spare = hole(page, column, 0 if row < 5 else 9)
        assert spare != output and strip(spare) == strip(output) and g.start == data
        self.click(board.point(spare), 2.35, .9)
        alternate = normalized_wire(data, spare)
        assert set(g.wires) == before[1].keys() - {bypass} | {alternate}
        assert g.bits == before[2] and g.next_memory == {"Q0": 1} and not g.stage and not g.hints

    def separate_buoys(self):
        """Break both arrangements in the preview, then split the player's real loop."""
        g = self.g
        self.check()
        assert g.alert and g.can_explore_paths and g.is_lit("A1") and g.is_lit("A2")
        self.wait(2.5)
        self.video.mark("Twin buoys • Test a shared loop and separate paths")
        before = g.snapshot(), tuple(g.past), g.wire_marker, g.hints, g.drafts.path.read_bytes()
        self.key(pg.K_h)
        self.wait(4.5)
        visit = g.hint_visit
        assert visit and not visit.paid and "Both buoys light on one loop" in visit.current_line
        for page, line in ((1, "other buoy lit"), (2, "Try a break [B]")):
            self.key(pg.K_RETURN)
            self.wait(4.2)
            assert visit.painted_page == page and line in visit.current_line
        self.key(pg.K_ESCAPE)
        self.wait(.85)
        assert not g.hint_visit
        self.click(EXPLORE.center, 2.4)
        assert g.mode == "paths" and g.preview.goal
        for key, remaining in ((pg.K_1, "A2"), (pg.K_2, "A1")):
            self.key(key)
            self.wait(3.65)
            assert not any(g.preview.current.conducting(g.preview.opened))
            goal = g.preview.goal
            live = [lane for lane, on in zip(goal.lanes, goal.conducting(g.preview.opened), strict=True) if on]
            assert len(live) == 1 and any(part.led and part.pins[0] == remaining for part in live[0])
            self.click(RESTORE.center, 1.4)
        self.key(pg.K_ESCAPE)
        self.wait(.48)
        assert before == (g.snapshot(), tuple(g.past), g.wire_marker, g.hints, g.drafts.path.read_bytes())
        self.frame_board(True)
        self.click(MOVE_MARKED[g.wire_marker.index(g.pins["T1"])].center, 1.55, .8)
        assert g.guided_gap == ("K1", "-")
        self.click(board.point(g.pins["-"]), 1.65, 1.05)
        assert g.series_gap == ("T1", "+") and g.is_lit("A1") and not g.is_lit("A2")
        self.click(board.point(g.pins["T1"]), .8, .65)
        self.click((1176, 569), 1.35, .6)
        assert g.view.zoom > 1 and g.start == g.pins["T1"]
        self.click(g.view.screen(board.point(g.pins["+"])), 1.45, 1)
        self.click((830, 694), .65)
        assert g.can_explore_paths and not g.circuit.error and not g.hints
        self.wait(1.6)

    def try_shared_buoy_resistors(self):
        """Join the two working branches, test the new paths, then undo that one lead."""
        g = self.g
        independent = g.snapshot()
        first, second = (g.pins[pin] for pin in ("R2", "T2"))
        joining_lead = normalized_wire(first, second)
        assert g.ready and g.rating == 3 and g.circuit.nodes["R2"] != g.circuit.nodes["T2"]
        self.video.mark("Twin buoys • Test two shared resistors")
        self.frame_board(False)
        self.click(board.point(first), .65, .65)
        self.click(board.point(second), 1.25, .8)
        assert joining_lead in g.wires and g.circuit.nodes["R2"] == g.circuit.nodes["T2"]
        assert g.is_lit("A1") and g.is_lit("A2") and not g.circuit.bare_leds and not g.ready
        self.check()
        assert g.checked_buoy_banks and g.can_explore_paths and "What stays lit" in g.indication[2]
        self.wait(1.4)
        checked = g.snapshot(), g.past.copy(), g.indication, g.hints, g.best.copy(), g.drafts.path.read_bytes()
        self.click(EXPLORE.center, 2.15, .55)
        assert g.mode == "paths" and not g.preview.goal and not g.preview.opened
        preview = g.preview
        assert preview.current.caption(4) == "Both lit"
        for i in (0, 1):
            self.click(TOGGLE[i].center, 2.45, .45)
            assert preview.opened == {preview.resistors[i]} and preview.current.caption(4, preview.opened) == "Both lit"
            if i == 0:
                self.click(RESTORE.center, .85, .45)
                assert not preview.opened
        self.click(TOGGLE[0].center, 2.85, .45)
        assert preview.opened == set(preview.resistors) and preview.current.caption(4, preview.opened) == "Both dark"
        self.click(RESTORE.center, 1.3, .45)
        assert not preview.opened and preview.current.caption(4, preview.opened) == "Both lit"
        self.click(BREAK_BACK.center, 1.45, .45)
        assert g.mode == "play" and g.checked_buoy_banks
        assert checked == (g.snapshot(), g.past, g.indication, g.hints, g.best, g.drafts.path.read_bytes())
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.wait(1.45)
        assert joining_lead not in g.wires and g.snapshot() == independent and g.ready and g.rating == 3

    def repair_orbit(self):
        """Show the first plausible edge and inspect the next edge that stalls."""
        g = self.g
        self.video.mark("Polar orbit • Trace a stalled Tick and repair the feedback")
        self.frame_board(True)
        assert g.live.passed and len(g.circuit.failed_cases) == 2 and g.next_memory == {"Q1": 0, "Q0": 1}
        self.hover(board.point(g.pins["D0"]), 1.45)
        assert g.inspect_pin == "D0"
        self.key(pg.K_t)
        self.wait(2.75)
        assert g.live.inputs == "01" and not g.missed_tick and not g.stage
        self.key(pg.K_t)
        self.wait(3.65)
        assert g.live.inputs == "01" and not g.stage and g.inspect_pin == "D0"
        assert g.missed_tick and g.missed_tick.first_difference(g.level.outputs) == ("D1", "0", "1")
        assert g.free_help_control() == g.trace_tick_button
        self.key(pg.K_h)
        self.wait(3.55)
        assert g.live.inputs == g.marked_case.inputs == "01" and g.marked_case.pin == "D1"
        self.key(pg.K_h)
        self.wait(4.1)
        visit = g.hint_visit
        assert visit and not visit.paid and visit.target == g.pins["D1"] and visit.painted_page == 0
        self.key(pg.K_ESCAPE)
        self.wait(.85)
        assert not g.hint_visit and g.marked_case.pin == "D1" and not g.hints
        self.click(g.case_wire_button.center, 1.55, .6)
        bad_wire = normalized_wire(g.pins["Q1"], g.pins["D1"])
        assert g.selected == bad_wire
        self.click(WIRE_ENDS[bad_wire.index(g.pins["Q1"])].center, 2, .6)
        assert g.start == g.pins["D1"] and g.live.inputs == "01"
        _, page, column, _ = g.pins["Q0"]
        spare = hole(page, column, 0)
        assert strip(spare) == strip(g.pins["Q0"]) and spare != g.pins["Q0"]
        self.click(board.point(spare), 2.65, 1.1)
        assert bad_wire not in g.wires and normalized_wire(spare, g.pins["D1"]) in g.wires
        assert not g.missed_tick and not g.circuit.error and not g.circuit.failed_cases and g.live.inputs == "01"
        self.point_at((406, 59), .7)
        for pair in ("11", "10", "00"):
            self.key(pg.K_t)
            self.wait(2.25)
            assert g.live.inputs == pair and g.live.actual[:2] == pair and not g.stage and not g.hints

    def repair_launch(self):
        """Trace the previous tick, then repair only the branch that ignored the storm."""
        g = self.g
        self.frame_board(True)
        self.click((983, 532), 1.1)
        self.click((1059, 532), 2.2)
        assert g.live.inputs == "1100" and g.live.actual == "0001"
        self.click((1141, 532), 3.4)
        assert g.missed_tick and g.missed_tick.inputs == "1100"
        # Two storm rows fail. Last shows the sample that put the rocket on, Live shows it lit.
        assert g.drafts.boards[50]["missed_tick"] == "1100"
        self.click((1094, 606), 1.65, .55)
        top, _, rows = table_layout(16)
        assert g.mode == "table" and reviewed_row(g).inputs == "1100" and g.live.inputs == "1101"
        self.hover((195, rows[12].centery - 4), 2.2)
        self.click((955, top + 36), 3.6, .72)
        assert g.live.inputs == "1101" and g.marked_case.pin == "P1" and g.marked_case.inputs == "1100"
        assert g.drafts.boards[50]["tested_inputs"] == "1100"
        self.frame_board(True)
        # The two ANDs should both read E. One still takes A straight to P1.
        self.click((845, 36), 1.1)
        assert g.mode == "part_picker" and g.live.levels["E"] == 0
        t_gate = next(rect for index, rect in g.part_picker.cards() if g.level.modules[index].pins[0] == "T1")
        self.window_click(t_gate.center, 2.25)
        assert g.mode == "sheet" and g.part_reference == "part"
        assert g.sheet_module.pins[0] == "T1" and g.pin_setting == 1
        self.key(pg.K_F3)
        self.wait(1.35)
        assert g.mode == "part_picker"
        p_gate = next(rect for index, rect in g.part_picker.cards() if g.level.modules[index].pins[0] == "P1")
        self.window_click(p_gate.center, 2.25)
        assert g.mode == "sheet" and g.sheet_module.pins[0] == "P1" and g.pin_setting == 3
        self.key(pg.K_d)
        self.wait(1.5)
        assert g.part_reference == "full" and g.sheet_module.pins[0] == "P1" and g.pin_setting == 3
        self.key(pg.K_ESCAPE)
        self.wait(.35)
        assert g.mode == "play" and g.marked_case.pin == "P1"
        self.click(g.case_wire_button.center, 1.3, .84)
        assert g.selected and g.pins["P1"] in g.selected
        index = g.selected.index(g.pins["A"])
        self.click(WIRE_ENDS[index].center, 1.55, 1.1)
        assert g.moving_wire and g.start == g.pins["P1"]
        self.click(board.point(g.pins["E"]), 1.2, 1.7)
        assert g.live.inputs == "1101" and g.live.actual == "0100" and not g.circuit.error and not g.hints
        self.wait(1.8)

    def repair_ferry(self):
        """Find a false ring, replace the constant input and check every combination."""
        g = self.g
        assert g.live.passed and len(g.circuit.failed_cases) == 3
        self.wait(1.35)
        top, _, rows = table_layout(8)
        self.click((1097, 608), 1.2)
        self.key(pg.K_SPACE)
        self.wait(len(rows) * TEST_CASE_TIME + .9)
        self.hover(rows[6].center, 2.5)
        self.key(pg.K_RETURN)
        self.wait(1.0)
        assert g.mode == "table" and g.live.inputs == "110" and g.live.actual == "1"
        self.click((955, top + 36), 2.2, .6)  # Show issue on board.
        assert g.live.inputs == g.marked_case.inputs == "110" and g.live.actual == "1"
        for name in ("+", "P2"):
            self.click(board.point(g.pins[name]), .55, .5)
        assert g.selected
        self.click((821, 695), .8, .75)
        for name in ("C", "P2"):
            self.click(board.point(g.pins[name]), .64, .72)
        assert g.live.inputs == "110" and g.live.actual == "0" and not g.circuit.error
        self.wait(1.4)
        self.key(pg.K_3)
        self.wait(2.5)
        assert g.live.inputs == "111" and g.live.actual == "1"
        self.click((1097, 608), 2.1)
        assert all(row.passed for row in g.circuit.rows)
        self.click((950, top + 34))

    def reef_break(self):
        """Contrast the shared 100 Ω with a single open 1 kΩ branch."""
        g = self.g
        self.click(EXPLORE.center, 3.2)
        assert g.mode == "paths" and not any(g.preview.current.conducting(g.preview.opened))
        self.key(pg.K_r)
        self.wait(1.6)
        self.key(pg.K_3)
        self.wait(3.5)
        assert g.preview.current.caption(21, g.preview.opened) == "570 Ω"
        self.key(pg.K_ESCAPE)

    def follow_gate(self, pin):
        """Inspect a low output by hand and a high output as the trace crosses it."""
        g = self.g
        before = g.snapshot(), g.bits.copy(), g.stage, g.hints
        gate, = g.circuit.blocks
        assert gate.pins[-1] == pin and g.mode == "flow" and not self.app.workspace.panels
        if pin == "N":
            # There is no high pulse through NOT on this row. Tab can still read its pins.
            assert g.live.levels["N1"] == 1 and g.live.levels["N"] == 0
            self.wait(.9)
            self.key(pg.K_p)
            self.wait(1.8)
            assert g.flow_paused and not replay_gates.focus(g)
            self.key(pg.K_TAB)
        else:
            assert tuple(g.live.levels[p] for p in gate.pins) == (1, 1, 1)
            # Stop on the wire, then use the next real step inside AND.
            arrival = g.flow.parts[gate.power, pin]
            self.wait((arrival - .5) * g.flow_duration / g.flow.stages - g.flow_elapsed)
            self.key(pg.K_RIGHT)
        self.wait(2.1)
        assert g.flow_paused and replay_gates.focus(g) == gate
        phase = g.flow_phase
        self.window_click(REPLAY_GUIDE.center, 5.2, .65)
        assert g.c.replay_layout == "guide" and replay_gates.focus(g) == gate and g.flow_phase == phase
        assert before == (g.snapshot(), g.bits, g.stage, g.hints)
        self.key(pg.K_p)
        self.wait(.32)
        assert not g.flow_paused

    def compare_saved_lights(self):
        """Let the player compare the two saved notes with the next chord before Tick."""
        g = self.g
        self.video.mark("Duet • What stays lit before the next Tick?")
        before = g.snapshot(), g.bits.copy(), g.stage, g.hints, g.drafts.path.read_bytes()
        assert g.live.actual == "0110" and not self.app.workspace.panels
        self.key(pg.K_RETURN)
        self.wait(.25)
        assert g.mode == "flow" and set(g.flow.leds) == {"L0"}
        self.wait(g.flow.leds["L0"] * g.flow_duration / g.flow.stages + .3 - g.flow_elapsed)
        self.key(pg.K_p)
        self.wait(1.8)
        assert g.flow_paused and g.is_lit("L0") and not g.is_lit("L1")
        self.key(pg.K_F2)
        self.wait(5.6)
        assert g.c.replay_layout == "guide" and (g.memory_value(g.bits), g.memory_value(g.next_memory)) == (1, 2)
        self.key(pg.K_ESCAPE)
        self.wait(.85)
        assert g.mode == "play" and self.app.workspace.panels
        assert before == (g.snapshot(), g.bits, g.stage, g.hints, g.drafts.path.read_bytes())

    def check(self, *, keyboard=False, inspect=None):
        if inspect:
            self.video.mark("Night watch • Pause and press Tab to read NOT" if inspect == "N"
                            else "Two keys • Step into AND and open Guide")
        if keyboard:
            self.key(pg.K_RETURN)
            self.wait(.23)
        else:
            self.click((1100, 676))
        if inspect:
            self.follow_gate(inspect)
        if self.g.mode == "flow":
            if inspect:
                self.wait(self.g.flow_duration + 1.45 - self.g.flow_elapsed)
                self.frame_board(True)
            else:
                self.wait((self.g.flow_duration + .88) / 1.8, speed=1.8)
        assert self.g.mode != "flow"

    def compare_shorter_wire(self):
        """Show the two legs retract and apply the new route with a safe repeat click."""
        g = self.g
        workspace = self.app.workspace
        rail = None
        apply_at = USE.center
        if workspace:
            # Apply overlaps a real bottom-rail socket when the full board returns.
            contacts = []
            for col in board.RAIL_COLUMNS:
                h = hole(g.page, col, LOWER_MINUS)
                pos = workspace.project(board.point(h))
                if pos and USE.collidepoint(pos):
                    contacts.append((pos, h))
            assert contacts
            apply_at, rail = min(contacts, key=lambda contact: abs(contact[0][0] - USE.centerx))

        self.check()
        review = g.wire_review
        assert g.mode == "confirm" and g.rating == 2.5 and review.edit.replacement
        self.wait(1.95)
        self.window_click(PREVIEW.center, 3.2, .55)
        assert g.mode == "trim" and not review.after
        before = g.snapshot(), len(g.past)
        changed = g.wires.keys() ^ review.wires.keys()
        points = [
            point
            for wires in (g.wires, review.wires)
            for wire, path in board.wire_paths(g.level.modules, g.slots, review.page, wires).items()
            if wire in changed
            for point in path
        ]
        xs, ys = zip(*points)
        area = board.BOARD.clip(pg.Rect(min(xs) - 8, min(ys) - 8, max(xs) - min(xs) + 16, max(ys) - min(ys) + 16))
        self.window_click(AFTER.center, 1 / FPS, .55)
        first = self.video.frames - 1
        assert review.after
        samples = set()
        for _ in range(3):
            samples.add(pg.image.tobytes(self.app.canvas.screen.subsurface(area), "RGB"))
            self.wait(1 / FPS)
        settled = self.video.frames - 1
        if not self.app.canvas.reduced_motion:
            assert len(samples) == 3
        assert (g.snapshot(), len(g.past)) == before
        self.wait(2.65 - 4 / FPS)

        self.window_click(apply_at, 1 / FPS, .5)
        applied = self.video.frames - 1
        assert g.mode == "play" and g.wires == review.wires and len(g.past) == before[1] + 1
        if rail:
            assert workspace.project(board.point(rail)) == apply_at
        guard = self.app.dismiss_press
        self.window_click(apply_at, 1 / FPS, 1 / FPS)
        repeated = self.video.frames - 1
        assert g.mode == "play" and not g.start and g.wires == review.wires and len(g.past) == before[1] + 1
        if rail:
            assert guard is not None and self.app.dismiss_press is guard
        print(
            f"Wire review frames {first}-{first + 2}, settled {settled}, Apply {applied}, repeat {repeated}, "
            f"wire crop {tuple(area)}, contact {apply_at}",
            flush=True,
        )
        self.wait(1.85 - 3 / FPS)
        assert g.ready and g.stage == 2 and g.rating == 3 and g.is_lit("A")
        self.check()

    def close_up(self, label):
        """Use the normal wheel zoom, then give the part a full pulse without a cursor."""
        g = self.g
        self.frame_board(True)
        j = next(j for j, m in enumerate(g.level.modules) if m.label == label)
        center = board.body(g, j).center
        if label == "Op-amp":
            # Frame the input, output and meter together without cropping the LCD.
            meter = next(k for k, m in enumerate(g.level.modules) if m.label == "Meter")
            center = board.body(g, j).union(board.body(g, meter)).center
        self.hover(center, .13)
        self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=2 if label == "Op-amp" else 3))
        self.point_at((424, 42), .14)
        assert g.view.zoom > (1.5 if label == "Op-amp" else 1.9)
        if label == "XOR":
            # Remove the override. Follow the tie through XOR, its jumper and OR.
            assert g.bits["C"]
            self.click((1135, 532), 4.35)
            assert not g.bits["C"] and not g.live.levels["O"]
        else:
            self.wait(2.2)
        if label == "Op-amp":
            assert g.amplifier.following and g.view.crop.contains(board.mounted_area(g, meter))
        elif label != "Meter":
            self.hover(g.view.screen(center), .38)
            self.wait(2.35)
            assert g.inspected_gate == j
            if self.app.workspace:
                assert self.app.workspace.diagram.bottom <= self.app.workspace.board_frame().top
        return j

    def restore_comet(self):
        """Save a missed hold and use the resume preview to restore it without losing a check."""
        g = self.g
        self.click((983, 532), 1.35)
        self.key(pg.K_t)
        self.wait(2.25)
        assert g.stage == 1 and g.bits["Q0"] == 0 and "Restore" in g.message
        self.click((65, 34), 1.2)
        assert g.mode == "map" and g.focus == 46
        self.key(pg.K_RETURN)
        self.wait(2.4)
        assert g.entry and "1/3" in g.entry.held and "Q0=0" in g.entry.held
        self.enter()
        assert g.mode == "play" and g.stage == 1 and not g.hints
        self.click((983, 532), 1.6)
        self.key(pg.K_t)
        self.wait(2.1)
        assert g.stage == 1 and g.bits["Q0"] == 1

    def play_selector(self):
        """Run both scored observations in the same two-input view students see."""
        from battery_quest.island import lesson_zoom, route_guide, selector_round

        g = self.g
        self.story(True)
        assert g.mode == "selector" and not g.circuit.error
        self.wait(2.5)
        self.video.mark("Choose a route • A lit lamp can still be on the wrong route")
        for pin, route, output in (("B", "A", "0"), ("C", "B", "1")):
            self.window_click(lesson_zoom.point(g.selector, route_guide.CONTROLS[pin].center), 2, .5)
            assert route_guide.selected(g.selector) == route and g.live.actual == output
        self.window_click(selector_round.CHECK.center, 3, .55)
        title, clue = g.selector.instruction()
        assert not g.stage and g.selector.retry and not g.can_record
        assert title == "This check uses A" and "lamp copies B now" in clue
        self.key(pg.K_3)
        self.wait(2.15)
        assert g.selector.instruction()[0] == "C picks A" and g.live.actual == "0"
        self.key(pg.K_2)
        self.wait(1.35)
        for stage, (pin, output) in enumerate((("A", "1"), ("C", "0")), 1):
            pos = lesson_zoom.point(g.selector, route_guide.CONTROLS[pin].center)
            self.window_click(pos, 2.25, .6)
            assert g.live.actual == output and g.can_record
            self.window_click(selector_round.CHECK.center, 2.1, .5)
            assert g.stage == stage
        # Keep the scored lesson simple. A can change without affecting B's path.
        for _ in range(2):
            self.key(pg.K_1)
            self.wait(1.6)
            assert g.live.actual == "0"
        self.video.mark("Choose a route • Hover to see inside the selector")
        demo = g.selector
        assert g.ready and not demo.xray_pinned
        at = lesson_zoom.point(demo, (816, 405))
        # Use the same pointer for SDL's hover test and the recorded cursor.
        with patch.object(pg.mouse, "get_pos", return_value=at):
            self.point_at(at, .4)
            self.wait(3.8, cursor=at)
            assert g.c.menu.slides[demo, "mux x-ray"].target
            self.key(pg.K_x)
        self.wait(.95)
        assert demo.xray_pinned
        for pin, picked, output in (("C", "A", 1), ("C", "B", 0), ("B", "B", 1)):
            self.window_click(lesson_zoom.point(demo, route_guide.CONTROLS[pin].center), 3.25, .65)
            assert route_guide.selected(demo) == picked and int(g.live.actual) == output
            assert selector_xray.live(g) == selector_xray.example(*(g.bits[p] for p in "ABC"))
        # Show the gates closing while the pointer stays on the symbol.
        with patch.object(pg.mouse, "get_pos", return_value=at):
            self.point_at(at, .55)
            self.key(pg.K_x)
            self.wait(2.1, cursor=at)
            assert demo.xray_wait_for_leave
        assert not demo.xray_pinned and not g.c.menu.slides[demo, "mux x-ray"].target
        self.selector_reference(demo)
        self.window_click(selector_round.CHECK.center, 2.7, .55)
        self.play_selector_diagnosis()
        assert g.mode == "win" and g.best[14] == 3
        self.click((751, 619))

    def play_selector_diagnosis(self):
        """Choose a test, compare actual lamps, and verify the service relay."""
        from battery_quest.island import selector_diagnosis as service

        g = self.g
        attempt = g.selector_diagnosis
        assert g.mode == "selector_diagnosis" and 14 not in g.best
        before = g.snapshot(), g.bits.copy(), g.stage
        self.video.mark("Choose a route • Find the stuck relay input")
        self.wait(1.7)
        self.window_click(service.ACTION.center, 2.05, .5)
        assert attempt.last == ("000", "0", "0") and not attempt.informative
        self.window_click(service.SWITCHES[0].center, 1.75, .45)
        self.window_click(service.ACTION.center, 2.65, .55)
        measured = attempt.last
        assert attempt.informative and measured.inputs == "100" and measured.reference == "1"
        repair = 0 if measured.relay == "0" else 1
        self.window_click(service.REPAIRS[1 - repair].center, .9, .55)
        self.window_click(service.ACTION.center, 2.55, .55)
        assert attempt.verified == 6 and 14 not in g.best
        self.window_click(service.REPAIRS[repair].center, .9, .55)
        self.window_click(service.ACTION.center, 2.05, .55)
        assert attempt.done and (g.snapshot(), g.bits, g.stage) == before
        self.window_click(service.ACTION.center, 2.6, .55)

    def selector_reference(self, demo):
        """Compare both enlarged paper examples without changing the live round."""
        g = self.g
        draft = g.drafts.path
        before = (g.snapshot(), g.bits.copy(), g.stage, g.live.actual, g.best.copy(),
                  draft.read_bytes() if draft.exists() else None)
        self.video.mark("Selector reference • Compare two gate routes")
        self.point_at((390, 43), .18)
        self.key(pg.K_d)
        self.wait(1.75)
        assert g.mode == "sheet" and not g.selector_reference.large

        self.key(pg.K_x)
        self.wait(2.5)
        reference = g.selector_reference
        assert reference.large and reference.selected == 0
        self.key(pg.K_RIGHT)
        self.wait(2.65)
        assert reference.large and reference.selected == 1
        self.key(pg.K_x)
        self.wait(1.5)
        assert not reference.large
        self.key(pg.K_ESCAPE)
        self.wait(.95)
        assert g.mode == "selector" and g.selector is demo and not demo.xray_pinned
        assert before == (g.snapshot(), g.bits, g.stage, g.live.actual, g.best,
                          draft.read_bytes() if draft.exists() else None)

    def show_signal_guide(self, title, *, sample_lamps=()):
        """Visit the free guide and return to the player's real circuit."""
        g, workspace = self.g, self.app.workspace
        assert g.has_task_help and not g.input_pause
        before = (g.snapshot(), g.bits.copy(), g.stage, g.hints, g.best.copy(),
                  g.path.read_bytes(), g.drafts.path.read_bytes())
        wide = workspace is not None and not workspace.panels
        if wide and workspace.drawer != "tasks":
            self.window_click(TASKS.center, .9)
        self.click(HELP_BUTTON.center, 4.5, .52)
        visit = g.hint_visit
        assert visit and visit.manual and not visit.paid and visit.title == title
        assert visit.illustrated_page == 0 and visit.illustration.drawing
        if sample_lamps:
            guide = visit.illustration
            current = guide.reading
            for selection, lit in enumerate(sample_lamps, 1):
                self.key(pg.K_1 + selection)
                self.wait(4.5)
                assert guide.selected == selection and guide.reading.lit == lit and g.bits == before[1]
            self.key(pg.K_1)
            self.wait(3.5)
            assert guide.selected == 0 and guide.reading == current
        self.key(pg.K_RETURN)
        self.wait(.9)
        assert g.hint_visit is None
        self.frame_board(wide)
        assert before == (g.snapshot(), g.bits, g.stage, g.hints, g.best,
                          g.path.read_bytes(), g.drafts.path.read_bytes())

    def solve(self, i):
        g = self.g
        self.video.mark(f"{stop_name(i)} • {ALL_LEVELS[i].title}")
        self.enter()
        assert g.number == i
        if i == 14 and g.selector:
            self.play_selector()
            return
        self.brief(i)
        self.wire(i)
        if i == 3:
            self.try_drawbridge_copy()
        if i == 7:
            self.video.mark("Night watch • Compare the enabled gate at both inputs")
            self.show_signal_guide("Watch signals", sample_lamps=(True, False))
        if i == 27:
            self.video.mark("Ferry bell • Compare calls and permission")
            self.show_signal_guide("Ferry signals", sample_lamps=(False, True, False))
        if i in (9, 10, 12, 14, 28, 30, 31, 37, *INVERTER_PAIRS, *SINGLE_MEMORY, *DUAL_LAMPS, *COVE):
            # Open the live instrument for the upcoming comparison.
            self.point_at((410, 34), .12)
            self.frame_board(False)
        if i == 46:
            # Tick before touching A. Nothing changed, so the first check should still be open.
            self.hover((1141, 532), .65)
            self.key(pg.K_t)
            self.wait(2.15)
            assert not g.stage and "Change A" in g.message
        if i == 50:
            if self.app.workspace:
                self.separate_aurora_lanes()
                self.video.mark("Aurora launch • Untangle the wiring without ticking the clock")
                self.frame_board(True)
                before, held = g.wires.copy(), g.live.inputs
                self.wait(1.75)
                self.window_click(TOOLS.center, 1.45)
                self.window_click(self.app.workspace.tidy_control.center, 3.25, .65)
                assert g.wires != before and g.live.inputs == held and not g.circuit.error
            # Compare a storm, no request and a clear request without ticking either stored bit.
            self.frame_board(True)
            held = g.memory_value(g.bits)
            if g.bits["B"]:
                self.key(pg.K_2)
            self.key(pg.K_1)
            self.wait(1.35)
            assert not g.bits["A"] and g.live.levels["E"] == 0
            self.key(pg.K_1)
            self.wait(1.45)
            assert g.live.levels["E"] == 1 and g.memory_value(g.bits) == held
        for stage, (pattern, _) in enumerate(g.trials):
            if i == 47 and stage == 1:
                # A brief removal and reinsertion leaves the last sample intact.
                assert g.bits["A"] and g.bits["Q0"] and g.live.actual == "01"
                for presence in (0, 1):
                    self.key(pg.K_1)
                    self.wait(1.8)
                    assert (g.bits["A"], g.bits["Q0"], g.live.actual) == (presence, 1, f"0{presence}")
            if i == 49:
                # Give the current lamp and predicted pair a clear beat before each Tick.
                if stage == 1 and self.app.workspace:
                    self.resume_orbit()
                self.frame_board(True)
                self.point_at((406, 59), .14)
                self.wait(1.1)
            show = {(7, 0): "NOT", (8, 0): "AND", (28, 2): "XOR"}.get((i, stage))
            if show:
                inspecting = self.close_up(show)
            if i == 46 and stage == 1:
                self.restore_comet()
            if i == 44 and stage == 1:
                # Holding a jumper prevents an accidental Tick. Esc restores
                # the clock without advancing the stored pair or the checklist.
                if self.app.workspace:
                    self.frame_board(True)
                    self.click(board.point(g.pins["D1"]), 1.2, .6)
                    assert g.start == g.pins["D1"]
                    self.key(pg.K_t)
                    self.wait(2.1)
                    assert g.clock_instruction and g.memory_value(g.bits) == 1 and g.stage == 1
                    self.key(pg.K_ESCAPE)
                    self.wait(1.1)
                    assert not g.start and not g.clock_instruction and g.tick_key_target
                # A stray beat moves the step early. Restore L0 without losing the check.
                for pair in (2, 1):
                    self.key(pg.K_1)
                    self.wait(.95)
                    self.key(pg.K_t)
                    self.wait(2)
                    assert g.stage == 1 and g.memory_value(g.bits) == pair
            if i == 50 and stage == 2:
                self.frame_board(True)
                # Interrupt the launch, then recover the first lamp without skipping a goal.
                self.click((1059, 532), 2.1)
                assert g.live.levels["E"] == 0 and g.live.actual == "0100"
                # The interlock drops immediately. Only Tick will clear the lit rocket.
                self.click(FLIGHT.center, 2.25, 1.15)
                assert board.signal_at(g, FLIGHT.center) == (g.view.framed, "E")
                assert not self.app.workspace or not self.app.workspace.panels
                assert g.is_lit("L0") and not g.next_memory["Q0"]
                self.click((829, 694), .5)
                self.click((1141, 532), 2.6)
                assert g.stage == 2 and g.live.actual[:2] == "00"
                assert not self.app.workspace or not self.app.workspace.panels
                self.click((1059, 532), 1.2)
                self.click((1141, 532), 1.65)
                assert g.stage == 2 and g.live.actual[:2] == "01"
            if i == 3:
                j = next(j for j, m in enumerate(g.level.modules) if m.label == "Closed switch")
                if stage:
                    assert g.switch_key and g.switch_open
                    if self.app.workspace:
                        self.click(switch_control.BRIDGE.center, 1.55, .65)
                    else:
                        self.key(pg.K_1)
                        self.wait(1.35)
                    assert not g.switch_open and g.can_record
                else:
                    self.click(board.body(g, j).center, 1.1)
                    assert g.switch_open and g.can_record
            else:
                for j, (name, bit) in enumerate(g.bits.items()):
                    if not name.startswith("Q") and pattern[j] not in ("-", str(bit)):
                        if show == "AND" or i in (26, 12, 40, 44):
                            # Use the live checklist keys both with and without an open diagram.
                            assert g.numbered_buttons[j] == name
                            if show:
                                self.wait(.65)
                            else:
                                # Leave the final power pin so its whole rail isn't highlighted during the task.
                                self.hover((983 + j*76, 532), .65)
                            self.key((pg.K_1, pg.K_2, pg.K_3)[j])
                            self.wait(1.7)
                            assert g.bits[name] == int(pattern[j])
                        else:
                            self.click((983 + j*76, 532), 1.5 if show else .45)
            if i == 26:
                if not stage:
                    self.video.mark("First signal • Compare the lantern with A on and off")
                assert g.can_record and g.is_lit("L") == (stage == 0)
                self.show_signal_guide("Next task")
            if i in COVE:
                # The muted radio can still receive C independently of D4.
                if i == 16:
                    assert pump_status(g.live.actual, g.bits["B"]) == ("Stopped" if stage else "Pumping")
                    if stage:
                        self.video.mark("Greenhouse pump • Resume with the dry tank cutoff")
                        self.wait(2)
                        saved = g.snapshot(), g.bits.copy(), g.stage
                        self.resume_board("Tank dry · Stopped", "Water the plants")
                        assert (g.snapshot(), g.bits, g.stage) == saved and g.live.actual == "0"
                    else:
                        self.compare_nano()
                pin = {15: "IE", 38: "EE", 16: "EJ", 17: "EO"}[i][stage]
                zoom = (i, stage) in ((15, 0), (16, 1), (17, 1))
                self.find_nano(pin, zoom=zoom)
                if zoom:
                    self.click((828, 694), .45)
            if i == 12:
                # Trace the call first. When C blocks the launch, find the green NOT sending zero.
                chip, rect = launch_cells(g)[stage]
                self.hover(rect.center, 1.8)
                assert board.signal_at(g, rect.center) == (chip, "ON"[stage])
                if stage:
                    self.click(rect.center, 2)
                    assert g.view.framed == chip and g.live.levels["N"] == 0
                    self.click((829, 694), .45)
            if i == 37:
                # See which pair won on the actual board.
                chip, cell = grove_cells(g)[(3, 2, 0)[stage]]
                self.hover(cell.center, 1.9)
                assert board.signal_at(g, g.pointer)[0] == chip
            if i == 14:
                self.wait(1.5)
                if stage:
                    # The sign changes arrows even if both channels send the same value.
                    chip, cell = grove_cells(g)[0]
                    self.click(cell.center, 2)
                    assert g.view.framed == chip and g.live.levels["N"] == 0
                    self.click((830, 694), .55)
                    self.hover(grove_cells(g)[3][1].center, .45)
                    for key in (pg.K_2, pg.K_3, pg.K_3, pg.K_2):
                        self.key(key)
                        self.wait(1.75)
                        assert g.is_lit("L") == bool(g.bits["B"] if g.bits["C"] else g.bits["A"])
            if i in DUAL_LAMPS:
                # The signal reading finds the actual driver, the picture finds the lamp.
                path = lamp_paths(g)[0 if g.is_lit("L1") else 1]
                self.hover(path.reading.center, 1.6)
                assert board.signal_at(g, g.pointer) == path.source and board.lamp_at(g) == path.lamp
                if i == 36 and stage == 1:
                    self.click(path.reading.center, 1.95)
                    assert g.view.framed == path.source[0] and path.source[1] == "T"
                    self.click((830, 694), .55)
                if i == 35 and stage == 1:
                    self.click(path.picture.center, 1.95)
                    assert g.view.framed == path.lamp
                    self.click((830, 694), .55)
            if i in INVERTER_PAIRS:
                self.wait(2.5)
                if i == 33 and stage == 1:
                    # N feeds the second AND input. The high request is still on its first input.
                    gate, cell = relay_cells(g)[1]
                    self.hover((relay_columns(g.level.modules[gate], cell)[1], cell.centery), 2)
                    assert board.signal_at(g, g.pointer) == (gate, "P2") and g.live.levels["P2"] == 0
            if i in (9, 10):
                self.wait(2.9)
                gate, cell = relay_cells(g)[stage]
                self.hover(cell.center, 1.35)
                assert board.signal_at(g, cell.center)[0] == gate
                assert (board.lamp_at(g) is not None) == bool(stage)
            if i in (28, 30) and stage < 2:
                self.wait(1.85)
                gate, cell = relay_cells(g)[stage]
                self.hover(cell.center, 1.4)
                assert board.signal_at(g, cell.center)[0] == gate
                if i == 30 and stage:
                    # Either motor ends the recording. Restore A for the scored trial.
                    self.key(pg.K_1)
                    self.wait(1.8)
                    assert g.live.inputs == "001" and g.live.actual == "1"
                    self.key(pg.K_2)
                    self.wait(1.8)
                    assert g.live.inputs == "011" and g.live.actual == "0"
                    self.key(pg.K_2)
                    self.key(pg.K_1)
                    self.wait(.75)
                    assert g.live.inputs == "101" and g.live.actual == "0"
            if i == 31:
                # Follow the actual two flips, then find the dock's gate from its readout.
                self.wait(3.8)
                gate, cell = relay_cells(g)[stage]
                self.hover(cell.center, 1.7)
                assert g.level.modules[board.lamp_at(g)].pins[0] == ("L", "L1")[stage]
                if stage:
                    self.click(cell.center, 2.15)
                    assert g.view.framed == gate
                    self.click((830, 694), .5)
            if i in (46, 47, 48):
                # Compare the present Q0 and output with their state after one Tick.
                self.hover((1178, 289), 1.85)
                assert board.lamp_at(g) is not None
                if i == 47:
                    assert g.live.actual[0] == ("0" if stage == 1 else "1")
            if i == 50 and stage == 1:
                # Follow the interlock through both gates to the D inputs before Tick.
                self.wait(4.15)
            if show:
                assert g.inspected_gate == inspecting
                if show == "NOT":
                    self.hover(g.view.screen(board.point(g.pins["N"])), 1.6)
                    assert g.inspect_pin == "N" and g.live.levels["N"] == 0
                else:
                    self.wait(1.1)
                self.click((830, 694), .37)
                assert g.view.crop == board.BOARD
            if i == 7 and stage == 0:
                # Compare the green low output with a floating practice gate.
                self.click((839, 36), 2.45, .55)
                assert g.mode == "sheet" and g.pin_enabled and g.pin_setting == 1
                top = practice_area(g.level).top + 64
                self.window_click(gate_practice.enable_rect(top, g.sheet_module).center, 2.5, .65)
                assert not g.pin_enabled and g.live.levels["N"] == 0
                copy = gate_practice.copy_rect(top)
                assert (copy, g.copy_gate) in g.c.targets
                self.window_click(copy.center, 1.45, .75)
                assert g.pin_enabled and g.pin_setting == 1
                before = g.snapshot(), g.bits.copy(), g.past[:], g.drafts.path.read_bytes()
                self.video.mark("Night watch • Is a zero the same as no signal?")
                self.window_click(gate_lab.OPEN.center, 3.2, .7)
                assert g.mode == "gate_lab" and g.gate_lab.seen == {1: 0}
                self.window_click(gate_lab.ENABLE.center, 3.4, .7)
                assert not g.pin_enabled and g.live.levels["N"] == 0
                self.key(pg.K_1)
                self.wait(2.3)
                assert not g.pin_setting and g.gate_lab.seen == {1: 0}
                self.key(pg.K_e)
                self.wait(3.2)
                assert g.gate_lab.seen == {1: 0, 0: 1}
                self.window_click(gate_lab.COPY.center, 3.1, .7)
                self.key(pg.K_ESCAPE)
                self.wait(.8)
                assert g.mode == "sheet" and g.pin_enabled and g.pin_setting == 1
                self.video.mark("Night watch • Which side needs the resistor?")
                self.key(pg.K_DOWN)
                self.wait(3.4)
                assert g.sheet_module.led and g.pin_enabled and not g.pin_setting
                self.window_click(island_polarity.MOVE_RESISTOR.center, 3.3, .7)
                assert not g.pin_enabled and not g.pin_setting
                self.window_click(island_polarity.SWITCH.center, 3, .7)
                assert g.pin_setting and not g.pin_enabled
                self.key(pg.K_r)
                self.wait(1.7)
                assert g.pin_enabled and g.pin_setting
                self.key(pg.K_SPACE)
                self.wait(3)
                assert not g.pin_setting and not g.is_lit("L")
                self.video.mark("Night watch • Flip the resistor or halve the voltage?")
                self.key(pg.K_DOWN)
                self.wait(3.2)
                assert g.sheet_module.ohms == 330 and g.pin_enabled and not g.pin_setting
                self.window_click(island_polarity.FLIP.center, 3.2, .7)
                assert not g.pin_enabled and not g.pin_setting
                self.window_click(island_polarity.VOLTAGE.center, 5.1, .7)
                assert not g.pin_enabled and g.pin_setting == 2
                self.window_click(island_polarity.SWITCH.center, 2.8, .7)
                assert g.pin_setting == 3
                self.key(pg.K_1)
                self.wait(2)
                assert g.pin_setting == 1
                self.key(pg.K_SPACE)
                self.wait(2.8)
                assert not g.pin_setting and not g.is_lit("L")
                assert before == (g.snapshot(), g.bits, g.past, g.drafts.path.read_bytes())
                self.key(pg.K_ESCAPE)
                self.wait(.6)
                assert g.mode == "play" and g.bits["A"] == 1
            if i == 8 and stage == 0:
                self.video.mark("Two keys • Discover the four AND results")
                before = g.snapshot(), g.bits.copy(), g.past[:], g.drafts.path.read_bytes()
                self.click((839, 36), 1.5, .55)
                self.key(pg.K_g)
                self.wait(3.2)
                assert g.mode == "gate_lab" and g.sheet_module.op == "AND"
                for setting in (0, 2, 1, 3):
                    if setting != g.pin_setting:
                        self.window_click(gate_lab.rows(g.sheet_module)[setting].center, 2.9, .55)
                assert g.gate_lab.seen == {0: 0, 1: 0, 2: 0, 3: 1}
                self.video.mark("Two keys • Inside the AND gate")
                # The dummy display receives motion events without moving its system cursor.
                with patch.object(pg.mouse, "get_pos", return_value=gate_lab.CHIP.center):
                    self.point_at(gate_lab.CHIP.center, 2.7)
                    assert g.gate_lab.inspecting and not g.gate_lab.xray
                    self.window_click(gate_lab.CHIP.center, 3.1, .3)
                self.window_click(gate_lab.inputs(g.sheet_module)[1].center, 3.5, .65)
                assert g.gate_lab.xray and g.pin_setting == 2
                self.key(pg.K_2)
                self.wait(3.3)
                assert g.pin_setting == 3
                self.key(pg.K_x)
                self.wait(1.4)
                assert not g.gate_lab.inspecting and g.pin_setting == 3
                self.key(pg.K_ESCAPE)
                self.wait(1.25)
                self.video.mark("Two keys • A low signal and a missing signal")
                self.window_click(part_picker.OPEN.center, 1.65, .55)
                self.window_click(dict(g.part_picker.cards())[0].center, 2, .7)
                assert g.mode == "sheet" and g.sheet_module.pins == ("A", "B") and g.pin_enabled
                top = practice_area(g.level).top + 64
                a, b = button_sheet.cards(top, g.sheet_module)
                if not g.pin_setting & 2:
                    self.window_click(a.center, 1.6, .5)
                if g.pin_setting & 1:
                    self.window_click(b.center, 2.3, .5)
                assert g.pin_setting == 2
                self.window_click(button_sheet.power(top).center, 2.9, .7)
                assert not g.pin_enabled and g.pin_setting == 2
                self.window_click(b.center, 2.15, .55)
                assert not g.pin_enabled and g.pin_setting == 3
                self.key(pg.K_p)
                self.wait(3.1)
                assert g.pin_enabled and g.pin_setting == 3
                self.key(pg.K_ESCAPE)
                self.wait(.6)
                assert g.mode == "play" and before == (g.snapshot(), g.bits, g.past, g.drafts.path.read_bytes())
            if i in SINGLE_MEMORY:
                predicted = g.next_memory["Q0"]
                if i == radio_scanner.STOP:
                    channel = g.bits["Q0"]
                    switches_channel = bool(g.bits["A"] and not g.bits["B"])
                    assert radio_scanner.readings(g) == (channel, channel ^ switches_channel)
                    self.wait(1.45)
                if i == 41 and stage == 1:
                    # The feedback inverter changes D as soon as the old D reaches Q.
                    self.close_up("D flip-flop")
                    assert (g.live.levels["D0"], g.bits["Q0"]) == (0, 1)
                    self.key(pg.K_t)
                    self.wait(2.6)
                    assert (g.live.levels["D0"], g.bits["Q0"]) == (1, 0)
                    self.click((830, 694), .37)
                    assert g.view.crop == board.BOARD
                else:
                    self.find_memory("Q0" if stage else "D0")
                    assert g.tick_key_target
                    self.key(pg.K_t)
                    self.wait(1.8)
                assert g.bits["Q0"] == predicted and g.is_lit("L") == bool(predicted)
                if i == radio_scanner.STOP:
                    assert radio_scanner.channel(g, g.live) == predicted
                    assert radio_scanner.CHANNELS[predicted] in g.message
            elif i == 49 and stage == 1:
                if self.app.workspace:
                    self.frame_board(True)
                    self.point_at(FORECAST.center, .7)
                    self.key(pg.K_f)
                    self.wait(1.55)
                    assert not self.app.workspace.panels and g.level.modules[g.view.framed].pins[0] == "L1"
                    self.click((830, 694), .45)
                    self.frame_board(False)
                # Follow the named satellite in the forecast to its After Tick picture.
                self.hover(FLIGHT.center, 1.55)
                assert board.signal_at(g, g.pointer)[1] == "L1"
                self.hover(lamp_cell(tick_panel(pair_window(g), 1), 2, 0).center, 1.25)
                lamp = board.lamp_at(g)
                assert lamp is not None and g.level.modules[lamp].pins[0] == "L1"
                self.key(pg.K_f)
                self.wait(1.35)
                assert g.view.framed == lamp and g.tick_key_target
                self.frame_board(True)
                self.key(pg.K_t)
                self.wait(2.25)
                assert g.live.inputs == "11" and g.live.actual[:2] == "11"
                self.click((830, 694), .45)
                assert g.view.crop == board.BOARD
            elif i == 43 and stage == 1:
                if self.app.workspace:
                    # Follow A to D0 while the saved Q0 still lights its lamp.
                    self.frame_board(True)
                    self.hover(g.view.screen(board.point(g.pins["D0"])), .14)
                    self.wait(2.8)
                    assert g.inspect_pin == "D0" and (g.live.levels["D0"], g.bits["Q0"]) == (0, 1)
                    assert self.app.workspace.diagram.bottom <= self.app.workspace.board_frame().top
                    self.compare_saved_lights()
                    self.wait(2.1)
                # Clock a copy of D0 while both real lights still show 01.
                self.video.mark("Duet • One practice chip, two real lights")
                self.click((844, 36), 2.3)
                assert g.mode == "sheet" and (g.pin_setting, g.pin_stored) == (0, 1)
                self.click((501, 465), 2.25)
                self.click((633, 465), 2)
                assert list(g.pin_steps) == [("Start", 0, 1), ("Tick", 0, 0), ("Change", 1, 0)]
                # Keep the dummy display's hover and the recorded pointer on the same column.
                with patch.object(pg.mouse, "get_pos", return_value=(560, 575)):
                    self.hover((560, 575), 2.25)
                assert (g.pin_setting, g.pin_stored) == (1, 0) and g.live.actual == "0110"
                self.click((368, 465), 1.7)
                assert list(g.pin_steps) == [("Start", 0, 1)]
                # Try the other chip. On the actual board both bits would change together.
                self.video.mark("Duet • Choose a part by its picture and pin labels")
                self.window_click(part_picker.OPEN.center, 2.5, .7)
                assert g.mode == "part_picker" and list(g.pin_steps) == [("Start", 0, 1)]
                second = next(rect for index, rect in g.part_picker.cards()
                              if g.level.modules[index].pins == ("D1", "Q1"))
                self.window_click(second.center, 2.4, 1.2)
                assert g.mode == "sheet"
                assert g.sheet_module.pins == ("D1", "Q1") and (g.pin_setting, g.pin_stored) == (1, 0)
                self.hover((801, 581), 1.35)
                self.hover((1020, 581), 1.35)
                self.click((501, 465), 2.55)
                assert g.pin_stored == 1 and (g.memory_value(g.bits), g.memory_value(g.next_memory)) == (1, 2)
                self.click((229, 260), 1.6)
                assert g.sheet_module.pins == ("D0", "Q0") and (g.pin_setting, g.pin_stored) == (0, 1)
                PracticeTour(self, FPS).clock_lab()
                self.video.mark(f"{stop_name(i)} • Return to {g.level.title}")
                self.click((1100, 63), .65)
                assert g.mode == "play" and g.stage == stage and g.live.actual == "0110"
                # Leave the pinned chip so Guide shows its two lamp pictures again.
                self.hover((1254, 138), .75)
                assert g.inspected_gate is None and pair_window(g)
                # Both L1 pictures find the same lamp even while its saved value is zero.
                after = tick_panel(pair_window(g), 1)
                self.click(lamp_cell(after, 2, 0).center, 1.45, .9)
                assert g.level.modules[g.view.framed].pins[0] == "L1" and not g.is_lit("L1")
                self.key(pg.K_t)
                self.wait(1.8)
                assert g.is_lit("L1")
                self.click((829, 694), .5)
            elif i == 45 and stage == 1:
                self.click(CARRY.center, 1.7, .95)
                assert g.level.modules[g.view.framed].op == "AND" and g.live.levels["P"] == 1
                self.key(pg.K_t)
                self.wait(2.25)
                assert g.memory_value(g.bits) == 2 and g.live.levels["P"] == 0
                self.click((829, 694), .5)
            elif i == 44:
                if stage == 1:
                    # The next D1 value comes from the previous Q0 and feeds L0's wire.
                    self.find_memory("D1")
                    assert g.level.modules[board.lamp_at(g)].pins[0] == "L0"
                    self.point_at((456, 65), .45)
                self.frame_board(True)
                assert g.tick_key_target
                if stage == 0 and self.app.workspace:
                    self.window_click(TASKS.center, 1.35)
                    self.click(HELP_BUTTON.center, 1.4, .5)
                    visit = g.hint_visit
                    assert visit and visit.wide and visit.title == "Next task"
                    self.key(pg.K_p)
                    self.wait(1.3)
                    self.window_click(visit.controls[2].center, .14, .6)
                    assert g.hint_visit is visit and visit.leaving is not None and not g.bits["Q0"]
                    self.key(pg.K_t)
                    self.wait(2.15)
                    assert not g.hint_visit and not g.hints
                    assert not self.app.workspace.drawer and g.bits["Q0"] and not g.bits["Q1"]
                    assert g.next_memory == {"Q1": 1, "Q0": 1}
                else:
                    self.key(pg.K_t)
                    self.wait(1.55)
            elif "Q0" in g.bits:
                self.click((1141, 532), 1.3)
            else:
                inspect = {7: "N", 8: "P"}.get(i) if self.app.workspace and stage == 0 else None
                self.check(keyboard=i in (26, 12), inspect=inspect)
            assert g.stage == stage + 1, (i, g.stage, g.message)
        if i == 9:
            # The extractor keeps running until the last request drops.
            assert g.ready and extractor_station.command(g) == "1"
            self.frame_board(True)
            for button, signal in ((pg.K_1, "1"), (pg.K_3, "0")):
                self.key(button)
                self.wait(1.5)
                assert extractor_station.command(g) == signal and g.ready
        if i == 45:
            # Seal a real batch on the fourth Tick after the pause and resume.
            self.video.mark("Packing counter • Resume and seal a batch of four")
            assert packing_state(g).count == 3 and g.bits["A"] and g.ready
            self.key(pg.K_1)
            self.wait(1.35)
            self.key(pg.K_t)
            self.wait(1.8)
            assert packing_state(g).count == 3 and not g.bits["A"]
            saved = g.snapshot(), g.bits.copy(), g.stage
            self.resume_board("Cartons 3/4   ·   Paused", "finish the level or keep counting")
            assert (g.snapshot(), g.bits, g.stage) == saved and g.ready
            self.key(pg.K_1)
            self.wait(1.55)
            assert g.bits["A"] and packing_state(g).count == 3
            self.key(pg.K_t)
            self.wait(1.8)
            assert g.memory_value(g.bits) == 0
            assert packing_state(g).sealed and not g.hints
        if i == 20:
            # Try the same hold as in the challenge preview, this time on the player's own wiring.
            for key, count in ((pg.K_1, 1), (pg.K_2, 1), (pg.K_2, 2)):
                self.key(key)
                self.wait(1.65)
                assert g.memory_value(g.next_memory) == count
                self.key(pg.K_t)
                self.wait(1.85)
                assert g.memory_value(g.bits) == count
        for j in range(1, len(g.probes)):
            if i == 22:
                # Show why polarity matters, then correct it with the same contacts.
                self.key(pg.K_m)
                self.wait(.9)
                self.click(board.point(g.pins["+"]), 1.1)
                self.click(board.point(g.pins["M"]), 2.5)
                assert not g.measured and math.isclose(g.manual_reading[0], 4)
                self.hover((372, 642), .55)
                self.key(pg.K_s)
                self.wait(2.5)
                assert math.isclose(g.manual_reading[0], -4)
                self.click(STATION_ROWS[0].center, 2.2, .55)
                assert g.view.zoom > 1.5 and g.tips[0] == g.pins["M"]
                self.click((830, 694), .37)
            elif i == 23:
                # Find the crest, then try holding it again while comparing both waves.
                if j == 1:
                    self.click((1183, 370), 2.25, .5)
                    assert not g.measured and "Hold crest [Up]" in g.input_message
                    self.hover((984, 312), .65)
                    crest = self.video.frames
                    self.key(pg.K_UP)
                    self.wait(1.9)
                    transmitter = self.visible(board.body(g, 0).center)
                    self.point_at(transmitter, .55)
                    comparison = self.video.frames - 1
                    retry = self.video.frames
                    self.key(pg.K_UP)
                    self.wait(1.85, cursor=transmitter)
                    assert g.comparing_wave and (g.probe_index, g.measured) == (1, 1)
                    assert readout(g.reading, g.now, g.probes[g.probe_index]) == "2.33 V"
                    assert "Hold trough [Down]" in g.input_message
                    self.click(SCOPE_LIVE.center, 1.65, .55)
                    assert g.probe_index == 0 and g.measured == 1
                    self.resume_board("Crest recorded", "Down")
                    assert g.measured == 1
                else:
                    pos = self.visible((1183, 370))
                    trough = self.video.frames + round(.65 * FPS)
                    self.window_click(pos, 1.9, .65)
                    assert (g.probe_index, g.measured) == (2, 2) and not g.input_message
                    assert readout(g.reading, g.now, g.probes[g.probe_index]) == "1.00 V"
                    print(f"Radio mixer frames crest {crest}, comparison {comparison}, retry {retry}, trough {trough}",
                          flush=True)
            elif i == 24:
                # The blue stripe below the board is isolated. Keep red on the tap.
                self.click((837, 35), .8)
                self.click(board.point(g.pins["F2"]), .8)
                self.click(board.RAIL_PADS[TOP_MINUS].center, 1.8, 1.1)
                assert not g.measured and math.isclose(g.manual_reading[0], 2.5)
                # Lift the black handle on the board. Its old reading stays until it lands.
                black = next(base for i, _, base in board.probe_badges(g) if i == 1)
                self.hover(black, 1.15)
                self.click(black, .9)
                assert g.moving_tip == 1 and math.isclose(g.manual_reading[0], 2.5)
                pair = tuple(g.tips)
                self.key(pg.K_s)
                self.wait(1.65)
                assert g.probe_pause[0] == "Swap" and tuple(g.tips) == pair and g.moving_tip == 1
                self.hand_meter_practice()
                self.click(board.RAIL_PADS[LOWER_MINUS].center, 2.6, 1.3)
                assert g.manual_reading is None and g.open_tips == (1,) and not g.measured
                self.explain_open_probe()
                self.key(pg.K_TAB)
                self.wait(1.2)
                assert g.moving_tip == 1
                self.click((987, 332), 1.45, .6)
                self.click(g.view.screen(board.point(g.pins["F1"])), 2.4, .95)
                assert math.isclose(g.manual_reading[0], 0, abs_tol=1e-9)
                self.click((830, 694), .65)
            else:
                if i == 25:
                    self.close_up("Op-amp")
                    self.click((830, 694), .5)
                self.key(pg.K_v)
                self.wait(2.3)
            assert g.measured == j
        assert g.ready, (i, g.message)
        if i == 20:
            self.reshape_lighthouse_wire()
        self.frame_board(True)
        if i == 3:
            self.compare_shorter_wire()
        else:
            self.check()
        if g.mode == "dock_transfer":
            self.play_dock_transfer()
        elif i == reef_check.STOP:
            self.play_reef_check()
        elif i == rescue_clock.STOP:
            self.play_rescue_clock()
        assert g.mode == "win" and g.best[i] == (3 if i else 0), (i, g.mode, g.message)
        if i == 0 and self.app.workspace and not g.c.reduced_motion:
            self.tutorial_victory()
            return
        self.wait(2.35)
        if i == 27:
            self.play_ferry_lanterns()
        if i == 47:
            self.resume_tag_reader()
        if i == parcel_sorter.SPLIT_CHANNEL:
            self.play_parcel_sorter()
        if i == BALANCE_BRIDGE:
            self.play_scale_bench()
        if i == 6:
            # Take the optional route using the same highlighted key a player sees.
            self.click(RESULT_KEYS[pg.K_DOWN].center, 1.25)
            self.click(RESULT_KEYS[pg.K_RETURN].center, .45)
            assert g.entry and g.entry.label == "Pier bonus level 1"
        elif i == PIER_LABS[-1]:
            # Follow the victory shortcut back to the story after all five bonus levels.
            self.wait(1.25)
            self.key(pg.K_RETURN)
            self.wait(.45)
            assert g.entry and g.entry.label == "Level 7"
        else:
            self.click((751, 619))

    def play_reef_check(self):
        """Try the full fork for both jobs, then reduce current for inspection."""
        g = self.g
        assert g.mode == "reef_check" and g.ready and g.number not in g.best
        check = g.reef_check
        build = g.snapshot()
        self.video.mark("Coral Fork • Measure both lamp settings")
        self.wait(2)
        self.window_click(reef_check.TESTS[0].center, 2.6, .55)
        assert check.last_test == (0, 0, False) and not check.finished
        self.key(pg.K_2)
        self.wait(1.6)
        self.window_click(reef_check.TESTS[0].center, 2.6, .55)
        assert check.receipts == [2, None]
        self.key(pg.K_2)
        self.wait(1.6)
        self.window_click(reef_check.TESTS[1].center, 2.6, .55)
        assert check.finished and g.snapshot() == build and g.number not in g.best
        self.key(pg.K_RETURN)
        self.wait(1.25)
        assert g.mode == "win" and g.snapshot() == build

    def play_rescue_clock(self):
        """Show why an overlapping edge fails before sampling the distress signal alone."""
        g = self.g
        assert g.mode == "rescue_clock" and g.ready and g.number not in g.best
        transfer = g.rescue_clock
        build = g.snapshot(), g.bits.copy(), g.stage, g.hints
        fault = g.alert, g.checked_hole, g.missed_tick, g.circuit.error
        score = g.path.read_bytes()
        expected_grade = g.rating
        signals = tuple(zip(*transfer.signals, strict=True))
        self.video.mark("Freeze frame • Catch the rescue signal")
        self.wait(2.6)

        wrong = signals.index((1, 1))
        self.window_click(rescue_clock.SLOTS[wrong].center, 1.15, .55)
        self.window_click(rescue_clock.ACTION.center, 2.65, .45)
        assert transfer.tested == wrong and not transfer.passed
        assert tuple(trace[-1].lamp for trace in transfer.report) == ("1", "1")
        assert g.path.read_bytes() == score

        chosen = signals.index((1, 0))
        self.window_click(rescue_clock.SLOTS[chosen].center, 1.45, .55)
        self.window_click(rescue_clock.ACTION.center, 3.5, .45)
        assert transfer.tested == chosen and transfer.phase == "finish"
        distress, flash = (trace[-1] for trace in transfer.report)
        assert (distress.data, distress.stored, distress.lamp) == (0, 1, "1")
        assert (flash.data, flash.stored, flash.lamp) == (0, 0, "0")
        assert build == (g.snapshot(), g.bits, g.stage, g.hints)
        assert fault == (g.alert, g.checked_hole, g.missed_tick, g.circuit.error)
        assert g.path.read_bytes() == score and g.number not in g.best
        self.window_click(rescue_clock.ACTION.center, .95, .55)
        assert g.mode == "win" and g.best[rescue_clock.STOP] == expected_grade
        assert build == (g.snapshot(), g.bits, g.stage, g.hints)

    def play_scale_bench(self):
        """Let the same empty reading lead to two different cargo diagnoses."""
        g = self.g
        assert g.mode == "win" and g.best[g.number] == 3 and score_visible(g)
        files = g.path, g.drafts.path

        def saved_result():
            return (g.snapshot(), g.best.copy(), g.rating, g.stage, g.measured, g.hints, tuple(g.tips or ()),
                    tuple(path.read_bytes() if path.exists() else None for path in files))

        before = saved_result()
        bonus = next(button for button in g.victory_buttons() if button.label.startswith("Try scale bench"))
        self.video.mark("Scale bench • Compare two scales before choosing a repair")
        self.window_click(bonus.rect.center, 1.85, .65)
        scene = g.scale_bench
        assert g.mode == "scale_bench" and scene.job == 0
        reference = scene.scale.reference_dock
        fault = 1 - reference

        def log_posts(red, black):
            self.window_click(scene.post_rect(red).center, .4, .3)
            self.window_click(scene.post_rect(black).center, .85, .35)
            self.window_click(scale_bench.PRIMARY.center, 1.05, .36)

        for dock in (0, 1):
            self.window_click(scale_bench.DOCKS[dock].center, .5, .4)
            red, black = (1, 0) if dock == reference else (0, 1)
            log_posts(red, black)
            assert math.isclose(scene.bench.difference(False), 0, abs_tol=1e-9)
        self.window_click(scale_bench.CHOOSE[fault].center, 2.15, .55)
        assert scene.phase == "measure" and scene.feedback.endswith("?")
        for dock, expected in ((fault, 0), (reference, -.11)):
            self.window_click(scale_bench.DOCKS[dock].center, .45, .35)
            self.window_click(scale_bench.CARGO.center, 1.3, .45)
            assert round(scene.bench.reading, 2) == expected
            self.window_click(scale_bench.PRIMARY.center, .95, .36)
        self.wait(1.25)
        self.window_click(scale_bench.CHOOSE[fault].center, 1.15, .5)
        assert scene.phase == "repair" and scene.replacement is None
        self.window_click(scale_bench.REPLACEMENTS[2].center, .6, .36)
        self.window_click(scale_bench.PRIMARY.center, 2.2, .5)
        assert scene.phase == "repair" and tuple(round(abs(v), 2) for v in scene.receipt) == (0, 2.05)
        self.window_click(scale_bench.REPLACEMENTS[0].center, .7, .46)
        self.window_click(scale_bench.EMPTY.center, .55, .33)
        self.window_click(scale_bench.PRIMARY.center, 2.2, .47)
        assert scene.phase == "passed" and not scene.bench.loaded
        assert tuple(round(abs(v), 2) for v in scene.receipt) == (0, .11)

        self.video.mark("Scale bench • Find the taps on the next work order")
        first_posts = tuple(scene.post_rect(i).center for i in range(3))
        self.window_click(scale_bench.PRIMARY.center, 1.25, .48)
        assert scene.job == 1 and scene.phase == "measure"
        assert first_posts != tuple(scene.post_rect(i).center for i in range(3))
        self.window_click(scale_bench.DOCKS[reference].center, .5, .35)
        self.window_click(scale_bench.CARGO.center, .65, .4)
        log_posts(1, 0)
        assert round(scene.bench.reading, 2) == -2.05
        self.window_click(scale_bench.DOCKS[fault].center, .5, .42)
        self.window_click(scale_bench.CARGO.center, .65, .4)
        log_posts(0, 2)
        assert scene.bench.difference(True) is None
        self.key(pg.K_r)
        self.wait(.35)
        self.window_click(scene.post_rect(1).center, .85, .34)
        self.window_click(scale_bench.PRIMARY.center, 1.7, .48)
        assert round(scene.bench.difference(True), 2) == .11
        self.window_click(scale_bench.CHOOSE[reference].center, .85, .48)
        assert scene.phase == "repair" and scene.replacement is None
        self.window_click(scale_bench.REPLACEMENTS[0].center, .65, .44)
        self.window_click(scale_bench.PRIMARY.center, 2.05, .48)
        assert scene.phase == "passed" and tuple(round(abs(v), 2) for v in scene.receipt) == (0, .11)
        self.window_click(scale_bench.PRIMARY.center, 1.25, .55)
        assert g.mode == "win" and g.scale_bench is None and saved_result() == before

    def play_parcel_sorter(self):
        """Retry a real wrong arrival, then send a parcel to each bay."""
        g = self.g
        before = g.snapshot(), g.bits.copy(), g.path.read_bytes()
        bonus = next(button for button in g.victory_buttons() if button.label == "Sort parcels")
        self.video.mark("Parcel sorter • Load and send to two bays")
        self.window_click(bonus.rect.center, 2.3, .65)
        view = g.parcel_sorter
        assert view.signals == ("0", "0")
        self.key(pg.K_2)
        self.wait(1.0)
        assert view.signals == ("0", "0")
        self.key(pg.K_RETURN)
        self.wait(1.7)
        assert not view.sorted and not view.loaded
        self.key(pg.K_2)
        self.wait(.65)
        self.key(pg.K_1)
        self.wait(1.0)
        self.key(pg.K_RETURN)
        self.wait(2.1)
        assert not view.sorted and view.receipt[0] != view.receipt[1]
        self.key(pg.K_2)
        self.wait(1.0)
        self.key(pg.K_RETURN)
        self.wait(2.15)
        assert view.sorted == 1 and not view.loaded
        self.key(pg.K_2)
        self.wait(.75)
        self.key(pg.K_1)
        self.wait(.75)
        self.key(pg.K_RETURN)
        self.wait(2.3)
        assert view.complete
        self.key(pg.K_ESCAPE)
        self.wait(.95)
        assert g.mode == "win" and before == (g.snapshot(), g.bits, g.path.read_bytes())

    def play_ferry_lanterns(self):
        """Use the optional copy to compare calls before and after permission."""
        parent = self.g
        before = parent.snapshot(), parent.bits.copy(), parent.best.copy(), parent.drafts.path.read_bytes()
        bonus = next(button for button in parent.victory_buttons() if button.label == "Try two ferry lanterns")
        self.video.mark("Two ferry lanterns • Compare a call with and without permission")
        self.window_click(bonus.rect.center, 3.2, .65)
        activity = self.g = self.app.campaign
        assert activity is not parent and activity.mode == "ferry_goal"
        self.window_click(ferry_lantern_goal.buttons(False)[2].center, 3.1, .55)
        self.window_click(ferry_lantern_goal.APPLY.center, 2.2, .55)
        assert activity.mode == "play" and activity.live.inputs == "101"

        self.frame_board(True)
        self.click(board.point(activity.pins["P"]), .8, .55)
        self.click(board.point(activity.pins["L1"]), 2.9, .85)
        assert activity.live.actual == "11"
        self.check(keyboard=True)
        assert sum(row.passed for row in activity.circuit.rows) == 5
        tested = activity.marked_case.inputs
        assert tested != activity.live.inputs
        attempt = activity.snapshot(), activity.bits.copy(), activity.drafts.path.read_bytes()
        self.key(pg.K_u)
        self.wait(3.1)
        panel = activity.goal
        assert panel.painted == panel.index and panel.cases[panel.index][0] == tested
        self.key(pg.K_ESCAPE)
        self.wait(.75)
        assert activity.mode == "play"
        assert attempt == (activity.snapshot(), activity.bits, activity.drafts.path.read_bytes())
        self.key(pg.K_u)
        self.wait(.65)
        self.key(pg.K_1)
        self.wait(1.4)
        self.window_click(ferry_lantern_goal.APPLY.center, 2.1, .55)
        assert (activity.live.inputs, activity.live.actual) == ("100", "00")
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_z, mod=pg.KMOD_CTRL))
        self.wait(1.05)
        out = activity.pins["O"]
        used = {h for wire in activity.wires for h in wire}
        placement = next(h for h in (hole(out[1], out[2], row) for row in range(10))
                         if strip(h) == strip(out) and h != out and h not in used)
        self.click(board.point(placement), 1.45, .65)
        self.click(board.point(activity.pins["L1"]), 3.0, .8)
        assert (activity.live.inputs, activity.live.actual) == ("100", "01")
        self.key(pg.K_3)
        self.wait(2.8)
        assert (activity.live.inputs, activity.live.actual) == ("101", "11")
        self.check(keyboard=True)
        assert activity.mode == "win" and len(activity.circuit.rows) == 8
        assert all(row.passed for row in activity.circuit.rows)
        self.wait(3.2)
        self.window_click(activity.victory_buttons()[2].rect.center, 1.8, .55)
        self.g = self.app.campaign
        assert self.g is parent and parent.mode == "win"
        assert before == (parent.snapshot(), parent.bits, parent.best, parent.drafts.path.read_bytes())

    def reshape_lighthouse_wire(self):
        """Keep the two plugs fixed while moving the visible lead around a busy board."""
        g, workspace = self.g, self.app.workspace
        self.frame_board(True)
        wire = normalized_wire(g.pins["Q1"], g.pins["L1"])
        route = board.paths(g)[wire]
        contacts = (g.wires.copy(), g.bits.copy(), g.live.actual)
        midpoints = (((a[0] + b[0]) // 2, (a[1] + b[1]) // 2) for a, b in pairwise(route))
        select = next(point for point in midpoints if board.target_at(g, point) == (None, wire))
        self.video.mark("Lighthouse FSM • Reshape a wire between the same plugs")
        self.click(select, 1.1, .55)
        assert g.selected == wire
        self.window_click(TOOLS.center, 1.0, .55)
        self.window_click(workspace.reshape_control.center, 2.2, .6)
        bend = next(point for point in ((885, 375), (871, 375), (870, 366))
                    if board.reshape_wire(g, wire, g.page, (point,)))
        self.hover(bend, 2.3)
        self.click(bend, 2.5)
        assert g.bend_tool.points == [bend]
        self.key(pg.K_RETURN)
        self.wait(2.5)
        shaped = board.paths(g)[wire]
        assert shaped != route and bend in shaped and not board.retraces_wire(shaped)
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_z, mod=pg.KMOD_CTRL))
        self.wait(2.0)
        assert board.paths(g)[wire] == route
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_y, mod=pg.KMOD_CTRL))
        self.wait(2.55)
        assert board.paths(g)[wire] == shaped
        assert contacts == (g.wires, g.bits, g.live.actual)

    def separate_aurora_lanes(self):
        """Set two bends on a busy board, then find each lead again."""
        g = self.g
        self.frame_board(True)
        self.wait(.8)
        original = g.snapshot(), g.bits.copy(), g.live.actual, g.stage, g.circuit
        signal = normalized_wire(g.pins["A"], g.pins["I"])
        power = normalized_wire(g.pins["+"], g.pins["PWR"])
        original_routes = board.paths(g)
        shapes = (
            (signal, (448, 237), (400, 540)),
            (power, (394, 191), (400, 575)),
        )
        applied = {}
        self.video.mark("Aurora launch • Give two jumpers separate paths")

        for wire, select, bend in shapes:
            self.click(g.view.screen(select), .95, .6)
            assert g.selected == wire
            self.key(pg.K_q)
            self.wait(.95)
            assert g.bend_tool and g.bend_tool.wire == wire
            self.hover(g.view.screen(bend), 1.2)
            self.click(g.view.screen(bend), .85)
            assert g.bend_tool.points == [bend]
            preview = g.bend_tool.path(g.bend_tool.points)
            self.key(pg.K_RETURN)
            self.wait(1.45)
            applied[wire] = board.paths(g)[wire]
            assert applied[wire] == preview and bend in preview and preview != original_routes[wire]
            self.key(pg.K_ESCAPE)
            self.wait(.45)

        assert board.paths(g)[signal] == applied[signal]
        self.click(g.view.screen((559, 478)), 1.45, .55)
        assert g.selected == signal
        self.key(pg.K_ESCAPE)
        self.wait(.35)
        self.inspect_aurora_power_ends(power)

        for remaining in ((signal,), ()):
            self.key(pg.K_z, pg.KMOD_CTRL)
            self.wait(1.25)
            assert tuple(wire for wire, _ in g.wire_shapes) == remaining
        assert original == (g.snapshot(), g.bits, g.live.actual, g.stage, g.circuit)
        assert board.paths(g) == original_routes

        self.video.mark("Aurora launch • Keep the power lead in hand")
        self.click(g.view.screen(shapes[1][1]), 1.05)
        assert g.selected == power
        self.click(WIRE_ENDS[0].center, .85)
        seated = g.start
        assert seated is not None and g.moving_wire == power and g.check_paused and not g.c.keyboard_contact
        self.window_click(PRIMARY.center, 1.8)
        assert g.mode == "play" and (g.start, g.moving_wire) == (seated, power)
        assert "Finish moving the wire" in g.input_message
        self.key(pg.K_ESCAPE)
        self.wait(.95)
        assert g.start is None and g.moving_wire is None and not g.check_paused
        assert original == (g.snapshot(), g.bits, g.live.actual, g.stage, g.circuit)
        assert board.paths(g) == original_routes

    def inspect_aurora_power_ends(self, wire):
        """Use the painted Aim shortcut and Find both plugs without lifting the jumper."""
        g = self.g
        socket = g.pins["PWR"]
        before = (g.snapshot(), g.bits.copy(), g.live.actual, g.stage, g.past.copy(),
                  g.future.copy(), g.drafts.path.read_bytes())
        self.hover(g.view.screen(board.point(socket)), .5)
        self.key(pg.K_w)
        self.wait(1.6)
        assert g.c.keyboard_contact == socket and g.drawn_trace_wire == (socket, wire)
        self.key(pg.K_s)
        self.wait(.9)
        assert g.selected == wire and g.c.keyboard_contact is None and g.start is None
        for end in wire:
            self.key(pg.K_TAB)
            self.wait(1.3)
            assert g.located_end == end and g.selected == wire and g.start is None
        self.key(pg.K_ESCAPE)
        self.wait(.5)
        assert g.mode == "play" and g.selected is None and g.located_end is None and g.start is None
        assert before == (g.snapshot(), g.bits, g.live.actual, g.stage, g.past,
                          g.future, g.drafts.path.read_bytes())

    def tutorial_victory(self):
        """Use the onscreen Select key to choose Map and reach the same next stop."""
        g = self.g

        def tap(key):
            point = RESULT_KEYS[key].center
            self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=point, rel=(0, 0), buttons=(0, 0, 0)))
            for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
                self.app.event(pg.event.Event(kind, pos=point, button=1))
            self.wait(1 / FPS, cursor=point)

        start = self.video.frames
        self.wait(14 / FPS, cursor=RESULT_KEYS[pg.K_RETURN].center)
        assert not score_visible(g)
        skip = self.video.frames
        tap(pg.K_RETURN)
        skipped = g.victory.skipped_at
        assert score_visible(g) and g.mode == "win" and g.entry is None
        tap(pg.K_RETURN)
        assert g.mode == "win" and g.entry is None and g.victory.skipped_at == skipped
        tap(pg.K_RIGHT)
        assert g.victory.focus == 0 and 0 < g.c.animation_time - skipped < .25
        tap(pg.K_RETURN)
        assert g.mode == "map" and g.focus == 1 and g.entry is None
        self.wait(15 / FPS)
        self.key(pg.K_RETURN)
        self.wait(7 / FPS)
        assert g.entry and (g.entry.label, g.entry.verb) == ("Level 1", "Play")
        assert self.video.frames == start + 40
        print(f"Tutorial Map route frames Skip {skip}, repeat {skip + 1}, focus {skip + 2}, Select {skip + 3}",
              flush=True)

    def dismiss(self):
        if self.g.hint_visit:
            self.wait(1.9)
            self.key(pg.K_ESCAPE)
            self.wait(.8)

    def filter_output(self, s):
        """Compare the input with the filter output using a single grounded probe."""
        self.click(BUTTONS["freeze"], 1.2)
        assert s.filter_input and math.isclose(2 * s.read().amplitude, 4)
        workspace = self.app.workspace
        held = s.settings()
        pause = 2.65
        if workspace:
            assert workspace.panels
            first = self.video.frames
            self.key(pg.K_F2)
            self.wait(.4)
            pause -= .4
            assert not workspace.panels and workspace.extent == 1
            print(f"Filter test board expansion frames {first}-{self.video.frames - 1}", flush=True)
        self.click(LOG_OR_NEXT, pause)
        assert s.frozen and not s.logged and "input before" in s.message
        assert s.settings() == held and not s.hints
        if workspace:
            assert self.g.bay.compact_bench_note[0].startswith("Press Space or open Scope [F2]")
            first = self.video.frames - round(pause * FPS)
            print(f"Filter test rejected reading frames {first}-{self.video.frames - 1}", flush=True)
        first = self.video.frames
        self.key(pg.K_SPACE)
        self.wait(1.8)
        assert not s.frozen and s.black == pad("-")
        if workspace:
            assert workspace.panels
            print(f"Filter test Space recovery frames {first}-{self.video.frames - 1}", flush=True)
        self.key(pg.K_TAB)
        self.wait(.85)
        assert s.moving == "red"
        self.click(board.point(pad("B")), 2.05)
        assert s.matches("B-") and s.black == pad("-") and s.hints == 0

    def correct_resistance(self, s, target, value):
        """Compare a direct jumper or a plausible wrong resistor with the requested path."""
        self.click(board.point(pad("A")), 1.85)
        assert math.isclose(s.read().value, 0 if s.number == 8 else value) and not s.matches(s.task.pair)
        self.click(LOG_OR_NEXT, 2.8)
        assert not s.logged and "Move black" in s.message
        self.key(pg.K_TAB)
        self.wait(.85)
        assert s.moving == "black"
        self.click(board.point(pad(target)), .9)
        assert s.matches(s.task.pair) and not s.hints

    def recover_splitter_ground(self, s):
        """Reject reversed probes, then restore ground before moving red to B."""
        bay = self.g.bay
        original = s.settings(), s.history.copy(), s.saved_signal, bay.show_reference
        self.key(pg.K_s)
        self.wait(.2)
        assert s.scope_reversed and s.matches("-A")
        self.click(LOG_OR_NEXT, 1.5)
        rejected = self.video.frames - round(1.5 * FPS)
        assert not s.logged and s.checked_pair and "Choose Swap tips" in s.message
        assert bay.probe_recovery() == SWAP_TIPS and bay.indication is None
        self.click(SWAP_TIPS.center, .33)
        restored = self.video.frames - round(.33 * FPS)
        assert s.matches("A-") and not s.checked_pair and not s.hints
        assert (s.settings(), s.history, s.saved_signal, bay.show_reference) == original
        print(f"Signal splitter reversed Log frames {rejected}-{restored - 1}", flush=True)
        print(f"Signal splitter Swap restored ground frames {restored}-{self.video.frames - 1}", flush=True)

    def compare_traces(self, s):
        """Keep the first observation visible while measuring the second one."""
        bay = self.g.bay
        pair = comparison(s, s.read())
        assert bay.show_reference and pair and not s.hints
        self.wait(1.8)
        if s.number == 20:
            assert pair.limits and pair.saved.frequency == 100 and s.frequency == 2000
            return
        if s.number == 19:
            self.click(REFERENCE.center, 1.4)
            assert not bay.show_reference
            self.key(pg.K_r)
            self.wait(1.5)
            assert bay.show_reference
        self.key(pg.K_SPACE)
        self.wait(.8)
        assert s.frozen
        for key, mark in zip((pg.K_UP, pg.K_DOWN), scope_marks(s.read(), s.scale), strict=True):
            self.key(key)
            self.wait(1.9)
            assert bay.scope_cursor == mark.pos

    def first_wave_control(self, token):
        """Read the big-board cue, then open the instrument to use its control."""
        workspace, bay = self.app.workspace, self.g.bay
        s = bay.session
        choosing_scope = token == "scope"
        if choosing_scope:
            self.window_click(BIG_BENCH.center, .7)
        instrument = "Meter" if choosing_scope else "Scope"
        assert not workspace.panels and not s.frozen
        assert bay.compact_bench_note[0].startswith(f"Open {instrument} [F2]")
        pair = s.red, s.black
        first = self.video.frames
        self.wait(1.5)
        print(f"First wave {instrument} prompt frames {first}-{self.video.frames - 1}", flush=True)
        self.window_click(INSTRUMENT.center, .65)
        assert workspace.panels
        self.click(BUTTONS[token], 1.1)
        assert s.mode == "Scope" and (s.red, s.black) == pair
        assert s.frozen == (token == "freeze")
        if choosing_scope:
            self.window_click(BIG_BENCH.center, .7)
            assert not workspace.panels

    def read_bench(self, number, steps, unit, value, *wave):
        """Take a real reading, including polarity recovery and an early freeze."""
        s = self.g.bay.session
        shortcuts = {
            1: {"+": pg.K_KP_PLUS, "-": pg.K_MINUS},
            2: {"swap": pg.K_s},
            6: {"power": pg.K_p, "Ω": pg.K_2},
            16: {"scope": pg.K_4, "A": pg.K_a, "-": pg.K_MINUS, "freeze": pg.K_SPACE},
        }.get(number, {})
        for token in steps.split():
            self.dismiss()
            if number == 19 and s.index:
                if token == "B":
                    # Keep the existing pause budget before the single-probe move.
                    self.recover_splitter_ground(s)
                    self.key(pg.K_TAB)
                    self.wait(.8)
                    assert s.moving == "red"
                    self.click(board.point(pad("B")), .65)
                else:
                    assert token == "-" and s.matches("B-")
                continue
            if s.task.scale and token == "freeze":
                self.wait(1.3)
                if number == 20 and not s.index:
                    self.filter_output(s)
            if number == 12 and token == "power" and s.current_step() == "power":
                self.click(BUTTONS["swap"], 1.2)
                self.click(BUTTONS["power"], 1.2)
                assert math.isclose(s.read().value, -value)
                self.click(LOG_OR_NEXT, 2.4)
                assert not s.logged and s.powered and "Swap tips" in s.message
                self.key(pg.K_p)
                self.wait(1.55)
                self.key(pg.K_s)
                self.wait(1.25)
                assert not s.powered and s.current_step() == "power"
            if number == 16 and self.app.workspace and token in ("scope", "freeze"):
                self.first_wave_control(token)
            elif token in shortcuts:
                self.key(shortcuts[token])
                self.wait(1.1)
            elif number == 2 and token in ("A", "B"):
                # Preview the socket with a pad key, then place just that probe.
                target = bench_keys.pad_keys(s.rig.points)[ord(token.lower())].center
                self.hover(target, .82)
                tip = s.next_tip
                assert self.g.bay.motion.landing == (tip, pad(token))
                self.click(target, .91)
                assert getattr(s, tip) == pad(token)
            elif number == 3 and token == "e16":
                # Follow B down its copper strip. Compare one unused strip
                # beside it, then place the actual red probe on the free hole.
                self.frame_board(True)
                self.hover(board.point(pad("B")), .65)
                self.key(pg.K_w)
                self.wait(.9)
                for _ in range(3):
                    self.key(pg.K_DOWN)
                    self.wait(.37)
                self.key(pg.K_LEFT)
                self.wait(1.1)
                assert "unused" in self.g.bay.bench_note[0] and not s.red
                self.key(pg.K_RIGHT)
                self.wait(1.2)
                assert board.point(self.g.bay.aim.target) == BUTTONS["e16"]
                if self.app.workspace:
                    w = self.app.workspace
                    assert w.lens.bounds
                    self.key(pg.K_F4)
                    self.wait(1.32)
                    assert w.drawer == "help" and not s.red
                    self.window_click(w.lab_help.resume.center, 1.05, .42)
                    assert w.lens.bounds and board.point(self.g.bay.aim.target) == BUTTONS["e16"]
                    assert not s.hints and not s.red
                self.key(pg.K_RETURN)
                self.wait(.7)
                assert board.point(s.red) == BUTTONS["e16"] and not s.black
            elif number == 3 and token == "C":
                self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_TAB, mod=pg.KMOD_SHIFT))
                self.wait(1.25)
                assert self.g.bay.aim.target == pad("C") and not s.black
                self.key(pg.K_RETURN)
                self.wait(1.1)
                self.frame_board(False)
                assert s.black == pad("C") and not self.g.bay.aim.target
            elif number == 17 and token == "scale":
                # Show why the frozen time base points to Resume, then fit a cycle.
                self.click(BUTTONS["freeze"], 1.5)
                assert s.frozen and not scope_marks(s.read(), s.scale)
                held = s.settings()
                self.key(pg.K_RIGHT)
                self.wait(1.9)
                assert s.blocked_edit and s.settings() == held
                self.key(pg.K_SPACE)
                self.wait(1.05)
                self.click(bench_keys.SCALE[pg.K_RIGHT].center, 1.35)
                assert s.scale == s.task.scale
            elif number == 5 and token == "-":
                # The label is another contact on the same return rail.
                self.click(board.RAIL_PADS[pad("-")[3]].center, .75, .65)
            elif number == 4 and s.index:
                # Keep the first drop in the notebook. Reverse only the second pair.
                contact = {"B": "C", "C": "B"}[token]
                self.click(board.point(pad(contact)), .85)
            elif number == 20 and token == "B":
                # Start on the generator side and follow the correction at the first hold.
                self.click(board.point(pad("A")), .75)
            elif number == 6 and token in ("A", "B"):
                if token == "B":
                    self.click((377, 306), 1.9)
                    assert not s.red and "insulated" in s.message
                self.click((436 if token == "B" else 300, 306), .7, .6)
            elif (number == 8 and token == "E") or (number == 9 and not s.index and token == "C"):
                self.correct_resistance(s, token, value)
            elif number == 12 and token == "A":
                self.click(board.point(hole(0, 5, 4)), 1.45)
                assert not s.powered and not s.checked_pair and "Open loop" in s.current_error()
                self.resume_board("Black E6", "Open loop")
                self.click(BUTTONS["move_black"], .85)
                self.click(board.point(pad("A")), 1.3)
                assert not s.hints and not s.powered and s.current_step() == "power"
            elif number == 14 and token == "D":
                # With power off, catch the pair across the rails and keep the valid red tip.
                self.click(board.point(pad("B")), 2.2)
                assert not s.powered and "Short risk" in s.current_error()
                self.click(LOG_OR_NEXT, 2.4)
                assert not s.logged and s.current_step() == "black"
                self.key(pg.K_TAB)
                self.wait(.85)
                assert s.moving == "black"
                self.click(board.point(pad("D")), 1.65)
                assert s.current_step() == "power" and not s.hints
            else:
                delay = .43
                if unit == "mA" and token != "power":
                    delay = 1.35 if token == s.rig.gap[1] else .87
                self.click(BUTTONS[token] if token in BUTTONS else board.point(pad(token)), delay)
            if s.task.scale and token in ("-", "generator"):
                self.wait(1.4)
                if number == 20 and token == "generator":
                    # The previous scale fits twenty cycles. Read both voltages, then zoom in.
                    self.key(pg.K_SPACE)
                    self.wait(2.8)
                    assert s.frozen and not scope_marks(s.read(), s.scale) and "grid shows 10 ms" in s.guidance()
                    self.key(pg.K_SPACE)
                    self.wait(1.1)
        if number == 4 and s.index:
            assert math.isclose(s.read().value, -value)
            self.wait(1.25)
            self.click(LOG_OR_NEXT, 2.15)
            assert not s.logged and "reversed" in s.message
            self.click(BUTTONS["move_black"], 1.1)
            assert s.moving == "black" and math.isclose(s.read().value, -value)
            self.resume_board("Live   -3.75 V", "Swap tips")
            assert not s.moving and s.checked_pair and s.history == ["1.25 V"] and s.matches("CB")
            self.key(pg.K_s)
            self.wait(2.35)
            assert not s.hints
        if number == 1 and self.app.workspace:
            self.wait(.8)
            self.key(pg.K_TAB)
            self.wait(.75)
            assert s.moving == "red"
            self.video.mark("First volts • Compare the meter connections")
            self.key(pg.K_F1)
            self.wait(3.25)
            assert self.g.bay.screen == "guide" and s.moving == "red"
            bay = self.g.bay
            self.window_click(bench_keys.GUIDE[pg.K_RIGHT].center, 3.25)
            assert bay.guide_mode == "Ω"
            for mode in ("mA", "V"):
                self.point_at(bay.guide_tabs()[mode][1].center, 3.5)
                assert bay.guide_mode == mode and not self.g.hint_visit
                assert s.mode == "V" and s.moving == "red" and s.matches("+-")
            self.window_click(bench_keys.GUIDE[pg.K_RETURN].center, .24)
            self.wait(1.87)
            assert self.g.hint_visit.illustration.mode == "V"
            self.window_click(END_DEMO.center, 1.03)
            assert not self.g.hint_visit and self.g.bay.screen == "guide"
            self.window_click(bench_keys.GUIDE[pg.K_ESCAPE].center, .88)
            assert not self.app.workspace.panels and s.matches("+-")
            self.hover(board.point(pad("A")), 1.3)
            assert self.g.bay.motion.landing == ("red", pad("A")) and s.read().value == 5
            positive = self.visible(board.point(pad("+")))
            self.window_click(BENCH_HELP.center, 1.2)
            self.click(BENCH_HINT.center, .92, .55)
            assert self.g.hint_visit.wide and not s.hints and s.matches("+-")
            visit = self.g.hint_visit
            self.window_click(visit.controls[2].center, .12, .75)
            assert visit.leaving is not None and s.moving == "red"
            self.window_click(positive, 1.18, .12)
            assert not self.g.hint_visit and not s.hints
            assert not s.moving and s.matches("+-")
            self.window_click(INSTRUMENT.center, 1)
            assert self.app.workspace.panels
        reading = s.read()
        assert not reading.error and reading.unit == unit and math.isclose(reading.value, value)
        if wave:
            assert math.isclose(reading.amplitude, wave[0]) and reading.frequency == wave[1]
            if s.index:
                self.compare_traces(s)
        if number == 16:
            high, low = scope_marks(reading, s.scale)
            self.wait(1.4)
            self.click(PEAK_BUTTONS[0].center, 1.75, .55)
            assert self.g.bay.scope_cursor == high.pos and not s.logged
            self.click(MARK_TIME.center, 1.25, .45)
            self.click(PEAK_BUTTONS[1].center, 1.1, .5)
            # Keep the existing pause while the larger board presents the measured gap.
            w = self.app.workspace
            if w:
                first = self.video.frames
                self.key(pg.K_F2)
                self.wait(1.5)
                assert not w.panels and self.g.bay.compact_bench_note[0].startswith("Gap")
                print(f"First wave big-board gap frames {first}-{self.video.frames - 1}", flush=True)
            else:
                self.hover((701, 697), 1.5)
            assert (self.g.bay.scope_anchor, self.g.bay.scope_cursor) == (high, low.pos)
            assert math.isclose(low.ms - high.ms, .5)
            self.key(pg.K_m)
            assert self.g.bay.scope_anchor is None and self.g.bay.scope_cursor is None
            if w:
                assert w.panels
        self.wait({"mA": 3, "Ω": 2.3}.get(unit, .8))
        self.dismiss()
        if number == 1 and self.app.workspace:
            self.window_click(BIG_BENCH.center, .8)
        self.click(LOG_OR_NEXT, .65)
        assert s.logged
        if number == 1 and self.app.workspace:
            assert self.g.hint_visit.wide
        self.dismiss()
        self.click(LOG_OR_NEXT, .4)

    def compare_bench(self, number):
        """Use the actual saved probes for a second look before answering."""
        bay = self.g.bay
        saved = bay.session.settings(), bay.session.history.copy(), bay.hints
        wrong_choices = {5: 1}
        if number in wrong_choices:
            self.key(pg.K_1 + wrong_choices[number])
            self.wait(.4)
            self.dismiss()
            assert bay.screen == "question" and bay.last_choice == wrong_choices[number]
            self.wait(2.3)
        readings, return_screen = {
            filter_tuning.LEVEL: (filter_tuning.READINGS.center, "filter_tune"),
            power_audit.LEVEL: (power_audit.READINGS.center, "power_audit"),
            recorder_feed.LEVEL: (recorder_feed.READINGS.center, "recorder_feed"),
            sensor_cartridge.LEVEL: (sensor_cartridge.READINGS.center, "sensor_cartridge"),
        }.get(number, ((460, 268), "question"))
        self.click(readings, 2.15)
        assert bay.displayed.index == 0
        if number == 20:
            self.key(pg.K_UP)
            self.wait(2.15)
            assert bay.scope_cursor and bay.displayed.frequency == 100
        show_turn = self.app.transition is not None and number in (5, 20)
        self.click(bench_keys.REVIEW[pg.K_RIGHT].center, .13 if show_turn else 1.9)
        if show_turn:
            turn = self.app.transition
            assert turn.area == self.app.workspace.board_frame() and turn.direction == 1
            if number == 5:
                for key, index, direction in ((pg.K_LEFT, 0, -1), (pg.K_RIGHT, 1, 1)):
                    self.key(key)
                    self.wait(.13)
                    assert bay.displayed.index == index
                    assert (turn.area, turn.direction) == (self.app.workspace.board_frame(), direction)
            self.wait(1.77)
        assert bay.displayed is bay.session and bay.displayed.index == 1
        if number == 20:
            self.key(pg.K_UP)
            self.wait(2.15)
            assert bay.scope_cursor and bay.displayed.frequency == 2000
        self.key(pg.K_RETURN)
        self.wait(1.8)
        assert bay.screen == return_screen
        if number in wrong_choices:
            assert bay.last_choice == wrong_choices[number] and bay.session.message == bay.session.lab.question.clue
        assert (bay.session.settings(), bay.session.history, bay.hints) == saved

    def meter_lesson(self):
        """Try each guide's last example and check the real probes stay put."""
        visit = self.g.hint_visit
        real = self.g.bay.session
        initial = real.settings(), real.history.copy(), real.hints
        for page in range(len(visit.lines)):
            assert self.g.hint_visit is visit and visit.page == page
            self.wait(5.3)
            if page + 1 == len(visit.lines):
                demo = visit.illustration
                example = demo.example
                assert example is not real and example.mode == real.task.mode
                if demo.mode == "V":
                    assert example.read().value == -5
                    self.key(pg.K_s)
                    self.wait(2.25)
                    assert example.read().value == 5
                elif demo.mode == "Ω":
                    assert example.read().error.startswith("OL")
                    self.key(pg.K_b)
                    self.wait(2.25)
                    assert math.isclose(example.read().value, 1000)
                elif demo.mode == "mA":
                    assert math.isclose(example.read().value, -5)
                    for key, step in ((pg.K_p, "swap"), (pg.K_s, "power"), (pg.K_p, "log")):
                        self.key(key)
                        self.wait(1.65)
                        assert example.current_step() == step
                    assert math.isclose(example.read().value, 5)
                else:
                    for key, ring in zip((pg.K_UP, pg.K_DOWN), scope_marks(example.read(), example.scale), strict=True):
                        self.key(key)
                        self.wait(1.55)
                        assert demo.cursor == ring.pos
            self.key(pg.K_RETURN)
        self.wait(.8)
        assert not self.g.hint_visit
        assert (real.settings(), real.history, real.hints) == initial

    def sensor_field_test(self):
        """Move the red probe from the supply to an informative sensor tap."""
        bay = self.g.bay
        assert bay.screen == "sensor_check"
        field = bay.sensor
        bench = field.bench
        self.video.mark("Sensor check • Find the faulty tap")
        self.wait(2.8)

        self.click(board.point(pad("+")), .82)
        self.click(board.point(pad("-")), 1.12)
        assert math.isclose(bench.read().value, 5)
        self.click(sensor_check.LOG.center, 2.25)
        assert not field.witness and bay.number not in bay.best

        self.click(sensor_check.MOVE["red"].center, .78)
        self.click(board.point(pad("B")), 1.45)
        assert (bench.red, bench.black) == (pad("B"), pad("-"))
        measured = bench.read().value
        self.click(sensor_check.LOG.center, 2.3)
        assert field.witness and bay.number not in bay.best

        suspect = 0 if measured > 2.5 else 1
        self.click(sensor_check.TAGS[suspect].center, 1.6)
        assert field.tagged and bay.number not in bay.best
        self.click(sensor_check.LOG.center, .85)

    def run_power_audit(self):
        """Compare feed and branch current on one installed setup."""
        bay = self.g.bay
        assert bay.screen == "power_audit"
        audit = bay.audit
        self.video.mark("Power audit • Keep both trays warm")
        self.wait(2)
        self.click(power_audit.GAPS["feed"].center, .75)
        self.click(power_audit.TEST.center, 1.9)
        assert audit.receipts["feed"] > audit.plan.limit and not audit.ready

        tray = audit.plan.adjustable
        self.click(power_audit.SWITCHES[tray].center, 1)
        self.click(power_audit.TEST.center, 2)
        assert audit.receipts["feed"] < audit.plan.limit and not audit.ready
        self.click(power_audit.GAPS[tray].center, .7)
        self.click(power_audit.TEST.center, 2)
        assert audit.receipts[tray] == 0 and not audit.ready

        self.click(power_audit.SWITCHES[tray].center, .7)
        self.click(power_audit.LOADS[-1].center, .75)
        self.click(power_audit.TEST.center, 1.75)
        assert audit.receipts[tray] < power_audit.MIN_CURRENT
        self.click(power_audit.LOADS[2].center, 1)
        for location in (tray, "B" if tray == "A" else "A", "feed"):
            self.click(power_audit.GAPS[location].center, .7)
            self.click(power_audit.TEST.center, 1.2)
        assert audit.ready and bay.number not in bay.best
        self.wait(1.4)
        self.click(power_audit.TEST.center, .9)

    def match_the_cartridge(self):
        bay = self.g.bay
        assert bay.screen == "sensor_cartridge"
        check = bay.cartridge
        self.video.mark("Lost label • Measure a replacement cartridge")
        decoy, = (i for i, spare in enumerate(check.plan.cartridges) if spare + check.plan.reference == check.plan.target)
        self.click(sensor_cartridge.SLOTS[decoy].center, .65)
        self.click(sensor_cartridge.POINTS[0].center, .65)
        self.click(sensor_cartridge.POINTS[2].center, .65)
        self.click(sensor_cartridge.LOG.center, 1.35)
        assert check.recorded(decoy, "AC") == check.plan.target and check.inferred(decoy) is None
        self.click(sensor_cartridge.INSTALL.center, 1.55)
        assert not check.ready
        self.click(sensor_cartridge.POINTS[1].center, .72)
        self.click(sensor_cartridge.LOG.center, 1.32)
        assert check.inferred(decoy) != check.plan.target
        right = check.plan.cartridges.index(check.plan.target)
        self.click(sensor_cartridge.SLOTS[right].center, .8)
        self.click(sensor_cartridge.LOG.center, 1.32)
        assert check.inferred(right) == check.plan.target
        self.click(sensor_cartridge.INSTALL.center, 1.22)
        assert check.ready
        self.click(sensor_cartridge.FINISH.center, .92)

    def time_the_camera(self):
        bay = self.g.bay
        assert bay.screen == "cargo_camera"
        camera = bay.camera
        self.video.mark("Count cycles • Time the cargo camera")
        self.click(cargo_camera.TEST.center, 1.6)
        assert not camera.ready and set(camera.last_capture) - set(camera.plan.target)
        first, second, third, *_ = camera.plan.target
        for slot in (first, third):
            self.click((camera.x(slot), cargo_camera.ROW_TARGET), .8)
        assert not camera.measured
        self.wait(1.05)
        self.click(cargo_camera.RESET.center, .65)
        for slot in (first, second):
            self.click((camera.x(slot), cargo_camera.ROW_TARGET), .9)
        assert camera.measured
        self.click(cargo_camera.DIAL[camera.plan.interval - 1].center, 1.1)
        assert not camera.ready
        self.click(cargo_camera.TEST.center, 1.8)
        assert camera.ready
        self.click(cargo_camera.FINISH.center, .8)

    def recorder_power(self):
        bay = self.g.bay
        assert bay.screen == "recorder_feed"
        check = bay.recorder
        self.video.mark("Hidden ripple • Test a feed for the recorder")
        for index, rect in enumerate(recorder_feed.SIGNALS):
            self.click(rect.center, .95)
            if index == 0:
                self.click(recorder_feed.LOG.center, 1.25)
                self.click(recorder_feed.SCOPE.center, .9)
            self.click(recorder_feed.LOG.center, 1.15)
        bad, = (feed for feed in check.logs if not check.in_range(feed))
        good = 1 - bad
        self.click(recorder_feed.SIGNALS[bad].center, 1)
        self.click(recorder_feed.POWER.center, 1.4)
        assert not check.running
        sample = next(n for n in range(recorder_feed.STEPS + 1) if check.unsafe_sample(bad, n))
        graph = recorder_feed.GRAPH
        x = graph.left + round(sample / recorder_feed.STEPS * (graph.w - 1))
        self.click((x, graph.centery), 1.4)
        self.click(recorder_feed.LOG.center, 1.15)
        assert check.witness == (bad, sample)
        self.click(recorder_feed.SIGNALS[good].center, .9)
        self.click(recorder_feed.POWER.center, 1.4)
        assert check.ready
        self.click(recorder_feed.FINISH.center, .9)

    def tune_filter(self):
        """Keep a useful signal and remove interference with one measured pair."""
        bay = self.g.bay
        assert bay.screen == "filter_tune"
        trial = bay.tuning
        self.video.mark("Filter test • Tune the receiver")
        self.wait(2.2)
        self.click(filter_tuning.TEST.center, 2)
        assert trial.result.pass_signal and not trial.result.pass_noise
        self.click(filter_tuning.PARTS[0][-1].center, .75)
        self.click(filter_tuning.PARTS[1][-1].center, .85)
        self.click(filter_tuning.TEST.center, 2.2)
        assert not trial.result.pass_signal and trial.result.pass_noise
        assert bay.number not in bay.best
        r, cap = ((2, 2), (2, 1))[trial.job]
        self.click(filter_tuning.PARTS[0][r].center, .9)
        self.click(filter_tuning.PARTS[1][cap].center, 1.2)
        self.click(filter_tuning.TEST.center, 2.3)
        assert trial.ready and bay.number not in bay.best
        self.click(filter_tuning.TEST.center, .9)

    def calibrate_receiver(self):
        bay = self.g.bay
        trial = bay.receiver
        parts = receiver_calibration.SPARES
        assert bay.screen == receiver_calibration.SCREEN
        self.video.mark("Signal splitter • Fit the receiver's range")
        self.click(receiver_calibration.LOG.center, 1.6)
        self.key(pg.K_b)
        self.wait(.8)
        self.click(receiver_calibration.LOG.center, 1.7)
        assert trial.tap_state in ("Too high", "Too low") and not trial.ready
        wrong, right = ((3300, 1500), (3300, 680))[trial.job]
        self.click(receiver_calibration.CHOICES[parts.index(wrong)].center, 1.4)
        assert trial.tap_state == "Previous test"
        self.click(receiver_calibration.LOG.center, 1.7)
        assert trial.tap_state == "Too low" and not trial.ready
        self.click(receiver_calibration.CHOICES[parts.index(right)].center, .9)
        self.click(receiver_calibration.LOG.center, 2.1)
        assert trial.ready and bay.number not in bay.best
        self.click(receiver_calibration.LOG.center, .9)

    def check_dock_sockets(self):
        """Read the socket with reversed probes, then apply the sign at the next dock."""
        bay = self.g.bay
        level = dock_polarity
        trial = bay.dock_job
        assert bay.screen == level.SCREEN
        self.video.mark("Backwards • Check the dock sockets")
        self.wait(1.1)
        round_pad = trial.socket.contacts.index(trial.socket.circle)
        self.click(level.PADS[round_pad].center, .7)
        self.click(level.PADS[1 - round_pad].center, 1.2)
        raw_sign = int(trial.reading < 0)
        self.click(level.PREDICTIONS[raw_sign].center, .75)
        self.click(level.COMMIT.center, 1.65)
        assert trial.tested and not trial.correct and trial.dock_voltage == -trial.reading
        self.click(level.COMMIT.center, .8)
        self.click(level.PREDICTIONS[1 - raw_sign].center, .7)
        self.click(level.COMMIT.center, 1.6)
        assert trial.readings == 1 and bay.number not in bay.best
        self.click(level.COMMIT.center, .85)
        square_pad = trial.socket.contacts.index(trial.socket.square)
        self.click(level.PADS[square_pad].center, .75)
        self.click(level.PADS[1 - square_pad].center, 1.1)
        self.click(level.PREDICTIONS[int(trial.reading < 0)].center, .75)
        self.click(level.COMMIT.center, 1.45)
        assert trial.ready and bay.number not in bay.best
        self.click(level.COMMIT.center, .9)

    def set_display_voltage(self):
        bay = self.g.bay
        trial = bay.display_job
        level = display_voltage
        assert bay.screen == level.SCREEN
        self.video.mark("Split the drop • Set the display input voltage")
        target = level.TARGETS[trial.job]
        if math.isclose(level.read(trial.order, "B", "-"), target):
            self.click(level.SWAP.center, .8)
        for pad in level.PADS[:2]:
            self.click(pad.center, .65)
        self.click(level.LOG.center, 1.7)
        assert math.isclose(level.read(trial.order, *trial.tips), target) and trial.recorded is None
        assert "does not measure the display input" in trial.message
        self.click(level.CLEAR.center, .6)
        for pad in (level.PADS[1], level.PADS[-1]):
            self.click(pad.center, .7)
        self.click(level.LOG.center, 1.45)
        assert trial.recorded is not None and not trial.ready
        self.click(level.SWAP.center, 1.2)
        assert trial.recorded is None and not trial.ready
        self.click(level.LOG.center, 1.65)
        assert trial.ready and bay.number not in bay.best
        self.click(level.FINISH.center, .9)

    def test_pedal_resistor(self):
        bay = self.g.bay
        level = pedal_resistors
        trial = bay.pedal_job
        assert bay.screen == level.SCREEN
        self.video.mark("Two paths • Test one pedal resistor")
        self.wait(1.3)
        self.click(level.LOG.center, 1.5)
        assert "both resistors" in trial.message and not trial.ready
        self.click(level.LINKS[trial.job].center, .8)
        self.click(level.CLEAR.center, .45)
        for pad in (level.PADS["L"], level.PADS["B"]):
            self.click(pad.center, .65)
        self.click(level.LOG.center, 1.6)
        assert level.ohms(level.read(trial.links, *trial.tips)) == "1.00 kΩ"
        assert "other pedal" in trial.message and not trial.ready
        self.click(level.RED_TIP.center, .6)
        self.click(level.PADS[("A", "D")[trial.job]].center, .7)
        self.click(level.LOG.center, 1.65)
        assert trial.ready and bay.number not in bay.best
        self.click(level.FINISH.center, .9)

    def labs(self):
        self.click((816, 35))
        self.enter()
        assert self.g.world == 3
        self.wait(1)
        self.stop(1)
        bay = self.g.bay
        for number, runs in enumerate(LAB_RUNS, 1):
            self.video.mark(f"Meter Bay level {number} • {LABS[number-1].title}")
            self.enter()
            assert bay.screen == "bench" and bay.number == number
            if number in (1, 6, 11, 16):
                self.meter_lesson()
            else:
                self.dismiss()
            self.wait(.9)
            if number == 1:
                self.hover((420, 36), .35)
                if self.app.workspace:
                    self.window_click(BIG_BENCH.center, .9)
                    assert not self.app.workspace.panels
            for reading in runs:
                self.read_bench(number, *reading)
            if number == filter_tuning.LEVEL:
                self.wait(1.7)
                self.compare_bench(number)
                self.tune_filter()
            elif number == power_audit.LEVEL:
                self.wait(1.7)
                self.compare_bench(number)
                self.run_power_audit()
            elif number == recorder_feed.LEVEL:
                self.wait(1.7)
                self.compare_bench(number)
                self.recorder_power()
            elif number == cargo_camera.LEVEL:
                self.wait(1.15)
                self.time_the_camera()
            elif number == sensor_cartridge.LEVEL:
                self.wait(1.25)
                self.compare_bench(number)
                self.match_the_cartridge()
            elif number == dock_polarity.LEVEL:
                self.check_dock_sockets()
            elif number == display_voltage.LEVEL:
                self.set_display_voltage()
            elif number == pedal_resistors.LEVEL:
                self.test_pedal_resistor()
            elif number == receiver_calibration.LEVEL:
                self.calibrate_receiver()
            elif number in ANSWERS:
                self.wait(1.7)
                if number in (5, 10):
                    self.compare_bench(number)
                self.click((336 + 304 * ANSWERS[number], 420))
                if number == sensor_check.LEVEL:
                    self.sensor_field_test()
            assert bay.screen == "win" and bay.best[number] == 3
            self.wait(2.2)
            if number == 3:
                self.click(RESULT_KEYS[pg.K_LEFT].center, .95)
                self.key(pg.K_RIGHT)
                self.wait(.95)
                self.click(RESULT_KEYS[pg.K_RETURN].center, .45)
                assert self.g.entry and self.g.entry.label == "Level 4"
            else:
                self.click((790, 618))
        assert self.g.mode == "map" and sum(bay.best.values()) == 60
        self.wait(1.4)

    def battery_watch(self):
        """Repair the Ferry timetable, isolate one flash, then try a new route."""
        def saves():
            return {name: path.read_bytes() for name in PLAYER_FILES
                    if name != WATCH_PLANS and (path := self.app.output_dir / name).is_file()}

        before = saves()
        campaign = self.app.campaign
        self.video.mark("Battery Watch • Find the missed boat")
        if campaign:
            assert self.app.view == "island" and campaign.mode == "map"
            selection = campaign.world, campaign.focus, campaign.bay.focus
            scores = campaign.best.copy(), campaign.bay.best.copy()
            home = next(rect for rect, action in self.app.canvas.targets if action == self.app.home_screen)
            self.window_click(home.center, 1.35, .45)
        else:
            self.wait(1.4)
        assert self.app.view == "home"
        self.point_at(WATCH.center, .85)
        self.key(pg.K_w)
        self.wait(4.6)
        session = self.app.watch
        ferry = session.draft
        assert ferry.route == FERRY and not any(ferry.plan)
        for shore, time in ((WEST, 1), (EAST, 2), (EAST, 4), (WEST, 6)):
            self.window_click(watch.switch(FERRY, shore, time).center, 1.4, .45)
        draft = ferry.plan, ferry.beats, ferry.history[:], ferry.focus
        watch_save = self.app.output_dir / WATCH_PLANS
        saved_plan = watch_save.read_bytes()
        self.window_click(watch.RUN.center, 3.5, .5)
        assert ferry.time == FERRY.length and ferry.current.guided == {0, 2, 3, 4, 5}
        self.point_at((801, 384), 1.2)  # The red X on West 2, clear of the symbol.
        self.window_click(watch.column(FERRY, 3).center, 3.4, .45)
        assert "Missed West 2" in watch.feedback(ferry)[0]
        self.key(pg.K_LEFT)
        self.wait(1.95)
        assert ferry.time == 2 and "Missed" not in watch.feedback(ferry)[0]
        self.key(pg.K_RIGHT)
        self.wait(2.25)
        assert ferry.time == 3 and "Missed West 2" in watch.feedback(ferry)[0]
        assert ferry.current.guided == {0, 3} and ferry.current.remaining == 3
        self.key(pg.K_ESCAPE)
        self.wait(1.45)
        assert ferry.time == 0
        assert (ferry.plan, ferry.beats, ferry.history, ferry.focus) == draft
        assert watch_save.read_bytes() == saved_plan
        self.video.mark("Battery Watch • Keep a charge for dawn")
        # A separate flash guides West 2, but the fifth flash empties the battery.
        self.window_click(watch.switch(FERRY, WEST, 3).center, 1.6, .55)
        self.window_click(watch.RUN.center, 4, .5)
        assert ferry.time == FERRY.length and len(ferry.current.guided) == len(FERRY.boats)
        assert ferry.current.remaining == 0 and not ferry.won
        self.key(pg.K_ESCAPE)
        self.wait(1.45)
        assert ferry.time == 0
        # One flash at time 2 falls in both west arrival windows.
        self.window_click(watch.switch(FERRY, WEST, 1).center, .9, .5)
        self.window_click(watch.switch(FERRY, WEST, 3).center, .9, .5)
        self.window_click(watch.switch(FERRY, WEST, 2).center, 1.9, .5)
        self.window_click(watch.column(FERRY, 4).center, 2.6, .4)
        assert ferry.time == 4 and ferry.current.remaining == 2
        self.window_click(watch.RUN.center, 3.2, .45)
        assert ferry.time == FERRY.length and ferry.won and ferry.current.remaining == 1

        self.video.mark("Battery Watch • One flash, two boats")
        self.window_click(watch.TEST.center, 3.2, .5)
        practice = session.draft
        assert practice.route == FLASH_TEST
        self.window_click(watch.switch(FLASH_TEST, WEST, 1).center, 1.5, .4)
        self.window_click(watch.STEP.center, 3.1, .4)
        assert practice.current.guided == {0, 1} and practice.current.remaining == 4
        self.window_click(watch.switch(FLASH_TEST, EAST, 2).center, 1.35, .4)
        self.window_click(watch.RUN.center, 2.5, .4)
        assert practice.time == 2 and practice.won
        self.window_click(watch.TEST.center, 1.55, .4)
        assert session.draft is ferry and ferry.time == FERRY.length and ferry.won

        self.video.mark("Battery Watch • A different crossing at the Reef")
        self.window_click(watch.ROUTE.center, 2.8, .5)
        reef = session.draft
        assert reef.route == REEF and not any(reef.plan)
        for shore, time in ((EAST, 2), (WEST, 3), (WEST, 6), (EAST, 6)):
            self.window_click(watch.switch(REEF, shore, time).center, .95, .35)
        self.window_click(watch.RUN.center, 3.25, .45)
        assert reef.time == REEF.length and reef.won and reef.current.remaining == 1
        self.window_click(watch.HOME.center, 1.45, .45)
        assert self.app.view == "home"
        if campaign:
            self.window_click(HOME_CARDS[0].center, 1.45, .45)
            assert self.app.view == "island" and campaign.mode == "map"
            assert selection == (campaign.world, campaign.focus, campaign.bay.focus)
            assert scores == (campaign.best, campaign.bay.best)
        assert self.app.campaign is campaign and saves() == before
        saved = json.loads((self.app.output_dir / WATCH_PLANS).read_text(encoding="utf-8"))
        assert saved == {
            "route": "reef",
            "testing": False,
            "plans": {"ferry": list(ferry.plan), "reef": list(reef.plan), "flash": list(practice.plan)},
        }

    def score_book(self):
        """Check another route, then return to the launch without replaying it."""
        self.click(COUNTER.center, 2.2, .4)
        book = self.g.star_book
        assert book and book.cleared == [len(STORY) - 1, len(PIER_LABS), len(LABS)]
        self.click(BOOK_NEXT.center, .13, .4)
        assert (book.page, self.app.transition.area, self.app.transition.direction) == (1, BOOK_ROWS, 1)
        self.wait(.83)
        self.click(BOOK_PREV.center, .13, .4)
        assert (book.page, self.app.transition.area, self.app.transition.direction) == (0, BOOK_ROWS, -1)
        self.wait(.85)
        self.key(pg.K_END)
        self.wait(1.45)
        self.click(TABS[2].center, 1.65, .45)
        assert book.route == 2 and book.index == 0
        self.click(TABS[0].center, 1.5, .4)
        assert book.route == 0 and book.stops[book.index] == STORY[-1]
        self.click(BOOK_KEYS[pg.K_RETURN][0].center, 2.7, .45)
        assert self.g.entry.verb == "Replay" and self.g.entry.title == ALL_LEVELS[STORY[-1]].title
        self.click(CANCEL.center, 1.2, .5)
        assert self.g.entry is None and self.g.star_book is book and book.stops[book.index] == STORY[-1]
        self.key(pg.K_ESCAPE)
        self.wait(3)

    def fpga_only(self):
        """Record a shorter standalone tour starting at Home, on a new profile."""
        self.app.attach_window()
        self.video.mark("Home • Open the campaign map")
        self.wait(1.2)
        self.window_click(HOME_KEYS[pg.K_RETURN].center, 1.6)
        self.g = self.app.campaign
        PracticeTour(self, FPS).play()
        self.video.finish("Signal Island • FPGA practice and Signal Yard")

    def run(self):
        self.app.attach_window()
        self.video.section("Home and free building")
        self.intro()
        self.first_stop()
        regions = {PIER[0]: "Tutorial and the Pier", LAGOON[0]: "Logic Grove",
                   COVE[0]: "Clockwork Hall", AURORA[0]: "Aurora Atoll"}
        for i in STORY:
            if i in regions:
                self.video.section(regions[i])
            self.solve(i)
            if i == PIER[-1]:
                self.video.section("Pier Bonus Levels")
                for lab in PIER_LABS:
                    self.solve(lab)
        self.video.mark("Homecoming")
        self.story(True)
        assert self.g.mode == "map"
        assert sum(progress(self.g.path).values()) == TOTAL_STARS
        self.wait(2)
        self.video.section("FPGA Practice and Signal Yard")
        PracticeTour(self, FPS).play()
        self.video.section("Meter Bay")
        self.labs()
        self.video.section("Battery Watch")
        self.battery_watch()
        self.video.section("Final score")
        self.video.mark("All levels complete")
        self.click((910, 34))
        self.enter()
        self.wait(1.8)
        self.score_book()
        assert self.g.mode == "map" and not self.g.star_book
        assert self.g.world == 4
        assert self.g.next_destination() is None and self.g.next_star() is None
        assert sum(score for _, _, score in self.g.star_totals()) == TOTAL_STARS + self.g.bay.total
        print(f"Verified {len(STORY)-1} levels, tutorial, {len(PIER_LABS)} Pier bonus levels and {len(LABS)} Meter Bay levels.")
        print(f"Scored {TOTAL_STARS + 60} stars in {self.video.frames / FPS:.1f} seconds of play.")
        self.video.finish()


def main():
    # Redirected Windows logs can otherwise fail midway through a chapter title such as + and −.
    if sys.platform == "win32" and not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fpga", action="store_true", help="Play only the five FPGA missions and six workshops")
    mode.add_argument("--watch", action="store_true", help="Play only the Battery Watch routes and flash test")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir=args.video.parent if args.video else None) as temp:
        run = Run(Path(temp), args.video)
        try:
            if args.fpga:
                run.fpga_only()
            elif args.watch:
                run.app.attach_window()
                run.battery_watch()
                run.video.finish("Signal Island • Battery Watch")
            else:
                run.run()
        finally:
            proc = run.video.encoder
            if proc and proc.poll() is None:
                proc.stdin.close()
                proc.wait()
            pg.quit()


if __name__ == "__main__":
    main()
