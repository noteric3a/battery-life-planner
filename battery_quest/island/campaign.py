"""Signal Island. A standalone breadboarding campaign inside the planner's game loop."""

import json
from collections import deque
from copy import copy
from functools import partial
from pathlib import Path
from typing import NamedTuple

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, MINT, MUTED, RED, TILE, WHITE
from battery_quest.common.wiring import hole, normalized_wire, strip
from battery_quest.island.dock_transfer import DockTransfer
from battery_quest.island import island_board as board
from battery_quest.island import island_polarity, selector_board, short_result, supply_note, wire_reshape, wire_shape_store
from battery_quest.island.route_reference import Reference as SelectorReference
from battery_quest.island.selector_diagnosis import SelectorDiagnosis
from battery_quest.island.selector_round import SELECTOR_BUTTON, SelectorRound
from battery_quest.island import button_sheet, drawing_motion, nano_sheet, packing_counter, part_picker, radio_scanner, six_seven
from battery_quest.island import message_receiver, mooring_harness, rescue_clock, sensor_sampler, switch_control, tag_reader
from battery_quest.island import reef_check
from battery_quest.island import island_dancer as dancer
from battery_quest.island import island_elephant as elephant
from battery_quest.island import island_scenery as scenery
from battery_quest.island.aurora_levels import PAIR_GOALS, SINGLE_GOALS, capture_note
from battery_quest.island.bit_trace import Step
from battery_quest.island.balance_hint import balance_hint, bridge_probe_note
from battery_quest.island.bridge_hint import bridge_hint, bypass_practice
from battery_quest.island.echo_hint import echo_hint, echo_probe_note
from battery_quest.island.ferry_hint import ferry_hint
from battery_quest.island.ferry_lanterns import FERRY
from battery_quest.island.first_signal_hint import first_signal_hint
from battery_quest.island.night_watch_hint import night_watch_hint
from battery_quest.island.parcel_sorter import SPLIT_CHANNEL, ParcelSorter
from battery_quest.island.fixtures import refresh_fixture_flashes
from battery_quest.island.gate_display import gate_buttons
from battery_quest.island.island_art import (
    DEEP,
    EDGE,
    FOAM,
    GUIDE,
    SEA,
    GuideClearance,
    SCHEMATIC_BACK,
    STOPS,
    SUN,
    SWITCH_KEY,
    center,
    ferry,
    point_out,
    schematic,
    shark,
    trail,
    wrap,
)
from battery_quest.island.island_branches import (
    EXPLORE, GAP_BUTTONS, BreakTest, BuoyBanks, branch_picture, draw_branches, draw_first_path, draw_pier_bypass,
    draw_pier_links, first_path, last_series_gap, pier_links, pier_repair, resistor_across_rails,
)
from battery_quest.island.island_check import (
    draw_drawbridge_observations,
    draw_checklist,
    draw_confirmation,
    draw_flow,
)
from battery_quest.island.island_choices import BoardChoices, MODIFIERS, spare_gate
from battery_quest.island.island_circuit import Circuit, module_holes, pin_holes, rail_name, score
from battery_quest.island.island_controls import draw_controls
from battery_quest.island.island_drafts import Drafts, capture
from battery_quest.island.island_editor import BoardEditor, INPUT_KEYS, TRY_TESTED_INPUTS, InputNotice, contact_label
from battery_quest.island.island_entry import LevelEntry, pier_readings
from battery_quest.island.island_gauges import board_meter
from battery_quest.island import clock_lab, gate_lab, gate_practice, led_lab, lesson_zoom, memory_rows, nano_lab, tick_replay
from battery_quest.island import dock_inspection, memory_sheet, not_sheet
from battery_quest.island.island_guide import (
    Example, draw_datasheet, draw_lesson, lesson_key, practice_area, target_row_button,
)
from battery_quest.island.island_hint import EXPLAIN, HELP_BUTTON, PAID_HINT, REVIEW, HintVisit
from battery_quest.island.island_lab_view import MIXER_READY, SCOPE_LIVE, BridgeExample, draw_lab, draw_scope, lab_key
from battery_quest.island.island_labs import ALL_LEVELS, FIRST_LAB, MOORING_REPAIR, REPAIRS
from battery_quest.island.island_levels import BOOT_CAMP, Module, extra_gate, with_gates
from battery_quest.island.island_map import MapView, map_clip, map_target, trail_keys
from battery_quest.island.island_monitor import draw_flight, flight_link, relay_cells
from battery_quest.island.island_meter import (
    LIVE, PROBES, W_SIGNAL, Amplifier, MeterCue, Probe, difference, joined_taps, lead_voltages, meter_cue, open_tip_note,
    preview_note, readout, tip_to_ground,
)
from battery_quest.island.island_motion import EditMotion
from battery_quest.island.island_problem import GoalPreview
from battery_quest.island.island_progress import record_win, retry_progress_save, retry_save, write_progress
from battery_quest.island.island_route import (
    COVE,
    LAGOON,
    METER_DEPARTURE,
    PIER_LABS,
    ROUTES,
    STORY,
    TOTAL_STARS,
    WORLDS,
    chapter,
    current_stop,
    difficulty,
    display_number,
    is_lab,
    is_memory,
    next_stop,
    previous_stop,
    region,
    stop_name,
)
from battery_quest.island.island_stars import StarBook, draw_counter
from battery_quest.island.island_story import Story
from battery_quest.island.island_troubleshooting import (
    checked_contact, explain_label, lessons, marked_contact, review_button, review_target,
)
from battery_quest.island.tide_hint import meter_repair_lead, practice_at
from battery_quest.island.tide_paid_hint import tide_hint
from battery_quest.island.buoy_hint import trace_at
from battery_quest.island.buoy_paid_hint import buoy_hint
from battery_quest.island.coral_paid_hint import coral_hint
from battery_quest.island.reef_hint import reef_hint
from battery_quest.island.radio_hint import radio_hint
from battery_quest.island.tide_sensor_hint import tide_sensor_hint
from battery_quest.island.lamp_closeup import lamp_map
from battery_quest.island.lamp_hint import lamp_at
from battery_quest.island.pier_paid_hint import pier_hint
from battery_quest.island.pair_hint import pair_at
from battery_quest.island.open_hint import open_at
from battery_quest.island.button_hint import button_at
from battery_quest.island.power_hint import power_at, power_clue
from battery_quest.island.nano_closeup import nano_map
from battery_quest.island.nano_hint import nano_at
from battery_quest.island.rail_hint import rail_at
from battery_quest.island.probe_hint import ProbeGuide
from battery_quest.island.row_hint import row_at
from battery_quest.island.series_repair_hint import series_repair_at
from battery_quest.island.short_hint import short_at
from battery_quest.island.capture_hint import capture_at
from battery_quest.island.memory_closeup import memory_map
from battery_quest.island.enable_hint import disabled_gate_at, enable_at
from battery_quest.island.gate_closeup import gate_map
from battery_quest.island.island_sheet import flip_pin, gate_copy_setup, has_board_view, practice_setup, sheet_keys
from battery_quest.island.island_table import (
    TABLE_BUTTON, TEST_CASE_TIME, can_locate, draw_live_inputs, draw_table, reviewed_row, table_key,
)
from battery_quest.island.island_travel import HOSTS, Voyage, read_arrivals
from battery_quest.island.island_trim import shorter_route
from battery_quest.island.island_trials import (
    TRIALS, changed_combination, current_trial, dock_reading, experiment_key, observation, record_trial,
    open_memory_pin, sample_memory, tick_error, tick_trace_label, trial_matches, undriven_clock_inputs,
)
from battery_quest.island.island_tutorial import DockGuide, draw_coach, draw_library_info, draw_objective
from battery_quest.island.island_results import VictoryMenu, choices
from battery_quest.island.island_victory import draw_completion, draw_victory, score_visible
from battery_quest.island.scale_bench import ScaleBench
from battery_quest.island.scale_circuit import BALANCE_BRIDGE
from battery_quest.meter_bay import triple_t
from battery_quest.meter_bay.bench_lessons import LABS
from battery_quest.meter_bay.meter_bay import MeterBay
from battery_quest.sandbox import sandbox_link
from battery_quest.sandbox.sandbox import Sandbox

WORLD_GUIDES = (GUIDE, elephant.NAME, dancer.NAME, triple_t.NAME, six_seven.NAME)
FPGA_MAP = pg.Rect(969, 78, 288, 36)


def guide_portrait(c, guide, x, floor, height, time, *, right=True):
    """Draw the same character on the map, in lessons, and in the gallery."""
    artist = {six_seven.NAME: six_seven, dancer.NAME: dancer, elephant.NAME: elephant, triple_t.NAME: triple_t}.get(guide)
    if artist:
        artist.portrait(c, x, floor, height, time, right=right)
    else:
        shark(c, x, floor, round(height * 1.27), time)


def progress(path):
    """Load valid star scores while keeping earlier saves playable after new levels are added."""
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    result = {}

    def valid(i):
        """Accept only the scores the given stop can actually award."""
        value = data.get(str(i))
        return type(value) in (float, int) and value in ((0,) if i == 0 else (1, 1.5, 2, 2.5, 3))

    # Original saves have a contiguous run of IDs 0–20. Never award phantom
    # stars for intervening new lessons or mistake a lab win for a story win.
    for i in range(FIRST_LAB):
        if not valid(i):
            break
        result[i] = data[str(i)]
    reached = max((display_number(i) for i in result), default=-1)
    for n, i in enumerate(STORY):
        if i > PIER_LABS[-1] and valid(i) and (n <= reached or previous_stop(i) in result):
            result[i] = data[str(i)]
    if 6 in result:
        for i in PIER_LABS:
            if not valid(i):
                break
            result[i] = data[str(i)]
    return result


class LogicCheck(NamedTuple):
    summary: str
    advice: str
    gate: Module | None = None
    tied_high: bool = False
    unwired: bool = False


class Campaign(BoardEditor):
    """Coordinate progression, circuit editing, guide visits and victory screens."""

    meter_button = pg.Rect(776, 16, 147, 40)
    lab_button = pg.Rect(956, 585, 290, 36)
    trace_tick_button = pg.Rect(653, 730, 212, 34)

    ferry_lantern_button = pg.Rect(970, 697, 157, 43)
    show_board_story = True
    task_goal_control = None

    def __init__(self, canvas, output_dir, home, *, settings=None, sandbox_entry=None,
                 ferry_entry=None, ferry_resume=False):
        """Load campaign records and open the island map with the shared drawing canvas."""
        super().__init__()
        self.c = canvas
        self.settings = settings if settings is not None else {}
        self.entry = None
        self.map_preview_drawn = False
        self.star_book = None
        self.wire_review = None
        self.travel = None
        self.guide_backdrop = []
        self.find_pending = None
        self.sheet_module = self.drawn_sheet_module = None
        self.sheet_practice = False
        self.homecoming_map_pending = False
        self.path = Path(output_dir) / "signal-island.json"
        self.arrivals_path = self.path.with_name("signal-arrivals.json")
        self.arrivals = read_arrivals(self.arrivals_path)
        self.arrivals_unsaved = False
        self.home = home
        self.best = progress(self.path)
        self.drafts = Drafts(self.path.with_name("signal-drafts.json"))
        self.save_error = ""
        self.pending_wins = {}
        self.victory = VictoryMenu(self)
        self.parcel_sorter = None
        self.scale_bench = None
        self.deck = self.deck_return = None
        self.time = 0
        self.ink = "Auto"
        self.number = None
        self.dock = None
        self.maps = tuple(MapView({i: STOPS[i] for i in route}) if route else None for route in ROUTES)
        self.bay = MeterBay(self)
        self.sandbox = None
        self.sandbox_entry = sandbox_entry
        self.ferry_entry = ferry_entry
        self.ferry_resume = ferry_resume
        self.sandbox_return = None
        self._logic_check = None
        self.mooring_reading = None
        self.enable_clue = None
        self.power_clue = None
        self.part_reference = None
        self.part_board_preview = False
        if sandbox_entry and self.path.with_name("sandbox.json").is_file():
            self.prepare_logic_board()
        self.show_map()

    @property
    def current(self):
        """Find the next story stop to recommend from the player's best scores."""
        return current_stop(self.best)

    def unlocked(self, i):
        """Check prerequisites without locking out stages reached in an older campaign."""
        if not i or i in self.best or previous_stop(i) in self.best:
            return True
        if is_lab(i):
            return False
        # Existing players can revisit earlier additions and resume an old
        # in-progress puzzle even if a new lesson now comes just before it.
        if i < FIRST_LAB and i - 1 in self.best and i in self.drafts.boards:
            return True
        return any(later in self.best for later in STORY[display_number(i) + 1 :])

    @property
    def story_region(self):
        """Select a backdrop for the active level, including the separate memory chapter."""
        return 3 if is_memory(self.number) else region(self.number)

    @property
    def coast(self):
        """Get the scenery palette and landmarks for this lesson."""
        return scenery.STORY_COASTS[self.story_region]

    @property
    def active_world(self):
        """Use the selected map or the world containing the active level."""
        mode = self.deck_return if self.mode == "fpga" else self.mode
        return self.world if mode in ("map", "bay") else region(self.number)

    @property
    def map_view(self):
        """Return the scroll position and stops for the current world."""
        return self.bay.map_view if self.world == 3 else self.maps[self.world]

    @property
    def guide(self):
        """Pick the host of the current map or level."""
        return WORLD_GUIDES[self.active_world]

    def portrait(self, x, floor, *, on_map=False, height=150):
        """Draw the guide at floor height with the appropriate map or panel scale."""
        guide_portrait(self.c, self.guide, x, floor, 144 if on_map else height, self.now, right=not on_map)

    def visit(self, region, *, stop=None):
        """Focus a world and reveal either a requested stop or the next challenge."""
        self.confirm_restart = False
        self.world = region
        self.c.targets.clear()
        if region == 3:
            if stop is not None:
                self.bay.focus = stop
            self.map_view.reveal(self.bay.focus)
            return
        route = ROUTES[region]
        if stop is None:
            stop = (
                self.current
                if self.current in route
                else next((i for i in route if i not in self.best), route[-1])
            )
        self.focus = stop
        self.map_view.reveal(self.focus)

    def can_travel(self, world):
        """Keep locked maps available to preview and Meter Bay open from the start."""
        return world in (0, 3) or self.unlocked(ROUTES[world][0])

    def start_voyage(self, world, after, *, first_stop=False):
        """Start an arrival scene or a return crossing when changing worlds."""
        docked = world == self.active_world
        if (docked and not first_stop) or not self.can_travel(world):
            return False
        if not self.settings.get("entry_animation", True):
            return False
        voyage = Voyage(self, world, after)
        if (docked or self.c.reduced_motion) and not voyage.first:
            return False
        self.travel = voyage
        self.c.targets.clear()
        return True

    def travel_to(self, world, *, stop=None):
        """Take the ferry to an unlocked map or preview a locked destination."""
        arrival = partial(self.visit, world, stop=stop)
        if not self.start_voyage(world, arrival):
            arrival()

    def latest_draft(self, world):
        """Find the last edited, unlocked challenge in this world."""
        if world == 3:
            return next(reversed(self.bay.drafts.entries), None)
        return next((n for n in reversed(self.drafts.boards) if n in ROUTES[world] and self.unlocked(n)), None)

    def open_tab(self, world):
        """Let a tab's green arrow lead directly to the saved marker."""
        saved = self.latest_draft(world)
        if world in HOSTS and world not in self.arrivals:
            self.travel_to(world, stop=saved)
        else:
            self.visit(world, stop=saved)

    def locked_map_destination(self, stop):
        """Point to the playable start of the route toward a locked stop."""
        return self.next_pier_lab() if is_lab(stop) and 6 in self.best else self.current

    def map_selection(self):
        """Enter previews the ringed stop. A lock leads back to a playable one."""
        if self.world == 3:
            if self.bay.focus > self.bay.current:
                return "Find current level", partial(self.bay.focus_lab, self.bay.current)
            return f"Level {self.bay.focus}", partial(self.bay.request_entry, self.bay.focus)
        if not self.unlocked(self.focus):
            i = self.locked_map_destination(self.focus)
            return f"Find {stop_name(i).lower()}", partial(self.travel_to, region(i), stop=i)
        return stop_name(self.focus), partial(self.request_entry, self.focus)

    def show_stars(self, route=None):
        """Browse the unlocked stops without moving the map or changing a save."""
        if not self.confirm_restart and self.map_view.grab is None:
            self.star_book = StarBook(self, route)
            self.c.targets.clear()

    def map_key(self, event):
        """Follow the displayed trail order, independent of permanent save keys."""
        mod = getattr(event, "mod", 0)
        if self.confirm_restart or mod & (pg.KMOD_CTRL | pg.KMOD_GUI | pg.KMOD_ALT):
            return
        if mod & pg.KMOD_SHIFT and event.key != pg.K_TAB:
            return
        if getattr(event, "repeat", False) and event.key not in (pg.K_LEFT, pg.K_RIGHT):
            return
        if event.key == pg.K_s:
            self.show_stars()
        elif (event.key == pg.K_f and self.map_view.grab is None
              and any(rect == FPGA_MAP for rect, _ in self.c.targets)):
            self.c.press(FPGA_MAP.center)
            self.open_deck()
        elif (event.key == pg.K_u and self.map_view.grab is None
              and any(rect == self.ferry_lantern_button for rect, _ in self.c.targets)):
            self.c.press(self.ferry_lantern_button.center)
            self.open_ferry_lanterns()
        elif self.sandbox_entry and sandbox_link.shortcut(event) and self.map_view.grab is None:
            self.c.press(sandbox_link.MAP.center)
            self.open_logic_board()
        elif event.key in (pg.K_RETURN, pg.K_KP_ENTER):
            _, select = self.map_selection()
            select()
            self.map_view.press(self.c, pg.K_RETURN)
        elif event.key == pg.K_TAB:
            direction = -1 if getattr(event, "mod", 0) & pg.KMOD_SHIFT else 1
            self.open_tab((self.world + direction) % len(WORLDS))
            self.map_view.press(self.c, pg.K_TAB)
        elif self.world == 3 and event.key == pg.K_r:
            if route := self.bay.return_link():
                route[1]()
        elif event.key in (pg.K_LEFT, pg.K_RIGHT):
            route = tuple(self.map_view.stops)
            focus = self.bay.focus if self.world == 3 else self.focus
            step = 1 if event.key == pg.K_RIGHT else -1
            index = min(len(route) - 1, max(0, route.index(focus) + step))
            self.visit(self.world, stop=route[index])
            edge = ("First level" if step < 0 else "Last level") if route[index] == focus else ""
            self.map_view.press(self.c, event.key, edge)

    def remember_arrival(self, world):
        """Save completed welcomes separately from scores and unfinished builds."""
        self.arrivals.add(world)
        self.arrivals_unsaved = not write_progress(self.arrivals_path, sorted(self.arrivals))

    def show_map(self):
        """Save unfinished work and return to the map with a resumable stop selected."""
        self.hint_visit = None
        retry_save(self)
        self.confirm_restart = False
        detail = ""
        if self.number is not None and not self.won:
            self.drafts.save(self)
            if self.moving_tip is not None:
                detail = "Probe returned"
            elif self.moving_wire:
                detail = "Wire end returned"
            elif self.moving is not None:
                detail = "Part returned"
            elif self.start:
                detail = "Loose wire canceled"
        self.reset_tools()
        self.mode = "map"
        self.focus = self.number if self.number is not None and not self.won else self.current
        if self.number is None:
            self.focus = next((i for i in reversed(self.drafts.boards) if self.unlocked(i)), self.current)
        if is_lab(self.number):
            self.focus = (next_stop(self.number) or self.number) if self.won else self.number
        self.world = region(self.focus)
        self.map_view.reveal(self.focus)
        if (self.focus == self.number and not self.won
                and (detail or self.number in self.drafts.boards or self.drafts.error)):
            self.map_view.acknowledge_return(self.focus, detail)
        self.c.targets.clear()

    def resume_saved_lab(self):
        """Focus an unfinished lab at startup when there is no circuit build to resume."""
        if self.focus not in self.drafts.boards and self.bay.drafts.entries:
            self.bay.focus = self.latest_draft(3)
            self.visit(3)

    def restart(self):
        """Require a second press before replacing an unfinished build."""
        if not self.confirm_restart:
            self.confirm_restart = True
            self.c.targets.clear()
            return
        self.request_entry(self.focus, restart=True, confirmed=True)

    def entry_verb(self, i, bay=False):
        """Describe the actual action in both the star book and the preview."""
        if bay:
            resume = i in self.bay.drafts.entries or (i == self.bay.number and self.bay.screen != "win")
        else:
            resume = i in self.drafts.boards or (i == self.number and not self.won)
        if resume:
            return "Resume"
        return "Replay" if i in (self.bay.best if bay else self.best) else "Play"

    def request_entry(self, i, *, restart=False, bay=False, confirmed=False):
        """Preview unlocked destinations without disturbing the current map or victory."""
        confirm = self.mode == "map" or self.settings.get("confirm_entry", True)
        verb = self.entry_verb(i, bay)
        resume = verb == "Resume"
        if bay:
            if i > self.bay.current:
                self.bay.choose(i)
                return
            world, label = 3, f"Level {i}"
            level = LABS[i - 1]
            goal = "Continue with your saved readings and probes." if resume else level.tasks[0].goal
            finished = i in self.bay.drafts.completed
            saved = self.bay.drafts.entries.get(i) or self.bay.drafts.completed.get(i)
            spent = self.bay.drafts.used_hint(i)
            if not resume and finished:
                goal = "Use your saved probe positions and meter settings to take another reading."
            action = partial(self.bay.choose, i, restart=restart)
        else:
            if not self.unlocked(i):
                self.choose(i)
                return
            world, label = region(i), stop_name(i)
            level = ALL_LEVELS[i]
            goal = level.goal
            finished = i in self.drafts.completed
            saved = self.drafts.boards.get(i) or self.drafts.completed.get(i)
            spent = saved and saved["hints"]
            if not resume and finished:
                goal = "Open your finished circuit with its parts and wires in place."
            action = partial(self.choose, i, restart=restart)
        start_over = None
        if restart:
            # Only the map's explicit Discard and restart action has already asked.
            confirm = not confirmed
            verb = "Restart"
            build = "level's saved probes, readings and hints" if bay else "build and its hints"
            goal = f"Clear this {build}? Your best score and other saves stay safe."
        elif resume or finished:
            start_over = partial(self.request_entry, i, bay=bay, restart=True)
            if spent:
                setup = "level setup" if bay else "circuit"
                goal = f"{verb} keeps your {setup} and its hint cost. Choose Start over for a fresh try at three stars."
        self.entry = LevelEntry(self, world, label, i, level, goal, action, verb, record=saved, start_over=start_over)
        if not confirm:
            self.entry.accept()

    def choose(self, i, *, restart=False):
        """Resume an unlocked stop or start its introduction and lesson."""
        retry_save(self)
        self.confirm_restart = False
        self.focus = i
        self.c.targets.clear()
        if not self.unlocked(i):
            return
        if not restart and i == self.number:
            if self.won:
                self.won = self.first_win = False
                self.rescue_clock = None
                self.reef_check = None
            elif self.mode == "map":
                self.drafts.restore_probes(self)
                self.drafts.restore_test(self)
            self.mode = "play"
            if i == rescue_clock.STOP:
                self.resume_rescue_clock()
            elif i == reef_check.STOP:
                self.resume_reef_check()
            elif i == 14 and self.selector:
                self.open_selector()
            return
        self.begin(i)
        if restart:
            self.drafts.save(self)
        elif self.drafts.restore(self):
            if i == rescue_clock.STOP:
                self.resume_rescue_clock()
            elif i == reef_check.STOP:
                self.resume_reef_check()
            elif i == 14 and (self.drafts.boards.get(i) or self.drafts.completed[i]).get("selector") is True:
                self.open_selector()
            return
        if i == 0:
            if i in self.best:
                self.dock.prepare_wiring()
            else:
                self.tell(self.dock.prepare_wiring)
            return
        if i == 14:
            selector_board.install(self)
            self.open_selector()
            if i not in self.best:
                self.tell(self.open_selector)
            return
        if i == mooring_harness.STOP:
            self.seed_mooring()
        if i not in self.best:
            if difficulty(i) == "Super hard":
                self.problem()
            else:
                self.tell(self.teach)
        elif is_lab(i):
            self.teach()

    @property
    def can_select(self):
        """An edited or restored board must still drive the lamp on every row."""
        return (self.number == 14 and self.has_task_help and self.live is not None
                and self.live.actual in ("0", "1") and not self.input_pause and self.tips is None)

    def open_selector(self):
        """Rebind the view to the current inputs on every entry, including Resume."""
        if self.can_select:
            self.selector = SelectorRound(self)
            self.mode = "selector"
            self.c.targets.clear()
        else:
            self.selector = None

    def resume_rescue_clock(self):
        """Rebuild a saved timing test from the previously checked physical circuit."""
        record = self.drafts.boards.get(self.number, {}).get("rescue_clock")
        if not self.ready:
            return
        attempt = rescue_clock.RescueClock.restore(self.circuit, record)
        if attempt:
            self.rescue_clock = attempt
            if record.get("open") is True:
                self.mode = "rescue_clock"
                self.drawn_mode = None

    def resume_reef_check(self):
        """Pick up a saved current test only on a working fork."""
        record = self.drafts.boards.get(self.number, {}).get("reef_check")
        self.reef_check = reef_check.ReefCheck.restore(self, record)
        if self.reef_check and record.get("open") is True:
            self.mode = "reef_check"
            self.drawn_mode = None

    def seed_mooring(self, *, crossed=True):
        """Start with one crossed feed. The original open harness also remains repairable."""
        self.slots = list(MOORING_REPAIR.slots)
        self.wires, tied = mooring_harness.starter(self.level, crossed=crossed)
        self.bits.update({rope: int(rope == tied) for rope in mooring_harness.ROPE_SIGNALS})
        self.update()
        self.message = mooring_harness.START_NOTE if crossed else MOORING_REPAIR.symptom

    def tell(self, after=None, kind="intro"):
        """Play a story scene and continue with the supplied action when it ends."""
        self.mode = "story"
        self.story = Story(self, after or self.return_to_board, kind)
        self.c.targets.clear()

    def begin(self, i, *, base_level=None):
        """Initialize a fresh board, input state and trial history for one stop."""
        self.hint_visit = None
        self.homecoming_map_pending = False
        self.view.reset()
        self.motion.reset()
        self.c.targets.clear()
        self.number = i
        self.base_level = ALL_LEVELS[i] if base_level is None else base_level
        self.level = self.base_level
        self.selector = None
        self.selector_diagnosis = None
        self.dock_transfer = None
        self.rescue_clock = None
        self.reef_check = None
        self.extra_gates = ()
        self.inventory_page = 0
        self.program = "Copy"
        self.dock = DockGuide(self) if i == 0 else None
        self.mode = "play"
        self.won = False
        self.first_win = i not in self.best
        self.switch_open = False
        self.pier_lit_at = {}
        self.fixture_flash_at = {}
        count = len(self.level.modules)
        self.slots = [None] * count
        self.wires = {}
        self.wire_shapes = {}
        self.repair = None
        self.pages = 1
        self.page = 0
        self.hints = 0
        self.shown_hint = 0
        self.hint_page = 0
        self.bits = dict.fromkeys(self.level.inputs.split(), 0)
        self.past = []
        self.future = []
        self.experiments = {}
        self.experiment = None
        self.test_started = None
        self.test_focus = None
        self.reset_tools()
        self.update()

    def teach(self):
        """Open the level's practice circuit or the lab's annotated drawing."""
        if is_lab(self.number):
            self.lab_started = self.now
            self.gain_demo = False
            self.reef_gap = False
            self.tide_bypass = False
            self.mixer_stage = MIXER_READY
            self.bridge_example = BridgeExample() if self.number == 24 else None
            self.lesson_probe = LIVE
            self.mode = "lab"
            self.c.targets.clear()
            return
        self.example = Example(ALL_LEVELS[self.number], self.number)
        self.mode = "lesson"
        self.c.targets.clear()

    def toggle_reef_gap(self):
        """Open the 1 kΩ path on the drawing alone."""
        self.reef_gap = not self.reef_gap

    def toggle_tide_wire(self):
        """Try the Tide sensor repair in the drawing without touching the board."""
        self.tide_bypass = not self.tide_bypass

    def problem(self):
        """Present a challenge specification before the player builds a solution."""
        self.mode = "brief"
        self.preview = GoalPreview(self.number, self.level)
        self.c.targets.clear()

    @property
    def can_explore_paths(self):
        """Wait for a complete attempt and leave loose wires and edits alone."""
        return bool(self.branch_picture and len(self.branch_picture[0].components) == len(self.circuit.parts)
                    and self.can_preview_board and not self.start and not self.view.space)

    @property
    def checked_optical_parallel(self):
        """Detect the checked Optical Link attempt that has two resistor branches."""
        return bool(self.number == 2 and self.pier_checked and self.alert and self.indication
                    and self.branch_picture and self.branch_picture[1] is not None)

    @property
    def checked_buoy_banks(self):
        """The last check marked two lit buoys that share both resistors."""
        return bool(self.pier_checked and self.alert and self.indication and self.branch_picture
                    and isinstance(self.branch_picture[0], BuoyBanks))

    @property
    def path_preview_label(self):
        return "Compare paths [B] · Free" if self.checked_optical_parallel else "Try a break [B] · Free"

    def explore_paths(self):
        if self.can_explore_paths:
            self.preview = BreakTest(self)
            self.mode = "paths"
            self.c.targets.clear()

    @property
    def installing(self):
        """Require the project's fixed parts and allow each player to choose their gates."""
        return any(slot is None and self.level.required(m) for m, slot in zip(self.level.modules, self.slots))

    def gates(self):
        """Open the reusable chip library for a challenge."""
        self.open_choices("gates")

    def open_choices(self, mode):
        """Ignore the former board position until the player actually points at a row."""
        self.pointer = (-1, -1)
        self.mode = mode
        self.choices = BoardChoices(self)
        self.c.targets.clear()

    def pick_gate(self, kind):
        """Offer a new chip as a preview. The library changes only after a valid drop."""
        i = spare_gate(self, kind)
        self.return_to_board()
        if i is None:
            self.reset_tools()
            self.pending_gate = extra_gate(kind, len(self.extra_gates) + 1)
            self.moving = len(self.slots)
            self.show_landing_slot(include_pins=True)
            return
        self.inventory_page = board.card_index(self, i) // board.INVENTORY_PAGE
        self.pick_part(i)
        self.drag = None  # The picker hands the chip to a board click.

    def reset_tools(self, *, keep_inspection=False):
        """Discard an unplaced gate without adding a card or changing the save."""
        self.pending_gate = None
        self.missed_tick = None
        self.blocked_tick_at = None
        self.edit_tick_at = None
        self.checked_hole = None
        self._logic_check = None
        self.mooring_reading = None
        self.pier_checked = False
        self.launch_repair_target = None
        super().reset_tools(keep_inspection=keep_inspection)

    def placement_part(self, i):
        """Use the proposed copy's footprint and labels until it is mounted."""
        return self.pending_gate if i == len(self.slots) else self.level.modules[i]

    def turn_inventory(self, direction):
        """Browse chip cards without moving a part or the breadboard."""
        last = (len(board.inventory_groups(self)) - 1) // board.INVENTORY_PAGE
        self.inventory_page = min(last, max(0, self.inventory_page + direction))
        self.c.targets.clear()

    def firmware(self):
        """Open the controller's three short programs."""
        self.open_choices("firmware")

    def choose_program(self, program):
        """Load a program as an undoable board edit and recompute every output case."""
        # Keep the picker click off the Nano. The chip animates the new program.
        self.c.press_point = None
        self.return_to_board()
        if program == self.program:
            return
        self.record()
        self.reset_tools()
        self.program = program
        self.update()
        self.message = f"Program loaded · {program}. Try both button states."

    def lesson_step(self, step):
        """Present a single lesson step and discard the previous page's click targets."""
        self.example.go_to(step)
        self.c.targets.clear()

    def lesson_next(self):
        """Advance the lesson or return to the board from the last step."""
        if self.example.counting_active:
            self.advance_counting()
        elif self.number == BOOT_CAMP and not self.example.powered:
            self.example.connect_nano()
            self.c.targets.clear()
        elif self.example.step == self.example.last_step:
            self.back()
        else:
            self.lesson_step(self.example.step + 1)

    def inspect_dock(self):
        """Open a fresh dock panel only from the visible lesson end card."""
        if self.mode != self.drawn_mode or self.mode != "lesson":
            return
        rect = dock_inspection.entry_rect(self.example)
        if rect and any(target == rect for target, _ in self.c.targets):
            self.inspection = dock_inspection.DockInspection(self.example.level)
            self.mode = "dock_inspection"
            self.c.targets.clear()

    def advance_counting(self):
        """Advance the binary primer without touching the player's circuit."""
        self.example.counting.advance()
        self.c.targets.clear()

    def review_counting(self):
        """Reopen the previous count or return from the gate diagram."""
        self.example.counting.back()
        self.c.targets.clear()

    def practice_gate(self, index):
        """Use the indicated physical copy, including its own input and output names."""
        self.datasheet(self.level.modules[index])

    def datasheet(self, module=None):
        """Open the level's pin reference and remember which screen to return to."""
        modules = self.level.modules
        if module is None and self.mode == "play" and (index := self.gate_focus.target(self)) is not None:
            self.gate_focus.pin_open(self)
            module = modules[index]
        module = module or next(
            (m for m in modules if m.op in ("MASK", "COPY") or m.pins[0] == "D0"),
            next((m for m in modules if m.op), modules[0]),
        )
        self.sheet_return = self.mode
        self.part_reference = None
        self.part_board_preview = False
        if self.number == 14 and self.sheet_return in ("lesson", "selector"):
            self.selector_reference = SelectorReference()
        self.clock_lab = None
        self.gate_rows = {}
        self.select_pin_demo(module)
        self.sheet_practice = self.focused_practice_available
        self.mode = "sheet"
        self.c.targets.clear()

    def board_datasheet(self):
        """Put the part pictures first when the reference's table rows are compressed."""
        self.datasheet()
        if self.sheet_return == "play" and part_picker.table_size(self.level)[1] < 32:
            self.part_picker = part_picker.PartPicker(self, from_board=True)
            self.mode = "part_picker"

    def toggle_part_reference(self):
        """Keep the chosen part and sample while opening the full level reference."""
        if (self.part_reference and self.mode == self.drawn_mode == "sheet"
                and self.drawn_sheet_module is self.sheet_module):
            self.part_reference = "full" if self.part_reference == "part" else "part"
            self.drawn_sheet_module = None
            self.c.targets.clear()

    def toggle_part_board_preview(self):
        """Switch layouts for the selected part without taking a new sample."""
        if (self.mode == self.drawn_mode == "sheet" and self.drawn_sheet_module is self.sheet_module
                and memory_sheet.part_focus_available(self)):
            self.part_board_preview = not self.part_board_preview
            self.drawn_sheet_module = None
            self.c.targets.clear()

    @property
    def focused_practice_available(self):
        return memory_sheet.focus_available(self) or not_sheet.focus_available(self)

    def toggle_sheet_practice(self):
        """Change the presentation without resetting the selected part or its sample."""
        if (self.mode == self.drawn_mode == "sheet" and self.sheet_module is self.drawn_sheet_module
                and self.focused_practice_available):
            self.sheet_practice = not self.sheet_practice
            self.drawn_sheet_module = None
            self.c.targets.clear()

    def choose_part(self):
        """Browse this sheet's physical copies without resetting the practice part."""
        if (self.mode == self.drawn_mode == "sheet" and self.drawn_sheet_module is self.sheet_module
                and not (self.number == 14 and self.sheet_return in ("lesson", "selector"))):
            self.sheet_practice = False
            self.part_picker = part_picker.PartPicker(self)
            self.mode = "part_picker"
            self.c.targets.clear()

    def compare_current(self):
        """Keep the original experiment intact while trying a separate LED loop."""
        if self.mode == self.drawn_mode and led_lab.available(self):
            self.led_lab = led_lab.CurrentLab(self)
            self.mode = "led_lab"
            self.c.targets.clear()

    def explore_gate(self):
        """Keep discoveries for each chip until this datasheet is closed."""
        module = self.sheet_module
        if (self.mode == self.drawn_mode == "sheet" and module is self.drawn_sheet_module
                and gate_lab.available(self)):
            self.gate_lab = gate_lab.GateLab(self, self.gate_rows.setdefault(module, {}))
            self.mode = "gate_lab"
            self.c.targets.clear()

    def explore_nano(self):
        """Keep the current sheet and its practice settings while visiting the pin map."""
        if (self.mode == self.drawn_mode == "sheet" and self.sheet_module is self.drawn_sheet_module
                and self.sheet_module.is_controller):
            self.nano_lab = nano_lab.PinLab(self)
            self.mode = "nano_lab"
            self.c.targets.clear()

    def copy_nano(self):
        """Only copy a known input word from the displayed, mounted Nano."""
        module = self.sheet_module
        if (self.mode == self.drawn_mode == "sheet" and module is self.drawn_sheet_module
                and module.is_controller and has_board_view(self, module)):
            setup = practice_setup(self, module)
            if setup and setup[0] != self.pin_setting:
                self.select_pin_demo(module)

    def copy_buttons(self):
        """Restore the displayed bank's real button positions and power in practice."""
        module = self.sheet_module
        if (self.mode == self.drawn_mode == "sheet" and module is self.drawn_sheet_module
                and module.is_button):
            setup = practice_setup(self, module)
            if setup is not None and setup != (self.pin_setting, self.pin_enabled):
                self.select_pin_demo(module)

    def copy_gate(self):
        """Copy the displayed gate's known inputs and enable state into practice."""
        module = self.sheet_module
        if (self.mode == self.drawn_mode == "sheet" and module is self.drawn_sheet_module
                and module.op and not module.is_controller):
            setup = gate_copy_setup(self, module)
            if setup is not None and setup != (self.pin_setting, self.pin_enabled):
                self.select_pin_demo(module)

    def open_memory_row(self, row=None):
        """Follow the highlighted target or a specific row, independent of practice and wiring."""
        if self.mode == self.drawn_mode == "sheet" and memory_rows.available(self.level):
            if row is None:
                row = memory_rows.current_row(self)
            self.memory_rows = memory_rows.RowView(self.level, row, self.time)
            self.mode = "memory_rows"
            self.c.targets.clear()

    def copy_memory(self):
        """A queued copy must still belong to this chip and change a reading."""
        module = self.sheet_module
        if self.mode != "sheet" or module is not self.drawn_sheet_module or module.label != "D flip-flop":
            return
        setup = practice_setup(self, module)
        if setup and (setup[0], self.bits[module.pins[1]]) != (self.pin_setting, self.pin_stored):
            self.select_pin_demo(module)

    def compare_memory(self):
        """Open the separate clock trainer while retaining both practice and real bits."""
        if self.mode == "sheet" and self.sheet_module.label == "D flip-flop":
            # Keep the samples while the player checks this sheet between ticks.
            if self.clock_lab is None:
                self.clock_lab = clock_lab.ClockLab()
            self.mode = "clock_lab"
            self.c.targets.clear()

    def replay_tick(self):
        """Replay the last real edge without ticking the board or its practice copy."""
        if self.mode == self.drawn_mode and tick_replay.available(self):
            self.replay = tick_replay.Replay(self)
            self.mode = "tick_replay"
            self.c.targets.clear()

    def open_deck(self):
        """Visit the FPGA trainer without leaving the current map or clock practice."""
        if (self.mode not in ("map", "clock_lab") or self.mode != self.drawn_mode
                or self.entry or self.travel or self.star_book or self.hint_visit):
            return
        if self.mode == "map" and (self.world == 3 or self.confirm_restart or self.map_view.grab is not None):
            return
        if self.deck is None:
            from battery_quest.island.signal_deck import SignalDeck

            self.deck = SignalDeck()
        self.deck_return = self.mode
        self.mode = "fpga"
        self.c.targets.clear()

    def select_pin_demo(self, module):
        """Start practice with the mounted part's values when they can be reproduced."""
        if self.sheet_module is not module:
            self.sheet_practice = False
            self.part_board_preview = False
            self.drawn_sheet_module = None
            self.c.targets.clear()  # A second click must not activate the old part's Copy button.
        self.sheet_module = module
        self.pin_setting, self.pin_enabled = practice_setup(self, module) or (0, True)
        self.pin_enable_level = 0 if self.pin_enabled else None
        # An open D lead stops the clock without clearing the stored Q.
        mounted_memory = module.label == "D flip-flop" and has_board_view(self, module)
        self.pin_stored = self.bits[module.pins[1]] if mounted_memory else 0
        self.pin_started = self.now
        self.pin_tick_at = None
        if module.label == "D flip-flop":
            # Keep the move just before the visible four to join the first traces.
            self.pin_steps = deque([Step("Start", self.pin_setting, self.pin_stored)], maxlen=5)

    @property
    def can_repair(self):
        """Allow the repair challenge only on a fresh, empty lab board."""
        return (
            is_lab(self.number)
            and not self.repair
            and not self.wires
            and self.start is None and self.moving is None and self.tips is None
            and self.pages == 1
            and all(slot is None for slot in self.slots)
        )

    def start_repair(self):
        """Install the lab's faulty example as a single undoable change."""
        if not self.can_repair:
            return
        self.record()
        self.reset_tools()
        self.repair = REPAIRS[self.number - FIRST_LAB]
        self.slots = list(self.repair.slots)
        self.wires = self.repair.wires(self.level)
        self.wire_shapes = {}
        self.update()
        self.return_to_board()

    @property
    def trials(self):
        """List the guided observations required for this level."""
        return () if difficulty(self.number) == "Super hard" else TRIALS.get(self.number, ())

    @property
    def trial(self):
        """Get the next required observation, or None once they are checked off."""
        return current_trial(self)

    @property
    def can_record(self):
        """Return whether the current setup can be recorded by checking it."""
        return "Q0" not in self.bits and trial_matches(self)

    @property
    def check_paused(self):
        """Wait for the tutorial player's jumper to be ready before checking."""
        return super().check_paused or bool(self.dock and self.dock.needs_first_wire)

    @property
    def check_caption(self):
        """Name the board action consistently wherever the player is guided to it."""
        if self.can_log_reading:
            return "Log reading"
        if self.can_record:
            return "Check task"
        if self.ready and (self.trials or self.number in PROBES):
            if self.needs_selector_diagnosis:
                return "Inspect relay"
            if self.needs_rescue_clock:
                return "Test rescue signal"
            return "Finish level"
        return "Check circuit"

    @property
    def needs_selector_diagnosis(self):
        return self.number == selector_board.SELECTOR_STOP and (
            self.selector_diagnosis is None or not self.selector_diagnosis.done
        )

    @property
    def needs_dock_transfer(self):
        return (self.number == 0 and self.ready and not self.best
                and (self.dock_transfer is None or not self.dock_transfer.confirmed))

    @property
    def needs_rescue_clock(self):
        return self.number == rescue_clock.STOP and (
            self.rescue_clock is None or not self.rescue_clock.confirmed
        )

    @property
    def drawbridge_checked(self):
        """Use the checked switch trials only while the current layout still qualifies."""
        return self.number == 3 and bool(self.trials) and self.ready

    @property
    def ready(self):
        """Check that the wiring, demonstrations and required measurements are complete."""
        return (
            not self.circuit.error
            and not self.circuit.bare_leds
            and not self.trial
            and self.measured == len(self.probes) - 1
        )

    @property
    def probes(self):
        """List the prescribed measurement views, starting with the live circuit."""
        return PROBES.get(self.number, (LIVE,))

    @property
    def next_probe_index(self):
        """Prioritize the next required reading before cycling through completed views."""
        if not self.circuit.error and self.measured + 1 < len(self.probes):
            return self.measured + 1
        return (self.probe_index + 1) % len(self.probes)

    @property
    def probe_focus(self):
        """Recheck the recommendation even if Tab arrived before a redraw."""
        if self.number in PROBES and not self.circuit.error and not self.shown_hint:
            if control := self.meter_instruction().control:
                return control
        if self.moving_tip is None and len(self.open_tips) == 1:
            return "Move black" if self.open_tips[0] else "Move red"

    def meter_key(self, key):
        """Only offer the lab shortcut when a working circuit is on the lab meter."""
        if "M" not in self.level.pins:
            return
        if key in (pg.K_UP, pg.K_DOWN, pg.K_v):
            if key == pg.K_v and self.number == 23:
                self.resume_wave()
                return
            if self.number not in PROBES or self.tips is not None or self.circuit.error:
                return
            if "W" in self.pins:
                if key in (pg.K_UP, pg.K_DOWN):
                    self.scope_sample(1 if key == pg.K_UP else 2)
            elif key == pg.K_v:
                self.c.press(self.lab_button.center)
                self.move_probes()
            return
        super().meter_key(key)

    def move_probes(self, index=None):
        """Select a prescribed probe pair and measure the circuit at those contacts."""
        if not self.meter_keys_available:
            return  # A stale button must not drop the lead or part in hand.
        self.reset_tools()
        self.c.targets.clear()
        self.probe_index = self.next_probe_index if index is None else index
        if not self.circuit.error and self.probe_index == self.measured + 1:
            self.measured = self.probe_index
        elif self.circuit.error and self.probe_index:
            self.message = preview_note(self.circuit, self.probes[self.probe_index], self.reading)

    @property
    def reading(self):
        """The selected pair drives the meter and scope from the same solved voltages."""
        return difference(self.lab_leads[self.probe_index])

    @property
    def comparing_wave(self):
        """Compare the real signals while resting over the installed transmitter or its card."""
        if (self.number != 23 or self.mode != "play" or self.tips is not None or "W" not in self.pins
                or not self.meter_keys_available or self.indication or self.circuit.short or self.reading is None):
            return False
        pick = board.part_at if board.BOARD.collidepoint(self.pointer) else board.card_at
        i = pick(self, self.pointer)
        return i is not None and "W" in self.level.modules[i].pins

    def resume_wave(self):
        """Leave the held sample without replaying a task or changing the probes."""
        if (self.mode == "play" and self.number == 23 and self.probe_index
                and self.tips is None and self.meter_keys_available):
            self.c.press(SCOPE_LIVE.center)
            self.move_probes(0)

    def scope_sample(self, index):
        """Explain a wrong peak without changing the held reading or awarding a task."""
        if (self.mode != "play" or "W" not in self.pins or self.tips is not None
                or self.circuit.error or not self.meter_keys_available):
            return
        if self.ready or index == self.next_probe_index or (index <= self.measured and index != self.probe_index):
            self.move_probes(index)
            return
        value = readout(self.reading, self.now, self.probes[index])
        if index == 1:
            self.message = f"Crest recorded at {value}. Hold trough [Down], the lowest point."
        else:
            self.message = f"That’s the trough at {value}. Hold crest [Up], the highest point."
        self.input_notice = InputNotice(self.time, self.message, until_input=True)

    @property
    def red_open(self):
        """Show an unreferenced first tip at the meter stations before black is placed."""
        return ("M" in self.level.pins and self.tips is not None and len(self.tips) == 1
                and not self.circuit.short and tip_to_ground(self.circuit, self.tips[0]) is None)

    def read_tips(self, *, record=True):
        """Measure the player's contacts and credit a matching required observation."""
        probe = Probe("Hand meter", *self.tips)
        self.hand_leads = lead_voltages(self.circuit, probe)
        self.manual_reading = difference(self.hand_leads)
        self.open_tips = tuple(i for i, value in enumerate(self.hand_leads) if value is None)
        if not record or self.circuit.error or self.measured + 1 >= len(self.probes):
            return
        target = self.probes[self.measured + 1]
        if target.accepts(self.circuit, self.tips):
            self.measured += 1
            self.probe_index = self.measured

    @property
    def can_log_reading(self):
        """Undo can put both probes on target without the player taking a new reading."""
        return (
            self.manual_reading is not None
            and self.moving_tip is None
            and self.has_task_help
            and self.measured + 1 < len(self.probes)
            and self.probes[self.measured + 1].accepts(self.circuit, self.tips)
        )

    def evaluate_wiring(self, wires):
        """Use the current switch and program when previewing a moved connection."""
        return Circuit(self.level, self.pins, wires, self.switch_open, program=self.program)

    def update(self, edited=True, *, restoring=False):
        """Rebuild the electrical model and recover the observations for this wiring."""
        self.mooring_reading = None
        if self.wire_shapes:
            self.wire_shapes = wire_shape_store.prune(self.wire_shapes, self.wires, self.pages)
        self.switch_located = False
        self.wire_review = None
        self.indication = None
        self.checked_hole = None
        self.pier_checked = False
        self.missed_tick = None
        self.tick_at = self.tick_pulse_at = None
        self.last_sample = None
        self.blocked_tick_at = None
        self.edit_tick_at = None
        self.tick_key_target = None
        self.edit_clock_target = None
        self.paused_clock = None
        # Trials belong to the tested connections. Undoing a stray lead should
        # restore the observations without rewinding switches, memory or hints.
        if edited and self.experiment is not None:
            self.experiments[self.experiment] = self.stage, self.measured, self.probe_index
        self.pins = pin_holes(self.level, self.slots)
        self.circuit = self.evaluate_wiring(self.wires)
        self.button_power_fix = self.circuit.button_power_repair()
        self.enable_clue = self.enable_diagnosis()
        self.power_clue = power_clue(self)
        self.bridge_bypass = self.number == 24 and joined_taps(self.circuit)
        self.branch_picture = branch_picture(self.number, self.circuit)
        self.first_path = first_path(self.number, self.circuit)
        self.pier_fix = None
        self.series_gap = last_series_gap(self.circuit) if self.number in (2, 4) else None
        if self.level.networks:
            # Closing the second path must not restart the first buoy's beam.
            valid = not self.circuit.error or (self.number == 4 and self.first_path)
            lit = self.circuit.lit if valid and not self.circuit.bare_leds else ()
            start = -1 if restoring else self.time
            self.pier_lit_at = {pin: self.pier_lit_at.get(pin, start) for pin in lit}
        refresh_fixture_flashes(self, restoring=restoring)
        self.signal_at = self.time
        if self.repair:
            self.repair_note = self.repair.guidance(self.circuit, self.slots)
        if self.number in TRIALS or self.number in PROBES:
            key = experiment_key(self.circuit)
            if edited and self.experiment is None and key is not None:
                # The next step is now an observation. Keep purchased wiring
                # tips in the review arrows without hiding the live instructions.
                self.shown_hint = self.hint_page = 0
            self.experiment = key
        if edited or self.experiment is None:
            self.stage, self.measured, self.probe_index = self.experiments.get(self.experiment, (0, 0, 0))
        # Share the same solved pair between the live wave, crest and trough.
        leads = {}
        for probe in self.probes:
            pair = probe.red, probe.black
            if pair not in leads:
                leads[pair] = lead_voltages(self.circuit, probe) if "M" in self.level.pins else ()
        self.lab_leads = tuple(leads[p.red, p.black] for p in self.probes)
        self.amplifier = Amplifier.observe(self.circuit, self.lab_leads[1]) if self.number == 25 else None

    def snapshot(self):
        """Copy the editable board layout without rewinding inputs or earned progress."""
        layout = self.wires.copy(), self.slots.copy(), self.pages, self.page, self.repair
        if self.level.open_gates:
            layout = (*layout, self.extra_gates, self.inventory_page)
        if self.level.programmable:
            layout = (*layout, self.program)
        return (*layout, self.wire_shapes.copy()) if self.wire_shapes else layout

    def save_wire_shapes(self):
        """Autosave a visual edit from the wire tool without updating the circuit."""
        self.drafts.save(self)

    def history(self, redo=False):
        """Undo or redo the layout and restore probes that still have valid contacts."""
        src, dst = (self.future, self.past) if redo else (self.past, self.future)
        if not src:
            notice = self.input_notice
            if notice and (notice.contact or notice.rail or notice.until_input) and self.input_message:
                return  # Keep the current circuit guidance and any associated contact.
            action = "redo" if redo else "undo"
            self.message = f"Nothing to {action}."
            self.input_notice = InputNotice(self.time, self.message)
            return
        layout = src[-1]
        shapes = layout[-1] if len(layout) > 5 and isinstance(layout[-1], dict) else {}
        current = self.snapshot()
        target_board = layout[:-1] if shapes else layout
        current_board = current[:-1] if self.wire_shapes else current
        if (shapes != self.wire_shapes and target_board[:3] == current_board[:3]
                and target_board[4:] == current_board[4:]):
            src.pop()
            dst.append(current)
            self.wire_shapes = shapes.copy()
            return
        probes = self.tips
        before = self.circuit
        self.reset_tools()
        if self.dock and redo and (practice := self.dock.practice_edit()) and practice[0]:
            self.dock.practiced = True
        dst.append(current)
        previous_page = self.page
        src.pop()
        self.wires, self.slots, self.pages, self.page, self.repair, *options = target_board
        self.wire_shapes = shapes.copy()
        if self.page != previous_page:
            self.view.reset()
            self.pointer = self.view.pointer()
        if self.level.open_gates:
            gates, inventory_page, *options = options
            if gates != self.extra_gates:
                self.extra_gates = gates
                self.level = with_gates(self.base_level, gates)
                self.inventory_page = inventory_page
        if self.level.programmable:
            self.program, = options
        self.update()
        self.restore_tips(probes)
        self.short_result = short_result.after_edit(self, before)

    @property
    def placement_paused(self):
        """Automatic placement must not discard a wire end or either probe."""
        return self.start is not None or self.tips is not None

    def place_all(self):
        """Fill open space without silently joining the player's existing terminals."""
        if not self.installing or self.placement_paused:
            return
        self.record()
        self.reset_tools()
        used = {strip(h) for h in self.pins.values()}
        used.update(strip(h) for wire in self.wires for h in wire)
        order = sorted(enumerate(self.level.modules), key=lambda item: not item[1].is_controller)
        for i, part in order:
            if self.slots[i] is not None or part.optional:
                continue
            for candidate in board.suggested_positions(part, self.page):
                contacts = {strip(h) for h in module_holes(part, candidate)}
                if used.isdisjoint(contacts) and self.available(i, candidate):
                    self.slots[i] = candidate
                    used.update(contacts)
                    break
        self.update()
        self.message = ""
        if self.installing:
            self.message = "No unused strips left. Place the remaining parts by hand or add a board."

    def put_back(self, i):
        """Return one part to the library, leaving its jumpers where they were placed."""
        self.reset_tools()
        if i == len(self.slots) or self.slots[i] is None:
            return
        self.record()
        self.slots[i] = None
        self.update()
        self.message = "Part returned to the library. Jumpers stay in their holes."

    def frame_part(self, i, pin=None):
        """Keep the matching card visible even when the board has several pages of gates."""
        if self.level.open_gates:
            self.inventory_page = board.card_index(self, i) // board.INVENTORY_PAGE
        super().frame_part(i, pin)

    def frame_card(self, i):
        """Visit each mounted copy of a card in order, including parts on other boards."""
        target = board.next_copy(self, board.placed_copies(self, i))
        if target is not None:
            self.frame_part(target)

    def part_choice(self, pos):
        i = board.card_at(self, pos)
        if i is not None:
            return board.campaign_card(self, i, pos)

    def frame_station(self, target):
        """Keep the unfinished jumper or meter pair while locating the reading."""
        if target.owner:
            self.frame_part(*target.owner)
        else:
            self.frame_socket(target.hole)

    def frame_socket(self, h):
        """A rail or spare hole need not belong to any mounted part."""
        zoom = self.view.zoom
        if h[1] != self.page:
            self.set_page(h[1])
        area = pg.Rect(0, 0, 96, 96)
        area.center = board.point(h)
        self.view.frame_part(None, area, zoom)
        self.pointer = self.view.pointer()

    @property
    def guided_gap(self):
        """Keep the attached pin in view and help find the new contact."""
        if not self.moving_wire:
            return self.series_gap
        if not self.pier_fix or self.moving_wire != self.pier_fix.wire:
            return
        if self.pier_fix.split:
            back, feed = self.pier_fix.split
            return (back, "-") if self.start == self.pier_fix.end else (feed, "+")
        if self.pier_fix.insert:
            held = self.wiring_circuit.probe(self.start)
            if len(held) == 1:
                return held[0], self.pier_fix.insert.pins[0]

    def lift_end(self, end):
        """Keep the interlock repair in reach after lifting the proven A-side lead."""
        super().lift_end(end)
        self.launch_repair_target = None
        if self.number != 50 or self.swap_offer or not self.marked_case:
            return
        lead = self.circuit.case_wire(self.marked_case)
        if not lead or (lead.wire, lead.hole) != (self.moving_wire, self.start):
            return
        if self.circuit.signal_source(self.circuit.net(end)) != "A":
            return
        target = self.pins["E"]
        proposed = normalized_wire(self.start, target)
        if proposed in self.wires:
            return
        repaired = self.evaluate_wiring(self.replaced_wires(proposed))
        if not repaired.error and not repaired.bare_leds:
            self.launch_repair_target = target

    @property
    def move_destination(self):
        if self.moving_wire and self.repair_origin is self.circuit and self.floating_wired_enable:
            return  # The checked jumper identifies a loose end, leaving EN's signal for the player to choose.
        if self.moving_wire and self.launch_repair_target:
            return self.launch_repair_target
        if self.moving_wire and (gap := self.guided_gap):
            return self.pins[gap[1]]
        return super().move_destination

    def find_gap_pin(self, pin):
        """Show one side of a remaining gap. Leave the actual wire to the player."""
        if not self.can_frame or pin not in (self.guided_gap or ()):
            return
        if pin in ("+", "-"):
            self.frame_socket(self.pins[pin])
        else:
            owner = next(i for i, part in enumerate(self.level.modules) if pin in part.pins)
            self.frame_part(owner, pin)
        self.motion.find(self, pg.Rect(board.point(self.pins[pin]), (1, 1)).inflate(30, 30))
        self.c.targets.clear()

    def gap_instruction(self):
        """Use the same next step on the full board and beside the Find buttons."""
        a, b = self.guided_gap
        if self.moving_wire:
            return "Click the rail to light one buoy." if self.pier_fix.split else "Click the new resistor pin."
        if not self.start:
            return "Click both contacts on the board."
        held = self.circuit.net(self.start)
        if all(held != self.circuit.nodes[p] for p in (a, b)):
            return "Press Esc to release this end."
        other = b if held == self.circuit.nodes[a] else a
        names = {"+": "red +", "-": "blue −"}
        return f"Click the top {names[other]} rail on B1." if other in names else f"Click {other} to finish."

    def draw_series_gap(self):
        """Let the player find the original contact after moving one end of a jumper."""
        c = self.c
        a, b = self.guided_gap
        names = {"+": "red +", "-": "blue −"}
        title = "One gap"
        if self.moving_wire:
            title = "Split loop" if self.pier_fix.split else f"Add {self.pier_fix.insert.ohms:g} Ω"
        center(c, f"{title}   •   {names.get(a, a)} to {names.get(b, b)}", (1101, 530), 17, GOLD)
        circuit = self.wiring_circuit
        origin = circuit.net(self.start) if self.start else None
        attached = "Stays " if self.moving_wire else "Holding "
        for rect, pin in zip(GAP_BUTTONS, (a, b)):
            active = origin == circuit.nodes[pin]
            label = (attached if active else "Find ") + names.get(pin, pin)
            c.button(rect, label, partial(self.find_gap_pin, pin), MINT if active else FOAM, INK)
        center(c, self.gap_instruction(), (1101, 607), 15, WHITE)

    def close_up(self):
        """A campaign card can locate its part even when the player cannot see it."""
        if target := board.station_at(self, self.pointer):
            self.frame_station(target)
            return
        if selection := board.signal_at(self, self.pointer):
            i, _ = selection
            if self.slots[i] is not None:
                self.frame_part(*selection)
            return
        i = board.card_at(self, self.pointer)
        if i is None and board.LIBRARY.collidepoint(self.pointer):
            i = board.lamp_at(self)
        if i is None:
            super().close_up()
        else:
            self.frame_card(i)

    def place_in_view(self, slot):
        """Select the next unused copy once a new part lands on the board."""
        i = self.moving
        from_library = i == len(self.slots) or self.slots[i] is None
        super().place_in_view(slot)
        if from_library and self.moving is None:
            self.moving = next((j for j in board.card_members(self, i) if self.slots[j] is None), None)
            if self.moving is not None:
                self.vertical_placement = board.is_vertical(slot)
                # The pointer is still on the part that just landed. Show the
                # next copy only once the player starts choosing another spot.
                placed = " ".join(self.level.modules[i].pins)
                upcoming = " ".join(self.level.modules[self.moving].pins)
                self.copy_notice = self.pointer, f"Placed {placed}. Click a clear spot for {upcoming} or press Esc."

    def relocate(self, slot):
        """Check the entire footprint before placing or moving the selected part."""
        i = self.moving
        if i is None:
            return
        part = self.placement_part(i)
        if not board.in_bounds(part, slot, self.pages):
            self.message = "Keep all the pins in rows A–J."
            self.alert = True
            return
        blocked = self.occupying_part(i, slot)
        if blocked is not None:
            self.message = "That spot is taken. Move to a clear spot or press Esc."
            self.alert = True
            part = self.level.modules[blocked]
            self.indicate(self.pins[part.pins[0]], f"Blocked by {part.label}. Keep its pins clear.")
            return
        new_gate = i == len(self.slots)
        moved = not new_gate and self.slots[i] is not None
        if new_gate or self.slots[i] != slot:
            self.record()
            if new_gate:
                self.extra_gates = (*self.extra_gates, part.op)
                self.level = with_gates(self.base_level, self.extra_gates)
                self.slots.append(None)
                self.inventory_page = board.card_index(self, i) // board.INVENTORY_PAGE
            self.slots[i] = slot
            self.update()
        self.reset_tools()
        if moved:
            self.message = "Part moved. Jumpers stay in their original holes."

    def tutorial_targets(self, step=None):
        """Highlight the connected strip requested by the current dock lesson."""
        if not self.dock or self.indication:
            return set()
        step = step or self.dock.next_step()
        return {strip(step.contact or self.pins[step.pin])} if step.pin else set()

    @property
    def hint_pages(self):
        """Split the selected hint into individually reviewable wiring steps."""
        return self.paid_hint_pages(self.shown_hint) if self.shown_hint else ()

    def live_paid_hint(self, number):
        if self.number in (1, 2):
            return pier_hint(self, number)
        if self.number == 3:
            return bridge_hint(self, number)
        if self.number == 4:
            return buoy_hint(self, number)
        if self.number == 5:
            return tide_hint(self, number)
        if self.number == 6:
            return coral_hint(self, number)
        if self.number == 7:
            return night_watch_hint(self, number)
        if self.number == 21:
            return reef_hint(self, number)
        if self.number == 22:
            return tide_sensor_hint(self, number)
        if self.number == 23:
            return radio_hint(self, number)
        if self.number == 24:
            return balance_hint(self, number)
        if self.number == 25:
            return echo_hint(self, number)
        if self.number == 26:
            return first_signal_hint(self, number)
        if self.number == 27:
            return ferry_hint(self, number)

    def paid_hint_pages(self, number):
        hint = self.live_paid_hint(number)
        return hint.lines if hint else self.level.hints[number - 1].splitlines()

    def power_note(self, pin, rail):
        """Describe the fault on hover. Find and Move can still point to the exact repair."""
        if self.circuit.wrong_feed(pin, rail):
            return self.circuit.supply_step(pin, rail)
        if self.circuit.spare_rail(pin):
            return f"{pin} reaches an unpowered row."
        return f"Check power at {pin}." if rail == "+" else f"Check the return at {pin}."

    def speech(self):
        """Choose the current hint, instrument guidance or level dialogue for the footer."""
        if self.shown_hint == 1 and self.power_clue and self.number not in (7, 26, 27):
            return self.power_clue.follow_up
        if self.shown_hint:
            return self.hint_pages[self.hint_page]
        if self.tips is not None:
            if self.moving_tip is not None:
                fixed = ("black", "red")[self.moving_tip]
                return f"I’ll hold the {fixed} probe still. Pick a hole for the other probe, or press Esc to cancel."
            if self.circuit.short:
                return "I can’t read a shorted circuit. Choose Check circuit and I’ll point to the problem."
            if not self.tips:
                return "Start with the red probe. Try the 5 V label at the top right of board 1 to test the supply."
            if len(self.tips) == 1:
                if self.red_open:
                    return open_tip_note(self) + " Choose Clear tips, then try the top 5 V label on board 1."
                if self.circuit.net(self.tips[0]) == self.circuit.nodes["-"]:
                    return "Red is on ground. Touch black to the 5 V label on board 1 and watch for a negative reading."
                return "Touch black to the 0 V label on board 1 to measure the red tip relative to ground."
            if self.manual_reading is None and len(self.tips) == 2:
                return open_tip_note(self) + " Try the top 5 V and 0 V labels on B1 to test the meter."
            if len(self.tips) == 2 and self.circuit.net(self.tips[0]) == self.circuit.net(self.tips[1]):
                if (self.amplifier and "3" in self.amplifier.feedback
                        and self.circuit.net(self.tips[0]) == self.circuit.nodes["6"]):
                    return "Pins 6 and 3 are connected together. That explains the zero. Move feedback to the minus input."
                if self.bridge_bypass and self.circuit.net(self.tips[0]) == self.circuit.nodes["M"]:
                    return "Both tips touch the same connection. Zero can hide a bypass. Choose Check circuit to find it."
                return "I see both tips on the same connection. I’ll read zero there even with a working circuit."
            if self.number == 24 and (note := bridge_probe_note(self)):
                return note
            if self.number == 25 and (note := echo_probe_note(self)):
                return note
            return "I’m reading red minus black. Try Swap tips and watch which way the sign goes."
        if self.number in PROBES and self.ready:
            return f"I’ve logged our readings. Take another for free or choose {self.check_caption}."
        if self.trials and self.ready:
            if packing_counter.seal_handoff(self) is not None:
                return "All tasks checked."
            return "All tasks checked. Choose Finish level to save your score, or keep experimenting."
        if self.repair and self.installing:
            return self.repair_note
        if self.bridge_bypass:
            if self.installing:
                return "A wire joins both taps. Place the 330 Ω resistor, then choose Check circuit to find the shortcut."
            red, _ = self.lab_leads[0]
            value, _ = red
            return f"M reads {value:.2f} V, but the taps are joined directly. Choose Check circuit to find the shortcut."
        if self.repair and (self.circuit.error or self.circuit.bare_leds or self.ready):
            return self.repair_note
        if self.amplifier and not self.circuit.short:
            if self.amplifier.negative == "-":
                return "Pin 4 is on the blue 0 V rail. The amplifier needs the separate −5 V supply marked Z."
            if "3" in self.amplifier.feedback:
                return "Pin 6 feeds back to the plus input. Pin 3 needs its own signal from the divider."
        if self.number == 2 and self.series_gap and not self.circuit.lit:
            return "The lamp is dark with one gap left. Close the loop before you check it."
        if self.number:
            if self.power_clue:
                return self.power_clue.question
            if self.selected and not (self.dock or self.wire_marker or self.alert):
                return self.selected_tip()
            return self.level.dialogue
        return self.dock.next_step().tip

    def review(self, direction):
        """Cycle through the original dialogue and previously unlocked hint pages."""
        # Include the original dialogue, then each page of hints already purchased.
        pages = [(0, 0)]
        for tip in range(1, self.hints + 1):
            pages.extend((tip, page) for page, _ in enumerate(self.paid_hint_pages(tip)))
        i = pages.index((self.shown_hint, self.hint_page))
        self.shown_hint, self.hint_page = pages[(i + direction) % len(pages)]

    def hint(self):
        """Unlock the next hint up to the two-star limit and bring in the guide."""
        if self.has_task_help:
            self.task_help()
            return
        self.hints = min(2, self.hints + 1)
        # Reading advice must leave the fault marker and the selected lead intact.
        if not self.missed_tick:
            self.shown_hint = self.hints
            self.hint_page = 0
        if hint := self.live_paid_hint(self.hints):
            self.show_hint(f"Hint {self.hints}", hint.lines, paid=True)
            visit = self.hint_visit
            visit.wait_for_input = True
            visit.illustration = hint
            if self.number in (2, 3, 4, 5, 6, 7, 21, 22, 23, 24, 25, 26, 27):
                # The Guide sidebar can name the exact missing connection.
                visit.board_source = board.BOARD
            if self.number in (7, 26, 27) and not (self.start or self.moving_wire):
                h = self.checked_hole
                if hint.state == "power" and self.power_clue:
                    h = self.pins[self.power_clue.pin]
                elif hint.state == "enable" and not h:
                    h = self.pins["N-"]
                if h and h[1] == self.page and self.view.crop.collidepoint(board.point(h)):
                    visit.spot = h
            return
        clue = self.power_clue if self.hints == 1 else None
        lines = (clue.question, clue.follow_up) if clue else self.level.hints[self.hints - 1].splitlines()
        self.show_hint(f"Hint {self.hints}", lines, paid=True)
        if clue:
            # A paid visit keeps its own timer and controls. Never pan away from a held wire.
            h = self.pins[clue.pin]
            if h[1] == self.page and self.view.crop.collidepoint(board.point(h)):
                self.hint_visit.spot = h
        if self.hints == 2:
            self.hint_visit.supplies = supply_note.supply_rows(ALL_LEVELS[self.number])

    @property
    def has_task_help(self):
        """Keep help free from the first valid setup through the last observation."""
        return (bool(self.trials or self.number in PROBES or self.number in (21, 27))
                and not self.circuit.error and not self.circuit.bare_leds)

    def task_help(self):
        """Use the live controls and return the guide strip to the current task."""
        if not self.has_task_help:
            return  # A stale free button must never spend a star.
        self.shown_hint = self.hint_page = 0
        if self.number == 21:
            hint = reef_hint(self)
            self.show_hint("Reef current", hint.lines)
            self.hint_visit.wait_for_input = True
            self.hint_visit.illustration = hint
            self.hint_visit.board_source = board.BOARD
            return
        if self.number == 7:
            hint = night_watch_hint(self, task=True)
            self.show_hint("Watch signals", hint.lines)
            self.hint_visit.wait_for_input = True
            self.hint_visit.illustration = hint
            self.hint_visit.board_source = board.BOARD
            return
        if self.number == 26:
            hint = first_signal_hint(self, task=True)
            self.show_hint("All tasks checked" if self.ready else "Next task", hint.lines)
            self.hint_visit.wait_for_input = True
            self.hint_visit.illustration = hint
            self.hint_visit.board_source = board.BOARD
            return
        if self.number == 27:
            hint = ferry_hint(self, task=True)
            self.show_hint("Ferry signals", hint.lines)
            self.hint_visit.wait_for_input = True
            self.hint_visit.illustration = hint
            self.hint_visit.board_source = board.BOARD
            return
        if self.ready:
            note = (self.meter_instruction().text if self.moving_tip is not None else
                    "Choose Finish level to save your score. You can still edit the wiring first.")
            self.show_hint("All tasks checked", (note,))
        elif trial := current_trial(self, detailed=True):
            self.show_hint("Next task", (self.clock_pause_reason or trial[1],))
        elif not self.meter_keys_available:
            if self.view.space or self.view.pan_button:
                note = "Stop panning to use the meter."
            elif self.moving is not None:
                note = "Place the part or press Esc to put it back before measuring."
            elif self.selected:
                note = "Press Esc to deselect the wire before measuring."
            else:
                note = "Finish the wire or press Esc to cancel it. Then try the meter."
            self.show_hint("Next reading", (note,))
        elif self.number == 23 and self.tips is None:
            name, key = ("crest", "Up") if not self.measured else ("trough", "Down")
            self.show_hint("Next reading", (f"Close help, then press {key} or choose Hold at the {name}.",))
        else:
            self.show_hint("Next reading", (self.meter_instruction().text,))
        if self.number == 3 and (practice := bridge_hint(self, practice=True)).path:
            self.hint_visit.wait_for_input = True
            self.hint_visit.board_source = board.BOARD
            self.hint_visit.illustration = practice
        elif self.number == 22:
            self.hint_visit.wait_for_input = True
            self.hint_visit.board_source = board.BOARD
            self.hint_visit.illustration = tide_sensor_hint(self, task=True)
        elif self.number == 23:
            self.hint_visit.wait_for_input = True
            self.hint_visit.board_source = board.BOARD
            self.hint_visit.illustration = radio_hint(self, task=True)
        elif self.number == 24:
            self.hint_visit.wait_for_input = True
            self.hint_visit.board_source = board.BOARD
            self.hint_visit.illustration = balance_hint(self, task=True)
        elif self.number == 25:
            self.hint_visit.wait_for_input = True
            self.hint_visit.board_source = board.BOARD
            self.hint_visit.illustration = echo_hint(self, task=True)

    def meter_instruction(self):
        """Use the same lab instructions in the visit, footer and zoom controls."""
        cue = meter_cue(self)
        if cue.pin == "+" and self.page != self.pins["+"][1]:
            if contact := self.local_supply_probe():
                return meter_cue(self, local_supply=(contact, f"+5 V at {board.address(contact)}"))
        if cue.pin and not cue.control and not self.view.crop.collidepoint(board.point(self.pins[cue.pin])):
            return MeterCue(f"Choose Fit below the board to bring {cue.pin} into view.", cue.pin, "Fit")
        return cue

    def local_supply_probe(self):
        """Find a free exposed contact on the real +5 V net of this board."""
        supply = self.circuit.nodes["+"]
        for _, _, col, row in board.CONTACTS:
            h = hole(self.page, col, row)
            if h in self.tips or self.circuit.net(h) != supply:
                continue
            point = board.point(h)
            if self.view.crop.collidepoint(point) and board.target_at(self, point)[0] == h:
                return h

    def review_contact(self, target, crop, circuit, tips):
        """Recheck the painted contact and probe colors before moving the camera or explaining."""
        if (self.drawn_mode != "play" or self.circuit is not circuit or self.view.crop != crop
                or self.tips != tips or self.view.space or not self.can_preview_board
                or review_target(self) != target):
            return
        if not crop.collidepoint(board.point(target)):
            self.gate_focus.clear()
            self.inspecting = None
            self.view.reveal(board.point(target))
            self.pointer = self.view.pointer()
            self.motion.find(self, pg.Rect(board.point(target), (1, 1)).inflate(30, 30))
            # Explain freezes the last frame. Wait for the new crop to be painted.
            self.find_pending = target
            self.c.targets.clear()
        elif tips:
            practice = ProbeGuide(self, target)
            self.show_hint(board.address(target), practice.lines, target=target)
            self.hint_visit.illustration = practice
        else:
            self.explain_fault()

    def waiting_for_find(self, event):
        """Wait for the new camera position before accepting another board gesture."""
        return self.find_pending is not None and event.type in (pg.KEYDOWN, pg.MOUSEBUTTONDOWN, pg.MOUSEWHEEL)

    def explain_fault(self):
        """Review the marked connection without changing the attempt or hint count."""
        if self.drawn_mode == "play" and (target := checked_contact(self)):
            practice = (short_at(self, target) or lamp_at(self, target) or series_repair_at(self, target)
                        or rail_at(self, target) or button_at(self, target) or power_at(self, target)
                        or nano_at(self, target) or open_at(self, target) or enable_at(self, target)
                        or capture_at(self, target) or pair_at(self, target)
                        or practice_at(self, target) or trace_at(self, target) or row_at(self, target))
            lines = practice.lines if practice else lessons(self, target)
            if not practice and (practice := bypass_practice(self, lines)):
                lines = practice.lines
            self.show_hint(board.address(target), lines, target=target)
            self.hint_visit.illustration = practice
            self.hint_visit.part_map = (gate_map(self, target, practice) or lamp_map(self, target, practice)
                                        or memory_map(self, target, practice) or nano_map(self, target, practice))

    def enable_diagnosis(self):
        """Cache the wiring fault, independent of the switch position on display."""
        if not self.level.table or not self.circuit.fault_hole:
            return
        gate = disabled_gate_at(self, self.circuit.fault_hole)
        if gate:
            pin = gate.enable
            if any(row.levels.get(pin) == 1 for row in self.circuit.rows):
                summary = f"NOT disabled in a test. {pin} (EN) goes high."
            else:
                summary = f"No signal at {pin} (EN). Output unknown."
            tied_high = self.circuit.signal_source(self.circuit.nodes[pin]) == "+"
            unwired = self.circuit.unwired(pin)
            if tied_high:
                advice = f"Separate {pin} from red + first."
            elif unwired:
                advice = f"Start a wire at {pin}. What signal should EN get?"
            else:
                advice = f"Follow the marked {pin} connection to see what EN receives."
            return LogicCheck(summary, advice, gate, tied_high, unwired)

    @property
    def logic_check(self):
        """Reuse the last diagnosis while its marker is active."""
        if self.mode == "play" and self.alert and self.indication and self.checked_hole:
            return self._logic_check

    def hint_board(self, *, crop=None, page=None):
        """Capture the clean board at the current zoom or a region of the original wiring."""
        preview = copy(self)
        if page is not None:
            preview.page = page
        preview.c = copy(self.c)
        preview.c.targets = []
        preview.c.screen = pg.Surface(board.BOARD.bottomright, depth=self.c.screen)
        preview.gate_focus = copy(self.gate_focus)
        preview.motion = EditMotion()
        preview.pointer = (-1, -1)
        preview.input_notice = None
        board.draw_board(preview, (), inventory_hover=False)
        if crop is not None:
            return preview.c.screen.subsurface(crop).copy()
        preview.view.draw(preview.c.screen)
        return preview.c.screen.subsurface(board.BOARD)

    def show_hint(self, title, lines, *, target=None, paid=False):
        """Stop panning and let the guide speak over the current board."""
        self.view.release()
        self.hint_visit = HintVisit(self.c, self.guide, title, lines, target=target, paid=paid,
                                    board_help=self.mode == "play" and target is None)
        if self.mode == "play" and (self.tidy_visible or self.tidy_pending_paint):
            self.hint_visit.clean_board = self.hint_board()
        if self.hint_visit.board_help:
            if self.circuit.short or self.circuit.bare_leds or self.open_tips or self.red_open:
                self.hint_visit.mood = "alert"
            elif self.ready:
                self.hint_visit.mood = "warm"

    def advance_hint(self, seconds):
        """Advance the visit and discard its click targets when the guide leaves."""
        if self.hint_visit.advance(seconds):
            self.close_hint()

    def close_hint(self):
        """Expose the circuit after the visit and retire the dialogue hit targets."""
        self.hint_visit = None
        self.c.targets.clear()
        self.c.press_point = None
        self.drawn_mode = None  # Wait for the exposed board to redraw before accepting clicks.

    @property
    def rating(self):
        """Compute stars for this attempt from wire count and hints used."""
        return score(len(self.wires), self.circuit.effective_par, self.hints) if self.number else 0

    @property
    def live(self):
        """Select the truth-table row matching the current inputs and stored bits."""
        return self.row_for(self.bits)

    def row_for(self, bits):
        """Look up a solved switch and memory state without changing the board."""
        if not self.circuit.rows:
            return None
        return self.circuit.rows[int("".join(str(bits[pin]) for pin in self.bits), 2)]

    @property
    def inputs_placed(self):
        """A truth-table row can drive the board once its input parts are present."""
        return all(pin in self.pins for pin in self.bits if not pin.startswith("Q"))

    @property
    def testable_logic(self):
        """A complete circuit can be tried even if its outputs miss the goal."""
        return not self.circuit.bare_leds and (
            not self.circuit.error or bool(self.circuit.failed_cases) or self.circuit.unused_output is not None
        )

    @property
    def numbered_buttons(self):
        """Try a live relay, a gate awaiting its lamp or a button feeding EN."""
        if self.input_pause:
            return ()
        if (self.mode == self.drawn_mode == "play" and self.tips is None and self.alert
                and self.indication and self.marked_case
                and (self.circuit.program_fault or self.allow_marked_input)):
            # These live tests can change inputs while a checked result is marked.
            return gate_buttons(self)
        if self.can_inspect and not self.circuit.bare_leds and not self.circuit.short:
            if (self.testable_logic or self.circuit.enable_fault or self.circuit.open_gate_path(self.live)
                    or (not self.circuit.undriven_buttons and relay_cells(self))):
                return gate_buttons(self)
        return super().numbered_buttons

    def toggle(self, pin):
        """Flip one live input while the player prepares a setup to check."""
        if not self.accept_input(pin):
            return
        self.bits[pin] ^= 1
        self.inputs_changed()
        self.input_response(pin)

    def input_rect(self, index):
        """Give the input bank room for numbered caps. Keep a clear lane for the clock."""
        if "Q0" in self.bits or len(self.bits) > 3:
            return super().input_rect(index)
        width, gap = (78, 14) if len(self.bits) == 3 else (86, 16)
        return pg.Rect(950 + (width + gap) * index, self.input_y, width, 35)

    def inputs_changed(self):
        """Clear feedback from the previous live input setting."""
        self.mooring_reading = None
        self.short_result = None
        # Tick and a switch can arrive before the same paint. Keep the sample for replay.
        self.tick_pulse_at = None
        self.signal_at = self.time
        refresh_fixture_flashes(self)
        self.missed_tick = None
        self.blocked_tick_at = None
        self.indication = None
        self.checked_hole = None
        self.alert = False
        self.message = ""

    def try_inputs(self, pattern):
        """Apply a table row or the input combination reported by a failed test."""
        in_table = self.mode == "table"
        replay = self.mode == "play" and self.alert and self.indication and self.marked_case
        if not in_table and not (replay and replay.inputs == pattern):
            return
        if "Q0" in self.bits or not self.inputs_placed or (in_table and self.testing):
            return
        inputs = dict(zip(self.bits, map(int, pattern), strict=True))
        changed = [pin for pin, value in inputs.items() if value != self.bits[pin]]
        if in_table:
            self.test_focus = int(pattern, 2)
            if not changed:
                return
        self.bits.update(inputs)
        self.inputs_changed()
        if not in_table:
            self.return_to_board()
            if self.can_inspect and pattern in self.circuit.failed_cases:
                self.show_fault(self.live)
        for pin in changed:
            self.motion.press_input(self, pin, table=in_table)

    @property
    def missing_data(self):
        """Name only the clock inputs without a signal, in display order."""
        return " and ".join(undriven_clock_inputs(self.level.outputs, self.live))

    @property
    def next_memory(self):
        """Sample every D pin from the same live row, even when the wiring is wrong."""
        return sample_memory(self.live, self.bits)

    @property
    def editing_clock_board(self):
        """Keep the real clock paused while an edit is held on either live view."""
        return self.mode in ("play", "table") and (
            not can_locate(self) or self.drag is not None or self.view.pan_button is not None or self.view.space
        )

    def explain_clock_pause(self):
        """Acknowledging the pause never samples the input or drops a held part."""
        if self.editing_clock_board:
            self.edit_tick_at = self.time

    @property
    def clock_instruction(self):
        """Explain how to get back to the clock without destroying the pending edit."""
        if self.edit_tick_at is None and self.mode != "table":
            return ""
        return self.clock_pause_reason

    @property
    def clock_pause_reason(self):
        """Keep task and guide directions usable even before the player tries Tick."""
        if "Q0" not in self.bits or not self.editing_clock_board:
            return ""
        if self.view.pan_button or self.view.space:
            return "Stop panning to use Tick."
        if self.moving is not None:
            return "Place the part or press Esc."
        if self.selected:
            return "Press Esc to deselect the wire."
        if self.tips is not None:
            return "Finish probing or press Esc."
        return "Finish the wire or press Esc."

    @property
    def tick_key(self):
        """Offer T for a sampleable clock, even before the lamp path is complete."""
        if self.mode != "play" or "Q0" not in self.bits or self.editing_clock_board or self.next_memory is None:
            return False
        if self.inspecting is not None and self.inspect_pin is None:
            # Moving from a gate to the live controls keeps its diagram up.
            # The visible clock still belongs to the whole circuit.
            if pg.Rect(943, self.input_y - 12, 317, 59).collidepoint(self.pointer):
                return True
            return self.inspected_gate is not None and self.level.modules[self.inspecting].label == "D flip-flop"
        return True

    def tick(self):
        """Sample all connected D inputs together, preserving memory if any are missing."""
        if self.editing_clock_board:
            self.explain_clock_pause()
            return
        self.edit_tick_at = None
        self.missed_tick = None
        sampled = self.live
        pending = self.next_memory
        if pending is None:
            self.pause_tick()
            return
        self.indication = None
        self.blocked_tick_at = None
        old = self.memory_value(self.bits)
        self.last_sample = tick_replay.read(self)
        self.tick_from = old
        self.bits.update(pending)
        self.tick_at = self.tick_pulse_at = self.time
        self.signal_at = self.time
        refresh_fixture_flashes(self)
        self.alert = False
        checked = record_trial(self, previous=old)
        new = self.memory_value(self.bits)
        label = "Count" if len(pending) == 2 else "Bit"
        if self.number in (43, 44, 49, 50):
            label, old, new = "Stored pair", f"{old:02b}", f"{new:02b}"
        self.message = f"{label} held at {new}." if new == old else f"{label} changed from {old} to {new}."
        if self.number == radio_scanner.STOP:
            channel = radio_scanner.channel(self, self.live)
            if channel is not None:
                action = "held" if channel == radio_scanner.channel(self, sampled) else "tuned to"
                self.message = f"Radio {action} {radio_scanner.CHANNELS[channel]}. Q0 = {new}."
        elif self.number == sensor_sampler.STOP:
            before, now = sensor_sampler.level(self, sampled), sensor_sampler.level(self, self.live)
            if result := sensor_sampler.edge(before, now):
                action = "stayed at" if before == now else "rose to" if now else "fell to"
                self.message = f"{result}. L {action} {now}."
        elif self.number == tag_reader.STOP:
            pulse = tag_reader.command(self.circuit, sampled)
            if pulse in ("0", "1"):
                self.message = f"{tag_reader.STATES[pulse]} before Tick. Q0 is {new}."
        if checked:
            self.message += " All tasks checked." if self.ready else " Task checked."
        elif self.number in SINGLE_GOALS and self.has_task_help and not self.ready:
            self.message = capture_note(self.number, self.stage, old, new)
        elif self.number == 50 and self.has_task_help and self.bits["B"] and old != new:
            self.message = f"Storm reset the lights from {old} to {new}. Checked tasks are safe."
        elif problem := tick_error(self.number, self.circuit, sampled, self.bits):
            # The new row may pass even though the tick just copied a wrong D bit.
            self.missed_tick, self.message = sampled, problem

    def pause_tick(self, inspected_pin=None):
        """Keep an exposed missing D in place, with the same free explanation as Check."""
        target = self.pins.get(inspected_pin) if inspected_pin else self.circuit.fault_hole
        practice = capture_at(self, target)
        if practice and self.mode == "play" and target[1] == self.page:
            if checked_contact(self) != target:
                self.mark_capture(target, practice)
        elif inspected_pin is None or practice:
            self.show_fault()
        self.tick_pulse_at = None
        self.blocked_tick_at = self.time

    def mark_capture(self, target, practice):
        """Stay on the requested flip-flop when both inputs are open."""
        self.checked_hole = target
        self.alert = True
        self.marked_wire = self.rail_move = None
        if not self.view.crop.collidepoint(board.point(target)):
            self.view.reveal(board.point(target))
        self.indication = board.point(target), self.time, ""
        self.describe_capture_marker(target, practice)

    def describe_capture_marker(self, target, practice):
        """Describe the same real held bit from either a blocked Tick or Check."""
        held = f"{practice.q} still holds {practice.saved}."
        if practice.peer and practice.peer.data is None:
            held = f"Saved pair stays {self.bits['Q1']}{self.bits['Q0']}."
        if lead := self.open_repair_lead:
            advice = f"{held} The wire ends on an empty strip at {board.address(lead.fixed)}."
        else:
            advice = f"{held} Follow the marked {practice.d} connection."
        self.message = f"{practice.check_summary} {held}"
        self._logic_check = LogicCheck(practice.check_summary, advice)
        self.describe_logic_marker(target)

    def trace_tick(self, sampled):
        """Inspect the sampled row, keeping the values now stored in the flip-flops."""
        if sampled is not None and sampled is self.missed_tick and self.can_inspect:
            self.show_fault(sampled)
            self.c.targets.clear()

    def free_help_control(self):
        """Match H to the painted free action for the current board state."""
        control = self.trace_tick_button if self.missed_tick and self.can_inspect and not self.shown_hint else EXPLAIN
        if any(rect == control for rect, _ in self.c.targets):
            return control

    def checked_board_shortcut(self, key):
        """Use only the repair action drawn for this exact test and board."""
        if (self.mode != "play" or self.drawn_mode != "play" or self.tips is not None
                or self.view.space or self.view.pan_button is not None):
            return None
        button = TRY_TESTED_INPUTS if key == pg.K_i else self.case_wire_button
        for rect, action in self.c.targets:
            if rect != button or not isinstance(action, partial):
                continue
            if (action.func == self.try_inputs and self.alert and self.marked_case
                    and action.args == (self.marked_case.inputs,) and self.live.inputs != self.marked_case.inputs):
                return rect, action
            if action.func == self.select_case_wire and action.args[0] is self.marked_case:
                return rect, action
            if action.func == self.select_checked_lead and action.args == (self.checked_repair_lead,):
                return rect, action
            if action.func == self.swap_leads and action.args[0] is self.swap_offer:
                return rect, action

    def select_case_wire(self, case):
        """Reveal the actual sockets for one failed test without lifting either end."""
        if (not self.can_frame or self.start or self.tips is not None or self.view.space
                or not self.alert or not self.indication or case is not self.marked_case):
            return
        lead = self.circuit.case_wire(case)
        if lead:
            self.select_repair_lead(lead, case=case)

    def select_checked_lead(self, lead):
        """Keep both ends seated while the player chooses which one to move."""
        if not lead or self.view.space or lead != self.checked_repair_lead:
            return
        review = self.checked_hole, self.indication, self._logic_check
        pier_checked, message = self.pier_checked, self.message
        at_floating_supply = lead == self.checked_floating_supply_lead
        self.select_repair_lead(lead)
        self.checked_hole, self.indication, self._logic_check = review
        self.pier_checked = pier_checked
        if pier_checked or at_floating_supply:
            self.message = message
        self.alert = True

    def select_repair_lead(self, lead, *, case=None):
        """Use the same wire selection controls for either checked diagnosis."""
        pin, end, wire = lead
        self.reset_tools()
        if self.page != end[1]:
            self.set_page(end[1])
        self.selected, self.marked_case = wire, case
        self.view.reveal_routes(board.point(self.pins[pin]), (board.paths(self)[wire],))
        self.pointer = self.view.pointer()
        self.c.targets.clear()

    def move_end(self, wire, end, *, marked=False):
        """Preserve the checked diagnosis until the player drops the lead."""
        checked = self.checked_hole
        lead = None
        checked_lead = (self.checked_tide_lead or self.checked_floating_supply_lead) if self.selected == wire else None
        if self.alert and self.selected == wire and (pin := open_memory_pin(self.circuit, checked)):
            lead = self.circuit.empty_strip_lead(pin)
        super().move_end(wire, end, marked=marked)
        if lead and self.moving_wire == wire == lead.wire:
            self.checked_hole = checked
        elif checked_lead and self.moving_wire == wire == checked_lead.wire:
            self.repair_origin = self.circuit

    @staticmethod
    def memory_value(values, prefix="Q"):
        """Decode the low bit and optional high bit of the named register."""
        return values[prefix + "0"] + 2 * values.get(prefix + "1", 0)

    def check(self):
        """Run the actual layout once. The board is read-only until the check ends."""
        if self.mode != "play":
            return
        if self.dock and self.start is not None:
            self.message = "Choose the other end or press Esc to cancel."
            return
        if self.dock and self.dock.needs_first_wire:
            if self.moving is None:
                self.dock.guide_open_path()
            return
        if self.moving_tip is not None:
            self.pause_for_probe(self.check_caption)
            return
        if self.pause_for_wire(self.check_caption):
            return
        self.c.targets.clear()
        if self.can_log_reading:
            self.read_tips()
            return
        # During an unfinished measurement, keep the player's actual contacts
        # visible throughout the trace and return to the same reading afterward.
        tips = self.tips if self.has_task_help and not self.ready else None
        self.reset_tools()
        self.restore_tips(tips)
        phase = self.probes[self.probe_index].phase if tips is None else None
        self.sample_time = self.now if phase is None else phase
        self.start_flow(self.sample_time, show_trace=not self.drawbridge_checked)

    def advance(self, seconds):
        """Route elapsed time to the active hint, free build or campaign animation."""
        if self.travel:
            self.travel.advance(seconds)
            return
        if self.entry:
            self.entry.advance(seconds)
            return
        if self.hint_visit:
            self.advance_hint(seconds)
            return
        if self.mode == "sandbox":
            self.sandbox.advance(seconds)
        super().advance(seconds)

    def mark_jumper(self, wire, h):
        """Mention saved readings only when lifting this lead restores that exact circuit."""
        if not self.pier_fix or wire != self.pier_fix.wire:
            super().mark_jumper(wire, h)
            if self.logic_check:
                self.describe_logic_marker(h)
            return
        if self.pier_fix.split:
            advice = "Each buoy needs one resistor. Choose Move, then Find to locate the rail."
        elif self.pier_fix.insert:
            advice = "Find shows a current wire end. Move lifts that end."
        elif self.pier_fix.recovered:
            _, readings, _ = self.experiments.get(self.pier_fix.recovered, (0, 0, 0))
            if readings:
                advice = "Remove wire restores your readings. Undo puts the wire back."
            else:
                advice = "Remove wire lifts just the marked wire. Undo puts it back."
        else:
            return super().mark_jumper(wire, h)
        self.indicate(h, advice, wire=wire)

    def show_fault(self, case=None, *, memory_hole=None):
        """Keep the dock lesson and the pier's jumper repairs available after a return."""
        if memory_hole and open_memory_pin(self.circuit, memory_hole):
            self.reset_tools()
            if practice := capture_at(self, memory_hole):
                self.page = memory_hole[1]
                self.mark_capture(memory_hole, practice)
                return
        if self.dock and self.dock.guide_open_path():
            self.pier_checked = bool(self.alert and self.indication)
            return
        if self.number == mooring_harness.STOP and self.show_mooring_test(case):
            return
        self.pier_fix = pier_repair(self.number, self.circuit)
        if self.pier_fix:
            self.reset_tools()
            self.message = self.pier_fix.message
            self.alert = True
            self.mark_jumper(self.pier_fix.wire, self.pier_fix.end)
        else:
            if repair := self.button_power_fix:
                wire, end, source, power = repair
                self.circuit.fault_wire, self.circuit.fault_hole = wire, end
            super().show_fault(case)
            if repair:
                self.indicate(end, f"Remove wire separates {source} from {power}. Undo puts it back.", wire=wire)
        self.pier_checked = bool(self.level.networks and self.alert and self.indication)
        if self.level.table and self.indication and not self.marked_case:
            self.checked_hole = self.circuit.fault_hole
        target = checked_contact(self)
        if (lead := self.checked_tide_lead) and strip(lead.fixed)[0] == "strip":
            self.message = "M's wire ends on an unused strip."
        elif target and self.checked_bypass_wire:
            point, at, _ = self.indication
            load = "lock" if self.number == 8 else "fog light"
            self.indication = (point, at, f"{board.address(target)}   •   The dotted wire feeds the {load}.")
        elif target and (self.checked_optical_parallel or self.checked_buoy_banks):
            point, at, _ = self.indication
            action = "Compare paths" if self.number == 2 else "Try a break"
            advice = f"{action} [B]. What stays lit if a resistor opens?"
            self.indication = (point, at, f"{board.address(target)}   •   {advice}")
        elif target and self.number == 40 and self.circuit.bare_leds and not self.circuit.short:
            point, at, _ = self.indication
            r1 = self.circuit.nodes.get("R1")
            if r1 is not None and r1 == self.circuit.nodes.get("R2"):
                advice = "R1 and R2 share a connection. Trace what joins them."
            else:
                advice = "Replace a wire at L or K with a path through the resistor."
            self.indication = (point, at, f"{board.address(target)}   •   {advice} Q0 holds {self.bits['Q0']}.")
        elif target and self.enable_clue and target == self.circuit.fault_hole and not self.marked_case:
            self._logic_check = self.enable_clue
            self.message = self.enable_clue.summary
            if self.enable_clue.tied_high:
                self.message += " " + self.enable_clue.advice
            elif self.circuit.missing_feed == "-":
                self.message = f"{rail_name(target)} has no supply. Check the enable signal."
            else:
                self.message += " Check the enable signal."
            self.describe_logic_marker(target)
        elif target and (practice := rail_at(self, target)):
            self.message = f"{practice.summary} Follow the wire from {practice.pin}."
            self._logic_check = LogicCheck(practice.summary, f"Which strip supplies {practice.pin}?")
            self.describe_logic_marker(target)
        elif target and (practice := button_at(self, target)):
            if not practice.conflict and not self.circuit.missing_feed:
                self.message = f"Connect {practice.power} so the button can send a signal."
                advice = f"Which strip can supply power to {practice.power}?"
                action = f"Trace the power path for {practice.power}."
                if self.number == 26 and self.circuit.unwired(practice.power):
                    action = f"Start a wire at {practice.power}."
                self._logic_check = LogicCheck(advice, action)
                self.describe_logic_marker(target)
        elif target and not self.marked_case and (practice := power_at(self, target) or nano_at(self, target)):
            self.message = practice.summary
            self._logic_check = LogicCheck(practice.summary, practice.advice)
            self.describe_logic_marker(target)
        elif target and (practice := capture_at(self, target)):
            self.describe_capture_marker(target, practice)
        elif target and (practice := pair_at(self, target)):
            self.message = practice.lines[0]
            self._logic_check = LogicCheck(practice.summary, practice.advice)
            self.describe_logic_marker(target)

    def show_mooring_test(self, case):
        """Compare the chosen live setting before pointing to a crossed receiver feed."""
        if not self.circuit.rows:
            return False
        row = self.circuit.rows[int(case.inputs, 2)] if case is not None else self.live
        reading = mooring_harness.trace(self.circuit, row)
        if reading is None:
            return False
        self.reset_tools()
        self.mooring_reading = reading
        self.message = reading.summary
        if not reading.agrees:
            self.alert = True
            self.checked_hole = reading.loose
            self.indicate(reading.loose, "Keep N1 seated. Move the other end of the marked lead.",
                          wire=reading.wire, case=self.circuit.failed_cases[row.inputs])
        return True

    @property
    def allow_marked_input(self):
        """Let players compare another rope setting with the tested feed still marked."""
        return self.mooring_reading is not None

    def describe_logic_marker(self, target):
        """Keep the active marker and use the same clue when following the other end."""
        point, at, _ = self.indication
        advice = self._logic_check.advice
        if self._logic_check.tied_high and self.rail_move:
            advice = f"Keep {self._logic_check.gate.enable} in place. {advice}"
        self.indication = (point, at, f"{board.address(target)}   •   {advice}")

    @property
    def reviewed_hole(self):
        """Remember only an active wiring diagnosis, including a pending repair."""
        if self.repair_origin is self.circuit:
            return self.moving_end if self.level.networks else self.circuit.fault_hole
        if not (self.checked_hole or self.pier_checked):
            return
        if self.alert and self.indication:
            for end in self.marked_wire or ():
                if end[1] == self.page and board.point(end) == self.indication[0]:
                    return end
            return self.checked_hole
        if self.moving_wire and open_memory_pin(self.circuit, self.checked_hole):
            return self.checked_hole
        if self.start == self.checked_hole:
            return self.start

    @property
    def checked_bypass_wire(self):
        """Identify the path to the lamp while leaving the working gate input plain."""
        circuit = self.circuit
        if (self.number not in (8, 11) or self.mode != "play" or not self.alert or not self.indication
                or self.wire_marker or self.tips is not None):
            return
        output = "P" if self.number == 8 else "N"
        if circuit.unused_output != output or self.checked_hole != self.pins.get(output):
            return
        feed = circuit.load_pin("L")
        if not feed:
            return
        driver = circuit.sources.get(circuit.nodes[feed])
        if self.number == 8:
            inputs = {circuit.signal_source(circuit.nodes[pin]): pin for pin in ("P1", "P2")}
            if driver not in ("A", "B") or inputs.keys() != {"A", "B"}:
                return
            # The bypass can start at the button strip or at its connected input strip.
            source_strips = {strip(self.pins[driver]), strip(self.pins[inputs[driver]])}
        else:
            if driver != "P" or circuit.signal_source(circuit.nodes["N1"]) != "P":
                return
            source_strips = {strip(self.pins[driver])}
        lead = circuit.strip_lead(feed)
        if (lead and lead.hole[1] == lead.fixed[1] == self.checked_hole[1]
                and strip(lead.fixed) in source_strips):
            return lead.wire

    @property
    def marked_hole(self):
        """Use the selected open flip-flop for the chip and pin markers too."""
        if self.alert and self.indication and open_memory_pin(self.circuit, self.checked_hole):
            return self.checked_hole
        return super().marked_hole

    @property
    def repair_socket(self):
        """Start a jumper only at an isolated input, load gap or unpowered supply."""
        h, circuit = self.checked_hole, self.circuit
        if (not h or not self.indication or not self.alert or self.start or not self.can_frame
                or self.tips is not None or circuit.bare_leds or circuit.short):
            return
        if self._logic_check is self.enable_clue and h == circuit.fault_hole and self.floating_wired_enable:
            return  # Following an existing connection may solve this without another wire.
        if self.number == 26 and self.checked_floating_supply_lead:
            return
        if (circuit.supply_target(h) or (circuit.floating_input and self.pins[circuit.floating_input] == h)
                or open_memory_pin(circuit, h)):
            return h
        if (gap := circuit.open_gate_path(self.live)) and self.pins[gap[1]] == h:
            return h

    @property
    def open_repair_lead(self):
        """Find a checked memory lead that ends on an isolated strip."""
        if pin := open_memory_pin(self.circuit, self.repair_socket):
            return self.circuit.empty_strip_lead(pin)

    @property
    def checked_tide_lead(self):
        """Offer a proven meter jumper after a Half Tide check."""
        if (self.number == 5 and self.pier_checked and self.alert and self.indication
                and self.tips is None and self.circuit.fault_hole == self.pins.get("M")):
            return meter_repair_lead(self.circuit)

    @property
    def floating_wired_enable(self):
        """Find the marked EN if it has a connection that supplies no signal."""
        clue, circuit = self.enable_clue, self.circuit
        if not clue or clue.unwired or circuit.missing_feed:
            return
        pin = clue.gate.enable
        if circuit.fault_hole == self.pins[pin] and circuit.signal_source(circuit.nodes[pin]) is None:
            return pin

    @property
    def checked_floating_supply_lead(self):
        """Offer the existing EN or First Signal PWR jumper to an empty strip."""
        check, circuit = self.logic_check, self.circuit
        if self.tips is not None or not check or self.checked_hole != circuit.fault_hole:
            return
        if check is self.enable_clue:
            if pin := self.floating_wired_enable:
                return circuit.empty_strip_lead(pin)
        elif (self.number == 26 and self.checked_hole == self.pins.get("PWR") and circuit.unpowered_buttons
                and not circuit.missing_feed and circuit.signal_source(circuit.nodes["PWR"]) is None):
            return circuit.empty_strip_lead("PWR")

    @property
    def checked_repair_lead(self):
        """Expose a proven wire selection only when the board can reveal it."""
        if self.can_frame and self.start is None:
            return self.open_repair_lead or self.checked_tide_lead or self.checked_floating_supply_lead

    @property
    def lamp_gap(self):
        """Keep OUT within reach after starting at the far end of a checked lamp path."""
        if self.checked_hole and self.start == self.checked_hole and self.can_frame:
            if (gap := self.circuit.open_gate_path(self.live)) and self.start == self.pins[gap[1]]:
                return gap

    def start_at_fault(self, h):
        """Pick up the first end only. The player still chooses the destination."""
        if not h or h != self.repair_socket or self.view.space:
            return
        self.view.reveal(board.point(h))
        self.connect(h)
        self.pointer = self.view.pointer()
        self.c.targets.clear()

    def cancel_preview(self):
        """Keep a marked open terminal available for a second attempt."""
        checked = self.checked_hole
        if self.moving_wire and open_memory_pin(self.circuit, checked):
            super().cancel_preview()
            self.show_fault(memory_hole=checked)
        elif checked and self.start == checked:
            self.show_fault(memory_hole=checked)
            self.c.targets.clear()
        else:
            super().cancel_preview()

    def resolve_check(self):
        """Finish playback and explain faults, request remaining work or award the win."""
        self.stop_check()
        if self.circuit.error or self.circuit.bare_leds:
            self.show_fault()
            if self.marked_case or self.checked_hole or self.pier_checked:
                # The check finishes on a timer, outside the input event that started it.
                self.drafts.save(self)
            return
        if self.has_task_help:
            self.shown_hint = self.hint_page = 0
        if record_trial(self):
            self.drafts.save(self)
            if self.trial:
                self.message = "Task checked. The checklist shows what to try next."
            elif self.needs_selector_diagnosis:
                self.message = "Both routes checked. Inspect the relay to finish."
            else:
                self.message = f"All tasks checked. Choose {self.check_caption}."
            return
        if self.trial:
            # Teach the first action, then compare a different test result with the guide's target.
            note = observation(self) if changed_combination(self) else self.trial[1]
            self.message = f"The wiring works. {note}".rstrip()
            return
        if not self.ready:
            self.message = (self.meter_instruction().text if self.tips is not None else
                            "The wiring works! " + self.probes[self.measured + 1].action + " to continue.")
            return
        if len(self.wires) > self.circuit.effective_par:
            self.wire_review = shorter_route(self)
            self.mode = "confirm"
            return
        self.complete()

    def complete(self):
        """End the attempt, start the celebration and record its score."""
        if self.needs_dock_transfer:
            if self.dock_transfer is None:
                self.dock_transfer = DockTransfer(self.level)
            self.drafts.save(self)
            self.mode = "dock_transfer"
            self.c.targets.clear()
            return
        if self.needs_selector_diagnosis:
            if self.selector_diagnosis is None:
                self.selector_diagnosis = SelectorDiagnosis(self.base_level)
            self.mode = "selector_diagnosis"
            self.c.targets.clear()
            return
        if self.needs_rescue_clock:
            if not self.ready:
                return
            if self.rescue_clock is None or not self.rescue_clock.same_board(self.circuit):
                self.rescue_clock = rescue_clock.RescueClock(self.circuit)
            self.rescue_clock.painted = None
            self.mode = "rescue_clock"
            self.drafts.save(self)
            self.c.targets.clear()
            return
        if self.number == reef_check.STOP:
            check = self.reef_check
            if check is None or not check.same_board(self.circuit):
                self.reef_check = check = reef_check.ReefCheck.start(self)
            if check is None:
                return
            if not check.confirmed:
                check.painted = None
                self.mode = "reef_check"
                self.drafts.save(self)
                self.c.targets.clear()
                return
        self.reset_tools()
        self.won = True
        self.mode = "win"
        self.victory.start()
        record_win(self, capture(self))

    def back(self):
        """Dismiss the current overlay or cancel the active tool before leaving the board."""
        if self.mode == "trim":
            self.wire_review.close()
        elif self.mode in ("flow", "confirm"):
            self.stop_check()
        elif self.mode == "story":
            self.story.finish()
        elif self.mode == "map" and self.confirm_restart:
            self.confirm_restart = False
        elif self.mode == "map":
            self.home()
        elif self.mode == "fpga":
            if self.deck.workshop_page:
                self.deck.workshop.back()
            else:
                self.mode, self.deck_return = self.deck_return, None
        elif self.mode == "led_lab":
            self.mode = self.led_lab.origin
        elif self.mode == "dock_inspection":
            self.mode = "lesson"
            self.inspection = None
        elif self.mode == "dock_transfer":
            self.return_to_board()
        elif self.mode in ("reef_check", "rescue_clock"):
            self.return_to_board()
            self.drafts.save(self)
        elif self.mode == "selector_diagnosis":
            self.mode = "play"
            if self.selector:
                self.mode = "selector"
            else:
                self.open_selector()
        elif self.mode == "parcel_sorter":
            self.mode = "win"
            self.parcel_sorter = None
        elif self.mode == "scale_bench":
            self.mode = "win"
            self.scale_bench = None
            self.c.targets.clear()
        elif self.mode == "tick_replay":
            self.mode = self.replay.origin
            self.c.targets.clear()
        elif self.mode == "part_picker":
            self.mode = self.sheet_return if self.part_picker.from_board else "sheet"
            self.c.targets.clear()
        elif self.mode in ("clock_lab", "gate_lab", "nano_lab", "memory_rows"):
            self.mode = "sheet"
            self.c.targets.clear()
        elif self.mode == "sheet":
            self.mode = self.sheet_return
        elif self.mode == "table":
            self.return_to_board()
            if (self.circuit.error or self.circuit.bare_leds) and can_locate(self):
                self.show_fault(reviewed_row(self))
        elif self.mode in ("schematic", "lesson", "lab", "controls", "brief", "gates", "firmware", "paths"):
            self.return_to_board()
        elif self.mode == "play" and self.selected and self.marked_case:
            self.show_fault(self.marked_case)
        elif self.mode == "play" and self.selected and self.alert and open_memory_pin(self.circuit, self.checked_hole):
            self.show_fault(memory_hole=self.checked_hole)
        elif (self.mode == "play" and self.selected
                and (lead := self.checked_tide_lead or self.checked_floating_supply_lead)
                and self.selected == lead.wire):
            self.show_fault()
        elif self.mode == "play" and (
                self.moving_wire or (self.checked_hole and self.start == self.checked_hole)
                or (self.dock and self.start)):
            # Restore the previous tool state and confirm a dock cancellation.
            self.cancel_preview()
        elif self.mode == "play" and (
            self.start
            or self.selected
            or self.moving is not None
            or self.tips is not None
            or self.indication
        ):
            self.reset_tools()
        else:
            self.show_map()
        self.c.targets.clear()

    def event(self, event):
        """Dispatch player input and autosave changes to unfinished levels."""
        if self.waiting_for_find(event):
            return  # The old crop is still visible. Enter must not wire an unseen pin.
        if (self.number == 3 and self.mode != self.drawn_mode
                and {"confirm", "win"}.intersection((self.mode, self.drawn_mode))
                and event.type in (pg.KEYDOWN, pg.MOUSEBUTTONDOWN, pg.MOUSEWHEEL)):
            return  # Finish can resolve before the next frame paints its new controls.
        if self.mode == "map" and self.homecoming_map_pending:
            return  # The completed story still occupies the displayed frame.
        if (self.mode != self.drawn_mode
                and {"fpga", "selector", "selector_diagnosis", "tick_replay", "memory_rows", "gate_lab",
                     "part_picker", "dock_inspection", "dock_transfer", "parcel_sorter", "reef_check", "rescue_clock",
                     "scale_bench"}.intersection(
                    (self.mode, self.drawn_mode))
                and event.type in (pg.KEYDOWN, pg.MOUSEBUTTONDOWN, pg.MOUSEWHEEL)):
            return  # The controls that own this frame are still being replaced.
        if (self.mode != self.drawn_mode and {"clock_lab", "nano_lab", "led_lab"}.intersection((self.mode, self.drawn_mode))
                and event.type in (pg.KEYDOWN, pg.MOUSEBUTTONDOWN)):
            return  # Keep a queued Tick on the screen where the player pressed it.
        if (self.mode == "play" and self.drawn_mode == "lesson"
                and event.type in (pg.KEYDOWN, pg.MOUSEBUTTONDOWN, pg.MOUSEWHEEL)):
            return  # The lesson is still visible. Let releases through, but wait for board controls.
        if event.type == pg.KEYDOWN and (
            self.mode == "sheet" and self.drawn_mode in ("play", "lesson")
            or self.drawn_mode == "sheet" and self.mode in ("play", "lesson")
        ):
            return  # Wait for the new owner of the input shortcuts to appear.
        key = event.key if event.type == pg.KEYDOWN else None
        if key == pg.K_ESCAPE and self.mode == "map" and self.map_preview_drawn and self.entry is None:
            return  # Escape still belongs to the level preview until the map is visible.
        # Holding Enter to reveal the score must never choose or confirm a destination.
        if (key in (pg.K_RETURN, pg.K_KP_ENTER)
                and (self.mode == "win" or self.entry or self.travel)
                and (getattr(event, "repeat", False) or getattr(event, "mod", 0) & MODIFIERS)):
            return
        if self.travel:
            self.travel.event(event)
            return
        if self.entry:
            self.entry.event(event)
            return
        if self.star_book:
            self.star_book.event(event)
            return
        if self.hint_visit:
            self.hint_visit.event(event)
            self.advance_hint(0)
            return
        if self.mode == "dock_inspection":
            self.inspection.event(self, event)
            return
        if self.mode == "dock_transfer":
            self.dock_transfer.event(self, event)
            return
        if self.mode == "selector_diagnosis":
            self.selector_diagnosis.event(self, event)
            return
        if self.mode == "rescue_clock":
            self.rescue_clock.event(self, event)
            if self.mode == "rescue_clock" and event.type in (pg.KEYDOWN, pg.MOUSEBUTTONDOWN):
                self.drafts.save(self)
            return
        if self.mode == "reef_check":
            self.reef_check.event(self, event)
            if self.mode == "reef_check" and event.type in (pg.KEYDOWN, pg.MOUSEBUTTONDOWN):
                self.drafts.save(self)
            return
        if self.mode == "parcel_sorter":
            self.parcel_sorter.event(event)
            return
        if self.mode == "scale_bench":
            self.scale_bench.event(event)
            return
        if self.mode == "fpga":
            if key is not None and not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS:
                self.deck.key(self, key)
            elif event.type == pg.MOUSEMOTION and self.deck.workshop_page:
                self.deck.workshop.point(event.pos)
            elif event.type in (pg.WINDOWLEAVE, pg.WINDOWFOCUSLOST) and self.deck.workshop_page == "yard":
                self.deck.workshop.hover = None
            elif event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
                self.c.hit(event.pos)
            return
        if event.type == pg.KEYDOWN and self.drawn_mode == "story" and self.mode in ("lesson", "lab"):
            return  # The practice controls have not been displayed yet.
        if not self.accept_event(event):
            return
        if self.mode == "sandbox":
            self.sandbox.event(event)
            return
        self._handle_event(event)
        if (
            event.type in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP, pg.KEYDOWN)
            and self.number is not None
            and not self.won
            and self.mode in ("play", "story", "table", "schematic", "lab", "selector")
        ):
            self.drafts.save(self)

    def _handle_event(self, event):
        """Route keyboard and mouse actions according to the active screen and tool."""
        if self.mode == "bay":
            self.bay.event(event)
            return
        if self.mode == "map":
            view = self.map_view
            old_offset = round(view.offset)
            if view.event(event):
                view.scroll_feedback(self.c, event, old_offset)
                if round(view.offset) != old_offset:
                    # Targets from the old scroll position expire before the next click.
                    self.c.targets.clear()
                return
        if event.type == pg.MOUSEMOTION:
            if self.mode == "table":
                self.test_focus = None
            elif self.mode in ("firmware", "gates"):
                self.choices.focus = None
            if self.mode == "play" and self.dock and self.dock.inspect(self.pointer):
                self.drafts.save(self)
            return
        if event.type == pg.KEYDOWN:
            if self.mode in ("confirm", "trim") and self.wire_review:
                if getattr(event, "repeat", False) or getattr(event, "mod", 0) & MODIFIERS:
                    return
                if self.mode == "trim":
                    self.wire_review.key(event.key)
                    return
                if event.key == pg.K_f:
                    self.wire_review.open()
                    return
            if self.mode == "flow" and event.key in (pg.K_SPACE, pg.K_RETURN, pg.K_KP_ENTER):
                self.resolve_check()
                return
            if self.mode == "win":
                if self.scale_bench_available and event.key == pg.K_b:
                    if not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS:
                        self.open_scale_bench()
                else:
                    self.victory.key(event)
                return
            if self.mode == "selector":
                if not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS:
                    self.selector.key(event.key, INPUT_KEYS.get(event.key))
                return
            if self.mode == "story":
                if not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS:
                    self.story.key(event.key)
                return
            if self.mode == "lesson" and event.key == pg.K_ESCAPE and self.example.controls is lesson_zoom.LARGE:
                lesson_zoom.toggle(self.c, self.example)
                return
            if self.mode == "lesson" and event.key != pg.K_ESCAPE:
                if not getattr(event, "mod", 0) & MODIFIERS:
                    lesson_key(self, event.key, INPUT_KEYS.get(event.key), getattr(event, "repeat", False))
                return
            if self.mode == "led_lab":
                if not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS:
                    self.led_lab.key(self, event.key)
                return
            if self.mode == "part_picker":
                if not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS:
                    self.part_picker.key(self, event.key)
                return
            if self.mode == "gate_lab":
                if not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS:
                    self.gate_lab.key(self, event.key, INPUT_KEYS.get(event.key))
                return
            if self.mode == "nano_lab":
                if not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS:
                    self.nano_lab.key(self, event.key)
                return
            if self.mode == "memory_rows":
                if not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS:
                    self.memory_rows.key(self, event.key)
                return
            if self.mode == "clock_lab":
                if not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS:
                    self.clock_lab.key(self, event.key)
                return
            if self.mode == "tick_replay":
                if not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS:
                    self.replay.key(self, event.key)
                return
            if event.key == pg.K_ESCAPE or (
                self.mode in ("sheet", "controls") and event.key in (pg.K_RETURN, pg.K_KP_ENTER)
            ):
                self.back()
            elif self.mode == "map":
                self.map_key(event)
            elif self.mode == "sheet":
                if not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS:
                    if self.number == 14 and self.sheet_return in ("lesson", "selector"):
                        self.selector_reference.key(self.c, event.key)
                        return
                    if self.part_reference:
                        if self.sheet_module is not self.drawn_sheet_module:
                            return
                        if event.key == pg.K_d:
                            self.toggle_part_reference()
                            return
                        if event.key == pg.K_p:
                            for rect, action in self.c.targets:
                                if action == self.toggle_part_board_preview:
                                    self.c.press(rect.center)
                                    action()
                                    return
                        if self.part_reference == "part" and event.key in (pg.K_z, pg.K_v, pg.K_UP, pg.K_DOWN):
                            return
                    if self.focused_practice_available:
                        if self.sheet_module is not self.drawn_sheet_module:
                            return
                        if event.key == pg.K_d:
                            self.toggle_sheet_practice()
                            return
                        if self.sheet_practice:
                            if event.key in (pg.K_z, pg.K_F3, pg.K_UP, pg.K_DOWN, pg.K_g):
                                return
                            if self.sheet_module.enable and not_sheet.key(self, event.key):
                                return
                    if event.key == pg.K_z and memory_rows.available(self.level):
                        self.c.press(target_row_button(self.level).center)
                        self.open_memory_row()
                        return
                    if event.key == pg.K_v and tick_replay.available(self):
                        self.c.press(tick_replay.OPEN.center)
                        self.replay_tick()
                        return
                    if event.key in (pg.K_DOWN, pg.K_UP):
                        modules = self.level.modules
                        index = modules.index(self.sheet_module) + (1 if event.key == pg.K_DOWN else -1)
                        self.select_pin_demo(modules[index % len(modules)])
                        return
                    module = self.sheet_module
                    if module is not self.drawn_sheet_module:
                        return  # The other part's practice controls still own the painted row.
                    if event.key == pg.K_F3:
                        self.c.press(part_picker.OPEN.center)
                        self.choose_part()
                        return
                    if event.key == pg.K_g and gate_lab.available(self):
                        self.c.press(gate_lab.OPEN.center)
                        self.explore_gate()
                        return
                    if event.key == pg.K_n and module.is_controller:
                        self.c.press(nano_lab.OPEN.center)
                        self.explore_nano()
                        return
                    if event.key == pg.K_c:
                        # The same key opens different labs. Wait for that part's button.
                        for rect, action in self.c.targets:
                            if action in (self.compare_memory, self.compare_current):
                                self.c.press(rect.center)
                                action()
                                break
                        return
                    gate = module.op and not module.is_controller
                    if event.key == pg.K_b:
                        for rect, action in self.c.targets:
                            if action in (self.copy_buttons, self.copy_gate, self.copy_nano, self.copy_memory):
                                self.c.press(rect.center)
                                action()
                                break
                        return
                    key = str(INPUT_KEYS[event.key] + 1) if event.key in INPUT_KEYS else pg.key.name(event.key).upper()
                    if control := sheet_keys(module).get(key):
                        if module.led or module.ohms:
                            self.c.press(island_polarity.practice_button(module, control[1]).center)
                        elif module.is_controller:
                            rect = nano_sheet.card(practice_area(self.level).top + 64, control[0])
                            self.c.press(rect.center)
                        elif module.is_button:
                            top = practice_area(self.level).top + 64
                            rect = (button_sheet.cards(top, module)[int(key) - 1] if control[1]
                                    else button_sheet.power(top))
                            self.c.press(rect.center)
                        elif gate and self.sheet_practice:
                            self.c.press(not_sheet.FLIP.center)
                        elif gate:
                            top = practice_area(self.level).top + 64
                            rect = (gate_practice.input_rects(top, module)[int(key) - 1] if control[1]
                                    else gate_practice.enable_rect(top, module))
                            self.c.press(rect.center)
                        elif self.sheet_practice:
                            rect = memory_sheet.FOCUSED_FLIP if control[1] else memory_sheet.FOCUSED_TICK
                            self.c.press(rect.center)
                        elif memory_sheet.part_focus_available(self):
                            if self.part_board_preview:
                                _, tick, flip = memory_sheet.controls(memory_sheet.PART_PREVIEW_TOP)
                            else:
                                tick, flip = memory_sheet.PART_TICK, memory_sheet.PART_FLIP
                            self.c.press((flip if control[1] else tick).center)
                        else:
                            y = practice_area(self.level).top + 30
                            self.c.press((631 if control[1] else 503, y))
                        flip_pin(self, module, control[1])
            elif self.mode == "lab":
                if not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS:
                    lab_key(self, event.key, INPUT_KEYS.get(event.key))
            elif self.mode == "schematic":
                if not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS:
                    if self.number == 3 and (event.key == pg.K_SPACE or INPUT_KEYS.get(event.key) == 0):
                        self.c.press(SWITCH_KEY.center)
                        self.toggle_schematic_switch()
                    elif event.key in (pg.K_RETURN, pg.K_KP_ENTER):
                        self.c.press(SCHEMATIC_BACK.center)
                        self.back()
            elif self.mode == "table":
                table_key(self, event)
            elif self.mode == "brief":
                if not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS:
                    self.preview.key(self, event)
            elif self.mode == "paths":
                if not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS:
                    self.preview.key(self, event.key, INPUT_KEYS.get(event.key))
            elif self.mode in ("firmware", "gates"):
                self.choices.key(self, event)
            elif self.mode == "play" and event.key == pg.K_b:
                if not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS:
                    if self.number == 14:
                        self.open_selector()
                    else:
                        self.explore_paths()
            elif self.mode == "play" and event.key == pg.K_h:
                if not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS:
                    if control := self.free_help_control():
                        self.c.hit(control.center)
            elif event.key in (pg.K_i, pg.K_s) and (repair := self.checked_board_shortcut(event.key)):
                if not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS:
                    rect, action = repair
                    self.c.press(rect.center)
                    action()
            elif self.mode == "play" and event.key == pg.K_F1:
                self.controls()
            elif self.mode == "play" and event.key == pg.K_d:
                if not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS:
                    if self.gate_focus.shortcut(self) is not None:
                        self.gate_focus.practice(self)
            elif self.mode == "play" and event.key == pg.K_v and tick_replay.available(self):
                if not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS:
                    self.replay_tick()
            elif self.mode == "play" and self.number == 3 and INPUT_KEYS.get(event.key) == 0:
                if (self.drawn_mode != "schematic" and not getattr(event, "repeat", False)
                        and not getattr(event, "mod", 0) & MODIFIERS):
                    self.flip_switch()
            elif self.mode == "play" and event.key == pg.K_t:
                if not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS:
                    # The pointer can reach another chip before its diagram is drawn.
                    self.track_gate(board.part_at(self, self.pointer), board.target_at(self, self.pointer)[0])
                    if self.editing_clock_board and self.edit_clock_target:
                        self.c.press(self.edit_clock_target)
                        self.explain_clock_pause()
                    elif self.tick_key_target and self.tick_key:
                        self.c.press(self.tick_key_target)
                        self.tick()
                    elif self.paused_clock and self.next_memory is None and not self.editing_clock_board:
                        self.c.press(self.paused_clock)
                        if (self.inspected_gate is not None
                                and self.level.modules[self.inspected_gate].label == "D flip-flop"):
                            self.pause_tick(self.level.modules[self.inspected_gate].pins[0])
                        else:
                            self.tick()
            elif self.mode == "play":
                if (event.key in (pg.K_p, pg.K_g) and not self.drag and not self.start
                        and self.moving is None and not self.selected and not getattr(event, "repeat", False)
                        and not getattr(event, "mod", 0) & MODIFIERS):
                    if event.key == pg.K_p and self.level.programmable:
                        self.firmware()
                    elif event.key == pg.K_g and self.level.open_gates:
                        self.gates()
                else:
                    self.edit_key(event)
            return
        if event.type == pg.MOUSEBUTTONUP and event.button == 1 and self.mode == "play" and self.drag:
            self.drop_part()
            return
        if event.type != pg.MOUSEBUTTONDOWN:
            return
        if self.mode == "play" and event.button == 1:
            if target := board.station_at(self, event.pos):
                self.frame_station(target)
                return
            if relay := board.relay_at(self, event.pos):
                self.frame_part(*relay)
                return
        if (
            self.mode == "play"
            and event.button in (1, 3)
            and (i := board.card_at(self, event.pos)) is not None
        ):
            copies = board.card_members(self, i)
            choice = board.campaign_card(self, i, event.pos)
            if choice.paused or (event.button == 3 and (self.start or self.tips is not None)):
                self.c.press(event.pos)
                return
            if event.button == 1 and (selection := board.memory_at(self, event.pos)):
                part, _ = selection
                if self.slots[part] is not None:
                    self.frame_part(*selection)
                elif not self.start:
                    self.pick_part(part)
            elif event.button == 1 and choice.action == "Find":
                self.frame_part(choice.target)
            elif len(copies) == 1:
                if event.button == 3:
                    self.put_back(i)
                else:
                    self.pick_part(i)
            elif event.button == 1 and (part := next((j for j in copies if self.slots[j] is None), None)) is not None:
                self.pick_part(part)
        elif self.mode == "play" and board.BOARD.collidepoint(event.pos) and event.button in (1, 3):
            self.handle_board(self.pointer, event.button, getattr(event, "mod", None))
        elif event.button == 1:
            self.c.hit(event.pos)

    def draw(self, before_panel=None):
        """Paint the current screen and register only its active controls."""
        self.find_pending = None
        self.drawn_mode = self.mode
        self.map_preview_drawn = False
        self.tick_key_target = None
        self.edit_clock_target = None
        self.paused_clock = None
        if self.travel:
            self.c.targets.clear()
            self.travel.draw()
            self.c.draw_feedback()
            return
        if self.hint_visit:
            visit = self.hint_visit
            if visit.spot is not None and visit.focus is None:
                # The native board also renders independently of BoardWorkspace, including in replays.
                for rect, pixels in reversed(self.guide_backdrop):
                    visit.board.blit(pixels, rect)
                visit.focus = self.view.screen(board.point(visit.spot)), board.guide_clearance(self)
            elif visit.paid and visit.spot is None and not visit.guide_restored:
                # The first saved patch sits under the ring, which is still valid here.
                for rect, pixels in reversed(self.guide_backdrop[1:]):
                    visit.board.blit(pixels, rect)
                visit.guide_restored = True
            if visit.clean_board is not None:
                visit.board.blit(visit.clean_board, board.BOARD)
                visit.clean_board = None
            visit.draw()
            self.c.draw_feedback()
            return
        self.c.targets.clear()
        self.c.screen.fill(DEEP)
        if self.mode == "story":
            self.story.draw()
        elif self.mode == "map":
            self.draw_map()
            self.homecoming_map_pending = False
        elif self.mode == "bay":
            self.bay.draw(before_panel)
        elif self.mode == "sandbox":
            self.sandbox.draw(before_panel)
        elif self.mode == "win":
            self.draw_win()
        elif self.mode == "selector":
            self.selector.draw()
        elif self.mode == "selector_diagnosis":
            self.selector_diagnosis.draw(self)
        elif self.mode == "dock_inspection":
            self.inspection.draw(self)
        elif self.mode == "dock_transfer":
            self.dock_transfer.draw(self)
        elif self.mode == "rescue_clock":
            self.rescue_clock.draw(self)
        elif self.mode == "reef_check":
            self.reef_check.draw(self)
        elif self.mode == "parcel_sorter":
            self.parcel_sorter.draw()
        elif self.mode == "scale_bench":
            self.scale_bench.draw()
        elif self.mode == "flow":
            draw_flow(self)
        elif self.mode == "trim":
            self.wire_review.draw()
        elif self.mode == "fpga":
            self.deck.draw(self)
        elif self.mode in ("lesson", "lab", "sheet", "clock_lab", "gate_lab", "nano_lab", "led_lab", "tick_replay", "memory_rows",
                           "schematic", "controls", "brief", "gates", "firmware", "paths", "part_picker"):
            self.c.screen.blit(scenery.seascape(self.coast), (0, 0))
            if self.mode in ("brief", "paths"):
                self.preview.draw(self)
            elif self.mode in ("gates", "firmware"):
                self.choices.draw(self)
            elif self.mode == "lesson":
                draw_lesson(self)
            elif self.mode == "lab":
                draw_lab(self)
            elif self.mode == "sheet":
                draw_datasheet(self)
                self.drawn_sheet_module = self.sheet_module
            elif self.mode == "part_picker":
                self.part_picker.draw(self)
            elif self.mode == "memory_rows":
                self.memory_rows.draw(self)
            elif self.mode == "gate_lab":
                self.gate_lab.draw(self)
            elif self.mode == "clock_lab":
                self.clock_lab.draw(self)
            elif self.mode == "tick_replay":
                self.replay.draw(self)
            elif self.mode == "nano_lab":
                self.nano_lab.draw(self)
            elif self.mode == "led_lab":
                self.led_lab.draw(self)
            elif self.mode == "schematic":
                schematic(
                    self.c,
                    self.level,
                    self.back,
                    self.now - self.schematic_started,
                    switch_open=self.schematic_open,
                    toggle_switch=self.toggle_schematic_switch,
                )
            else:
                draw_controls(self)
        else:
            self.draw_level()
        if self.mode in ("table", "confirm"):
            if before_panel:
                before_panel(self)
            self.c.targets.clear()
            if self.mode == "confirm":
                draw_confirmation(self)
            else:
                draw_table(self)
        if self.star_book:
            self.star_book.draw()
        if self.entry:
            self.entry.draw()
            self.map_preview_drawn = self.mode == "map" and self.entry.elapsed is None
        self.c.draw_feedback()

    @property
    def sandbox_unlocked(self):
        """Enable free building after any recorded win on level five."""
        return 5 in self.best

    def open_sandbox(self):
        """Open the application's Sandbox from the campaign."""
        if not self.sandbox_entry and not self.sandbox_unlocked:
            return
        if self.mode == "win":
            self.show_map()
        if self.sandbox_entry:
            self.sandbox_entry()
        else:
            self.open_logic_board()

    def prepare_logic_board(self):
        """Read a saved build once for the map, Home and the editor."""
        if self.sandbox is None:
            self.sandbox = Sandbox(self.c, self.path.with_name("sandbox.json"), self.leave_sandbox)

    def open_logic_board(self, on_return=None, *, back_label="< Map"):
        """Open free play and remember which screen the player came from."""
        self.prepare_logic_board()
        self.sandbox_return = on_return
        self.sandbox.back_label = back_label
        self.confirm_restart = False
        self.mode = "sandbox"
        self.c.targets.clear()

    def leave_sandbox(self):
        """Leave the autosaved logic board for its previous screen."""
        self.mode = "map"
        self.c.targets.clear()
        action, self.sandbox_return = self.sandbox_return, None
        if action:
            action()

    def pending_progress_saves(self):
        """List failed draft and score saves with the actions to retry them."""
        pending = [
            (name, partial(retry_progress_save, game))
            for name, game in (("Campaign", self), ("Meter Bay", self.bay))
            if game.save_error or game.drafts.error
        ]
        if self.deck and self.deck.workshop and self.deck.workshop.unsaved:
            pending.append(("Signal Yard", self.deck.workshop.save))
        return pending

    def retry_progress(self):
        """Retry failed writes for arrivals, campaign and lab scores, and drafts."""
        if self.arrivals_unsaved:
            self.arrivals_unsaved = not write_progress(self.arrivals_path, sorted(self.arrivals))
        for _, save in self.pending_progress_saves():
            save()
        if self.sandbox and self.sandbox.unsaved_edits:
            self.sandbox.autosave()
        self.c.targets.clear()

    def next_pier_lab(self):
        """Locate the first optional pier experiment still awaiting a win."""
        return next((i for i in PIER_LABS if i not in self.best), None)

    def visit_current_lab(self):
        """Focus the Meter Bay map on the player's next measurement challenge."""
        self.travel_to(3, stop=self.bay.current)

    def leave_for_meter_bay(self):
        """Offer the meter route as soon as the controller checkpoint is cleared."""
        self.show_map()
        self.visit_current_lab()

    def island_return(self):
        """Give a player visiting the labs a way back to the circuit they left."""
        if self.focus in self.drafts.boards and self.unlocked(self.focus):
            stop = self.focus
            label = f"Find saved {stop_name(stop).lower()}"
        elif self.current not in self.best:
            stop = self.current
            label = f"Story   ·   {stop_name(stop)}"
        elif (stop := self.next_pier_lab()) is not None:
            label = f"Find {stop_name(stop)}"
        else:
            return None
        return label, partial(self.travel_to, region(stop), stop=stop)

    def next_destination(self):
        """Offer a route out of a completed world while keeping every stop replayable."""
        if self.current not in self.best:
            n = self.current
            area = chapter(n)
            intro = f"The crew is waiting! Let's pick up the story at level {display_number(n)}."
            if n == 0:
                intro = "You mastered the instruments! Meet Tralalero at the dock to build your first circuit."
        elif (n := self.next_pier_lab()) is not None:
            area = "Bonus levels"
            intro = "The ferry made it home! Back at the pier, the crew has a few more circuits to repair."
        elif len(self.bay.best) < len(LABS):
            lab = LABS[self.bay.current - 1]
            goal = lab.tasks[0].goal
            if self.bay.current in self.bay.drafts.entries:
                goal = (
                    "Your experiment is waiting. Resume with the same meter settings, probes and readings."
                )
            return (
                "You finished the story and all five Pier bonus levels! Let's try the instruments in Meter Bay.",
                f"Meter Bay level {self.bay.current}",
                lab.title,
                goal,
                "Visit Meter Bay   >",
                self.visit_current_lab,
            )
        else:
            return None
        label = f"Find {stop_name(n).lower()}   >"
        action = partial(self.travel_to, region(n), stop=n)
        goal = ALL_LEVELS[n].goal
        if n in self.drafts.boards:
            goal = "Your build is saved. Follow the green arrow to resume with your parts and wires in place."
        return intro, area, ALL_LEVELS[n].title, goal, label, action

    def star_totals(self):
        """Separate the three scored routes and skip the unscored tutorial."""
        return (
            ("Story", len(STORY) - 1, sum(self.best.get(i, 0) for i in STORY[1:])),
            ("Pier bonus", len(PIER_LABS), sum(self.best.get(i, 0) for i in PIER_LABS)),
            ("Meter Bay", len(LABS), sum(self.bay.best.values())),
        )

    def next_star(self):
        """Offer a replay at the first imperfect stop in trail order."""
        for i in (*STORY[1:], *PIER_LABS):
            if self.best[i] < 3:
                return f"{stop_name(i)} · Try for 3 stars", partial(self.request_entry, i)
        for i in range(1, len(LABS) + 1):
            if self.bay.best[i] < 3:
                return f"Meter Bay level {i} · Try for 3 stars", partial(self.bay.request_entry, i)

    def draw_destination(self):
        """Show where the route continues after this world is complete."""
        c = self.c
        if destination := self.next_destination():
            intro, area, title, goal, label, action = destination
            wrap(c, intro, (972, 318, 285, 110), 17)
            c.box((968, 434, 291, 175), DEEP, EDGE)
            c.text(f"Up next   /   {area}", 985, 447, 15, MINT)
            c.text(title, 985, 481, 15, WHITE, True, width=255)
            wrap(c, goal, (985, 510, 255, 92), 15, MUTED, 3)
        else:
            draw_completion(c, self.star_totals(), self.next_star(), self.show_stars)
            label, action = "Open Sandbox   >", self.open_sandbox
        c.button((970, 624, 287, 49), label, action, MINT, INK)
        if self.world == 3:
            i = self.bay.focus
            if i in self.bay.drafts.completed:
                retry = partial(self.bay.request_entry, i, restart=True)
                c.button((970, 691, 287, 44), f"Start over   ·   Level {i}", retry)
        elif self.focus in self.drafts.completed:
            c.button((970, 691, 287, 44), f"Start over   ·   {stop_name(self.focus)}", self.restart)
        if not self.draw_onward_ferry():
            center(c, "Select a level to play it again.", (1113, 760), 14, FOAM)

    def draw_onward_ferry(self):
        """Offer a visible onward route on the forest and theater maps."""
        if self.world == 2 and self.can_travel(4):
            self.c.button((970, 744, 287, 32), "Ferry to Aurora Atoll   >", partial(self.travel_to, 4))
            return True
        next_world = self.world + 1
        if next_world not in (2, 3) or not self.can_travel(next_world):
            return False
        action = self.visit_current_lab if next_world == 3 else partial(self.travel_to, next_world)
        self.c.button((970, 744, 287, 32), f"Ferry to {WORLDS[next_world]}   >", action)
        return True

    def draw_map(self):
        """Paint the selected world, progress markers and available travel actions."""
        c = self.c
        if self.sandbox and self.sandbox.unsaved_edits:
            c.button((18, 14, 316, 40), "Logic unsaved   ·   Retry save", self.retry_progress, SUN, INK)
        elif self.arrivals_unsaved or self.pending_progress_saves():
            c.button((18, 14, 316, 40), "Save incomplete   ·   Retry save", self.retry_progress, SUN, INK)
        elif self.sandbox_entry and not self.confirm_restart:
            sandbox_link.map_link(c, self)
        else:
            c.text("SIGNAL ISLAND", 25, 23, 24, SUN, True)
        tabs = ((347, 115), (467, 130), (602, 141), (748, 113), (866, 104))
        for j, (name, (x, width)) in enumerate(zip(WORLDS, tabs, strict=True)):
            c.button(
                (x, 14, width, 40),
                name,
                partial(self.open_tab, j),
                MINT if j == self.world else TILE,
                INK if j == self.world else WHITE,
            )
            if self.latest_draft(j) is not None:
                cx = x + width // 2
                pg.draw.circle(c.screen, DEEP, (cx, 55), 10)
                pg.draw.polygon(c.screen, MINT, ((cx - 3, 50), (cx - 3, 60), (cx + 5, 55)))
                c.targets.append((pg.Rect(x, 54, width, 12), partial(self.open_tab, j)))
        if self.sandbox_entry or self.sandbox_unlocked:
            c.button((975, 14, 84, 40), "Sandbox", self.open_sandbox, SUN, INK)
        else:
            c.box((975, 10, 84, 48), SEA, EDGE)
            center(c, "Sandbox", (1017, 24), 15, WHITE)
            center(c, "Beat level 5", (1017, 44), 14, SUN)
        if len(self.best) == len(ALL_LEVELS) and len(self.bay.best) == len(LABS):
            scope = "Total"
            earned, total = sum(self.best.values()) + sum(self.bay.best.values()), TOTAL_STARS + self.bay.total
        elif self.world == 3:
            scope, earned, total = "Bay", sum(self.bay.best.values()), self.bay.total
        else:
            scope, earned, total = "Island", sum(self.best.values()), TOTAL_STARS
        draw_counter(c, scope, earned, total, None if self.confirm_restart else self.show_stars)
        c.button((1168, 14, 57, 40), "Home", self.home)
        selection, action = self.map_selection() if not self.confirm_restart else (None, None)
        if self.world == 3:
            self.bay.draw_map()
            trail_keys(self, selection)
            return
        route = ROUTES[self.world]
        view = self.map_view
        with map_clip(c.screen):
            trail(c, ALL_LEVELS, view, self.unlocked, self.best, self.focus, self.now, self.world)
            for i in route:
                x, y = view.point(i)
                target = map_target(c, pg.Rect(x - 70, y - 50, 140, 105), partial(self.request_entry, i))
                if target and i in self.drafts.boards and self.unlocked(i):
                    pg.draw.circle(c.screen, DEEP, (x + 19, y + 17), 10)
                    pg.draw.polygon(c.screen, MINT, ((x + 16, y + 12), (x + 16, y + 22), (x + 24, y + 17)))
                if target and (tier := difficulty(i)):
                    center(c, "!!" if tier == "Super hard" else "!", (x - 23, y + 17), 15, GOLD, True)
            if self.world == 0:
                ferry(c, view, partial(self.travel_to, 1), self.can_travel(1), self.now)
        view.draw_controls(c)
        trail_keys(self, selection)
        c.box((946, 70, 334, 714), SEA, EDGE)
        if not self.confirm_restart:
            c.game_button(FPGA_MAP, "FPGA practice [F]", self.open_deck, FOAM, INK, picture="play")
        self.portrait(1113, 278, on_map=True)
        center(c, self.guide.upper(), (1113, 293), 16, SUN, True)
        i = self.focus
        resume = i in self.drafts.boards or (i == self.number and not self.won)
        if i == route[-1] and i in self.best and not resume and not self.confirm_restart:
            self.draw_destination()
            return
        intro = f"Ahoy, crew! I’m {GUIDE}. Meet me on the dock and we’ll get a beam back in that lighthouse."
        if self.current or self.world:
            intro = (
                "I cast off for Logic Grove after level 6. Fancy five bonus levels? Follow my gold trail. The drawings are on me.",
                "I’ve got a button. I’ve got a hunch. I’ll see what one press can do before I reach for a gate.",
                "I begin with a chip that repeats my cue. By the end of rehearsal, I shall have the lighthouse in a four-step dance.",
                "",  # Meter Bay draws its own guide panel.
                "We’ve got one sky ferry to rescue. Catch a flash, store a call, then build a pair of orbit lights.",
            )[self.world]
        if self.world == 1:
            if i in LAGOON[15:]:
                intro = "One signal. Two places. Can I split it? I’ll use a spare hole on the same strip and watch both paths."
            elif i in LAGOON[7:]:
                intro = "I’ll link two gates. First I read one output. Then I follow it. What does the next gate do with my bit?"
        elif self.world == 2 and i == METER_DEPARTURE:
            intro = (
                "I have called the ferry to Meter Bay. When you return, I shall be here to rehearse the next phrase."
                if METER_DEPARTURE in self.best
                else "First I shall cue the exit sign. After that, take the ferry to Meter Bay or stay for another rehearsal."
            )
        elif self.world == 2 and is_memory(i):
            intro = "I prepare the next pose at D. I hold the last at Q. Please give me one Tick when you are ready."
            if "Q1" in ALL_LEVELS[i].inputs:
                intro = "Q1 counts twos and Q0 counts ones. I cue them both on one Tick."
        if STORY[-1] in self.best:
            intro = "The sky ferry is home! Replay a level or try your own circuits in Sandbox."
            if self.current not in self.best:
                intro = "The lighthouse is back! The new levels are open. Your previous stars are safe, and each new circuit can earn three more."
            elif self.next_pier_lab() is not None:
                intro = "The lighthouse is back! Follow the gold trail on the pier to find the remaining bonus levels."
        if i in PROBES and i in self.drafts.boards and self.unlocked(i):
            status, next_meter = pier_readings(i, self.drafts.boards[i])
            top = wrap(c, status, (972, 318, 285, 48), 16, MINT, 3)
            if next_meter:
                wrap(c, next_meter, (972, top + 4, 285, 423 - top), 16, WHITE, 3)
        else:
            wrap(c, intro, (972, 318, 285, 110), 17)
        c.box((968, 434, 291, 175), DEEP, SUN if self.confirm_restart else EDGE)
        amount = c.menu.slide(c, "restart", int(self.confirm_restart))
        if amount > 0:
            c.box((968, 434, round(291 * amount), 4), SUN)
        heading = stop_name(i)
        if i and not is_lab(i):
            heading += f"   /   {difficulty(i) or chapter(i)}"
        c.text(heading, 985, 447, 15, FOAM)
        c.text(ALL_LEVELS[i].title, 985, 481, 15, WHITE, True)
        if self.confirm_restart:
            wrap(
                c,
                "Discard this build and its hints? Your best score and other builds will stay safe.",
                (985, 510, 255, 92),
                15,
                SUN,
                3,
            )
        else:
            wrap(c, ALL_LEVELS[i].goal, (985, 510, 255, 92), 15, MUTED, 3)
        if not self.unlocked(i):
            need = previous_stop(i)
            hint = ("Finish " + stop_name(need).lower() + " first"
                    if need == self.locked_map_destination(i) else "Follow the trail to unlock it.")
            center(c, hint, (1113, 650), 17, SUN)
            c.game_button((970, 691, 287, 44), selection, action, picture="map")
        elif self.confirm_restart:
            c.game_button((970, 624, 287, 49), "Discard and restart", self.restart, GOLD, INK, picture="warning")
            c.game_button((970, 691, 287, 44), "Cancel [Esc]", self.back, picture="back")
        else:
            verb = "Resume" if resume else "Replay" if i in self.best else "Play"
            label = f"{verb} {stop_name(i).lower()}"
            c.game_button((970, 620, 287, 48), label, partial(self.request_entry, i), MINT, INK,
                          picture="replay" if verb == "Replay" else "play")
            view.draw_return(c, (970, 673, 287, 20), i,
                             saved=i in self.drafts.boards, pending=self.drafts.error)
            ferry_available = i == FERRY and self.ferry_entry and (self.ferry_resume or i in self.drafts.completed)
            if ferry_available:
                c.game_button(self.ferry_lantern_button, "Lanterns [U]", self.open_ferry_lanterns, picture="ferry")
            if i in self.drafts.boards or i in self.drafts.completed:
                restart_rect = (1133, 697, 124, 43) if ferry_available else (970, 697, 287, 43)
                c.game_button(restart_rect, "Start over", self.restart, picture="replay")
        if self.drafts.error:
            center(c, "Autosave failed. Builds are in memory.", (1113, 760), 14, RED)
        elif not self.draw_onward_ferry():
            note = "Green arrows mark saved builds." if self.drafts.boards else "Gold stars mark your best run."
            center(c, note, (1113, 760), 14, FOAM)

    def draw_level(self):
        """Compose the goal, breadboard, inventory, instruments and guide cues."""
        c = self.c
        self.guide_backdrop = []
        c.board_buttons = True
        i = self.number
        c.button((18, 16, 98, 40), "< Map", self.show_map)
        lab = is_lab(i)
        tier = difficulty(i)
        c.text(f"{stop_name(i)}  ·  {tier}" if tier else stop_name(i), 135, 13, 15, FOAM)
        c.text(self.level.title, 135, 37, 17, SUN, True, width=358)
        if self.show_board_story:
            c.button((503, 16, 103, 40), "Story", partial(self.tell, self.teach) if lab else self.tell)
        label, lesson = self.lesson_control
        c.button((618, 16, 148, 40), label, lesson)
        if i <= 6 and "M" not in self.level.pins:
            c.button((776, 16, 147, 40), "Controls", self.controls, FOAM, INK)
        else:
            c.button((448, 16, 42, 40), "?", self.controls, FOAM, INK)
        if self.level.inputs:
            c.button((776, 16, 147, 40), "Mini datasheet", self.board_datasheet, FOAM, INK)
        if "M" in self.level.pins:
            measuring = self.tips is not None
            label = "Back to wiring" if measuring else "Probe holes"
            c.button(
                self.meter_button,
                label + (" [M]" if self.meter_keys_available and self.moving_tip is None else ""),
                partial(self.probe_command, pg.K_m),
                GOLD if measuring else FOAM,
                INK,
                muted=self.moving_tip is not None,
            )
        step = self.dock.next_step() if self.dock else None
        targets = self.tutorial_targets(step)
        cue = None
        if step:
            draw_objective(self, step)
        else:
            if self.number in PROBES and not self.circuit.error and not self.shown_hint:
                cue = self.meter_instruction()
                if cue.pin:
                    targets.add(strip(cue.contact or self.pins[cue.pin]))
            self.task_status = draw_checklist(self)
        hover_target = board.target_at(self, self.pointer)
        lamp = board.lamp_at(self)
        conflict = bool(step and step.conflict) or self.pier_preview_conflict(hover_target[0])
        placement = board.draw_board(self, targets, hover_target, lamp=lamp, conflict=conflict)
        if self.pending_switch and self.switch_visible and self.moving is None and not self.start:
            frame = self.switch_body.inflate(6, 6)
            pg.draw.rect(c.screen, "#0b8675", frame, 2, border_radius=4)
            if self.switch_located and self.switch_key:
                # Inset the static brackets so adjacent wiring holes stay exposed.
                drawing_motion.corners(c, frame.inflate(-3, -3), GOLD)
        self.draw_tools(step, hover_target, cue, lamp, placement)
        self.draw_instruments(step, hover_target[0])
        board.inventory(self, lamp)
        self.inspect_gate(library_bottom=357)
        if step:
            draw_library_info(self, step)
            draw_coach(self, step)
        if "W" in self.level.pins:
            draw_scope(self)
        self.view.draw(c.screen)
        if self.drag and self.moving is not None and self.pointer != self.drag and not placement:
            image = board.icon(self, self.placement_part(self.moving), 2, vertical=self.vertical_placement)
            c.screen.blit(image, image.get_rect(center=self.view.cursor))
        if self.mode == "play" and self.indication and not self.preview_end and self.moving is None:
            target, since, _ = self.indication
            clearance = None
            if board.BOARD.collidepoint(target):
                if not self.view.crop.collidepoint(target):
                    return
                clearance = board.guide_clearance(self)
                target = self.view.screen(target)
            elif target[0] >= board.BOARD.right:
                # In Wide the parts tray is tucked away. Keep its pointing art out
                # of the board crop, where it would otherwise cover rail contacts.
                bounds = c.screen.get_rect()
                bounds.width -= board.BOARD.right
                bounds.left = board.BOARD.right
                clearance = GuideClearance(bounds, [], 17)
            point_out(
                c,
                target,
                self.time - since,
                self.view.cursor,
                gesture={six_seven.NAME: six_seven.point_at, dancer.NAME: dancer.point_at, elephant.NAME: elephant.point_at}.get(self.guide),
                clearance=clearance,
                remember=self.remember_guide if clearance and self.alert and self.number else None,
            )

    def remember_guide(self, rect):
        """Keep the few board pixels beneath the check marker for a later visit."""
        rect = rect.clip(board.BOARD)
        if rect.w and rect.h:
            self.guide_backdrop.append((rect, self.c.screen.subsurface(rect).copy()))

    def draw_tools(self, step, hover_target, cue=None, lamp=None, placement=None):
        """Draw the editing controls and reviewable guide dialogue beneath the board."""
        card = lamp if lamp is not None else board.card_at(self, self.pointer)
        focus = cue.control if cue else None
        if self.red_open:
            focus = "Clear tips"
        elif not focus and self.tips and self.open_tips:
            focus = self.probe_focus
        replay = self.replay_tick if tick_replay.available(self) else None
        self.draw_toolbar(hover_target, focus, card, placement, replay=replay)
        c = self.c
        c.box((18, 723, 905, 51), SEA, EDGE)
        if self.bend_tool:
            return
        artist = {six_seven.NAME: six_seven, dancer.NAME: dancer, elephant.NAME: elephant}.get(self.guide)
        tip_pages = len(self.hint_pages)
        if self.hints:
            c.button(REVIEW[0], "<", lambda: self.review(-1))
            c.button(REVIEW[1], ">", lambda: self.review(1))
        elif artist:
            pose = artist.IDLE
            if self.number in PAIR_GOALS and not self.circuit.error and not self.circuit.bare_leds:
                pose = six_seven.SIGNALS[f"{int(self.is_lit('L1'))}{int(self.is_lit('L0'))}"]
            image = artist.sprite(pose, 36 if artist is elephant else 44)
            c.screen.blit(image, image.get_rect(center=(41, 748)))
        if self.shown_hint:
            label = f"Tip {self.shown_hint}"
            if tip_pages > 1:
                label += f"   {self.hint_page + 1}/{tip_pages}"
            center(c, label, (115, 748), 15, SUN, True)
        else:
            for line, name in enumerate(self.guide.split()):
                center(c, name, (118 if artist else 108, 738 + 20 * line), 15, SUN, True)
        text = step.tip if step else self.speech()
        if (self.trial and not self.circuit.error and not self.circuit.bare_leds
                and not self.shown_hint and self.tips is None):
            text = self.clock_pause_reason or self.trial[1] or text
        if cue:
            text = cue.text
        if self.comparing_wave and not self.shown_hint:
            text = (f"W swings {2 * W_SIGNAL[1]:.2f} V. M swings {2 * abs(self.reading[1]):.2f} V on the same scale. "
                    "Move off W to see M alone.")
        if self.repair and not self.shown_hint:
            if self.moving_wire:
                text = "The blue end stays connected. Click a new contact for the gold end, even on another board."
            elif self.selected:
                text = "You can keep one end of this wire. Choose Move beside the contact you want to change."
        if self.moving_wire and self.pier_fix and self.pier_fix.insert and self.moving_wire == self.pier_fix.wire:
            free = self.pier_fix.insert
            a, b = free.pins
            text = (f"Click {a} on the {free.ohms:g} Ω resistor on B{self.pins[a][1] + 1}. "
                    f"Then connect {b} to {board.address(self.moving_end)}.")
        elif self.moving_wire and self.guided_gap:
            pin, sign = self.guided_gap
            rail = "blue −" if sign == "-" else "red +"
            text = f"Give {pin} its own path. Click the top {rail} rail on B1. Esc keeps the old wire."
        if self.moving_wire and self.rail_move:
            end, target = self.rail_move
            if self.start == end:
                text = f"The wrong supply is still connected. Press X to lift {board.address(end)} instead."
            else:
                text = f"Click {self.supply_name(target)} to change just the supply end. Esc keeps the old wire."
        if self.marked_case and (self.selected or self.moving_wire):
            text = self.marked_case.advice
        if gap := self.lamp_gap:
            output, feed = gap
            bit = self.live.levels[output]
            text = (f"Click {output} (OUT) to send {bit} to {feed}. "
                    "Zero is a signal. The question mark means the connection is missing.")
        if self.swap_offer:
            a, b = self.swap_offer.first.pin, self.swap_offer.second.pin
            text = f"Move one end, or use Swap to trade {a} and {b} without joining the outputs. Undo restores both."
        if self.indication:
            text = self.indication[2]
        if self.shown_hint:
            text = self.speech()
        left = 184 if artist else 164
        if tip_pages > 1:
            left = max(178, left)
        right = 871
        if self.missed_tick and self.can_inspect and not self.shown_hint:
            pin, _, _ = self.missed_tick.first_difference(self.level.outputs)
            source = self.circuit.signal_source(self.circuit.nodes[pin])
            source = {"+": "5 V", "-": "Ground"}.get(source, source)
            if self.circuit.memory_bypass:
                text = self.circuit.error
            elif unused := self.circuit.unused_output:
                text = f"{source} fed {pin}. Output {unused} has no path to a lamp or a memory input."
            else:
                text = f"{source} fed {pin}. Tick copied {pin} into Q{pin[1:]}. Trace the old inputs without changing memory."
            button = f"{tick_trace_label(self.circuit)} [H] · Free"
            c.button(self.trace_tick_button, button, partial(self.trace_tick, self.missed_tick), GOLD, INK)
            right = self.trace_tick_button.left - 10
        elif target := review_target(self):
            tips = self.tips[:] if self.tips else None
            action = partial(self.review_contact, target, self.view.crop.copy(), self.circuit, tips)
            review_button(self, EXPLAIN, action=action)
            right = EXPLAIN.left - 10
        elif c.wire_zoom_in_big_board and self.selected and self.can_reshape:
            c.button(wire_reshape.GUIDE, "Reshape wire [Q]", self.reshape_selected)
            right = wire_reshape.GUIDE.left - 12
        # Wide Tasks reflows this exact message, including probe and repair warnings.
        self.task_line = text
        speech = (left, 727, right - left, 43)
        if c.small_window:
            board_text.show(c, speech, text, maximum=22, rows=2)
        else:
            wrap(c, text, speech, 15, WHITE, 2)

    def clear(self):
        """Remove all jumpers as one undoable edit while retaining parts and hint costs."""
        if not self.wires:
            return
        self.reset_tools()
        self.record()
        self.wires.clear()
        self.update()
        self.message = "Wires cleared. Undo restores them. Hints still count."

    def draw_instruments(self, step, hover=None):
        """Offer the controls and live readings relevant to this level's goal."""
        c = self.c
        if self.moving_wire and hover in self.moving_wire:
            hover = None  # Clicking an original contact cancels the move.
        next_step = None
        c.box((940, 411, 322, 226), SEA, EDGE)
        if self.number:
            count = len(self.wires)
            noun = "wire" if count == 1 else "wires"
            if link := flight_link(self):
                draw_flight(self, link)
            elif self.can_select and self.mode == "play":
                center(c, f"{count} {noun}", (1005, 439), 16, FOAM)
                c.button(SELECTOR_BUTTON, "Selector [B]", self.open_selector, MINT, INK)
            elif self.can_explore_paths:
                label = f"{count} {noun}"
                if self.repair:
                    label = "Repair" if self.circuit.error else "Wiring fixed"
                center(c, label, (1005, 439), 16, FOAM)
                c.button(EXPLORE, self.path_preview_label, self.explore_paths, FOAM, INK)
            elif self.repair:
                fixed = not self.circuit.error and not self.circuit.bare_leds
                state = "Wiring fixed" if fixed else "Repair"
                center(c, f"{state}   •   {count} {noun}", (1101, 439), 17, MINT if fixed else GOLD)
            else:
                center(c, f"{count} {noun} placed", (1101, 439), 17, FOAM)
            if self.has_task_help:
                label = "Reading help" if self.number in PROBES and not self.ready else "Task help"
                c.button(HELP_BUTTON, label + "   •   Free", self.task_help)
            elif self.number == 30 and not c.board_drawer_open and (
                    explain := next((action for rect, action in c.targets if rect == EXPLAIN), None)):
                # Use the checked contact in the Guide. Tasks still offers an optional paid hint.
                c.button(HELP_BUTTON, f"{explain_label(self)}   ·   Free", explain, MINT, INK)
            elif self.hints < 2:
                c.button(HELP_BUTTON, PAID_HINT, self.hint, GOLD, INK)
            elif self.level.networks and not is_lab(self.number):
                c.button(HELP_BUTTON, "View schematic", self.open_reference)
            elif "\n" in self.level.hints[-1]:
                c.button(HELP_BUTTON, "Review wiring steps   •   Free", self.hint)
            else:
                center(c, "Use < and > to review hints", (1101, 483), 15, GOLD)
        if self.level.networks:
            if self.number == 3:
                if "S1" in self.pins:
                    state = "Open" if self.switch_open else "Closed"
                    page = self.pins["S1"][1] + 1
                    switch_control.draw(self, switch_control.BRIDGE)
                    if self.switch_visible:
                        center(c, f"Switch on B{page}   •   {state}", (1101, 562), 17, MINT)
                        if self.switch_pause:
                            center(c, self.switch_pause, (1101, 597), 15, FOAM)
                    else:
                        c.button(switch_control.FIND_SWITCH, f"Find switch on B{page}", self.find_switch, FOAM, INK)
                else:
                    center(c, "Place the switch on the board.", (1101, 563), 16, FOAM)
            elif self.branch_picture and not self.start and self.moving is None:
                draw_branches(self)
            elif self.guided_gap and self.can_frame:
                self.draw_series_gap()
            elif self.first_path and not self.start and self.moving is None:
                draw_first_path(self)
            elif self.number == 5 or is_lab(self.number):
                if self.tips is not None:
                    board_meter(self)
                    needs_scope = "W" in self.level.pins and not self.circuit.error and not self.ready
                    colors = (MINT, INK) if needs_scope else (TILE, WHITE)
                    suffix = " [M]" if self.meter_keys_available and self.moving_tip is None else ""
                    c.button(self.lab_button, "Return to meter" + suffix, partial(self.probe_command, pg.K_m),
                             *colors, muted=self.moving_tip is not None)
                elif "M" in self.level.pins:
                    board_meter(self)
                    if self.number == 23 and self.circuit.error:
                        c.button(self.lab_button, "Compare mixer layouts", self.teach)
                    elif len(self.probes) > 1:
                        next_view = self.probes[self.next_probe_index]
                        active = not self.circuit.error and not self.ready
                        colors = (MINT, INK) if active else (TILE, WHITE)
                        label = next_view.action
                        if not self.circuit.error and self.meter_keys_available:
                            if "W" not in self.pins:
                                label += " [V]"
                            elif self.next_probe_index:
                                label += " [Up]" if self.next_probe_index == 1 else " [Down]"
                        c.button(self.lab_button, label, self.move_probes, *colors, muted=not self.meter_keys_available)
                else:
                    center(c, "5 V  •  B1 top rails", (1101, 535), 16, FOAM)
                    center(c, "A is positive. K is the return.", (1101, 588), 15, MUTED)
            elif (self.number == 1 and not self.circuit.short and not self.start and self.moving is None
                  and (self.circuit.bare_leds or resistor_across_rails(self.circuit))):
                draw_pier_bypass(self)
            elif (self.number == 1 and self.moving is None
                  and (links := pier_links(self.wiring_circuit, self.start, hover))):
                draw_pier_links(self, links)
        else:
            next_step = draw_live_inputs(self, 956, self.input_y)
            row = self.live
            color = FOAM
            if self.circuit.short:
                color = RED
                if mark := marked_contact(self):
                    text = ("Short found. See the mark." if self.view.crop.collidepoint(board.point(mark))
                            else "Short found. Find the mark.")
                else:
                    text = "Short detected. Use Check circuit."
            elif clue := self.logic_check:
                if self.circuit.unpowered_buttons:
                    bank = self.circuit.unpowered_buttons[0]
                    text, color = f"{' / '.join(bank.pins)}   ·   No power", GOLD
                else:
                    text, color = clue.summary, GOLD
            elif self.wire_marker and self.rail_move:
                end, target = self.rail_move
                text, color = f"Move {board.address(end)} to {rail_name(target)}.", GOLD
            elif self.moving_wire and self.rail_move:
                end, target = self.rail_move
                if self.start == end:
                    text, color = "Press X to keep the gate pin.", GOLD
                else:
                    text, color = f"Move the loose end to {rail_name(target)}.", MINT
            elif self.circuit.bare_leds:
                text = ("Lamp path needs a resistor." if self.number == 40
                        else "Add a series resistor at " + min(self.circuit.bare_leds) + ".")
                color = RED
            elif self.installing:
                text = "Finish placing the parts." if self.inputs_placed else "Place the input buttons."
            elif self.power_clue and not self.enable_clue:
                text, color = self.power_clue.summary, GOLD
            elif self.circuit.enable_fault:
                pin, source = self.circuit.enable_fault
                state = "on" if row.levels.get(pin) == 0 else "off"
                text, color = f"NOT is {state}. {source} controls {pin} (EN).", GOLD
            elif self.enable_clue:
                clue = self.enable_clue
                text, color = (clue.advice if clue.tied_high else clue.summary), GOLD
            elif disabled := next((m.enable for m in self.circuit.blocks
                                   if m.enable and row.levels.get(m.enable) != 0), None):
                source = self.circuit.signal_source(self.circuit.nodes[disabled])
                action = "Move" if source else "Wire"
                target = self.circuit.powered_rail(self.pins[disabled], "-")
                text, color = f"{action} {disabled} (EN) to {rail_name(target)}.", GOLD
                if self.circuit.spare_rail(disabled):
                    text = self.circuit.supply_step(disabled, "-")
            elif self.circuit.shared_return:
                first, second = self.circuit.shared_return
                text, color = f"Separate {first} and {second} before −.", GOLD
            elif "?" in row.actual:
                pin = self.circuit.floating_input
                if (missing := self.missing_data) and (not pin or pin in self.level.outputs):
                    text, color = f"Tick paused. No signal at {missing}.", GOLD
                elif pin:
                    text, color = f"No signal at {pin}. Wire this input.", GOLD
                elif gap := self.circuit.open_gate_path(row):
                    output, feed = gap
                    text, color = f"{output} sends {row.levels[output]}. No signal at {feed}.", GOLD
                else:
                    pins = " and ".join(p for p, bit in zip(self.level.outputs, row.actual) if bit == "?")
                    marked = self.marked_hole if self.alert and self.indication else None
                    if marked and self.indication[0] == board.point(marked):
                        pins = next((p for p, h in self.pins.items() if h == marked), pins)
                    path = {10: "receiver path", 30: "recorder drive", tag_reader.STOP: "reader drive"}.get(
                        self.number, "lamp path")
                    text = f"Check the {path} at {pins}."
            elif self.circuit.error and all(r.passed for r in self.circuit.rows):
                text, color = self.circuit.error.split(".")[0] + ". Check wiring.", GOLD
            elif not row.passed:
                pin, value, target = row.first_difference(self.level.outputs)
                if self.number == message_receiver.STOP and value in ("0", "1"):
                    labels = message_receiver.STATES
                    text = f"{labels[value]} ({value}) · Goal {labels[target]} ({target})"
                else:
                    text = f"Live {pin}={value}   •   Target {target}"
                color = GOLD
            elif self.circuit.failed_cases:
                matches = len(self.circuit.rows) - len(self.circuit.failed_cases)
                total = len(self.circuit.rows)
                if self.number == 49:
                    text = f"Next Tick matches   •   {matches}/{total} cycle tests pass"
                else:
                    result = "Next tick matches" if "Q0" in self.bits else "Live row passes"
                    text = f"{result}   •   {matches}/{total} correct"
                color = GOLD
            elif self.number == 13:
                count = int(row.actual, 2)
                text = f"L1 L0 = {row.actual}    •    {count} {'crate' if count == 1 else 'crates'}"
            elif self.number == 14 and not self.circuit.error:
                choice = "B" if self.bits["C"] else "A"
                text = f"C picks {choice}   •   {choice} = {self.bits[choice]}   •   L = {row.actual}"
            elif self.number in (27, 28, 29, 30) and not self.circuit.error:
                lights = "  ".join(f"{p}={b}" for p, b in zip(self.level.outputs, row.actual))
                text = f"{dock_reading(self.number, self.bits)}   ·   {lights}"
            elif self.number in COVE and not self.circuit.error:
                start = f"C = {self.bits['C']}" if "C" in self.bits else f"D2 = {row.levels.get('I', '?')}"
                text = f"{start}   •   D4 = {row.levels.get('E', '?')}   •   L = {row.actual}"
            elif "Q0" in self.bits:
                label = "Count" if "Q1" in self.bits else "Bit"
                now, after = self.memory_value(self.bits), self.memory_value(row.levels, "D")
                if self.number in (43, 44, 49, 50):
                    text = f"Stored {now:02b}   •   Next tick {after:02b}"
                elif self.number in (45, 20):
                    text = f"Now {now:02b} ({now})   •   Next Tick {after:02b} ({after})"
                else:
                    text = f"{label} now {now}   •   Next tick {after}"
            else:
                text = "   ".join(f"{p}={b}" for p, b in zip(self.level.outputs, row.actual))
            if self.clock_instruction:
                text, color = self.clock_instruction, GOLD
            reading_area = (955, 557, 296, 23)
            packing = (self.number == 45 and not self.clock_instruction
                       and packing_counter.draw(c, self, reading_area))
            if not packing:
                if c.small_window:
                    board_text.show(c, reading_area, text, color, 20)
                else:
                    c.text(text, 955, 559, 15, color, width=296)
            c.button(
                TABLE_BUTTON, "Testbench" if difficulty(self.number) else "Truth table  /  live test",
                self.open_reference,
            )
        self.draw_check_button((940, 649, 322, 48), self.check_caption)
        if lead := self.checked_repair_lead:
            name = f"Select {lead.pin} wire"
            c.button(self.case_wire_button, name, partial(self.select_checked_lead, lead), GOLD, INK, shortcut="S")
            return
        if h := self.repair_socket:
            name = f"Start at {contact_label(self.pins, h)}"
            c.button(self.case_wire_button, name, partial(self.start_at_fault, h), GOLD, INK)
            return
        if gap := self.lamp_gap:
            pin = gap[0]
            index = self.level.modules.index(self.circuit.blocks[0])
            name = f"Find OUT    •    {contact_label(self.pins, self.pins[pin])}"
            c.button(self.case_wire_button, name, partial(self.frame_part, index, pin), GOLD, INK)
            return
        if offer := self.swap_offer:
            name = f"Swap {offer.first.pin} and {offer.second.pin}"
            c.button(self.case_wire_button, name, partial(self.swap_leads, offer), GOLD, INK, shortcut="S")
            return
        if self.marked_case and self.selected:
            c.button(self.case_wire_button, "Back to test   ·   Esc", self.back)
            return
        if self.alert and self.indication and (lead := self.circuit.case_wire(self.marked_case)):
            pin, end, _ = lead
            name = f"Select {pin} wire   •   {board.address(end)}"
            c.button(self.case_wire_button, name, partial(self.select_case_wire, self.marked_case), GOLD, INK,
                     shortcut="S")
            return
        if c.wire_keys:
            center(c, "Enter picks the wire color", (1101, 738), 16, FOAM)
            return
        keys = self.numbered_buttons
        key_tip = "Keys   " + "   ·   ".join(f"{j} for {pin}" for j, pin in enumerate(keys, 1)) if keys else ""
        if self.ready:
            if key_tip:
                center(c, key_tip, (1101, 738), 16, FOAM)
            return
        if step:
            if step.number in (3, 4):
                c.button((940, 712, 322, 51), "Skip this step   >", self.dock.skip_step)
            else:
                center(c, "Practice   ·   No stars at risk", (1101, 738), 16, FOAM)
            return
        if self.installing:
            text = "Place all the parts"
        elif is_lab(self.number):
            text = "Circuit drawing is free to open"
            if not self.circuit.error:
                text = f"Meter task   {self.measured + 1} / {len(self.probes) - 1}"
        elif self.trial and not self.circuit.error:
            if "Q0" in self.bits:
                text = "Tick paused" if self.editing_clock_board else next_step or "Follow the highlighted task"
            elif self.can_record:
                text = key_tip
            else:
                text = key_tip or next_step or "Set up the task, then check"
        else:
            text = key_tip
        if text:
            center(c, text, (1101, 738), 16, FOAM)

    @property
    def switch_body(self):
        """Locate the physical Drawbridge switch independently of its two contacts."""
        index = next(i for i, part in enumerate(self.level.modules) if "S1" in part.pins)
        return board.body(self, index)

    @property
    def switch_key(self):
        """Keep the switch usable while viewing the bridge on another board."""
        return self.number == 3 and "S1" in self.pins and self.mode == "play" and not self.switch_pause

    @property
    def switch_visible(self):
        """Do not tell a player to click a switch outside the current camera."""
        return self.pins["S1"][1] == self.page and self.view.crop.contains(self.switch_body)

    @property
    def pending_switch(self):
        """The Drawbridge loop works but the next observation needs a real toggle."""
        return self.number == 3 and self.has_task_help and self.trial is not None and not self.can_record

    def find_task_switch(self):
        """Only locate the live switch. A queued input must wait for its new frame."""
        if not self.pending_switch or not self.switch_key:
            return
        self.find_switch()
        self.switch_located = True
        self.find_pending = self.pins["S1"]
        self.pointer = self.view.cursor = (-1, -1)

    def find_switch(self):
        """Navigate to the switch without flipping it or giving credit for a trial."""
        if self.number != 3 or "S1" not in self.pins:
            return
        page = self.pins["S1"][1]
        if page != self.page:
            self.set_page(page)
        body = self.switch_body
        self.view.reveal_area(body.inflate(34, 68))
        self.motion.find(self, body.inflate(16, 16))

    def flip_switch(self):
        """Change the live current path for the next circuit check."""
        if self.number != 3 or not self.accept_switch():
            return
        self.switch_open = not self.switch_open
        self.alert = False
        self.message = ""
        self.update(edited=False)

    def open_reference(self):
        """Show a schematic for passive circuits or the live truth table for logic."""
        self.motion.table_presses.clear()
        self.schematic_started = self.now
        self.schematic_open = False
        self.test_started = None
        self.test_focus = None
        self.mode = "schematic" if self.level.networks else "table"
        self.c.targets.clear()

    @property
    def tested_cases(self):
        """Report the testbench cursor while leaving board inputs and trials alone."""
        if self.test_started is not None:
            if self.c.reduced_motion:
                return len(self.circuit.rows)
            return min(len(self.circuit.rows), int((self.time - self.test_started) / TEST_CASE_TIME))

    @property
    def testing(self):
        """True only while the sweep owns the input controls."""
        cases = self.tested_cases
        return cases is not None and cases < len(self.circuit.rows)

    def run_testbench(self):
        """Run every truth-table case or stop the current run."""
        self.motion.table_presses.clear()
        self.test_focus = None
        self.test_started = None if self.testing else self.time
        self.c.targets.clear()

    def toggle_schematic_switch(self):
        """Restart the example current without changing the player's switch or trials."""
        self.schematic_open = not self.schematic_open
        self.schematic_started = self.now

    def finish_homecoming(self):
        """Return from the finale before accepting the first map action."""
        self.show_map()
        self.homecoming_map_pending = True

    def victory_route(self):
        """Keep Enter and the green button on the same route, including side trips."""
        if self.number == STORY[-1]:
            return None, "Finish adventure", partial(self.tell, self.finish_homecoming, "finale")
        following = next_stop(self.number)
        if self.number == PIER_LABS[-1]:
            following = self.current
            if following in self.best:
                return None, "Back to the pier", self.show_map
        # After filling a gap in a legacy save, offer the next unplayed
        # lesson. Deliberate replays still advance one stop at a time.
        if self.first_win and not is_lab(self.number) and following in self.best:
            later = STORY[display_number(self.number) + 1 :]
            following = next((i for i in later if i not in self.best), following)
        return following, stop_name(following), partial(self.request_entry, following)

    def victory_buttons(self):
        """Offer the unlocked detour beside Start over when a hint cost a star."""
        following, caption, action = self.victory_route()
        bonus = None
        if self.number == 5:
            bonus = "Try Sandbox", "parts", self.open_sandbox
        elif self.number == METER_DEPARTURE:
            bonus = "Ferry to Meter Bay", "ferry", self.leave_for_meter_bay
        elif self.number == FERRY and self.ferry_entry:
            bonus = "Try two ferry lanterns", "ferry", self.open_ferry_lanterns
        elif self.number == SPLIT_CHANNEL:
            bonus = "Sort parcels", "parts", self.open_parcel_sorter
        elif self.scale_bench_available:
            bonus = "Try scale bench [B]", "meter", self.open_scale_bench
        elif self.number == 6:
            level = self.next_pier_lab()
            name = "Try Pier bonus levels"
            if level is None:
                name = f"Replay {stop_name(FIRST_LAB)}"
            elif level != FIRST_LAB or level in self.drafts.boards:
                name = f"Continue {stop_name(level)}"
            bonus = name, "lab", partial(self.request_entry, level or FIRST_LAB)
        return choices(self, self.show_map, caption, action, finish=following is None,
                       restart=self.hints and self.number, bonus=bonus)

    @property
    def lesson_control(self):
        """Name the lesson in the board's tool menu."""
        if difficulty(self.number) == "Super hard":
            return "Problem", self.problem
        return ("Circuit drawing" if is_lab(self.number) else "Lesson"), self.teach

    @property
    def board_title(self):
        return f"{stop_name(self.number)}   •   {self.level.title}"

    def open_ferry_lanterns(self):
        if self.ferry_entry and self.mode == self.drawn_mode and self.mode in ("map", "win"):
            self.ferry_entry(self)

    def open_parcel_sorter(self):
        if self.number == SPLIT_CHANNEL and self.won and self.mode == self.drawn_mode == "win":
            self.parcel_sorter = ParcelSorter(self)
            self.mode = "parcel_sorter"
            self.c.targets.clear()

    @property
    def scale_bench_available(self):
        return self.number == BALANCE_BRIDGE and self.won and self.circuit is not None and not self.circuit.error

    def open_scale_bench(self):
        """Carry the tested bridge into an isolated pair of training scales."""
        if self.scale_bench_available and self.mode == self.drawn_mode == "win" and score_visible(self):
            self.scale_bench = ScaleBench(self)
            self.mode = "scale_bench"
            self.c.targets.clear()

    def draw_win(self):
        """Show the level result with options to advance, replay or return to the map."""
        following = self.victory_route()[0]
        note = (
            "I’d call that shipshape wiring!",
            "I tested the whole pattern. You got it!",
            "I’d call that a clean rehearsal. Take a bow.",
            "",
            "Signal received! We’re one step closer to launch.",
        )[region(self.number)]
        if not self.number:
            note = "You’re ready for the pier! Meet me at the next lamp."
        elif self.hints:
            note = "Choose Start over to try for three stars without hints."
        elif self.rating < 3:
            note = f"Replay with {self.circuit.effective_par} wires to earn all three stars."
        elif self.number == 5:
            note = "I’d take that divider into Sandbox and try a few more routes."
        elif self.number == 16:
            note = "Plants watered. Dry-tank cutoff verified."
        elif self.number == METER_DEPARTURE:
            note = "Keep rehearsing or take the ferry to Meter Bay."
        elif self.number == STORY[-1]:
            note = "Launch sequence complete! Bring the sky ferry home."
        elif self.number == PIER_LABS[-1] and following is not None:
            note = f"All five Pier bonus levels cleared! Up next is {ALL_LEVELS[following].title}."
        elif self.first_win and self.number in (6, 14, 17, 20):
            note = f"New area unlocked!  {chapter(following)}"
        draw_victory(
            self,
            f"{stop_name(self.number)}  /  {self.level.title}",
            note,
            guide=self.guide,
        )
        if self.drawbridge_checked and score_visible(self):
            self.c.box((355, 16, 260, 42), DEEP, FOAM)
            self.c.box((665, 16, 260, 42), DEEP, FOAM)
            draw_drawbridge_observations(self.c, 37)
        self.victory.draw(self.pointer)
