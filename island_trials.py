"""Small hands-on demonstrations after the circuit passes the full truth table."""

# A dash allows either value. State puzzles also need a real clock edge.
TRIALS = {
    3: (("1", "Open the switch to turn the light off."), ("0", "Close it to light the bridge again.")),
    7: (("1", "Turn A on. Does L go dark?"), ("0", "Turn A off to light L.")),
    8: (("11", "Turn both buttons on to light L."), ("10", "Keep A on and turn B off. Does L go dark?")),
    9: (("001", "Call from C alone."), ("101", "Add A. Two calls should still light L.")),
    10: (("110", "Raise A and B only. Is L off?"), ("111", "Raise C too. Look for an odd count.")),
    11: (("11", "Find the one setting that turns L off."), ("01", "Release A. Leave B on.")),
    12: (("100", "Request a launch with A alone."), ("101", "Keep A on. Let C veto it.")),
    13: (("10", "Load one crate using A."), ("11", "Add B. Watch the carry light.")),
    14: (("100", "Use A alone. Select it with C off."), ("101", "Leave A on and switch to B using C.")),
    15: (("1", "Turn A on and watch the copy."), ("0", "Turn A off. Is the output off too?")),
    16: (("10", "Request a launch with A alone."), ("11", "Use B to block A.")),
    17: (("110", "Ask with A and block with B."), ("111", "Add C to override the block.")),
    18: (("01", "With A off, tick to store 1."), ("10", "With A on, tick to store 0.")),
    19: (("1-", "With A on, tick to flip the bit."), ("0-", "Turn A off and tick to hold it.")),
    20: (
        ("10--", "Tick with A on and B off to count."),
        ("10--", "Tick again. Watch both lights."),
        ("11--", "Keep A on, turn B on and tick to hold."),
    ),
}


def observe(g, tick=False):
    if g.circuit.error or not g.trial:
        return
    if "Q0" in g.bits and not tick:
        return
    pattern, _ = g.trial
    state = (int(g.switch_open),) if g.number == 3 else tuple(g.bits.values())
    if all(p == "-" or int(p) == b for p, b in zip(pattern, state, strict=True)):
        g.stage += 1
