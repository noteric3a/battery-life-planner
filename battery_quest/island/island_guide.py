"""Free lessons and one-page references for the Signal Island trainer."""

from functools import cache, partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, MUTED, TILE, WHITE
from battery_quest.common.wiring import ROWS, hole, strip
from battery_quest.island import aurora_levels, clock_lab, cove_levels, gate_practice, lagoon_levels, lesson_zoom, pier_practice
from battery_quest.island import channel_guide, crew_vote, led_lab, memory_rows, nano_lab, route_guide, series_lesson, tick_replay
from battery_quest.island.clock_art import control as clock_control
from battery_quest.island.fixtures import capture_frame, fixture_name
from battery_quest.island.gate_display import capture_phase, storage_cell
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, wrap
from battery_quest.island.island_binary import (
    CARGO_COUNT,
    COUNTING_TITLE,
    CountingGuide,
    ONES_BIT,
    TWOS_BIT,
    adder_guide,
    adder_tray,
    cargo_guide,
    draw_counting,
)
from battery_quest.island.island_circuit import FUNCTIONS, MCU_PROGRAMS, PROGRAM_RULES, programmed_output
from battery_quest.island.island_gauges import instrument, scale_bar
from battery_quest.island.island_levels import BOOT_CAMP
from battery_quest.island.island_monitor import nano_reading
from battery_quest.island.island_nano import NANO_NAMES
from battery_quest.island.island_parts import button_offset, draw_button_lock, draw_live_part, nano_image, nano_pad
from battery_quest.island.island_parts import resistor as draw_resistor
from battery_quest.island.island_pinout import (
    PAPER,
    PRINT,
    RUBY,
    RULE,
    TINT,
    draw_pin_functions,
    draw_pinout,
    trainer_pins,
)
from battery_quest.island.island_polarity import led_practice
from battery_quest.island.island_pulse import LOW_TRACE, YELLOW, clock_wave, pulse, resistor_body
from battery_quest.island.island_route import COVE, DUAL_LAMPS, INVERTER_PAIRS, display_number
from battery_quest.island.island_scenery import dock_view, lesson_frame, pennant
from battery_quest.island.island_sheet import draw_board_view, flip_pin, has_board_view, practice_setup, sheet_keys
from battery_quest.island.island_signals import (
    ENABLE_CONTROLS, MOORING_JUMPER, NANO_SUPPLY, NOT_INPUT, PROGRAM_BUTTONS, SIGNAL_LATCH,
    SIGNAL_LEAD, digital_demo, gate_row_rect, practice_button, prompt_ring, signal_lamp,
)
from battery_quest.island.island_table import PRACTICE_KEYS, PRACTICE_ROWS, draw_and_practice
from battery_quest.island.island_trials import input_action, nano_result

LESSON_ZOOM, LESSON_SKIP, LESSON_RETRY, LESSON_SHEET, LESSON_BACK, LESSON_NEXT = lesson_zoom.GUIDE

# The example uses the level's own specification, never the player's wires.
# Each prompt describes an experiment, without prescribing a wiring route.
TOPICS = (
    (
        "Breadboard strips",
        "Come look under my deck, crew. Each group of five holes in a column shares a metal clip. I run a jumper "
        "across the center gap when I need those two clips to share a signal.",
        "Choose a hole with a click or the arrows. Bridge the gap to connect both strips in that column.",
    ),
    (
        "LED polarity",
        "When my lamp lights, current goes in at A (+) and out at K (−). "
        "A resistor on either side keeps the current low enough to protect the lamp.",
        "Reverse the LED in this protected circuit. Does it still light?",
    ),
    (
        "Limiting current",
        "My lamp and the resistors share the 5 V supply. Read their shares above the loop. "
        "The same current sails through every part in series.",
        "Add 220 Ω. Compare the two currents. Do the voltage drops change?",
    ),
    (
        "Switches in series",
        "I can stop the whole loop with one click. Close the switch and we have a way through. Open it and the "
        "current comes to a halt all the way around.",
        "Click the switch or press 1 to open it. Watch the bridge, then close the switch.",
    ),
    (
        "Parallel branches",
        "I run one line to each buoy, and each branch gets the full supply voltage. Open one branch, give the "
        "other a look, and I’ll still have a light to steer by.",
        "Click either switch or press 1 or 2. Can you leave just the green buoy lit?",
    ),
    (
        "Voltage dividers",
        "Half tide, crew. I share the supply voltage between two resistors in series. Give me equal resistors "
        "and I’ll read half the supply across the lower one.",
        "Tap the lower resistor. Watch the voltage at M.",
    ),
    (
        "Parallel resistance",
        "I can give current another way through the reef. Run two equal resistors in parallel and I get half the "
        "resistance of either one alone.",
        "Add a second resistor. Follow both paths into one LED.",
    ),
    (
        "The NOT gate",
        "NOT flips one bit. A sends 0 or 1 to input N1. Output N sends the opposite bit to the lamp. "
        "I wire N+ to red + for power and N− to blue − to enable the gate.",
        "Enable the gate, then try both settings of A.",
    ),
    (
        "The two-input AND gate",
        "I tried one key. Dark. Then I tried the other. Still dark. AND gives me a 1 with both inputs at 1. "
        "Let’s try that pair.",
        "Turn on A, then B. Turn either one off and watch L.",
    ),
    (
        "Chaining OR gates",
        "One caller? I hear it. Two? Still hear it. That’s OR. I can send that answer into a second OR and check "
        "for a third caller too.",
        "Try one call, then all three. When does the beacon go dark?",
    ),
    (
        "Odd parity",
        "I ask XOR one thing. Different inputs? 1. Matching inputs? 0. Two XORs let me test three flags. I get 1 "
        "for one or three flags up.",
        "Turn on one, two, then three flags. Look for the pattern.",
    ),
    (
        "Building NAND",
        "A clear sky sends 1. I use AND to check that both shores are clear. NOT flips that answer for "
        "the fog light. That’s NAND.",
        "Set A and B to 1. What changes when you release just one?",
    ),
    (
        "A veto signal",
        "I have a launch request. Maybe two. OR can tell me there’s at least one. I flip the storm warning with "
        "NOT, then ask AND if I have a request and safe water.",
        "Leave A on and toggle the storm sensor C.",
    ),
    (
        "A half adder",
        "Each button adds one crate. I read Twos first, then Ones.",
        "Compare one button with two. Read the number as L1 then L0.",
    ),
    (
        "A multiplexer",
        "A and B are inputs. C is the selector. It picks which input the output copies.",
        "Change C to switch between A and B.",
    ),
    (
        "Power and input",
        "First I connect 5V and GND to run my Nano. Then I bring A’s cue to D2 (I). The Nano reads that input "
        "relative to GND and repeats its bit at D4 (E).",
        "Try the powered example. Change A and watch the copy.",
    ),
    (
        "An input mask",
        "While J is low, I let I pass to E. When J is high, I hold E low. I can exchange the two leads, and each "
        "pin still plays the same part in the program.",
        "Turn on A, then use B to block and release the signal.",
    ),
    (
        "Emergency override",
        "I have made room for a second entrance. I give the controller’s result one OR input, and the rescue cue "
        "C the other. Either can bring up my beacon.",
        "Set B to block A. Can you still light L with C?",
    ),
    (
        "Storing the opposite",
        "I prepare the next pose at D, and Q holds the pose I have stored. On the rising clock edge, Q takes D’s "
        "value. Between cues I may change D while Q holds.",
        "Press Tick, change A and compare D0 with Q0. Tick again.",
    ),
    (
        "Feedback and toggling",
        "I send the stored bit through XOR to prepare the next pose. With A at 0 I keep the pose. With A at 1 I "
        "reverse it. I call Tick to store the result.",
        "Turn A on and tick twice. Turn A off and tick again.",
    ),
    (
        "Finite state machines",
        "I give the two bits a shared count. Q1 on my left is worth two, Q0 on my right is worth one. At each "
        "tick both flip-flops take their cues together.",
        "Turn A on and tick through 00, 01, 10, 11. Turn B on to hold.",
    ),
)


def topic(number):
    """Look up the lesson by its stable save ID, independent of the map order."""
    if number in aurora_levels.TOPICS:
        return aurora_levels.TOPICS[number]
    if number in lagoon_levels.TOPICS:
        return lagoon_levels.TOPICS[number]
    if number in cove_levels.TOPICS:
        return cove_levels.TOPICS[number]
    return TOPICS[number]


# A short series of observations for each new gate. Always free and skippable.
GATE_STEPS = {
    **aurora_levels.STEPS,
    26: (
        ("1", "Choose Hold A or press 1 to lock the button. Hold Shift and click its face to do the same."),
        ("0", "Shift-click again or press 1 to release A. Watch the lock and the light go out."),
    ),
    27: (
        ("100", "Call from A. I see OR go high. Does the bell agree?"),
        ("101", "Turn C on. There’s my permit. Watch the second gate."),
        ("001", "Clear A’s call. I still have permission. Can that ring the bell on its own?"),
    ),
    28: (
        ("100", "One rider first. Turn A on and see what I get from XOR."),
        ("110", "Add B. Two raised hands. I’ll check XOR now."),
        ("111", "Turn on C. That’s the crew’s say. Which gate gets my light on?"),
    ),
    29: (
        ("10", "Tie just A. I expect a warning. Is red on?"),
        ("11", "Tie B too. I’ve got both ropes. Do I get the green light?"),
        ("01", "Untie A. I’m back to a loose rope. Watch red."),
    ),
    30: (
        ("001", "C on. Motors off. Do I get the lookout’s light?"),
        ("101", "Start A. One motor. I’ll check NOR first, then the lamp."),
        ("000", "Stop the motors and turn C off. I’ve got quiet water. Why is the lamp dark?"),
    ),
    31: (
        ("1", "Press 1 or click A. Follow the signal through the first NOT to the boat."),
        ("0", "Turn A off again. Watch the boat light up. What reaches the dock?"),
    ),
    32: (
        ("10", "Put a boat in A. I’ll read OR first, then see what NOT does with it."),
        ("00", "Clear A. Both spaces free. Do I get a 1 out of NOT?"),
    ),
    33: (
        ("10", "Request passage with A. My tide warning is low. Can I get through?"),
        ("11", "Turn B on. There’s my warning. What happens to the safe signal?"),
        ("01", "Release A. I’m leaving the warning on. Does the lock open?"),
    ),
    34: (
        ("101", "A up. C on. My flags differ. Which gate spots it?"),
        ("111", "Raise B. Now I’ve got a match. Check the light with C still on."),
        ("110", "Switch C off. Same flags. Does my light stay on?"),
    ),
    35: (
        ("1", "Press A. I’ll follow both paths. Which lamp gets a 1?"),
        ("0", "Release A. Wait. Did my two lights trade places?"),
    ),
    36: (
        ("10", "Call with A. B’s at 0. I expect the call at L0."),
        ("11", "Keep A on and turn B on. Which dock gets my call this time?"),
        ("01", "Release A. B still picks a dock. Can I light it with no call?"),
    ),
    crew_vote.VOTE: crew_vote.STEPS,
    38: (
        ("1", "Please turn A on. Invert gives my sign a 0 while the stage is busy."),
        ("0", "Please release A. With the stage clear, I give the sign its entrance."),
    ),
    39: (
        ("100", "Please bring in A first. I shall wait to see whether E alone can raise the curtain."),
        ("101", "Now add C. With both cues in place, I expect AND to raise the curtain."),
        ("111", "Please give me B as well. Is E still high when I call Stop?"),
    ),
    40: (
        ("1", "Please turn A on. I prepare D0 first. Compare it with Q0, then press Tick."),
        ("0", "Now turn A off. I hold the lamp until the next beat. Please press Tick."),
    ),
    41: (
        ("", "I prepare the opposite bit at D0. Please press Tick to give Q0 its cue."),
        ("", "The new Q0 prepares the next D0. One more Tick, and I return to my first pose."),
    ),
    42: (
        ("10", "Please set A on and B off. On Tick, I shall reverse the stored bit."),
        ("11", "Add B and press Tick. I have called a pause. Watch the stored bit hold."),
        ("10", "Release B and press Tick. I shall take the next step from the pose I held."),
    ),
    43: (
        ("10", "Please turn A on and press Tick. I shall store that cue in one of my two bits."),
        ("11", "Now turn B on and press Tick. I have a 1 in each place on the same beat."),
        ("01", "Release A and press Tick. I would like you to see which bit holds its pose."),
    ),
    44: (
        ("10", "Please turn on A alone and press Tick. I shall store a 1 at Q0."),
        ("11", "Add B and press Tick. Watch where I send the previous value of Q0."),
        ("11", "Leave both on and press Tick again. What do I pass to Q1 on this beat?"),
    ),
    45: (
        ("1", "Please turn A on and press Tick. I shall begin with the ones bit."),
        ("1", "A and Q0 are both 1. AND sends a carry to the upper XOR. Press Tick to flip both bits."),
        ("0", "Turn A off and press Tick. I hold both bits on the pause."),
        ("1", "Turn A on again. Can you get both notes to play on the next Tick?"),
        ("1", "Carry is 1 again. Press Tick to go from 11 back to 00."),
    ),
    7: (
        ("1", "I’ve got L on at A = 0. Turn A on. What happens to L?"),
        ("0", "Turn A off again. I’ll check that the lamp comes back."),
    ),
    8: (
        ("10", "Just A. I want to know if one key opens the door."),
        ("11", "Still dark? Add B. I’ll check the pair."),
        ("01", "That did it. Leave B on and switch A off. I want to test the other key alone."),
    ),
    9: (
        ("100", "Turn A on. One caller. I think that’s enough."),
        ("110", "Now B. Two calls. Do I still get a 1 from OR?"),
        ("111", "Add C. I want to catch that call at the second OR."),
    ),
    10: (
        ("100", "Raise A. One flag. I get a 1."),
        ("110", "Add B. Two flags. I see a 0. Would OR do that too?"),
        ("111", "Add C. Three is odd. I should get my light back."),
    ),
    11: (
        ("10", "Press 1 to clear shore A. Does the fog light stay on while B is still foggy?"),
        ("11", "Press 2 to clear B as well. Follow the 1 from AND into NOT."),
        ("01", "Turn A off. Fog rolls back over one shore. What happens to L?"),
    ),
    12: (
        ("100", "Turn A on. I have a call. The weather’s clear."),
        ("101", "Turn C on. Storm warning. Can I still send the boat?"),
        ("111", "Add B. Two requests now. Does the storm still stop me?"),
        ("110", "Turn C off. Clear again. I’ll check the final AND."),
    ),
    CARGO_COUNT: (
        ("10", "Each button adds one crate. Try A [1] or B [2]. Which light comes on?"),
        ("11", "I see one crate. Can you make a pair? Watch what happens to Ones."),
        ("01", "The pair lights Twos. Can you get just one crate again?"),
    ),
    14: (
        ("100", "Turn A on. C is at 0, so the lamp copies A."),
        ("101", "Turn C on. Now the lamp copies B."),
    ),
    BOOT_CAMP: (
        ("1", "Please press A. I send D2 a 5 V cue and follow its copy to D4."),
        ("0", "Please release A. D2 returns to 0 V. My Nano’s supply stays on while the lamp goes dark."),
    ),
    16: (
        ("10", "Please turn on A. I shall send the request to pin I."),
        ("11", "Now add B. I hold the launch when its stop cue reaches J."),
        ("10", "Release B. I can let the request reach E again."),
    ),
    17: (
        ("100", "Please bring in A. I shall trace the request from the controller through OR."),
        ("110", "Now turn on B. I hold the usual entrance. Watch E."),
        ("111", "Turn on C. I give rescue its own entrance while E stays low."),
        ("011", "Release A. I would like to see the rescue cue bring up the light on its own."),
    ),
    # On memory levels these are the button settings at a clock edge.
    # Changing an input alone never counts as observing a stored value.
    18: (
        ("0", "Set A to 0. I prepare a 1 at D0. Please press Tick to store it."),
        ("1", "Set A to 1. I prepare a 0 at D0 while Q0 holds. Please press Tick."),
    ),
    19: (
        ("1", "Please turn A on and press Tick. I shall reverse the stored bit."),
        ("1", "Leave A on and press Tick. I take my next pose from Q0 through XOR."),
        ("0", "Turn A off and press Tick. I hold my pose. Which input to XOR calls the pause?"),
    ),
    20: (
        ("10", "Please start with A on and B off, then press Tick. I shall change Q0 from 0 to 1."),
        ("10", "Press Tick. I move from 01 to 10, carrying into Q1 as Q0 resets."),
        ("10", "Press Tick to reach 11. I move Q0 alone on this beat."),
        ("10", "One more Tick. I return from 11 to my opening pose, 00."),
        ("11", "Please turn B on and press Tick. I shall hold both bits on the pause."),
    ),
}

PIER_SWITCHES = pier_practice.SWITCHES

PASSIVE_RESULTS = (
    "There’s our passage, crew. I can follow the jumper between the two strips of this column.",
    "We’ve turned the lamp round, and the current stops there. I’ll bring it back round to light it again.",
    "More resistance in our loop, less current through the lot. I’ll take out 220 Ω so we can compare.",
    "I’ve opened the switch and broken the loop. Close the gap and follow our current back to the lamp.",
    "One branch open, and I can still steer by the other light. That buoy has its own way across the supply.",
    "Give me a bigger resistor below M and I’ll read more of the supply voltage there. Compare the two readings.",
    "Our current splits at the fork and meets again before the LED. I’ve added a path and lowered the total resistance.",
)


class Example:
    """An isolated preview. Switching a lesson input never changes the real test."""

    def __init__(self, level, index=None):
        """Prepare the lesson's practice inputs, guided steps and breadboard selection."""
        self.index = index
        self.level = level
        self.counting = CountingGuide() if index == CARGO_COUNT else None
        self.vote = crew_vote.VoteGuide() if index == crew_vote.VOTE else None
        self.channel_gates = False
        self.xray_pinned = False
        self.controls = lesson_zoom.GUIDE
        self.exercises = GATE_STEPS.get(index, ())
        self.first_exercise = int(index in (7, 8, BOOT_CAMP, 38))
        self.program = "Copy"
        self.bits = dict.fromkeys(level.inputs.split(), 0)
        self.alternate = False
        self.second_open = False
        self.pier_started = {}
        self.step = 0
        self.can_skip = True
        self.started = None
        self.clocked = False
        self.step_start = self.stored
        self.before_tick = None
        self.before_lamp = None
        self.powered = index not in (7, BOOT_CAMP)
        self.contact = hole(0, 5, 1)
        self.bridge_column = None
        self.opening_bridge = None
        self.signal_tip = False

    @property
    def counting_active(self):
        """Keep the gates out of view until the counting practice is complete."""
        return self.counting is not None and not self.counting.complete

    def trace_hole(self, contact):
        """Restart the strip demonstration from the chosen socket."""
        self.contact = contact
        self.started = None

    def bridge_gap(self):
        """Toggle a jumper between the upper and lower strips of the selected column."""
        self.toggle()
        self.bridge_column = self.contact[2] if self.alternate else None

    def connected(self, contact):
        """Test whether the demo socket shares the selected strip or its jumper bridge."""
        return strip(contact) == strip(self.contact) or (
            contact[2] == self.contact[2] == self.bridge_column
        )

    @property
    def last_step(self):
        """Leave one page to see the result of the final experiment."""
        return len(self.exercises) + self.first_exercise if self.exercises else 1

    @property
    def table_practice(self):
        """Show the row-picking introduction on the opening page of Two keys."""
        return self.index == 8 and self.step == 0

    @property
    def stored(self):
        """Read memory in the same high-bit-first order as the board."""
        return "".join(str(bit) for pin, bit in self.bits.items() if pin.startswith("Q"))

    @property
    def clock_exercise(self):
        """The last practice page is free play, with no required clock edge."""
        return "Q0" in self.bits and self.first_exercise <= self.step < self.last_step and bool(self.exercises)

    @property
    def step_matched(self):
        """Recognize equivalent input choices and completed clock experiments."""
        if self.vote:
            return self.vote.matches(self)
        if self.counting:
            return (self.counting.complete and self.step < self.last_step
                    and sum(self.bits.values()) == self.exercises[self.step][0].count("1"))
        if not self.clock_exercise or not self.clocked or self.before_tick != self.step_start:
            return False
        pattern, _ = self.exercises[self.step - self.first_exercise]
        return all(self.bits[p] == int(v) for p, v in zip(self.buttons, pattern, strict=True))

    @property
    def needs_retry(self):
        """A different starting value can change what the same inputs demonstrate."""
        return self.clock_exercise and not self.step_matched and self.stored != self.step_start

    def tick_result(self):
        """Explain the transition that actually happened instead of requesting another Tick."""
        stored = self.stored
        name = "Q0" if self.index in aurora_levels.SINGLE_GOALS else "Q"
        memory = (f"{name} held at {stored}." if stored == self.before_tick
                  else f"{name} changed from {self.before_tick} to {stored}.")
        lights = self.result
        if "L" in lights:
            lamp = "on" if lights["L"] else "off"
            action = "stayed" if self.before_lamp == lights["L"] else "turned"
            return f"{memory} The lamp {action} {lamp}. Choose Next."
        if self.index == 44:
            return f"{memory} Q1 took the previous Q0 ({self.before_tick[1]}). Choose Next."
        if self.index == 45:
            if not self.bits["A"]:
                return f"{memory} A was off, so neither XOR flipped its bit. Choose Next."
            if self.before_tick[1] == "1":
                return f"{memory} A carry of 1 flipped both bits. Choose Next."
            return f"{memory} No carry this time. Only Q0 flipped. Choose Next."
        return f"{memory} The lights show L1={lights['L1']} and L0={lights['L0']}. Choose Next."

    def ready_to_store(self):
        """After the right switch change, ask for a sample instead of another toggle."""
        signals = self.result
        if self.index in aurora_levels.READY_NOTES:
            return aurora_levels.READY_NOTES[self.index][self.step]
        if "Q1" not in self.bits:
            d, q = signals["D0"], self.bits["Q0"]
            if d == q:
                return f"D0 and Q0 both show {q}. Press Tick to see Q0 hold its value."
            return f"D0 is {d}. Q0 still holds {q}. Press Tick to store {d} in Q0."
        if self.index == 44 and self.step == 1:
            return "D1 takes the old Q0. Press Tick and watch the light move from L0 to L1."
        pair = f'{signals["D1"]}{signals["D0"]}'
        if pair == self.stored:
            return f"D and Q both show {pair}. Press Tick to see both bits hold."
        return f"Q holds {self.stored}. D1 and D0 show {pair}. Press Tick to store both bits together."

    def go_to(self, step):
        """Restore the starting state for the selected page so it can be replayed."""
        if not 0 <= step <= self.last_step:
            return
        if step > self.step:
            self.can_skip = False
            if self.index == 0:
                self.opening_bridge = self.bridge_column
        if self.counting or self.vote:
            pattern = self.vote.change(self, step) if self.vote else self.counting.change_load(self, step)
            self.set_inputs(map(int, pattern))
            self.step = step
            return
        self.step = step
        self.started = None
        self.signal_tip = False
        if not self.exercises:
            self.alternate = step > 0
            self.second_open = False
            if self.index == 0:
                self.bridge_column = self.opening_bridge
                if step and self.bridge_column is None:
                    self.bridge_column = self.contact[2]
                self.alternate = self.bridge_column is not None
            return
        self.powered = self.index not in (7, BOOT_CAMP) or step > 0
        if self.level.programmable:
            self.program = "Invert" if step else "Copy"
        self.alternate = self.index in (26, 29) and step == self.last_step
        self.bits = dict.fromkeys(self.bits, 0)
        completed = max(0, step - self.first_exercise)
        for pattern, _ in self.exercises[:completed]:
            self.set_inputs(map(int, pattern))
            if "Q0" in self.bits:
                self.tick()
        self.clocked = False
        self.step_start = self.stored

    def coach(self, opening):
        """Explain the current page and help a player who tries inputs out of order."""
        if self.counting:
            return self.counting.adder_clue(self)
        if self.vote:
            return self.vote.clue(self)
        if self.index == 0 and self.bridge_column is not None and self.contact[2] != self.bridge_column:
            return f"Only column {self.bridge_column + 1} has a jumper. Try a hole there to trace all ten contacts."
        if self.index == 4:
            if self.alternate and self.second_open:
                return "Both paths are open. Close either switch to light just its buoy."
            if self.alternate:
                return "A2 still lights the green buoy. Its own path brings current back through K2. Try switch 2."
            if self.second_open:
                return "A1 still lights the red buoy. Its return at K1 works even with the green branch open."
            if self.step:
                return "Both buoys have a path. The switches are just for practice. Build two separate paths on the board."
        if not self.exercises:
            return PASSIVE_RESULTS[self.index] if self.alternate else opening
        if self.table_practice:
            return "Pick a row or press 1 for A and 2 for B. Can you close both switches and open the lock?"
        if self.index == BOOT_CAMP and not self.powered:
            return "Press Enter to connect 5V (V) to + and GND (G) to −."
        if self.level.programmable and self.program != "Invert":
            if self.program == "Always on":
                return "Always on ignores A. Press P for Copy or choose Invert."
            return f"Copy sends A’s {self.bits['A']} straight to the sign. Press P to try Invert with the same input."
        if self.index in COVE and self.next_input is None:
            return nano_result(self.index, self.bits)
        if self.index == 7:
            if not self.powered:
                return "Power is connected. Click Enable to wire N− to blue −. Watch the gate light up green."
            if self.step == 0 or self.step == 1 and self.bits["A"]:
                return "Try A both ways. The lamp changes, but the gate stays green while it’s enabled."
        if self.index == 28 and self.next_input is None:
            one = self.bits["A"] != self.bits["B"]
            if self.bits["C"]:
                return f"XOR sends {int(one)}. The crew sends 1 to OR, so the ticket is valid either way. Try C again."
            if one:
                return "XOR sees exactly one rider. Its 1 passes through OR even with the crew switch off."
            return "XOR sees equal inputs and sends 0. OR also gets 0 from C. Turn on C to override."
        if self.index == 29:
            if self.alternate:
                return "N1 has no signal. NOT is green because it’s enabled. Press J to reconnect the missing wire."
            if self.next_input is None:
                if self.result["L"]:
                    return "NAND sends 1 to both the warning and N1. NOT flips it to 0. The green lamp is off."
                return "NAND sends 0 to N1. NOT flips that to 1 and lights the dock. Lift the wire with J to compare."
        if self.index == 30 and self.next_input is None:
            if self.bits["A"] or self.bits["B"]:
                return "A single running motor makes NOR send 0. Even with C on, AND can’t light the post."
            if self.bits["C"]:
                return "Both motors are off, so NOR sends 1. The lookout confirms with C. AND now has two ones."
            return "NOR sends 1 for quiet water. AND still needs the lookout. Press 3 for C."
        if self.index == 31:
            if not self.powered:
                return "The first gate still drives the boat. Press E to reconnect the second gate’s EN to blue −."
            if self.step == self.last_step:
                return "Try disabling the second gate with E. Change A and see which lamp still responds."
            if self.next_input is None:
                return ("Both gates are green. A sends 1, the boat gets 0 and the dock gets 1. Choose Next."
                        if self.bits["A"] else "The boat gets 1. The dock gets 0, the same as A. Choose Next.")
        if self.index == 14:
            return route_guide.prompt(self)
        if self.index == 36 and not self.channel_gates:
            return channel_guide.prompt(self)
        if self.index in DUAL_LAMPS:
            if not self.powered:
                direct = "A still drives L1." if self.index == 35 else "L1 still gets A and B."
                return f"{direct} L0 has no signal. Try changing A, then press E to reconnect EN."
            if self.next_input is None:
                if self.index == 35:
                    if self.bits["A"]:
                        return "Green L1 gets 1. The enabled NOT stays green and sends 0 to red L0. Try E."
                    return "A sends 0 to L1. NOT flips it to 1 for L0. Press 1 to trade places again."
                if not self.bits["A"]:
                    return "B picks a dock, but A is off. Press 1 to send a call to the chosen dock."
                if self.bits["B"]:
                    return "B sends the call to L1. NOT blocks L0 with a 0. Press E to open only the lower path."
                return "The call reaches both gates. B is low, so NOT gives only the lower AND permission."
        if self.index == 12:
            if not self.powered:
                return "OR can still hear the calls. AND has no weather signal. Press E to reconnect N− to blue −."
            if self.next_input is None:
                if self.bits["C"]:
                    return "NOT stays green. A storm makes it send 0 to AND. Even two calls can’t launch the boat."
                if self.bits["A"] or self.bits["B"]:
                    return "NOT gives the all-clear. A call and safe water make AND send 1. Try C to block the launch."
                return "Clear weather alone won’t launch the boat. Press 1 or 2 to send a call."
        if self.index in INVERTER_PAIRS:
            if not self.powered:
                if self.index == 33:
                    return "N is floating. AND needs a signal from NOT. Press E to reconnect N− to blue −."
                return "The first chip still works. NOT sends no signal. Press E to reconnect N− to blue −."
            if self.next_input is None:
                if self.index == 33:
                    if self.bits["B"]:
                        return "High tide. NOT is green and sends 0 to AND. Press E to see what an open input does."
                    return "B is low, so NOT sends 1. Try A both ways and watch the lock."
                if not self.result["L"]:
                    return "Green means enabled. NOT is sending 0. Press E to compare that with no signal."
                return "The first chip sends 0. NOT flips it to 1 and lights L. Try the other inputs too."
        if self.index == 26:
            if self.signal_tip:
                action = "Release A" if self.bits["A"] else "Hold A"
                return f"Choose {action} below. On the board, a plain click picks up the part. Shift-click locks it."
            if self.alternate:
                return "The question mark means the input is floating. Press J to reconnect it. Does the lamp follow A?"
            if self.step == self.last_step:
                return "Try 1 to switch between 0 V and 5 V. Press J to lift the wire and compare with a floating pin."
            if self.next_input is None:
                if self.bits["A"]:
                    return "A is held at 5 V. Follow the path through the resistor to ground. Choose Next to try releasing A."
                return "The lamp is dark, but the wire still carries a known 0 V. Choose Next to try an open wire."
        if self.step == self.last_step:
            if self.index in aurora_levels.STEPS:
                return aurora_levels.free_practice(self.index, self.bits, self.result)
            if self.index == 8:
                return "I’ll hold A and B with Shift-click. Do I see the same result in Truth table / live test?"
            if self.index == 9:
                return "Try any two callers. OR keeps the rescue light on. Now try C on its own."
            if self.index == 10:
                return "Try any two flags. Compare this light with the lifeboat. What if you raise the third flag?"
            return "Try any combination, or take it to the board."
        if self.step_matched:
            return self.tick_result()
        if self.needs_retry:
            name = "Q0" if self.index in aurora_levels.SINGLE_GOALS else "Q"
            return f"{name} is {self.stored}. Choose Retry step to start from {self.step_start} again. Your board stays as it was."
        exercise = self.step - self.first_exercise
        if self.index == 50 and exercise == 0:
            return aurora_levels.guide_trial(50, exercise, self.bits)[1]
        target, text = self.exercises[exercise]
        previous = self.exercises[exercise - 1][0] if exercise else "0" * len(target)
        actual = "".join(str(self.bits[pin]) for pin in self.buttons)
        if self.index in aurora_levels.SINGLE_GOALS:
            if self.index == 48 and not self.step and self.bits["B"]:
                return "B clears the SOS even when A calls. Set A on and B off before you press Tick."
            if self.clocked:
                pin, action = self.next_input
                if pin == "Tick":
                    return f"Q0 is back at {self.stored}. Press Tick again with the same inputs to see it hold."
                change = "held at" if self.before_tick == self.stored else "returned to"
                return f"Q0 {change} {self.stored}. {action} first, then compare the pictures before ticking again."
            if actual == target:
                return self.ready_to_store()
        if self.clock_exercise and actual == target and target != previous:
            return self.ready_to_store()
        if actual not in (previous, target):
            # The scripted line can assume that the previous switch is still on.
            settings = ", ".join(f"{p}={v}" for p, v in zip(self.buttons, target, strict=True))
            if "Q0" in self.bits:
                return f"Let's try {settings}. Then press Tick to store D."
            return f"Let's try {settings}. Watch what changes at the output."
        return text

    @property
    def next_input(self):
        """Highlight an input or clock control for the current page."""
        exercise = self.step - self.first_exercise
        if self.counting or self.vote or self.step_matched or self.needs_retry:
            return
        if self.powered and not self.alternate and 0 <= exercise < len(self.exercises):
            return input_action(self.bits, self.exercises[exercise][0])

    @property
    def clock_step(self):
        """Expose the next action only for examples that store a bit."""
        if "Q0" in self.bits:
            return self.next_input

    def next_setting(self):
        """Describe the remaining input adjustment, or return an empty prompt."""
        if self.vote:
            return self.vote.heading(self)
        if self.counting:
            if self.step_matched:
                return "A pair!" if self.bits["A"] and self.bits["B"] else "One crate!"
            return ("Load one crate", "Make a pair", "Back to one", "Try both ways")[self.step]
        if self.table_practice:
            return "Read a truth table"
        if self.level.programmable and (self.step == 0 or self.program != "Invert"):
            return "Compare programs"
        if self.index == BOOT_CAMP and self.step == 0:
            return "The Nano is powered" if self.powered else "Power the Nano"
        if self.index in COVE and self.next_input is None:
            return "Follow the signal"
        if self.index == 31 and not self.powered:
            return "Enable second NOT"
        if self.index == 14:
            return self.next_input[1] if self.next_input else f"C picks {route_guide.selected(self)}"
        if self.index == 36 and not self.channel_gates:
            if not self.powered:
                return "L0 has no signal"
            return self.next_input[1] if self.next_input else f"B picks L{self.bits['B']}"
        if self.index in (*INVERTER_PAIRS, *DUAL_LAMPS, 12):
            if not self.powered:
                return "Enable NOT"
            if self.next_input is None:
                return "Follow the bits"
        if self.index == 31 and self.step < self.last_step and not self.next_input:
            return "Two flips"
        if not self.powered:
            return "Enable the gate"
        if self.index == 26:
            if self.signal_tip:
                return "Try the gold outline"
            if self.alternate:
                return "Reconnect lead"
            if self.step == self.last_step:
                return "Try an open wire"
            if self.next_input:
                return "Release button A" if self.bits["A"] else "Hold button A"
            return "A sends 5 V" if self.bits["A"] else "A sends 0 V"
        if self.index == 29 and self.alternate:
            return "Repair the link"
        if self.index in (28, 29, 30) and self.next_input is None:
            return "Follow the signal"
        if self.step_matched:
            return "Step complete"
        if self.needs_retry:
            return "Retry this step"
        if action := self.next_input:
            return action[1]
        return ""

    @property
    def buttons(self):
        """List the player-controlled inputs, excluding bits stored by the circuit."""
        return [pin for pin in self.bits if not pin.startswith("Q")]

    def connect_nano(self):
        """Connect the two supply leads without changing the practice button."""
        self.powered = True
        self.started = None

    @property
    def result(self):
        """Look up the output bits for the current inputs and stored state."""
        if self.index == 26 and self.alternate:
            return {"L": None}
        if self.index in (7, BOOT_CAMP, 12, *INVERTER_PAIRS) and not self.powered:
            return {"L": None}
        if self.index == 31 and not self.powered:
            return {"L": 1 - self.bits["A"], "L1": None}
        if self.level.programmable:
            return {"L": programmed_output(self.program, self.bits["A"])}
        index = int("".join(map(str, self.bits.values())), 2)
        result = dict(zip(self.level.outputs, map(int, self.level.table[index]), strict=True))
        if self.index == 29 and self.alternate:
            result["L1"] = None
        if self.index in (35, 36) and not self.powered:
            result["L0"] = None
        return result

    def toggle_path(self, index):
        """Open only the selected branch of the practice circuit."""
        if index == 0:
            self.toggle()
        else:
            self.second_open = not self.second_open
            self.started = None

    def lamp_frame(self, pin, active, now):
        """React once when this path lights, even if the other switch keeps changing."""
        if not active or now is None:
            self.pier_started.pop(pin, None)
            return 0
        return capture_frame(now - self.pier_started.setdefault(pin, now))

    def toggle(self, name=None):
        """Change an input or toggle the practice circuit's alternate connection."""
        self.started = None
        self.signal_tip = False
        self.clocked = False
        if name is None:
            self.alternate = not self.alternate
            return
        self.bits[name] ^= 1
        if self.vote:
            self.vote.record(self.bits)

    def shift_click_button(self):
        """Practice holding or releasing A with the same gesture as the breadboard."""
        if pg.key.get_mods() & pg.KMOD_SHIFT:
            self.toggle("A")
        else:
            self.signal_tip = True

    def set_inputs(self, values):
        """Apply a truth table row together without turning the lesson page."""
        self.bits.update(zip(self.buttons, values, strict=True))
        self.started = None
        self.clocked = False

    def set_program(self, program):
        """Try the MCU program without changing the player's board."""
        self.program = program
        self.started = None

    def toggle_power(self):
        """Connect or remove the active-low enable lead on the powered inverter."""
        self.powered = not self.powered
        self.started = None

    def tick(self):
        """Capture each D value in its Q bit while keeping the current page open."""
        self.started = None
        self.clocked = True
        signals = self.result
        self.before_tick = self.stored
        self.before_lamp = signals.get("L")
        next_bits = {"Q" + p[1:]: v for p, v in signals.items() if p.startswith("D")}
        self.bits.update(next_bits)


def lesson_key(game, key, index, repeat):
    """Operate the current page even when Enter and the next input share a frame."""
    c, demo, n = game.c, game.example, game.number
    counting = demo.counting
    nav = demo.controls
    if not repeat and key == pg.K_z:
        lesson_zoom.toggle(c, demo)
    elif not repeat and key in (pg.K_RETURN, pg.K_KP_ENTER):
        c.press(lesson_zoom.point(demo, NANO_SUPPLY.center)
                if n == BOOT_CAMP and not demo.powered else nav.next.center)
        game.lesson_next()
    elif not repeat and key == pg.K_BACKSPACE:
        if demo.step:
            c.press(nav.back.center)
            game.lesson_step(demo.step - 1)
        elif counting and (counting.complete or counting.page):
            c.press(nav.back.center)
            game.review_counting()
    elif n <= 6:
        if key == pg.K_c and not repeat and led_lab.available(game):
            c.press(nav.sheet.center)
            game.compare_current()
        else:
            pier_practice.key(c, demo, key, index, repeat)
    elif repeat:
        return
    elif key == pg.K_g and n == 36:
        channel_guide.toggle_view(c, demo)
    elif key == pg.K_x and n == 14:
        route_guide.toggle_xray(c, demo)
    elif key == pg.K_d and demo.bits:
        c.press(nav.sheet.center)
        game.datasheet()
    elif demo.counting_active:
        if counting.practicing and not counting.solved and key in (pg.K_LEFT, pg.K_RIGHT):
            box, weight = (TWOS_BIT, 2) if key == pg.K_LEFT else (ONES_BIT, 1)
            c.press(lesson_zoom.point(demo, box.center))
            counting.flip(weight)
    elif key == pg.K_r and demo.clock_exercise:
        c.press(nav.retry.center)
        game.lesson_step(demo.step)
    elif key == pg.K_p and demo.level.programmable:
        following = (MCU_PROGRAMS.index(demo.program) + 1) % len(MCU_PROGRAMS)
        c.press(lesson_zoom.point(demo, PROGRAM_BUTTONS[following].center))
        demo.set_program(MCU_PROGRAMS[following])
    elif key == pg.K_e and n in ENABLE_CONTROLS:
        if n == 36 and not demo.channel_gates:
            channel_guide.toggle_view(c, demo)
        c.press(lesson_zoom.point(demo, ENABLE_CONTROLS[n].center))
        demo.toggle_power()
    elif key == pg.K_j and n in (26, 29):
        c.press(lesson_zoom.point(demo, (SIGNAL_LEAD if n == 26 else MOORING_JUMPER).center))
        demo.toggle()
    elif key == pg.K_t and "Q0" in demo.bits:
        c.press(lesson_zoom.point(demo, practice_button(demo.buttons, "Tick").center))
        demo.tick()
    elif index is not None and index < len(demo.buttons):
        if n == BOOT_CAMP and not demo.powered:
            return
        pin = demo.buttons[index]
        if demo.table_practice:
            control = PRACTICE_KEYS[index]
        elif n == 14:
            control = route_guide.CONTROLS[pin]
        elif n == 36 and not demo.channel_gates:
            control = channel_guide.CONTROLS[pin]
        elif n in (7, 26):
            control = NOT_INPUT if n == 7 else SIGNAL_LATCH
        else:
            control = practice_button(demo.buttons, pin)
        c.press(lesson_zoom.point(demo, control.center))
        demo.toggle(pin)
    elif n in (7, 8) and demo.powered:
        arrows = (pg.K_UP, pg.K_DOWN) if demo.table_practice else (pg.K_LEFT, pg.K_RIGHT)
        if key in arrows:
            count = len(demo.level.table)
            current = int("".join(str(demo.bits[pin]) for pin in demo.buttons), 2)
            row = (current + (1 if key == arrows[1] else -1)) % count
            rect = PRACTICE_ROWS[row] if demo.table_practice else gate_row_rect(count, row)
            c.press(lesson_zoom.point(demo, rect.center))
            demo.set_inputs(map(int, format(row, f"0{len(demo.buttons)}b")))


def lesson_shortcuts(c, demo):
    """Use the same navigation strip for the guide, the test benches and the adder."""
    if demo.index <= 6:
        pier_practice.shortcuts(c, demo)
        return
    options = []
    counting = demo.counting
    back = demo.step or counting and (counting.page or counting.complete)
    action = "Build" if demo.step == demo.last_step else "Next"
    if demo.counting_active:
        if counting.practicing:
            action = "Adder" if counting.solved else "Check"
        elif counting.page < counting.total - 2:
            action = "Add"
    elif (counting or demo.vote) and demo.step < demo.last_step and not demo.step_matched:
        action = "Show"
    elif demo.index == BOOT_CAMP and not demo.powered:
        action = "Power"
    elif demo.index == 26:
        options.append(("SHIFT", "+ Click A"))
    elif demo.index in (7, 8) and demo.powered:
        options.append(("UP DOWN" if demo.table_practice else "LEFT RIGHT", "Row"))
    elif demo.clock_exercise and not demo.step_matched:
        action = "Skip step"
    large = demo.controls is lesson_zoom.LARGE
    options.append(("BACKSPACE", "Back") if back else ("ESC", "Zoom out" if large else "Exit"))
    options.append(("ENTER", action))
    if large:
        lesson_zoom.shortcuts(c, demo, options)
    elif demo.index == 7:
        # The inverter's two truth rows occupy the usual strip.
        pier_practice.key_strip(c, options, 334, 610)
    else:
        pier_practice.key_strip(c, options)


def skip_button(c, back, rect):
    """Draw the compact lesson bypass with a small pixel expression."""
    if rect == lesson_zoom.LARGE.skip:
        c.button(rect, "Skip lesson", back, picture="speed")
        return
    # A pixel face avoids missing emoji glyphs in SDL's platform fonts.
    c.button(rect, "", back)
    x, y = c.button_face(rect).center
    center(c, "I already know this", (x - 13, y), 15)
    x += 75
    for w, h in ((18, 10), (14, 16), (10, 18)):
        c.box((x - w // 2, y - h // 2, w, h), GOLD)
    for dx in (-6, 1):
        c.box((x + dx, y - 4, 5, 2), INK)
        c.box((x + dx, y - 2, 2, 2), INK)
    c.box((x - 3, y + 3, 6, 2), INK)
    c.box((x - 5, y + 5, 2, 2), INK)
    c.box((x + 3, y + 5, 2, 2), INK)


def lesson_dialogue(c, heading, prompt, progress, step, total, *, matched=False, large=False):
    """Float the guide's instruction above the diagram without covering its controls."""
    bubble = pg.Rect(62, 7, 1156, 80) if large else pg.Rect(559, 204, 578, 96)
    for extra, ink in ((4, DEEP), (2, "#d6934c"), (0, "#fff8df")):
        pg.draw.rect(c.screen, ink, bubble.inflate(2 * extra, 2 * extra), border_radius=9)
        if not large:
            tail = [(563, 242 - extra), (538 - extra, 261), (563, 267 + extra)]
            pg.draw.polygon(c.screen, ink, tail)
    x, y = (78, 13) if large else (579, 217)
    c.box((x, y + 2, 25, 25), "#885328")
    c.box((x, y, 25, 25), MINT if matched else GOLD)
    if matched:
        pg.draw.lines(c.screen, INK, False, ((x + 5, y + 12), (x + 10, y + 17), (x + 20, y + 7)), 4)
    else:
        c.box((x + 11, y + 5, 4, 9), INK)
        c.box((x + 11, y + 16, 4, 4), INK)
    c.text(heading, x + 39, y + 3, 21 if large else 18, INK, True)
    rail = 904 if large else 1047
    center(c, progress, (rail, y + (9 if large else 12)), 18 if large else 16, "#704624")
    # Keep this rail entirely inside the step label's column.
    count = min(total, step + 1)
    filled = c.menu.slide(c, "lesson progress", count / total) * total
    span = 98 // total
    for i in range(total):
        box = pg.Rect(rail - total * span // 2 + i * span, y + (23 if large else 26), span - 3, 4)
        c.box(box, "#dfcfac")
        box.w = round(box.w * max(0, min(1, filled - i)))
        c.box(box, "#147566" if matched or i < step else "#cb7534")
    if large:
        wrap(c, prompt, (78, 40, 916, 46), 21, INK, 2)
    else:
        wrap(c, prompt, (579, 251, 537, 45), 17, INK, 3)


def guide_intro(game):
    """Put the guide's explanation alongside the standard size diagram."""
    c, n, demo = game.c, game.number, game.example
    title, words, _ = topic(n)
    if demo.counting_active:
        title = COUNTING_TITLE
    coast = game.coast
    lesson_frame(c, (104, 74, 1072, 636), coast)
    c.text(game.guide.upper(), 142, 111, 16, coast.accent, True)
    label = (
        f"Level {display_number(n)}    /    {game.level.title}"
        if n
        else f"Tutorial    /    {game.level.title}"
    )
    c.text(label, 487, 108, 17, FOAM)
    c.text("No star cost", 839, 108, 16, SUN)
    c.text(title, 142, 161, 23, SUN, True)
    pennant(c, coast, 1136, 171)
    dock_view(c, coast, (142, 201, 385, 181), game.now)
    if demo.counting_active:
        cargo_guide(c, demo.counting)
    elif demo.counting:
        adder_guide(c, demo)
    elif n in (14, 36):
        route_guide.draw(c, demo)
    elif demo.vote:
        crew_vote.vote_guide(c, demo)
    else:
        game.portrait(334, 369)
        wrap(c, words, (142, 396, 385, 186), 19, WHITE, 6)


def experiment(game):
    """The regular and enlarged views share a single set of live components."""
    c, n, demo = game.c, game.number, game.example
    if demo.started is None:
        demo.started = game.now
    elapsed = game.now - demo.started
    phase = (elapsed / 2.6) % 1
    if n == 14:
        route_guide.circuit(c, demo)
        return
    if n == 36:
        channel_guide.view_button(c, demo)
        if not demo.channel_gates:
            channel_guide.circuit(c, demo, elapsed)
            return
    if demo.bits:
        age = elapsed if not c.reduced_motion else None
        if demo.table_practice:
            draw_and_practice(game, phase, age)
        else:
            digital_demo(c, demo, n, phase, age=age)
        if demo.counting:
            adder_tray(c, demo)
        elif demo.vote:
            crew_vote.pair_stamps(c, demo)
        elif "Q0" not in demo.bits:
            legend_y = 603 if n == 7 else 555
            center(c, "1  High · 5 V", (665, legend_y), 15, YELLOW)
            center(c, "0  Low · 0 V", (848, legend_y), 15, MUTED)
            center(c, "?  Floating", (1031, legend_y), 15, MUTED)
    else:
        passive_demo(c, demo, n, phase, None if c.reduced_motion else game.now)


def draw_lesson(game):
    """Present the illustration, prompt and controls for the current experiment."""
    c, n, demo = game.c, game.number, game.example
    nav = demo.controls
    large = nav is lesson_zoom.LARGE
    c.board_buttons = True
    if large:
        c.box((48, 0, 1184, 784), DEEP)
    else:
        guide_intro(game)
    lesson_shortcuts(c, demo)
    if demo.bits:
        label = "Selector key  [D]" if n == 14 else "Mini datasheet  [D]"
        c.button(nav.sheet, label, game.datasheet, FOAM, INK, picture="book")
    elif led_lab.available(game):
        c.button(nav.sheet, "Current lab  [C]", game.compare_current, FOAM, INK)
    if demo.counting_active:
        counting = demo.counting
        lesson_dialogue(c, counting.heading, counting.prompt, counting.progress,
                        counting.page, counting.total, matched=counting.solved, large=large)
        lesson_zoom.button(c, demo)
        with lesson_zoom.circuit(c, demo):
            draw_counting(c, counting, demo.level)
        if large:
            cargo_guide(c, counting, large=True)
        if counting.can_skip:
            skip_button(c, game.back, nav.skip)
        if counting.page:
            c.button(nav.back, "< Back", game.review_counting, picture="back")
        c.button(nav.next, counting.next_label, game.advance_counting, MINT, INK)
        return
    free_play = n in (14, 36) or "Q0" in demo.bits or demo.counting or demo.vote
    total = demo.last_step if free_play else demo.last_step + 1
    progress = "Free play" if demo.step >= total else f"Step {demo.step + 1} of {total}"
    lesson_dialogue(c, demo.next_setting() or "Try it", demo.coach(topic(n)[2]), progress, demo.step, total,
                    matched=demo.step_matched, large=large)
    lesson_zoom.button(c, demo)
    with lesson_zoom.circuit(c, demo) as area:
        c.box(area, DEEP, EDGE)
        experiment(game)
    if large and demo.counting:
        adder_guide(c, demo, large=True)
    elif large and n in (14, 36):
        route_guide.draw(c, demo, large=True)
    elif large and demo.vote:
        crew_vote.vote_guide(c, demo, large=True)
    if demo.can_skip and demo.counting is None:
        skip_button(c, game.back, nav.skip)
    elif demo.clock_exercise:
        c.button(nav.skip, "Exit practice", game.back)
    if demo.clock_exercise:
        c.button(nav.retry, "Retry step  [R]", partial(game.lesson_step, demo.step),
                 GOLD if demo.needs_retry else TILE, INK if demo.needs_retry else WHITE, picture="replay")
        prompt_ring(c, demo, nav.retry, demo.needs_retry, GOLD)
    if demo.step:
        c.button(nav.back, "< Back", partial(game.lesson_step, demo.step - 1), picture="back")
    elif demo.counting:
        c.button(nav.back, "< Back", game.review_counting, picture="back")
    label = "Go to board   >" if demo.step == demo.last_step else "Next   >"
    if (demo.counting or demo.vote) and demo.step < demo.last_step and not demo.step_matched:
        label = "Show me   >"
    if demo.clock_exercise and not demo.step_matched:
        c.button(nav.next, "Skip step   >", game.lesson_next)
    elif n != BOOT_CAMP or demo.powered:
        c.button(nav.next, label, game.lesson_next, MINT, INK)


def resistor(x, y, vertical=False):
    """Generate a horizontal or vertical zigzag centered on the schematic symbol."""
    zig = [(-24, 0)] + [(k * 6, 7 * (-1) ** k) for k in range(-3, 4)] + [(24, 0)]
    if vertical:
        return [(x + dy, y + dx) for dx, dy in zig]
    return [(x + dx, y + dy) for dx, dy in zig]


def current_path(c, points, phase, active=True, *, arrow=None, resistors=()):
    """Draw a conducting or idle branch and animate charge through its resistors."""
    pg.draw.lines(c.screen, FOAM if active else EDGE, False, points, 3)
    if active:
        # Pick a straight run for the still arrow so it doesn't point along a resistor zigzag.
        if c.reduced_motion and arrow:
            points = arrow
        pulse(c.screen, points, phase, steady=c.reduced_motion, resistors=resistors)


def draw_loop(c, demo, n, alt, phase, now):
    """Lay out the supply, return and component branches for a circuit example."""
    center(c, "+", (623, 409), 25, SUN)
    center(c, "−", (1076, 409), 25, FOAM)
    if n == 6:
        parallel_resistors(c, demo, alt, phase)
        return
    # A single pulse splits at the fork. Only conducting branches carry it to the return.
    parallel = n == 4
    active = n == 2 or not alt or (n == 4 and not demo.second_open)
    current_path(c, [(642, 409), (689, 409)], phase / 0.10, active)
    current_path(c, [(1011, 409), (1058, 409)], (phase - 0.90) / 0.10, active)
    for lane in (381, 450) if parallel else (409,):
        draw_branch(c, demo, n, alt, lane, phase, now)
    if parallel:
        for x in (689, 1011):
            pg.draw.circle(c.screen, SUN, (x, 409), 5)


def parallel_resistors(c, demo, parallel, phase):
    """Rejoin the resistor paths before lighting their shared LED."""
    fork, merge = (695, 409), (914, 409)
    current_path(c, [(642, 409), fork], phase / 0.12)
    spread = round(37 * pier_practice.position(c, demo, "fork", parallel, .32))
    lanes = (409 - spread, 409 + spread) if parallel else (409 - spread,)
    for index, y in enumerate(lanes):
        zigzag = resistor(805, y)
        path = [fork, (fork[0], y), *zigzag, (merge[0], y), merge]
        current_path(
            c, path, (phase - 0.12) / 0.58, arrow=path[-3:-1], resistors=((2, 10),)
        )
        # Heat rises from below each symbol. Reveal the second value in
        # the gap once it clears both the upper branch and its sparks.
        if not index or spread >= 33:
            center(c, "680 Ω", (805, y - 24), 16)
    if parallel:
        for node in (fork, merge):
            pg.draw.circle(c.screen, SUN, node, 5)
    progress = (phase - 0.70) / 0.30
    end = (1058, 409)
    pg.draw.line(c.screen, FOAM, merge, end, 3)
    signal_lamp(c, demo, 982, 409, c.reduced_motion or progress >= 0.46, 0.46 <= progress < 0.65,
                "A", paths=(True, parallel))
    center(c, "LED", (982, 373), 15, FOAM)
    path = ((1010, 409), end) if c.reduced_motion else (merge, end)
    pulse(c.screen, path, progress, steady=c.reduced_motion)


def draw_branch(c, demo, n, alt, lane, phase, now):
    """Show how the selected switch configuration affects one LED path."""
    switched = n in PIER_SWITCHES
    on = not demo.second_open if lane == 450 else not (alt and (n == 1 or switched))
    points = [(689, 409)]
    spans = []

    def add_resistor(x):
        """Append the resistor symbol and mark its span for the current animation."""
        start = len(points)
        points.extend(resistor(x, lane))
        spans.append((start, len(points) - 1))

    if lane != 409:
        points.append((689, lane))
    if switched:
        points.extend([(717, lane), (799, lane)])
    if n == 2:
        base, extra = series_lesson.resistances(demo.level)
        add_resistor(751)
        center(c, f"{base} Ω", (751, lane - 32), 18, series_lesson.RESISTORS)
        if alt:
            add_resistor(853)
            center(c, f"{extra} Ω", (853, lane - 32), 18, series_lesson.RESISTORS)
        center(c, "LED", (939, lane - 32), 18, series_lesson.LAMP)
    else:
        x = 744 if n == 1 else 854
        add_resistor(x)
    if lane != 409:
        points.append((1011, lane))
    points.append((1011, 409))
    current_path(c, points, (phase - 0.10) / 0.80, on, arrow=((968, lane), (1008, lane)), resistors=spans)
    if switched:
        pier_practice.lever(c, demo, lane, not on)
    pin = "A1" if lane == 381 else "A2" if lane == 450 else "A"
    frame = demo.lamp_frame(pin, on and (n != 2 or alt), now)
    signal_lamp(c, demo, 905 if n == 1 else 939, lane, on, 0.70 <= phase < 0.82, pin,
                dim=n == 2 and alt, frame=frame)
    if n == 4:
        center(c, pin, (897, lane - 18), 15, SUN if on else WHITE)
        center(c, "K" + pin[-1], (982, lane - 18), 15, FOAM)


def strip_demo(c, demo, phase):
    """Show the same column orientation and five-hole groups as the playable board."""
    _, _, col, row = demo.contact
    joined = demo.bridge_column == col
    label = f"{ROWS[row]}{col + 1}"
    center(c, f"Tracing {label}", (685, 344), 16, SUN, True)
    center(c, "10 connected holes" if joined else "5 connected holes", (685, 381), 17, MINT)
    if joined:
        note = "The jumper joins A–E to F–J. Try a neighboring column."
    elif demo.alternate:
        note = f"The jumper only joins column {demo.bridge_column + 1}. This strip stays separate."
    else:
        note = "The center gap keeps A–E separate from F–J."
    wrap(c, note, (592, 407, 204, 80), 16, WHITE, 4)
    c.button(pier_practice.ACTION, "Remove bridge" if demo.alternate else "Bridge gap", demo.bridge_gap, MINT, INK)
    point = pier_practice.point

    pg.draw.rect(c.screen, "#b7b4a9", (815, 314, 294, 244), border_radius=9)
    pg.draw.rect(c.screen, "#eeeae0", (815, 310, 294, 244), border_radius=9)
    c.box((819, 431, 286, 19), "#d1cdc2")
    c.box((819, 430, 286, 2), "#bcb9ae")
    c.box((819, 450, 286, 2), "#fffdf3")
    first, last = (0, 9) if joined else (0, 4) if row < 5 else (5, 9)
    start, end = point(col, first), point(col, last)
    pg.draw.line(c.screen, "#78cfb6", start, end, 13)
    for r in range(10):
        center(c, ROWS[r].lower(), (832, point(col, r)[1]), 14, INK)
    for column in pier_practice.COLUMNS:
        x = point(column, 0)[0]
        center(c, column + 1, (x, 323), 14, INK, column == col)
        for r in range(10):
            h = hole(0, column, r)
            pos = point(column, r)
            if demo.connected(h):
                pg.draw.circle(c.screen, "#157660", pos, 8)
            else:
                c.box((pos[0] - 5, pos[1] - 5, 10, 10), "#b0aea3")
            c.box((pos[0] - 3, pos[1] - 3, 6, 6), INK)
            hit = pg.Rect(0, 0, 32, 19)
            hit.center = pos
            c.targets.append((hit, partial(demo.trace_hole, h)))
    pier_practice.bridge(c, demo)
    pier_practice.trace(c, col, row, start, end, phase)


@cache
def vertical_resistor(ohms):
    """Turn the inventory part so its band colors can be compared with the board."""
    part = pg.Surface((54, 18), pg.SRCALPHA)
    draw_resistor(part, ohms)
    return pg.transform.scale(pg.transform.rotate(part, -90), (25, 66))


def divider_demo(c, demo, phase):
    """Connect the meter across the lower resistor and show its share of the supply."""
    bottom = 2000 if demo.alternate else 1000
    voltage = 5 * bottom / (1000 + bottom)
    tap, ground = (721, 409), (721, 475)
    # Only the resistor chain carries current. Neither sensing lead gets a pulse.
    path = [
        (663, 343),
        (721, 343),
        *resistor(721, 376, True),
        tap,
        *resistor(721, 442, True),
        ground,
        (663, 475),
    ]
    pg.draw.lines(c.screen, FOAM, False, path, 3)
    for y, ohms in ((376, 1000), (442, bottom)):
        c.screen.blit(vertical_resistor(ohms), (709, y - 33))
        center(c, f"{ohms // 1000} kΩ", (651, y), 17)
    hot = pg.Rect(698, 413, 46, 59)
    pg.draw.rect(c.screen, MINT, hot, 2, border_radius=5)
    c.targets.append((hot, demo.toggle))
    center(c, "5 V", (632, 343), 16, SUN)
    center(c, "0 V", (632, 475), 16, FOAM)
    center(c, "M", (766, 389), 18, SUN)
    shown = pier_practice.position(c, demo, "scale", voltage)
    instrument(c, (834, 351, 265, 116), "M to ground", shown, f"{voltage:.2f} V", leads_left=True)
    pier_practice.contact_glint(c, demo, hot.inflate(5, 5))
    for start, bends, ink in (
        (tap, [(779, 409), (797, 391), (853, 391)], "#ff7064"),
        (ground, [(779, 475), (827, 427), (853, 427)], "#8595b6"),
    ):
        pg.draw.lines(c.screen, "#060f1e", False, [start, *bends], 7)
        pg.draw.lines(c.screen, ink, False, [start, *bends], 4)
        pg.draw.circle(c.screen, SUN if start == tap else FOAM, start, 5)
        pg.draw.circle(c.screen, ink, bends[-1], 4)
    if c.reduced_motion:
        pulse(c.screen, path[:2], 0, steady=True)
    else:
        pulse(c.screen, path, phase, resistors=((2, 10), (12, 20)))
    share = "2/3" if demo.alternate else "1/2"
    center(c, f"{share} of the supply voltage", (960, 518), 17, FOAM)


def passive_demo(c, demo, n, phase, now):
    """Choose the strip, loop or measurement example for the current lesson."""
    if n == 0:
        strip_demo(c, demo, phase)
        return
    alt = int(demo.alternate)
    if n in PIER_SWITCHES:
        # Cover both lever positions, including the open tip above the wire.
        for j, lever in enumerate(PIER_SWITCHES[n]):
            opened = demo.second_open if j else alt
            color = GOLD if opened else MINT
            c.targets.append((lever, partial(demo.toggle_path, j)))
            pg.draw.rect(c.screen, color, lever, 2, border_radius=6)
            center(c, f"[{j + 1}]", (658, lever.centery if n == 4 else 373), 16, color)
        if n == 3:
            center(c, "Switch open" if alt else "Switch closed", (688, 517), 17, MINT)
    else:
        changes = {
            1: ("Reverse LED", "Flip back"),
            2: ("Add 220 Ω [Space]", "Remove 220 Ω [Space]"),
            5: ("Try 2,000 ohms", "Try 1,000 ohms"),
            6: ("Add second path", "Use one path"),
        }
        c.button(pier_practice.ACTION, changes[n][alt], demo.toggle, MINT, INK)
    if n == 5:
        divider_demo(c, demo, phase)
        return
    draw_loop(c, demo, n, alt, phase, now)
    if n == 4:
        for x, name, opened in ((708, "Red A1", alt), (983, "Green A2", demo.second_open)):
            center(c, f"{name}   •   {'OFF' if opened else 'ON'}", (x, 517), 17, FOAM if opened else SUN)
        return
    if n == 1:
        # The bar marks the cathode. Flip it along with the terminals on the lamp.
        c.targets.append((pg.Rect(835, 357, 140, 103), demo.toggle))
        # The two pin names pass each other on different arcs above the lamp.
        pose = pier_practice.position(c, demo, "polarity", alt, .42)
        arc = round(64 * pose * (1 - pose))
        travel = round(104 * pose)
        center(c, "+ A", (853 + travel, 370 - arc), 19, SUN)
        center(c, "− K", (957 - travel, 370 + arc), 19, FOAM)
        cathode = 905 + (-32 if alt else 32)
        c.box((cathode - 2, 392, 5, 35), SUN)
        center(c, ("Forward", "Reversed")[alt], (905, 455), 16, MUTED)
    if n == 2:
        series_lesson.draw(c, demo)
        pier_practice.contact_glint(c, demo, (821, 397, 63, 24))
        return
    if n == 6:
        value = 680 // (1 + alt)
        c.box((799, 490, 303, 56), "#092a31", EDGE)
        center(c, f"{value} Ω", (851, 518), 19, MINT)
        scale_bar(c, (906, 512, 176, 12), pier_practice.position(c, demo, "scale", value / 680))
        return
    states = ("Lamp on", "Lamp off")
    center(c, states[alt], (945, 517), 17, FOAM)


def pin_row(module):
    """Module, receiving contacts, driving contacts and a compact function."""
    pins = module.pins
    if module.op:
        out = pins[-1]
        terms = pins[:-1]
        expr = {
            "COPY": "Copies I",
            "MASK": "I AND NOT J",
            "NOT": f"Flips {terms[0]} when enabled",
        }.get(module.op, f" {module.op} ".join(terms))
        if module.label == "MCU • program":
            expr = "Runs selected program"
        labels = (*terms, *(p for p, _ in module.supply))
        return module.label, "  ".join(labels), out, expr
    if pins[0].startswith("D"):
        return module.label, pins[0], pins[1], f"Stores {pins[0]} on Tick"
    if module.led:
        return module.label, "  ".join(pins), "–", f"+ {pins[0]} in     − {pins[1]} out"
    if module.ohms:
        return module.label, "  ".join(pins), "–", "Limits current"
    return module.label, module.power or "–", "  ".join(pins), "Button sets 0 or 1"


def pin_voltage(c, top, outputs):
    """Show the trainer's 5 V and 0 V logic levels on separate rows."""
    c.box((467, top, 244, 52), DEEP, EDGE)
    c.text("Output voltage", 480, top, 14, WHITE)
    rows = {1: top + 25, 0: top + 43}
    left, right = 586, 686
    for bit, label, volts, color in ((1, "HIGH", "5 V", YELLOW), (0, "LOW", "0 V", MUTED)):
        y = rows[bit]
        c.text(f"{bit}  {label}", 480, y - 8, 14, color)
        c.text(volts, 552, y - 8, 14, FOAM)
        for x in range(left, 702, 8):
            c.box((x, y, 4, 2), EDGE)
    spacing = (right - left) / len(outputs)
    for i, (pin, bit) in enumerate(outputs.items()):
        x = round(left + (i + 0.5) * spacing)
        color = YELLOW if bit else LOW_TRACE
        center(c, pin, (x, top + 9), 14, WHITE)
        pg.draw.line(c.screen, EDGE, (x, rows[1]), (x, rows[0]), 2)
        for y in rows.values():
            c.box((x - 3, y - 3, 7, 7), EDGE)
        y = rows[bit]
        lead = round(spacing * 0.39)
        pg.draw.line(c.screen, color, (x - lead, y), (x + lead, y), 3)
        c.box((x - 9, y - 8, 19, 17), color)
        center(c, bit, (x, y), 14, INK if bit else WHITE)


def nano_reference(game, module, values, top, program):
    """Keep the powered example and the real input sources in separate columns."""
    c = game.c
    mounted = has_board_view(game, module)
    if mounted and (setup := practice_setup(game, module)) and setup[0] != game.pin_setting:
        c.button((381, top - 51, 166, 33), "Copy to practice", partial(game.select_pin_demo, module), SEA)
    board = pg.Rect(98, top + 24, 258, 104)
    c.screen.blit(nano_image(board.size, True), board)
    center(c, "Practice Nano", (board.centerx, top + 9), 16, PRINT, True)
    c.box((368, top, 344, 24), PRINT)
    page = game.pins["V"][1] + 1 if mounted else None
    last = f"Board B{page}" if mounted else "Function"
    for x, word in ((402, "Header"), (464, "Pin"), (538, "Practice"), (651, last)):
        center(c, word, (x, top + 12), 15, WHITE)
    names = {"V": "Power", "G": "Ground", "I": "Input", "J": "Inhibit", "E": "Output"}
    for j, pin in enumerate(module.pins):
        y = top + 24 + j * 23
        bit = values.get(pin)
        color = RUBY if pin == "V" else "#76e9b6" if bit else PRINT
        x, py = nano_pad(board, pin)
        pg.draw.circle(c.screen, PAPER, (x, py), 7)
        pg.draw.circle(c.screen, color, (x, py), 5)
        alias_y = py + (17 if py < board.centery else -17)
        c.box((x - 7, alias_y - 9, 14, 18), DEEP)
        center(c, pin, (x, alias_y), 14, WHITE)
        c.box((368, y, 344, 23), TINT if j % 2 == 0 else PAPER)
        center(c, NANO_NAMES[pin], (402, y + 12), 15, RUBY if pin == "V" else PRINT)
        center(c, pin, (464, y + 12), 15, PRINT)
        reading = {"V": "5 V", "G": "0 V"}.get(pin, f"{bit}  {'High' if bit else 'Low'}")
        if pin in ("I", "J"):
            cell = pg.Rect(494, y + 1, 88, 21)
            mask = 1 << (len(module.pins) - 2 - j)
            c.box(cell, SEA if not cell.collidepoint(game.pointer) else PRINT)
            c.targets.append((cell, partial(flip_pin, game, module, mask)))
            center(c, reading, cell.center, 15, WHITE)
        else:
            center(c, reading, (538, y + 12), 15, PRINT)
        if mounted:
            c.box((591, y, 121, 23), DEEP if j % 2 == 0 else SEA)
            text, ink = ("Conflict", GOLD) if game.circuit.short else nano_reading(game, module, pin)
            center(c, text, (651, y + 12), 15, ink)
        else:
            center(c, names[pin], (651, y + 12), 15, PRINT)
    note = module_notes(module)
    if program:
        source = "Lesson" if game.sheet_return == "lesson" else "Loaded"
        note = f"{source} program    {program}    •    {PROGRAM_RULES[program]}"
    elif game.sheet_return == "lesson" and game.number == BOOT_CAMP and not game.example.powered:
        note = "Practice assumes power. Connect both supply leads back in the lesson."
    c.text(note, 98, top + 145, 15, PRINT, width=614)


def pin_diagram(game, top):
    """Try one part in isolation without changing the lesson, board or target table."""
    c, module = game.c, game.sheet_module
    if module.led:
        led_practice(game, module, top)
        return
    pins = trainer_pins(module)
    passive = bool(module.ohms)
    memory = module.label == "D flip-flop"
    buttons = module.is_button
    inputs = [p.board for p in pins if p.kind == ("Output" if buttons else "Input")]
    bits = tuple((game.pin_setting >> i) & 1 for i in reversed(range(len(inputs))))
    values = dict(zip(inputs, bits))
    if module.op:
        program = None
        if module.label == "MCU • program":
            program = game.example.program if game.sheet_return == "lesson" else game.program
        values[module.pins[-1]] = (
            programmed_output(program, bits[0]) if program else int(FUNCTIONS[module.op](bits))
        )
    if memory:
        values[module.pins[-1]] = game.pin_stored
    live = not passive or game.pin_setting == 0
    phase = ((game.now - game.pin_started) / 2.4) % 1

    def change():
        """Update a practice input only while its component sheet is still selected."""
        if game.sheet_module is not module:
            return
        game.pin_setting = (game.pin_setting + 1) % (2 if passive else 2 ** len(inputs))
        game.pin_started = game.now

    toggle_feed = partial(flip_pin, game, module, 0)
    if not module.is_controller and has_board_view(game, module) and (memory or len(game.level.table) > 4):
        setup = practice_setup(game, module)
        if setup is None:
            label = f"Sample {module.pins[0]}" if memory else "Sample inputs"
            center(c, label, (369, top - 33), 15, PRINT)
        elif (setup != (game.pin_setting, game.pin_enabled)
              or (memory and game.pin_stored != game.bits[module.pins[1]])):
            c.button((293, top - 51, 157, 33), "Copy to practice", partial(game.select_pin_demo, module), SEA)
        else:
            center(c, "Inputs copied", (369, top - 33), 15, PRINT)
    label = "Next input"
    if passive:
        label = "Open path" if live else "Close path"
    elif buttons and len(inputs) == 1:
        label = "Toggle button"
    if memory:
        d, q = module.pins
        label = f"Toggle {d}"
        c.button((463, top - 51, 81, 33), "Tick", toggle_feed, GOLD, INK)
    if buttons:
        if not game.pin_enabled:
            values.update(dict.fromkeys(module.pins))
        c.button((453, top - 51, 94, 33), "Cut power" if game.pin_enabled else "Power on", toggle_feed)
    if module.enable:
        if not game.pin_enabled:
            values[module.pins[-1]] = None
        c.button((453, top - 51, 94, 33), "Disable" if game.pin_enabled else "Enable", toggle_feed)
        label = "Flip input"
    c.button((558, top - 51, 151, 33), label, change, SEA, WHITE)
    if module.is_controller:
        nano_reference(game, module, values, top, program)
        return
    if module.op:
        out = module.pins[-1]
        gate_practice.draw_gate(game, top, module, bits, values[out])
        end = draw_pin_functions(c, (467, top), 244, pins)
        if values[out] is None:
            c.box((467, end + 4, 244, 52), DEEP)
            center(c, f"{out}   ?    No signal", (589, end + 30), 17, WHITE)
        else:
            pin_voltage(c, end + 4, {out: values[out]})
        return
    body = pg.Rect(202, top, 158, 116)
    leads = draw_pinout(c, body, pins, levels=values)
    center(c, module.label, (body.centerx, top + (17 if memory else 24)), 15, PRINT, True)
    state = bits if buttons else (live if passive else values[module.pins[-1]],)
    if memory:
        age = None if c.reduced_motion or game.pin_tick_at is None else game.time - game.pin_tick_at
        y = body.centery
        c.box((214, y - 24, 135, 51), DEEP)
        storage_cell(c.screen, body.center, (214, y), (348, y), (values[d], values[q]), capture_phase(age), large=True)
        center(c, f"{q} holds {values[q]}", (body.centerx, top + 99), 15, PRINT)
        c.targets.append((pg.Rect(106, y - 19, 105, 38), change))
    else:
        draw_live_part(c, module, (281, top + 58), state, powered=not buttons or game.pin_enabled)
    if passive:
        center(c, "Current flows" if live else "Open circuit", (281, top + 94), 15, PRINT)
    elif buttons:
        if len(bits) > 2:
            held = " ".join(pin for pin, bit in zip(module.pins, bits, strict=True) if bit)
            states = f"Held    {held}" if held else "All released"
        else:
            states = " • ".join(f"{pin} {'held' if bit else 'up'}" for pin, bit in zip(module.pins, bits, strict=True))
        center(c, states, (281, top + 94), 15, PRINT)
        for i in range(len(bits)):
            x = 281 + 2 * button_offset(i, len(bits))
            mask = 1 << (len(bits) - i - 1)
            face = pg.Rect(x - 16, top + 42, 32, 32)
            if bits[i]:
                draw_button_lock(c.screen, face)
            c.targets.append((face, partial(flip_pin, game, module, mask)))
    for pin in pins:
        lead = leads[pin.board]
        if buttons and pin.board == module.power:
            x, y = lead[0]
            center(c, "+5 V" if game.pin_enabled else "Open", (x - 29, y + 19), 15, RUBY)
            if game.pin_enabled and any(bits):
                pulse(c.screen, lead, phase, YELLOW, steady=c.reduced_motion, radius=5)
        elif values.get(pin.board):
            # Q holds its stored value independently of D until the player ticks.
            stage = phase if buttons or memory else phase * 2 - int(pin.kind == "Output")
            pulse(c.screen, lead, stage, steady=c.reduced_motion, radius=5)
    if passive and live:
        # Draw after both leads so the moving dot stays visible on its way out.
        left, right = (leads[p] for p in module.pins)
        path = list(right) if c.reduced_motion else [left[0], right[-1]]
        if module.ohms and not c.reduced_motion:
            path[1:1] = resistor_body(body.centerx, body.centery)
        pulse(
            c.screen,
            path,
            phase,
            steady=c.reduced_motion,
            radius=6,
            resistors=((1, 2),) if module.ohms else (),
        )
    end = draw_pin_functions(c, (467, top), 244, pins)
    outputs = {p.board: values[p.board] for p in pins if p.kind == "Output"}
    if buttons and not game.pin_enabled:
        c.box((467, end + 4, 244, 52), DEEP)
        name = " / ".join(module.pins)
        center(c, f"{name}   ?    No signal", (589, end + 30), 16, WHITE)
    elif outputs:
        pin_voltage(c, end + 4, outputs)
    note_top = top + 124
    if memory:
        c.box((98, note_top, 613, 32), DEEP, EDGE)
        clock_wave(c.screen, (110, note_top + 8, 76, 15), age)
        action = f"stays at {values[q]}" if values[d] == values[q] else f"changes from {values[q]} to {values[d]}"
        center(c, f"On Tick, {q} copies {d} and {action}.", (448, note_top + 16), 16, MINT)
        return
    wrap(c, module_notes(module), (98, note_top, 350 if outputs else 613, 704 - note_top), 15, PRINT, 2)


def module_notes(module):
    """Explain the displayed component's pins and behavior in beginner terms."""
    if module.label == "MCU • program":
        return "Power the Nano at 5V and GND. D4 (E) follows the selected program."
    if module.is_controller:
        return {
            "MASK": "D4 (E) copies D2 (I) while D3 (J) is low.",
            "COPY": "Connect 5V and GND to power the Nano. D4 (E) copies D2 (I).",
        }[module.op]
    if module.ohms:
        return "A resistor limits current. Either end can face the LED."
    return f"Wire {module.power} to red +. Press for 5 V or release for 0 V. Without power the output floats."


def practice_area(level):
    """The example sits below the fixed pin list and beside the target table."""
    count = 1 + len(level.modules)
    top = 180 + count * min(32, 288 // count)
    return pg.Rect(88, top + 1, 638, 750 - top)


def draw_datasheet(game):
    """A single page for the current challenge, independent of the live test."""
    if game.number == 14 and game.sheet_return in ("lesson", "selector"):
        from battery_quest.island import route_reference

        route_reference.draw(game)
        return
    c, level = game.c, game.level
    c.board_buttons = True
    c.box((65, 22, 1150, 740), PAPER)
    c.box((65, 22, 1150, 8), RUBY)
    explore = memory_rows.available(level)
    if explore:
        c.text("DATASHEET", 98, 49, 17, RUBY, True)
        clock_control(c, memory_rows.OPEN, "Try a row", game.open_memory_row, "Z", FOAM, 24)
    else:
        c.text("SIGNAL ISLAND    /    TRAINING MODULES", 98, 48, 15, RUBY, True)
    if tick_replay.available(game):
        c.button(tick_replay.OPEN, "Replay Tick  [V]", game.replay_tick, GOLD, INK, picture="play")
    if game.sheet_module.label == "D flip-flop":
        c.button(clock_lab.OPEN, "Clock lab  [C]", game.compare_memory, MINT, INK)
    elif game.sheet_module.is_controller:
        c.button(nano_lab.OPEN, "Nano pin map  [N]", game.explore_nano, MINT, INK)
    elif led_lab.available(game):
        c.button(led_lab.OPEN, "Current lab  [C]", game.compare_current, MINT, INK)
    else:
        c.text(f"SI-{display_number(game.number):02}     •     1 / 1", 871, 49, 16, PRINT)
    c.button((1031, 44, 150, 39), "Back [Esc]", game.back, picture="back")
    c.text(topic(game.number)[0], 97, 81, 28, PRINT)
    wrap(c, level.goal, (478, 85, 704, 40), 16, PRINT, 2)
    c.box((98, 128, 1084, 2), RUBY)
    c.text("1    Parts on the board", 98, 145, 15, RUBY, True)
    c.text("Up / Down    Select a part", 481, 145, 15, PRINT)
    gate_practice.target_heading(game)
    columns = (108, 274, 401, 520)
    pin_rows = [("Module", "Input labels", "Output labels", "Function"), *map(pin_row, level.modules)]
    height = min(32, 288 // len(pin_rows))
    cursor = 180 + (1 + level.modules.index(game.sheet_module)) * height
    cursor = round(c.menu.slide(c, "practice part row", cursor))
    for j, row in enumerate(pin_rows):
        y = 180 + j * height
        c.box((98, y, 614, height), PRINT if not j else (TINT if j % 2 else PAPER))
        if j:
            module = level.modules[j - 1]
            rect = pg.Rect(98, y, 614, height)
            c.targets.append((rect, partial(game.select_pin_demo, module)))
            if module is game.sheet_module:
                c.box(rect, "#d5ebf4")
            elif rect.collidepoint(game.pointer):
                pg.draw.rect(c.screen, EDGE, rect, 1)
        for x, label in zip(columns, row):
            c.text(label, x, y + (height - 19) // 2, 15, WHITE if not j else PRINT)
    c.box((98, cursor, 5, height), EDGE)
    for n, h in enumerate((16, 12, 8, 4)):
        c.box((84 + 3 * n, cursor + (height - h) // 2, 3, h), RUBY)
    end = practice_area(level).top - 1
    c.box((98, end, 614, 1), RULE)
    top = end + 65
    mounted = has_board_view(game, game.sheet_module)
    long_table = mounted and len(level.table) > 4
    if game.sheet_module.led:
        c.text("2    LED practice", 98, end + 23, 15, RUBY, True)
        c.text(fixture_name(game.sheet_module), 276, end + 22, 16, PRINT, width=128)
    elif game.sheet_module.is_controller:
        c.text("2    Arduino Nano Classic", 98, end + 23, 15, RUBY, True)
    elif game.sheet_module.op:
        c.text("2    Practice gate", 98, end + 23, 15, RUBY, True)
    elif long_table or game.sheet_module.label == "D flip-flop":
        c.text("2    Practice", 98, end + 23, 15, RUBY, True)
    else:
        c.text("2    Pin configuration", 98, end + 23, 15, RUBY, True)
        c.text("Practice only", 334, end + 23, 15, PRINT)
    pin_diagram(game, top)

    inputs = level.inputs.split()
    settings = game.example.bits if game.sheet_return == "lesson" else game.bits
    current = "".join(str(settings[k]) for k in inputs)
    labels = [*inputs, *level.outputs]
    live_nano = mounted and game.sheet_module.is_controller
    step = min(41, (328 if mounted else 409) // len(level.table))
    w = 440 / len(labels)
    divider = 742 + round(w * len(inputs))
    c.box((742, 180, 440, 31), PRINT)
    for j, text in enumerate(labels):
        center(c, text, (742 + round((j + 0.5) * w), 195), 15, WHITE)
    for index, row in enumerate(level.table):
        y = 211 + step * index
        bits = f"{index:0{len(inputs)}b}"
        c.box((742, y, 440, step), TINT if index % 2 == 0 else PAPER)
        if bits == current:
            c.box((742, y, 440, step), "#ffebc0")
            c.box((742, y, 5, step), RUBY)
        if explore:
            target = pg.Rect(742, y, 440, step)
            c.targets.append((target, partial(game.open_memory_row, index)))
            if target.collidepoint(c.pointer):
                pg.draw.rect(c.screen, EDGE, target, 2)
        for j, bit in enumerate(bits + row):
            center(
                c, bit, (742 + round((j + 0.5) * w), y + step // 2), 16, PRINT if j < len(inputs) else RUBY
            )
    end_table = 211 + step * len(level.table)
    c.box((divider, 211, 2, end_table - 211), RULE)
    c.box((742, end_table, 440, 1), RULE)
    note = "Black shows button settings. Red shows the expected outputs. 0 is low and 1 is high."
    if explore:
        note = "Click a row to try it. Red shows the targets."
        if not long_table or live_nano:
            note = "Click a row to try it. Black shows inputs and saved Q. Red shows lights and D, the bits to save."
    elif long_table and not live_nano:
        note = "Black shows inputs. Red shows the targets."
    elif game.number == 13:
        note = "Read L1 first, then L0. L1 counts twos and L0 counts ones. Binary 10 means two crates."
    wrap(c, note, (742, end_table + 11, 440, 56 if live_nano else 80), 15, PRINT, 3)
    draw_board_view(game)
    c.box((98, 704, 1084, 2), RUBY)
    footer = "Pin numbers refer to the trainer. Board shows the label printed by each contact."
    if keys := sheet_keys(game.sheet_module):
        controls = "     ".join(f"[{key}] {pin}" for key, (pin, _) in keys.items())
        if mounted and game.sheet_module.op and not live_nano and practice_setup(game, game.sheet_module):
            controls += "     [B] Copy board"
        footer = f"Practice keys    {controls}      Your circuit stays unchanged."
    c.text(footer, 98, 720, 15, PRINT, width=743)
    c.box((849, 721, 21, 16), "#ffebc0")
    source = "example" if game.sheet_return == "lesson" else "board"
    c.text(f"Highlighted row follows the {source}", 882, 719, 15, PRINT)
