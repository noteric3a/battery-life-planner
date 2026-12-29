"""Resume Meter Bay by replaying the measurements against the current instrument model."""

import json

from battery_quest.common.wiring import valid_hole
from battery_quest.island.island_progress import save_attempt, write_progress
from battery_quest.meter_bay.bench_lessons import LABS
from battery_quest.meter_bay.bench_session import MODE_NAMES, SCALES, Experiment
from battery_quest.meter_bay.display_voltage import LEVEL as DISPLAY_LEVEL, SCREEN as DISPLAY_SCREEN
from battery_quest.meter_bay.dock_polarity import DockPolarity, LEVEL as DOCK_LEVEL, SCREEN as DOCK_SCREEN
from battery_quest.meter_bay.pedal_resistors import LEVEL as PEDALS_LEVEL, SCREEN as PEDALS_SCREEN
from battery_quest.meter_bay.receiver_calibration import LEVEL as RECEIVER_LEVEL, SCREEN as RECEIVER_SCREEN


TRANSFER_LEVELS = {DOCK_SCREEN: DOCK_LEVEL, DISPLAY_SCREEN: DISPLAY_LEVEL, PEDALS_SCREEN: PEDALS_LEVEL,
                   RECEIVER_SCREEN: RECEIVER_LEVEL}


def restore_probe(value):
    """Restore a tip only if its saved hole belongs to the lab board."""
    if value is None:
        return None
    if not isinstance(value, list) or not valid_hole(value) or value[1] != 0:
        raise ValueError("Invalid probe position")
    return tuple(value)


def _apply(s, row):
    """Validate and replay a saved setup against the current measurement task."""
    if not isinstance(row, dict) or row.keys() != s.initial.keys():
        raise ValueError("Invalid instrument settings")
    for key in ("linked", "powered", "frozen", "tried_hint"):
        if type(row[key]) is not bool:
            raise ValueError("Invalid switch")
    mode, scale, hz = row["mode"], row["scale"], row["frequency"]
    if mode not in MODE_NAMES or (mode == "Scope" and s.number < 16):
        raise ValueError("Unavailable instrument")
    if type(scale) not in (float, int) or scale not in SCALES:
        raise ValueError("Invalid time scale")
    if type(hz) is not int or hz not in ((100, 2000) if s.task.hz else (s.rig.hz,)):
        raise ValueError("Invalid frequency")
    s.red, s.black = restore_probe(row["red"]), restore_probe(row["black"])
    if s.black and (not s.red or s.red == s.black):
        raise ValueError("Invalid pair of probes")
    s.linked, s.powered = row["linked"], row["powered"]
    if s.linked and not s.rig.gap:
        raise ValueError("Missing link")
    s.reconnect()
    s.mode, s.scale, s.frequency = mode, scale, hz
    if s.powered and (mode == "Ω" or (mode == "mA" and s.current_error())):
        raise ValueError("Unsafe meter settings")
    if row["frozen"]:
        if mode != "Scope":
            raise ValueError("Only a scope trace can be frozen")
        s.freeze()
        if not s.frozen:
            raise ValueError("No trace to hold")
    if row["tried_hint"]:
        # The hint was used before this snapshot, even if the probes are now correct.
        s.count_hint()


def restore(number, data):
    """Recompute each reading and the hint cost. Never import scores or display text."""
    s = Experiment(number)
    rows, phase = data["steps"], data["phase"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= len(s.lab.tasks):
        raise ValueError("Invalid reading count")
    if phase not in ("bench", "logged", "question", *TRANSFER_LEVELS):
        raise ValueError("Invalid lab stage")
    for i, row in enumerate(rows):
        _apply(s, row)
        if i + 1 < len(rows) or phase != "bench":
            s.log()
            if not s.logged:
                raise ValueError("Measurement no longer passes")
            if i + 1 < len(rows):
                s.advance()
    if phase == "question" and (not s.lab.question or len(rows) != len(s.lab.tasks)):
        raise ValueError("Question not reached")
    transfer_level = TRANSFER_LEVELS.get(phase)
    if transfer_level and (number != transfer_level or len(rows) != len(s.lab.tasks)):
        raise ValueError("New test not reached")
    if phase == DOCK_SCREEN and DockPolarity.from_record(data.get(DOCK_SCREEN)) is None:
        phase = "logged"  # Keep valid worked readings if the socket record is damaged.
    if phase == "bench" and data.get("checked_pair") is True and s.black:
        s.check_pair()
    if not data.get("completed"):
        if s.saved_signal and data.get("hide_reference") is True:
            s.show_reference = False
        # Keep a retry through Inspect and a relaunch. A choice can never earn a win here.
        tried, question = data.get("last_choice"), s.lab.question
        if (s.logged and question and len(s.history) == len(s.lab.tasks) and type(tried) is int
                and 0 <= tried < len(question.options) and tried != question.answer):
            s.last_choice = tried
            if phase == "question":
                s.message = question.clue
    return s, phase if phase == "question" or phase in TRANSFER_LEVELS else "bench"


def snapshot(s, phase):
    """Capture the previous measurements and the setup at the current bench."""
    record = {"steps": [*s.previous, s.settings()], "phase": phase}
    if phase == "bench" and s.checked_pair:
        record["checked_pair"] = True
    if s.last_choice is not None and phase in ("logged", "question"):
        record["last_choice"] = s.last_choice
    if s.saved_signal and not s.show_reference and not (phase == "bench" and s.logged):
        record["hide_reference"] = True
    return record


class LabDrafts:
    """Keep in-progress and completed measurement setups separately from scores."""

    def __init__(self, path, unlocked):
        """Load replayable drafts and keep unearned labs hidden until unlocked."""
        self.path = path
        self.entries = {}
        self.completed = {}
        self._locked = {}
        self.error = False
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, RecursionError):
            return
        if not isinstance(data, dict):
            return
        # A score write can fail even when the following lab's draft was saved.
        # Validate it like any other attempt but keep it off the map until earned.
        ids = {str(n): n for n in range(1, len(LABS) + 1)}
        for key, record in data.items():
            if key not in ids:
                continue
            number = ids[key]
            try:
                restore(number, record)
            except (KeyError, TypeError, ValueError):
                continue
            if record.get("completed") is True:
                self.completed[number] = record
            else:
                self._locked[number] = record
        self.unlock_through(unlocked)

    def unlock_through(self, current):
        """Reveal saved attempts up to the furthest available lab."""
        for number in tuple(self._locked):
            if number <= current:
                self.entries[number] = self._locked.pop(number)

    def open(self, number):
        """Resume a draft or reopen the saved probes from a completed experiment."""
        record = self.entries.get(number) or self.completed.get(number)
        if record:
            return restore(number, record)
        return Experiment(number), "bench"

    def used_hint(self, number):
        """Check all saved readings before offering a replay with the same hint cost."""
        record = self.entries.get(number) or self.completed.get(number)
        return bool(record) and any(step["tried_hint"] for step in record["steps"])

    def save(self, s, screen, *, field_test=None, tuning=None, audit=None, recorder=None, camera=None,
             cartridge=None, receiver=None, display_job=None, pedal_job=None, dock_job=None):
        """Keep changed attempts and omit untouched instrument settings."""
        if screen == "win":
            return
        followup = screen in ("question", "sensor_check", "filter_tune", "power_audit", "recorder_feed",
                              "cargo_camera", "sensor_cartridge")
        phase = "logged" if s.logged else "bench"
        if followup:
            phase = "question"
        elif screen in TRANSFER_LEVELS:
            phase = screen
        record = snapshot(s, phase)
        if field_test is not None:
            record["field_test"] = field_test
            if screen == "sensor_check":
                record["field_test_open"] = True
        if tuning is not None:
            record["filter_tuning"] = tuning
        if audit is not None:
            record["power_audit"] = audit
        if recorder is not None:
            record["recorder_feed"] = recorder
        if camera is not None:
            record["cargo_camera"] = camera
        if cartridge is not None:
            record["sensor_cartridge"] = cartridge
        if receiver is not None:
            record[RECEIVER_SCREEN] = receiver
        if dock_job is not None:
            record[DOCK_SCREEN] = dock_job
        if display_job is not None:
            record[DISPLAY_SCREEN] = display_job
        if pedal_job is not None:
            record[PEDALS_SCREEN] = pedal_job
        if not (s.previous or s.logged or record["steps"][-1] != s.initial):
            record = None
        save_attempt(self, s.number, record)

    def flush(self):
        """Write completed, visible and locked attempts in the same save."""
        self.error = not write_progress(self.path, {**self.completed, **self._locked, **self.entries})
