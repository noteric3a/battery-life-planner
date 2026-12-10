"""Signal Island. A standalone breadboarding campaign inside the planner's game loop."""

import json
from functools import partial
from itertools import chain
from pathlib import Path

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, MUTED, RED, TILE, WHITE
from battery_quest.common.wiring import strip
from battery_quest.island import island_board as board
from battery_quest.island import island_dancer as dancer
from battery_quest.island import island_elephant as elephant
from battery_quest.island import island_scenery as scenery
from battery_quest.island.island_art import (
    DEEP,
    EDGE,
    FOAM,
    GUIDE,
    SEA,
    STOPS,
    SUN,
    center,
    ferry,
    point_out,
    schematic,
    shark,
    star,
    stars,
    trail,
    wrap,
)
from battery_quest.island.island_check import CHECKLIST, draw_checklist, draw_confirmation, draw_flow, task_list
from battery_quest.island.island_circuit import SLOTS, Circuit, module_holes, pin_holes, score
from battery_quest.island.island_controls import draw_controls
from battery_quest.island.island_drafts import Drafts
from battery_quest.island.island_editor import BoardEditor
from battery_quest.island.island_guide import Example, draw_datasheet, draw_lesson
from battery_quest.island.island_hint import HintVisit
from battery_quest.island.island_lab_view import draw_lab, draw_scope
from battery_quest.island.island_labs import ALL_LEVELS, FIRST_LAB, REPAIRS
from battery_quest.island.island_levels import BOOT_CAMP
from battery_quest.island.island_meter import LIVE, PROBES, Probe, measurement_goal, meter, readout
from battery_quest.island.island_progress import record_win, retry_progress_save, retry_save
from battery_quest.island.island_route import (
    LAGOON,
    PIER_LABS,
    ROUTES,
    STORY,
    TOTAL_STARS,
    current_stop,
    display_number,
    is_lab,
    is_memory,
    next_stop,
    previous_stop,
    region,
)
from battery_quest.island.island_story import Story
from battery_quest.island.island_table import draw_live_inputs, draw_table
from battery_quest.island.island_trials import TRIALS, experiment_key, record_trial, trial_matches
from battery_quest.island.island_tutorial import DockGuide, draw_coach, draw_library_info, draw_objective
from battery_quest.island.island_victory import REVEAL, draw_victory, victory_button
from battery_quest.meter_bay import triple_t
from battery_quest.meter_bay.bench_lessons import LABS
from battery_quest.meter_bay.meter_bay import MeterBay
from battery_quest.sandbox.sandbox import Sandbox

WORLDS = ("The pier", "Logic Lagoon", "Chip Cove", "Meter Bay")
WORLD_GUIDES = (GUIDE, elephant.NAME, dancer.NAME, triple_t.NAME)


def guide_portrait(c, guide, x, floor, height, time, *, right=True):
    """Draw the same character on the map, in lessons, and in the gallery."""
    artist = {dancer.NAME: dancer, elephant.NAME: elephant, triple_t.NAME: triple_t}.get(guide)
    if artist:
        artist.portrait(c, x, floor, height, time, right=right)
    else:
        shark(c, x, floor, round(height * 1.27), time)


def stop_name(i):
    """Format a saved stop ID as a tutorial, level number or optional lab."""
    if is_lab(i):
        return f"Pier lab {i - FIRST_LAB + 1}"
    return f"Level {display_number(i)}" if i else "Tutorial"


def chapter(i):
    """Choose the chapter title, distinguishing Memory Point from the rest of Chip Cove."""
    if is_memory(i):
        return "Memory Point"
    return WORLDS[region(i)]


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


class Campaign(BoardEditor):
    """Coordinate progression, circuit editing, guide visits and victory screens."""

    def __init__(self, canvas, output_dir, home, *, sandbox_entry=None):
        """Load campaign records and open the island map with the shared drawing canvas."""
        super().__init__()
        self.c = canvas
        self.path = Path(output_dir) / "signal-island.json"
        self.home = home
        self.best = progress(self.path)
        self.drafts = Drafts(self.path.with_name("signal-drafts.json"))
        self.save_error = ""
        self.pending_wins = {}
        self.time = 0
        self.ink = "Auto"
        self.number = None
        self.bay = MeterBay(self)
        self.sandbox = None
        self.sandbox_entry = sandbox_entry
        self.sandbox_return = None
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
        return (scenery.PIER, scenery.LAGOON, scenery.COVE, scenery.POINT)[self.story_region]

    @property
    def guide(self):
        """Use the map's guide while browsing and the level's guide while playing."""
        if self.mode == "bay":
            return triple_t.NAME
        # Browsing the map can take the player away from their active level.
        area = self.world if self.mode == "map" else region(self.number)
        return WORLD_GUIDES[area]

    def portrait(self, x, floor, *, on_map=False):
        """Draw the guide at floor height with the appropriate map or lesson scale."""
        guide_portrait(self.c, self.guide, x, floor, 162 if on_map else 150, self.now, right=not on_map)

    def visit(self, region):
        """Focus an island and choose a stop on its route."""
        self.confirm_restart = False
        self.world = region
        self.c.targets.clear()
        if region == 3:
            return
        route = ROUTES[region]
        self.focus = (
            self.current
            if self.current in route
            else next((i for i in route if i not in self.best), route[-1])
        )

    def show_map(self):
        """Save unfinished work and return to the map with a resumable stop selected."""
        self.hint_visit = None
        retry_save(self)
        self.confirm_restart = False
        if self.number is not None and not self.won:
            self.drafts.save(self)
        self.reset_tools()
        self.mode = "map"
        self.focus = self.number if self.number is not None and not self.won else self.current
        if self.number is None:
            self.focus = next((i for i in reversed(self.drafts.boards) if self.unlocked(i)), self.current)
        if is_lab(self.number):
            self.focus = (next_stop(self.number) or self.number) if self.won else self.number
        self.world = region(self.focus)
        self.c.targets.clear()

    def resume_saved_lab(self):
        """Focus an unfinished lab at startup when there is no circuit build to resume."""
        if self.focus not in self.drafts.boards and self.bay.drafts.entries:
            self.bay.focus = max(self.bay.drafts.entries)
            self.visit(3)

    def restart(self):
        """Require a second press before replacing an unfinished build."""
        if not self.confirm_restart:
            self.confirm_restart = True
            self.c.targets.clear()
            return
        self.choose(self.focus, restart=True)

    def choose(self, i, *, restart=False):
        """Resume an unlocked stop or start its introduction and lesson."""
        retry_save(self)
        self.confirm_restart = False
        self.focus = i
        self.c.targets.clear()
        if not self.unlocked(i):
            return
        if not restart and i == self.number and not self.won:
            self.mode = "play"
            return
        self.begin(i)
        if restart:
            self.drafts.save(self)
        elif self.drafts.restore(self):
            return
        if i not in self.best:
            self.tell(self.teach)
        elif is_lab(i):
            self.teach()

    def tell(self, after=None, kind="intro"):
        """Play a story scene and continue with the supplied action when it ends."""
        self.mode = "story"
        self.story = Story(self, after or self.return_to_board, kind)
        self.c.targets.clear()

    def begin(self, i):
        """Initialize a fresh board, input state and trial history for one stop."""
        self.hint_visit = None
        self.view.reset()
        self.c.targets.clear()
        self.number = i
        self.level = ALL_LEVELS[i]
        self.dock = DockGuide(self) if i == 0 else None
        self.mode = "play"
        self.won = False
        self.first_win = i not in self.best
        self.switch_open = False
        count = len(self.level.modules)
        self.slots = [None] * count
        self.wires = {}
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
        self.reset_tools()
        self.update()

    def teach(self):
        """Open the level's practice circuit or the lab's annotated drawing."""
        if is_lab(self.number):
            self.lab_started = self.now
            self.gain_demo = False
            self.lesson_probe = LIVE
            self.mode = "lab"
            self.c.targets.clear()
            return
        self.example = Example(ALL_LEVELS[self.number], self.number)
        self.mode = "lesson"
        self.c.targets.clear()

    def advance_counting(self):
        """Advance the binary primer without touching the player's circuit."""
        self.example.counting.advance()
        self.c.targets.clear()

    def review_counting(self):
        """Reopen the previous count or return from the gate diagram."""
        self.example.counting.back()
        self.c.targets.clear()

    def controls(self):
        """Show the control reference without editing the circuit."""
        self.mode = "controls"
        self.c.targets.clear()

    def datasheet(self):
        """Open the level's pin reference and remember which screen to return to."""
        modules = self.level.modules
        module = next(
            (m for m in modules if m.op in ("MASK", "COPY") or m.pins[0] == "D0"),
            next((m for m in modules if m.op), modules[0]),
        )
        self.select_pin_demo(module)
        self.sheet_return = self.mode
        self.mode = "sheet"
        self.c.targets.clear()

    def select_pin_demo(self, module):
        """Reset the practice inputs and stored bit for the selected component."""
        self.sheet_module = module
        self.pin_setting = self.pin_stored = 0
        self.pin_started = self.now
        self.pin_tick_at = None

    @property
    def can_repair(self):
        """Allow the repair challenge only on a fresh, empty lab board."""
        return (
            is_lab(self.number)
            and not self.repair
            and not self.wires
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
        self.update()
        self.return_to_board()

    @property
    def trials(self):
        """Return the list of demonstrations required for this level."""
        return TRIALS.get(self.number, ())

    @property
    def trial(self):
        """Get the next input demonstration, or None once all have been observed."""
        return self.trials[self.stage] if self.stage < len(self.trials) else None

    @property
    def can_record(self):
        """Allow manual recording only for a matching trial that needs no clock edge."""
        return "Q0" not in self.bits and trial_matches(self)

    @property
    def check_caption(self):
        """Name the board action consistently wherever the player is guided to it."""
        if self.can_record:
            return "Check task"
        if self.ready and (self.trials or self.number in PROBES):
            return "Finish level"
        return "Check circuit"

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

    def move_probes(self):
        """Select a prescribed probe pair and measure the circuit at those contacts."""
        self.reset_tools()
        self.c.targets.clear()
        self.probe_index = self.next_probe_index
        if not self.circuit.error and self.probe_index == self.measured + 1:
            self.measured = self.probe_index
        self.reading = meter(self.circuit, self.probes[self.probe_index])

    def read_tips(self, *, record=True):
        """Measure the player's contacts and credit a matching required observation."""
        probe = Probe("Hand meter", *self.tips)
        self.manual_reading = meter(self.circuit, probe)
        if not record or self.circuit.error or self.measured + 1 >= len(self.probes):
            return
        target = self.probes[self.measured + 1]
        if target.accepts(self.circuit, self.tips):
            self.measured += 1
            self.probe_index = self.measured
            self.reading = self.manual_reading

    def update(self, edited=True):
        """Rebuild the electrical model and recover the observations for this wiring."""
        self.indication = None
        self.tick_at = None
        # Trials belong to the tested connections. Undoing a stray lead should
        # restore the observations without rewinding switches, memory or hints.
        if edited and self.experiment is not None:
            self.experiments[self.experiment] = self.stage, self.measured, self.probe_index
        self.pins = pin_holes(self.level, self.slots)
        self.circuit = Circuit(self.level, self.pins, self.wires, self.switch_open)
        if self.number in TRIALS or self.number in PROBES:
            self.experiment = experiment_key(self.circuit)
        if edited or self.experiment is None:
            self.stage, self.measured, self.probe_index = self.experiments.get(self.experiment, (0, 0, 0))
        self.reading = meter(self.circuit, self.probes[self.probe_index])

    def snapshot(self):
        """Copy the editable board layout without rewinding inputs or earned progress."""
        return self.wires.copy(), self.slots.copy(), self.pages, self.page, self.repair

    def history(self, redo=False):
        """Undo or redo the layout and restore probes that still have valid contacts."""
        src, dst = (self.future, self.past) if redo else (self.past, self.future)
        if not src:
            self.message = "No more changes in that direction."
            return
        probes = self.tips
        self.reset_tools()
        if self.dock and redo and (practice := self.dock.practice_edit()) and practice[0]:
            self.dock.practiced = True
        dst.append(self.snapshot())
        self.wires, self.slots, self.pages, self.page, self.repair = src.pop()
        self.update()
        self.restore_tips(probes)

    @property
    def installing(self):
        """Leave the optional spare in the library until it is selected."""
        return any(slot is None and not m.optional for m, slot in zip(self.level.modules, self.slots))

    def place_all(self):
        """Fill open space without silently joining the player's existing terminals."""
        if not self.installing:
            return
        self.record()
        self.reset_tools()
        used = {strip(h) for h in self.pins.values()}
        used.update(strip(h) for wire in self.wires for h in wire)
        presets = [self.page * SLOTS + j for j in (1, 4, 7, 10, 2, 9, 0, 5, 6, 11, 3, 8)]
        order = sorted(enumerate(self.level.modules), key=lambda item: not item[1].is_controller)
        for i, part in order:
            if self.slots[i] is not None or part.optional:
                continue
            positions = board.positions(part, self.page)
            candidates = positions if part.is_controller else chain(presets, positions)
            for candidate in candidates:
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
        if self.slots[i] is None:
            return
        self.record()
        self.slots[i] = None
        self.update()
        self.message = "Part returned to the library. Jumpers stay in their holes."

    def place_in_view(self, slot):
        """Select the next unused copy once a new part lands on the board."""
        i = self.moving
        from_library = self.slots[i] is None
        super().place_in_view(slot)
        if from_library and self.moving is None:
            self.moving = next((j for j in board.card_members(self, i) if self.slots[j] is None), None)

    def relocate(self, slot):
        """Check the entire footprint before placing or moving the selected part."""
        i = self.moving
        if i is None:
            return
        if not board.in_bounds(self.level.modules[i], slot, self.pages):
            self.message = "Keep all the pins in rows A–J."
            self.alert = True
            return
        blocked = self.occupying_part(i, slot)
        if blocked is not None:
            self.message = "That spot is taken. Move to a clear spot or press Esc."
            self.alert = True
            part = self.level.modules[blocked]
            self.indicate(self.pins[part.pins[0]], f"The {part.label} is already using this space.")
            return
        moved = self.slots[i] is not None
        if self.slots[i] != slot:
            self.record()
            self.slots[i] = slot
            self.update()
        self.reset_tools()
        if moved:
            self.message = "Part moved. Jumpers stay in their original holes."

    def tutorial_targets(self, step=None):
        """Highlight the connected strip requested by the current dock lesson."""
        if not self.dock or self.indication:
            return set()
        pin = (step or self.dock.next_step()).pin
        return {strip(self.pins[pin])} if pin else set()

    @property
    def hint_pages(self):
        """Split the selected hint into individually reviewable wiring steps."""
        return self.level.hints[self.shown_hint - 1].splitlines() if self.shown_hint else ()

    def speech(self):
        """Choose the current hint, instrument guidance or level dialogue for the footer."""
        if self.shown_hint:
            return self.hint_pages[self.hint_page]
        if self.tips is not None:
            if self.moving_tip is not None:
                fixed = ("black", "red")[self.moving_tip]
                return f"I’ll hold the {fixed} probe still. Pick a hole for the other probe, or press Esc to cancel."
            if self.manual_reading is None and len(self.tips) == 2:
                if self.circuit.short:
                    return "I can’t read a shorted circuit. Choose Check circuit and I’ll point to the problem."
                return "I need a voltage reference. Try putting my black probe on the top blue rail of board 1."
            if len(self.tips) == 2 and self.circuit.net(self.tips[0]) == self.circuit.net(self.tips[1]):
                return "I see both tips on the same connection. I’ll read zero there even with a working circuit."
            return "I’m reading red minus black. Try Swap tips and watch which way the sign goes."
        if self.number in PROBES and self.ready:
            return f"I’ve logged our readings. Take another for free or choose {self.check_caption}."
        if self.repair and self.circuit.error:
            return self.repair.symptom
        if self.number:
            return self.level.dialogue
        return self.dock.next_step().tip

    def review(self, direction):
        """Cycle through the original dialogue and previously unlocked hint pages."""
        self.indication = None
        # Include the original dialogue, then each page of hints already purchased.
        pages = [(0, 0)]
        for tip, text in enumerate(self.level.hints[: self.hints], 1):
            pages.extend((tip, page) for page, _ in enumerate(text.splitlines()))
        i = pages.index((self.shown_hint, self.hint_page))
        self.shown_hint, self.hint_page = pages[(i + direction) % len(pages)]

    def hint(self):
        """Unlock the next hint up to the two-star limit and bring in the guide."""
        self.indication = None
        self.hints = min(2, self.hints + 1)
        self.shown_hint = self.hints
        self.hint_page = 0
        self.show_hint(f"Hint {self.hints}", self.hint_pages)
        self.message = ""
        self.alert = False

    def show_hint(self, title, lines):
        """Stop panning and let the guide speak over the current board."""
        self.view.release()
        self.hint_visit = HintVisit(self.c, self.guide, title, lines)

    def advance_hint(self, seconds):
        """Advance the visit and discard its click targets when the guide leaves."""
        if self.hint_visit.advance(seconds):
            self.hint_visit = None
            self.c.targets.clear()
            self.drawn_mode = None  # Wait for the exposed board to redraw before accepting clicks.

    @property
    def rating(self):
        """Compute stars for this attempt from wire count and hints used."""
        return score(len(self.wires), self.circuit.effective_par, self.hints) if self.number else 0

    @property
    def live(self):
        """Select the truth-table row matching the current inputs and stored bits."""
        if not self.circuit.rows:
            return None
        return self.circuit.rows[int("".join(map(str, self.bits.values())), 2)]

    @property
    def inputs_placed(self):
        """A truth-table row can drive the board once its input parts are present."""
        return all(pin in self.pins for pin in self.bits if not pin.startswith("Q"))

    def toggle(self, pin):
        """Flip a live input without recording a task."""
        if pin not in self.pins:
            return
        self.bits[pin] ^= 1
        self.inputs_changed()

    def inputs_changed(self):
        """Clear stale warnings so the player can try another setup."""
        self.indication = None
        self.alert = False
        self.message = ""

    def try_inputs(self, pattern):
        """Apply a truth-table pattern without changing clocked memory."""
        # Apply the whole row at once. The player can check this setup from the board.
        if self.mode != "table" or "Q0" in self.bits or not self.inputs_placed:
            return
        self.bits.update(zip(self.bits, map(int, pattern), strict=True))
        self.return_to_board()
        self.inputs_changed()

    @property
    def next_memory(self):
        """Sample every D pin from the same live row, even when the wiring is wrong."""
        row = self.live
        if row is None:
            return None
        bits = {p: row.levels.get("D" + p[1:]) for p in self.bits if p.startswith("Q")}
        if bits and None not in bits.values():
            return bits

    def tick(self):
        """Sample all connected D inputs together, preserving memory if any are missing."""
        self.indication = None
        pending = self.next_memory
        if pending is None:
            self.show_fault()
            return
        old = self.memory_value(self.bits)
        self.bits.update(pending)
        self.tick_at = self.time
        self.alert = False
        new = self.memory_value(self.bits)
        label = "Count" if len(pending) == 2 else "Bit"
        if self.number in (43, 44):
            label, old, new = "Stored pair", f"{old:02b}", f"{new:02b}"
        self.message = f"{label} held at {new}." if new == old else f"{label} changed from {old} to {new}."
        record_trial(self, tick=True)

    @staticmethod
    def memory_value(values, prefix="Q"):
        """Decode the low bit and optional high bit of the named register."""
        return values[prefix + "0"] + 2 * values.get(prefix + "1", 0)

    def check(self):
        """Run the actual layout once. The board is read-only until the check ends."""
        if self.mode != "play":
            return
        self.reset_tools()
        self.c.targets.clear()
        phase = self.probes[self.probe_index].phase
        self.sample_time = self.now if phase is None else phase
        self.start_flow(self.sample_time)

    def advance(self, seconds):
        """Route elapsed time to the active hint, free build or campaign animation."""
        if self.hint_visit:
            self.advance_hint(seconds)
            return
        if self.mode == "sandbox":
            self.sandbox.advance(seconds)
        super().advance(seconds)

    def resolve_check(self):
        """Finish playback and explain faults, request remaining work or award the win."""
        self.stop_check()
        if self.circuit.error or self.circuit.bare_leds:
            if self.dock and self.dock.guide_open_path():
                return
            self.show_fault()
            return
        if record_trial(self):
            self.drafts.save(self)
            self.message = (
                "Task checked. The checklist shows what to try next."
                if self.trial
                else "All tasks checked. Choose Finish level."
            )
            return
        if self.trial:
            self.message = "The wiring works. " + self.trial[1]
            return
        if not self.ready:
            self.message = "The wiring works! " + self.probes[self.measured + 1].action + " to continue."
            return
        if len(self.wires) > self.circuit.effective_par:
            self.mode = "confirm"
            return
        self.complete()

    def complete(self):
        """End the attempt, start the celebration and record its score."""
        self.reset_tools()
        self.won = True
        self.mode = "win"
        self.win_started = self.time
        self.c.targets.clear()
        record_win(self)

    def back(self):
        """Dismiss the current overlay or cancel the active tool before leaving the board."""
        if self.mode in ("flow", "confirm"):
            self.stop_check()
        elif self.mode == "story":
            self.story.finish()
        elif self.mode == "map" and self.confirm_restart:
            self.confirm_restart = False
        elif self.mode == "map":
            self.home()
        elif self.mode == "sheet":
            self.mode = self.sheet_return
        elif self.mode == "table":
            self.mode = "play"
            if self.circuit.error or self.circuit.bare_leds:
                self.show_fault()
        elif self.mode in ("schematic", "lesson", "lab", "controls"):
            self.mode = "play"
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

    def skip_victory(self):
        """Reveal all earned stars immediately without changing the result."""
        self.win_started = min(self.win_started, self.time - REVEAL)

    def event(self, event):
        """Dispatch player input and autosave changes to unfinished levels."""
        if self.hint_visit:
            self.hint_visit.event(event)
            self.advance_hint(0)
            return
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
            and self.mode in ("play", "story", "table", "schematic", "lab")
        ):
            self.drafts.save(self)

    def _handle_event(self, event):
        """Route keyboard and mouse actions according to the active screen and tool."""
        if self.mode == "bay":
            self.bay.event(event)
            return
        if event.type == pg.MOUSEMOTION:
            if self.mode == "play" and self.dock and self.dock.inspect(self.pointer):
                self.drafts.save(self)
            return
        if event.type == pg.KEYDOWN:
            if self.mode == "flow" and event.key in (pg.K_SPACE, pg.K_RETURN):
                self.resolve_check()
                return
            if self.mode == "win" and event.key in (pg.K_SPACE, pg.K_RETURN):
                self.skip_victory()
                return
            if self.mode == "story":
                self.story.key(event.key)
                return
            if self.mode == "lesson" and self.example.counting_active and event.key == pg.K_RETURN:
                self.advance_counting()
                return
            if (
                self.mode == "lesson" and self.number == BOOT_CAMP
                and not self.example.powered and event.key == pg.K_RETURN
            ):
                self.example.connect_nano()
                self.c.targets.clear()
                return
            if event.key == pg.K_ESCAPE or (
                self.mode in ("lesson", "sheet", "controls") and event.key == pg.K_RETURN
            ):
                self.back()
            elif self.mode == "play" and event.key == pg.K_F1:
                self.controls()
            elif self.mode == "play":
                self.edit_key(event)
            return
        if event.type == pg.MOUSEBUTTONUP and event.button == 1 and self.mode == "play" and self.drag:
            self.drop_part()
            return
        if event.type != pg.MOUSEBUTTONDOWN:
            return
        if (
            self.mode == "play"
            and event.button in (1, 3)
            and (i := board.card_at(self, event.pos)) is not None
        ):
            copies = board.card_members(self, i)
            if len(copies) == 1:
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

    def draw(self):
        """Paint the current screen and register only its active controls."""
        self.drawn_mode = self.mode
        if self.hint_visit:
            self.hint_visit.draw()
            self.c.draw_feedback()
            return
        self.c.targets.clear()
        self.c.screen.fill(DEEP)
        if self.mode == "story":
            self.story.draw()
        elif self.mode == "map":
            self.draw_map()
        elif self.mode == "bay":
            self.bay.draw()
        elif self.mode == "sandbox":
            self.sandbox.draw()
        elif self.mode == "win":
            self.draw_win()
        elif self.mode == "flow":
            draw_flow(self)
        elif self.mode in ("lesson", "lab", "sheet", "schematic", "controls"):
            self.c.screen.blit(scenery.seascape(self.coast), (0, 0))
            if self.mode == "lesson":
                draw_lesson(self)
            elif self.mode == "lab":
                draw_lab(self)
            elif self.mode == "sheet":
                draw_datasheet(self)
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
            self.c.targets.clear()
            shade = pg.Surface(self.c.screen.get_size(), pg.SRCALPHA)
            shade.fill((3, 13, 28, 193))
            self.c.screen.blit(shade, (0, 0))
            if self.mode == "confirm":
                draw_confirmation(self)
            else:
                draw_table(self)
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

    def open_logic_board(self, on_return=None):
        """Open the persistent logic board with the appropriate back action."""
        if self.sandbox is None:
            self.sandbox = Sandbox(self.c, self.path.with_name("sandbox.json"), self.leave_sandbox)
        self.sandbox_return = on_return
        self.sandbox.back_label = "< Sandbox" if on_return else "< Map"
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
        return [
            (name, partial(retry_progress_save, game))
            for name, game in (("Campaign", self), ("Meter Bay", self.bay))
            if game.save_error or game.drafts.error
        ]

    def retry_progress(self):
        """Retry failed saves across the campaign, Meter Bay and Sandbox."""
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
        self.bay.focus = self.bay.current
        self.visit(3)

    def next_destination(self):
        """Offer a route out of a completed island while keeping every stop replayable."""
        if self.current not in self.best:
            n = self.current
            area = chapter(n)
            intro = f"The crew is waiting! Let's pick up the story at level {display_number(n)}."
            if n == 0:
                intro = "You mastered the instruments! Meet me at the dock to build your first circuit."
        elif (n := self.next_pier_lab()) is not None:
            area = "Bonus labs"
            intro = "The ferry made it home! Back at the pier, the crew has a few more circuits to repair."
        elif len(self.bay.best) < len(LABS):
            lab = LABS[self.bay.current - 1]
            goal = lab.tasks[0].goal
            if self.bay.current in self.bay.drafts.entries:
                goal = (
                    "Your experiment is waiting. Resume with the same meter settings, probes and readings."
                )
            return (
                "You finished the story and all five pier labs! Let's try the instruments in Meter Bay.",
                f"Meter Bay · Lab {self.bay.current}",
                lab.title,
                goal,
                "Visit Meter Bay   >",
                self.visit_current_lab,
            )
        else:
            return (
                "The lighthouse is shining and every lab is complete! What will you build next?",
                "Sandbox",
                "Free play",
                "Experiment with your own circuits or change a working example. Your stars stay safe.",
                "Open Sandbox   >",
                self.open_sandbox,
            )
        verb = "Resume" if n in self.drafts.boards else "Play"
        label = f"{verb} {stop_name(n).lower()}   >"
        return intro, area, ALL_LEVELS[n].title, ALL_LEVELS[n].goal, label, partial(self.choose, n)

    def draw_destination(self, replay, replay_action):
        """Show the recommended next destination and an option to replay."""
        c = self.c
        intro, area, title, goal, label, action = self.next_destination()
        wrap(c, intro, (972, 318, 285, 110), 17)
        c.box((968, 434, 291, 175), DEEP, EDGE)
        c.text(f"Up next   /   {area}", 985, 447, 15, MINT)
        c.text(title, 985, 481, 15, WHITE, True, width=255)
        wrap(c, goal, (985, 510, 255, 92), 15, MUTED, 3)
        c.button((970, 624, 287, 49), label, action, MINT, INK)
        c.button((970, 691, 287, 44), replay, replay_action)
        center(c, "Choose any stop to play it again.", (1113, 760), 14, FOAM)

    def draw_map(self):
        """Paint the selected island, progress markers and available travel actions."""
        c = self.c
        if self.sandbox and self.sandbox.unsaved_edits:
            c.button((18, 14, 316, 40), "Sandbox unsaved   ·   Retry save", self.retry_progress, SUN, INK)
        elif self.pending_progress_saves():
            c.button((18, 14, 316, 40), "Save incomplete   ·   Retry save", self.retry_progress, SUN, INK)
        else:
            c.text("SIGNAL ISLAND", 25, 23, 24, SUN, True)
        for j, name in enumerate(WORLDS):
            c.button(
                (355 + 144 * j, 14, 138, 40),
                name,
                partial(self.visit, j),
                MINT if j == self.world else TILE,
                INK if j == self.world else WHITE,
            )
        if self.sandbox_entry or self.sandbox_unlocked:
            c.button((933, 14, 114, 40), "Sandbox", self.open_sandbox, SUN, INK)
        else:
            c.box((933, 10, 114, 48), SEA, EDGE)
            center(c, "Sandbox", (990, 24), 15, WHITE)
            center(c, "Beat level 5", (990, 44), 14, SUN)
        score, total = (self.bay.best, self.bay.total) if self.world == 3 else (self.best, TOTAL_STARS)
        star(c.screen, 1067, 34, 11, 1)
        center(c, f"{sum(score.values()):g} / {total}", (1122, 34), 15)
        c.button((1168, 14, 57, 40), "Home", self.home)
        if self.world == 3:
            self.bay.draw_map()
            return
        route = ROUTES[self.world]
        trail(c, ALL_LEVELS, route, self.unlocked, self.best, self.focus, self.now, self.world)
        for i in route:
            x, y = STOPS[i]
            if i in self.drafts.boards and self.unlocked(i):
                pg.draw.circle(c.screen, DEEP, (x + 19, y + 17), 10)
                pg.draw.polygon(c.screen, MINT, ((x + 16, y + 12), (x + 16, y + 22), (x + 24, y + 17)))
            c.targets.append((pg.Rect(x - 70, y - 50, 140, 105), partial(self.choose, i)))
        if self.world == 0:
            ferry(c, partial(self.visit, 1), self.unlocked(LAGOON[0]), self.now)
        c.box((946, 70, 334, 714), SEA, EDGE)
        self.portrait(1113, 263, on_map=True)
        center(c, self.guide.upper(), (1113, 293), 16, SUN, True)
        i = self.focus
        resume = i in self.drafts.boards or (i == self.number and not self.won)
        if i == route[-1] and i in self.best and not resume and not self.confirm_restart:
            self.draw_destination(f"Replay {stop_name(i).lower()}", partial(self.choose, i))
            return
        intro = f"Ahoy, crew! I’m {GUIDE}. Meet me on the dock and we’ll get a beam back in that lighthouse."
        if self.current or self.world:
            intro = (
                "I cast off for Logic Lagoon after stop 6. Fancy five more labs? Follow my gold trail. The drawings are on me.",
                "I’ve got a button. I’ve got a hunch. I’ll see what one press can do before I reach for a gate.",
                "I begin with a chip that repeats my cue. By the end of rehearsal, I shall have the lighthouse in a four-step dance.",
            )[self.world]
        if self.world == 1:
            if i in LAGOON[15:]:
                intro = "One signal. Two places. Can I split it? I’ll use a spare hole on the same strip and watch both paths."
            elif i in LAGOON[7:]:
                intro = "I’ll link two gates. First I read one output. Then I follow it. What does the next gate do with my bit?"
        elif self.world == 2 and is_memory(i):
            intro = "I prepare the next pose at D. I hold the last at Q. Please give me one Tick when you are ready."
            if "Q1" in ALL_LEVELS[i].inputs:
                intro = "I place Q1 on the left and Q0 on the right. Please watch both lights take their cues on the same beat."
        if STORY[-1] in self.best:
            intro = "The lighthouse is back! Pick a stop to replay it, or try your own circuits in Sandbox."
            if self.current not in self.best:
                intro = "The lighthouse is back! The new stops are open. Your previous stars are safe, and each new circuit can earn three more."
            elif self.next_pier_lab() is not None:
                intro = "The lighthouse is back! Follow the gold trail on the pier to find the remaining bonus labs."
        wrap(c, intro, (972, 318, 285, 110), 17)
        c.box((968, 434, 291, 175), DEEP, EDGE)
        heading = stop_name(i)
        if i and not is_lab(i):
            heading += f"   /   {chapter(i)}"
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
            center(c, "Finish " + stop_name(need).lower() + " first", (1113, 650), 17, SUN)
            route = 0 if is_lab(i) and 6 in self.best else region(self.current)
            c.button((970, 691, 287, 44), "Go to current stop", partial(self.visit, route))
        elif self.confirm_restart:
            c.button((970, 624, 287, 49), "Discard and restart", self.restart, SUN, INK)
            c.button((970, 691, 287, 44), "Cancel", self.back)
        else:
            label = ("Replay " if i in self.best else "Play ") + stop_name(i).lower()
            if resume:
                label = "Resume build"
            c.button((970, 624, 287, 49), label, partial(self.choose, i), MINT, INK)
            if i in self.drafts.boards:
                c.button((970, 691, 287, 44), "Start over", self.restart)
            elif self.current:
                c.button((970, 691, 287, 44), "Replay tutorial", partial(self.choose, 0))
        if self.drafts.error:
            center(c, "Autosave failed. Builds are in memory.", (1113, 760), 14, RED)
        elif self.drafts.boards:
            center(c, "Green arrows mark saved builds.", (1113, 760), 14, FOAM)
        else:
            center(c, "Gold stars mark your best run.", (1113, 760), 14, FOAM)

    def draw_level(self):
        """Compose the goal, breadboard, inventory, instruments and guide cues."""
        c = self.c
        i = self.number
        c.button((18, 16, 98, 40), "< Map", self.show_map)
        lab = is_lab(i)
        c.text(stop_name(i), 135, 13, 15, FOAM)
        c.text(self.level.title, 135, 37, 17, SUN, True, width=358)
        c.button((503, 16, 103, 40), "Story", partial(self.tell, self.teach) if lab else self.tell)
        c.button((618, 16, 148, 40), "Lab drawing" if lab else "Lesson", self.teach)
        if i <= 6 and "M" not in self.level.pins:
            c.button((776, 16, 147, 40), "Controls", self.controls, FOAM, INK)
        else:
            c.button((448, 16, 42, 40), "?", self.controls, FOAM, INK)
        if self.level.inputs:
            c.button((776, 16, 147, 40), "Mini datasheet", self.datasheet, FOAM, INK)
        if "M" in self.level.pins:
            measuring = self.tips is not None
            c.button(
                (776, 16, 147, 40),
                "Back to wiring" if measuring else "Probe holes",
                self.toggle_meter,
                GOLD if measuring else FOAM,
                INK,
            )
        step = self.dock.next_step() if self.dock else None
        targets = self.tutorial_targets(step)
        if step:
            draw_objective(self, step)
        else:
            goal, pin = measurement_goal(self)
            if pin is not None:
                targets.add(strip(self.pins[pin]))
            labels, done = task_list(self)
            label = "DATA" if self.ready and i in PROBES else "GOAL"
            if labels:
                if done and not self.ready:
                    label = "NEXT TASK"
                    if self.trial:
                        goal = "Choose Check task to record this setup." if self.can_record else self.trial[1]
                c.box((18, 75, CHECKLIST.left - 26, 73), SEA, EDGE)
                c.text(label, 33, 83, 14, MINT, True)
                wrap(c, goal, (33, 102, CHECKLIST.left - 59, 43), 16, WHITE, 2)
                draw_checklist(self, labels, done)
            else:
                c.box((18, 75, 905, 73), SEA, EDGE)
                c.text(label, 35, 103, 16, MINT, True)
                wrap(c, goal, (126, 89, 776, 52), 18)
        hover_target = board.target_at(self, self.pointer)
        snapped = board.draw_board(self, targets, hover_target)
        self.draw_tools(step, hover_target)
        self.draw_instruments(step)
        board.inventory(self)
        if step:
            draw_library_info(self)
            draw_coach(self, step)
        if "W" in self.level.pins:
            draw_scope(self)
        self.view.draw(c.screen)
        if self.drag and self.moving is not None and self.pointer != self.drag and not snapped:
            image = board.icon(self, self.level.modules[self.moving], 2, vertical=self.vertical_placement)
            c.screen.blit(image, image.get_rect(center=self.view.cursor))
        if self.mode == "play" and self.indication:
            target, since, _ = self.indication
            if board.BOARD.collidepoint(target):
                if not self.view.crop.collidepoint(target):
                    return
                target = self.view.screen(target)
            point_out(
                c,
                target,
                self.time - since,
                self.view.cursor,
                gesture={dancer.NAME: dancer.point_at, elephant.NAME: elephant.point_at}.get(self.guide),
            )

    def draw_tools(self, step, hover_target):
        """Draw the editing controls and reviewable guide dialogue beneath the board."""
        self.draw_toolbar(hover_target)
        c = self.c
        c.box((18, 723, 905, 51), SEA, EDGE)
        is_dancer = self.guide == dancer.NAME
        if self.hints:
            c.button((25, 730, 31, 34), "<", lambda: self.review(-1))
            c.button((879, 730, 31, 34), ">", lambda: self.review(1))
        elif is_dancer:
            image = dancer.sprite(dancer.IDLE, 44)
            c.screen.blit(image, image.get_rect(center=(41, 748)))
        if self.shown_hint and not self.indication:
            label = f"Tip {self.shown_hint}"
            if len(self.hint_pages) > 1:
                label += f"   {self.hint_page + 1}/{len(self.hint_pages)}"
            center(c, label, (115, 748), 15, SUN, True)
        else:
            for line, name in enumerate(self.guide.split()):
                center(c, name, (118 if is_dancer else 108, 738 + 20 * line), 15, SUN, True)
        text = step.tip if step else self.speech()
        if self.indication:
            text = self.indication[2]
        left = 184 if is_dancer else 164
        wrap(c, text, (left, 727, 871 - left, 43), 15, WHITE, 2)

    def clear(self):
        """Remove all jumpers as one undoable edit while retaining parts and hint costs."""
        self.reset_tools()
        if self.wires:
            self.record()
            self.wires.clear()
            self.update()
            self.message = "Wires cleared. Undo restores them. Hints still count."

    def draw_instruments(self, step):
        """Offer the controls and live readings relevant to this level's goal."""
        c = self.c
        next_step = None
        c.box((940, 411, 322, 226), SEA, EDGE)
        if self.number:
            stars(c, 1008, 439, 13, self.rating if self.ready else 3 - self.hints)
            count = len(self.wires)
            c.text(f"{count} wire" + ("" if count == 1 else "s") + " placed", 1065, 429, 15)
            task = self.trial
            if task and not self.circuit.error and not self.circuit.bare_leds:
                task_help = partial(self.show_hint, "Next task", (task[1],))
                c.button((956, 465, 290, 36), "Task help   •   Free", task_help)
            elif self.hints < 2:
                c.button((956, 465, 290, 36), "Ask for a hint   •   −1 star", self.hint, GOLD, INK)
            elif self.level.networks and not is_lab(self.number):
                c.button((956, 465, 290, 36), "View schematic", self.open_reference)
            elif "\n" in self.level.hints[-1]:
                c.button((956, 465, 290, 36), "Review wiring steps   •   Free", self.hint)
            else:
                center(c, "Use < and > to review hints", (1101, 483), 15, GOLD)
        if self.level.networks:
            if self.number == 3:
                if "S1" in self.pins:
                    state = "Open" if self.switch_open else "Closed"
                    page = self.pins["S1"][1] + 1
                    center(c, f"Switch on B{page}   •   {state}", (1101, 540), 17, MINT)
                    center(c, "Click the switch to flip it.", (1101, 576), 16, WHITE)
                    center(c, "Drag it to move it.", (1101, 605), 15, FOAM)
                else:
                    center(c, "Place the switch on the board.", (1101, 563), 16, FOAM)
            elif self.number == 5 or is_lab(self.number):
                if self.tips is not None:
                    text = ("Red probe first", "Black probe next", "Red minus black")[len(self.tips)]
                    center(c, text, (1101, 527), 16, FOAM)
                    reading = readout(self.manual_reading, self.now, reduced_motion=c.reduced_motion)
                    fault = len(self.tips) == 2 and self.manual_reading is None
                    if fault:
                        reading = "Short circuit" if self.circuit.short else "Floating contact"
                    center(c, reading, (1101, 560), 18, RED if fault else MINT)
                    needs_scope = "W" in self.level.pins and not self.circuit.error and not self.ready
                    colors = (MINT, INK) if needs_scope else (TILE, WHITE)
                    c.button((956, 585, 290, 36), "Return to lab meter", self.toggle_meter, *colors)
                elif "M" in self.level.pins:
                    view = self.probes[self.probe_index]
                    center(c, view.label, (1101, 527), 16, FOAM)
                    value = readout(self.reading, self.now, view, reduced_motion=c.reduced_motion)
                    center(c, value, (1101, 560), 19, MINT)
                    if len(self.probes) > 1:
                        next_view = self.probes[self.next_probe_index]
                        active = not self.circuit.error and not self.ready
                        colors = (MINT, INK) if active else (TILE, WHITE)
                        c.button((956, 585, 290, 36), next_view.action, self.move_probes, *colors)
                else:
                    center(c, "5 V  •  B1 top rails", (1101, 535), 16, FOAM)
                    center(c, "A is positive. K is the return.", (1101, 588), 15, MUTED)
            elif self.number:
                wrap(
                    c,
                    "The top rails on B1 supply power. Five holes in each column share a strip. The middle gap separates the two sides.",
                    (956, 518, 290, 105),
                    16,
                    MUTED,
                )
        else:
            next_step = draw_live_inputs(self, 956, 514)
            row = self.live
            color = FOAM
            if self.circuit.short:
                text, color = "Short detected. Use Check circuit.", RED
            elif self.circuit.bare_leds:
                text, color = "Add a series resistor at " + min(self.circuit.bare_leds) + ".", RED
            elif self.installing:
                text = (
                    "Place remaining parts to see outputs." if self.inputs_placed
                    else "Place the buttons to use these inputs."
                )
            elif "?" in row.actual:
                text = "No signal yet. Check the wiring."
            elif self.circuit.error and all(r.passed for r in self.circuit.rows):
                text, color = self.circuit.error.split(".")[0] + ". Check wiring.", GOLD
            elif not row.passed:
                pin, value, target = row.first_difference(self.level.outputs)
                text = f"{pin}={value}   •   Target {target}"
                color = GOLD
            elif self.number == 13:
                count = int(row.actual, 2)
                text = f"L1 L0 = {row.actual}    •    {count} {'crate' if count == 1 else 'crates'}"
            elif "Q0" in self.bits:
                label = "Count" if "Q1" in self.bits else "Bit"
                now, after = self.memory_value(self.bits), self.memory_value(row.levels, "D")
                if self.number in (43, 44):
                    text = f"Stored {now:02b}   •   Next tick {after:02b}"
                else:
                    text = f"{label} now {now}   •   Next tick {after}"
            else:
                text = "   ".join(f"{p}={b}" for p, b in zip(self.level.outputs, row.actual))
            c.text(text, 955, 559, 15, color, width=296)
            c.button((956, 587, 290, 34), "Truth table  /  live test", self.open_reference)
        c.button((940, 649, 322, 48), self.check_caption + "   >", self.check, MINT, INK)
        if self.ready:
            tip = (
                "Tasks complete"
                if self.trials or self.number in PROBES
                else "Press Enter to test your circuit"
            )
            center(c, tip, (1101, 738), 16, FOAM)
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
            text = "Lab drawing is free to open"
            if not self.circuit.error:
                text = f"Meter task   {self.measured + 1} / {len(self.probes) - 1}"
        elif self.can_record:
            text = "Check task records this setup"
        elif next_step:
            text = "Next step    •    " + next_step
        elif self.trial and not self.circuit.error:
            text = "Try the goal above"
        else:
            text = "Open Lesson for help"
        center(c, text, (1101, 738), 16, FOAM)

    def flip_switch(self):
        """Change the live current path for the next circuit check."""
        self.switch_open = not self.switch_open
        self.alert = False
        self.message = ""
        self.update(edited=False)

    def open_reference(self):
        """Show a schematic for passive circuits or the live truth table for logic."""
        self.schematic_started = self.now
        self.schematic_open = False
        self.mode = "schematic" if self.level.networks else "table"
        self.c.targets.clear()

    def toggle_schematic_switch(self):
        """Restart the example current without changing the player's switch or trials."""
        self.schematic_open = not self.schematic_open
        self.schematic_started = self.now

    def draw_win(self):
        """Show the level result with options to advance, replay or return to the map."""
        c = self.c
        following = next_stop(self.number)
        # After filling a gap in a legacy save, offer the next unplayed
        # lesson. Deliberate replays still advance one stop at a time.
        if self.first_win and not is_lab(self.number) and following in self.best:
            later = STORY[display_number(self.number) + 1 :]
            following = next((i for i in later if i not in self.best), following)
        final = self.number == STORY[-1]
        note = (
            "I’d call that shipshape wiring!",
            "I tested the whole pattern. You got it!",
            "I’d call that a clean rehearsal. Take a bow.",
        )[region(self.number)]
        if self.rating < 3:
            note = "Try fewer wires and no hints for three stars."
            if len(self.wires) <= self.circuit.effective_par:
                note = "Try again without hints for three stars."
        if not self.number:
            note = "I think you’re ready for the pier. I’ll meet you at our next lamp."
        elif self.number == 5:
            note = "I’d take that divider into Sandbox and try a few more routes."
        elif final:
            note = "I see all four cues on the lighthouse. The boats can find their way home."
        elif self.first_win and self.number in (6, 14, 17):
            note = f"New area unlocked!  {chapter(following)}"
        draw_victory(
            self,
            f"{stop_name(self.number)}  /  {self.level.title}",
            note,
            guide=self.guide,
        )
        victory_button(c, 356, "Map", self.show_map)
        victory_button(c, 509, "Replay", partial(self.choose, self.number))
        if final:
            caption, action = "Finish adventure", partial(self.tell, self.show_map, "finale")
        elif following is None:
            caption, action = "Back to the pier", self.show_map
        else:
            caption = f"{'Lab' if is_lab(following) else 'Level'} {display_number(following)}    >"
            action = partial(self.choose, following)
        if self.number == 5:
            c.button((362, 650, 555, 30), "Try Sandbox   >", self.open_sandbox)
        elif self.number == 6:
            lab = self.next_pier_lab()
            bonus = "Or stay at the pier for five bonus labs"
            if lab is None:
                bonus = "Replay the first bonus lab"
            elif lab != FIRST_LAB or lab in self.drafts.boards:
                bonus = f"Continue with {stop_name(lab).lower()}   >"
            c.button(
                (362, 650, 555, 30),
                bonus,
                partial(self.choose, lab or FIRST_LAB),
            )
        victory_button(c, 662, caption, action, primary=True)
        # Buttons stay live throughout the reveal. A click elsewhere skips the animation.
        c.targets.append((c.screen.get_rect(), self.skip_victory))
