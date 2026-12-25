"""Ideal two-lead instruments for the measurement lessons."""

from collections import defaultdict
from dataclasses import dataclass, field
from math import tau

import numpy as np


@dataclass(frozen=True)
class Reading:
    """Carry a measurement or diagnostic and optional waveform parameters."""

    value: float | None
    unit: str
    error: str = ""
    amplitude: float = 0.0
    frequency: float = 0.0
    phase: float = 0.0
    fault_tip: str | None = None
    # Individual DC levels explain the subtraction without changing what the instrument reports.
    tip_volts: tuple[float, float] | None = field(default=None, compare=False)
    # Signed share of the ohmmeter's test current in each resistor, in rig order.
    test_flow: tuple[float, ...] = field(default=(), compare=False)
    # Current from the start to the end of each resistor, independent of probe order.
    branch_ma: tuple[float, ...] = field(default=(), compare=False)


def solve_network(branches, fixed, *, meter=None, injections=None):
    """Balance currents on nets with a voltage reference. Ignore isolated islands."""
    adjacent = defaultdict(list)
    for a, b, admittance in branches:
        if a != b and admittance:
            adjacent[a].append((b, admittance))
            adjacent[b].append((a, admittance))
    queue = list(fixed)
    index = {}
    for node in queue:
        for other, _ in adjacent[node]:
            if other not in fixed and other not in index:
                index[other] = len(index)
                queue.append(other)

    if meter and any(p not in fixed and p not in index for p in meter):
        return {}, None
    size = len(index) + int(meter is not None)
    matrix = np.zeros((size, size), complex)
    rhs = np.zeros(size, complex)
    for node, i in index.items():
        for other, admittance in adjacent[node]:
            matrix[i, i] += admittance
            if other in fixed:
                rhs[i] += fixed[other] * admittance
            else:
                matrix[i, index[other]] -= admittance
    for node, amps in (injections or {}).items():
        if node in index:
            rhs[index[node]] += amps
    if meter:
        # The last unknown is current through an ideal 0 V source, red to black.
        # The extra equation forces the two ends of the gap to the same voltage.
        for node, sign in zip(meter, (1, -1)):
            if node in fixed:
                rhs[-1] -= sign * fixed[node]
            else:
                matrix[-1, index[node]] = matrix[index[node], -1] = sign
    solution = np.linalg.solve(matrix, rhs)
    volts = {**fixed, **{node: solution[i] for node, i in index.items()}}
    return volts, solution[-1].real if meter else None


def _unconnected_tip(red, black, branches, rails):
    """Name a lead that has no connection to a component or supply rail."""
    connected = set(rails)
    for a, b, _ in branches:
        connected.update((a, b))
    for tip, net in (("red", red), ("black", black)):
        if net not in connected:
            return tip
    return None


def current_connection_fault(red, black, branches, fixed):
    """Identify wiring mistakes even while the supply is disconnected."""
    if red == black:
        return Reading(
            None, "mA", "Both tips are connected to the same strip or jumper. Bridge the open gap instead."
        )
    if red in fixed and black in fixed:
        return Reading(
            None, "mA", "Short risk! In mA mode the meter acts like a wire between the supply rails. Keep power off."
        )
    if any({a, b} == {red, black} for a, b, _ in branches):
        return Reading(None, "mA", "That bypasses a resistor. Put the meter in series at the gap.")
    if tip := _unconnected_tip(red, black, branches, fixed):
        return Reading(
            None,
            "mA",
            f"Open loop. The {tip} tip is on an unconnected strip. Move it to one end of the gap.",
            fault_tip=tip,
        )
    return None


def _branch_currents(branches, potentials, scale=1):
    """Use the solved voltage drops for the diagram and the meter's moving markers."""
    flow = []
    for a, b, conductance in branches:
        drop = potentials.get(a, 0) - potentials.get(b, 0)
        current = float(drop.real * conductance) * scale
        flow.append(0.0 if abs(current) < 1e-10 else current)
    return tuple(flow)


def _current(red, black, branches, fixed):
    """Return signed red-to-black milliamps or explain why the meter cannot read."""
    if fault := current_connection_fault(red, black, branches, fixed):
        return fault
    potentials, amps = solve_network(branches, fixed, meter=(red, black))
    if amps is None:
        return Reading(None, "mA", "Open loop. Put one tip on each side of the gap.")
    return Reading(float(amps) * 1000, "mA", branch_ma=_branch_currents(branches, potentials, 1000))


def measure(mode, red, black, resistors, sources, *, powered=True, wave=None, capacitor=None):
    """Read two collapsed nets. Supply voltages and all component values are in SI units.

    A wave is (source net, peak volts, Hz) on top of a DC offset. Scope readings
    follow value + amplitude * sin(2π * frequency * time + phase). The capacitor
    is (net, net, farads). Turning power off disconnects all sources.
    """
    unit = "V" if mode == "Scope" else mode
    if mode not in ("V", "Ω", "mA", "Scope"):
        raise ValueError(f"Unknown meter mode {mode!r}")
    if red is None or black is None:
        return Reading(None, unit, "Place both probe tips on the board.")
    if mode == "Ω" and powered:
        return Reading(None, unit, "Turn power off before measuring resistance.")
    if mode != "Ω" and not powered:
        return Reading(None, unit, "Switch power on once both leads are in place.")

    branches = [(a, b, 1 / ohms) for a, b, ohms in resistors]
    if mode == "Ω":
        # With black at 0 V, a 1 A test current makes the red voltage equal R.
        potentials, _ = solve_network(branches, {black: 0}, injections={red: 1})
        if red not in potentials:
            tip = _unconnected_tip(red, black, branches, sources)
            message = "OL. There is no path between the probes."
            if tip:
                message += f" Move the {tip} tip to a strip connected to the circuit."
            return Reading(None, unit, message, fault_tip=tip)
        return Reading(float(potentials[red].real), unit, test_flow=_branch_currents(branches, potentials))

    fixed = dict(sources)
    if wave:
        fixed.setdefault(wave[0], 0)
    if mode == "mA":
        return _current(red, black, branches, fixed)
    dc, _ = solve_network(branches, fixed)
    if red not in dc or black not in dc:
        tip = "red" if red not in dc else "black"
        return Reading(
            None,
            unit,
            f"Floating contact. Move the {tip} tip to a strip connected to the circuit.",
            fault_tip=tip,
        )
    offset = float((dc[red] - dc[black]).real)
    if mode == "V":
        return Reading(offset, unit, tip_volts=(float(dc[red].real), float(dc[black].real)))
    if not wave:
        return Reading(offset, unit)

    driver, peak, frequency = wave
    ac_sources = dict.fromkeys(fixed, 0)
    ac_sources[driver] = peak
    if capacitor:
        a, b, farads = capacitor
        branches.append((a, b, 1j * tau * frequency * farads))
    ac, _ = solve_network(branches, ac_sources)
    signal = ac[red] - ac[black]
    return Reading(
        offset, unit, amplitude=float(abs(signal)), frequency=frequency, phase=float(np.angle(signal))
    )
