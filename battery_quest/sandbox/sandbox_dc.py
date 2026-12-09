"""Piecewise-linear LEDs and resistor networks for the 5 V Sandbox."""

from collections import Counter

from battery_quest.meter_bay.bench_meter import solve_network

TOLERANCE = 1e-9


def solve_lamps(circuit, values, unsafe):
    """Return lit anodes and grounded voltages, leaving unsafe LEDs disconnected.

    Each conducting LED has a fixed forward drop and a 1 Ω slope resistance.
    Work on junctions, not individual paths through the resistor mesh.
    """
    fixed = {node: 5 * value for node, value in values.items()}
    resistors, leds = [], {}
    for part in circuit.parts:
        if part.ohms:
            a, b = (circuit.nodes[p] for p in part.pins)
            resistors.append((a, b, 1 / part.ohms))
        elif part.led and part.pins[0] not in unsafe:
            a, k = part.pins
            leds[a] = circuit.nodes[a], circuit.nodes[k], part.profile.forward_v

    def solve(active):
        """Solve node voltages for a trial set of conducting LEDs with fixed forward drops."""
        branches = resistors.copy()
        injections = Counter()
        for pin in active:
            a, k, drop = leds[pin]
            # Current from A to K is (Va - Vk - drop) / 1 Ω.
            branches.append((a, k, 1.0))
            injections[a] += drop
            injections[k] -= drop
        solution, _ = solve_network(branches, fixed, injections=injections)
        return {node: float(v.real) for node, v in solution.items()}

    # Starting with all LEDs connected gives series junctions a reference.
    # Switching a whole group at once can strand its middle pin or toggle two
    # branches forever. Correct the largest violation, then solve again.
    active = frozenset(leds)
    tried = set()
    while active not in tried and len(tried) <= 4 * len(leds):
        tried.add(active)
        volts = solve(active)
        bias = {
            pin: volts[a] - volts[k] - drop
            for pin, (a, k, drop) in leds.items()
            if a in volts and k in volts
        }
        violations = {pin: -v if pin in active else v for pin, v in bias.items()}
        worst = max(violations, key=violations.get, default=None)
        if worst is None or violations[worst] <= TOLERANCE:
            # Zero-current LEDs kept a reference during iteration. Disconnect
            # them now so a probe inside an off string still reads floating.
            lit = {pin for pin, v in bias.items() if v > TOLERANCE}
            return lit, volts if active == lit else solve(lit)
        active ^= {worst}

    # Never turn an unresolved path into a successful-looking light or reading.
    return set(), {}
