"""A real crossed feed and a comparison using the player's currently tested row."""

from dataclasses import replace
from random import choice
from typing import NamedTuple

from battery_quest.common.wiring import strip
from battery_quest.island.island_labs import MOORING_REPAIR


STOP = 29
ROPE_SIGNALS = ("A", "B")
START_NOTE = "The ramp can lower with a rope loose. Compare it with the warning."


def starter(lesson, *, crossed=True):
    """Install the harness and report the rope the crew already tied."""
    repair = MOORING_REPAIR
    rope = choice(ROPE_SIGNALS) if crossed else None
    if rope:
        repair = replace(repair, jumpers=f"{repair.jumpers}, {rope} N1")
    return repair.wires(lesson), rope


class Reading(NamedTuple):
    warning: int
    ramp_input: int
    wire: tuple
    loose: tuple

    @property
    def agrees(self):
        return self.warning == self.ramp_input

    @property
    def summary(self):
        """Put the pin names and the two real observations beside the next action."""
        values = f"Warning P {self.warning} · Ramp input N1 {self.ramp_input}."
        action = "They agree here. Try another rope setting." if self.agrees else "They disagree. Trace the marked lead."
        return f"{values} {action}"


def trace(circuit, row):
    """Recognize a single misrouted lead with two otherwise working indicators."""
    if row is None or not circuit.failed_cases or circuit.short or circuit.bare_leds:
        return None
    node = circuit.nodes.get("N1")
    if node is None or circuit.signal_source(node) not in ROPE_SIGNALS:
        return None
    for tested in circuit.rows:
        warning = tested.levels.get("P")
        signal = tested.levels.get("N1")
        if warning is None or signal is None:
            return None
        if tested.target != f"{warning}{1 - warning}" or tested.actual != f"{warning}{1 - signal}":
            return None
    receiver = strip(circuit.pins["N1"])
    feeds = [(wire, h) for wire in circuit.wires for h, other in (wire, wire[::-1])
             if strip(other) == receiver and strip(h) != receiver]
    if len(feeds) == 1:
        return Reading(row.levels["P"], row.levels["N1"], *feeds[0])
