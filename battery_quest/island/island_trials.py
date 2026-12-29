"""Small hands-on demonstrations after the circuit passes the full truth table."""

from battery_quest.island import feeder_station, hydrophone_station
from battery_quest.island.aurora_levels import TRIALS as AURORA_TRIALS, guide_trial, starting_bit
from battery_quest.island.cove_levels import TRIALS as COVE_TRIALS
from battery_quest.island.extractor_station import STATES as FAN_STATES, command as fan_command
from battery_quest.island.island_route import COVE, INVERTER_PAIRS
from battery_quest.island.lagoon_levels import TRIALS as LAGOON_TRIALS

# A dash allows either value. State puzzles also need a real clock edge.
TRIALS = {
    **AURORA_TRIALS,
    **LAGOON_TRIALS,
    **COVE_TRIALS,
    3: (("1", "Open the switch to turn the light off."), ("0", "Close the switch to light the bridge again.")),
    7: (("1", "Turn A on. Does L go dark?"), ("0", "Turn A off to light L.")),
    8: (
        ("11", "Turn A and B on to open the lock. Use keys 1 and 2 or Shift-click the buttons on the board."),
        ("10", "Show that the lock stays closed with one key on."),
    ),
    9: (("001", "Ask for air from bench C alone."), ("101", "Keep C on and add bench A. See whether the fan keeps running.")),
    10: (("110", "Set A and B to 1, with C at 0. Does the receiver ask for a resend?"),
         ("111", "Flip only C. Does the check pass now?")),
    11: (("11", "Clear both shores. Does the warning go dark?"), ("01", "Leave only B clear. Check the fog light.")),
    12: (
        ("100", "Request a sample with A while the tray has room."),
        ("101", "Keep A on and turn C on for a full tray. Does the feeder stop?"),
    ),
    13: (
        ("10", "Turn on A or B. Leave the other off."),
        ("11", "Turn both buttons on. Watch L1 carry the pair."),
    ),
    14: (
        ("100", "Use A alone. Select it with C off."),
        ("101", "Set A on, B off and C on. Which input reaches L?"),
    ),
    15: (("1", "Turn A on and watch the copy."), ("0", "Turn A off. Is the output off too?")),
    16: (("10", "Turn on A to request water."), ("11", "Leave A on. Turn on B to test an empty tank.")),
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


def undriven_clock_inputs(outputs, row):
    """Find the D pins that cannot provide a value for the next clock edge."""
    return tuple(pin for pin in outputs if pin.startswith("D") and (not row or pin not in row.levels))


def sample_memory(row, pins):
    """Read all stored bits from one settled row, or hold the whole register."""
    if row is not None:
        bits = {pin: row.levels.get("D" + pin[1:]) for pin in pins if pin.startswith("Q")}
        if bits and None not in bits.values():
            return bits


def open_memory_pin(circuit, hole):
    """A second D can be marked only if it too lacks a driver at its own socket."""
    if (not hole or circuit.floating_input not in ("D1", "D0") or circuit.short
            or circuit.bare_leds or circuit.fault_wire):
        return
    for pin in ("D1", "D0"):
        if circuit.pins.get(pin) == hole:
            node = circuit.nodes[pin]
            if node not in circuit.resistive_issues and circuit.signal_source(node) is None:
                return pin


def tick_error(number, circuit, sampled, bits):
    """Explain a bad sample only while its D bits and external inputs still match the board."""
    if (sampled.passed or circuit.bare_leds
            or not (sampled.inputs in circuit.failed_cases or circuit.unused_output)):
        return
    level = circuit.lesson
    pin, actual, target = sampled.first_difference(level.outputs)
    if not pin.startswith("D"):
        return
    for name, before in zip(level.inputs.split(), sampled.inputs, strict=True):
        after = sampled.levels.get("D" + name[1:]) if name.startswith("Q") else int(before)
        if bits[name] != after:
            return
    data = [i for i, name in enumerate(level.outputs) if name.startswith("D")]
    stored = "".join(sampled.actual[i] for i in data)
    expected = "".join(sampled.target[i] for i in data)
    action = "Storm tick" if number == 50 and bits["B"] else "Last tick"
    state = "high" if actual == "1" else "low"
    return f"{action} stored {stored}. Goal {expected}. {pin} was {state} ({actual}) and needed {target}."


def tick_trace_label(circuit):
    """Name what the board will mark when the player inspects the last Tick."""
    if circuit.memory_bypass:
        return "Find wire to D0" if circuit.fault_wire else "Find D0"
    if circuit.unused_output:
        return f"Find unused {circuit.unused_output}"
    return "Trace last tick"


def input_action(bits, pattern):
    """Guide one external button at a time. Only a Tick can set stored bits."""
    if pattern is None:
        return  # There is no single preferred switch for this observation.
    for pin, target in zip(bits, pattern):
        if target != "-" and not pin.startswith("Q") and str(bits[pin]) != target:
            return pin, f"Turn {pin} {'on' if target == '1' else 'off'}"
    if "Q0" in bits:
        return "Tick", "Press Tick"


def signal_settings(pins, pattern):
    """Use the same on/off language as the checklist, skipping any wildcard."""
    return ", ".join(
        f"{pin} {'on' if bit == '1' else 'off'}"
        for pin, bit in zip(pins, pattern, strict=True) if bit != "-"
    )


def harbor_conditions(n, bits):
    """Describe the same two reports in practice and after a successful check."""
    a, b = bits["A"], bits["B"]
    if n == 11:
        if a and b:
            return "Both shores clear. Fog light off."
        shore = "B" if a else "A"
        return f"Fog on shore {shore}. Warning lit." if a or b else "Fog on both shores. Warning lit."
    if n == 32:
        if not (a or b):
            return "Both spaces free. Berth light on."
        space = "A" if a else "B"
        return "Both spaces full. Light off." if a and b else f"Boat in {space}. Berth light off."
    if b:
        return "High tide blocks the request." if a else "High tide. No request. Lock shut."
    return "Low tide and a request. Lock open." if a else "Low tide. No request. Lock shut."


def nano_result(n, bits):
    """Explain a practice example or a combination on a verified board."""
    a = bits["A"]
    if n == 15:
        return ("D2 sends a 1 through to D4. The beacon lights." if a else
                "D2 and D4 both read 0. The Nano still has power.")
    if n == 38:
        return ("Busy stage. Invert flips 1 to 0 and the sign goes dark." if a else
                "Clear stage. Invert flips 0 to 1 and the sign lights.")
    b = bits["B"]
    if n == 16:
        if b:
            return "Tank dry. D4 sends 0 and the pump stops."
        return "Tank ready. D4 sends 1 and the pump waters the plants." if a else "No request. The pump waits."
    if n == 39:
        if b:
            return "Stop wins. Even the crew cannot raise the curtain."
        if not a:
            return "A must request the show before the curtain can rise."
        return "The crew confirms. The curtain rises." if bits["C"] else "E sends 1. Still waiting for the crew at C."
    if bits["C"]:
        return "Both calls reach the radio." if a and not b else "C reaches the radio even with E off."
    if b:
        return "B mutes the routine call. C is quiet too."
    return "The routine call reaches the radio." if a else "No calls. The radio waits."


def dock_reading(n, bits):
    """Translate the buttons before reading the lamp on a working board."""
    count = bits["A"] + bits["B"]
    if n == 29:
        return ("Both loose", "One rope tied", "Both tied")[count]
    if n == 27:
        requests = ("No calls", "One call", "Two calls")[count]
        control = "Permit" if bits["C"] else "No permit"
    elif n == 28:
        requests = ("No riders", "One rider", "Tie")[count]
        control = "Override" if bits["C"] else "Crew off"
    else:
        requests = ("Quiet", "One motor", "Two motors")[count]
        control = "Record request" if bits["C"] else "No request"
    return f"{requests}   ·   {control}"


def dock_result(n, bits):
    """Explain a successful or blocked departure in both practice and live trials."""
    count = bits["A"] + bits["B"]
    if n == 27:
        if not count:
            return "A permit alone cannot ring the bell." if bits["C"] else "No calls yet. Try A or B."
        return "Call approved. The bell rings." if bits["C"] else "A dock called. The bell needs a permit."
    if n == 28:
        if bits["C"]:
            return ("The crew opens boarding without a request.", "One rider. The crew also says yes.",
                    "The crew breaks the tie. Boarding opens.")[count]
        return ("No requests. Boarding stays closed.", "One rider gets the ticket.",
                "Two riders tie. Only the crew can open boarding.")[count]
    if n == 29:
        return ("Both ropes loose. Ramp up and warning on.", "One rope loose. Ramp up and warning on.",
                "Both tied. Ramp down and warning off.")[count]
    return hydrophone_station.observation(bits, "1" if not count and bits["C"] else "0")


def observation(g):
    """Read the real combination, including when it differs from the requested one."""
    if g.number == 3:
        switch = "open" if g.switch_open else "closed"
        return f"The switch is {switch} and the lamp is {'on' if g.is_lit('A') else 'off'}."
    if g.number == 7:
        button = "on" if g.bits["A"] else "off"
        return f"A is {button}. NOT stays green and L is {'on' if g.is_lit('L') else 'off'}."
    if g.number == 9:
        signal = fan_command(g)
        if signal != "1":
            return f"{FAN_STATES[signal]}."
        benches = [name for name in "ABC" if g.live.levels.get(name) == 1]
        if not benches:
            return "The fan is running without a request."
        if len(benches) == 3:
            return "All three benches keep the fan running."
        return f"{' and '.join(benches)} {'keeps' if len(benches) == 1 else 'keep'} the fan running."
    if g.number == 10:
        count = sum(g.bits.values())
        state = "Accept" if g.live.actual == "1" else "Resend"
        return f"{count} ones. Receiver says {state}."
    if g.number == 30:
        return hydrophone_station.observation(g.bits, hydrophone_station.command(g))
    if g.number in (27, 28, 29):
        return dock_result(g.number, g.bits)
    if g.number in INVERTER_PAIRS:
        return harbor_conditions(g.number, g.bits)
    if g.number in COVE:
        return nano_result(g.number, g.bits)
    if g.number == 12:
        drive = feeder_station.command(g.circuit, g.live)
        full = g.live.levels.get("C") if g.live else None
        outcome = feeder_station.status(drive, full)
        if g.can_record:
            return f"Feeder · {outcome}."
        inputs = signal_settings(g.bits, map(str, g.bits.values()))
        return f"{inputs}. Feeder · {outcome}."
    if g.number == 35:
        return "A goes straight to green L1. Red L0 is off." if g.bits["A"] else "NOT sends 1. Only red L0 is lit."
    if g.number == 13:
        return {"00": "00 is an empty pallet.", "01": "01 means one crate. Only L0 is lit.",
                "10": "10 means two crates. L1 carries the pair."}[g.live.actual]
    if g.number == 36:
        if not g.bits["A"]:
            return "No call from A. Both docks stay dark."
        return f"B is {g.bits['B']}. Only dock L{g.bits['B']} gets the call."
    if g.number == 37:
        votes = " and ".join(p for p, bit in g.bits.items() if bit)
        if g.is_lit("L"):
            return f"{votes} win. Lamp L is lit."
        return f"{votes} alone falls short. Lamp L is dark." if votes else "No votes yet."
    if g.number == 14:
        choice = "B" if g.bits["C"] else "A"
        return f"C picks {choice}. The sign copies {choice} = {g.bits[choice]}."
    if g.number == 31:
        a = g.bits["A"]
        boat, dock = g.live.actual
        return f"A sends {a}. The boat gets {boat} after one flip. The dock gets {dock} after two."
    inputs = signal_settings(g.bits, map(str, g.bits.values()))
    outputs = signal_settings(g.level.outputs, g.live.actual)
    return f"{inputs}  •  {outputs}."


def changed_combination(g):
    """Distinguish a new button combination from the starting point of the current task."""
    if not g.bits or "Q0" in g.bits:
        return False
    if g.number == 13:
        # Keep the first task's choice visible after an early check. Either
        # one-crate combination is a valid starting point for the second task.
        return g.stage == 1 and sum(g.bits.values()) != 1
    if g.number == 37:
        # An early Check should keep the way to the required vote visible.
        return False
    previous = g.trials[g.stage - 1][0] if g.stage else "0" * len(g.bits)
    return any(goal != "-" and str(bit) != goal for goal, bit in zip(previous, g.bits.values(), strict=True))


SOS_REMOTE_ACTIONS = {
    (1, 1, 0, 1): "Turn both off, then Tick to hold.",
    (1, 0, 0, 1): "Tick to keep the SOS lit.",
    (2, 0, 0, 1): "Turn both on, then Tick to clear.",
    (2, 1, 1, 0): "B wins. Tick to turn it off.",
}


def remote_aurora_lamp_note(g, pattern):
    """Find the actual fixture when preparing or recording a valid observation."""
    if (g.number not in (46, 47, 48) or g.mode != "play"
            or g.circuit.error or g.circuit.bare_leds or g.editing_clock_board):
        return
    lamp, pending = g.pins.get("L"), g.next_memory
    if not lamp or lamp[1] == g.page or not pending:
        return
    lit = g.is_lit("L")
    arrow = "> [PgDn]" if lamp[1] > g.page else "< [PgUp]"
    location = f"on B{lamp[1] + 1}. Use {arrow} to see it."
    if g.number == 48:
        if lit and g.bits["Q0"] == starting_bit(g.number, g.stage):
            action = SOS_REMOTE_ACTIONS.get((g.stage, g.bits["A"], g.bits["B"], pending["Q0"]))
            if action:
                return f"SOS lit {location} {action}"
        return
    if f"{g.bits['A']}{pending['Q0']}" != pattern:
        return
    if g.number == 46 and not lit:
        return
    if g.number == 47 and g.bits["Q0"] != starting_bit(g.number, g.stage):
        return
    if g.number == 46:
        signal = "Comet lit" if lit else "Comet dark"
    else:
        signal = "Read signal" if lit else "Reader idle"
    return f"{signal} {location} Tick saves {pending['Q0']}."


def crew_vote_step(g, pattern, text):
    """Highlight only a switch that every valid route from here needs."""
    a, b, c = (g.bits[pin] for pin in "ABC")
    if not g.stage:
        votes = a + b + c
        if votes > 1:
            text = "Turn off two votes. Leave one on." if votes == 3 else "Turn off either vote. Leave one on."
        return None, text
    if g.stage == 1:
        if c:
            return None, "Keep C on. Turn off A or B." if a and b else "Keep C on. Turn on A or B."
        if a != b:
            return "--1", f"Turn on C to join {'A' if a else 'B'}."
        return "--1", "Turn on C. Leave exactly one of A or B on." if a else "Turn on C, then A or B."
    return pattern, text


def current_trial(g, *, detailed=False):
    """Give the next step for the current switches, including recovery after a stray Tick."""
    if g.stage >= len(g.trials):
        return
    if g.number in AURORA_TRIALS:
        pattern, text = guide_trial(g.number, g.stage, g.bits, detailed=detailed)
        return pattern, remote_aurora_lamp_note(g, pattern) or text
    pattern, text = g.trials[g.stage]
    if g.number == 40 and not g.circuit.error and not g.circuit.bare_leds:
        if g.bits["A"] == int(pattern[0]):
            d, q = g.live.levels["D0"], g.bits["Q0"]
            return pattern, f"D0 is {d}. Q0 still holds {q}. Press Tick to store {d} and watch the camera."
    if g.number == 44:
        # Both reports high can only queue a zero. A recheck must be queued
        # again before another Tick can send it to the exit.
        if g.stage == 1 and not g.bits["Q0"]:
            return "10--", "Queue a recheck first. Turn on A alone and press Tick to restore L0."
        if g.stage == 2 and g.bits["Q0"]:
            return pattern, "Turn both off. Tick twice to send the queued mark to L1, then return to Pass."
    if g.number == 45 and not g.circuit.error and not g.circuit.bare_leds:
        # A stray count can shift the sequence. Explain this edge from its real starting pair.
        if g.bits["A"] != int(pattern[0]):
            return pattern, "Turn A on to count cartons." if pattern[0] == "1" else "Turn A off to pause packing."
        now = g.memory_value(g.bits)
        after = g.memory_value(g.next_memory)
        if now == after:
            return pattern, f"A is off. Press Tick to hold {now}/4 cartons."
        if now == 3 and after == 0:
            return pattern, "Tick seals the batch and rolls the count from 11 to 00."
        action = "Carry is 1. Tick flips both bits" if g.bits["Q0"] else "No carry. Tick flips only Q0"
        return pattern, f"{action}, from {now:02b} to {after:02b}."
    if "Q0" in g.bits or g.circuit.error or g.circuit.bare_leds:
        return pattern, text
    if g.can_record:
        if g.number in (8, 13, 37):
            pattern = g.live.inputs
        return pattern, f"{observation(g)} Choose Check task."
    if g.number == 8 and g.stage == 1:
        if detailed:
            text += " Press 1 for A or 2 for B."
        return None, text
    if g.number == 3 and not g.switch_visible:
        return pattern, "Choose Find switch. " + text
    if g.number == 37:
        return crew_vote_step(g, pattern, text)
    if g.number == 13:
        if not g.stage:
            return None, "Turn off A or B. Leave just one on." if all(g.bits.values()) else text
        if any(g.bits.values()):
            _, action = input_action(g.bits, pattern)
            text = f"{action} to load the second crate. Watch L1."
        return pattern, text
    if changed_combination(g):
        # A table preview or a saved draft can leave different buttons held than the
        # scripted instructions assume. Follow the highlighted control in that case.
        _, action = input_action(g.bits, pattern)
        text = f"{action} next. Aim for {signal_settings(g.bits, pattern)}."
    return pattern, text


def trial_matches(g):
    """Check a safe circuit's inputs against the trial pattern, allowing wildcards."""
    if g.circuit.error or g.circuit.bare_leds or g.stage >= len(g.trials):
        return False
    # A recovery instruction can ask for different buttons from the scored observation.
    pattern, _ = g.trials[g.stage]
    state = (int(g.switch_open),) if g.number == 3 else tuple(g.bits.values())
    if (g.number == 8 and g.stage == 1) or (g.number == 13 and g.stage == 0):
        return sum(state) == 1
    if g.number == 37 and g.stage < 2:
        votes = sum(state)
        return votes == 1 if g.stage == 0 else votes == 2 and state[2] == 1
    return all(p == "-" or int(p) == b for p, b in zip(pattern, state, strict=True))


def record_trial(g, *, previous=None):
    """Credit one matching setup when a check or a clock tick is run."""
    if "Q0" in g.bits:
        if previous is None or starting_bit(g.number, g.stage) not in (None, previous):
            return False
    if not trial_matches(g):
        return False
    g.stage += 1
    return True
