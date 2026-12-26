"""High-impedance voltmeter for the island's ideal resistor networks."""

from dataclasses import dataclass
from functools import lru_cache
from math import sin, tau

import numpy as np

from battery_quest.common.wiring import strip
from battery_quest.island.island_circuit import rail_name


@dataclass(frozen=True)
class Probe:
    """Describe the target measurement and whether lead polarity matters."""

    label: str = "M to ground"
    red: str | tuple = "M"
    black: str | tuple = "-"
    action: str = "Restore live meter"
    phase: float | None = None
    either_order: bool = False

    def terminals(self, circuit):
        """Resolve named pins or physical probe contacts to the circuit's two nets."""
        return tuple(
            circuit.nodes.get(p) if isinstance(p, str) else circuit.net(p) for p in (self.red, self.black)
        )

    def accepts(self, circuit, tips):
        """Compare electrical contacts, even when two different nodes read the same voltage."""
        if self.phase is not None or len(tips) != 2:
            return False
        pair = tuple(circuit.net(h) for h in tips)
        target = self.terminals(circuit)
        return pair == target or (self.either_order and pair == target[::-1])


LIVE = Probe()
W_SIGNAL = (0, 2)
# Probe states are independent of placement, jumper route and resistor orientation.
PROBES = {
    22: (LIVE, Probe("M to +5 V", "M", "+", "Move black probe to +5 V")),
    23: (
        LIVE,
        Probe("Wave at its highest", action="Hold at the crest", phase=1),
        Probe("Wave at its lowest", action="Hold at the trough", phase=3),
    ),
    24: (LIVE, Probe("Across 330 Ω", "F1", "F2", "Probe across 330 Ω", either_order=True)),
    25: (LIVE, Probe("Output minus input", "6", "3", "Compare pins 6 and 3", either_order=True)),
}
FINDINGS = {
    22: "With red on M and black on +5 V, you measured 1 V − 5 V = −4 V. The minus sign tells you M is lower.",
    23: "The mixer swings from 1.00 V to 2.33 V. The steady 5 V source lifts the whole wave above ground.",
    24: "Both taps are at 2.50 V. The meter reads 0 V between them, so no current flows through the bridge resistor.",
    25: "The follower makes pin 6 match pin 3. Their difference is 0 V, even with the 10 kΩ load connected.",
}


@dataclass(frozen=True)
class MeterCue:
    """Keep the lab note, target contact and highlighted control in sync."""

    text: str
    pin: str | None = None
    control: str | None = None
    contact: tuple | None = None


def measurement_goal(g):
    """Share the same lab instructions with the checklist and hint overlay."""
    cue = meter_cue(g)
    return cue.text, cue.pin


def meter_cue(g, *, local_supply=None):
    """Guide the next step without covering a wire or moving either probe."""
    if g.circuit.error or g.number not in PROBES:
        return MeterCue(g.level.goal)
    if g.ready:
        if g.moving_tip is not None:
            return MeterCue("Place the probe or choose Cancel move before you finish.", control="Cancel move")
        if g.tips is not None and not g.probes[-1].accepts(g.circuit, g.tips):
            return MeterCue("Task complete. The meter now follows your probes. Explore more holes or choose Finish level.")
        return MeterCue(FINDINGS[g.number])
    target = g.probes[g.measured + 1]
    if target.phase is not None:
        meaning = "highest" if not g.measured else "lowest"
        if g.tips is not None:
            if g.moving_tip is not None:
                return MeterCue("Place the probe or choose Cancel move. Then choose Return to lab meter.",
                                control="Cancel move")
            if g.red_open:
                return MeterCue(open_tip_note(g) + " Choose Clear tips or Return to lab meter.", control="Clear tips")
            if g.open_tips:
                return MeterCue(f"{open_tip_note(g)} Return to lab meter to {target.action.lower()}.")
            return MeterCue(f"Choose Return to lab meter. {target.action} to measure the wave’s {meaning} voltage.")
        arrow = "Up" if not g.measured else "Down"
        return MeterCue(f"Click the gold ring or press {arrow} to {target.action.lower()} and read the {meaning} voltage.")
    if g.tips is None:
        return MeterCue(f"Press V or choose {target.action} above Check circuit. For hand probes, press M.")

    cue = probe_cue(g, target, local_supply)
    if cue.pin and not cue.control:
        page = (cue.contact or g.pins[cue.pin])[1]
        if page != g.page:
            arrow = "<" if page < g.page else ">"
            return MeterCue(f"Use {arrow} to reach board {page + 1}. Your probe positions will stay put.", cue.pin, arrow)
    return cue


def probe_destination(g, pin, local_supply):
    """Describe the gold contact for a named measurement net."""
    if pin == "+" and local_supply:
        return local_supply
    name = "the +5 V rail" if pin == "+" else pin
    return None, f"{name} on board {g.pins[pin][1] + 1}"


def probe_cue(g, target, local_supply=None):
    """Choose a reachable pad or the quickest correction for the current tips."""
    red, black = target.red, target.black
    if len(g.tips) == 2:
        return move_goal(g, target, local_supply)
    first = g.circuit.net(g.tips[0]) if g.tips else None
    if first == g.circuit.nodes[black]:
        if target.either_order:
            red, black = black, red
        elif len(g.tips) == 1:
            page = g.pins[red][1] + 1
            return MeterCue(
                f"Red is on +5 V. Try black on M on board {page}, then use Swap tips to reverse the sign.",
                red,
            )
    if len(g.tips) == 1 and first == g.circuit.nodes[red]:
        contact, place = probe_destination(g, black, local_supply)
        return MeterCue(f"Red is in place. Touch the black probe to {place}.", black, contact=contact)
    if g.tips:
        why = open_tip_note(g) + " " if g.red_open else ""
        return MeterCue(f"{why}Choose Clear tips, then start with red on {red}.", control="Clear tips")
    page = g.pins[red][1] + 1
    choice = f" or {black}" if target.either_order and g.pins[red][1] == g.pins[black][1] else ""
    return MeterCue(
        f"Touch the red probe to {red}{choice} on board {page}. Gold marks a contact you can use.",
        red,
    )


def move_goal(g, target, local_supply=None):
    """Keep a correctly placed tip and mark the other contact, even after Undo."""
    if g.can_log_reading:
        return MeterCue("Both probes are in place. Choose Log reading to record this measurement.", control="Log reading")
    if g.moving_tip is not None and target.accepts(g.circuit, g.tips):
        return MeterCue("Both probes are in place. Choose Cancel move, then Log reading.", control="Cancel move")
    actual = tuple(g.circuit.net(h) for h in g.tips)
    if not target.either_order and actual == target.terminals(g.circuit)[::-1]:
        if g.moving_tip is not None:
            return MeterCue("Opposite sign. Choose Cancel move, then Swap tips.", control="Cancel move")
        return MeterCue("Right contacts, opposite sign. Choose Swap tips to measure M relative to +5 V.", control="Swap tips")
    pair = (target.red, target.black)
    pairs = (pair, pair[::-1]) if target.either_order else (pair,)
    # If neither contact matches the goal, first fix the one causing OPEN.
    first_open = g.open_tips[0] if g.open_tips else 0
    index = g.moving_tip if g.moving_tip is not None else first_open
    order = (0, 1) if g.moving_tip == 0 else (1, 0)
    moves = ((i, pins[i]) for i in order for pins in pairs if actual[1 - i] == g.circuit.nodes[pins[1 - i]])
    index, pin = next(moves, (index, pair[index]))
    color = ("red", "black")[index]
    contact, place = probe_destination(g, pin, local_supply)
    if g.moving_tip == index:
        return MeterCue(f"Click {place} to place the {color} probe. Esc cancels the move.", pin, contact=contact)
    action = f"Move {color}"
    if g.moving_tip is not None:
        fixed = ("Red", "Black")[g.moving_tip]
        return MeterCue(f"{fixed} is already in place. Choose {action} to keep that connection.", control=action)
    why = ""
    if g.manual_reading is None:
        why = open_tip_note(g) + " "
    elif actual[0] == actual[1]:
        why = "Both tips share a connection. Try two different points. "
    return MeterCue(f"{why}Choose {action}, then click {place}.", pin, action, contact)


def open_tip_note(g):
    """Say which contact has no reference without blaming the working probe."""
    if len(g.tips) == 1 or len(g.open_tips) == 1:
        index = 0 if len(g.tips) == 1 else g.open_tips[0]
        color = ("Red", "Black")[index]
        h = g.tips[index]
        if strip(h)[0] == "bus":
            return f"OPEN · {color} has no supply at {rail_name(h)}."
        return f"OPEN · {color} has no path to a source."
    if strip(g.tips[0]) == strip(g.tips[1]):
        return "OPEN · Both tips share a strip with no supply."
    return "OPEN · Neither tip has a path to a source."


def solve(circuit, probe, sources):
    """Solve only the probed network. Other floating parts may still be in the tray.

    Each row balances current at one unknown node. Keeping the steady and
    oscillating terms separate lets the display sweep without solving per frame.
    """
    if probe in sources:
        return sources[probe]
    unknown = {probe: 0}
    queue = [probe]
    for node in queue:
        for m, other in circuit.edges[node]:
            if m.ohms and other not in sources and other not in unknown:
                unknown[other] = len(queue)
                queue.append(other)
    matrix = np.zeros((len(queue), len(queue)))
    rhs = np.zeros((len(queue), 2))
    grounded = False
    for j, node in enumerate(queue):
        for m, other in circuit.edges[node]:
            if not m.ohms or other == node:
                continue
            conductance = 1 / m.ohms
            matrix[j, j] += conductance
            if other in sources:
                grounded = True
                rhs[j] += np.asarray(sources[other]) * conductance
            else:
                matrix[j, unknown[other]] -= conductance
    if not grounded:
        return None
    return tuple(np.linalg.solve(matrix, rhs)[0])


def dc_sources(circuit, levels):
    """Rails, buttons and resolved gate outputs drive the trainer at 0 or 5 V."""
    return {node: (5 * levels[pin], 0) for node, pin in circuit.sources.items() if pin in levels}


def led_branches(circuit, sources):
    """Unknown voltages reach through resistors but stop at ideal voltage sources."""
    pending = [circuit.nodes[p] for part in circuit.parts if part.led for p in part.pins]
    unknown = set()
    while pending:
        node = pending.pop()
        if node in sources or node in unknown:
            continue
        unknown.add(node)
        pending.extend(other for part, other in circuit.edges[node] if part.ohms)
    return unknown


@dataclass(frozen=True)
class Amplifier:
    """Echo station's direct supply and feedback connections, independent of the meter tips."""

    positive: str | None
    negative: str | None
    feedback: tuple[str, ...]
    sensing: bool

    @property
    def paths(self):
        """The two power leads and the loop from output to the minus input."""
        return self.positive == "+", self.negative == "Z", self.feedback == ("2",)

    @property
    def following(self):
        return self.sensing and all(self.paths)

    @classmethod
    def observe(cls, circuit, leads=()):
        """Resolve wiring before the solve, then include the sensed input once readings exist."""
        nodes = circuit.nodes
        if circuit.short or "6" not in nodes:
            return cls(None, None, (), False)

        def supply(pin):
            return next((p for p in ("+", "-", "Z") if nodes.get(p) == nodes[pin]), None)

        feedback = tuple(p for p in ("2", "3") if nodes["6"] == nodes[p])
        # A real 0 V input is connected. A floating input has no reading.
        return cls(supply("7"), supply("4"), feedback, bool(leads) and leads[1] is not None)


def voltage_sources(circuit):
    """Driven analog nodes shared by the meter and the current animation."""
    pins = circuit.nodes
    sources = {
        pins[p]: v for p, v in (("+", (5, 0)), ("-", (0, 0)), ("Z", (-5, 0)), ("W", W_SIGNAL)) if p in pins
    }
    # The last lab models an ideal unity-gain buffer with feedback and both supplies.
    if "6" in pins and all(Amplifier.observe(circuit).paths):
        signal = solve(circuit, pins["3"], sources)
        if signal is not None:
            sources[pins["6"]] = signal
    return sources


@lru_cache(maxsize=1)
def divider_drops(circuit):
    """Read the magnitude across each mounted resistor once per DC wiring change."""
    if circuit.short:
        return {}
    sources = voltage_sources(circuit)
    pairs = {m.pins: tuple(circuit.nodes[p] for p in m.pins) for m in circuit.parts if m.ohms}
    levels = {n: solve(circuit, n, sources) for n in {node for pair in pairs.values() for node in pair}}
    return {pins: abs(levels[a][0] - levels[b][0]) if levels[a] and levels[b] else None
            for pins, (a, b) in pairs.items()}


@lru_cache(maxsize=1)
def tip_to_ground(circuit, tip):
    """Read a single tip for the station without inventing a second probe or scoring it."""
    if not circuit.short:
        return solve(circuit, circuit.net(tip), voltage_sources(circuit))


def joined_taps(circuit):
    """Recognize a wire merging the midpoints of both dividers at M, in either orientation."""
    nodes = circuit.nodes
    if circuit.short or "M" not in nodes or nodes["M"] in (nodes["+"], nodes["-"]):
        return False
    arms = set()
    for part in circuit.parts:
        if part.ohms in (1000, 10000):
            a, b = (nodes[p] for p in part.pins)
            if nodes["M"] in (a, b):
                arms.add((part.ohms, b if a == nodes["M"] else a))
    return arms == {(r, nodes[rail]) for r in (1000, 10000) for rail in ("+", "-")}


def lead_voltages(circuit, probe):
    """Keep both voltages relative to ground, including a working tip next to an open one."""
    red, black = probe.terminals(circuit)
    if circuit.short or (red is None and black is None):
        return ()
    sources = voltage_sources(circuit)
    return tuple(solve(circuit, node, sources) if node is not None else None for node in (red, black))


def difference(leads):
    """Subtract both the DC levels and the wave amplitudes. An open tip is never zero."""
    if leads and None not in leads:
        return tuple(a - b for a, b in zip(*leads))


def meter(circuit, probe=LIVE):
    """Compute the red-minus-black signal, leaving invalid measurements undefined."""
    return difference(lead_voltages(circuit, probe))


def preview_note(circuit, probe, reading):
    """Explain why a plausible meter value on a faulty board earns no check."""
    red, black = probe.terminals(circuit)
    if circuit.short:
        return "The meter cannot read a short. Choose Check circuit to find the conflict."
    if reading is None:
        return "The meter needs two connected tips. Choose Check circuit to find the gap."
    if red == black:
        return "Both tips share one connection. That explains 0 V. Choose Check circuit before logging."
    return "Reading not logged. Choose Check circuit to find the wiring problem."


def volts(reading, time):
    """Sample the reading's DC offset and four-second sinusoidal component."""
    offset, amplitude = reading
    return offset + amplitude * sin(tau * time / 4)


def sample(reading, time, probe=LIVE):
    """Sample the active or held voltage to LCD precision, avoiding negative zero."""
    instant = time if probe.phase is None else probe.phase
    return round(volts(reading, instant), 2) or 0.0


def wave_time(g):
    """The source and meter see the same instant, including a held sample or a circuit check."""
    if g.mode == "flow":
        return g.sample_time % 4
    probe = LIVE if g.tips is not None else g.probes[g.probe_index]
    return g.now % 4 if probe.phase is None else probe.phase


def readout(reading, time, probe=LIVE, *, reduced_motion=False):
    """Format the measured voltage or show a placeholder for an unavailable reading."""
    if reading is None:
        return "— V"
    value = f"{sample(reading, time, probe):.2f} V"
    if reading[1] and probe.phase is None:
        value += "   •   midpoint" if reduced_motion else "   •   slow sweep"
    return value
