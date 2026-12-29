"""Aurora Atoll, permanent save IDs 46–50. Read rows as inputs, then Q1 Q0."""

from battery_quest.island.cove_levels import second_bit, two_lamps
from battery_quest.island.island_levels import (
    both, button, buttons, cpu, digital, either, inv, light, lights, memory, part, xor,
)

LEVELS = (
    digital(
        "Comet trail",
        "L lights when A differs from Q0. On Tick, save A in Q0 to clear the trail.",
        "My camera compares two frames. A is the sky now. Q0 is the last photo. Change A, then take a new photo with Tick.",
        "XOR spots a difference. Save A directly in the flip-flop so it catches up on the next tick.",
        "Connect A to D0 and X1. Join Q0 to X2.\nWire X to L, K to R1 and R2 to −.",
        (button, memory, xor, *light), "A Q0", "L D0", "00 10 11 01",
    ),
    digital(
        "Dock tag reader",
        "Send a read pulse at L for a newly presented pass. Store sensor A on each Tick.",
        "A tells us when a ferry pass is in the reader. Send a pulse on arrival and let the reader go idle "
        "while the same pass stays. Tick saves whether the slot is occupied.",
        "Compare the slot now with Q0. Look for a pass now and an empty slot in memory.",
        "Connect A to D0 and P1. Join Q0 to N1, then N to P2.\nWire P to L, K to R1 and R2 to −.",
        (button, memory, inv, both, *light), "A Q0", "L D0", "00 00 11 01",
    ),
    digital(
        "SOS cache",
        "On Tick, A sets the SOS light. Keep it on until B clears it. B wins if both are on.",
        "The pilot might look away. Keep the call lit after A goes quiet. B tells us the pilot saw it.",
        "Feed the saved bit back into OR with the call. The Nano passes that result unless B blocks it.",
        "Wire + to V and − to G. Join A to O1, Q0 to O2, O to I and B to J.\n"
        "Connect E to D0. Join Q0 to L, K to R1 and R2 to −.",
        (buttons, cpu, either, memory, *light), "A B Q0", "L D0", "00 11 00 10 01 11 00 10",
    ),
    digital(
        "Polar orbit",
        "Cycle 00, 01, 11, 10, one pair per Tick. L1 left, L0 right. 0 off, 1 on.",
        "Left flipper, right flipper. Watch the two satellites take turns. Just one changes on each beat.",
        "Use one inverter on the way back around the ring. Both flip-flops read the old pair at once.",
        "Connect Q0 to D1. Wire Q1 to N1 and N to D0.\n" + two_lamps,
        (memory, second_bit, inv, *lights), "Q1 Q0", "L1 L0 D1 D0", "0001 0111 1000 1110",
    ),
    digital(
        "Aurora launch",
        "With A on and B off, cycle 00, 01, 11, 10. Any other inputs reset both lights on Tick.",
        "A requests launch. B means storm. On a clear launch, step the beacons one beat at a time. Otherwise reset both.",
        "Start with Polar orbit. Pass each next bit through its own AND with the Nano’s clear-to-launch signal E.",
        "Power V from + and G from −. Wire A to I, B to J. Join E to P1 and T1.\n"
        "Wire Q1 to N1, N to P2 and P to D0. Join Q0 to T2 and T to D1.\n" + two_lamps,
        (buttons, cpu, both, *lights, memory, inv, part("AND", "T1 T2 T", "AND"), second_bit),
        "A B Q1 Q0", "L1 L0 D1 D0",
        "0000 0100 1000 1100 0000 0100 1000 1100 0001 0111 1000 1110 0000 0100 1000 1100",
    ),
)

STORIES = {
    46: ("Yo, I’m Six Seven! I followed your lighthouse beam all the way north.",
         "Our sky ferry is lost in the aurora. My camera has to catch its moving lights. Give me a flash every time the sky changes."),
    47: ("The ferry office needs its pass reader. Can it send one read pulse for a new pass and wait while that pass stays?",),
    48: ("There! A distress call from the ferry. Keep the SOS on my radio until I send back an all clear.",),
    49: ("Copy my flippers! Right up, left up, right down, left down. One satellite changes on each beat.",),
    50: ("Last run. Put the orbit lights on our launch pad. If a storm rolls in, bring both back to dark on the next tick.",
         "When the sky clears, I’ll follow the pattern and bring our pilot home."),
}
FINALE = (
    "One light. Both. The other. And… touchdown! The sky ferry made it home.",
    "From one lamp on the pier to a sky full of signals. You got us home. High six! High seven!",
)

ORBIT = ("00", "01", "11", "10")
PAIR_GOALS = {49: ORBIT[1:] + ORBIT[:1], 50: ORBIT}
SINGLE_GOALS = {46: "110", 47: "101", 48: "110"}
# These tasks can ask for the same switch settings with different starting memories.
SINGLE_LABELS = {
    46: ("A on · Flash", "A on · Stay dark", "A off · Flash"),
    47: ("A on · Read pulse", "A off · Slot empty", "A on · Next pass"),
    48: ("A only · Save SOS", "Both off · Hold", "Both on · Clear"),
}
READY_NOTES = {
    46: ("A is 1 and Q0 is 0. The comet is lit. Tick to save 1 and clear the trail.",
         "A and Q0 match. Tick again with A on. The comet should stay dark.",
         "A is 0 and Q0 is 1. The comet lights for either change. Tick to save 0."),
    47: ("The pass is here. Check for a read pulse, then Tick to save A = 1.",
         "The slot is empty. The reader stays idle. Tick to save A = 0.",
         "A new pass is here. Compare the reader now and after Tick, then press Tick."),
    48: ("The call is waiting at D0. Tick to store 1 in Q0 and light the SOS.",
         "Both buttons are off. The saved call feeds itself back. Tick to see it stay lit.",
         "A calls and B clears at the same time. B wins. Tick to turn off the SOS."),
}

# The practice lesson sets only buttons. The board verifies the actual memory after each Tick.
STEPS = {
    46: (("1", "Turn A on to make the comet flash. Leave Q0 unchanged until you see the light."),
         ("1", "Keep A on and tick. No change means no flash."),
         ("0", "Turn A off. Check for a flash, then tick.")),
    47: (("1", "Turn A on to place a pass. Watch the reader, then Tick."),
         ("0", "Turn A off to remove the pass. Tick to remember the empty slot."),
         ("1", "Turn A on again. Watch for a new read pulse, then Tick.")),
    48: (("10", "Turn on A alone. Tick to save the call."),
         ("00", "Turn both off and tick. The SOS should stay lit."),
         ("11", "Turn both on. Tick to clear the SOS.")),
    49: tuple(("", f"Press Tick. Watch the orbit move to {pair}.") for pair in PAIR_GOALS[49]),
    50: (("11", "Set both inputs high and tick to reset."),
         ("10", "With A on and B off, tick to start the launch."),
         ("10", "Tick again to light both beacons."),
         ("10", "Tick again. Only L1 should stay lit.")),
}
TRIALS = {
    i: tuple((buttons + target, text) for (buttons, text), target in zip(STEPS[i], targets, strict=True))
    for i, targets in {**SINGLE_GOALS, **PAIR_GOALS}.items()
}


def free_practice(number, bits, result):
    """Suggest one experiment with the current switches after the guided observations."""
    if number == 46:
        if result["L"]:
            return "A and Q0 differ. Press Tick to save the new sky and watch the trail disappear."
        return "Change A in either direction. The comet spots a change before you press Tick."
    if number == 47:
        if result["L"]:
            return "Press Tick to save that a pass is here. Will another Tick with the same pass send a pulse?"
        if bits["A"]:
            return "The last sample had a pass. Try removing it. Will the reader send a pulse when A falls?"
        if bits["Q0"]:
            return "The slot is empty now. Tick to remember that before trying another pass."
        return "Place a pass with A. Check whether the reader sends a pulse before Tick."
    if number == 48:
        if bits["B"]:
            if bits["Q0"]:
                return "B takes priority. D0 is 0, but the SOS is still lit. Press Tick to clear it."
            return "B keeps the SOS off. Try a new call with A on and B off."
        if bits["Q0"]:
            if bits["A"]:
                return "A call is saved. Turn A off and press Tick. Will the SOS stay lit?"
            return "The stored call feeds itself. Tick holds the SOS. Try B when you want to clear it."
        return "Turn A on and press Tick to save the SOS. Try letting go before the next Tick."
    if number == 49:
        pin = "L1" if bits["Q1"] != result["D1"] else "L0"
        side = "left" if pin == "L1" else "right"
        return f"Watch {pin} on the {side}. Only that flipper will change on the next Tick."
    if bits["B"]:
        if bits["Q0"] or bits["Q1"]:
            return "Storm! Both D inputs are 0. The lights still show the saved pair. Press Tick to reset them."
        return "The storm keeps both lights dark. Set A on and B off to launch again."
    if not bits["A"]:
        return "A is off. Tick resets the pair. Turn on A alone when you’re ready to launch."
    # In clear weather 10 already advances to 00. Start a storm where the result differs.
    if not bits["Q0"]:
        taps = "twice" if bits["Q1"] else "once"
        return f"Press Tick {taps} to reach 01. Then turn B on to see what a storm changes."
    return "Turn on B to start a storm. Watch After Tick change while the lights under Now stay put."


def starting_bit(number, stage):
    """A flash, a hold and a reset are observable only from the right starting state."""
    if number in SINGLE_GOALS:
        return int(SINGLE_GOALS[number][stage - 1]) if stage else 0


def capture_note(number, stage, previous, stored):
    """Explain a clock edge that set up a task or missed the required starting state."""
    start = starting_bit(number, stage)
    if previous != start and stored == start:
        return f"Q0 restored to {stored}. Now try the highlighted task."
    if stored != previous:
        return f"Q0 changed to {stored}. Restore {start} first. Earlier checks are safe."
    if number == 48:
        if previous == 0 and start == 0:
            return "The SOS stayed off. Only A on its own can save a new call."
        return f"Q0 held at {stored}. Check A and B before the next Tick."
    return f"Q0 held at {stored}. Change A first, then press Tick."


def guide_trial(number, stage, bits, *, detailed=False):
    """Keep checked tasks after a stray Tick and guide the player back into sequence."""
    pattern, text = TRIALS[number][stage]
    if number in SINGLE_GOALS:
        start = starting_bit(number, stage)
        if bits["Q0"] != start:
            if number == 48:
                if start:
                    if bits["A"] and not bits["B"]:
                        return "10-", "Restore the SOS with one Tick. Then try the highlighted task."
                    if bits["B"]:
                        return "10-", "Restore the call first. B clears the SOS. Set A on and B off, then press Tick."
                    return "10-", "Restore the call first. Turn on A alone and press Tick to save it."
                if bits["B"] and not bits["A"]:
                    return "01-", "Press Tick to clear the old call before saving a new one."
                return "01-", "Clear the call first. Turn on B alone and press Tick."
            if bits["A"] == start:
                return f"{start}-", f"Press Tick to restore Q0 to {start}. This sets up the next observation."
            state = "on" if start else "off"
            return f"{start}-", f"Restore Q0 first. Turn A {state} and press Tick to store {start}."
        if number == 48 and bits["B"] and not stage:
            return pattern, "B clears the call even when A is on. Set A on and B off, then press Tick to save the SOS."
        buttons = ("A", "B") if number == 48 else ("A",)
        if all(str(bits[p]) == v for p, v in zip(buttons, pattern[:-1], strict=True)):
            return pattern, READY_NOTES[number][stage]
    elif number == 50 and not stage:
        if not bits["B"]:
            if bits["A"]:
                return pattern, "Test the storm first. Keep A on, turn B on and press Tick to reset both lights."
            return pattern, "Test the storm first. Turn on A for launch and B for a storm, then press Tick."
        if not bits["A"]:
            return pattern, "B signals a storm. Turn A on too, then press Tick to test the reset."
        if bits["Q0"] or bits["Q1"]:
            return pattern, "The storm blocks launch. Press Tick to reset the lights to 00."
        return pattern, "A asks to launch. B blocks it. Press Tick to check that both lights stay off."
    else:
        current = f"{bits['Q1']}{bits['Q0']}"
        goal = pattern[-2:]
        if number == 49 and not detailed:
            return pattern, f"Tick until {goal} returns." if current == goal else ""
        steps = (ORBIT.index(goal) - ORBIT.index(current)) % len(ORBIT) or len(ORBIT)
        if steps > 1 or (number == 50 and (bits["A"], bits["B"]) != (1, 0)):
            count = ("once", "twice", "3 times", "4 times")[steps - 1]
            action = "With A on and B off, press" if number == 50 else "Press"
            order = "L1 is the left digit." if number == 49 else "L1 comes first."
            text = f"{action} Tick {count} to reach {goal}. {order}"
    return pattern, text


TOPICS = {
    46: ("Spot a change", "Compare A with its saved copy Q0. XOR lights the comet only while they disagree. Tick updates Q0. Try changing A without ticking first.", "Compare now and then."),
    47: ("Read a new pass", "A shows whether a pass is here. Tick saves that in Q0. Compare a new pass with one still in the slot.", "Try an empty slot and a new pass."),
    48: ("Remember a call", "OR combines a new call with the stored one. The Nano lets the result through when B is off. Tick saves that result, even after the caller lets go.", "Send, hold and clear."),
    49: ("One bit at a time", "L1 is on your left and L0 on your right. Look at both D inputs before Tick. "
         "Each chip saves its own input. Watch one lamp change.", "Follow the orbit."),
    50: ("Launch interlock", "The Nano gives permission only for A on and B off. Use this signal to enable both orbit paths. Without permission both D inputs must be zero.", "Test a storm, then launch."),
}
