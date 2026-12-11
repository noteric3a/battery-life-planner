"""High-impedance voltmeter for the island's ideal resistor networks."""

from dataclasses import dataclass
from math import sin, tau

import numpy as np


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


def measurement_goal(g):
    """Return the next available action and an optional pin to mark on the board."""
    if g.circuit.error or g.number not in PROBES:
        return g.level.goal, None
    if g.ready:
        return FINDINGS[g.number], None
    target = g.probes[g.measured + 1]
    if target.phase is not None:
        meaning = "highest" if not g.measured else "lowest"
        if g.tips is not None:
            return (
                f"Choose Return to lab meter. {target.action} to measure the wave’s {meaning} voltage.",
                None,
            )
        return (
            f"Click the gold ring on the wave or choose {target.action} to measure its {meaning} voltage.",
            None,
        )
    if g.tips is None:
        return f"{target.action} using the button above Check circuit, or choose Probe holes.", None

    red, black = target.red, target.black
    if len(g.tips) == 2:
        return move_goal(g, target)
    first = g.circuit.net(g.tips[0]) if g.tips else None
    if first == g.circuit.nodes[black]:
        if target.either_order:
            red, black = black, red
        elif len(g.tips) == 1:
            page = g.pins[red][1] + 1
            return (
                f"Red is on +5 V. Try black on M on board {page}, then use Swap tips to reverse the sign.",
                red,
            )
    if len(g.tips) == 1 and first == g.circuit.nodes[red]:
        name = "the +5 V rail" if black == "+" else black
        page = g.pins[black][1] + 1
        return f"Red is in place. Touch the black probe to {name} on board {page}.", black
    retry = "Choose Clear tips. " if g.tips else ""
    page = g.pins[red][1] + 1
    choice = f" or {black}" if target.either_order and g.pins[red][1] == g.pins[black][1] else ""
    return (
        f"{retry}Touch the red probe to {red}{choice} on board {page}. Gold marks a contact you can use.",
        red,
    )


def move_goal(g, target):
    """Keep a correctly placed tip and mark the other contact, even after Undo."""
    actual = tuple(g.circuit.net(h) for h in g.tips)
    if not target.either_order and actual == target.terminals(g.circuit)[::-1]:
        return "Right contacts, opposite sign. Choose Swap tips to measure M relative to +5 V.", None
    pair = (target.red, target.black)
    pairs = (pair, pair[::-1]) if target.either_order else (pair,)
    index = g.moving_tip if g.moving_tip is not None else 0
    order = (0, 1) if g.moving_tip == 0 else (1, 0)
    moves = ((i, pins[i]) for i in order for pins in pairs if actual[1 - i] == g.circuit.nodes[pins[1 - i]])
    index, pin = next(moves, (index, pair[index]))
    color = ("red", "black")[index]
    name = "the +5 V rail" if pin == "+" else pin
    page = g.pins[pin][1] + 1
    if g.moving_tip == index:
        return f"Click {name} on board {page} to place the {color} probe. Gold marks the connection.", pin
    return f"Choose Move {color}, then click {name} on board {page}. Gold marks the connection.", pin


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


def voltage_sources(circuit):
    """Driven analog nodes shared by the meter and the current animation."""
    pins = circuit.nodes
    sources = {
        pins[p]: v for p, v in (("+", (5, 0)), ("-", (0, 0)), ("Z", (-5, 0)), ("W", (0, 2))) if p in pins
    }
    # The last lab models an ideal unity-gain buffer with feedback and both supplies.
    if "6" in pins and pins["7"] == pins["+"] and pins["4"] == pins.get("Z") and pins["6"] == pins["2"]:
        signal = solve(circuit, pins["3"], sources)
        if signal is not None:
            sources[pins["6"]] = signal
    return sources


def meter(circuit, probe=LIVE):
    """Compute the red-minus-black signal, leaving invalid measurements undefined."""
    red, black = probe.terminals(circuit)
    if red is None or black is None or circuit.short:
        return None
    sources = voltage_sources(circuit)
    positive = solve(circuit, red, sources)
    negative = solve(circuit, black, sources)
    if positive is None or negative is None:
        return None
    return tuple(a - b for a, b in zip(positive, negative))


def volts(reading, time):
    """Sample the reading's DC offset and four-second sinusoidal component."""
    offset, amplitude = reading
    return offset + amplitude * sin(tau * time / 4)


def sample(reading, time, probe=LIVE):
    """Sample the active or held voltage to LCD precision, avoiding negative zero."""
    instant = time if probe.phase is None else probe.phase
    return round(volts(reading, instant), 2) or 0.0


def readout(reading, time, probe=LIVE, *, reduced_motion=False):
    """Format the measured voltage or show a placeholder for an unavailable reading."""
    if reading is None:
        return "— V"
    value = f"{sample(reading, time, probe):.2f} V"
    if reading[1] and probe.phase is None:
        value += "   •   midpoint" if reduced_motion else "   •   slow sweep"
    return value
