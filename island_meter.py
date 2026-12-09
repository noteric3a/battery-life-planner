"""High-impedance voltmeter for the island's ideal resistor networks."""

from dataclasses import dataclass
from math import sin, tau

import numpy as np


@dataclass(frozen=True)
class Probe:
    label: str = "M to ground"
    red: str | tuple = "M"
    black: str | tuple = "-"
    action: str = "Restore live meter"
    phase: float | None = None

    def terminals(self, circuit):
        return tuple(
            circuit.nodes.get(p) if isinstance(p, str) else circuit.net(p) for p in (self.red, self.black)
        )


LIVE = Probe()
# Probe states are independent of placement, jumper route and resistor orientation.
PROBES = {
    22: (LIVE, Probe("M to +5 V", "M", "+", "Move black probe to +5 V")),
    23: (
        LIVE,
        Probe("Wave at its highest", action="Hold at the crest", phase=1),
        Probe("Wave at its lowest", action="Hold at the trough", phase=3),
    ),
    24: (LIVE, Probe("Across 330 Ω", "F1", "F2", "Probe across 330 Ω")),
    25: (LIVE, Probe("Output minus input", "6", "3", "Compare pins 6 and 3")),
}
FINDINGS = {
    22: "The red probe is at 1 V and the black probe is at 5 V. The meter subtracts them and reads −4 V.",
    23: "The mixer swings from 1.00 V to 2.33 V. The steady 5 V source lifts the whole wave above ground.",
    24: "Both taps are at 2.50 V. The meter reads 0 V between them, so no current flows through the bridge resistor.",
    25: "The follower makes pin 6 match pin 3. Their difference is 0 V, even with the 10 kΩ load connected.",
}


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
    return {circuit.nodes[p]: (5 * value, 0) for p, value in levels.items()}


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
    offset, amplitude = reading
    return offset + amplitude * sin(tau * time / 4)


def readout(reading, time, probe=LIVE):
    if reading is None:
        return "— V"
    instant = time if probe.phase is None else probe.phase
    voltage = round(volts(reading, instant), 2)
    return f"{voltage or 0:.2f} V" + ("   •   slow sweep" if reading[1] and probe.phase is None else "")
