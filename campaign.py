"""Signal Island. A standalone breadboarding campaign inside the planner's game loop."""

import json
from functools import partial
from pathlib import Path

import pygame as pg

import island_board as board
import island_dancer as dancer
import island_scenery as scenery
from console import GOLD, INK, MINT, MUTED, RED, TILE, WHITE, palette
from island_art import (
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
    stars,
    trail,
    wrap,
)
from island_check import draw_confirmation, draw_flow, follow_page
from island_circuit import SLOTS, Circuit, pin_holes, score
from island_controls import draw_controls
from island_drafts import Drafts
from island_flow import trace
from island_guide import Example, draw_datasheet, draw_lesson
from island_lab_view import draw_lab, draw_scope
from island_labs import ALL_LEVELS, FIRST_LAB, REPAIRS
from island_levels import LESSONS
from island_meter import FINDINGS, LIVE, PROBES, Probe, meter, readout
from island_story import Story
from island_trials import TRIALS, observe
from island_tutorial import DockGuide, draw_coach, draw_library_info, draw_objective
from island_victory import REVEAL, draw_victory, victory_button
from meter_bay import MeterBay
from wiring import normalized_wire, strip

ROUTES = (
    tuple(range(7)) + tuple(range(FIRST_LAB, len(ALL_LEVELS))),
    tuple(range(7, 15)),
    tuple(range(15, 21)),
)
WORLDS = ("The pier", "Logic Lagoon", "Chip Cove", "Meter Bay")


def stop_name(i):
    if i >= FIRST_LAB:
        return f"Pier lab {i - FIRST_LAB + 1}"
    return f"Level {i}" if i else "Tutorial"


def chapter(i):
    if not i:
        return "Tutorial"
    if i >= FIRST_LAB:
        return f"Pier lab   /   {i - FIRST_LAB + 1}"
    if i <= 6:
        return "01   /   Pier basics"
    if i <= 14:
        return "02   /   Logic Lagoon"
    if i <= 17:
        return "03   /   Chip Cove"
    return "03   /   Memory Point"


def progress(path):
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    result = {}
    for i in range(len(LESSONS)):
        value = data.get(str(i))
        if type(value) not in (float, int) or value not in ((0,) if i == 0 else (1, 1.5, 2, 2.5, 3)):
            break
        result[i] = value
    if 6 in result:
        for i in range(FIRST_LAB, len(ALL_LEVELS)):
            value = data.get(str(i))
            if type(value) not in (float, int) or value not in (1, 1.5, 2, 2.5, 3):
                break
            result[i] = value
    return result


class Campaign:
    def __init__(self, canvas, output_dir, home):
        self.c = canvas
        self.path = Path(output_dir) / "signal-island.json"
        self.home = home
        self.best = progress(self.path)
        self.drafts = Drafts(self.path.with_name("signal-drafts.json"))
        self.save_error = ""
        self.time = 0
        self.pointer = (-1, -1)
        self.ink = "Auto"
        self.number = None
        self.bay = MeterBay(self)
        self.show_map()

    @property
    def current(self):
        return next((i for i in range(len(LESSONS)) if i not in self.best), 20)

    def unlocked(self, i):
        if i >= FIRST_LAB:
            return (6 if i == FIRST_LAB else i - 1) in self.best
        return i <= self.current

    def region(self, i):
        if i >= FIRST_LAB or i <= 6:
            return 0
        return 1 if i <= 14 else 2

    @property
    def story_region(self):
        # Chip Cove and Memory Point share a map but have separate scenery.
        return 3 if 18 <= self.number < FIRST_LAB else self.region(self.number)

    @property
    def coast(self):
        return (scenery.PIER, scenery.LAGOON, scenery.COVE, scenery.POINT)[self.story_region]

    @property
    def guide(self):
        # Browsing the map can take the player away from their active level.
        region = self.world if self.mode in ("map", "bay") else self.region(self.number)
        return dancer.NAME if region == 2 else GUIDE

    def portrait(self, x, floor, *, on_map=False):
        if self.guide == dancer.NAME:
            dancer.portrait(self.c, x, floor, 162 if on_map else 150, self.now, right=not on_map)
        else:
            shark(self.c, x, floor, 206 if on_map else 190, self.now)

    def visit(self, region):
        self.confirm_restart = False
        self.world = region
        self.c.targets.clear()
        if region == 3:
            return
        route = ROUTES[region]
        self.focus = next((i for i in route if i not in self.best), route[-1])

    @property
    def now(self):
        return 0 if self.c.reduced_motion else self.time

    def show_map(self):
        self.confirm_restart = False
        if self.number is not None and not self.won:
            self.drafts.save(self)
        self.reset_tools()
        self.mode = "map"
        self.focus = self.number if self.number is not None and not self.won else self.current
        if self.number is None:
            self.focus = next((i for i in reversed(self.drafts.boards) if self.unlocked(i)), self.current)
        if self.number is not None and self.number >= FIRST_LAB:
            self.focus = min(self.number + int(self.won), len(ALL_LEVELS) - 1)
        self.world = self.region(self.focus)
        self.c.targets.clear()

    def restart(self):
        if not self.confirm_restart:
            self.confirm_restart = True
            self.c.targets.clear()
            return
        self.choose(self.focus, restart=True)

    def choose(self, i, *, restart=False):
        self.confirm_restart = False
        self.focus = i
        if not self.unlocked(i):
            return
        if not restart and i == self.number and not self.won:
            self.mode = "play"
            self.c.targets.clear()
            return
        self.begin(i)
        if restart:
            self.drafts.save(self)
        elif self.drafts.restore(self):
            return
        if i not in self.best:
            self.tell(self.teach)
        elif i >= FIRST_LAB:
            self.teach()

    def tell(self, after=None, kind="intro"):
        self.mode = "story"
        self.story = Story(self, after or self.return_to_board, kind)
        self.c.targets.clear()

    def return_to_board(self):
        self.mode = "play"
        self.c.targets.clear()

    def begin(self, i):
        self.c.targets.clear()
        self.number = i
        self.level = ALL_LEVELS[i]
        self.dock = DockGuide(self) if i == 0 else None
        self.mode = "play"
        self.won = False
        self.switch_open = False
        count = len(self.level.modules)
        self.slots = [None] * count
        self.wires = {}
        self.repair = None
        self.pages = 1
        self.page = 0
        self.hints = 0
        self.shown_hint = 0
        self.bits = dict.fromkeys(self.level.inputs.split(), 0)
        self.past = []
        self.future = []
        self.reset_tools()
        self.update()

    def teach(self):
        if self.number >= FIRST_LAB:
            self.lab_started = self.now
            self.gain_demo = False
            self.mode = "lab"
            self.c.targets.clear()
            return
        self.example = Example(self.level, self.number)
        self.mode = "lesson"
        self.c.targets.clear()

    def controls(self):
        self.mode = "controls"
        self.c.targets.clear()

    def datasheet(self):
        modules = self.level.modules
        module = next(
            (m for m in modules if m.op in ("MASK", "COPY") or m.pins[0] == "D0"),
            next(m for m in modules if m.op),
        )
        self.select_pin_demo(module)
        self.sheet_return = self.mode
        self.mode = "sheet"
        self.c.targets.clear()

    def select_pin_demo(self, module):
        self.sheet_module = module
        self.pin_setting = self.pin_stored = 0
        self.pin_started = self.now

    def reset_tools(self):
        self.start = self.selected = self.moving = None
        self.tips = None
        self.manual_reading = None
        self.drag = None
        self.message = ""
        self.alert = False
        self.indication = None

    @property
    def installing(self):
        return None in self.slots

    @property
    def can_repair(self):
        return (
            self.number >= FIRST_LAB
            and not self.repair
            and not self.wires
            and self.pages == 1
            and all(slot is None for slot in self.slots)
        )

    def start_repair(self):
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
    def trial(self):
        steps = TRIALS.get(self.number, ())
        return steps[self.stage] if self.stage < len(steps) else None

    @property
    def ready(self):
        return (
            not self.circuit.error
            and not self.circuit.bare_leds
            and not self.trial
            and self.measured == len(self.probes) - 1
        )

    @property
    def probes(self):
        return PROBES.get(self.number, (LIVE,))

    def move_probes(self):
        self.reset_tools()
        self.probe_index = (self.probe_index + 1) % len(self.probes)
        if not self.circuit.error and self.probe_index == self.measured + 1:
            self.measured = self.probe_index
        self.reading = meter(self.circuit, self.probes[self.probe_index])

    def toggle_meter(self):
        active = self.tips is not None
        self.reset_tools()
        if not active:
            self.tips = []

    def touch_meter(self, h):
        if len(self.tips) == 2:
            self.tips.clear()
            self.manual_reading = None
        self.tips.append(h)
        if len(self.tips) != 2:
            return
        probe = Probe("Hand meter", *self.tips)
        self.manual_reading = meter(self.circuit, probe)
        if self.circuit.error or self.measured + 1 >= len(self.probes):
            return
        target = self.probes[self.measured + 1]
        if target.phase is None and target.terminals(self.circuit) == probe.terminals(self.circuit):
            self.measured += 1
            self.probe_index = self.measured
            self.reading = self.manual_reading

    def update(self, edited=True):
        self.indication = None
        if edited:
            self.stage = 0
            self.probe_index = self.measured = 0
        self.pins = pin_holes(self.level, self.slots)
        self.circuit = Circuit(self.level, self.pins, self.wires, self.switch_open)
        self.reading = meter(self.circuit, self.probes[self.probe_index])
        if edited:
            observe(self)

    def snapshot(self):
        return self.wires.copy(), self.slots.copy(), self.pages, self.page, self.repair

    def record(self):
        self.past.append(self.snapshot())
        self.future.clear()

    def history(self, redo=False):
        src, dst = (self.future, self.past) if redo else (self.past, self.future)
        self.reset_tools()
        if not src:
            self.message = "No more changes in that direction."
            return
        if self.dock and not redo and not self.installing and not self.wires:
            self.dock.practiced = True
        dst.append(self.snapshot())
        self.wires, self.slots, self.pages, self.page, self.repair = src.pop()
        self.update()

    def set_page(self, page):
        self.indication = None
        self.alert = False
        if page == self.pages:
            self.record()
            self.pages += 1
        self.page = page
        self.drag = self.selected = None
        self.message = (
            "The extra board has independent rails. Wire between boards using the arrows." if page else ""
        )

    def pick_color(self, color):
        if not self.selected:
            self.ink = color
            return
        if self.wires[self.selected] != color:
            self.record()
            self.wires[self.selected] = color

    def remove(self, wire):
        if wire in self.wires:
            self.record()
            del self.wires[wire]
            self.reset_tools()
            self.update()

    def connect(self, h):
        self.indication = None
        self.selected = None
        self.message = ""
        self.alert = False
        if self.start is None:
            self.start = h
            return
        start, self.start = self.start, None
        if start == h:
            return
        w = normalized_wire(start, h)
        if w in self.wires:
            self.selected = w
            return
        self.record()
        self.wires[w] = self.ink
        self.update()
        if strip(start) == strip(h):
            self.message = "These holes share a strip already. Undo to save a jumper."

    def indicate(self, h, advice):
        """Keep the marker on the diagnosed board, independent of paid hints."""
        if h is not None:
            self.page = h[1]
            self.indication = (board.point(h), self.time, f"{board.address(h)}   •   {advice}")
        elif self.installing:
            target = board.icon_position(self, self.slots.index(None))
            self.indication = (target, self.time, advice)

    def show_fault(self):
        self.reset_tools()
        fault = self.circuit.short
        bare = self.circuit.bare_leds
        if bare and not fault:
            fault = "LED path with no resistor at " + ", ".join(sorted(bare)) + "."
        self.message = fault or self.circuit.error
        self.alert = True
        if self.circuit.short:
            advice = "Trace the highlighted connection. Right-click a jumper to remove it."
        elif bare:
            advice = "Put a resistor in series on either side of the LED."
        elif self.installing:
            advice = "Pick the marked part, then click a green slot to place it."
        else:
            advice = "Hover over the marked pin to trace its connections. Check again after your edit."
        self.indicate(self.circuit.fault_hole, advice)

    def footprint(self, i, slot):
        if len(self.level.modules[i].pins) == 8:
            return {slot, slot + 6}
        return {slot}

    def occupying_part(self, i, slot):
        footprint = self.footprint(i, slot)
        for j, other in enumerate(self.slots):
            if j != i and other is not None and footprint & self.footprint(j, other):
                return j

    def available(self, i, slot):
        if slot is None or (len(self.level.modules[i].pins) == 8 and slot % SLOTS >= 6):
            return False
        return self.occupying_part(i, slot) is None

    def place_all(self):
        if not self.installing:
            return
        self.record()
        self.reset_tools()
        for i, slot in enumerate(self.slots):
            if slot is not None:
                continue
            for local in (1, 4, 7, 10, 2, 9, 0, 5, 6, 11, 3, 8):
                candidate = self.page * SLOTS + local
                if self.available(i, candidate):
                    self.slots[i] = candidate
                    break
        self.update()
        self.message = ""
        if self.installing:
            self.message = "Leave two opposite slots free for the eight-pin chip, or add a board."

    def pick_part(self, i):
        self.reset_tools()
        self.moving = i
        self.drag = self.pointer

    def put_back(self, i):
        self.reset_tools()
        if self.slots[i] is None:
            return
        self.record()
        self.slots[i] = None
        self.update()
        self.message = "Part returned to the library. Jumpers stay in their holes."

    def relocate(self, slot):
        i = self.moving
        if i is None:
            return
        if len(self.level.modules[i].pins) == 8 and slot % SLOTS >= 6:
            slot -= 6
        blocked = self.occupying_part(i, slot)
        if blocked is not None:
            self.message = "That spot is taken. Pick a green slot or press Esc."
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
        if not self.dock or self.indication:
            return set()
        pin = (step or self.dock.next_step()).pin
        return {strip(self.pins[pin])} if pin else set()

    def speech(self):
        if self.shown_hint:
            return self.level.hints[self.shown_hint - 1]
        if self.number in FINDINGS and self.ready:
            return FINDINGS[self.number]
        if self.tips is not None:
            return "The meter subtracts black from red. Swap the two tips to reverse the sign. A floating contact has no voltage reference."
        if self.repair and self.circuit.error:
            return self.repair.symptom
        if self.number:
            return self.level.dialogue
        return self.dock.next_step().tip

    def review(self, direction):
        self.indication = None
        self.shown_hint = (self.shown_hint + direction) % (self.hints + 1)

    def hint(self):
        self.indication = None
        self.hints = min(2, self.hints + 1)
        self.shown_hint = self.hints
        self.tell(kind="hint")
        self.message = ""
        self.alert = False

    @property
    def rating(self):
        return score(len(self.wires), self.level.par, self.hints) if self.number else 0

    @property
    def live(self):
        if not self.circuit.rows:
            return None
        return self.circuit.rows[int("".join(map(str, self.bits.values())), 2)]

    def is_lit(self, pin):
        if self.mode == "flow":
            return pin in self.flow.leds and self.flow_phase >= self.flow.leds[pin]
        reading = self.live or self.circuit
        return pin in reading.lit and pin not in reading.unprotected

    def toggle(self, pin):
        self.indication = None
        self.bits[pin] ^= 1
        self.alert = False
        self.message = ""
        observe(self)

    def tick(self):
        self.indication = None
        if self.live is None:
            self.message = "Separate the outputs before clocking the memory."
            self.indicate(self.circuit.fault_hole, self.circuit.error)
            return
        levels = self.live.levels
        state = [p for p in self.bits if p.startswith("Q")]
        missing = next((f"D{p[1:]}" for p in state if f"D{p[1:]}" not in levels), None)
        if missing:
            self.message = "Connect the D inputs before tapping Tick."
            self.indicate(
                self.pins.get(missing), f"The memory needs a signal at {missing} before it can store a bit."
            )
            return
        for p in state:
            self.bits[p] = levels["D" + p[1:]]
        self.alert = False
        self.message = "Tick! The flip-flops captured their D inputs together."
        observe(self, tick=True)

    def check(self):
        """Run the actual layout once. The board is read-only until the check ends."""
        if self.mode != "play":
            return
        self.reset_tools()
        self.c.targets.clear()
        phase = self.probes[self.probe_index].phase
        self.sample_time = self.now if phase is None else phase
        self.flow = trace(self.circuit, self.live, time=self.sample_time)
        if not self.flow.wires:
            self.resolve_check()
            return
        self.mode = "flow"
        self.origin_page = self.page
        self.flow_started = self.time
        self.flow_duration = min(6.0, max(2.4, 0.9 * self.flow.stages))
        self.page = follow_page(self.flow, self.flow_phase, self.page)

    @property
    def flow_phase(self):
        if self.c.reduced_motion:
            return self.flow.stages
        return (self.time - self.flow_started) * self.flow.stages / self.flow_duration

    def advance(self, seconds):
        self.time += seconds
        if self.mode != "flow":
            return
        self.page = follow_page(self.flow, self.flow_phase, self.page)
        duration = 0 if self.c.reduced_motion else self.flow_duration
        if self.time - self.flow_started >= duration + 0.8:
            self.resolve_check()

    def stop_check(self):
        if self.mode == "flow":
            self.page = self.origin_page
        self.return_to_board()

    def resolve_check(self):
        self.stop_check()
        if self.circuit.error or self.circuit.bare_leds:
            self.show_fault()
            return
        if self.trial:
            self.message = "The wiring works! " + self.trial[1]
            return
        if not self.ready:
            self.message = "The wiring works! " + self.probes[self.measured + 1].action + " to continue."
            return
        if len(self.wires) > self.level.par:
            self.mode = "confirm"
            return
        self.complete()

    def complete(self):
        self.reset_tools()
        self.won = True
        self.mode = "win"
        self.win_started = self.time
        self.best[self.number] = max(self.rating, self.best.get(self.number, 0))
        self.c.targets.clear()
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp = self.path.with_suffix(".tmp")
            temp.write_text(json.dumps(self.best))
            temp.replace(self.path)
            self.drafts.save(self)
            self.save_error = ""
        except OSError:
            self.save_error = "Progress is in memory. Could not write the save file."

    def handle_board(self, pos, button):
        if self.tips is not None:
            h = board.contact(pos, self.page)
            if button == 3:
                self.reset_tools()
            elif h is not None and board.part_at(self, pos) is None:
                self.touch_meter(h)
            return
        i = board.part_at(self, pos)
        wire = board.wire_at(self, pos)
        if button == 3:
            if self.start or self.moving is not None:
                self.reset_tools()
            elif i is not None:
                self.put_back(i)
            else:
                self.remove(wire)
            return
        if self.moving is not None:
            slot = board.slot_at(pos, self.page, True)
            if slot is not None:
                self.relocate(slot)
            return
        h = board.contact(pos, self.page)
        if wire and pg.key.get_mods() & pg.KMOD_SHIFT:
            self.reset_tools()
            self.selected = wire
            return
        if i is not None and self.start:
            self.message = "That's the part body. Click a round pin or any exposed hole in its strip."
            self.alert = True
            pins = (self.pins[p] for p in self.level.modules[i].pins)
            nearest = min(pins, key=lambda h: pg.Vector2(pos).distance_squared_to(board.point(h)))
            self.indicate(nearest, "These round pins are the contacts. Pick the one you want to wire.")
            return
        if i is not None:
            self.pick_part(i)
            return
        if h and (
            self.start
            or not wire
            or h in self.pins.values()
            or h in wire
            or pg.Vector2(pos).distance_to(board.point(h)) <= 6
        ):
            self.connect(h)
            return
        self.reset_tools()
        self.selected = wire

    def back(self):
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
            if self.circuit.error:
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
        self.win_started = min(self.win_started, self.time - REVEAL)

    def event(self, event):
        self._handle_event(event)
        if (
            event.type in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP, pg.KEYDOWN)
            and self.number is not None
            and not self.won
            and self.mode in ("play", "story", "table", "schematic", "lab")
        ):
            self.drafts.save(self)

    def _handle_event(self, event):
        if self.mode == "bay":
            self.bay.event(event)
            return
        if event.type == pg.MOUSEMOTION:
            self.pointer = event.pos
            if self.mode == "play" and self.dock:
                self.dock.inspect(event.pos)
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
            if event.key == pg.K_ESCAPE or (
                self.mode in ("lesson", "sheet", "controls") and event.key == pg.K_RETURN
            ):
                self.back()
            elif self.mode == "play":
                if event.key == pg.K_z and event.mod & (pg.KMOD_CTRL | pg.KMOD_GUI):
                    self.history(bool(event.mod & pg.KMOD_SHIFT))
                elif event.key in (pg.K_DELETE, pg.K_BACKSPACE):
                    if self.moving is not None:
                        self.put_back(self.moving)
                    else:
                        self.remove(self.selected)
                elif event.key == pg.K_RETURN:
                    self.check()
            return
        if event.type == pg.MOUSEBUTTONUP and event.button == 1 and self.mode == "play" and self.drag:
            slot = board.slot_at(event.pos, self.page, True)
            if slot is not None and self.moving is not None and self.drag != event.pos:
                self.relocate(slot)
            self.drag = None
            return
        if event.type != pg.MOUSEBUTTONDOWN:
            return
        self.pointer = event.pos
        if (
            self.mode == "play"
            and event.button in (1, 3)
            and (i := board.card_at(self, event.pos)) is not None
        ):
            if event.button == 3:
                self.put_back(i)
            else:
                self.pick_part(i)
        elif self.mode == "play" and board.BOARD.collidepoint(event.pos) and event.button in (1, 3):
            self.handle_board(event.pos, event.button)
        elif event.button == 1:
            self.c.hit(event.pos)

    def draw(self):
        self.c.targets.clear()
        self.c.screen.fill(DEEP)
        if self.mode == "story":
            self.story.draw()
        elif self.mode == "map":
            self.draw_map()
        elif self.mode == "bay":
            self.bay.draw()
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
                schematic(self.c, self.level, self.back, self.now - self.schematic_started)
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
                self.draw_table()
        self.c.draw_feedback()

    def draw_map(self):
        c = self.c
        c.text("SIGNAL ISLAND", 25, 23, 24, SUN, True)
        for j, name in enumerate(WORLDS):
            c.button(
                (355 + 144 * j, 14, 138, 40),
                name,
                partial(self.visit, j),
                MINT if j == self.world else TILE,
                INK if j == self.world else WHITE,
            )
        c.button((1147, 14, 110, 40), "Home", self.home)
        if self.world == 3:
            self.bay.draw_map()
            return
        c.text(f"{sum(self.best.values()):g} / 75 stars", 942, 23, 17, WHITE)
        route = ROUTES[self.world]
        trail(c, ALL_LEVELS, route, self.unlocked, self.best, self.focus, self.now, self.world)
        for i in route:
            x, y = STOPS[i]
            if i in self.drafts.boards and self.unlocked(i):
                pg.draw.circle(c.screen, DEEP, (x + 19, y + 17), 10)
                pg.draw.polygon(c.screen, MINT, ((x + 16, y + 12), (x + 16, y + 22), (x + 24, y + 17)))
            c.targets.append((pg.Rect(x - 65, y - 32, 130, 87), partial(self.choose, i)))
        if self.world == 0:
            ferry(c, partial(self.visit, 1), self.unlocked(7), self.now)
        c.box((946, 70, 334, 714), SEA, EDGE)
        self.portrait(1113, 263, on_map=True)
        center(c, self.guide.upper(), (1113, 293), 16, SUN, True)
        i = self.focus
        intro = f"I'm {GUIDE}. Let's bring the lighthouse back to life! Start at the dock and follow the trail up the island."
        if self.current or self.world:
            intro = (
                "Take the ferry to Logic Lagoon after stop 6, or follow the gold trail for five extra labs. The lab drawings are free.",
                "Welcome to Logic Lagoon! Try each gate with me before you wire it. The lighthouse crew needs eight signal circuits.",
                "Welcome to Chip Cove! I'll show you how a chip follows your lead. Then we'll teach the lighthouse a four-step dance.",
            )[self.world]
        if 20 in self.best:
            intro = "The lighthouse is back! Replay a stop for more stars, or head to the pier for five extra labs."
        wrap(c, intro, (972, 318, 285, 110), 17)
        c.box((968, 434, 291, 175), DEEP, EDGE)
        c.text(chapter(i), 985, 447, 15, FOAM)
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
            need = 6 if i == FIRST_LAB else i - 1
            center(c, "Finish " + stop_name(need).lower() + " first", (1113, 650), 17, SUN)
            c.button((970, 691, 287, 44), "Go to current stop", self.show_map)
        elif self.confirm_restart:
            c.button((970, 624, 287, 49), "Discard and restart", self.restart, SUN, INK)
            c.button((970, 691, 287, 44), "Cancel", self.back)
        else:
            label = "Play " + stop_name(i).lower()
            if i in self.drafts.boards or (i == self.number and not self.won):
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
        c = self.c
        i = self.number
        c.button((18, 16, 98, 40), "< Map", self.show_map)
        lab = i >= FIRST_LAB
        c.text(stop_name(i), 135, 13, 15, FOAM)
        c.text(self.level.title, 135, 37, 17, SUN, True, width=358)
        c.button((503, 16, 103, 40), "Story", self.tell)
        c.button((618, 16, 148, 40), "Lab drawing" if lab else "Lesson", self.teach)
        if i <= 6 and "M" not in self.level.pins:
            c.button((776, 16, 147, 40), "Controls", self.controls, FOAM, INK)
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
        if step:
            draw_objective(self, step)
        else:
            c.box((18, 75, 905, 73), SEA, EDGE)
            c.text("GOAL", 35, 103, 16, MINT, True)
            goal = self.level.goal
            if self.trial and not self.circuit.error:
                goal = f"Try it   {self.stage + 1}/{len(TRIALS[i])}     {self.trial[1]}"
            if not self.circuit.error and self.measured < len(self.probes) - 1:
                goal = "Try the meter. " + self.probes[self.measured + 1].action + " and watch the reading."
            wrap(c, goal, (126, 89, 776, 52), 18)
        board.draw_board(self, self.tutorial_targets(step))
        self.draw_tools(step)
        self.draw_instruments(step)
        board.inventory(self)
        if step:
            draw_library_info(self)
            draw_coach(self, step)
        if "W" in self.level.pins:
            draw_scope(self)
        if self.mode == "play" and self.indication:
            target, since, _ = self.indication
            point_out(
                c,
                target,
                self.time - since,
                self.pointer,
                gesture=dancer.point_at if self.guide == dancer.NAME else None,
            )

    def draw_tools(self, step):
        c = self.c
        c.button((18, 625, 76, 35), "Undo", self.history)
        c.button((101, 625, 76, 35), "Redo", partial(self.history, True))
        c.button((185, 625, 87, 35), "Clear", self.clear)
        c.text("Wire color" if not self.selected else "Recolor", 294, 633, 15, FOAM)
        palette(c, 384, 627, self.wires.get(self.selected, self.ink), self.pick_color)
        c.button((736, 625, 35, 35), "<", partial(self.set_page, max(0, self.page - 1)))
        center(c, f"B{self.page + 1}/{self.pages}", (808, 643), 16)
        c.button((844, 625, 35, 35), ">", partial(self.set_page, min(self.pages - 1, self.page + 1)))
        c.button((886, 625, 36, 35), "+", partial(self.set_page, self.pages))
        status = "Click two holes to wire. Click a wire to recolor it. Right-click to remove it."
        if self.message:
            status = self.message
        if self.start:
            status = f"From {board.address(self.start)}    •    Click the second hole. Esc cancels. Use < or > to cross boards."
        if self.selected:
            status = "Wire selected. Choose a color, press Delete to remove it or Esc to deselect."
        if self.moving is not None:
            status = "Choose a green slot. Jumpers stay in their holes. Esc cancels."
        if self.alert and self.message:
            status = self.message
        if self.installing and not (self.message or self.start or self.selected or self.moving is not None):
            status = "Choose a card in the Parts library. A green slot shows where a part fits."
            if self.dock:
                status = "Hover over a part to see its pins. Open Controls for an illustrated guide."
        if not self.alert and not self.start and self.moving is None:
            h = board.contact(self.pointer, self.page)
            idx = board.part_at(self, self.pointer)
            if h and not self.message:
                names = self.circuit.probe(h)
                status = board.address(h) + "    •    " + ("   ·   ".join(names) or "Free strip")
                if self.live and names:
                    status += f"    •    Signal {self.live.levels.get(names[0], '?')}"
            if idx is not None:
                m = self.level.modules[idx]
                status = f"{m.product or m.label}     •     {'   '.join(m.pins)}     •     Drag to move. Right-click to return."
        if self.tips is not None:
            prompt = (
                "Click a hole for the red probe.",
                "Now click a hole for the black probe.",
                "Click another hole to start a new reading.",
            )[len(self.tips)]
            status = prompt + "    •    Esc returns to wiring."
        c.box((18, 675, 905, 40), SEA, EDGE)
        c.text(status, 32, 685, 16, RED if self.alert else WHITE, width=878)
        c.box((18, 723, 905, 51), SEA, EDGE)
        is_dancer = self.guide == dancer.NAME
        if self.hints:
            c.button((25, 730, 31, 34), "<", lambda: self.review(-1))
            c.button((879, 730, 31, 34), ">", lambda: self.review(1))
        elif is_dancer:
            image = dancer.sprite(dancer.IDLE, 44)
            c.screen.blit(image, image.get_rect(center=(41, 748)))
        if self.shown_hint and not self.indication:
            center(c, f"Tip {self.shown_hint}", (108, 748), 15, SUN, True)
        else:
            for line, name in enumerate(self.guide.split()):
                center(c, name, (118 if is_dancer else 108, 738 + 20 * line), 15, SUN, True)
        text = step.tip if step else self.speech()
        if self.indication:
            text = self.indication[2]
        left = 184 if is_dancer else 164
        wrap(c, text, (left, 727, 871 - left, 43), 15, WHITE, 2)

    def clear(self):
        self.reset_tools()
        if self.wires:
            self.record()
            self.wires.clear()
            self.update()
            self.message = "Wires cleared. Undo restores them. Hints still count."

    def draw_instruments(self, step):
        c = self.c
        c.box((940, 411, 322, 226), SEA, EDGE)
        if self.number:
            stars(c, 1008, 439, 13, 3 - self.hints)
            count = len(self.wires)
            c.text(f"{count} wire" + ("" if count == 1 else "s") + " placed", 1065, 429, 15)
            if self.hints < 2:
                c.button((956, 465, 290, 36), "Ask for a hint   •   −1 star", self.hint, GOLD, INK)
            elif self.level.networks and self.number < FIRST_LAB:
                c.button((956, 465, 290, 36), "View schematic", self.open_reference)
            else:
                center(c, "Use < and > to review hints", (1101, 483), 15, GOLD)
        if self.level.networks:
            if self.number == 3:
                c.button(
                    (956, 537, 290, 41),
                    "Close switch" if self.switch_open else "Open switch",
                    self.flip_switch,
                )
                center(c, "An open switch leaves a gap.", (1101, 607), 15, FOAM)
            elif self.number == 5 or self.number >= FIRST_LAB:
                if self.tips is not None:
                    text = ("Red probe first", "Black probe next", "Red minus black")[len(self.tips)]
                    center(c, text, (1101, 527), 16, FOAM)
                    reading = readout(self.manual_reading, self.now)
                    if len(self.tips) == 2 and self.manual_reading is None:
                        reading = "Short circuit" if self.circuit.short else "Floating contact"
                    center(c, reading, (1101, 560), 18, MINT)
                    c.button((956, 585, 290, 36), "Return to lab meter", self.toggle_meter)
                elif "M" in self.level.pins:
                    view = self.probes[self.probe_index]
                    center(c, view.label, (1101, 527), 16, FOAM)
                    center(c, readout(self.reading, self.now, view), (1101, 560), 19, MINT)
                    if len(self.probes) > 1:
                        next_view = self.probes[(self.probe_index + 1) % len(self.probes)]
                        c.button((956, 585, 290, 36), next_view.action, self.move_probes)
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
            for j, p in enumerate(k for k in self.bits if not k.startswith("Q")):
                c.button(
                    (956 + j * 76, 514, 68, 35),
                    f"{p}   {self.bits[p]}",
                    partial(self.toggle, p),
                    MINT if self.bits[p] else TILE,
                    INK if self.bits[p] else WHITE,
                )
            if "Q0" in self.bits:
                c.button((1110, 514, 77, 35), "Tick", self.tick, GOLD, INK)
            text = "Each LED needs a series resistor."
            if self.live and not self.circuit.error:
                text = "   ".join(f"{p}={b}" for p, b in zip(self.level.outputs, self.live.actual))
            c.text(text, 955, 559, 15, FOAM, width=296)
            c.button((956, 587, 290, 34), "Truth table  /  live test", self.open_reference)
        c.button((940, 649, 322, 48), "Check circuit   >", self.check, MINT, INK)
        if self.ready:
            center(c, "Press Enter to test your circuit", (1101, 738), 16, FOAM)
            return
        if step:
            if step.number in (3, 4):
                c.button((940, 712, 322, 51), "Skip this step   >", self.dock.skip_step)
            else:
                center(c, "Practice   ·   No stars at risk", (1101, 738), 16, FOAM)
            return
        if self.installing:
            text = "Place all the parts"
        elif self.number >= FIRST_LAB:
            text = "Try the meter above" if not self.circuit.error else "Lab drawing is free to open"
        elif self.trial and not self.circuit.error:
            text = "Try the goal above"
        else:
            text = "Open Lesson for help"
        center(c, text, (1101, 738), 16, FOAM)

    def flip_switch(self):
        self.switch_open = not self.switch_open
        self.alert = False
        self.message = ""
        self.update(edited=False)
        observe(self)

    def open_reference(self):
        self.schematic_started = self.now
        self.mode = "schematic" if self.level.networks else "table"
        self.c.targets.clear()

    def draw_table(self):
        c = self.c
        c.box((285, 40, 710, 704), SEA, FOAM)
        c.text("Live test", 317, 70, 20, SUN, True)
        c.button((829, 60, 133, 37), "Back", self.back)
        explanation = (
            "Q is stored state. D is the next state."
            if "Q0" in self.bits
            else "Each row tests one switch combination."
        )
        c.text(explanation + "  ? means no signal.", 316, 114, 16, MUTED)
        out = "  ".join(self.level.outputs)
        for x, text in ((419, self.level.inputs), (633, "Target   " + out), (866, "Live   " + out)):
            center(c, text, (x, 170), 15, FOAM)
        if not self.circuit.rows:
            wrap(c, self.circuit.error, (325, 218, 635, 140), 18, RED)
        for i, row in enumerate(self.circuit.rows):
            y = 204 + i * 31
            if row is self.live:
                c.box((310, y - 14, 660, 30), EDGE)
            for x, value in ((419, row.inputs), (633, row.target), (866, row.actual)):
                center(c, "    ".join(value), (x, y), 16, MINT if x == 866 and row.passed else WHITE)
        if self.circuit.rows and self.circuit.error:
            wrap(c, self.circuit.error, (315, 684, 648, 54), 15, GOLD)
        elif self.circuit.rows:
            center(c, "The highlighted row follows the switches and clock.", (640, 714), 15, MUTED)

    def draw_win(self):
        c = self.c
        final = self.number == 20
        note = "Perfect wiring!"
        if self.rating < 3:
            note = "Try fewer wires and no hints for three stars."
            if len(self.wires) <= self.level.par:
                note = "Try again without hints for three stars."
        if not self.number:
            note = "You're ready for the pier. Let's light our first LED."
        elif final:
            note = "Four states, one lighthouse. The boats are safe again!"
        elif self.number in (6, 14, 17):
            note = f"New area unlocked!  {chapter(self.number + 1).split('/')[-1].strip()}"
        draw_victory(
            self,
            f"{stop_name(self.number)}  /  {self.level.title}",
            note,
            dancer_on_pier=self.guide == dancer.NAME,
        )
        victory_button(c, 356, "Map", self.show_map)
        victory_button(c, 509, "Retry", partial(self.choose, self.number))
        caption = f"Level {self.number + 1}    >"
        action = partial(self.choose, self.number + 1)
        if final:
            caption, action = "Finish adventure", partial(self.tell, self.show_map, "finale")
        if self.number >= FIRST_LAB:
            caption = f"Lab {self.number - FIRST_LAB + 2}    >"
        if self.number == len(ALL_LEVELS) - 1:
            caption, action = "Back to the pier", self.show_map
        if self.number == 6:
            c.button(
                (362, 650, 555, 30),
                "Or stay at the pier for five bonus labs",
                partial(self.choose, FIRST_LAB),
            )
        victory_button(c, 662, caption, action, primary=True)
        # Buttons stay live throughout the reveal. A click elsewhere skips the animation.
        c.targets.append((c.screen.get_rect(), self.skip_victory))
