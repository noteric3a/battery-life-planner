"""A measurement campaign with its own progress, inside the Signal Island event loop."""

import json
from dataclasses import dataclass
from functools import partial

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE, font
from battery_quest.common.menu_keys import MenuKeys
from battery_quest.common.wiring import strip
from battery_quest.island.guide_buttons import keycap
from battery_quest.island.island_art import FOAM, SUN, center, point_out, wrap
from battery_quest.island.island_board import BOARD, address, point
from battery_quest.island.island_choices import MODIFIERS
from battery_quest.island.island_editor import INPUT_KEYS
from battery_quest.island.island_hint import PAID_HINT
from battery_quest.island.island_map import MapView
from battery_quest.island.island_parts import draw_button_lock
from battery_quest.island.island_progress import record_win, retry_save
from battery_quest.island.island_pulse import spark
from battery_quest.island.island_results import VictoryMenu, choices
from battery_quest.island.island_victory import draw_victory
from battery_quest.meter_bay import (
    bench_keys, cargo_camera, display_voltage, dock_polarity, field_guide_art, filter_tuning, pedal_resistors,
    power_audit, receiver_calibration, recorder_feed, rooftop, sensor_cartridge, sensor_check, triple_t,
)
from battery_quest.meter_bay.bench_board import connected_pads, draw_bench, guide_clearance, pad, probe_target
from battery_quest.meter_bay.bench_cursor import ProbeCursor
from battery_quest.meter_bay.bench_compare import LILAC, REFERENCE, comparison
from battery_quest.meter_bay.bench_demo import MeterDemo
from battery_quest.meter_bay.bench_paths import current_note, resistance_note
from battery_quest.meter_bay.bench_drafts import LabDrafts, restore, snapshot
from battery_quest.meter_bay.bench_instruments import (
    GRID, MODE_KEYS, MODES, POWER_SWITCH, SCOPE_FREEZE, SCOPE_LESS, SCOPE_MORE, SCOPE_SELECT, draw_instrument,
    crowded_trace, mark_voltage, scope_gap, scope_marks, scope_point,
)
from battery_quest.meter_bay.bench_lessons import DMM_LESSONS, LABS, SCOPE_LESSON
from battery_quest.meter_bay.bench_badges import badge
from battery_quest.meter_bay.bench_map import STOPS, draw_bay_map
from battery_quest.meter_bay.bench_motion import MeterMotion
from battery_quest.meter_bay.bench_session import Experiment, shifted_scale
from battery_quest.meter_bay.scope_note import ScopeNote
from battery_quest.meter_bay.rooftop import CYAN, EDGE, NIGHT, PANEL, PINK
from battery_quest.meter_bay.time_window import TimeWindow

CLEAR_TIPS = pg.Rect(18, 620, 128, 40)
SWAP_TIPS = pg.Rect(154, 620, 132, 40)
LINK = pg.Rect(294, 620, 216, 40)
GENERATOR = LINK
MOVE_TIP = {"red": pg.Rect(524, 620, 192, 40), "black": pg.Rect(731, 620, 192, 40)}
LOG_READING = pg.Rect(938, 710, 324, 57)
FIELD_GUIDE = pg.Rect(773, 18, 150, 40)
BACK_TO_BENCH = pg.Rect(899, 67, 306, 77)
BENCH_HINT = pg.Rect(951, 639, 298, 41)
PEAK_BUTTONS = (pg.Rect(199, 681, 74, 29), pg.Rect(278, 681, 74, 29))
MARK_TIME = pg.Rect(357, 681, 126, 29)
POSITIVE_KEYS = (pg.K_PLUS, pg.K_EQUALS, pg.K_KP_PLUS)
NEGATIVE_KEYS = (pg.K_MINUS, pg.K_KP_MINUS)
ENTER_KEYS = (pg.K_RETURN, pg.K_KP_ENTER)
METER_CONTROLS = {
    **MODE_KEYS, **MOVE_TIP, "power": POWER_SWITCH, "link": LINK,
    "clear": CLEAR_TIPS, "swap": SWAP_TIPS, "log": LOG_READING,
}
PROBE_ICONS = {"red": "probe", "black": "probe_black"}
HOLD_FOR_MARKS = "Freeze the trace with Space first. Then use High, Low or Mark time."
NO_PEAKS = "No High or Low rings on this trace. Press M to mark a time or click the wave."


def mark_button(marks):
    """The mark key moves to the first column when there are no peak buttons."""
    return MARK_TIME if marks else MARK_TIME.move(PEAK_BUTTONS[0].x - MARK_TIME.x, 0)


def power_locked(c, rect, title, action):
    """Keep the control available to explain why the supply must be switched off."""
    c.button(rect, title, action, NIGHT, FOAM)
    face = c.button_face(rect)
    draw_button_lock(c.screen, pg.Rect(face.right - 19, face.centery - 7, 12, 15))


def tip_name(rig, h):
    """Prefer the test point's label over the raw hole address on its strip."""
    return next(
        (p.replace("-", "−") for p in "+-" + rig.points if strip(pad(p)) == strip(h)),
        address(h).split(" / ")[-1],
    )


@dataclass(frozen=True)
class LabResume:
    """Distinguish the last accepted value from the contacts still on the bench."""

    progress: str
    latest: str
    current: str
    tips: str
    action: str

    @classmethod
    def from_record(cls, n, record):
        s, screen = restore(n, record)
        progress = f"{len(s.history)}/{len(s.lab.tasks)} logged   •   {s.mode}"
        latest = "Last log   " + s.history[-1] if s.history else ""
        reading = s.read() if screen == "bench" and not s.logged else None
        current = ""
        if reading and reading.value is not None and not reading.error:
            current = ("Held   " if s.frozen else "Live   ") + s.value_label(reading)
        red = tip_name(s.rig, s.red) if s.red else "—"
        black = tip_name(s.rig, s.black) if s.black else "—"
        tips = f"Now   Red {red}    Black {black}" if s.red else "No probes placed"
        if s.frozen and not s.logged:
            tips = f"Frozen   Red {red}    Black {black}"
        field = (sensor_check.SensorCheck.from_record(record.get("field_test"))
                 if n == sensor_check.LEVEL and screen == "question" and record.get("field_test_open") is True
                 else None)
        tuning = (filter_tuning.FilterTuning.from_record(record.get("filter_tuning"))
                  if n == filter_tuning.LEVEL and s.logged else None)
        if screen == "question" and n == power_audit.LEVEL:
            audit = power_audit.PowerAudit.from_record(record.get("power_audit"))
            progress = "Audit the supply"
            latest = "Supply test passed" if audit and audit.ready else "Two readings saved"
            current = tips = ""
            action = "Finish the level." if audit and audit.ready else "Check the feed and both branches."
        elif screen == "question" and n == filter_tuning.LEVEL:
            progress = "Tune the filter"
            latest = "Both signals in range" if tuning and tuning.ready else "Two scope readings saved"
            current = tips = ""
            action = "Finish the level." if tuning and tuning.ready else "Test a pair of parts."
        elif screen == "question" and n == recorder_feed.LEVEL:
            recorder = recorder_feed.RecorderFeed.from_record(record.get("recorder_feed"))
            progress = "Power the recorder"
            latest = f"{len(recorder.logs)}/2 feed ranges logged" if recorder else "Two bench readings saved"
            current = tips = ""
            action = recorder.next_step() if recorder else "Check both feed ranges."
        elif screen == "question" and n == cargo_camera.LEVEL:
            camera = cargo_camera.CargoCamera.from_record(record.get("cargo_camera"))
            progress = "Time the cargo camera"
            latest = "One repeat measured" if camera and camera.measured else f"Scope window   {10 * s.scale:g} ms"
            current = tips = ""
            action = camera.next_step() if camera else "Measure the gap between target flashes."
        elif screen == "question" and n == sensor_cartridge.LEVEL:
            cartridge = sensor_cartridge.SensorCartridge.from_record(record.get("sensor_cartridge"))
            progress = "Match the sensor cartridge"
            latest = "Matching spare installed" if cartridge and cartridge.ready else "Two bench readings saved"
            current = tips = ""
            action = cartridge.next_step() if cartridge else "Measure a spare's resistance."
        elif screen == dock_polarity.SCREEN:
            dock_job = dock_polarity.DockPolarity.from_record(record.get(dock_polarity.SCREEN))
            progress = dock_polarity.ACTION
            latest = f"{dock_job.readings}/2 sockets checked"
            current = tips = ""
            action = dock_job.next_step()
        elif screen == display_voltage.SCREEN:
            display_job = display_voltage.DisplayVoltage.from_record(record.get(display_voltage.SCREEN))
            progress = display_voltage.ACTION
            latest = "Two bench readings saved"
            if display_job and display_job.checked_tips:
                latest = f"Tested {display_voltage.volts(display_job.recorded)}"
            current = tips = ""
            action = display_job.next_step() if display_job else "Test the display input against 0 V."
        elif screen == pedal_resistors.SCREEN:
            job = pedal_resistors.PedalResistors.from_record(record.get(pedal_resistors.SCREEN))
            progress = pedal_resistors.ACTION
            latest = "One bench reading saved"
            current = tips = ""
            action = "Log only the requested resistor."
            if job and job.ready:
                latest = f"Verified the {pedal_resistors.PEDALS[job.job].lower()} resistor"
                action = "Choose Finish level to collect your stars."
        elif screen == receiver_calibration.SCREEN:
            receiver = receiver_calibration.ReceiverCalibration.from_record(record.get(receiver_calibration.SCREEN))
            progress = receiver_calibration.ACTION
            latest = f"{receiver.readings}/2 receiver readings logged" if receiver else "Two bench readings saved"
            if receiver and receiver.tap_part is not None and not receiver.tap_current:
                latest = "Tap needs a new log"
            current = tips = ""
            action = receiver.next_step() if receiver else "Compare the input and tap."
        elif field:
            progress = "Field test"
            latest = "Test recorded" if field.witness else ""
            current = tips = ""
            action = "Finish the level." if field.tagged else "Find the sensor that reads high."
        elif s.last_choice is not None and n not in (
                filter_tuning.LEVEL, power_audit.LEVEL, recorder_feed.LEVEL, cargo_camera.LEVEL,
                sensor_cartridge.LEVEL):
            q = s.lab.question
            action = f"Last try   {q.options[s.last_choice]}   •   {q.prompt}"
        elif screen == "question":
            action = s.lab.question.prompt
        elif s.logged:
            if s.index + 1 < len(s.lab.tasks):
                action = "Choose Next reading. " + s.lab.tasks[s.index + 1].goal
            elif n == filter_tuning.LEVEL:
                action = "Choose Tune the filter to test parts."
            elif n == power_audit.LEVEL:
                action = "Choose Audit the supply to check a new circuit."
            elif n == recorder_feed.LEVEL:
                action = "Choose Power the recorder to check two feeds."
            elif n == cargo_camera.LEVEL:
                current = f"Scope window   {10 * s.scale:g} ms"
                action = "Choose Time the cargo camera to test its trigger."
            elif n == sensor_cartridge.LEVEL:
                action = "Choose Match the sensor cartridge to test replacements."
            elif n == dock_polarity.LEVEL:
                action = "Choose Test the dock sockets to check their wiring."
            elif n == display_voltage.LEVEL:
                action = "Choose Set the display voltage to test a new setup."
            elif n == pedal_resistors.LEVEL:
                action = "Choose Test one pedal resistor to open the service bench."
            elif n == receiver_calibration.LEVEL:
                action = "Choose Calibrate the receiver to test a new divider."
            elif s.lab.question:
                action = "Choose Compare readings to answer the question."
            else:
                action = "Choose Finish level to collect your stars."
        elif s.frozen and (correction := s.guidance(reading)):
            # Resume on the map opens the lab. The scope needs its own action.
            reason = correction.removeprefix("Press Resume first. ")
            action = "At the bench, press Space. " + reason
        elif s.checked_pair:
            action = s.message
        elif reading and reading.error:
            action = s.guidance(reading)
        elif s.black and not s.guidance(reading):
            action = "Choose Log reading to record this measurement."
        elif s.setup_correction() or (s.guided and s.red and not s.black):
            action = s.guidance()
        else:
            action = s.task.goal
        return cls(progress, latest, current, tips, action)


def scope_explanation(reading, saved=None):
    """Let the student work out the high point in the meter-to-scope challenge."""
    offset, amplitude, hz = reading.value, reading.amplitude, reading.frequency
    if not amplitude or not hz:
        return (f"I see a flat line at {offset:.2f} V. The voltage holds steady, so its swing is 0 V.",)
    if saved and not saved.amplitude:
        height = "Vpp measures the full swing from low to high. From the middle to the top is half that."
    else:
        height = (f"I see {mark_voltage(offset - amplitude)} V at the bottom and "
                  f"{mark_voltage(offset + amplitude)} V at the top. Subtract to get Vpp.")
    return height, f"I count {hz:,g} repeats every second. One full repeat takes {1000 / hz:g} ms."


def scores(path):
    """Load consecutive lab scores, stopping at the first missing or invalid rating."""
    try:
        saved = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    result = {}
    for n in range(1, len(LABS) + 1):
        value = saved.get(str(n)) if isinstance(saved, dict) else None
        if type(value) is not int or value not in (1, 2, 3):
            break
        result[n] = value
    return result


class MeterBay:
    """Coordinate the lab map, instrument controls, feedback and results."""

    total = 3 * len(LABS)

    def __init__(self, game):
        """Set up the lab session, saved scores and resumable attempts for this game."""
        self.game = game
        self.c = game.c
        self.path = game.path.with_name("meter-bay.json")
        self.best = scores(self.path)
        self.drafts = LabDrafts(self.path.with_name("meter-drafts.json"), self.current)
        self.last_preview = None
        self.map_view = MapView(STOPS)
        self.focus = self.current
        self.number = None
        self.scope_cursor = self.scope_anchor = None
        self.painted_scope = None
        self.reviewing = None
        self.screen = "bench"
        self.bench_cover = None
        self.sensor = self.tuning = self.audit = self.recorder = self.camera = self.cartridge = self.receiver = None
        self.display_job = self.pedal_job = self.dock_job = None
        self.guide_mode = "V"
        self.pending_dialogue = None
        self.time_window = None
        self.save_error = ""
        self.pending_wins = {}
        self.victory = VictoryMenu(self)
        self.guide_keys = MenuKeys()
        self.note_keys = MenuKeys()
        self.motion = MeterMotion()
        self.aim = ProbeCursor()

    @property
    def current(self):
        """Return the furthest unlocked lab, capped at the end of the course."""
        return min(len(self.best) + 1, len(LABS))

    @property
    def time(self):
        """Use the parent game's clock for lab animations."""
        return self.game.time

    @property
    def hints(self):
        """Return the hint cost accumulated in this experiment."""
        return self.session.hints

    @property
    def rating(self):
        """Deduct hint costs while guaranteeing one star for completing the lab."""
        return max(1, 3 - self.hints)

    def return_link(self):
        """A lost lab takes priority over the ferry back to the story."""
        if self.focus == len(LABS) and self.focus in self.best and self.focus not in self.drafts.entries:
            return None  # The completed route has its own destination and replay buttons.
        if self.focus != self.current:
            return f"Find current level  ·  {self.current}", partial(self.focus_lab, self.current)
        other = next((n for n in reversed(self.drafts.entries) if n != self.focus and n <= self.current), None)
        if other:
            return f"Find saved level {other}", partial(self.focus_lab, other)
        return self.game.island_return()

    def resume_info(self, n):
        """A changed draft replaces its record. Compute the readout once per map selection."""
        saved = self.drafts.entries.get(n)
        if not saved:
            return None
        if not self.last_preview or self.last_preview[0] != n or self.last_preview[1] is not saved:
            self.last_preview = n, saved, LabResume.from_record(n, saved)
        return self.last_preview[2]

    def draw_map(self):
        """Show lab progress and mark attempts that can be resumed."""
        resume = self.drafts.entries.keys()
        draw_bay_map(
            self.c,
            self.map_view,
            LABS,
            self.best,
            self.focus,
            self.current,
            resume,
            self.request_entry,
            self.return_link(),
            self.game.now,
            self.game.draw_destination,
            self.resume_info(self.focus),
            save_pending=self.drafts.error,
        )
        self.map_view.draw_return(self.c, (969, 641, 288, 20), self.focus,
                                  saved=self.focus in resume, pending=self.drafts.error)

    def leave(self):
        """Retry pending saves and return to the Meter Bay map."""
        retry_save(self)
        tip = self.session.moving
        self.aim.clear()
        self.reviewing = self.scope_cursor = self.scope_anchor = None
        self.session.cancel_move()
        if self.screen != "win":
            if self.sensor:
                self.sensor.bench.cancel_move()
            self.save_attempt()
        self.game.mode = "map"
        self.game.visit(3)
        if self.focus == self.number and (tip or self.number in self.drafts.entries or self.drafts.error):
            self.map_view.acknowledge_return(self.focus, f"{tip.title()} probe returned" if tip else "")

    def request_entry(self, n, *, restart=False):
        """Preview a lab using the same entry controls as the story levels."""
        self.game.request_entry(n, bay=True, restart=restart)

    def focus_lab(self, n):
        """Reveal a lab on the map so the player can select its marker."""
        self.focus = n
        self.map_view.reveal(n)
        self.c.targets.clear()

    def choose(self, n, *, restart=False):
        """Open an unlocked lab, retaining the active attempt when reselected."""
        retry_save(self)
        self.focus = n
        self.c.targets.clear()
        if n > self.current:
            return
        self.aim.clear()
        self.reviewing = self.scope_cursor = self.scope_anchor = None
        self.game.world = 3
        self.game.mode = "bay"
        self.game.drawn_mode = None  # A ferry can land without rendering an intermediate screen.
        self.bench_cover = "entry"
        if n == self.number and not restart:
            if self.screen == "win":
                # Repeat the last reading with the same probes and instrument.
                self.screen = "bench"
                del self.session.history[self.session.index :]
                self.session.message = ""
                self.session.show_reference = True
                self.sensor = self.tuning = self.audit = self.recorder = self.camera = self.cartridge = None
                self.receiver = self.display_job = self.pedal_job = self.dock_job = None
            return
        self.number = n
        self.sensor = self.tuning = self.audit = self.recorder = self.camera = self.cartridge = self.receiver = None
        self.display_job = self.pedal_job = self.dock_job = None
        self.note_keys = MenuKeys()
        self.motion = MeterMotion()
        if restart:
            self.session, self.screen = Experiment(n), "bench"
            self.drafts.save(self.session, self.screen)
        else:
            self.session, self.screen = self.drafts.open(n)
            if n == sensor_check.LEVEL and self.session.logged:
                record = self.drafts.entries.get(n, {})
                self.sensor = sensor_check.SensorCheck.from_record(record.get("field_test"))
                if self.sensor and self.screen == "question" and record.get("field_test_open") is True:
                    self.screen = "sensor_check"
            if n == filter_tuning.LEVEL and self.session.logged:
                record = self.drafts.entries.get(n, {})
                self.tuning = filter_tuning.FilterTuning.from_record(record.get("filter_tuning"))
                if self.screen == "question":
                    self.open_filter()
            if n == power_audit.LEVEL and self.session.logged:
                record = self.drafts.entries.get(n, {})
                self.audit = power_audit.PowerAudit.from_record(record.get("power_audit"))
                if self.screen == "question":
                    self.open_power()
            if n == recorder_feed.LEVEL and self.session.logged:
                record = self.drafts.entries.get(n, {})
                self.recorder = recorder_feed.RecorderFeed.from_record(record.get("recorder_feed"))
                if self.screen == "question":
                    self.open_recorder()
            if n == cargo_camera.LEVEL and self.session.logged:
                record = self.drafts.entries.get(n, {})
                self.camera = cargo_camera.CargoCamera.from_record(record.get("cargo_camera"))
                if self.screen == "question":
                    self.open_camera()
            if n == sensor_cartridge.LEVEL and self.session.logged:
                record = self.drafts.entries.get(n, {})
                self.cartridge = sensor_cartridge.SensorCartridge.from_record(record.get("sensor_cartridge"))
                if self.screen == "question":
                    self.open_cartridge()
            if n == dock_polarity.LEVEL and self.session.logged and len(self.session.history) == len(self.session.lab.tasks):
                record = self.drafts.entries.get(n, {})
                self.dock_job = dock_polarity.DockPolarity.from_record(record.get(dock_polarity.SCREEN))
                if self.screen == dock_polarity.SCREEN:
                    self.open_dock_polarity()
            if n == display_voltage.LEVEL and self.session.logged:
                record = self.drafts.entries.get(n, {})
                self.display_job = display_voltage.DisplayVoltage.from_record(record.get(display_voltage.SCREEN))
                if self.screen == display_voltage.SCREEN:
                    self.open_display_voltage()
            if n == pedal_resistors.LEVEL and self.session.logged:
                record = self.drafts.entries.get(n, {})
                self.pedal_job = pedal_resistors.PedalResistors.from_record(record.get(pedal_resistors.SCREEN))
                if self.screen == pedal_resistors.SCREEN:
                    self.open_pedal_resistors()
            if n == receiver_calibration.LEVEL and self.session.logged:
                record = self.drafts.entries.get(n, {})
                self.receiver = receiver_calibration.ReceiverCalibration.from_record(record.get(receiver_calibration.SCREEN))
                if self.screen == receiver_calibration.SCREEN:
                    self.open_receiver()
        self.indication = None
        if restart or n not in self.drafts.entries:
            if self.session.lab.meter_intro:
                self.teach_meter(self.session.task.mode)
            else:
                self.speak("Level briefing", self.session.lab.intro)

    def win(self):
        """Record the completion, start the star reveal and unlock the next draft."""
        self.screen = "win"
        self.victory.start()
        self.focus = self.number
        if self.number < len(LABS):
            self.focus += 1
        record = snapshot(self.session, "bench")
        if self.dock_job and self.dock_job.ready:
            record[dock_polarity.SCREEN] = self.dock_job.capture()
        record_win(self, record)
        self.drafts.unlock_through(self.current)

    def next_action(self):
        """Choose the main button and callback for this stage of the experiment."""
        s = self.session
        if self.aim.target and s.next_tip:
            return "Place " + s.next_tip, self.drop_probe
        if not s.logged:
            return "Log reading", self.log
        if s.index + 1 < len(s.lab.tasks):
            return "Next reading  >", s.advance
        if self.number == filter_tuning.LEVEL:
            return "Tune the filter  >", self.open_filter
        if self.number == power_audit.LEVEL:
            return "Audit the supply  >", self.open_power
        if self.number == recorder_feed.LEVEL:
            return "Power the recorder  >", self.open_recorder
        if self.number == cargo_camera.LEVEL:
            return "Time the cargo camera  >", self.open_camera
        if self.number == sensor_cartridge.LEVEL:
            return "Match the sensor cartridge  >", self.open_cartridge
        if self.number == dock_polarity.LEVEL:
            return dock_polarity.ACTION + "  >", self.open_dock_polarity
        if self.number == display_voltage.LEVEL:
            return display_voltage.ACTION + "  >", self.open_display_voltage
        if self.number == pedal_resistors.LEVEL:
            return pedal_resistors.ACTION + "  >", self.open_pedal_resistors
        if self.number == receiver_calibration.LEVEL:
            return receiver_calibration.ACTION + "  >", self.open_receiver
        if s.lab.question:
            return "Compare readings  >", self.ask
        return "Finish level  >", self.win

    @property
    def aim_icon(self):
        return PROBE_ICONS.get(self.session.next_tip) if self.aim.target else None

    def log(self):
        """Explain the recorded reading or flag a misplaced probe for another try."""
        s = self.session
        if s.logged:
            return
        s.log()
        self.indication = None
        if s.logged:
            reading = s.read() if s.mode == "Scope" else None
            details = scope_explanation(reading, s.saved_signal) if reading else ()
            note = ScopeNote.record(s, reading) if reading else None
            self.speak("Reading logged", *details, s.task.takeaway, note=note)
            return
        if s.moving or not s.black or s.mode != s.task.mode or s.matches(s.task.pair):
            return
        if s.setup_correction():
            return
        if s.halfway_upper_span:
            return
        # Keep the introductory cue for the requested pair. A reversed scope can
        # also use a different signal, and swapping is still the first correction.
        reversed_pair = s.matches(s.task.pair[::-1])
        if (s.scope_reversed and not reversed_pair) or (reversed_pair and (s.saved_signal or not s.guided)):
            return
        reading = s.read()
        if s.mode == "Ω" or (s.mode == "V" and not reading.error and not s.guided):
            step = reading.fault_tip or s.probe_adjustment()
            if step == "clear":
                return
            suspect = s.red if step == "red" else s.black
        elif reading.fault_tip:
            suspect = s.red if reading.fault_tip == "red" else s.black
        elif s.mode == "mA":
            # A reversed pair needs the swap control, not a marker on one probe.
            step = s.current_step()
            if step not in MOVE_TIP:
                return
            suspect = s.red if step == "red" else s.black
        elif s.scope_ground_misplaced:
            suspect = s.black
        else:
            suspect = s.black if s.net(s.red) == s.net(s.task.pair[0]) else s.red
        self.indication = (point(suspect), self.time, s.message)

    def ask(self):
        """Open the comparison question after measurements are recorded."""
        self.reviewing = self.scope_cursor = self.scope_anchor = None
        self.screen = "question"
        self.game.drawn_mode = None  # The bench can still occupy the displayed frame.
        self.session.message = self.session.lab.question.clue if self.last_choice is not None else ""

    @property
    def last_choice(self):
        """The last incorrect answer belongs to the full notebook, even during Inspect."""
        return self.session.last_choice

    @property
    def show_reference(self):
        """Use the same reference setting when the player returns to a lab."""
        return self.session.show_reference

    @property
    def displayed(self):
        """The notebook can show an earlier setup without replacing the active attempt."""
        return self.reviewing or self.session

    def review(self, index=None):
        """Rebuild a read-only observation from the probes and settings used to log it."""
        s = self.session
        if not s.logged:
            return
        if self.screen in ("question", "filter_tune", "power_audit", "recorder_feed", "cargo_camera",
                           "sensor_cartridge", display_voltage.SCREEN, dock_polarity.SCREEN, pedal_resistors.SCREEN,
                           receiver_calibration.SCREEN):
            self.bench_cover = "question"
            self.game.drawn_mode = None
        self.reviewing = self.scope_cursor = self.scope_anchor = None
        if index is not None and 0 <= index < len(s.previous):
            data = {"steps": s.previous[:index + 1], "phase": "logged"}
            self.reviewing, _ = restore(s.number, data)
        self.screen = "bench"
        s.message = ""

    def answer(self, i):
        """Finish on a correct choice or show the question's clue for a retry."""
        question = self.session.lab.question
        self.c.press((336 + 304 * i, 420))
        if question.answer == i:
            self.session.last_choice = None
            if self.number == sensor_check.LEVEL:
                if self.sensor is None:
                    self.sensor = sensor_check.SensorCheck()
                self.sensor.drawn = None
                self.screen = "sensor_check"
                self.game.drawn_mode = None
                self.c.targets.clear()
            else:
                self.win()
            return
        self.session.last_choice = i
        self.session.message = question.clue
        self.speak("Try again", question.clue)

    def open_filter(self):
        """Keep the worked traces in the notebook while testing a separate filter."""
        if not (self.session.logged and len(self.session.history) == len(self.session.lab.tasks)):
            return
        if self.tuning is None:
            self.tuning = filter_tuning.FilterTuning()
        self.session.last_choice = None
        self.session.message = ""
        self.reviewing = self.scope_cursor = self.scope_anchor = None
        self.screen = "filter_tune"
        self.game.drawn_mode = None
        self.tuning.drawn = None
        self.c.targets.clear()

    def finish_filter(self):
        if self.screen == "filter_tune" and self.tuning.ready:
            self.win()
            self.c.targets.clear()

    def open_power(self):
        """Keep the worked measurements while auditing a separate supply."""
        if not (self.session.logged and len(self.session.history) == len(self.session.lab.tasks)):
            return
        if self.audit is None:
            self.audit = power_audit.PowerAudit()
        self.session.last_choice = None
        self.session.message = ""
        self.reviewing = self.scope_cursor = self.scope_anchor = None
        self.screen = "power_audit"
        self.game.drawn_mode = None
        self.audit.drawn = None
        self.c.targets.clear()

    def finish_power(self):
        """Award the score once the audited circuit is ready and the player signs off."""
        if self.screen == "power_audit" and self.audit.ready:
            self.win()
            self.c.targets.clear()

    def open_recorder(self):
        """Carry the worked readings into the separate recorder power check."""
        if not (self.session.logged and len(self.session.history) == len(self.session.lab.tasks)):
            return
        if self.recorder is None:
            self.recorder = recorder_feed.RecorderFeed()
        self.session.last_choice = None
        self.session.message = ""
        self.reviewing = self.scope_cursor = self.scope_anchor = None
        self.screen = "recorder_feed"
        self.game.drawn_mode = None
        self.recorder.drawn = None
        self.c.targets.clear()

    def finish_recorder(self):
        if self.screen == "recorder_feed" and self.recorder.ready:
            self.win()
            self.c.targets.clear()

    def open_camera(self):
        """Keep the worked scope trace available while testing the camera's trigger."""
        if not self.session.logged:
            return
        if self.camera is None:
            self.camera = cargo_camera.CargoCamera()
        self.session.last_choice = None
        self.session.message = ""
        self.reviewing = self.scope_cursor = self.scope_anchor = None
        self.screen = "cargo_camera"
        self.game.drawn_mode = None
        self.camera.drawn = None
        self.c.targets.clear()

    def finish_camera(self):
        if self.screen == "cargo_camera" and self.camera.ready:
            self.win()
            self.c.targets.clear()

    def open_cartridge(self):
        """Keep the worked resistance readings while testing replacement parts."""
        if not (self.session.logged and len(self.session.history) == len(self.session.lab.tasks)):
            return
        if self.cartridge is None:
            self.cartridge = sensor_cartridge.SensorCartridge()
        self.session.last_choice = None
        self.session.message = ""
        self.reviewing = self.scope_cursor = self.scope_anchor = None
        self.screen = "sensor_cartridge"
        self.game.drawn_mode = None
        self.cartridge.drawn = None
        self.c.targets.clear()

    def finish_cartridge(self):
        if self.screen == "sensor_cartridge" and self.cartridge.ready:
            self.win()
            self.c.targets.clear()

    def open_dock_polarity(self):
        """Keep the two worked readings while checking independently wired sockets."""
        s = self.session
        if self.number != dock_polarity.LEVEL or not s.logged or len(s.history) != len(s.lab.tasks):
            return
        if self.dock_job is None:
            self.dock_job = dock_polarity.DockPolarity()
        s.message = ""
        self.reviewing = None
        self.screen = dock_polarity.SCREEN
        self.game.drawn_mode = None
        self.dock_job.drawn = None
        self.c.targets.clear()

    def open_display_voltage(self):
        """Keep the two worked readings available while setting up a different divider."""
        if self.number != display_voltage.LEVEL or len(self.session.history) != len(self.session.lab.tasks):
            return
        if self.display_job is None:
            self.display_job = display_voltage.DisplayVoltage()
        self.session.message = ""
        self.reviewing = None
        self.screen = display_voltage.SCREEN
        self.game.drawn_mode = None
        self.display_job.drawn = None
        self.c.targets.clear()

    def finish_display_voltage(self):
        if self.screen == display_voltage.SCREEN and self.display_job.ready:
            self.win()
            self.c.targets.clear()

    def open_pedal_resistors(self):
        """Keep the shared resistance reading while testing one part on a separate bench."""
        if self.number != pedal_resistors.LEVEL or not self.session.logged:
            return
        if self.pedal_job is None:
            self.pedal_job = pedal_resistors.PedalResistors()
        self.session.message = ""
        self.reviewing = None
        self.screen = pedal_resistors.SCREEN
        self.game.drawn_mode = None
        self.pedal_job.drawn = None
        self.c.targets.clear()

    def finish_pedal_resistors(self):
        if self.screen == pedal_resistors.SCREEN and self.pedal_job.ready:
            self.win()
            self.c.targets.clear()

    def open_receiver(self):
        """Leave the two worked traces available while calibrating a separate divider."""
        if self.number != receiver_calibration.LEVEL or len(self.session.history) != len(self.session.lab.tasks):
            return
        if self.receiver is None:
            self.receiver = receiver_calibration.ReceiverCalibration()
        self.session.message = ""
        self.reviewing = self.scope_cursor = self.scope_anchor = None
        self.screen = receiver_calibration.SCREEN
        self.game.drawn_mode = None
        self.receiver.drawn = None
        self.c.targets.clear()

    def finish_receiver(self):
        if self.screen == receiver_calibration.SCREEN and self.receiver.ready:
            self.win()
            self.c.targets.clear()

    def finish_sensor(self):
        """Sign off on a recorded diagnosis through the visible Finish action."""
        if self.screen == "sensor_check" and self.sensor.tagged:
            self.win()
            self.c.targets.clear()

    def save_attempt(self):
        """Store a separate field-test setup, keeping the original notebook unchanged."""
        field = self.sensor.capture() if self.sensor else None
        filter_job = self.tuning.capture() if self.tuning else None
        supply_job = self.audit.capture() if self.audit else None
        recorder = self.recorder.capture() if self.recorder else None
        camera = self.camera.capture() if self.camera else None
        cartridge = self.cartridge.capture() if self.cartridge else None
        receiver = self.receiver.capture() if self.receiver else None
        display_job = self.display_job.capture() if self.display_job else None
        pedal_job = self.pedal_job.capture() if self.pedal_job else None
        self.drafts.save(self.session, self.screen, field_test=field, tuning=filter_job,
                         audit=supply_job, recorder=recorder, camera=camera, cartridge=cartridge, receiver=receiver,
                         display_job=display_job, pedal_job=pedal_job,
                         dock_job=self.dock_job.capture() if self.dock_job else None)

    def guide(self):
        """Read the guide without putting down a probe or changing a measurement."""
        if self.screen == "bench":
            self.guide_mode = self.displayed.mode
            self.guide_keys = MenuKeys()
            self.motion.guide_at = self.c.animation_time
            self.screen = "guide"
        else:
            self.screen = "bench"
            self.motion.returning = True
            self.bench_cover = "guide"
        self.game.pointer = (-1, -1)
        self.game.drawn_mode = None
        self.c.targets.clear()

    def guide_tabs(self):
        """Use identical labels, order and targets for the mouse and keyboard."""
        modes = [("V", "Voltage"), ("Ω", "Resistance"), ("mA", "Current")]
        if self.number >= 16:
            modes.append(("Scope", "Scope"))
        width = 864 // len(modes)
        return {mode: (name, pg.Rect(324 + i * width, 164, width - 14, 86))
                for i, (mode, name) in enumerate(modes)}

    def guide_key(self, key, backwards):
        tabs = self.guide_tabs()
        if key in (pg.K_LEFT, pg.K_RIGHT, pg.K_TAB):
            step = -1 if key == pg.K_LEFT or backwards else 1
            index = (tuple(tabs).index(self.guide_mode) + step) % len(tabs)
            self.guide_mode = tuple(tabs)[index]
            self.guide_keys.press(self.c, pg.K_LEFT if step < 0 else pg.K_RIGHT)
        elif key in (*ENTER_KEYS, pg.K_SPACE) and self.game.drawn_mode == "bay":
            self.c.press(tabs[self.guide_mode][1].center)
            self.teach_meter(self.guide_mode)

    def tap_key(self, key):
        """Share keyboard handling. The original pointer event already owns the autosave."""
        self._handle_event(pg.event.Event(pg.KEYDOWN, key=key, mod=0))

    @property
    def note_row(self):
        return bench_keys.row(self)

    def hint_caption(self, reading=None):
        """Match the price to the live measurement, including repeats and valid readings."""
        s = self.session
        if not s.guidance(reading):
            return "Reading help   •   Free"
        if s.tried_hint:
            return "Repeat hint   •   Free"
        return PAID_HINT if s.hints < 2 else "Get a hint   •   Free"

    def hint(self, caption):
        """Ask the experiment for the next step and present it through the guide."""
        # The probes may have changed since the free button was drawn.
        if self.session.logged or caption != self.hint_caption():
            return
        s = self.session
        s.hint()
        self.indication = None
        window = TimeWindow.current(s, s.read()) if s.task.scale else None
        if window and window.scale != window.target:
            self.speak("Hint", s.message, window.clue, note=window)
        else:
            self.speak("Hint", s.message)

    def teach_meter(self, mode):
        """Let Triple T introduce or replay the selected instrument guide."""
        self.guide_mode = mode
        title, pages = ("Oscilloscope", SCOPE_LESSON) if mode == "Scope" else ("DMM", DMM_LESSONS[mode])
        self.speak(title, *pages, illustration=MeterDemo(mode))

    def speak(self, title, *lines, illustration=None, note=None):
        """Queue dialogue so the guide appears over the freshly drawn bench or notes."""
        self.pending_dialogue = title, lines, illustration, note

    def onward(self):
        """Open the next lab preview or return to the map after the last experiment."""
        if self.number == len(LABS):
            self.leave()
        else:
            self.request_entry(self.number + 1)

    def toggle_reference(self):
        """Change the view only. Keep the stored observation and the current probe pair."""
        s = self.displayed
        if comparison(s, s.read()):
            self.session.show_reference = not self.show_reference

    @property
    def held_scope(self):
        """Allow measurements on the selected trace, including an earlier log."""
        s = self.displayed
        return s.mode == "Scope" and (s.frozen or s.logged)

    def scope_view(self):
        """Identify the trace that gives a graph position its sample value."""
        if self.held_scope:
            s = self.displayed
            return s, s.index, s.red, s.black, s.powered, s.linked, s.frequency, s.scale

    def select_peak(self, index):
        """Use the exact turning point for both the arrow keys and the bench buttons."""
        if self.held_scope:
            s = self.displayed
            if marks := scope_marks(s.read(), s.scale):
                self.scope_cursor = marks[index].pos
                if s.blocked_edit:
                    s.message = ""

    def mark_time(self, pos=None):
        """Fix one sample on the held trace. The next hover still reads the cursor."""
        if not self.held_scope:
            return False
        s = self.displayed
        reading = s.read()
        marks = scope_marks(reading, s.scale)
        sample = scope_point(reading, s.scale, pos or self.scope_cursor or self.game.pointer, marks)
        if pos is not None and sample is None:
            return False
        if s.blocked_edit or s.message == NO_PEAKS:
            s.message = ""
        if self.scope_anchor and (pos is None or self.scope_anchor.pos[0] == sample.pos[0]):
            self.scope_anchor = self.scope_cursor = None
        elif sample:
            self.scope_anchor = sample
        else:
            # Start at the first high ring, or at time zero on a partial or crowded trace.
            self.scope_anchor = marks[0] if marks else scope_point(reading, s.scale, GRID.midleft, ())
        return True

    def toggle_aim(self):
        """Aim a new probe or adjust one side of a pair without lifting the other."""
        s = self.session
        if self.aim.target:
            self.aim.clear()
            s.cancel_move()
            self.game.pointer = (-1, -1)
            return
        if not s.probes_free:
            s.can_move()
            return
        if s.blocked_edit:
            s.message = ""
        if s.black and not s.moving:
            s.move_tip("black" if self.probe_recovery() == MOVE_TIP["black"] else "red")
        self.aim.start(s, self.game.pointer)
        self.c.press(MOVE_TIP[s.next_tip].center)

    def drop_probe(self):
        """Commit the visible socket only. A rejected contact keeps the cursor."""
        h, s = self.aim.target, self.session
        if h and s.next_tip:
            self.place_probe(h)

    def place_probe(self, h):
        """Both keys and clicks point to the same rejected contact."""
        s = self.session
        before = s.red, s.black
        s.probe(h)
        if before == (s.red, s.black) and s.message and not s.logged:
            self.motion.reject(self.c, point(h))
        elif self.aim.target:
            if s.next_tip:
                self.aim.start(s)
            else:
                self.aim.clear()
                self.game.pointer = (-1, -1)
        elif s.red and not s.black:
            self.motion.parked = s.red

    def reveal_instrument(self, key):
        """Only bring the scope into view for a shortcut that can actually use it."""
        s = self.displayed
        if key == pg.K_r:
            return s.mode == "Scope" and bool(comparison(s, s.read()))
        if self.held_scope and key in (pg.K_UP, pg.K_DOWN, pg.K_m):
            return True
        if s.logged:
            return s.mode == "Scope" and len(self.session.history) > 1 and key in (pg.K_LEFT, pg.K_RIGHT)
        if s.moving:
            return False
        if key == pg.K_SPACE:
            return s.mode == "Scope"
        if s.frozen:
            return False
        if INPUT_KEYS.get(key) == 3:
            return self.number >= 16 and not (s.mode == "mA" and s.powered)
        if s.mode != "Scope":
            return False
        if step := bench_keys.SCALE_STEPS.get(key):
            return shifted_scale(s.scale, step) != s.scale
        return key in (pg.K_m, pg.K_UP, pg.K_DOWN)

    def bench_key(self, key, backwards=False):
        """Use the real test points and instrument actions, even between two redraws."""
        s = self.session
        cap = pg.K_PLUS if key in POSITIVE_KEYS else pg.K_MINUS if key in NEGATIVE_KEYS else key
        scale_step = bench_keys.SCALE_STEPS.get(key) if s.mode == "Scope" else None
        if not scale_step or s.logged or self.aim.target:
            self.note_keys.press(self.c, cap)

        def press(rect, action, *args):
            self.c.press(rect.center)
            action(*args)

        if key == pg.K_w:
            self.toggle_aim()
            return
        if self.aim.target and self.aim.navigate(s.rig, key, backwards):
            if s.blocked_edit:
                s.message = ""
            return
        if key in ENTER_KEYS:
            if self.game.drawn_mode == "bay":
                press(LOG_READING, self.next_action()[1])
            return
        shown = self.displayed
        if key == pg.K_r and comparison(shown, shown.read()):
            press(REFERENCE, self.toggle_reference)
            return
        if shown.mode == "Scope" and key in (pg.K_m, pg.K_UP, pg.K_DOWN):
            reading = shown.read()
            if (key != pg.K_m and reading and not reading.error and not reading.amplitude
                    and not shown.move_pending()):
                # A flat trace has no peaks. Keep the probe or Resume correction visible.
                shown.message = shown.guidance(reading) or "The voltage is steady. There are no peaks."
                return
            if self.held_scope:
                marks = scope_marks(reading, shown.scale)
                if key == pg.K_m:
                    press(mark_button(marks), self.mark_time)
                elif marks:
                    index = int(key == pg.K_DOWN)
                    press(PEAK_BUTTONS[index], self.select_peak, index)
                else:
                    shown.message = NO_PEAKS
            elif not s.move_pending():
                if reading and not reading.error:
                    s.message = HOLD_FOR_MARKS
                else:
                    s.message = reading.error if reading else "Place both probes before marking a wave."
            return
        if s.logged:
            if len(s.history) > 1 and key in (pg.K_LEFT, pg.K_RIGHT):
                self.review((shown.index + (1 if key == pg.K_RIGHT else -1)) % len(s.history))
            return
        if key in POSITIVE_KEYS or key in NEGATIVE_KEYS:
            name = "+" if key in POSITIVE_KEYS else "-"
        else:
            name = next((name for name in s.rig.points if key == ord(name.lower())), None)
        if name:
            h = pad(name)
            self.place_probe(h)
            self.c.press(point(h))
        elif key == pg.K_TAB and s.movable_pair:
            move_black = s.moving == "red" or (not s.moving and self.probe_recovery() == MOVE_TIP["black"])
            color = "black" if move_black else "red"
            press(MOVE_TIP[color], s.move_tip, color)
        elif key == pg.K_p:
            press(POWER_SWITCH, s.power)
        elif key == pg.K_TAB and s.frozen:
            s.can_move()
        elif key == pg.K_s:
            press(SWAP_TIPS, s.swap)
        elif key == pg.K_BACKSPACE:
            if not s.move_pending():
                self.aim.clear()
                press(CLEAR_TIPS, s.clear)
        elif key == pg.K_l and s.rig.gap:
            press(LINK, s.link)
        elif key == pg.K_g and s.task.hz:
            press(GENERATOR, s.generator)
        elif INPUT_KEYS.get(key) == 3 and self.number >= 16:
            press(SCOPE_SELECT, s.select, "V" if s.mode == "Scope" else "Scope")
        elif s.mode == "Scope":
            if key == pg.K_SPACE:
                press(SCOPE_FREEZE, s.freeze)
            elif scale_step and s.cycle_scale(scale_step):
                self.note_keys.press(self.c, key)
                self.c.press((SCOPE_LESS if scale_step < 0 else SCOPE_MORE).center)
        elif key in INPUT_KEYS and INPUT_KEYS[key] < len(MODES):
            mode = tuple(MODES)[INPUT_KEYS[key]]
            press(MODE_KEYS[mode], s.select, mode)

    def blocks_unseen_bench(self, event):
        """Keep input with the entry, guide or notebook until the bench is visible."""
        if (not self.bench_cover or self.screen != "bench"
                or self.game.entry or self.game.travel or self.game.hint_visit):
            return False
        if event.type == pg.KEYDOWN:
            if self.bench_cover in ("question", "guide"):
                return True
            if event.key in (pg.K_ESCAPE, pg.K_F1, pg.K_F2, pg.K_F4, pg.K_F10):
                return False
            return not (self.session.logged and event.key in (pg.K_LEFT, pg.K_RIGHT))
        return event.type in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP, pg.MOUSEWHEEL)

    def event(self, event):
        """Dispatch input and save unfinished work after key presses or clicks."""
        if self.pending_dialogue:
            return  # Wait for the visit to capture the updated screen.
        if self.blocks_unseen_bench(event):
            return
        if self.screen == "sensor_check":
            self.sensor.event(self, event)
        elif self.screen == "filter_tune":
            self.tuning.event(self, event)
        elif self.screen == "power_audit":
            self.audit.event(self, event)
        elif self.screen == "recorder_feed":
            self.recorder.event(self, event)
        elif self.screen == "cargo_camera":
            self.camera.event(self, event)
        elif self.screen == "sensor_cartridge":
            self.cartridge.event(self, event)
        elif self.screen == dock_polarity.SCREEN:
            self.dock_job.event(self, event)
        elif self.screen == display_voltage.SCREEN:
            self.display_job.event(self, event)
        elif self.screen == pedal_resistors.SCREEN:
            self.pedal_job.event(self, event)
        elif self.screen == receiver_calibration.SCREEN:
            self.receiver.event(self, event)
        else:
            self._handle_event(event)
        if not self.session.next_tip:
            self.aim.clear()
        if self.screen == "bench" and not self.held_scope:
            self.scope_anchor = self.scope_cursor = None
        if self.game.mode == "bay" and self.screen != "win" and event.type in (pg.KEYDOWN, pg.MOUSEBUTTONDOWN):
            self.save_attempt()

    def _handle_event(self, event):
        """Route keyboard and pointer input to the current lab screen."""
        if event.type in (pg.WINDOWLEAVE, pg.WINDOWFOCUSLOST):
            self.aim.clear()
            self.game.pointer = (-1, -1)
            return
        if event.type == pg.MOUSEMOTION and self.screen == "bench" and self.game.drawn_mode != "bay":
            # The guide can still be visible, with no matching bench projection yet.
            return
        scope_pointer = False
        if event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN):
            self.game.pointer = event.pos
            if event.type == pg.MOUSEMOTION and self.screen == "guide" and self.game.drawn_mode == "bay":
                for mode, (_, rect) in self.guide_tabs().items():
                    if rect.collidepoint(event.pos):
                        self.guide_mode = mode
                        break
            if self.screen == "bench" and BOARD.collidepoint(event.pos):
                self.aim.clear()
                # The player is positioning the probe again. A past settings
                # warning must never hide the hole name or an occupied tip.
                if self.session.moving and self.session.blocked_edit:
                    self.session.message = ""
            # Moving off the graph to read the gap, toggle Ref or visit the guide
            # must not discard the second point of a held comparison.
            x, y = event.pos
            scope_pointer = (self.screen == "bench" and self.painted_scope is not None
                             and self.painted_scope == self.scope_view())
            if scope_pointer and GRID.left <= x <= GRID.right and GRID.top <= y <= GRID.bottom:
                if self.displayed.blocked_edit or self.displayed.message == NO_PEAKS:
                    self.displayed.message = ""
                self.scope_cursor = event.pos if self.scope_anchor and event.type == pg.MOUSEMOTION else None
        if event.type == pg.KEYDOWN:
            if self.screen == "win":
                self.victory.key(event)
                return
            mods = getattr(event, "mod", 0) & MODIFIERS
            shift_key = ((self.screen == "bench" and event.key in POSITIVE_KEYS)
                         or (event.key == pg.K_TAB and (self.screen == "guide" or self.aim.target)))
            if getattr(event, "repeat", False) or (mods and (not shift_key or mods & ~pg.KMOD_SHIFT)):
                return
            if event.key == pg.K_ESCAPE:
                if self.screen == "bench" and self.aim.target:
                    self.toggle_aim()
                elif self.screen == "bench" and self.session.moving:
                    self.session.cancel_move()
                elif self.screen == "guide":
                    self.guide()
                elif self.screen == "question":
                    self.review()
                else:
                    self.leave()
            elif self.screen in ("bench", "guide") and event.key == pg.K_F1:
                self.guide()
            elif self.screen == "guide":
                self.guide_key(event.key, bool(mods & pg.KMOD_SHIFT))
            elif self.screen == "question" and self.game.drawn_mode == "bay" and event.key in INPUT_KEYS:
                i = INPUT_KEYS[event.key]
                if i < len(self.session.lab.question.options):
                    self.answer(i)
            elif self.screen == "bench":
                self.bench_key(event.key, bool(mods & pg.KMOD_SHIFT))
            self.c.targets.clear()
            return
        if event.type != pg.MOUSEBUTTONDOWN:
            return
        if scope_pointer and event.button == 1 and self.mark_time(event.pos):
            return
        if self.screen == "bench" and BOARD.collidepoint(event.pos):
            s = self.session
            if event.button == 3:
                if s.moving:
                    s.cancel_move()
                else:
                    s.clear()
            elif event.button == 1:
                h, note = probe_target(s.rig, event.pos)
                if h:
                    self.place_probe(h)
                elif s.moving or s.can_move():
                    s.message = note
                    self.motion.reject(self.c, event.pos)
        elif event.button == 1:
            if self.screen == "bench" and (CLEAR_TIPS.collidepoint(event.pos) or
                    (self.session.movable_pair and any(r.collidepoint(event.pos) for r in MOVE_TIP.values()))):
                self.aim.clear()
            self.c.hit(event.pos)
            self.c.targets.clear()

    def draw(self, before_panel=None):
        """Render the current lab screen and its active controls."""
        self.painted_scope = None
        if self.screen == "win":
            self.draw_win()
            return
        if self.screen == "sensor_check":
            self.sensor.draw(self)
            return
        if self.screen == "filter_tune":
            self.tuning.draw(self)
            return
        if self.screen == "power_audit":
            self.audit.draw(self)
            return
        if self.screen == "recorder_feed":
            self.recorder.draw(self)
            return
        if self.screen == "cargo_camera":
            self.camera.draw(self)
            return
        if self.screen == "sensor_cartridge":
            self.cartridge.draw(self)
            return
        if self.screen == dock_polarity.SCREEN:
            self.dock_job.draw(self)
            return
        if self.screen == display_voltage.SCREEN:
            self.display_job.draw(self)
            return
        if self.screen == pedal_resistors.SCREEN:
            self.pedal_job.draw(self)
            return
        if self.screen == receiver_calibration.SCREEN:
            self.receiver.draw(self)
            return
        if self.screen in ("guide", "question"):
            if self.screen == "guide":
                self.draw_guide()
            else:
                self.draw_question()
        else:
            self.draw_measurement()
            if self.game.entry is None:
                self.bench_cover = None
        if self.pending_dialogue:
            title, lines, illustration, note = self.pending_dialogue
            # Capture the freshly logged reading in the player's chosen layout.
            # The interactive instrument lesson still needs the full dial or scope.
            wide = self.screen == "bench" and not illustration and before_panel and before_panel(self)
            self.game.show_hint(title, lines)
            visit = self.game.hint_visit
            visit.wide = bool(wide)
            visit.illustration = illustration
            visit.reading_note = note
            self.pending_dialogue = None
            self.motion.returning = True
            visit.draw()

    def draw_measurement(self):
        """Draw the live board and instruments underneath any pending dialogue."""
        c, s = self.c, self.displayed
        reading = s.read()
        self.motion.watch(c, s, anchor=self.scope_anchor, cursor=self.scope_cursor)
        self.time_window = TimeWindow.current(s, reading)
        self.painted_scope = self.scope_view()
        self.bench_goal = s.task.goal
        if self.number == 16 and s.frozen and not s.logged and not s.guidance(reading):
            self.bench_goal = "Trace held. Choose Log reading to save it."
        c.board_buttons = True
        c.screen.fill(NIGHT)
        c.box((18, 66, 905, 2), EDGE)
        c.box((18, 66, 99, 2), PINK)
        c.box((FIELD_GUIDE.x, 66, FIELD_GUIDE.w, 2), CYAN)
        c.button((18, 18, 99, 40), "< Map", self.leave)
        board_text.show(c, (137, 18, 248, 40), f"METER BAY · LEVEL {self.number:02}/{len(LABS)}", CYAN, 19)
        c.screen.blit(badge(self.number), (400, 18))
        c.text(s.lab.title, 451, 25, 20, SUN, True)
        c.button(FIELD_GUIDE, "Field guide F1", self.guide, picture="book")
        c.box((18, 78, 905, 70), PANEL, EDGE)
        if self.time_window:
            center(c, f"{s.index + 1}/{len(s.lab.tasks)}", (59, 113), 16, MINT, True)
            c.box((99, 93, 2, 40), EDGE)
        else:
            center(c, f"{s.index + 1} / {len(s.lab.tasks)}", (80, 113), 16, MINT, True)
            c.box((137, 93, 2, 40), EDGE)
        if s.logged:
            title = s.lab.question.labels[s.index] if s.lab.question else MODES.get(s.mode, "Oscilloscope")
            c.text(f"Recorded   ·   {title}", 158, 86, 17, MINT)
            positions = f"Red on {tip_name(s.rig, s.red)}   ·   Black on {tip_name(s.rig, s.black)}"
            c.text(f"{positions}     /     {s.history[s.index]}", 158, 115, 17, WHITE)
        else:
            width = 747
            if s.previous:
                # Keep the last observation alongside the new goal even if the live leads move.
                width = 496
                last = s.previous[-1]
                red = tip_name(s.rig, tuple(last["red"]))
                black = tip_name(s.rig, tuple(last["black"]))
                c.box((670, 90, 2, 46), EDGE)
                c.text("Saved", 690, 89, 15, MINT)
                c.text(f"Red {red}", 751, 89, 15, "#ffaba0")
                c.text(f"Black {black}", 828, 89, 15, FOAM)
                c.text(s.history[-1], 690, 113, 18, WHITE)
            if self.time_window:
                self.time_window.header(c, (110, 81, width + 56, 64), self.motion)
            else:
                height = 25 if font(18).size(self.bench_goal)[0] <= width else 54
                wrap(c, self.bench_goal, (158, 113 - height // 2, width, height), 18)
        pair = comparison(s, reading)
        reference = pair if self.show_reference else None
        target = self.aim.target or bench_keys.hovered_pad(self)
        hover = point(target) if target else self.game.pointer
        legend = draw_bench(c, s, reading, s.next_pad(), hover, self.game.now, motion=self.motion,
                            keyboard=bool(self.aim.target))
        if not self.aim.target and self.indication and self.indication[2] == s.message:
            target, start, _ = self.indication
            point_out(c, target, self.time - start, self.game.pointer, gesture=triple_t.point_at,
                      clearance=guide_clearance(s))
        draw_instrument(
            c,
            s.mode,
            reading,
            self.game.now,
            powered=s.powered,
            scope_unlocked=self.number >= 16,
            scale=s.scale,
            frozen=s.frozen,
            logged=s.logged,
            pointer=self.scope_cursor or self.game.pointer,
            current_step=s.current_step(),
            select_mode=s.select,
            toggle_power=s.power,
            cycle_scale=s.cycle_scale,
            toggle_freeze=s.freeze,
            reference=reference,
            anchor=self.scope_anchor,
            knob=self.motion.knob,
            moving=bool(s.moving),
        )
        self.motion.instrument(c, s)
        if pair:
            colors = (LILAC, INK) if reference else (NIGHT, LILAC)
            c.button(REFERENCE, "Ref [R]", self.toggle_reference, *colors)
        self.draw_controls(reading)
        self.coach(reading, legend, pair)
        self.motion.notes(c, s)

    def draw_controls(self, reading=None):
        """Offer probe and supply controls or the logged reading, plus the next action."""
        c, s = self.c, self.session
        if s.logged:
            c.box((18, 620, 905, 42), PANEL, EDGE)
            if len(s.history) == 1:
                c.text("RECORDED", 35, 632, 15, MINT, True)
                c.text(f"1.   {s.history[0]}", 196, 631, 17, WHITE)
            else:
                bench_keys.review(self)
                for i, value in enumerate(s.history):
                    colors = (MINT, INK) if i == self.displayed.index else (TILE, WHITE)
                    c.button((187 + 370 * i, 623, 360, 33), f"{i + 1}.   {value}", partial(self.review, i), *colors)
        else:
            paused = bool(s.pause_reason)
            if s.mode == "mA" and s.powered:
                power_locked(c, CLEAR_TIPS, "Clear tips", s.clear)
                power_locked(c, SWAP_TIPS, "Swap tips", s.swap)
            else:
                # Clear is a deliberate release of a lifted tip, but never of a held trace.
                c.button(CLEAR_TIPS, "Clear tips", s.clear, picture="pause" if s.frozen else None,
                         muted=s.frozen or not (s.red or self.aim.target))
                c.button(SWAP_TIPS, "Swap tips" if paused else "Swap tips S", s.swap,
                         picture="pause" if paused else "swap", muted=paused or not s.black)
            if s.rig.gap:
                link = "Open link" if s.linked else "Close link"
                pair = " to ".join(s.rig.gap.replace("-", "−"))
                if paused:
                    c.button(LINK, f"{link}  {pair}", s.link, picture="pause", muted=True)
                elif s.powered:
                    power_locked(c, LINK, f"{link}  {pair}", s.link)
                else:
                    colors = (GOLD, INK) if s.setup_step()[0] == "link" else (TILE, WHITE)
                    c.button(LINK, f"{link}  {pair}  [L]", s.link, *colors)
            if s.task.hz:
                label = f"Generator  {s.frequency:,} Hz"
                c.button(GENERATOR, label if paused else label + "  [G]", s.generator, GOLD, INK,
                         picture="pause" if paused else None, muted=paused)

            if s.movable_pair:
                for color, tip, tint in (("red", s.red, "#ffaba0"), ("black", s.black, FOAM)):
                    selected = s.moving == color
                    caption = "Cancel move" if selected else f"Move {color}   ·   {tip_name(s.rig, tip)}"
                    c.button(
                        MOVE_TIP[color],
                        caption,
                        partial(s.move_tip, color),
                        MINT if selected else TILE,
                        INK if selected else tint,
                        picture=PROBE_ICONS[color],
                    )
            else:
                for color, tip, tint in (("red", s.red, "#ff9284"), ("black", s.black, FOAM)):
                    rect = MOVE_TIP[color]
                    if s.next_tip == color:
                        label = "Cancel  [Esc]" if self.aim.target else f"Aim {color}  [W]"
                        c.button(rect, label, self.toggle_aim, TILE, tint, active=bool(self.aim.target),
                                 picture=PROBE_ICONS[color])
                    else:
                        c.text(color.title(), rect.x + 9, 631, 16, tint)
                        c.text(tip_name(s.rig, tip) if tip else "Place next", rect.x + 69, 631, 16, WHITE)
        c.box((938, 591, 324, 105), PANEL, EDGE)
        count = "1 hint used" if self.hints == 1 else f"{self.hints} hints used"
        center(c, count, (1100, 615), 16, WHITE)
        if not s.logged:
            caption = self.hint_caption(reading)
            colors = (GOLD, INK) if caption == PAID_HINT else (PANEL, MINT)
            c.button(BENCH_HINT, caption, partial(self.hint, caption), *colors)
        else:
            center(c, "Reading logged", (1100, 658), 18, MINT, True)
        caption, action = self.next_action()
        c.button(LOG_READING, f"{caption}    [Enter]", action, MINT, INK,
                 picture="pause" if self.log_paused else self.aim_icon, muted=self.log_paused)

    @property
    def log_paused(self):
        """Enter still places a keyboard-aimed probe even during a move."""
        return bool(self.session.moving and not self.aim.target)

    def draw_observations(self):
        """Pair each measurement with its meaning and a way to see the original setup."""
        c, s = self.c, self.session
        width = 440 if len(s.history) == 2 else 894
        for i, (label, value) in enumerate(zip(s.lab.question.labels, s.history, strict=True)):
            rect = pg.Rect(193 + 454 * i, 227, width, 81)
            c.game_button(rect, "", partial(self.review, i), NIGHT)
            face = c.button_face(rect)
            board_text.show(c, (face.x + 16, face.y + 7, width - 140, 29), label, FOAM, 19)
            board_text.show(c, (face.x + 16, face.y + 36, width - 140, 31), value, WHITE, 21)
            board_text.show(c, (face.right - 118, face.y, 102, 77), "Inspect  >", MINT, 18, centered=True)

    def show_probe_keys(self, marks):
        """Show the physically labeled points, without giving away the required pair."""
        c = self.c
        if self.held_scope:
            for i, mark in enumerate(marks):
                rect = PEAK_BUTTONS[i]
                color = CYAN if i else GOLD
                selected = mark.hit(self.scope_cursor or self.game.pointer)
                ink = INK if selected else color
                c.button(rect, "", partial(self.select_peak, i), color if selected else TILE)
                face = c.button_face(rect)
                center(c, mark.name, (face.centerx + 9, face.centery), 15, ink)
                x, y, dy = face.x + 13, face.centery, 1 if i else -1
                pg.draw.line(c.screen, ink, (x, y - 6 * dy), (x, y + 6 * dy), 2)
                pg.draw.lines(c.screen, ink, False, ((x - 5, y), (x, y + 6 * dy), (x + 5, y)), 2)
            c.button(mark_button(marks), "Clear mark [M]" if self.scope_anchor else "Mark time [M]", self.mark_time)
            return
        bench_keys.notes(self)

    def coach(self, reading, legend, pair=None):
        """Keep bench instructions and measurement notes available during play."""
        c, s = self.c, self.displayed
        marks = scope_marks(reading, s.scale) if s.mode == "Scope" and (s.logged or s.frozen) else ()
        gap = ""
        c.box((18, 676, 905, 92), PANEL, EDGE)
        c.text("BENCH NOTES", 35, 688, 14, FOAM, True)
        if self.drafts.error:
            c.text("Autosave failed. Keep the game open to preserve this level.", 345, 687, 16, GOLD)
        else:
            self.show_probe_keys(marks)
            if self.scope_anchor:
                sample = scope_point(reading, s.scale, self.scope_cursor or self.game.pointer, marks)
                gap = scope_gap(self.scope_anchor, sample, reading)
                center(c, gap, (699, 697), 16, GOLD)
            elif legend:
                color, label = legend
                image = font(15).render(label, True, color)
                rect = image.get_rect(midright=(897, 697))
                c.screen.blit(spark(color, 6), (rect.left - 36, 678))
                c.screen.blit(image, rect)
        focus = self.probe_recovery()
        text, color = s.lab.intro, WHITE
        if s.red and not s.black:
            text = s.probe_prompt()
        if reading and not reading.error:
            if s.frozen:
                text = "Trace is frozen. I can log it right here. Press Resume if you need to adjust the scope."
            elif s.mode == "V":
                volts = round(reading.value, 2)
                if focus == SWAP_TIPS:
                    text = (s.guidance(reading) if s.halfway_upper_span else
                            f"I read {volts:.2f} V. The tips are reversed for this task. Choose Swap tips to flip the sign.")
                    color = GOLD
                elif volts:
                    direction = "higher" if volts > 0 else "lower"
                    text = f"I read red {abs(volts):.2f} V {direction} than black. Press Log reading to check the pair."
                else:
                    text = "I read 0.00 V. My tips show no voltage difference. Press Log reading to check the pair."
            elif s.mode == "Ω":
                text = resistance_note(s, reading)
            elif s.mode == "mA":
                text = current_note(s.rig)
                if focus == POWER_SWITCH:
                    text, color = s.guidance(reading), GOLD
            else:
                text = "One volt per square up the screen. I use ms/div to set the time across it."
            if pair:
                text = pair.note() if self.show_reference else "Press R to compare with the saved reading."
                if s.frozen:
                    text += " Choose Log reading or Resume."
            if (
                s.task.scale and s.mode == "Scope" and reading.amplitude
                and not (s.logged or s.moving) and s.matches(s.task.pair)
            ):
                if s.frozen:
                    focus = SCOPE_FREEZE if s.guidance(reading) else LOG_READING
                elif s.task.hz and s.frequency != s.task.hz:
                    text, focus = s.guidance(reading), GENERATOR
                else:
                    text, focus = s.timebase_note(reading), SCOPE_FREEZE
                    if s.scale != s.task.scale:
                        focus = SCOPE_MORE if s.scale < s.task.scale else SCOPE_LESS
                    elif pair and self.show_reference:
                        text = f"The dashed lines mark the {pair.saved.frequency:g} Hz high and low. " + text
        if s.previous and s.task.mode == "mA" and (s.mode != "mA" or not s.red):
            text = f"Last reading  {s.history[-1]}.  {s.guidance()}"
        elif correction := s.setup_correction():
            text, color = correction, GOLD
        elif s.mode == "mA" and not s.red:
            text = "Find the dashed gap. Put red on the side nearer + and black at the other end."
        elif reading and reading.error:
            text, color = reading.error, GOLD
        elif s.previous and (
            not s.red or s.settings() == {**s.previous[-1], "frozen": False, "tried_hint": False}
        ):
            text = s.lab.tasks[s.index - 1].takeaway
        if (s.mode != "mA" and s.black and focus in MOVE_TIP.values()
                and not reading.error and (s.guided or s.filter_input or s.saved_signal)):
            color = GOLD
            text = s.move_help("red" if focus == MOVE_TIP["red"] else "black")
        if s.frozen and not s.logged and (correction := s.guidance(reading)):
            text, color, focus = correction, GOLD, SCOPE_FREEZE
        if s.moving:
            fixed = "black" if s.moving == "red" else "red"
            text, color = (
                f"I’m keeping {fixed} parked. Move {s.moving} to a new hole. Right-click or press Esc to cancel.",
                WHITE,
            )
            if self.motion.landing:
                _, hole = self.motion.landing
                label = tip_name(s.rig, hole)
                if hole == getattr(s, fixed):
                    text, color = f"That hole holds {fixed}. Move {s.moving} to a different hole.", GOLD
                else:
                    kept = tip_name(s.rig, getattr(s, fixed))
                    text = f"Move {s.moving} to {label}. {fixed.title()} stays on {kept}. Click to place or press Esc to cancel."
        if s.checked_pair and not s.moving and not s.message:
            text, color = s.guidance(reading), GOLD
        if s.message and not (s.moving and self.motion.landing):
            text, color = s.message, SUN
        # A short or open loop explains what went wrong. Also name the control
        # that keeps a valid contact in place if only one tip needs to move.
        if reading and reading.error and text == reading.error and s.mode == "mA":
            if focus == CLEAR_TIPS:
                text += " Choose Clear tips to reposition both probes."
            elif focus in MOVE_TIP.values():
                tip = "red" if focus == MOVE_TIP["red"] else "black"
                text += f" Choose Move {tip}."
        if s.logged:
            text, color = s.task.logged_takeaway, MINT
            if self.last_choice is not None:
                q = self.session.lab.question
                text, color = f"Last try   {q.options[self.last_choice]}   •   {q.clue}", SUN
            elif self.reviewing:
                text = "This is the earlier setup. Select the other reading to compare. Both measurements are saved."
        elif self.number == 16 and not s.moving and not focus:
            instruction, focus = self.first_scope_step()
            if not s.message:
                text, color = instruction, WHITE
        # The scope already shows the selected voltage. Keep a quiz clue beside the gap.
        if marks and self.last_choice is None and not s.message and (s.logged or not s.guidance(reading)):
            if any(m.hit(self.scope_cursor or self.game.pointer) for m in marks):
                high, low = (mark_voltage(m.volts) for m in marks)
                text = f"High {high} V minus low {low} V gives {2 * reading.amplitude:.2f} V peak to peak."
                if not s.logged:
                    text += " Choose Log reading."
            elif self.scope_anchor:
                text = "Move along the wave or choose High or Low. The gap stays visible when you leave the graph."
            elif not s.logged:
                text = "I can log it right here. Try High, Mark time, then Low to measure half a cycle."
        if self.aim.target:
            if focus == CLEAR_TIPS and not s.black:
                text, color = s.probe_prompt(), GOLD
            else:
                focus = LOG_READING
                text, color = self.aim_note(s, self.aim.target)
        elif self.motion.landing and not s.message and not focus and not s.setup_correction():
            tip, target = self.motion.landing
            if target == s.red and tip == "black":
                text, color = "That hole holds red. Choose a different hole for black.", GOLD
            elif not connected_pads(s, target):
                text, color = "This strip reaches no test point. Look for a round pad or a connected hole.", GOLD
        if s.message == NO_PEAKS:
            text, color, focus = s.message, SUN, mark_button(marks)
            self.motion.recover(c, focus)
        elif s.blocked_edit or s.message == HOLD_FOR_MARKS:
            # Point to the way out, even if a pending tip has its own landing preview.
            text, color = s.message, SUN
            focus = MOVE_TIP[s.moving] if s.moving else SCOPE_FREEZE
            self.motion.recover(c, focus)
        elif s.checked_pair and s.scope_ground_misplaced and focus in (SWAP_TIPS, MOVE_TIP["black"]):
            self.motion.recover(c, focus)
        elif (s.mode == "mA" and not s.powered and reading and reading.error
              and s.message.startswith(reading.error)
              and (focus == CLEAR_TIPS or focus in MOVE_TIP.values())):
            self.motion.recover(c, focus)
        if focus:
            pg.draw.rect(c.screen, GOLD, focus.inflate(6, 6), 2, border_radius=4)
        self.bench_note = text, color
        compact, compact_color = text, color
        self.compact_instrument_focus = s.mode == "Scope" and focus in (SCOPE_LESS, SCOPE_MORE, SCOPE_FREEZE)
        if (self.time_window and s.scale != s.task.scale
                and (not s.message or s.blocked_edit or s.message == s.guidance(reading))):
            compact = self.time_window.shortcut
        elif text.startswith("Press Resume first. "):
            compact = text.replace("Press Resume first. ", "Press Space or open Scope [F2] and choose Resume. ", 1)
        elif gap and not s.message and self.last_choice is None and (s.logged or not s.guidance(reading)):
            compact, compact_color = f"{gap}. Open Scope [F2] to inspect.", GOLD
        elif focus in (MODE_KEYS["Ω"], MODE_KEYS["mA"]) and not s.message:
            self.compact_instrument_focus = True
            if focus == MODE_KEYS["Ω"]:
                compact = "Open Meter [F2] and choose Ω, or press 2."
            else:
                compact = "The link is open. Open Meter [F2] and choose mA, or press 3."
                if s.previous:
                    compact = f"Last reading {s.history[-1]}. {compact}"
        elif self.number == 16 and not s.message:
            if focus == SCOPE_SELECT and s.mode != "Scope":
                compact = "Open Meter [F2] and choose Scope, or press 4."
            elif focus == SCOPE_FREEZE and not s.frozen:
                compact = "Open Scope [F2] to see the trace, then choose Freeze. Or press Space."
        self.compact_bench_note = compact, compact_color
        if self.time_window and c.small_window:
            board_text.show(c, (35, 713, 867, 51), text, color, 26, rows=2)
        else:
            wrap(c, text, (35, 711, 867, 51), 17, color)

    def aim_note(self, s, target):
        """Describe the target, independently of the live measurement and task solution."""
        tip = s.next_tip
        fixed = "black" if tip == "red" else "red"
        if target == getattr(s, fixed):
            return f"That hole holds {fixed}. Use arrows or Tab to choose another hole for {tip}. Esc cancels.", GOLD
        if target == getattr(s, tip):
            return f"{tip.title()} is here. Arrows move one hole. Tab jumps to a pad. Enter places the tip. Esc cancels.", WHITE
        pads = connected_pads(s, target)
        names = " and ".join(name.replace("-", "−") for name in pads if pad(name)[3] != target[3]
                             or name not in "+-")
        where = address(target).split(" / ")[-1]
        label = f"{where} rail" if pads else f"{where} is unused"
        if names:
            label = f"{where} connects to {names}"
        return (f"{label}. Arrows move. Tab jumps. Enter places {tip}. Esc cancels.",
                WHITE if pads else GOLD)

    def probe_recovery(self):
        """Point at the next usable control without revealing unearned probe targets."""
        s = self.session
        if s.logged or s.frozen or s.moving:
            return None
        action, _ = s.setup_step()
        if action:
            if action == "Scope" or (s.mode == "Scope" and action == "V"):
                return SCOPE_SELECT
            return METER_CONTROLS[action]
        if s.scope_reversed:
            return SWAP_TIPS
        if s.scope_ground_misplaced:
            return MOVE_TIP["black"]
        if action := s.current_step():
            return METER_CONTROLS[action]
        if s.checked_pair and not s.matches(s.task.pair):
            # Before Log, only guided tasks reveal which probe to adjust.
            reading = s.read()
            step = reading.fault_tip or s.probe_adjustment()
            return METER_CONTROLS.get(step)
        return METER_CONTROLS.get(s.probe_step())

    def first_scope_step(self):
        """Coach the next real control or probe placement during the first trace."""
        s = self.session
        if s.mode != "Scope":
            return "I start by choosing Scope on the instrument.", SCOPE_SELECT
        if not s.powered:
            return "I switch on the circuit supply so there's a signal to see.", POWER_SWITCH
        if not s.red:
            return "I place the red tip on A to pick up the signal.", None
        if not s.black:
            return "I place the black tip on the blue − rail for the 0 V reference.", None
        if not s.matches(s.task.pair):
            if s.frozen:
                return "Press Resume before moving a tip. I need red on signal A and black on the blue − rail.", SCOPE_FREEZE
            return "I need red on signal A and black on the blue − rail. I can move one tip at a time.", None
        if crowded_trace(s.read(), s.scale):
            if s.frozen:
                return ("High and low are below the wave. Log reading now, or press Resume and use < to see the rings "
                        "next time you freeze."), LOG_READING
            return "Use < to fit five cycles or fewer. Freeze will then mark the high and low points with rings.", SCOPE_LESS
        if not s.frozen:
            return "I can hover along the trace to read time and volts. I press Freeze when I'm ready to log it.", SCOPE_FREEZE
        return "I have a frozen trace. I choose Log reading to record the swing and frequency.", LOG_READING

    def draw_guide(self):
        """The selected demo is independent of the active or reviewed instrument."""
        c, s = self.c, self.displayed
        rooftop.frame(c, (42, 25, 1196, 734), 667, 75)
        c.text("FIELD GUIDE", 76, 57, 30, SUN, True)
        c.game_button(BACK_TO_BENCH, "", self.guide, MINT)
        face = c.button_face(BACK_TO_BENCH)
        center(c, "Back to bench", (face.centerx - 32, face.centery - 2), 27, INK)
        cap = keycap("F1")
        c.screen.blit(cap, cap.get_rect(center=(face.right - 48, face.centery - 2)))
        c.text("Hover or use the arrows to preview. Click a demo to try it.", 77, 104, 26, WHITE)
        rooftop.window(c, (74, 154, 225, 98), self.game.now)
        if not self.pending_dialogue:
            triple_t.portrait(c, 180, 250, 92, self.game.now, pointing=True)
        tabs = self.guide_tabs()
        for mode, (name, rect) in tabs.items():
            selected = mode == self.guide_mode
            c.game_button(rect, "", partial(self.teach_meter, mode), CYAN if selected else TILE)
            field_guide_art.tab(c, c.button_face(rect), mode, name, selected)
        current = tabs[self.guide_mode][1].centerx
        slide = c.menu.motion(c, "field guide", current)
        x = round(slide.value(c.animation_time))
        for i in range(4):
            c.box((x - 4 * i - 2, 263 - 3 * i, 8 * i + 4, 3), GOLD)
        age = -1 if c.reduced_motion else c.animation_time - slide.start
        field_guide_art.preview(c, self.guide_mode, age)
        contacts = tuple(tip_name(s.rig, tip) if tip else "Free" for tip in (s.red, s.black))
        field_guide_art.bench(self, contacts)
        bench_keys.guide(self)

    def draw_question(self):
        """Present the comparison choices alongside the recorded measurements."""
        c, s = self.c, self.session
        q = s.lab.question
        rooftop.frame(c, (150, 144, 980, 484), 1087, 191)
        c.text("LEVEL NOTES", 192, 180, 22, SUN, True)
        c.game_button((706, 171, 213, 40), "Review reading [Esc]", self.review, picture="back")
        self.draw_observations()
        center(c, q.prompt, (640, 346), 21, WHITE)
        for i, option in enumerate(q.options):
            tried = self.last_choice == i
            choose = partial(self.answer, i)
            x = 336 + 304 * i
            c.game_button((x - 19, 360, 38, 31), str(i + 1), choose, GOLD if tried else TILE,
                          INK if tried else WHITE)
            if tried:
                board_text.show(c, (x + 26, 360, 108, 31), "Last try", SUN, 18)
            rect = pg.Rect(x - 143, 393, 286, 54)
            c.game_button(rect, "", choose, "#ffa58f" if tried else MINT)
            # Retain unit case (ms and mA) and the decimal point in every answer.
            board_text.show(c, c.button_face(rect).move(0, -1), option, INK, 23, centered=True)
        rooftop.window(c, (193, 474, 194, 120), self.game.now)
        if not self.pending_dialogue:
            triple_t.portrait(c, 290, 585, 100, self.game.now, pointing=True)
        wrap(
            c,
            s.message
            or "Choose a reading to see its probes and meter again. Try an answer when you’re ready. Retries cost no stars.",
            (410, 500, 646, 91),
            19,
            SUN if s.message else WHITE,
        )

    def victory_buttons(self):
        """After the last experiment, lead back to the completed lab map."""
        final = self.number == len(LABS)
        label = "Finish Meter Bay" if final else f"Level {self.number + 1}"
        return choices(self, self.leave, label, self.onward, finish=final, restart=True)

    def draw_win(self):
        """Animate the earned stars and offer the next unlocked destination."""
        n, s = self.number, self.session
        notes = {
            2: "Both dock sockets checked. The sign tells us which way each socket is wired.",
            4: "The display input matches its target.",
            5: "Next we’ll switch off the supply and measure resistance.",
            8: "Now we know the reading belongs to one pedal.",
            10: "Let’s power down, then put the meter in the current path.",
            15: "The scope is ready! Let’s follow a signal over time.",
            17: "The camera takes one photo per target flash.",
            18: "The recorder stays powered. Next, let’s follow a signal through a splitter.",
            19: "The receiver has the swing it needs. The signal keeps its timing.",
            20: "I’d sign off on that filter. That’s every level in Meter Bay.",
        }
        note = notes.get(n, "I’ve got the readings I needed. Good work.")
        if self.hints:
            note = "Choose Start over to try for three stars without hints."
        readings = len(s.history)
        if self.dock_job:
            readings += self.dock_job.readings
        if self.audit:
            readings += len(self.audit.receipts)
        if self.recorder:
            readings += len(self.recorder.logs)
        if self.camera and self.camera.measured:
            readings += 1
        if self.cartridge:
            readings += self.cartridge.accepted_readings
        if self.display_job and self.display_job.ready:
            readings += 1
        if self.pedal_job and self.pedal_job.ready:
            readings += 1
        if self.receiver:
            readings += self.receiver.readings
        draw_victory(
            self,
            f"Level {n}  /  {s.lab.title}",
            note,
            readings=readings,
            guide=triple_t.NAME,
        )
        self.victory.draw(self.game.pointer)
