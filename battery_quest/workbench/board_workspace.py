"""Window layout for wiring. The editor and its camera keep native board coordinates."""

from dataclasses import dataclass

import pygame as pg

from battery_quest.common import board_buttons, board_text
from battery_quest.common.console import GOLD, INK, MINT, RED, TILE, WHITE, font
from battery_quest.common.wire_picker import WirePicker, swatches
from battery_quest.common.wiring import WIRE_COLORS, normalized_wire
from battery_quest.island.aurora import flight_icon
from battery_quest.island import island_board as board
from battery_quest.island import (
    optical_bench, packing_counter, radio_scanner, sensor_sampler, switch_control, task_meter, task_sheet, wire_controls,
)
from battery_quest.island.echo_hint import echo_hand_probe_status
from battery_quest.island.extractor_station import draw_extractor
from battery_quest.island.feeder_station import display as draw_feeder
from battery_quest.island.fixtures import fixture_name
from battery_quest.island.gate_display import TRACE
from battery_quest.island.hydrophone_station import display as draw_hydrophone
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, GuideClearance, center, wrap
from battery_quest.island.island_board import ARROW_STEPS, BOARD
from battery_quest.island.island_branches import EXPLORE, GAP_BUTTONS
from battery_quest.island.island_check import flow_action, task_list, trace_device_outcome, trace_lamp_strip
from battery_quest.island import replay_controls, replay_gates
from battery_quest.island.trace_key import draw_replay_key
from battery_quest.island.island_editor import FIND_POWER, FIND_SUPPLY, contact_label
from battery_quest.island.island_choices import MODIFIERS
from battery_quest.island.island_gauges import measurement
from battery_quest.island.island_hint import EXPLAIN, HELP_BUTTON, REVIEW
from battery_quest.island.island_meter import PROBES, sample, tip_to_ground
from battery_quest.island.island_monitor import FLIGHT, flight_link, flight_status
from battery_quest.island.island_parts import ordered_lamps, pixel_part
from battery_quest.island.island_pulse import CLOCK_CAPTURE
from battery_quest.island.island_route import stop_name
from battery_quest.island.pump_station import draw_pump
from battery_quest.island.island_table import TABLE_BUTTON, can_locate, reviewed_row
from battery_quest.island.island_troubleshooting import review_button
from battery_quest.island.island_tutorial import draw_dock_portrait, draw_first_wire_steps, draw_link_progress
from battery_quest.island.island_trials import tick_trace_label
from battery_quest.meter_bay.bench_badges import badge
from battery_quest.meter_bay.bench_instruments import POWER_SWITCH, compact_meter
from battery_quest.meter_bay.meter_bay import BENCH_HINT, FIELD_GUIDE, LOG_READING, MeterBay
from battery_quest.meter_bay.rooftop import PANEL as METER_PANEL
from battery_quest.sandbox import part_examples, sandbox_guide, sandbox_meter
from battery_quest.sandbox.sandbox import TRY_NOT, TRY_NOT_LABEL
from battery_quest.sandbox.sandbox_library import RUN, button_rect, card_key
from battery_quest.workbench import dock_tasks, drawer_keys, drawer_layout, lab_help, part_controls as parts
from battery_quest.workbench.bench_motion import crosshair
from battery_quest.workbench.contact_controls import ContactCursor
from battery_quest.workbench.gate_readout import draw as draw_gate_signal
from battery_quest.workbench.memory_readout import draw as draw_memory_signal
from battery_quest.workbench.part_lens import PartLens
from battery_quest.workbench.probe_lens import ProbeLens
from battery_quest.workbench.save_status import SaveStatus
from battery_quest.workbench.wire_strip import WireStrip


LARGE = pg.Rect(12, 65, 1256, 619)
TASKS = pg.Rect(784, 10, 140, 43)
FORECAST = pg.Rect(128, 31, 155, 31)
# Leave the left 460 pixels available for the part close-up above a dense board.
QUICK_EXPLAIN = pg.Rect(590, 29, 186, 33)
PROBE_EXPLAIN = pg.Rect(478, 29, 180, 33)
TOOLS = pg.Rect(940, 10, 96, 43)
OPTIONS = pg.Rect(1065, 81, 178, 42)
TRY_PROBES = pg.Rect(668, 0, 108, 28)
PARTS = pg.Rect(1052, 10, 96, 43)
GUIDE = pg.Rect(1164, 10, 104, 43)
DOCK_PORTRAIT = pg.Rect(708, 4, 68, 56)
REPLAY_GUIDE = pg.Rect(14, 8, 166, 48)
COLOR = pg.Rect(285, 737, 220, 36)
COLORS = pg.Rect(274, 568, 473, 115)
EXTRA = pg.Rect(517, 737, 204, 36)
PRIMARY = pg.Rect(940, 734, 322, 43)
QUICK = pg.Rect(940, 690, 322, 39)
RESUME_AIM = pg.Rect(26, 694, 158, 32)
CHECK = pg.Rect(940, 649, 322, 48)
PLACE = pg.Rect(1120, 26, 126, 34)
BIG_BENCH = pg.Rect(612, 18, 155, 40)
INSTRUMENT = pg.Rect(1122, 10, 146, 42)
BENCH_VALUE = pg.Rect(933, 688, 335, 38)
BENCH_LOG = pg.Rect(933, 732, 335, 42)
BENCH_HELP = pg.Rect(732, 736, 187, 38)
BENCH_LENS = pg.Rect(608, 736, 114, 38)
MOUSE = (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP)


def convert(point, source, target):
    """Match nearest-neighbor scaling, including the first and last pixel of a hole."""
    x, y = point
    return (target.x + min(target.w - 1, round((x - source.x) * target.w / source.w)),
            target.y + min(target.h - 1, round((y - source.y) * target.h / source.h)))


def board_rect(rect, dest):
    """Scale a native board rectangle with the same rounding as its contacts."""
    area = rect.clip(BOARD)
    left, top = convert(area.topleft, BOARD, dest)
    right, bottom = convert(area.bottomright, BOARD, dest)
    return pg.Rect(left, top, right - left, bottom - top)


@dataclass
class Region:
    """A visible piece of the editor and its matching hit area in the window."""

    native: pg.Rect
    window: pg.Rect


def editor(app):
    """Only an unobstructed, editable board can receive workspace gestures."""
    if app.view != "island" or app.quit_open or app.settings_open:
        return
    game = app.campaign
    if game.entry or game.travel or game.star_book or game.hint_visit:
        return
    if game.mode in ("play", "flow"):
        return game
    if game.mode == "sandbox" and game.sandbox.mode in ("play", "flow"):
        return game.sandbox
    if game.mode == "bay" and game.bay.screen == "bench" and not game.bay.pending_dialogue:
        return game.bay


class BoardWorkspace:
    """Prioritize the breadboard. F2 docks the detailed instruments and parts alongside it."""

    def __init__(self):
        self.owner = self.active = None
        self.panels = False
        self.drawer = None
        self.cursor = (-1, -1)
        self.wire_pointer = (-1, -1)
        self.regions = []
        self.controls = {}
        self.forecast_target = None
        self.raised = []
        self.swallow_up = False
        self.switch_origin = None
        self.tray_press = None
        self.change_at = self.drawer_at = -1
        self.extent = self.from_extent = 1
        self.diagram = None
        self.part_lens = PartLens()
        self.task_count = None
        self.old_count = 0
        self.task_at = -1
        self.last_drawer = None
        self.cover = None
        self.close_at = -1
        self.double_size = None
        self.behind_tasks = None
        self.dock_step = self.detail = None
        self.dock_sheet = None
        self.guide_frame = None
        self.save_status = SaveStatus()
        self.pressed_handle = None
        self.picker = WirePicker(COLORS)
        self.strip = WireStrip()
        self.options = OPTIONS
        self.tidy_control = None
        self.reshape_control = None
        self.wire_zoom = ()
        self.tidy_enabled = False
        self.menu_keys = drawer_keys.DrawerKeys()
        self.lab_help = lab_help.LabHelp()
        self.lens = ProbeLens()
        self.contacts = ContactCursor()
        self.parked = None
        self.contact_history = None
        self.card_keys = False
        self.landing_cursor = None

    def prepare(self, app):
        """Project a stationary cursor onto the board about to be drawn."""
        g = editor(app)
        c = app.canvas
        # Island screens paint their own keycaps. An overlay can leave the
        # breadboard visible even while editor() blocks all board gestures.
        c.board_buttons = app.view == "editor"
        c.small_window = board_text.small_window(c.screen)
        c.replay_layout = None
        c.wire_zoom_in_big_board = bool(
            self.panels and g is not None and g is not app.campaign.bay
            and g.mode == "play" and self.zoom_end(g)
        )
        # The wire palette owns the digits. The docked Sandbox has a second
        # row of numbered buttons, so it only needs the lamp on the first row.
        if (g is None or g is app.campaign.bay or g is not self.active
                or g.mode != "play" or g.past is not self.contact_history):
            if self.strip.open:
                self.strip.close(c)
            self.strip.picked = self.strip.last_click = None
        c.wire_keys = self.drawer == "colors" or self.strip.open
        c.board_drawer_open = bool(self.drawer or self.last_drawer or self.dock_sheet)
        c.inline_input_keys = not c.wire_keys and not (self.panels and g is app.campaign.sandbox)
        if self.active is not None and self.active is app.campaign and (visit := app.campaign.hint_visit):
            if self.part_lens.backdrop:
                visit.board.blit(*self.part_lens.backdrop)
            # The visit freezes the last displayed frame. Uncover the sockets below Tasks.
            if not self.panels or visit.target is not None or visit.board_help:
                visit.wide = True
                if self.behind_tasks:
                    visit.board.blit(*self.behind_tasks)
            dest = next((region.window for region in reversed(self.regions) if region.native == BOARD), BOARD)
            if visit.spot is not None:
                self.focus_visit(self.active, visit, dest)
            elif visit.board_help:
                self.restore_board_visit(self.active, visit, dest)
            if visit.clean_board is not None and dest != BOARD:
                visit.board.blit(self.scaled_board(visit.clean_board, dest.size), dest)
                visit.clean_board = None
        self.behind_tasks = None
        previous = self.active
        if g is not previous or g is None:
            self.wire_pointer = (-1, -1)
        if g is None and previous is not None and (self.contacts.target or self.landing_cursor):
            # Help and reference panels must not inherit the board's cursor.
            # Keep its address only for a return to this exact circuit.
            self.parked = (previous, previous.wires, previous.start, previous.moving,
                           self.contacts.target, self.contacts.column, self.landing_cursor)
            self.contacts.clear(c)
            self.landing_cursor = None
        if self.parked:
            owner, wires, start, moving, target, column, landing = self.parked
            if app.view != "island" or app.campaign.mode == "map" or g is not None:
                self.parked = None
                if (g is owner and g.wires is wires and g.past is self.contact_history
                        and g.start == start and g.moving == moving and g.mode == "play"):
                    previous = owner
                    self.contacts.target, self.contacts.column = target, column
                    self.landing_cursor = landing
        if self.contacts.target:
            if (not g or g is not previous or g is app.campaign.bay or self.contact_history is not g.past or g.mode != "play"
                    or g.moving is not None or g.selected or g.wire_marker
                    or self.contacts.target[1] != g.page or g.drag or g.view.pan_button):
                self.contacts.clear(c)
            elif not self.drawer:
                if g is app.campaign and g.find_pending:
                    # Neither a parked probe nor a switch body is a fresh contact.
                    # Restoring Aim would pull the camera away and steal Enter.
                    if g.tips or g.switch_located:
                        self.contacts.clear(c)
                        g.pointer = g.view.cursor = (-1, -1)
                    else:
                        self.contacts.aim(app, g, g.find_pending)
                else:
                    self.contacts.restore(g)
        c.keyboard_placement = bool(self.landing_cursor and g is not None and g is not app.campaign.bay and g.moving is not None)
        if c.keyboard_placement and not self.drawer:
            g.view.cursor = self.landing_cursor
            g.pointer = g.view.pointer()
        c.pointer_override = self.locate(self.cursor) if g else None
        c.contact_buttons = {}
        c.contact_pointer = c.pointer_override or (-1, -1)
        c.wire_drop = None
        if g is not None and g is not app.campaign.bay and (self.landing_cursor or self.card_keys or self.contacts.target):
            c.pointer_override = g.view.cursor
        target = int(not self.panels)
        if g is not None and g is previous and self.contacts.target and self.extent == target:
            c.wire_drop = self.pointer_wire_drop(g)
        if g is not None and g is app.campaign and g.mode == "flow":
            # Keep the side panel on the sliding edge until the board fills the screen.
            if g.flow_paused:
                self.extent = self.from_extent + (target - self.from_extent) * self.progress(c, self.change_at)
            else:
                self.extent = self.from_extent = target
            c.replay_layout = "guide" if self.panels or self.extent < 1 else "wide"
            return
        if g is None or self.active is not g or self.extent == target:
            return
        bench = g is app.campaign.bay
        if not bench and g.mode != "play":
            return
        if not bench and (g.drag is not None or g.view.pan_button) and not c.reduced_motion:
            # Keep the original contact under the finger until the gesture ends.
            self.from_extent = self.extent
            self.change_at = c.animation_time
            return
        self.extent = self.from_extent + (target - self.from_extent) * self.progress(c, self.change_at)
        frame = self.board_frame()
        if self.drawer or self.landing_cursor or self.contacts.target or not bench and g.gate_focus.pinned:
            return
        if frame.collidepoint(self.cursor):
            native = convert(self.cursor, frame, BOARD)
        elif BOARD.collidepoint(c.pointer_override):
            native = (-1, -1)
        else:
            return
        c.pointer_override = native
        if bench:
            g.game.pointer = native
        else:
            g.view.cursor = native
            g.pointer = g.view.pointer()

    def pointer_wire_drop(self, g):
        """Show a separate click target while the keyboard still owns Enter."""
        cursor = self.wire_pointer
        if (not g.start or g.alert or g.tips is not None or g.view.space or g.view.pan_button
                or self.drawer or self.over_drawer(cursor)
                or (self.diagram and self.diagram.collidepoint(cursor))
                or any(rect.collidepoint(cursor) for rect in self.controls.values())
                or not self.board_frame().collidepoint(cursor)):
            return
        pos = g.view.pointer(self.locate(cursor))
        h, _ = board.target_at(g, pos)
        if h is None or h == self.contacts.target or h == g.start or (g.moving_wire and h in g.moving_wire):
            return
        if normalized_wire(g.start, h) in g.wires:
            return
        pad = board.RAIL_PADS.get(h[3])
        if pad and pad.collidepoint(pos):
            return h, pad
        rect = pg.Rect(0, 0, 18, 18)
        rect.center = board.point(h)
        return h, rect

    def focus_visit(self, g, visit, dest):
        """Leave a single guide and ring at the socket from the last shown board frame."""
        visit.wide = dest.bottom > BOARD.bottom
        if dest == BOARD:
            return  # Campaign draws the native board without needing a projection.

        self.restore_projected_guide(visit, dest, g.guide_backdrop)
        if visit.wide:
            # Borrow the hidden toolbar's space for dialogue. Move only the frozen
            # board and project every highlight into its new position at 1:1 scale.
            visit.board_source = dest
            dest = dest.move(0, 6 - dest.top)
        pos = convert(g.view.screen(board.point(visit.spot)), BOARD, dest)
        clearance = board.guide_clearance(g)
        occupied = [board_rect(area, dest) for area in clearance.occupied if area.colliderect(BOARD)]
        traces = tuple(board_rect(area, dest) for area in clearance.traces if area.colliderect(BOARD))
        clearance = GuideClearance(dest, occupied, round(clearance.radius * dest.w / BOARD.w), traces)
        visit.focus = pos, clearance

    def restore_board_visit(self, g, visit, dest):
        """Keep the circuit at full scale while a guide replaces the task controls."""
        if self.behind_tasks and not self.panels:
            visit.board.fill(DEEP, (128, 29, TASKS.left - 132, 36))
        visit.wide = dest.bottom > BOARD.bottom
        if visit.wide or visit.board_source is not None:
            visit.board_source = dest
        if dest != BOARD and visit.paid:
            self.restore_projected_guide(visit, dest, g.guide_backdrop[1:])
            visit.guide_restored = True

    def restore_projected_guide(self, visit, dest, backdrop):
        """Restore the saved native pixels through the projection that made the snapshot."""
        if self.guide_frame is not None and backdrop:
            clean = self.guide_frame.subsurface(BOARD).copy()
            for rect, pixels in reversed(backdrop):
                clean.blit(pixels, rect.move(-BOARD.x, -BOARD.y))
            clean = self.scaled_board(clean, dest.size)
            for rect, _ in backdrop:
                area = board_rect(rect, dest).inflate(4, 4).clip(dest)
                visit.board.blit(clean, area, area.move(-dest.x, -dest.y))

    def board_frame(self):
        return pg.Rect(*(round(a + (b - a) * self.extent) for a, b in zip(BOARD, LARGE, strict=True)))

    @staticmethod
    def practice_open(owner):
        return owner is not None and owner.mode in (
            "lesson", "lab", "controls", "sheet", "clock_lab", "gate_lab", "nano_lab", "led_lab", "tick_replay", "memory_rows",
            "fpga", "brief", "schematic", "paths", "selector", "selector_diagnosis", "part_picker", "dock_inspection",
            "dock_transfer", "ferry_goal", "parcel_sorter", "rescue_clock", "scale_bench",
        )

    def can_pause(self, app):
        """Pause a visible circuit or its practice view on the exact rendered frame."""
        g = editor(app)
        if g is not None:
            return self.active is g and (g is app.campaign.bay or g.mode == "play")
        if app.view != "island" or app.quit_open or app.settings_open:
            return False
        game = app.campaign
        if game.entry or game.travel or game.star_book or game.hint_visit:
            return False
        if game.mode == "bay" and game.bay.screen == "sensor_check":
            return game.drawn_mode == "bay" and game.bay.sensor.drawn == game.bay.sensor.phase
        if game.mode == "bay" and game.bay.screen == "filter_tune":
            return game.drawn_mode == "bay" and game.bay.tuning.drawn == game.bay.tuning.phase
        if game.mode == "bay" and game.bay.screen == "power_audit":
            return game.drawn_mode == "bay" and game.bay.audit.drawn == game.bay.audit.phase
        owner = game.sandbox if game.mode == "sandbox" else game
        return self.practice_open(owner) and owner.drawn_mode == owner.mode

    def aimed_socket(self, app):
        """Resolve a keyboard contact on the current circuit or meter bench."""
        g = editor(app)
        if g is None or g is not self.active or self.drawer:
            return
        if g is app.campaign.bay:
            if g.aim.target and g.session.next_tip:
                return self.project(board.point(g.aim.target))
            return
        h = self.contacts.target
        if g.mode == "play" and h and h[1] == g.page:
            return self.project(g.view.screen(board.point(h)))

    def board_projection(self, app):
        """Capture which editable Campaign or Logic board the current frame can show."""
        g = editor(app)
        if g is not None and g is not app.campaign.bay and g.mode == "play":
            return g, g.page, g.view.crop.copy(), self.dock_sheet or self.board_frame()

    def toggle(self, name, c):
        """Keep every change interruptible. There is no wait before the next command."""
        self.pressed_handle = name, c.animation_time
        self.menu_keys.focus = None
        self.menu_keys.pressed = None
        self.detail = None
        self.card_keys = False
        self.tidy_control = None
        self.reshape_control = None
        self.tidy_enabled = False
        self.wire_zoom = ()
        if name == "colors":
            self.picker.focus = None
        if name == "help" and self.drawer != name:
            self.lab_help.select(c, 0)
        if name == "guide":
            if self.active is not None and not isinstance(self.active, MeterBay):
                g = self.active
                # A player can cross blank holes on the way to the Guide key.
                # F2 away from a chip must still reveal the ordinary readings.
                if (not self.panels and not self.drawer
                        and (g.inspected_gate is not None or GUIDE.collidepoint(self.cursor))):
                    g.gate_focus.pin_open(g)
                else:
                    g.gate_focus.clear()
            self.from_extent = self.extent
            self.panels = not self.panels
            self.change_at = c.animation_time
            self.drawer = self.last_drawer = None
        else:
            if name == "parts" and self.active is not None and not isinstance(self.active, MeterBay):
                self.active.gate_focus.clear()
                self.active.inspecting = None
            if name == self.drawer:
                self.close_at = c.animation_time
            else:
                self.last_drawer = None
            self.drawer = None if self.drawer == name else name
            self.drawer_at = c.animation_time
        self.raised.clear()

    def task_visible(self, item):
        """Require the painted action, including when a compact sheet groups several buttons."""
        return self.cover is not None and any(
            region.native.contains(item) and self.cover.contains(region.window) for region in self.raised
        )

    def tidy_available(self, g):
        """Allow the command only from the last painted, enabled Tools row."""
        return (self.drawer == "tools" and self.tidy_enabled and self.tidy_control is not None
                and self.cover is not None and self.cover.contains(self.tidy_control) and g.can_tidy)

    def reshape_available(self, g):
        return (self.drawer == "tools" and self.reshape_control is not None and self.cover is not None
                and self.cover.contains(self.reshape_control) and g.selected and g.can_reshape)

    def use_reshape(self, c, g):
        if self.reshape_available(g):
            self.toggle("tools", c)
            self.contacts.clear(c)
            g.reshape_selected()

    def use_tidy(self, app, g):
        """Dismiss the drawer before running its reversible board action."""
        if not self.tidy_available(g):
            return
        self.toggle("tools", app.canvas)
        if g.tidy_wires():
            if g is app.campaign:
                g.drafts.save(g)
            else:
                g.autosave()

    def zoom_end(self, g):
        """Use the visible end the player found, including a checked wire marker."""
        wire = g.wire_marker or g.selected
        if (not wire or g.dock or g.tips is not None or g.start or g.moving is not None
                or g.drag or g.view.space or g.view.pan_button):
            return
        local = [end for end in wire if end[1] == g.page]
        found = g.marked_end if g.wire_marker else g.located_end
        if local:
            return found if found in local else local[0]

    def zoom_buttons(self, g):
        """Only the part of the Tools drawer that has painted may answer inputs."""
        if self.drawer == "tools" and self.cover and self.zoom_end(g):
            return [rect for rect, _ in self.wire_zoom if self.cover.contains(rect)]
        return []

    def use_wire_zoom(self, c, g, rect):
        if rect not in self.zoom_buttons(g):
            return
        steps = next(steps for button, steps in self.wire_zoom if button == rect)
        anchor = board.point(self.zoom_end(g))
        self.toggle("tools", c)
        if steps:
            g.view.reveal(anchor)
            g.view.change(steps, g.view.screen(anchor))
            g.view.reveal(anchor)
        else:
            g.view.reset()
        g.pointer = g.view.cursor = self.cursor = (-1, -1)

    def project(self, point):
        """Locate a native control for the visible pointer in a recorded playthrough."""
        if not self.active:
            return point
        for region in reversed(self.raised or self.regions):
            if region.native.collidepoint(point):
                return convert(point, region.native, region.window)
        if self.panels and not self.drawer:
            if self.dock_step and self.dock_step.native.collidepoint(point):
                return self.dock_step.window.center
            return point

    def over_drawer(self, point):
        """Use the part of the drawer exposed in the last rendering."""
        return self.cover is not None and self.cover.collidepoint(point)

    def locate(self, point):
        """An open drawer maps only the controls the pointer can see."""
        if self.drawer and not self.over_drawer(point):
            return (-1, -1)
        for region in reversed(self.raised if self.drawer else self.regions):
            if region.window.collidepoint(point):
                return convert(point, region.window, region.native)
        if self.dock_step and not self.drawer and self.dock_step.window.collidepoint(point):
            return self.dock_step.native.center
        return point if self.panels and not self.regions and not self.drawer else (-1, -1)

    def part_key(self, app, g, event):
        """Navigate the tray or position a part without letting Enter run a test."""
        k, mod = event.key, getattr(event, "mod", 0)
        if g.drag is not None or g.view.pan_button:
            return k == pg.K_F3 or k in parts.ACCEPT
        if self.drawer == "parts":
            if k in (pg.K_LSHIFT, pg.K_RSHIFT, pg.K_LCTRL, pg.K_RCTRL,
                     pg.K_LALT, pg.K_RALT, pg.K_LGUI, pg.K_RGUI):
                return True
            if mod & MODIFIERS and (k in parts.ACCEPT or k in (*parts.STEPS, pg.K_f, pg.K_F3)):
                return True
        if g.mode != "play" or mod & (pg.KMOD_ALT | pg.KMOD_GUI | pg.KMOD_CTRL):
            return False
        if k != pg.K_TAB and mod & pg.KMOD_SHIFT:
            return False
        if g.view.space:
            return k == pg.K_F3
        repeat = getattr(event, "repeat", False)
        sandbox = g is not app.campaign
        if self.drawer == "parts" and k in (pg.K_ESCAPE, pg.K_F2, pg.K_F3) and not repeat:
            self.toggle("parts", app.canvas)
            g.view.cursor = self.landing_cursor or (-1, -1)
            g.pointer = g.view.pointer()
            return k != pg.K_F2
        if k == pg.K_F3:
            if repeat or "parts" not in self.controls:
                return True
            self.toggle("parts", app.canvas)
        if self.drawer == "parts":
            if k == pg.K_f:
                choice = g.part_choice(g.pointer)
                if repeat or choice is None:
                    return True
                if choice.target is None:
                    app.canvas.press(choice.rect.center)
                    return True
                self.toggle("parts", app.canvas)
                self.contacts.clear(app.canvas)
                app.campaign.event(event)
                self.contacts.aim_part(app, g, choice)
                return True
            if (not sandbox and g.level.open_gates and k in (pg.K_PAGEUP, pg.K_PAGEDOWN)
                    and len(board.inventory_groups(g)) > board.INVENTORY_PAGE):
                app.canvas.press((1091 if k == pg.K_PAGEUP else 1230, 373))
                g.turn_inventory(-1 if k == pg.K_PAGEUP else 1)
                g.drafts.save(g)
                k = pg.K_F3
            if k not in parts.STEPS and k not in parts.ACCEPT and k not in (pg.K_TAB, pg.K_F3):
                return False
            box = parts.select_card(g, sandbox, k, mod & pg.KMOD_SHIFT)
            if not box:
                return True
            self.cursor = (-1, -1)
            self.card_keys = True
            # Select the part itself, outside any separate D and Q readout buttons.
            if k not in parts.ACCEPT or not box.collidepoint(g.pointer):
                g.pointer = g.view.cursor = (box.x + 26, box.centery)
            if k in parts.ACCEPT and not repeat:
                choice = g.part_choice(g.pointer)
                if choice and choice.paused:
                    app.canvas.press(g.pointer)
                    return True
                self.toggle("parts", app.canvas)
                self.contacts.clear(app.canvas)
                parts.select_at(app, g.view.cursor)
                if g.moving is not None:
                    self.landing_cursor = parts.aim(g)
                elif choice and choice.action == "Find":
                    self.contacts.aim_part(app, g, choice)
            return True
        if self.drawer or g.moving is None:
            return False
        if self.landing_cursor:
            # Closing a drawer and pressing Enter can precede the next frame.
            g.view.cursor = self.landing_cursor
            g.pointer = g.view.pointer()
        if k in parts.STEPS:
            self.cursor = (-1, -1)
            self.landing_cursor = parts.aim(g, k)
            return True
        if k in parts.ACCEPT:
            if repeat:
                return True
            if not self.landing_cursor or g.drop_at(g.pointer) is None:
                self.cursor = (-1, -1)
                self.landing_cursor = parts.aim(g)
            else:
                moving = g.moving
                parts.select_at(app, g.view.cursor)
                if g.moving is not None and g.moving != moving:
                    self.landing_cursor = parts.aim(g)
            return True
        return False

    def event(self, app, event):
        """Map window input once, before the editor applies zoom, pan or rotation."""
        c = app.canvas
        if event.type in (pg.WINDOWLEAVE, pg.WINDOWFOCUSLOST):
            self.parked = None
            self.wire_pointer = (-1, -1)
            self.part_lens.suspend()
        elif event.type in MOUSE:
            # Aim hides ordinary pointer hover. Keep the physical click location.
            self.wire_pointer = event.pos
        if event.type in (pg.MOUSEBUTTONDOWN, pg.MOUSEWHEEL, pg.KEYDOWN):
            self.part_lens.target = None
        if event.type == pg.MOUSEBUTTONUP and self.swallow_up and event.button == self.swallow_up:
            self.swallow_up = False
            return
        g = editor(app)
        if g is None or self.active is not g:
            self.switch_origin = None
            return event
        if g is app.campaign and g.waiting_for_find(event):
            return  # A queued Enter still belongs to Tasks, not the keyboard cursor.
        if self.switch_origin is not None:
            # The task vanishes above exposed sockets. Keep even a slow repeat
            # on the old row inert until the pointer moves or navigation resumes.
            if (g is not app.campaign or not g.switch_located or self.drawer
                    or event.type in (pg.KEYDOWN, pg.MOUSEWHEEL, pg.WINDOWLEAVE, pg.WINDOWFOCUSLOST)):
                self.switch_origin = None
            elif event.type in MOUSE:
                # Allow one physical pixel of drift on a 640-wide window.
                if pg.Vector2(event.pos).distance_squared_to(self.switch_origin) <= 9:
                    if event.type == pg.MOUSEBUTTONDOWN:
                        self.swallow_up = event.button
                    return
                self.switch_origin = None
        if event.type in (pg.WINDOWFOCUSLOST, pg.WINDOWLEAVE):
            self.cursor = (-1, -1)
            if self.strip.open:
                self.strip.close(c)
            self.contacts.clear(c)
            self.card_keys = False
            self.landing_cursor = None
            self.drawer = None
            self.tray_press = None
            self.swallow_up = False
            if g is app.campaign.bay:
                g.game.pointer = (-1, -1)
            return event
        if self.save_status.event(event):
            if event.type == pg.MOUSEBUTTONDOWN:
                self.swallow_up = event.button
            return
        if g is app.campaign.bay:
            return self.bench_event(g, event)
        if g.bend_tool:
            if event.type in MOUSE:
                self.cursor = event.pos
                return pg.event.Event(event.type, {**event.dict, "pos": self.locate(event.pos)})
            return event
        if g is app.campaign and (g.mode == "flow" or g.drawn_mode == "flow"):
            # The next draw owns the newly projected chips and transport controls.
            key = event.type == pg.KEYDOWN and event.key == pg.K_F2
            click = event.type == pg.MOUSEBUTTONDOWN and event.button == 1
            if key or (click and "guide" in self.controls and self.controls["guide"].collidepoint(event.pos)):
                if (g.mode == "flow" and g.flow_paused and g.drawn_pause and "guide" in self.controls
                        and not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS):
                    self.toggle("guide", c)
                    g.drawn_pause = None
                    g.pointer = g.view.cursor = (-1, -1)
                if click:
                    self.swallow_up = event.button
                return
            if click and (g.mode != g.drawn_mode or g.drawn_pause is None):
                return
        if self.dock_sheet and self.drawer != "tasks":
            # The board is still displaced. Don't drop an aimed end or accept a second
            # dismissal before the first frame showing the restored editor.
            if event.type == pg.MOUSEBUTTONDOWN:
                self.swallow_up = event.button
                return
            if event.type in (pg.MOUSEWHEEL, pg.MOUSEMOTION):
                return
            if event.type == pg.KEYDOWN and event.key not in (pg.K_F2, pg.K_F4):
                return
        if (self.strip.open and event.type == pg.KEYDOWN and event.key == pg.K_l
                and getattr(event, "mod", 0) & pg.KMOD_CTRL):
            return  # Preserve input ownership in the docked color picker.
        if self.strip.event(self, app, g, event):
            return
        if event.type == pg.MOUSEWHEEL and not self.drawer:
            if self.contacts.target and self.board_frame().collidepoint(self.cursor):
                g.view.cursor = self.locate(self.cursor)
            self.contacts.clear(c)
            if BOARD.collidepoint(g.view.cursor):
                self.landing_cursor = None
        if (event.type in MOUSE and not self.drawer and self.board_frame().collidepoint(event.pos)
                and not (self.cover and self.cover.collidepoint(event.pos))):
            # The path from a socket to the on-screen keys crosses the board.
            # Keep Aim until a click or a view gesture takes control.
            if event.type == pg.MOUSEMOTION and self.contacts.target and not any(getattr(event, "buttons", ())):
                self.cursor = event.pos
                return
            self.contacts.clear(c)
            # The board pointer can take over placement. Tool buttons keep the aim.
            self.landing_cursor = None
        if event.type == pg.KEYDOWN:
            if self.drawer == "tools" and event.key == pg.K_q and self.reshape_control:
                if not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS:
                    self.use_reshape(c, g)
                return
            if (event.key == pg.K_DELETE and g.dock and g.wire_marker
                    and (self.drawer or self.last_drawer
                         or self.project(wire_controls.REMOVE_MARKED.center) is None)):
                return  # Delete belongs to the visible repair, even while a drawer closes.
            if g is app.campaign and event.key == pg.K_h:
                control = g.free_help_control()
                if not control:
                    return
                if self.drawer and (self.drawer != "tasks" or not self.task_visible(control)):
                    return
                if not self.drawer and (self.last_drawer or not self.panels and self.project(control.center) is None):
                    return
                if self.drawer == "tasks" and control == g.trace_tick_button:
                    if not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS:
                        self.toggle("tasks", c)
                        self.contacts.clear(c)
                        g.event(event)
                    return
            if self.menu_keys.key(self, app, g, event):
                return
            if self.part_key(app, g, event):
                return
            if (g is app.campaign and event.key in (pg.K_i, pg.K_s)
                    and (repair := g.checked_board_shortcut(event.key))):
                rect, _ = repair
                if (not (self.drawer or self.last_drawer or self.strip.open)
                        and self.project(rect.center) is not None):
                    before = g.selected, g.moving_wire, g.live
                    g.event(event)
                    if (g.selected, g.moving_wire, g.live) != before:
                        self.contacts.clear(c)
                return
            if event.key == pg.K_j and not self.drawer and g is app.campaign and g.dock:
                if not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS:
                    self.find_dock_pin(app, g)
                return
            if self.drawer and g.moving_wire and event.key in (pg.K_x, pg.K_j):
                if getattr(event, "repeat", False) or getattr(event, "mod", 0) & MODIFIERS:
                    return
                self.toggle(self.drawer, c)
            if self.diagram and event.key in parts.ACCEPT:
                # W and Enter can arrive together before the covered socket reappears.
                socket = self.aimed_socket(app)
                if socket and self.diagram.collidepoint(socket):
                    return
            if not self.drawer and self.contacts.key(app, g, event):
                self.cursor = (-1, -1)
                self.last_drawer = None
                return
            if (event.key == pg.K_f and not self.drawer and "forecast" in self.controls
                    and FORECAST.collidepoint(self.cursor)):
                if not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS:
                    self.find_forecast(app, g)
                return
            if event.key == pg.K_c and not getattr(event, "mod", 0) & MODIFIERS:
                if (not getattr(event, "repeat", False) and "colors" in self.controls and g.mode == "play"
                        and g.drag is None and not g.view.pan_button and not g.view.space):
                    self.toggle("colors", c)
                    g.pointer = g.view.cursor = (-1, -1)
                    g.inspecting = None
                return
            if self.drawer == "colors":
                def choose(color):
                    self.toggle("colors", c)
                    g.pick_color(color)
                    if g is app.campaign:
                        g.drafts.save(g)
                    else:
                        g.autosave()

                if self.picker.key(event, g.wires.get(g.selected, g.ink), choose):
                    if self.drawer:
                        self.cursor = (-1, -1)
                    return
            if event.key == pg.K_F2:
                if (g.mode == "play" and not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS
                        and g.drag is None and not g.view.pan_button):
                    self.toggle("guide", c)
                    if not self.landing_cursor and not self.contacts.target:
                        g.pointer = g.view.cursor = (-1, -1)
                        g.inspecting = None
                return
            if self.drawer:
                self.toggle(self.drawer, c)
                if event.key == pg.K_ESCAPE:
                    return
            return event
        if event.type == pg.MOUSEWHEEL and self.drawer:
            return
        if event.type not in MOUSE:
            return event
        if event.type == pg.MOUSEMOTION:
            self.part_lens.suspended = False
        hidden_hover = self.drawer and event.type == pg.MOUSEMOTION and not self.over_drawer(event.pos)
        if hidden_hover and self.dock_sheet and self.dock_sheet.collidepoint(event.pos):
            self.cursor = event.pos  # Inspect a pin without handing the pointer to the editor.
            return
        if hidden_hover and (self.card_keys or self.menu_keys.focus is not None or (
                self.drawer == "colors" and self.cursor == (-1, -1) and self.picker.focus is not None)):
            return  # Preserve a deliberate keyboard choice beyond the visible edge.
        self.cursor = event.pos
        self.card_keys = False
        self.menu_keys.focus = None
        if self.drawer == "colors" and event.type == pg.MOUSEMOTION:
            self.picker.point((-1, -1) if hidden_hover else event.pos)
        if self.tray_press:
            # A card folds away on pickup. A click still releases on that card,
            # while a drag lands on the full-width board it just revealed.
            down, card = self.tray_press
            near = pg.Vector2(event.pos).distance_squared_to(down) <= g.drag_threshold_sq
            if event.type != pg.MOUSEMOTION or not near or g.drag is None:
                self.tray_press = None
            if g.drag is not None and event.type != pg.MOUSEBUTTONDOWN:
                if near:
                    return pg.event.Event(event.type, {**event.dict, "pos": card})
                self.last_drawer = self.cover = None
        if g.view.pan_button and event.type == pg.MOUSEMOTION:
            frame = self.board_frame()
            x, y = event.pos
            edge = max(frame.left, min(x, frame.right - 1)), max(frame.top, min(y, frame.bottom - 1))
            return pg.event.Event(event.type, {**event.dict, "pos": convert(edge, frame, BOARD)})
        if event.type == pg.MOUSEBUTTONDOWN:
            self.swallow_up = False
            if g.drag is None and not g.view.pan_button:
                if (not self.panels and self.drawer and self.contacts.target
                        and event.button == 1 and RESUME_AIM.collidepoint(event.pos)):
                    self.toggle(self.drawer, c)
                    self.swallow_up = event.button
                    return
                if (event.button == 1 and self.drawer == "tools" and self.cover
                        and self.cover.collidepoint(event.pos) and self.options.collidepoint(event.pos)):
                    app.toggle_settings()
                    return
                if event.button == 1 and self.drawer == "tools":
                    if self.reshape_available(g) and self.reshape_control.collidepoint(event.pos):
                        self.use_reshape(c, g)
                        self.swallow_up = event.button
                        return
                    for rect in self.zoom_buttons(g):
                        if rect.collidepoint(event.pos):
                            self.swallow_up = event.button
                            self.use_wire_zoom(c, g, rect)
                            return
                if (event.button == 1 and self.drawer == "tools" and self.cover
                        and self.cover.collidepoint(event.pos) and self.tidy_control
                        and self.tidy_control.collidepoint(event.pos)):
                    self.swallow_up = event.button
                    self.use_tidy(app, g)
                    return
                for name, rect in self.controls.items():
                    if rect.collidepoint(event.pos) and event.button == 1:
                        if name == "forecast":
                            self.swallow_up = event.button
                            self.find_forecast(app, g)
                            return
                        if name == "dock_pin":
                            self.find_dock_pin(app, g)
                            self.swallow_up = event.button
                            return
                        self.toggle("tasks" if name == "hints" else name, c)
                        self.swallow_up = event.button
                        g.pointer = g.view.cursor = (-1, -1)
                        g.inspecting = None
                        return
                if self.diagram and self.diagram.collidepoint(event.pos):
                    self.swallow_up = event.button
                    g.inspecting = None
                    return
                if not self.drawer and self.cover and self.cover.collidepoint(event.pos):
                    self.swallow_up = event.button
                    # Skip the closing animation on the next draw. Until then the last frame still covers the board.
                    self.last_drawer = None
                    return
            if (self.drawer == "tasks" and not self.panels and event.button == 1
                    and (QUICK.collidepoint(event.pos) or PRIMARY.collidepoint(event.pos))):
                # The checklist points to the visible input, Tick and Check buttons.
                # Let the first click use them. A board click still just dismisses.
                self.toggle("tasks", c)
        target = self.locate(event.pos)
        if (event.type == pg.MOUSEBUTTONDOWN and EXPLAIN.collidepoint(target)
                and self.drawer != "tasks" and self.last_drawer):
            self.swallow_up = event.button
            return
        if (self.panels and self.contacts.target and not self.drawer and not g.view.space
                and event.type == pg.MOUSEBUTTONDOWN and event.button == 1 and FLIGHT.collidepoint(target)
                and g.can_frame and self.forecast_target):
            self.find_forecast(app, g)
            self.swallow_up = event.button
            return
        if (not self.drawer and event.type == pg.MOUSEBUTTONDOWN and event.button == 1
                and not g.view.space and not g.view.pan_button and self.contacts.tap(app, g, target)):
            self.swallow_up = event.button
            return
        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1 and not self.drawer:
            if FIND_POWER.collidepoint(target) and any(r == FIND_POWER for r, _ in c.targets):
                # Esc, Undo or a different button can change the clue between
                # frames. A click belongs only to the pin the player saw.
                if not g.start and g.power_aim == g.drawn_power:
                    self.contacts.key(app, g, pg.event.Event(pg.KEYDOWN, key=pg.K_j, mod=0))
                self.swallow_up = event.button
                return
            if (FIND_SUPPLY.collidepoint(target) and g.start and g.power_aim
                    and any(r == FIND_SUPPLY for r, _ in c.targets)):
                self.contacts.key(app, g, pg.event.Event(pg.KEYDOWN, key=pg.K_j, mod=0))
                self.swallow_up = event.button
                return
        if (event.type == pg.MOUSEBUTTONDOWN and event.button == 1 and not self.drawer
                and g.moving_wire and not g.view.space and not g.view.pan_button):
            if wire_controls.OTHER_END.collidepoint(target):
                self.contacts.clear(c)
            elif (wire_controls.FIND_MOVE.collidepoint(target)
                  and any(r == wire_controls.FIND_MOVE for r, _ in c.targets)):
                # Give Find and J the same cursor, even if a different hole was
                # aimed before the click. Enter must never run a check here.
                self.contacts.key(app, g, pg.event.Event(pg.KEYDOWN, key=pg.K_j, mod=0))
                self.swallow_up = event.button
                return
        if event.type == pg.MOUSEBUTTONDOWN and self.drawer:
            if target == (-1, -1) or not self.cover or not self.cover.collidepoint(event.pos):
                self.toggle(self.drawer, c)
                self.swallow_up = event.button
                return
            if self.drawer == "tasks" and g is app.campaign:
                if self.dock_sheet and not any(
                        r.native.collidepoint(target) and self.cover.contains(r.window) for r in self.raised):
                    self.swallow_up = event.button
                    return
                if EXPLAIN.collidepoint(target) and not self.task_visible(EXPLAIN):
                    self.swallow_up = event.button
                    return
                if g.hints and any(box.collidepoint(target) for box in REVIEW):
                    # Review several saved pages in one visit to the checklist.
                    return pg.event.Event(event.type, {**event.dict, "pos": target})
                if (any(r.collidepoint(target) for r in (TABLE_BUTTON, HELP_BUTTON))
                        and self.progress(c, self.drawer_at) < 1):
                    # Wait for the bottom row before changing screens or spending a star.
                    self.swallow_up = event.button
                    return
                if event.button == 1 and g.number == 3 and any(
                        rect.collidepoint(target) and action == g.find_task_switch for rect, action in c.targets):
                    # Do not turn the departed task row into a hover or a second click on a socket.
                    self.switch_origin = event.pos
                    self.swallow_up = 1
                    self.cursor = (-1, -1)
            if self.drawer == "parts" and event.button in (1, 3):
                choice = g.part_choice(target)
                if choice and ((event.button == 1 and choice.paused) or (
                        event.button == 3 and g is app.campaign and (g.start or g.tips is not None))):
                    g.pointer = g.view.cursor = target
                    c.press(target)
                    self.swallow_up = event.button
                    return
            if self.drawer == "parts" and event.button == 1:
                if g is app.campaign and g.level.open_gates and target[0] >= 1076 and target[1] >= 357:
                    # The arrows browse another page of the same tray.
                    return pg.event.Event(event.type, {**event.dict, "pos": target})
                self.tray_press = event.pos, target
                self.contacts.clear(c)
            self.toggle(self.drawer, c)
        if target == (-1, -1) and event.type == pg.MOUSEBUTTONDOWN:
            return
        if event.type == pg.MOUSEBUTTONDOWN:
            # A forwarded board or editor action can change the camera or part.
            self.landing_cursor = None
        return pg.event.Event(event.type, {**event.dict, "pos": target})

    def find_dock_pin(self, app, g):
        if self.contacts.find_dock_pin(app, g):
            self.pressed_handle = "dock_pin", g.c.animation_time
            self.last_drawer = None
            self.cursor = (-1, -1)

    def find_forecast(self, app, g):
        """Follow the displayed forecast without letting an old Aim pull the camera back."""
        target = self.forecast_target
        if (target and self.owner == (g, g.number)
                and not self.drawer and g.can_frame and flight_link(g, expanded=True)):
            self.pressed_handle = "forecast", g.c.animation_time
            g.gate_focus.clear()
            g.inspecting = None
            part, pin = target
            g.frame_part(part, pin)
            if self.contacts.target and not g.view.space:
                self.contacts.aim(app, g, g.pins[pin])

    def bench_event(self, bay, event):
        """Use the visible board for probes, including the gap behind the scope controls."""
        if event.type == pg.KEYDOWN:
            if self.drawer == "help":
                return self.lab_help.key(self, bay, event)
            if getattr(event, "repeat", False) or getattr(event, "mod", 0) & MODIFIERS:
                return event
            if event.key == pg.K_F4:
                self.toggle("help", bay.c)
                self.cursor = bay.game.pointer = (-1, -1)
                return
            if event.key == pg.K_z and bay.aim.target and not self.panels:
                self.lens.enabled = not self.lens.enabled
                self.pressed_handle = "lens", bay.c.animation_time
                return
            if event.key == pg.K_F2:
                self.toggle("guide", bay.c)
                bay.game.pointer = (-1, -1)
                return
            if bay.aim.target and event.key in ARROW_STEPS:
                return event
            # The waveform and scale must be visible to interpret scope shortcuts.
            if not self.panels and bay.reveal_instrument(event.key):
                self.toggle("guide", bay.c)
            return event
        if event.type not in MOUSE:
            return event
        if (self.drawer == "help" and self.lab_help.focus and event.type == pg.MOUSEMOTION
                and not self.over_drawer(event.pos)):
            return
        self.cursor = event.pos
        if self.drawer == "help" and self.lab_help.focus:
            self.lab_help.select(bay.c, 0)
        if self.lens.bounds and self.lens.bounds.collidepoint(event.pos):
            # The enlargement is a view of the selected hole, never a second board.
            if event.type == pg.MOUSEBUTTONDOWN:
                if event.button == 1:
                    self.lens.enabled = False
                self.swallow_up = event.button
            return
        if event.type == pg.MOUSEBUTTONDOWN:
            if event.button == 1:
                for name, rect in self.controls.items():
                    if rect.collidepoint(event.pos):
                        if name == "lens":
                            self.lens.enabled = not self.lens.enabled
                            self.pressed_handle = name, bay.c.animation_time
                            self.swallow_up = 1
                            return
                        self.toggle("help" if name == "help" else "guide", bay.c)
                        bay.game.pointer = (-1, -1)
                        self.swallow_up = 1
                        return
            if self.drawer:
                target = self.locate(event.pos)
                # A free guide responds once its clicked pixels appear. A hint
                # still requires a fully drawn menu so its price is visible.
                if (event.button != 1 or target == (-1, -1)
                        or (BENCH_HINT.collidepoint(target) and self.last_drawer is None)):
                    self.toggle(self.drawer, bay.c)
                    self.swallow_up = event.button
                    return
                self.toggle(self.drawer, bay.c)
                return pg.event.Event(event.type, {**event.dict, "pos": target})
            if self.cover and self.cover.collidepoint(event.pos):
                self.last_drawer = None
                self.swallow_up = event.button
                return
        target = self.locate(event.pos)
        if target == (-1, -1) and event.type == pg.MOUSEBUTTONDOWN:
            return
        return pg.event.Event(event.type, {**event.dict, "pos": target})

    def button(self, c, rect, label, *, name=None, source=None, accent=False, swatch=None, picture=None,
               muted=False, shortcut=None):
        """Register a drawer handle or a shortcut to a real editor button."""
        if name:
            self.controls[name] = rect
        if source:
            self.regions.append(Region(source, rect))
        active = name and (name == self.drawer or name == "hints" and self.drawer == "tasks")
        if name == "lens":
            active = self.lens.enabled
        age = -1
        if source and c.press_point and source.collidepoint(c.press_point):
            age = c.press_age
        elif self.pressed_handle and self.pressed_handle[0] == name:
            age = c.animation_time - self.pressed_handle[1]
        fold = 0
        if name in ("tasks", "tools", "colors", "parts", "hints", "help"):
            fold = -1 if bool(active) != (name in ("colors", "hints", "help")) else 1
        if name in ("hints", "help") or source == HELP_BUTTON:
            picture = "hint"
        elif name == "guide" and not picture:
            picture = "book"
        primary = (rect == PRIMARY or rect == BENCH_LOG) and picture is None
        if primary:
            picture = "log" if rect == BENCH_LOG or label.startswith("Log") else "bolt"
        board_buttons.draw(c, rect, label, MINT if accent else TILE, INK if accent else WHITE,
                           hot=rect.collidepoint(self.cursor), active=active, age=age,
                           picture=picture, fold=fold, progress=name == "tasks", muted=muted,
                           swatch=WIRE_COLORS.get(swatch, MINT) if swatch else None, primary=primary, shortcut=shortcut)

    def fragment(self, c, native, dest, *, raised=False):
        """Render and register the same region, including dynamic controls and text."""
        native = pg.Rect(native)
        window = pg.Rect(dest, native.size)
        c.screen.blit(self.frame, window, native)
        (self.raised if raised else self.regions).append(Region(native, window))

    @staticmethod
    def sandbox_prompt(g):
        """Keep the current reading visible and only suggest usable shortcuts."""
        if g.save_error:
            return g.save_error
        if g.alert and g.indication and g.tips is None:
            return g.indication[2]
        if g.tips is not None:
            reading = g.manual_reading or ("Place the black probe." if g.tips else "Place the red probe.")
            if g.moving_tip is not None:
                lead = "red" if g.moving_tip == 0 else "black"
                action = f"Choose a new {lead} contact. Esc cancels."
            elif (issue := g.probe_issue) and issue.downstream and g.input_keys_available:
                source, button = issue.enable
                reading = f"FLOAT at {issue.downstream}. {button} holds {source} off."
                action = f"Press {g.numbered_buttons.index(button) + 1} for {button}. Keep the probes here."
            else:
                action = "M returns to wiring." if g.meter_keys_available else "Probing voltage"
                if reading.endswith(" V") and sandbox_meter.rounded_tips(BoardWorkspace.lead_values(g, True), reading):
                    reading += " · Tips rounded"
            roles = g.circuit.inverter_controls()
            labels = " ".join(f"{pin} is input." if name == "IN" else f"{pin}=0 enables NOT."
                              for pin, name in roles.items())
            return f"{reading}    •    {action}    {labels}".rstrip()
        if g.moving is not None:
            return sandbox_guide.instruction(g, board.placement_preview(g, g.preview_part())).line
        if g.start:
            return ("Choose a pin with Tab or use the arrows. Enter connects. Esc cancels." if g.c.keyboard_contact
                    else "Click another pin or hole to finish the wire. Esc cancels.")
        if g.selected:
            return "Choose Recolor for a new wire color. Delete removes the wire."
        if not g.meter_keys_available:
            return "Pan to see more of the board. Fit shows the whole board."
        return g.indication[2] if g.indication else ""

    @staticmethod
    def memory_readout(c, g, reviewed):
        """Keep the reviewed sample separate from the live feedback and the real Q bits."""
        if g.number == radio_scanner.STOP and not reviewed:
            radio_scanner.draw_wide(c, g, (424, 4, 352, 25))
            return
        if g.number == sensor_sampler.STOP and not reviewed:
            sensor_sampler.draw_wide(c, g, (424, 4, 352, 25))
            return
        if g.number == 45 and not reviewed and packing_counter.draw(c, g, (424, 4, 352, 25)):
            return
        suffixes = "10" if "Q1" in g.bits else "0"
        stored = tuple(g.bits["Q" + j] for j in suffixes)
        label, source = "Stored", "Q"
        if reviewed:
            # The live row can already pass. Compare against the sampled row only.
            goal = dict(zip(g.level.outputs, reviewed.target, strict=True))
            other = tuple(int(goal["D" + j]) for j in suffixes)
            title = "Goal"
            if not g.missed_tick:
                label, source = "Tested", "D"
                stored = tuple(reviewed.levels["D" + j] for j in suffixes)
        else:
            levels = g.live.levels if g.live else {}
            other = tuple(levels.get("D" + j) for j in suffixes)
            title = "Paused" if None in other or g.clock_instruction else "Next"
            if g.number in (20, 45) and title == "Next":
                label = f"Now {g.memory_value(g.bits)}"
                title = f"Next {g.memory_value(levels, 'D')}"
        age = None if c.reduced_motion or g.tick_pulse_at is None else g.time - g.tick_pulse_at
        for x, name, pin, values in ((424, label, source, stored), (603, title, "D", other)):
            c.box((x, 4, 173, 25), SEA)
            tint = GOLD if name in ("Goal", "Paused") else FOAM
            if c.small_window:
                board_text.show(c, (x + 4, 5, 64 if len(values) == 2 else 91, 21), name, tint, 19)
            else:
                c.text(name, x + 7, 7, 15, tint)
            for j, value, actual, goal in zip(suffixes, values, stored, other, strict=True):
                left = x + (124 - 50 * int(j) if len(suffixes) == 2 else 97)
                warning = value is None or (reviewed and actual != goal)
                if c.small_window:
                    board_text.show(c, (left - 4, 5, 25, 21), pin + j, GOLD if warning else WHITE, 18)
                    rect = pg.Rect(left + 22, 5, 23, 21)
                else:
                    c.text(pin + j, left, 8, 14, GOLD if warning else WHITE)
                    rect = pg.Rect(left + 22, 7, 19, 19)
                c.box(rect, TRACE[value])
                center(c, "?" if value is None else value, rect.center, 19 if c.small_window else 16, INK)
                if pin == "Q" and age is not None and 0 <= age < CLOCK_CAPTURE:
                    # The underline seats both captures together, including a held zero.
                    width = 2 + round(20 * min(1, age / .26))
                    c.box((rect.centerx - width // 2, 27, width, 3), MINT)

    @staticmethod
    def lead_values(g, sandbox):
        """Match the two readings on the full instrument, including floating tips."""
        values = ["—", "—"]
        for i, h in enumerate(g.tips):
            if g.circuit.short:
                values[i] = "SHORT"
            elif sandbox:
                # The native meter already solved the same tip for this board/input.
                values[i] = g.tip_labels[h][1] if h in g.tip_labels else g.circuit.row_voltage(g.live, h)
            else:
                signal = g.hand_leads[i] if len(g.tips) == 2 else tip_to_ground(g.circuit, h)
                values[i] = "OPEN" if signal is None else f"{sample(signal, g.now):.2f} V"
        return values

    def probe_header(self, c, g, sandbox):
        """Keep both sides of a subtraction visible without covering the breadboard."""
        red, black = self.lead_values(g, sandbox)
        c.box((409, 1, 253, 26), SEA)
        c.box((520, 12, 12, 3), WHITE)
        for i, (x, w, label, tint) in enumerate(((411, 106, "Red " + red, "#ffb9ad"),
                                                 (535, 125, "Black " + black, FOAM))):
            board_text.show(c, (x, 2, w, 21), label, tint, 18, centered=True)
            if g.moving_tip == i:
                c.box((x, 24, w, 3), GOLD)
            elif i < len(g.tips):
                c.box((x, 24, w, 2), tint)
                since = g.motion.probe_at[i]
                if since is not None and not c.reduced_motion:
                    age = (g.time - since) / .28
                    if 0 <= age < 1:
                        # Follow the lead from its outer edge toward the subtraction sign.
                        dx = round((w - 18) * (1 - age if i else age))
                        c.box((x + dx, 23, 18, 4), WHITE)
        source = pg.Rect(679, 16, 118, 40) if sandbox else pg.Rect(448, 16, 42, 40)
        self.button(c, TRY_PROBES, "Try [F1]", source=source, picture="probe")

    def forecast_badge(self, c, g, target, scene, step):
        """Show the next lamp or launch interlock beside the task."""
        rect = FORECAST
        i, pin = target
        if g.can_frame:
            self.forecast_target = target
            self.controls["forecast"] = rect
            self.regions.append(Region(FLIGHT, rect))
        if scene == "orbit":
            state = g.next_memory["Q" + pin[-1]]
            symbol = pixel_part(g.level.modules[i], (state,))
            age = g.time - g.tick_pulse_at if g.tick_pulse_at is not None else g.time + 1
        else:
            symbol = flight_icon(scene, step)
            age = g.time - max(g.motion.input_presses.values(), default=-1)
        if self.pressed_handle and self.pressed_handle[0] == "forecast":
            age = min(age, c.animation_time - self.pressed_handle[1])
        if c.reduced_motion:
            age = None
        depth = board_buttons.face_depth(age)
        board_buttons.draw(c, rect, "", GOLD if scene == "storm" else TILE,
                           hot=g.can_frame and rect.collidepoint(self.cursor), age=age)
        y = rect.centery - 1 + depth
        c.screen.blit(symbol, symbol.get_rect(midleft=(rect.x + 6, y)))
        if scene == "orbit":
            center(c, f"Find {pin}", (rect.x + 103, y), 21, WHITE)
            return
        name = {"storm": "Storm", "idle": "A off", "launch": "Clear"}[scene]
        center(c, name, (rect.x + 78, y), 21, INK if scene == "storm" else WHITE)
        enable = g.live.levels["E"]
        bit = pg.Rect(rect.right - 38, y - 10, 31, 20)
        c.box(bit, TRACE[enable])
        center(c, f"E={enable}", bit.center, 16, INK)

    def header(self, c, g, sandbox):
        if g.bend_tool:
            start, end = g.bend_tool.wire
            c.text("Reshape wire", 26, 12, 19, SUN, True)
            board_text.show(c, (276, 13, 974, 36),
                            f"{contact_label(g.pins, start)} to {contact_label(g.pins, end)}",
                            FOAM, maximum=24 if c.small_window else 19)
            return
        self.fragment(c, (15, 11, 104, 52), (10, 6))
        detail_ink = WHITE
        open_button_supply = False
        local_probe = None
        remote_lamps = ()
        mounted_meter = not sandbox and not g.bits and g.tips is None and "M" in g.pins
        if sandbox:
            title = "Logic board" if g.empty else "Logic board   •   Unsaved" if g.save_error else "Logic board   •   Autosaved"
            task = "Try a circuit" if g.can_try_example else "Readings"
            detail = self.sandbox_prompt(g)
        else:
            title = g.board_title
            labels, done = task_list(g)
            task = f"Tasks   {done}/{len(labels)}"
            detail = labels[done] if done < len(labels) else f"All tasks complete. Choose {g.check_caption}."
            if g.needs_selector_diagnosis:
                task = f"Checks   {done}/{len(labels)}"
                if done == len(labels):
                    detail = "Both routes checked. Inspect the relay to finish."
            if g.dock:
                step = g.dock.next_step()
                task, done, total = g.dock.progress(step)
                detail = g.dock.board_instruction(step)
            elif g.tips is not None or "M" in g.pins and not mounted_meter:
                label, _, text = measurement(g)
                if g.number == 25 and g.tips is not None:
                    detail = echo_hand_probe_status(g) or detail
                detail = f"{label}   •   {text}   •   {detail}"
                if g.number == 22 and g.tips and g.has_task_help and not (self.drawer or g.shown_hint):
                    local_probe = g.meter_instruction().contact
                    if local_probe and len(g.tips) == 1:
                        detail = f"Place black at {board.address(local_probe)} (+5 V)."
            elif g.has_task_help and g.trial:
                detail = g.trial[1] or detail
            elif (handoff := packing_counter.seal_handoff(g)) is not None:
                detail = handoff
            if (g.number in (43, 50) and g.mode == "play" and g.has_task_help
                    and not (self.drawer or g.editing_clock_board)):
                lamps = ((lamp, lamp.pins[0]) for lamp in ordered_lamps(g.level))
                remote_lamps = tuple(
                    (fixture_name(lamp), pin, g.pins[pin][1] + 1)
                    for lamp, pin in lamps if g.is_lit(pin) and g.pins[pin][1] != g.page
                )
                if g.number == 43 and remote_lamps:
                    remote = " · ".join(f"{name} ({pin}) lit on B{page}" for name, pin, page in remote_lamps)
                    detail += f" {remote}."
            reviewed = reviewed_row(g)
            if reviewed and not reviewed.first_difference(g.level.outputs)[0].startswith("D"):
                reviewed = None
            if ("Q0" in g.bits and not g.installing
                    and (reviewed or g.blocked_tick_at is not None or not g.circuit.error
                         or g.moving_wire and g.clock_instruction)):
                self.memory_readout(c, g, reviewed)
            elif g.number == optical_bench.STOP:
                optical_bench.draw_wide(c, (472, 4, 304, 23), g.circuit)
            elif g.number == 16 and not g.installing:
                draw_pump(g, pg.Rect(472, 4, 304, 23), compact=True)
            elif g.number == 9 and not g.installing:
                draw_extractor(g, pg.Rect(472, 4, 304, 23))
            elif g.number == 12 and not g.installing:
                draw_feeder(g, pg.Rect(472, 4, 304, 23))
            elif g.number == 30 and not g.installing and not g.power_clue:
                draw_hydrophone(g, pg.Rect(472, 4, 304, 23))
            elif g.number == 34 and not (g.circuit.error or g.circuit.bare_leds):
                a, b, watcher = (g.live.levels[pin] for pin in "ABC")
                direction = ("down", "up")
                flags = f"A/B {direction[a]}" if a == b else f"A {direction[a]} B {direction[b]}"
                watch = "Watch" if watcher else "Away"
                lamp = "on" if g.is_lit("L") else "off"
                c.box((472, 4, 304, 23), SEA)
                board_text.show(c, (474, 4, 300, 23), f"{flags} · C {watch} · Flags {lamp}", FOAM, 20)
            elif g.bits and not g.installing:
                # Preserve the live zero, next stored value or missing supply.
                self.fragment(c, (950, 557, 304, 23), (472, 4))
        forecast = (flight_link(g, expanded=True)
                    if not sandbox and not self.drawer and g.tips is None else None)
        if forecast:
            scene, step, _ = flight_status(g, ordered_lamps(g.level))
            if scene == "orbit" and g.trial:
                i, pin = forecast
                name = fixture_name(g.level.modules[i]).lower()
                after = f"{g.memory_value(g.next_memory):02b}"
                action = "lights" if g.next_memory["Q" + pin[-1]] else "turns off"
                if g.trial[0] == after:
                    clock = "Tick [T]" if g.tick_key_target is not None else "Tick"
                    detail = f"{clock} {action} the {name}. Next pair {after}."
                else:
                    detail = f"Next Tick {action} the {name}. {detail}"
            elif scene in ("storm", "idle") and g.stage and g.trial:
                # Changing the request changes E and D now. Tick stores the new pair.
                if g.bits["B"]:
                    action = "Turn B off [2]" if g.bits["A"] else "Turn B off [2] and A on [1]"
                else:
                    action = "Turn A on [1]"
                effect = "resets to 00" if g.bits["Q0"] or g.bits["Q1"] else "holds 00"
                detail = f"{action} to resume. Tick now {effect}."
            if g.number == 50 and g.trial and remote_lamps:
                remote = " · ".join(f"{name} B{page}" for name, _, page in remote_lamps)
                detail = f"Lit now · {remote}. {detail}"
        if g.moving_tip is not None and not (sandbox and g.save_error):
            color = ("red", "black")[g.moving_tip]
            last = g.manual_reading if sandbox else measurement(g)[2]
            if local_probe and g.moving_tip == 1:
                detail = f"Black to +5 V at {board.address(local_probe)}."
            else:
                detail = f"Place {color} or press Esc to cancel the move."
            if last:
                detail = f"Last reading   •   {last}   •   {detail}"
        elif g.wire_marker and g.tips is not None:
            detail = "Find either end below. Remove wire keeps both probes in place."
        elif g.wire_marker and not g.dock:
            detail = g.indication[2]
        elif not sandbox and g.mooring_reading and not (g.start or g.selected or self.drawer):
            detail = g.mooring_reading.summary
        elif not sandbox and g.guided_gap and not (g.alert or g.selected or g.moving_wire) and any(
                rect == GAP_BUTTONS[0] for rect, _ in c.targets):
            detail = "Use Find below to locate a contact. " + g.gap_instruction()
        elif g.moving_wire and g.swap_offer:
            a, b = g.swap_offer.first.pin, g.swap_offer.second.pin
            detail = f"Point to Swap to preview both wires. Swap [S] trades {a} and {b}."
        elif g.wrong_supply_end:
            detail = "The gold square marks the end you lifted. The blue ring stays connected."
        elif g.moving_wire and g.move_destination:
            detail = wire_controls.aim_note(g)
        elif g.moving_wire:
            detail = "Choose a new hole for the gold end. The blue ring stays put. Esc cancels."
            if (not sandbox and g.marked_case and (move := g.marked_case.input_move)
                    and move.target == g.level.guided_input
                    and (g.moving_wire, g.start) == (move.lead.wire, move.lead.hole)):
                address = board.address(g.pins[move.target])
                detail = f"Click {move.target} at {address}. {move.lead.pin} stays wired. Esc cancels."
        elif g.start and g.alert and g.indication:
            detail = g.indication[2]
        elif g.selected and not g.dock:
            detail = g.selected_tip()
        elif not sandbox and g.alert and g.indication and g.marked_case:
            detail = g.indication[2]
        elif not sandbox and g.alert and g.blocked_tick_at is not None:
            now = "".join(str(g.bits[p]) for p in ("Q1", "Q0") if p in g.bits)
            detail = f"Tick paused. No signal at {g.missing_data}. Q stays at {now}."
        elif not sandbox and (clue := g.logic_check):
            open_button_supply = (not self.drawer and self.is_open_button_supply(g)
                                  and any(rect == g.case_wire_button for rect, _ in c.targets))
            if not open_button_supply:
                detail = g.indication[2] if g.indication else clue.summary
        elif not sandbox and not g.dock and g.alert and g.indication and g.tips is None:
            detail = "Open Parts to place the missing part." if g.installing else g.indication[2]
        elif not sandbox and g.missed_tick and g.can_inspect and not g.shown_hint:
            pin, value, goal = g.missed_tick.first_difference(g.level.outputs)
            detail = f"Last Tick read {value} at {pin}. It needed {goal}. {tick_trace_label(g.circuit)} [H]."
        legend = None
        if not sandbox and not self.drawer and g.clock_instruction:
            saved = "".join(str(g.bits[p]) for p in ("Q1", "Q0") if p in g.bits)
            if g.wrong_supply_end:
                detail = wire_controls.wrong_end_note(g)
            elif not g.moving_wire or not g.move_destination:
                detail = f"Clock paused. Q stays at {saved}. {g.clock_instruction}"
        elif self.drawer == "tasks":
            accept = drawer_keys.SELECT if sandbox else self.menu_keys.task_accept(g)
            if self.menu_keys.focus == HELP_BUTTON and not g.has_task_help and g.hints < 2:
                detail = "Enter spends one star on a hint. Tab changes the choice. Esc goes back."
            elif not sandbox and g.hints:
                legend = (("LEFT/RIGHT", "Hints"), ("TAB", "Choose"), accept, drawer_keys.CLOSE)
            elif drawer_keys.actions(c, "tasks", sandbox):
                legend = (drawer_keys.CHOOSE, accept, drawer_keys.CLOSE)
            else:
                legend = (("ESC", "Return to the board"),)
        elif self.drawer == "tools":
            legend = (("TAB/ARROWS", "Choose a tool"), drawer_keys.SELECT, drawer_keys.CLOSE)
        elif self.drawer == "parts":
            choice = g.part_choice(g.pointer)
            legend = (("ARROWS", "Browse"), ("ENTER", choice.action if choice else "Pick"), drawer_keys.CLOSE)
            if choice and choice.paused:
                legend = (legend[0], ("ESC", "Return to the board"))
            if not sandbox and g.level.open_gates and len(board.inventory_groups(g)) > board.INVENTORY_PAGE:
                legend = (("PGUP/DN", "Tray"), *legend)
        elif self.drawer == "colors":
            legend = (("0-8", "Wire color"), ("ARROWS", "Browse"), ("ENTER", "Pick"), ("ESC", "Cancel"))
        elif not self.drawer and PARTS.collidepoint(self.cursor) and not g.drag:
            if g.placement_paused:
                if any(slot is not None for slot in g.slots):
                    detail = "Parts [F3]   ·   Find a placed part. Your wire or probe stays in hand."
                else:
                    detail = "Parts [F3]   ·   " + board.search_prompt(g)
            else:
                detail = "Parts [F3]   ·   Pick a component, then click the board or use the arrow keys."
        elif not self.drawer and TASKS.collidepoint(self.cursor) and not g.drag:
            detail = "F4   Open this panel. Tab or arrows choose an action. Esc returns to the board."
        elif not self.drawer and TOOLS.collidepoint(self.cursor) and not g.drag:
            detail = ("Tools [F5]   ·   Tidy wires with Ctrl+L."
                      if g.can_tidy else "Tools [F5]   ·   Use Tab or the arrows to choose a tool, then press Enter.")
        elif not self.drawer and GUIDE.collidepoint(self.cursor) and not g.drag:
            detail = "Guide [F2]   ·   Show the reference panels beside the board."
        elif not self.drawer and self.controls.get("colors") and self.controls["colors"].collidepoint(self.cursor):
            detail = "Wire color [C]   ·   Pick a color for this wire or the next one."
        elif self.landing_cursor and g.moving is not None:
            rotate = "R turns. " if g.can_rotate_resistor else ""
            detail = f"Arrows move one hole. {rotate}Enter places the part. Esc cancels."
        elif (not sandbox and not self.drawer and not g.dock and g.level.networks
                and not (g.alert or g.drag or g.view.pan_button or g.view.space) and can_locate(g)):
            if g.circuit.short:
                detail, detail_ink = "Short detected. Use Check circuit.", RED
            elif g.circuit.unprotected:
                pins = ", ".join(sorted(g.circuit.unprotected))
                detail, detail_ink = f"No resistor in lamp path at {pins}. Check circuit.", RED
        portrait = not sandbox and g.dock and not self.drawer and not legend and g.tips is None
        if not self.drawer and self.zoom_end(g):
            if g.selected and g.can_reshape:
                detail += " Reshape [Q] or zoom in Tools [F5]."
            else:
                detail += " Zoom in Tools [F5]."
        detail_width = DOCK_PORTRAIT.left - 138 if portrait else 648
        long = not legend and font(15).size(detail)[0] > detail_width
        width = 340 if not sandbox and (g.bits or mounted_meter) else 640
        if portrait:
            width = min(width, detail_width)
        if g.tips is not None:
            width = 274
            self.probe_header(c, g, sandbox)
        elif mounted_meter:
            label, value, reading = measurement(g)
            rect = pg.Rect(472, 4, 304, 23)
            c.box(rect, SEA)
            ink = RED if reading == "SHORT" else MINT if value is not None else FOAM
            board_text.show(c, rect.inflate(-8, 0), f"{label} · {reading}", ink, 19, centered=True)
        if not self.save_status.draw(c, (126, 2, 283, 23), self.cursor):
            if c.small_window or g.tips is not None and font(15, True).size(title)[0] > width:
                limit = 288 if not sandbox and "Q0" in g.bits else width
                board_text.show(c, (128, 2, min(width, limit), 23), title, SUN, 20)
            else:
                c.text(title, 128, 4 if long else 8, 15, SUN, True, width=width)
        if legend:
            self.menu_keys.legend(c, legend)
        elif forecast:
            self.forecast_badge(c, g, forecast, scene, step)
            board_text.show(c, (297, 29, 479, 35), detail, maximum=24 if c.small_window else 18, rows=2)
        elif g.tips is not None:
            width = 532
            if self.strip.open and not (sandbox and g.save_error):
                if len(g.tips) == 2:
                    value = g.manual_reading if sandbox else measurement(g)[2]
                    detail = f"{value}   •   Pick a color. Both probes stay in place."
                else:
                    detail = "Choose a color for your next wire."
            elif not sandbox and self.explain_visible(c):
                width = PROBE_EXPLAIN.left - 136
                self.review_shortcut(g, PROBE_EXPLAIN)
            board_text.show(c, (128, 29, width, 35), detail, maximum=24 if c.small_window else 18, rows=2)
            self.strip.handle(c, g, self.cursor)
        elif (not sandbox and self.explain_visible(c)
              and not any(region.native == EXPLAIN for region in self.regions)):
            # Repair and probe actions keep the lower tool row. Leave a direct way to ask for help.
            board_text.show(c, (128, 28, QUICK_EXPLAIN.left - 136, 36), detail,
                            maximum=22 if c.small_window else 17, rows=2)
            self.review_shortcut(g, QUICK_EXPLAIN, accent=not open_button_supply)
        elif not sandbox and not self.drawer and g.can_select and g.mode == "play":
            from battery_quest.island.selector_round import SELECTOR_BUTTON

            board_text.show(c, (128, 28, QUICK_EXPLAIN.left - 136, 36), detail, detail_ink,
                            maximum=22 if c.small_window else 17, rows=2)
            self.button(c, QUICK_EXPLAIN, "Selector [B]", source=SELECTOR_BUTTON, accent=True)
        elif portrait:
            board_text.show(c, (128, 27, detail_width, 36), detail, detail_ink,
                            maximum=23 if c.small_window else 19, rows=2)
        elif c.small_window:
            board_text.show(c, (128, 29, 648, 35), detail, detail_ink, maximum=24, rows=2)
        elif long and not sandbox and "Q0" in g.bits:
            wrap(c, detail, (128, 30, 648, 35), 14, WHITE, -1)
        elif long:
            wrap(c, detail, (128, 25, 648, 39), 15, detail_ink, 0)
        elif not sandbox and g.dock and font(19).size(detail)[0] <= 648:
            c.text(detail, 128, 31, 19, WHITE)
        else:
            c.text(detail, 128, 33, 16 if font(16).size(detail)[0] <= 648 else 15, detail_ink)
        if portrait:
            draw_dock_portrait(g, DOCK_PORTRAIT)
        self.button(c, TASKS, task, name="tasks")
        if not sandbox:
            if not g.dock:
                total = len(labels)
            if done != self.task_count:
                self.old_count = self.task_count if self.task_count is not None else done
                self.task_count = done
                self.task_at = c.animation_time
            width = (TASKS.width - 12) // total
            phase = 1 if c.reduced_motion else min(1, (c.animation_time - self.task_at) / .28)
            fill = self.old_count + (done - self.old_count) * phase
            for i in range(total):
                bar = pg.Rect(TASKS.x + 6 + i * width, TASKS.bottom - 8, width - 2, 3)
                c.box(bar, DEEP)
                bar.w = round(bar.w * max(0, min(1, fill - i)))
                c.box(bar, MINT if self.drawer != "tasks" else INK)
        self.button(c, TOOLS, "Tools", name="tools")
        self.button(c, PARTS, "Parts", name="parts", accent=not sandbox and g.installing)
        self.button(c, GUIDE, "Guide", name="guide")

    def wire_tools(self, c, g, sandbox, shortcut):
        """Keep the active repair in reach without hiding the live switch and clock controls."""
        ink = g.wires.get(g.selected, g.ink)
        repair = not sandbox and any(rect == g.case_wire_button for rect, _ in c.targets)
        color_label = "Recolor" if g.selected else "Wire"
        if repair:
            self.button(c, pg.Rect(285, 737, 128, 36), color_label, name="colors", swatch=ink)
            self.fragment(c, g.case_wire_button.inflate(0, 4), (425, 733))
            return
        self.button(c, COLOR, f"{color_label}   {ink}", name="colors", swatch=ink)
        if not sandbox and g.missed_tick and any(rect == g.trace_tick_button for rect, _ in c.targets):
            self.fragment(c, g.trace_tick_button.inflate(0, 6), (509, 735))
        elif sandbox:
            self.button(c, EXTRA, "Probe voltage" + shortcut, source=g.meter_button, picture="probe")
        elif "M" in g.level.pins:
            self.button(c, EXTRA, "Probe holes" + shortcut, source=g.meter_button, picture="probe")
        elif g.number and g.has_task_help:
            help_label = "Reading help" if g.number in PROBES and not g.ready else "Task help"
            self.button(c, EXTRA, "Free " + help_label.lower(), source=HELP_BUTTON)
        elif self.explain_visible(c):
            self.review_shortcut(g, EXTRA)
        elif g.number:
            label = f"Hints  ·  {g.hints} saved" if g.hints else "Hints"
            self.button(c, EXTRA, label, name="hints")
        else:
            step = g.dock.next_step()
            if pin := g.dock.aim_pin(step):
                name = {"+": "+ rail", "-": "- rail"}.get(pin, pin)
                self.button(c, EXTRA, f"Find {name}  [J]", name="dock_pin", picture="aim")
            elif step.number == 3:
                redo = step.title == "Bring it back"
                center(c, "Ctrl+Y   Redo" if redo else "Ctrl+Z   Undo", EXTRA.center, 16, GOLD)
            elif g.installing:
                self.button(c, EXTRA, "Skip setup", source=PLACE)
            elif step.number == 6:
                if c.keyboard_contact:
                    center(c, "Esc   Stop aiming", EXTRA.center, 16, MINT)
            elif g.selected:
                center(c, "Esc   Deselect", EXTRA.center, 16, FOAM)
            elif g.start:
                center(c, "Esc   Let go", EXTRA.center, 16, FOAM)

    @staticmethod
    def is_open_button_supply(g):
        """The footer already names the fault when this contact can start a wire."""
        circuit = g.circuit
        if g.view.space or circuit.missing_feed or not circuit.unpowered_buttons:
            return False
        power = circuit.unpowered_buttons[0].power
        target = g.pins.get(power)
        return target is not None and target == g.repair_socket and circuit.unwired(power)

    def review_shortcut(self, g, rect, *, accent=True):
        self.regions.append(Region(EXPLAIN, rect))
        review_button(g, rect, hot=rect.collidepoint(self.cursor), accent=accent)

    def explain_visible(self, c):
        """Keep the board shortcut in step with the last frame of an outgoing drawer."""
        return (not self.drawer and (not self.last_drawer or self.progress(c, self.close_at) == 1)
                and any(rect == EXPLAIN for rect, _ in c.targets))

    def footer(self, c, g, sandbox):
        self.fragment(c, (18, 675, 905, 40), (18, 690))
        if g.bend_tool:
            return
        shortcut = "   [M]" if g.meter_keys_available and g.moving_tip is None else ""
        if g.tips is not None or g.moving_wire or (g.wire_marker and not g.dock):
            self.fragment(c, (18, 620, 905, 46), (18, 732))
        elif g.moving is not None:
            self.fragment(c, (18, 620, 255, 46), (18, 732))
            self.fragment(c, (732, 620, 194, 46), (732, 732))
            part = g.placement_part(g.moving)
            icon = pixel_part(part)
            if part.ohms:
                slot = g.drop_at(g.pointer)
                vertical = board.is_vertical(slot) if slot is not None else g.vertical_placement
                icon = pg.transform.rotate(icon, g.motion.angle(g, vertical))
                icon = pg.transform.scale_by(icon, .6)
            c.box(COLOR.union(EXTRA), SEA, EDGE)
            c.screen.blit(icon, icon.get_rect(center=(319, 755)))
            action = "Enter" if self.landing_cursor else "Release" if g.drag else "Click"
            guidance = "Try another spot" if g.alert else action + " to place"
            hint = guidance + "  ·  Esc cancels"
            left = EXTRA.right - 13 - font(15).size(hint)[0]
            label = fixture_name(part) if part.fixture else part.label.replace("Closed switch", "Switch")
            c.text(label, 357, 745, 16, GOLD, width=left - 368)
            c.text(hint, left, 746, 15, WHITE)
        else:
            self.fragment(c, (18, 620, 255, 46), (18, 732))
            self.fragment(c, (732, 620, 194, 46), (732, 732))
            self.wire_tools(c, g, sandbox, shortcut)
        check = "Run circuit" if sandbox else g.check_caption
        paused = g.check_paused
        installing = not sandbox and not g.dock and g.installing
        self.button(c, PRIMARY, check, source=RUN if sandbox else CHECK, accent=not installing,
                    muted=paused, picture="pause" if paused else None, shortcut=g.check_shortcut)
        if sandbox:
            if g.can_try_example:
                self.button(c, QUICK, TRY_NOT_LABEL, source=TRY_NOT)
            elif g.bits:
                for j in range(len(g.bits)):
                    source = button_rect(j).inflate(6, 6)
                    self.fragment(c, source, (source.x, 688))
                if len(g.bits) <= 2 and g.tips is not None:
                    self.button(c, pg.Rect(1109, 690, 144, 37), "Wire" + shortcut, source=g.meter_button,
                                muted=g.moving_tip is not None)
            elif "switch" in g.keys:
                rect = switch_control.METER if g.tips is not None else switch_control.LOGIC
                if any(box == rect for box, _ in c.targets):
                    self.fragment(c, rect, (rect.x, QUICK.y))
                if g.tips is not None:
                    self.button(c, pg.Rect(1109, 690, 144, 37), "Wire" + shortcut, source=g.meter_button,
                                muted=g.moving_tip is not None)
            elif g.tips is not None:
                self.button(c, QUICK, "Back to wiring" + shortcut, source=g.meter_button, muted=g.moving_tip is not None)
            elif g.wires:
                count = len(g.wires)
                center(c, f"{count} {'wire' if count == 1 else 'wires'}", QUICK.center, 16, FOAM)
            return
        if g.dock:
            self.tutorial(c, g)
        elif installing:
            paused = g.placement_paused
            self.button(c, QUICK, "Place all", source=PLACE, accent=not paused and g.moving is None,
                        muted=paused, picture="pause" if paused else None)
        elif g.guided_gap and any(rect == GAP_BUTTONS[0] for rect, _ in c.targets):
            self.fragment(c, (940, GAP_BUTTONS[0].top - 2, 322, 43), (940, 688))
        elif g.can_explore_paths and any(rect == EXPLORE for rect, _ in c.targets):
            self.button(c, QUICK, g.path_preview_label, source=EXPLORE, picture="play")
        elif g.moving_wire and g.swap_offer and any(rect == g.case_wire_button for rect, _ in c.targets):
            self.fragment(c, g.case_wire_button.inflate(0, 4), (953, 687))
        elif g.bits:
            self.fragment(c, (940, g.input_y - 4, 322, 43), (940, 687))
        elif g.tips is not None:
            label = "Return to meter" if g.number == 23 else "Back to wiring"
            self.button(c, QUICK, label + shortcut, source=g.meter_button, muted=g.moving_tip is not None)
        elif (g.moving_wire or g.wire_marker) and g.number in PROBES and "M" in g.pins:
            label, _, reading = measurement(g)
            center(c, f"{label}   •   {reading}", QUICK.center, 16, MINT)
        elif g.number in PROBES and any(rect == g.lab_button for rect, _ in c.targets):
            self.fragment(c, (940, 581, 322, 43), (940, 688))
        elif g.number == 3 and any(rect == switch_control.FIND_SWITCH for rect, _ in c.targets):
            find = pg.Rect(QUICK.x, QUICK.y, 154, QUICK.h)
            toggle = pg.Rect(find.right + 12, QUICK.y, QUICK.w - find.w - 12, QUICK.h)
            self.button(c, find, "Find switch", source=switch_control.FIND_SWITCH, picture="aim")
            self.regions.append(Region(switch_control.BRIDGE, toggle))
            switch_control.draw(g, toggle, compact=True, hot=toggle.collidepoint(self.cursor))
        elif g.number == 3 and any(rect == switch_control.BRIDGE for rect, _ in c.targets):
            self.fragment(c, switch_control.BRIDGE, (switch_control.BRIDGE.x, QUICK.y))
        else:
            count = len(g.wires)
            center(c, f"{count} {'wire' if count == 1 else 'wires'} placed", QUICK.center, 16, FOAM)

    def tutorial(self, c, g):
        """Offer the coach's next real part without covering the player's first board."""
        step = g.dock.next_step()
        if step.title == "Pick a part":
            i = g.slots.index(None)
            part = g.level.modules[i]
            label = "Pick 330 Ω resistor" if part.ohms else "Pick lantern"
            self.button(c, QUICK, "      " + label, source=board.card(g, i))
            icon = board.icon(g, part)
            c.screen.blit(icon, icon.get_rect(center=(982, QUICK.centery)))
            pg.draw.rect(c.screen, GOLD, QUICK, 2)
            if not g.message and not c.keyboard_contact:
                c.box((26, 694, 678, 32), SEA)
                c.text("Drag a part or use F3 and Enter. F2 opens the guide.", 32, 698, 18)
        elif step.number in (3, 4):
            self.button(c, QUICK, "Skip this step", source=pg.Rect(940, 712, 322, 51))
        elif g.dock.needs_first_wire:
            draw_first_wire_steps(g, QUICK)
        elif step.link or step.number == 6:
            draw_link_progress(g, step, QUICK)
        else:
            center(c, step.title, QUICK.center, 16, FOAM)
        if step.focus == CHECK:
            pg.draw.rect(c.screen, GOLD, PRIMARY, 2)

    def parts_tray(self, g, sandbox):
        """Reuse the actual card art and hit areas in one or two shallow rows."""
        extra = not sandbox and (g.level.open_gates or g.level.programmable)
        rows = parts.card_rows(g, sandbox)
        widths = [sum(card.w + 6 for card in row) - 6 for row in rows]
        width = max([914 if extra else 606, *widths]) + 20
        if not sandbox and g.level.open_gates and len(board.inventory_groups(g)) > board.INVENTORY_PAGE:
            # A short last page must keep the tray and its page keys in place.
            width = (rows[0][0].w + 6) * board.INVENTORY_PAGE - 6 + 20
        rect = pg.Rect(LARGE.right - width, LARGE.y, width, 50)
        pieces = [(pg.Rect(950, 18 if sandbox else 20, 302, 43), (rect.x + 10, rect.y + 3))]
        if sandbox:
            pieces.append((pg.Rect(950, 289, 302, 25), (rect.right - 312, rect.y + 12)))
        elif extra:
            pieces.append((pg.Rect(950, 356, 302, 38), (rect.right - 312, rect.y + 6)))
        for row, size in zip(rows, widths, strict=True):
            x = rect.centerx - size // 2
            for card in row:
                pieces.append((card, (x, rect.bottom)))
                x += card.w + 6
            rect.h += max(card.h for card in row) + 6
        rect.h += 4
        dest = drawer_layout.position(self, g, LARGE, rect, tray=True)
        return dest, [(source, (x + dest.x - rect.x, y + dest.y - rect.y)) for source, (x, y) in pieces]

    def docked_tasks(self, c, g):
        """Slide the entire native circuit below the list and leave it at the player's zoom."""
        action = dock_tasks.ribbon(self, g)
        if action:
            self.dock_step = Region(action, dock_tasks.CURRENT)
        if not self.drawer and not self.last_drawer:
            return
        opening = self.drawer == "tasks"
        progress = self.progress(c, self.drawer_at) if opening else 1 - self.progress(c, self.close_at)
        if not opening and progress == 0:
            self.last_drawer = None
            return
        # A visit launched from Tasks should freeze the editor, not the enlarged checklist.
        original = c.screen.copy()
        self.behind_tasks = original, (0, 0)
        dest = BOARD.move(0, round((dock_tasks.BOARD.top - BOARD.top) * progress))
        self.dock_sheet = dest
        self.save_status.rect = None
        self.controls.clear()
        c.screen.fill(DEEP)
        c.screen.blit(original, dest, BOARD)
        # As the board slides, the same editor toolbar retreats below it.
        c.screen.blit(original, (0, dest.bottom), (0, BOARD.bottom, 931, 176))
        dock_tasks.magnify(self, g, original, dest)
        if opening:
            dock_tasks.header(self, g)
        self.draw_drawer(c, g, False)

    def draw_drawer(self, c, g, sandbox):
        """Open menus toward the board and clip decorative motion to the drawer."""
        if not self.drawer:
            if self.last_drawer:
                image, bounds, upward = self.last_drawer
                phase = self.progress(c, self.close_at)
                keep = round(image.get_height() * (1 - phase))
                if keep:
                    src = pg.Rect(0, image.get_height() - keep if upward else 0, bounds.w, keep)
                    self.cover = c.screen.blit(image, (bounds.x, bounds.y + src.y), src)
                else:
                    self.last_drawer = None
            return
        if self.drawer == "help":
            rect = lab_help.placement(g, LARGE, self.panels)
            if self.panels and not g.session.logged:
                # Retain the original sprite in self.frame for the active drawer.
                sidebar_shift = self.board_frame().right - BOARD.right
                c.box(BENCH_HINT.move(sidebar_shift, 0), METER_PANEL)
        elif self.drawer == "colors":
            rect = drawer_layout.position(self, g, LARGE, COLORS)
            self.picker.place(rect)
        elif self.drawer == "parts":
            rect, pieces = self.parts_tray(g, sandbox)
        elif self.drawer == "tasks":
            expanded = False
            if self.panels:
                expanded = True
                rect = dock_tasks.SHEET
            elif sandbox or not g.number:
                # A blank Logic board only has the example choices, no readings or save notice.
                height = 98 if sandbox and g.can_try_example else 160
                rect = drawer_layout.position(self, g, LARGE, pg.Rect(24, 65, 936, height))
            else:
                # A very close zoom can put the held wire under either edge of a tall sheet.
                watch = "M" in g.pins
                rect = drawer_layout.position(self, g, LARGE, task_sheet.bounds(g, LARGE), instruments=watch)
                keep = drawer_layout.protected(self, g, LARGE)
                expanded = rect.union(rect.move(4, 5)).collidelist(keep) == -1
                if not expanded:
                    rect = drawer_layout.position(self, g, LARGE, pg.Rect(24, 65, 936, 204), instruments=watch)
                self.behind_tasks = c.screen.subsurface(rect.union(rect.move(4, 5))).copy(), rect.topleft
        else:
            reshape = g.can_reshape and g.selected
            initial = pg.Rect(427 if sandbox else 558, 65, 830 if sandbox else 699, 181 if reshape else 132)
            rect = drawer_layout.position(self, g, LARGE, initial)
            self.options = OPTIONS.move(rect.x - initial.x, rect.y - initial.y)
        progress = self.progress(c, self.drawer_at)
        clip = c.screen.get_clip()
        visible = rect.copy()
        visible.height = max(1, round(progress * rect.height))
        upward = rect.centery > LARGE.centery
        if upward:
            visible.bottom = rect.bottom
        self.cover = visible
        c.screen.set_clip(visible.inflate(8, 8))
        c.box(rect.move(4, 5), "#061626")
        c.box(rect, SEA, FOAM)
        if self.drawer == "help":
            self.lab_help.draw(self, g, rect, progress == 1)
        elif self.drawer == "colors":
            self.picker.draw(c, g.wires.get(g.selected, g.ink), bool(g.selected))
            for native, window in zip(swatches(384, 627), self.picker.keys, strict=True):
                self.raised.append(Region(native, window))
        elif self.drawer == "parts":
            for native, dest in pieces:
                self.fragment(c, native, dest, raised=True)
            choice = g.part_choice(g.pointer)
            if (choice and choice.note) or g.placement_paused:
                extra = sandbox or g.level.open_gates or g.level.programmable
                area = (rect.x + 324, rect.y + 4, rect.w - (648 if extra else 336), 42)
                note = choice.note if choice and choice.note else board.search_prompt(g)
                tint = (GOLD if choice.paused else WHITE) if choice else FOAM
                board_text.show(c, area, note, tint, 22 if c.small_window else 17, rows=2)
            elif sandbox:
                if key := card_key(g.pointer):
                    part_examples.draw(c, key, pg.Rect(rect.x + 325, rect.y + 4, rect.w - 648, 44))
                else:
                    c.text("Click or drag a part. Right-click a card for its datasheet.", rect.x + 328, rect.y + 15, 16, FOAM)
            elif g.installing or g.tips is not None or g.moving is not None or board.card_at(g, g.pointer) is not None:
                c.screen.blit(self.frame, (rect.x + 314, rect.y + 13), (950, 63, 302, 23))
            else:
                c.text("Point to a card to find its part.", rect.x + 320, rect.y + 15, 15, FOAM)
        elif self.drawer == "tasks" and expanded:
            for native, face in task_sheet.draw(g, rect, docked=self.panels):
                self.raised.append(Region(native, face))
        elif self.drawer == "tasks":
            self.fragment(c, drawer_keys.CHECKLIST, (rect.x + 13, rect.y + 10), raised=True)
            if not (sandbox and g.can_try_example):
                self.fragment(c, drawer_keys.SPEECH, (rect.x + 13, rect.y + 92), raised=True)
            if not sandbox and g.number:
                note = ("Use the left and right arrows to reread your saved hints for free." if g.hints
                        else "Task help is free." if g.has_task_help
                        else "Check circuit is free. A hint costs one star for this attempt.")
                width = rect.w - 342
                if any(box == TABLE_BUTTON for box, _ in c.targets):
                    self.fragment(c, TABLE_BUTTON.inflate(4, 6), (rect.right - 620, rect.y + 152), raised=True)
                    width -= 310
                    note = ("Left / Right   •   Reread for free" if g.hints
                            else "Task help is free." if g.has_task_help else "Check is free. A hint costs one star.")
                if "M" in g.pins and width >= 580:
                    task_meter.draw(g, pg.Rect(rect.x + 20, rect.y + 153, width, 42), note, compact=True)
                elif c.small_window:
                    board_text.show(c, (rect.x + 20, rect.y + 153, width, 42), note, FOAM, 22, rows=2)
                else:
                    c.text(note, rect.x + 20, rect.y + 164, 16, FOAM)
                if any(box == HELP_BUTTON for box, _ in c.targets):
                    self.fragment(c, HELP_BUTTON.inflate(4, 6), (rect.right - 310, rect.y + 151), raised=True)
        else:
            self.fragment(c, drawer_keys.tool_row(sandbox), (rect.x + 12, rect.y + 10), raised=True)
            self.button(c, self.options, "Settings   [F10]")
            c.box((rect.x + 12, rect.y + 67, rect.w - 24, 1), FOAM)
            self.wire_zoom = ()
            self.reshape_control = None
            if end := self.zoom_end(g):
                self.tidy_control = None
                self.tidy_enabled = False
                self.wire_zoom = tuple((pg.Rect(rect.x + 12 + 128 * index, rect.y + 77, 120, 42), steps)
                                       for index, steps in enumerate((1, -1, 0)))
                for (button, _), label in zip(self.wire_zoom, ("Zoom in", "Zoom out", "Fit board"), strict=True):
                    self.button(c, button, label)
                board_text.show(c, (rect.x + 402, rect.y + 77, rect.w - 414, 42),
                                contact_label(g.pins, end), FOAM, maximum=22 if c.small_window else 18, rows=2)
            else:
                self.tidy_control = pg.Rect(rect.x + 12, rect.y + 77, 222, 42)
                self.tidy_enabled = g.can_tidy
                self.button(c, self.tidy_control, "Tidy wires   [Ctrl+L]", muted=not self.tidy_enabled)
                board_text.show(c, (rect.x + 250, rect.y + 72, rect.w - 262, 52),
                                "Move wire ends to closer holes on the same strip. Undo restores the old routes.",
                                FOAM, maximum=22 if c.small_window else 18, rows=2)
            if reshape:
                self.reshape_control = pg.Rect(rect.x + 12, rect.y + 128, 222, 42)
                self.button(c, self.reshape_control, "Reshape wire", shortcut="Q")
        if self.drawer in ("tasks", "tools"):
            self.menu_keys.draw(self, c)
        c.screen.set_clip(clip)
        if progress == 1:
            closing = c.screen.subsurface(rect).copy()
            if self.drawer == "help" and self.panels and not g.session.logged:
                # The instrument's own Hint returns as the drawer closes.
                closing.fill(SEA, lab_help.hint_rect(rect).move(-rect.x, -rect.y).inflate(8, 8))
            self.last_drawer = closing, rect, upward

    @staticmethod
    def project_area(g, dest, area, *, margin=8):
        """Scale a board region and reserve a border in screen pixels."""
        a = convert(g.view.screen(area.topleft), BOARD, dest)
        b = convert(g.view.screen(area.bottomright), BOARD, dest)
        return pg.Rect(a, (b[0] - a[0], b[1] - a[1])).inflate(2 * margin, 2 * margin)

    def draw_diagram(self, g, sandbox):
        """Read a chip without hiding a wire or blocking the player's next click."""
        chip = g.level.modules[g.inspected_gate]
        memory = chip.label == "D flip-flop"
        recorded_d = None
        if memory and not sandbox and "Q1" in g.bits and g.missed_tick and g.can_inspect and not g.shown_hint:
            pin, _, _ = g.missed_tick.first_difference(g.level.outputs)
            chip = next(part for part in g.level.modules if part.label == "D flip-flop" and part.pins[0] == pin)
            recorded_d = g.missed_tick.levels[pin]
        if (g.circuit.bare_leds or g.wire_marker
                or not sandbox and (g.missed_tick or g.clock_instruction or g.guided_gap
                                    or not memory and g.circuit.short)):
            if self.save_status.rect:
                return  # Preserve both the warning and the save retry.
            box = pg.Rect(126, 1, 290, 26)
        elif not sandbox and flight_link(g, expanded=True):
            box = pg.Rect(297, 29, 479, 35)
        elif any(r.window == QUICK_EXPLAIN for r in self.regions):
            box = pg.Rect(128, 28, 454, 36)
        else:
            box = pg.Rect(128, 29, 648, 35)
        if memory:
            self.diagram = draw_memory_signal(g, chip, box, recorded_d=recorded_d)
        else:
            self.diagram = draw_gate_signal(g, chip, box)

    def scaled_board(self, photo, dest_size):
        """Double the pixels first so thin labels survive fractional window scaling."""
        size = 2 * BOARD.w, 2 * BOARD.h
        if self.double_size is None:
            self.double_size = pg.Surface(size, depth=photo)
        pg.transform.scale(photo, size, self.double_size)
        return pg.transform.smoothscale(self.double_size, dest_size)

    def paint_board(self, screen, dest):
        screen.blit(self.scaled_board(self.frame.subsurface(BOARD), dest.size), dest)

    def slide_panels(self, c, dest):
        """Slide the guide in beside the board. Keep each moving control clickable."""
        c.screen.fill(DEEP)
        self.fragment(c, (0, 0, 931, 65), (0, 0))
        self.fragment(c, (931, 0, 349, 784), (dest.right + 8, 0))
        self.fragment(c, (0, 608, 931, 176), (0, dest.bottom))
        # Reveal the task strip below the fixed header. Never show a second
        # copy of the original board behind the one the player can touch.
        height = dest.top - 65
        if height > 0:
            self.fragment(c, (0, 162 - height, 931, height), (0, 65))

    def trace(self, c, g, sandbox):
        """Keep the component and wire positions fixed when Check starts a trace."""
        self.drawer = self.last_drawer = None
        can_switch = not sandbox and g.flow_paused
        if self.panels or c.replay_layout == "guide":
            if can_switch:
                label = "Wide  [F2]" if self.panels else "Guide  [F2]"
                self.button(c, REPLAY_GUIDE, label, name="guide", accent=True)
                if self.extent or not self.panels:
                    dest = self.board_frame()
                    self.frame = c.screen.copy()
                    self.slide_panels(c, dest)
                    self.paint_board(c.screen, dest)
                    self.regions.append(Region(BOARD, dest))
                    self.frame = None
            return
        self.frame = c.screen.copy()
        c.screen.fill(DEEP)
        fraction = min(1, g.flow_phase / g.flow.stages)
        lamps = [] if sandbox else ordered_lamps(g.level)
        y = 18 if lamps else 32
        left = 191 if can_switch else 18
        if can_switch:
            self.button(c, REPLAY_GUIDE, "Guide  [F2]", name="guide", accent=True)
        if replay_gates.choices(g):
            board_text.show(c, (left, y - 14, 275, 28), replay_gates.PROMPT, MINT, 22, centered=True)
            self.regions.append(Region(BOARD, LARGE))
        else:
            center(c, "Circuit check", (left + 137, y), 20, SUN, True)
        label = "Logic board" if sandbox else g.level.title
        if g.flow_paused and not c.reduced_motion:
            label = "Left / Right to step"
        board_text.show(c, (left + 286, y - 14, 298, 28), f"{label}   •   B{g.page + 1}/{g.pages}", WHITE, 18)
        tint = SUN if g.flow_paused else MINT
        if not can_switch:
            c.box((616, y - 6, 156, 11), SEA)
            c.box((616, y - 6, round(156 * fraction), 11), tint)
        state = "Paused   " if g.flow_paused else ""
        board_text.show(c, (774, y - 14, 154, 28), f"{state}{int(100 * fraction)}%", tint, 21, centered=True)
        self.fragment(c, replay_controls.BAR, (938, 4))
        self.paint_board(c.screen, LARGE)
        if sandbox:
            self.fragment(c, (18, 631, 905, 78), (18, 694))
            back = pg.Rect(18, 16, 98, 40)
        else:
            self.campaign_trace_footer(c, g, fraction, lamps)
            back = pg.Rect(940, 712, 322, 51)
        self.button(c, QUICK, "Back to probes" if g.tips is not None else "Back to wiring", source=back)
        self.button(c, PRIMARY, f"{flow_action(c)}   [Space]", source=RUN if sandbox else CHECK, accent=True)
        self.frame = None

    def campaign_trace_footer(self, c, g, fraction, lamps):
        if not lamps:
            self.fragment(c, (18, 635, 905, 48), (18, 688))
            self.fragment(c, (18, 699, 905, 39), (18, 736))
            return

        left = 191 if g.flow_paused else 22
        draw_replay_key(g, pg.Rect(left, 34, 923 - left, 28))
        outcomes = []
        width = 905 if len(lamps) == 1 else 447
        for i, lamp in enumerate(lamps):
            rect = pg.Rect(18 + i * 458, 688, width, 48)
            outcomes.append(trace_lamp_strip(g, lamp, rect))

        result = g.flow_summary if c.reduced_motion else ""
        if not result and fraction == 1 and not (g.circuit.error or g.circuit.bare_leds or "Missing" in outcomes):
            labels = []
            for lamp, status in zip(lamps, outcomes, strict=True):
                name, pin = fixture_name(lamp) or lamp.label, lamp.pins[0]
                outcome = trace_device_outcome(g, lamp, status)
                labels.append(f"{name} {pin} {outcome} (Board {g.pins[pin][1] + 1})")
            result = " · ".join(labels)
        if result:
            c.box((18, 736, 905, 39), SEA, EDGE)
            board_text.show(c, (40, 737, 861, 38), result, MINT, 24, rows=2)
        elif "Unsafe" in outcomes or "Unknown" in outcomes:
            if "Unsafe" in outcomes:
                note = "Unsafe means the lamp has no protection. Is there a path around its resistor?"
                ink = RED
            else:
                note = "Unknown means I can’t read a signal yet. Follow that lamp’s path back one step."
                if any(lamp.fixture == "dock" and status == "Unknown"
                       for lamp, status in zip(lamps, outcomes, strict=True)):
                    note = "The ramp drive has no signal yet. Follow its path back one step."
                elif any(lamp.fixture == "hydrophone" and status == "Unknown"
                         for lamp, status in zip(lamps, outcomes, strict=True)):
                    note = "The recorder has no signal yet. Follow its path back one step."
                elif any(lamp.fixture == "message_receiver" and status == "Unknown"
                         for lamp, status in zip(lamps, outcomes, strict=True)):
                    note = "The receiver has no signal yet. Follow its path back one step."
                ink = FOAM
            c.box((18, 739, 905, 39), SEA, EDGE)
            board_text.show(c, (40, 740, 861, 38), note, ink, 24, rows=2)
        else:
            self.fragment(c, (18, 639, 905, 36), (18, 744))

    @staticmethod
    def progress(c, since):
        """Ease into the final pixel position in under a fifth of a second."""
        if c.reduced_motion:
            return 1
        phase = max(0, min(1, (c.animation_time - since) / .18))
        return 1 - (1 - phase) ** 3

    def bench(self, c, bay):
        """Keep the instrument beside the board by default, with F2 for fine probe placement."""
        s = bay.displayed
        aiming = not self.panels and not self.drawer and bay.aim.target and s.next_tip
        if not aiming or not self.lens.enabled:
            self.lens.bounds = None
        if self.panels:
            # Free space for the zoom control without covering the lab title or field guide.
            c.box((123, 8, 650, 55), c.screen.get_at((0, 0)))
            if not self.save_status.draw(c, (126, 17, 110, 40), self.cursor):
                board_text.show(c, (132, 17, 104, 40), f"Level {bay.number:02}", FOAM, 20)
            c.screen.blit(badge(bay.number), (241, 18))
            c.text(s.lab.title, 292, 28, 16, SUN, True, width=311)
            self.button(c, BIG_BENCH, "Big board   F2", name="guide", accent=True, picture="board")
            if self.extent == 0:
                if self.drawer or self.last_drawer:
                    self.frame = c.screen.copy()
                    self.draw_drawer(c, bay, False)
                    self.frame = None
                return
        self.frame = c.screen.copy()
        dest = self.board_frame()
        if self.panels:
            self.slide_panels(c, dest)
        else:
            c.screen.fill(DEEP)
            self.fragment(c, (15, 11, 104, 52), (10, 6))
            if not self.save_status.draw(c, (126, 4, 204, 25), self.cursor):
                name = f"Level {bay.number:02}   ·   {s.index + 1}/{len(s.lab.tasks)}"
                if c.small_window:
                    board_text.show(c, (130, 4, 198, 25), name, FOAM, 20)
                else:
                    c.text(name, 130, 9, 15, FOAM)
            task = bay.bench_goal if not s.logged else "Recorded   ·   " + s.history[s.index]
            if c.small_window:
                board_text.show(c, (130, 30, 198, 27), s.lab.title, SUN, 21)
            else:
                c.text(s.lab.title, 130, 31, 16, SUN, width=198)
            if bay.time_window:
                bay.time_window.header(c, (338, 2, 564, 60), bay.motion)
            elif c.small_window:
                board_text.show(c, (338, 6, 564, 53), task, maximum=24, rows=2)
            else:
                wrap(c, task, (338, 10, 564, 48), 16, WHITE, 3)
            self.fragment(c, POWER_SWITCH.inflate(10, 10), (911, 9))
            self.button(c, INSTRUMENT, "Scope   F2" if s.mode == "Scope" else "Meter   F2",
                        name="guide", accent=True, picture="scope" if s.mode == "Scope" else "meter")
            self.fragment(c, (14, 616, 914, 49), (10, 685))
            text, color = bay.compact_bench_note
            if self.drawer == "help":
                used = "1 hint used" if bay.hints == 1 else f"{bay.hints} hints used"
                text, color = f"{used}. Resume returns to the same reading. Esc closes Level help.", FOAM
            elif bay.drafts.error:
                text, color = "Autosave failed. Click Retry above or press Ctrl+S to save this level.", GOLD
            elif bay.compact_instrument_focus:
                pg.draw.rect(c.screen, GOLD, INSTRUMENT.inflate(6, 6), 2, border_radius=4)
            note = (18, 736, 580 if aiming else 703, 46)
            if bay.time_window and not self.drawer and not bay.drafts.error:
                board_text.show(c, note, text, color, 27, rows=2)
            elif c.small_window:
                board_text.show(c, note, text, color, rows=2)
            else:
                wrap(c, text, note, 16, color, 2)
            if aiming:
                self.button(c, BENCH_LENS, "Hide Z" if self.lens.enabled else "Zoom Z", name="lens", picture="lens")
            self.button(c, BENCH_HELP, "Level help F4", name="help")
            self.controls["reading"] = BENCH_VALUE
            compact_meter(c, BENCH_VALUE, bay, BENCH_VALUE.collidepoint(self.cursor))
            if self.drawer == "help":
                board_buttons.draw(c, BENCH_LOG, "Resume   [Esc]", MINT, INK,
                                   hot=BENCH_LOG.collidepoint(self.cursor), picture="back")
            else:
                caption = bay.next_action()[0].removesuffix("  >")
                self.button(c, BENCH_LOG, caption + "    [Enter]", source=LOG_READING, accent=True,
                            picture="pause" if bay.log_paused else bay.aim_icon, muted=bay.log_paused)
        self.paint_board(c.screen, dest)
        self.regions.append(Region(BOARD, dest))
        if aiming and self.lens.enabled and dest == LARGE:
            self.lens.draw(c, bay, dest, self.frame)
        if not self.panels or self.drawer or self.last_drawer:
            self.draw_drawer(c, bay, False)
        self.frame = None

    def under_panel(self, g):
        """Keep the full-size board behind an overlay without accepting gestures."""
        if self.panels or not self.owner or self.owner[0] is not g:
            return
        c = g.c
        if isinstance(g, MeterBay):
            if self.owner[1] is not g.session:
                return
            self.drawer = self.last_drawer = None
            # F2 and Log can arrive in the same frame. Capture the full board
            # so diagrams line up with empty strips throughout the guide visit.
            self.extent = self.from_extent = 1
            self.bench(c, g)
            return True
        sandbox = self.owner[1] is None
        self.drawer = None
        self.frame = c.screen.copy()
        c.screen.fill(DEEP)
        self.header(c, g, sandbox)
        self.footer(c, g, sandbox)
        self.paint_board(c.screen, LARGE)
        self.frame = None

    def draw(self, app):
        """Present native art at full width or slide in the detailed instruments."""
        c = app.canvas
        g = editor(app)
        self.controls.clear()
        self.dock_step = None
        self.dock_sheet = None
        self.forecast_target = None
        self.guide_frame = None
        self.regions.clear()
        self.raised.clear()
        self.active = g
        if g is None or g is app.campaign.bay or g.moving is None:
            self.landing_cursor = None
        if g is None or self.drawer != "parts":
            self.card_keys = False
        self.save_status.update(g, bool(g and g is app.campaign.sandbox))
        self.diagram = self.cover = None
        self.part_lens.track(self, g if g is app.campaign else None)
        if g is None:
            self.drawer = None
            self.tray_press = None
            self.last_drawer = None
            self.change_at = -1
            self.extent = self.from_extent = int(not self.panels)
            return
        if g is app.campaign.bay:
            if self.owner != (g, g.session):
                self.owner = g, g.session
                self.panels = True
                self.extent = self.from_extent = 0
                self.drawer = None
                self.change_at = -1
            self.bench(c, g)
            return
        sandbox = g is not app.campaign
        self.contact_history = g.past
        owner = (g, None if sandbox else g.number)
        if owner != self.owner:
            self.owner = owner
            self.panels = False
            self.extent = self.from_extent = 1
            self.drawer = None
            self.task_count = self.last_drawer = None
            self.change_at = -1
        if g.mode == "flow":
            self.trace(c, g, sandbox)
            return
        if self.drawer == "colors" and (g.tips is not None or g.moving_wire or g.wire_marker):
            self.drawer = None
        if self.panels:
            if sandbox:
                c.box((127, 6, 182, 61), DEEP)
                handle = pg.Rect(132, 7, 173, 34)
                status = "Free play" if g.empty else "Unsaved" if g.save_error else "Autosaved"
                if not self.save_status.draw(c, (132, 44, 173, 22), self.cursor):
                    center(c, status, (218, 54), 15, SUN if g.save_error else FOAM)
            else:
                self.forecast_target = flight_link(g)
                c.box((128, 5, 314, 59), DEEP)
                if not self.save_status.draw(c, (130, 4, 159, 27), self.cursor):
                    c.text(stop_name(g.number), 135, 11, 14, FOAM)
                c.text(g.level.title, 135, 34, 16, SUN, width=154)
                handle = pg.Rect(295, 13, 146, 44)
            self.button(c, handle, "Big board   [F2]", name="guide", accent=True)
            if self.drawer == "tasks" and not sandbox and g.number:
                # F2 and F4 may arrive together, before the dock has finished sliding in.
                self.extent = self.from_extent = 0
            if self.extent == 0:
                if not sandbox and g.number:
                    self.docked_tasks(c, g)
                    self.diagram = self.part_lens.draw(self, g, BOARD)
                self.strip.draw_row(c, g, self)
                return
        self.frame = c.screen.copy()
        if g is app.campaign and g.guide_backdrop:
            self.guide_frame = self.frame
        if not self.panels:
            c.screen.fill(DEEP)
            self.footer(c, g, sandbox)
            self.header(c, g, sandbox)
        dest = self.board_frame()
        if self.panels:
            self.slide_panels(c, dest)
        self.paint_board(c.screen, dest)
        self.regions.append(Region(BOARD, dest))
        if not self.panels:
            if self.drawer and self.contacts.target:
                target = self.contacts.target
                aim = g.view.screen(board.point(target))
                pos = convert(aim, BOARD, dest)
                clip = c.screen.get_clip()
                c.screen.set_clip(dest)
                crosshair(c, pos, round(14 * dest.w / g.view.crop.w), GOLD, self.drawer_at)
                c.screen.set_clip(clip)
                c.box((24, 693, 710, 35), SEA)
                board_buttons.draw(c, RESUME_AIM, "Resume  Esc", hot=RESUME_AIM.collidepoint(self.cursor),
                                   age=-1, picture="back")
                origin = f"From {contact_label(g.pins, g.start)}    ·    " if g.start else ""
                label = "Aim probe at" if g.tips is not None else "Aim at"
                text = f"{origin}{label} {contact_label(g.pins, target)}"
                c.text(text, 200, 699, 16 if font(16).size(text)[0] <= 526 else 14, GOLD, width=526)
            if g.inspected_gate is not None and not self.drawer:
                self.draw_diagram(g, sandbox)
            elif not sandbox:
                self.diagram = self.part_lens.draw(self, g, dest)
            self.draw_drawer(c, g, sandbox)
        self.strip.draw_row(c, g, self)
        self.frame = None
