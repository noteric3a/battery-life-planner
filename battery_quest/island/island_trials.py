"""Small hands-on demonstrations after the circuit passes the full truth table."""

from battery_quest.island.cove_levels import TRIALS as COVE_TRIALS
from battery_quest.island.lagoon_levels import TRIALS as LAGOON_TRIALS

# A dash allows either value. State puzzles also need a real clock edge.
TRIALS = {
    **LAGOON_TRIALS,
    **COVE_TRIALS,
    3: (("1", "Open the switch to turn the light off."), ("0", "Close it to light the bridge again.")),
    7: (("1", "Turn A on. Does L go dark?"), ("0", "Turn A off to light L.")),
    8: (
        ("11", "Hold both buttons to light L. Shift-click a button face to hold it down."),
        ("10", "Keep A held. Shift-click B to release it and watch L turn off."),
    ),
    9: (("001", "Call from C alone."), ("101", "Turn on only A and C. Two calls should still light L.")),
    10: (("110", "Raise A and B only. Is L off?"), ("111", "Turn all three on. Look for an odd count.")),
    11: (("11", "Find the one setting that turns L off."), ("01", "Release A. Leave B on.")),
    12: (
        ("100", "Request a launch with A alone."),
        ("101", "Turn on only A and C. See C block the launch."),
    ),
    13: (("10", "Load one crate using A alone."), ("11", "Turn both buttons on. Watch the carry light.")),
    14: (
        ("100", "Use A alone. Select it with C off."),
        ("101", "Set A on, B off and C on. Which input reaches L?"),
    ),
    15: (("1", "Turn A on and watch the copy."), ("0", "Turn A off. Is the output off too?")),
    16: (("10", "Request a launch with A alone."), ("11", "Turn both on. Does B block A?")),
    17: (
        ("110", "Set A and B on, C off. Does B block A?"),
        ("111", "Turn all three on. Does C override B?"),
    ),
    18: (("01", "With A off, tick to store 1."), ("10", "With A on, tick to store 0.")),
    19: (("1-", "With A on, tick to flip the bit."), ("0-", "Turn A off and tick to hold it.")),
    20: (
        ("10--", "Tick with A on and B off to count."),
        ("10--", "Set A on and B off, then tick again. Watch both lights."),
        ("11--", "Turn both A and B on. Tick to hold the count."),
    ),
}


def experiment_key(circuit):
    """Identify the connections being tested independently of routing and wire color."""
    if circuit.error or circuit.bare_leds:
        return None
    groups = {}
    for pin, node in circuit.nodes.items():
        groups.setdefault(node, set()).add(pin)
    return frozenset(frozenset(group) for group in groups.values())


def input_action(bits, pattern):
    """Guide one external button at a time. Only a Tick can set stored bits."""
    for pin, target in zip(bits, pattern):
        if target != "-" and not pin.startswith("Q") and str(bits[pin]) != target:
            return pin, f"Turn {pin} {'on' if target == '1' else 'off'}"
    if "Q0" in bits:
        return "Tick", "Press Tick"


def trial_matches(g):
    """Check a safe circuit's inputs against the trial pattern, allowing wildcards."""
    if g.circuit.error or g.circuit.bare_leds or not g.trial:
        return False
    pattern, _ = g.trial
    state = (int(g.switch_open),) if g.number == 3 else tuple(g.bits.values())
    return all(p == "-" or int(p) == b for p, b in zip(pattern, state, strict=True))


def record_trial(g, *, tick=False):
    """Credit a matching setup after a completed check or clock tick."""
    if (tick or "Q0" not in g.bits) and trial_matches(g):
        g.stage += 1
        return True
    return False
