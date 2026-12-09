"""Resume Meter Bay by replaying the measurements against the current instrument model."""

import json

from battery_quest.common.wiring import valid_hole
from battery_quest.island.island_progress import write_progress
from battery_quest.meter_bay.bench_lessons import LABS
from battery_quest.meter_bay.bench_session import MODE_NAMES, SCALES, Experiment


def _probe(value):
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
    s.red, s.black = _probe(row["red"]), _probe(row["black"])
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
    if phase not in ("bench", "logged", "question"):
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
    return s, "question" if phase == "question" else "bench"


class LabDrafts:
    """Store unfinished measurement sessions separately from earned scores."""

    def __init__(self, path, unlocked):
        """Load replayable drafts and keep unearned labs hidden until unlocked."""
        self.path = path
        self.entries = {}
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
        for number in range(1, len(LABS) + 1):
            if str(number) not in data:
                continue
            record = data[str(number)]
            try:
                restore(number, record)
            except (KeyError, TypeError, ValueError):
                continue
            self._locked[number] = record
        self.unlock_through(unlocked)

    def unlock_through(self, current):
        """Reveal saved attempts up to the furthest available lab."""
        for number in tuple(self._locked):
            if number <= current:
                self.entries[number] = self._locked.pop(number)

    def open(self, number):
        """Resume the saved phase or start a fresh experiment at the bench."""
        if number in self.entries:
            return restore(number, self.entries[number])
        return Experiment(number), "bench"

    def save(self, s, screen):
        """Keep changed attempts and discard drafts for finished or untouched labs."""
        record = None
        current = s.settings()
        if screen != "win" and (s.previous or s.logged or current != s.initial):
            phase = "question" if screen == "question" else "logged" if s.logged else "bench"
            record = {"steps": [*s.previous, current], "phase": phase}
        if self.entries.get(s.number) == record and not self.error:
            return
        if record:
            self.entries[s.number] = record
        else:
            self.entries.pop(s.number, None)
        self.flush()

    def flush(self):
        """Write visible and locked drafts together and remember failed writes."""
        self.error = not write_progress(self.path, {**self._locked, **self.entries})
