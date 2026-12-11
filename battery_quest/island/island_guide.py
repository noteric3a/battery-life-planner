"""Free lessons and one-page references for the Signal Island trainer."""

from functools import cache, partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, MUTED, WHITE
from battery_quest.common.wiring import ROWS, hole, strip
from battery_quest.island import cove_levels, lagoon_levels
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, wrap
from battery_quest.island.island_binary import (
    CARGO_COUNT,
    COUNTING_INTRO,
    COUNTING_TITLE,
    CountingGuide,
    draw_counting,
)
from battery_quest.island.island_circuit import FUNCTIONS, programmed_output
from battery_quest.island.island_gauges import instrument, scale_bar
from battery_quest.island.island_levels import BOOT_CAMP
from battery_quest.island.island_nano import NANO_NAMES
from battery_quest.island.island_parts import button_offset, draw_live_part, nano_image, nano_pad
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
from battery_quest.island.island_pulse import CYAN, LOW_TRACE, YELLOW, clock_wave, pulse, resistor_body
from battery_quest.island.island_route import display_number
from battery_quest.island.island_scenery import dock_view, lesson_frame, pennant
from battery_quest.island.island_signals import digital_demo, lamp
from battery_quest.island.island_table import draw_and_practice
from battery_quest.island.island_trials import input_action

LESSON_SKIP = pg.Rect(142, 653, 192, 34)
LESSON_BACK = pg.Rect(851, 621, 108, 49)
LESSON_NEXT = pg.Rect(975, 621, 162, 49)

# The example uses the level's own specification, never the player's wires.
# Each prompt describes an experiment, without prescribing a wiring route.
TOPICS = (
    (
        "Breadboard strips",
        "Come look under my deck, crew. Each group of five holes in a column shares a metal clip. I run a jumper "
        "across the center gap when I need those two clips to share a signal.",
        "Pick a hole, then bridge the gap. Which holes join it?",
    ),
    (
        "LED polarity",
        "Cast off at the anode (A), through the LED, and out at the cathode (K). I keep a resistor anywhere "
        "along that same route so my lamp gets a manageable current.",
        "Reverse the LED in this protected circuit. Does it still light?",
    ),
    (
        "Limiting current",
        "I keep the lamp shipshape with a resistor in the loop. Take the volts across that resistor, divide by "
        "its ohms, and there’s my current in amps. The same current sails through the LED.",
        "The resistors share 3.2 V. Start with 100 Ω and add 220 Ω in series. What happens to the current?",
    ),
    (
        "Switches in series",
        "I can stop the whole loop with one click. Close the switch and we have a way through. Open it and the "
        "current comes to a halt all the way around.",
        "Click the switch in the loop to open it. Click again to close it.",
    ),
    (
        "Parallel branches",
        "I run one line to each buoy, and each branch gets the full supply voltage. Open one branch, give the "
        "other a look, and I’ll still have a light to steer by.",
        "Click the top switch. What happens to the other lamp?",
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
        "I’ll watch Y. A at 0? The switch inside NOT connects Y to VCC, at 5 V. A at 1? Y goes to ground. I "
        "follow the gold line to see when the LED gets power.",
        "Connect both rails, then toggle A to move the switch.",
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
        "Two checks. I use AND to find the pair 11. Then I flip its answer with NOT. That’s NAND. I get a 0 just "
        "for 11.",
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
        "I count one crate? XOR lights L0. I count two? AND lights L1 and L0 goes dark. That’s one pair and zero "
        "singles. I read L1 first, then L0.",
        "Compare one button with two. Read the number as L1 then L0.",
    ),
    (
        "A multiplexer",
        "Two channels. I want one at a time. C at 0 picks A. C at 1 picks B. What if I turn the other channel "
        "up? The one I picked should stay the same.",
        "Make A and B different. Toggle C to switch channels.",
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
    if number in lagoon_levels.TOPICS:
        return lagoon_levels.TOPICS[number]
    if number in cove_levels.TOPICS:
        return cove_levels.TOPICS[number]
    return TOPICS[number]


# A short series of observations for each new gate. Always free and skippable.
GATE_STEPS = {
    26: (
        ("1", "Hold Shift and click the button face. See my gold lock? A stays pressed."),
        ("0", "Shift-click again to release A. I’ll watch the lock and the light go out."),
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
        ("1", "Turn A on. I want the bit between the two NOTs. What is it?"),
        ("0", "Turn A off. Two flips again. Do I get my original bit back?"),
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
    37: (
        ("100", "Vote with A. That’s my one vote. Does it light the lamp?"),
        ("101", "Add C. Now I count two. Check the lamp."),
        ("111", "Add B. All three. I still have a majority."),
        ("110", "Release C. I’ve still got A and B. Do two votes work this way too?"),
    ),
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
        ("1", "Press Tick again. I carry into Q1 as Q0 returns to 0."),
        ("0", "Turn A off and press Tick. I hold both bits on the pause."),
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
        ("10", "A on by itself. I expect NAND to stay high."),
        ("11", "Add B. AND gives me 1. What does NOT do with it?"),
        ("01", "Turn A off. I’ll check that the flipped result goes high again."),
    ),
    12: (
        ("100", "Turn A on. I have a call. The weather’s clear."),
        ("101", "Turn C on. Storm warning. Can I still send the boat?"),
        ("111", "Add B. Two requests now. Does the storm still stop me?"),
        ("110", "Turn C off. Clear again. I’ll check the final AND."),
    ),
    13: (
        ("10", "Load one crate with A. I’m looking for the ones lamp."),
        ("11", "Add B. Now I have a pair. Watch L1."),
        ("01", "Unload A. Back to one. Which gate shows me that single crate?"),
    ),
    14: (
        ("100", "Turn A on. C is at 0, so I’m listening to A."),
        ("101", "Turn C on. Now I’m listening to B. What happens to A’s signal?"),
        ("111", "Turn B on. I’ll follow that lower path to the lamp."),
        ("011", "Switch A off. I’m still listening to B. Does the lamp change?"),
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
        self.exercises = GATE_STEPS.get(index, ())
        self.first_exercise = int(index in (7, 8, BOOT_CAMP, 38))
        self.program = "Copy"
        self.bits = dict.fromkeys(level.inputs.split(), 0)
        self.alternate = False
        self.step = 0
        self.can_skip = True
        self.started = None
        self.clocked = False
        self.powered = index not in (7, BOOT_CAMP)
        self.contact = hole(0, 5, 1)
        self.bridge_column = None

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

    def go_to(self, step):
        """Restore the starting state for the selected page so it can be replayed."""
        if not 0 <= step <= self.last_step:
            return
        if step > self.step:
            self.can_skip = False
        self.step = step
        self.started = None
        if not self.exercises:
            self.alternate = step > 0
            self.bridge_column = self.contact[2] if self.index == 0 and self.alternate else None
            return
        self.powered = self.index not in (7, BOOT_CAMP) or step > 0
        if self.level.programmable:
            self.program = "Invert" if step else "Copy"
        self.alternate = self.index == 26 and step == self.last_step
        self.bits = dict.fromkeys(self.bits, 0)
        completed = max(0, step - self.first_exercise)
        for pattern, _ in self.exercises[:completed]:
            self.set_inputs(map(int, pattern))
            if "Q0" in self.bits:
                self.tick()
        self.clocked = False

    def coach(self, opening):
        """Explain the current page and help a player who tries inputs out of order."""
        if not self.exercises:
            return PASSIVE_RESULTS[self.index] if self.step else opening
        if self.table_practice:
            return "One pair per row. I pick one, check L, then try the next."
        if self.level.programmable and self.step == 0:
            return "Please leave A off while I change programs. I need the sign to take its cue at 0."
        if self.index == BOOT_CAMP and self.step == 0:
            if self.powered:
                return "I have power. Now A can give its own cue at D2. Please follow that cue to D4."
            return "First my power leads, please. Connect 5V (V) to + and GND (G) to −."
        if not self.powered:
            return "I need both rails first. Click Connect rails to feed 5 V to VCC and connect GND."
        if self.index == 7 and self.step == 0:
            return "My rails are connected. A’s at 0. Which gold path reaches the LED?"
        if self.index == 26:
            if self.alternate:
                return "Floating. What if I reconnect the lead? See if A sets the voltage again."
            if self.step == self.last_step:
                return "I got 0 V when I let go. Disconnect the lead. What reading do I get from a floating pin?"
        if self.step == self.last_step:
            if self.index == 8:
                return "I’ll hold A and B with Shift-click. Do I see the same result in Truth table / live test?"
            return "Try any combination, or take it to the board."
        exercise = self.step - self.first_exercise
        target, text = self.exercises[exercise]
        previous = self.exercises[exercise - 1][0] if exercise else "0" * len(target)
        actual = "".join(str(self.bits[pin]) for pin in self.buttons)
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
        if self.powered and not self.alternate and 0 <= exercise < len(self.exercises):
            action = input_action(self.bits, self.exercises[exercise][0])
            if action and (action[0] != "Tick" or not self.clocked):
                return action

    @property
    def clock_step(self):
        """Expose the next action only for examples that store a bit."""
        if "Q0" in self.bits:
            return self.next_input

    def next_setting(self):
        """Describe the remaining input adjustment, or return an empty prompt."""
        if self.table_practice:
            return "Read a truth table"
        if self.level.programmable and self.step == 0:
            return "Load a program"
        if self.index == BOOT_CAMP and self.step == 0:
            return "The Nano is powered" if self.powered else "Power the Nano"
        if not self.powered:
            return "Connect power"
        if self.index == 26 and self.alternate:
            return "Reconnect lead"
        if action := self.next_input:
            if self.index == 26:
                return "Release button A" if self.bits["A"] else "Hold button A"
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
        if self.index == BOOT_CAMP and not self.powered:
            return {"L": None}
        if self.level.programmable:
            return {"L": programmed_output(self.program, self.bits["A"])}
        index = int("".join(map(str, self.bits.values())), 2)
        return dict(zip(self.level.outputs, map(int, self.level.table[index]), strict=True))

    def toggle(self, name=None):
        """Change an input or toggle the practice circuit's alternate connection."""
        self.started = None
        self.clocked = False
        if name is None:
            self.alternate = not self.alternate
            return
        self.bits[name] ^= 1

    def shift_click_button(self):
        """Practice holding or releasing A with the same gesture as the breadboard."""
        if pg.key.get_mods() & pg.KMOD_SHIFT:
            self.toggle("A")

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
        """Connect or remove both supply leads in the inverter demonstration."""
        self.powered = not self.powered
        self.started = None

    def tick(self):
        """Capture each D value in its Q bit while keeping the current page open."""
        self.started = None
        self.clocked = True
        next_bits = {"Q" + p[1:]: v for p, v in self.result.items() if p.startswith("D")}
        self.bits.update(next_bits)


def skip_button(c, back):
    """Draw the compact lesson bypass with a small pixel expression."""
    # A pixel face avoids missing emoji glyphs in SDL's platform fonts.
    rect = LESSON_SKIP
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


def lesson_dialogue(c, heading, prompt, progress):
    """Float the guide's instruction above the diagram without covering its controls."""
    bubble = pg.Rect(559, 204, 578, 96)
    for extra, ink in ((4, DEEP), (2, "#d6934c"), (0, "#fff8df")):
        pg.draw.rect(c.screen, ink, bubble.inflate(2 * extra, 2 * extra), border_radius=9)
        tail = [(563, 242 - extra), (538 - extra, 261), (563, 267 + extra)]
        pg.draw.polygon(c.screen, ink, tail)
    c.box((579, 219, 25, 25), "#885328")
    c.box((579, 217, 25, 25), GOLD)
    c.box((590, 222, 4, 9), INK)
    c.box((590, 233, 4, 4), INK)
    c.text(heading, 618, 220, 18, INK, True)
    center(c, progress, (1047, 229), 16, "#704624")
    wrap(c, prompt, (579, 251, 537, 45), 17, INK, 3)


def draw_lesson(game):
    """Present the illustrated concept and controls for the current experiment."""
    c, n, demo = game.c, game.number, game.example
    title, words, prompt = topic(n)
    if demo.counting_active:
        title, words = COUNTING_TITLE, COUNTING_INTRO
    coast = game.coast
    lesson_frame(c, (104, 74, 1072, 636), coast)
    c.text(game.guide.upper(), 142, 111, 16, coast.accent, True)
    label = (
        f"Level {display_number(n)}    /    {game.level.title}"
        if n
        else f"Tutorial    /    {game.level.title}"
    )
    c.text(label, 487, 108, 17, FOAM)
    c.text("No star cost", 1017, 108, 16, SUN)
    c.text(title, 142, 161, 23, SUN, True)
    pennant(c, coast, 1136, 171)
    dock_view(c, coast, (142, 201, 385, 181), game.now)
    game.portrait(334, 369)
    wrap(c, words, (142, 396, 385, 186), 19, WHITE, 6)
    if demo.bits:
        c.button((559, 621, 198, 49), "Mini datasheet", game.datasheet, FOAM, INK)
    if demo.counting_active:
        counting = demo.counting
        lesson_dialogue(c, counting.heading, counting.prompt, counting.progress)
        draw_counting(c, counting)
        if counting.can_skip:
            skip_button(c, game.back)
        if counting.page:
            c.button(LESSON_BACK, "<   Back", game.review_counting)
        c.button(LESSON_NEXT, counting.next_label, game.advance_counting, MINT, INK)
        return
    c.box((559, 308, 578, 307 if n == 7 else 269), DEEP, EDGE)
    lesson_dialogue(
        c, demo.next_setting() or "Try it", demo.coach(prompt),
        f"Step {demo.step + 1} of {demo.last_step + 1}",
    )
    if demo.started is None:
        demo.started = game.now
    elapsed = game.now - demo.started
    phase = (elapsed / 2.6) % 1
    if demo.bits:
        age = elapsed if demo.clocked and not c.reduced_motion else None
        if demo.table_practice:
            draw_and_practice(game, phase)
        else:
            digital_demo(c, demo, n, phase, tick_age=age)
        if "Q0" not in demo.bits:
            legend_y = 603 if n == 7 else 555
            center(c, "1  High · 5 V", (665, legend_y), 15, YELLOW)
            center(c, "0  Low · 0 V", (848, legend_y), 15, MUTED)
            center(c, "?  Floating", (1031, legend_y), 15, MUTED)
    else:
        passive_demo(c, demo, n, phase)
    if demo.can_skip and demo.counting is None:
        skip_button(c, game.back)
    if demo.step:
        c.button(LESSON_BACK, "<   Back", partial(game.lesson_step, demo.step - 1))
    elif demo.counting:
        c.button(LESSON_BACK, "<   Back", game.review_counting)
    label = "Go to board   >" if demo.step == demo.last_step else "Next   >"
    if n != BOOT_CAMP or demo.powered:
        c.button(LESSON_NEXT, label, game.lesson_next, MINT, INK)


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


def draw_loop(c, n, alt, phase):
    """Lay out the supply, return and component branches for a circuit example."""
    center(c, "+", (623, 409), 25, SUN)
    center(c, "−", (1076, 409), 25, FOAM)
    if n == 6:
        parallel_resistors(c, alt, phase)
        return
    # A single pulse splits at the fork. Only conducting branches carry it to the return.
    parallel = n == 4
    active = n in (2, 4) or not alt
    current_path(c, [(642, 409), (689, 409)], phase / 0.10, active)
    current_path(c, [(1011, 409), (1058, 409)], (phase - 0.90) / 0.10, active)
    for lane in (381, 450) if parallel else (409,):
        draw_branch(c, n, alt, lane, phase)
    if parallel:
        for x in (689, 1011):
            pg.draw.circle(c.screen, SUN, (x, 409), 5)


def parallel_resistors(c, parallel, phase):
    """Rejoin the resistor paths before lighting their shared LED."""
    fork, merge = (695, 409), (914, 409)
    current_path(c, [(642, 409), fork], phase / 0.12)
    for y in (372, 446) if parallel else (409,):
        zigzag = resistor(805, y)
        path = [fork, (fork[0], y), *zigzag, (merge[0], y), merge]
        current_path(
            c, path, (phase - 0.12) / 0.58, arrow=path[-3:-1], resistors=((2, 10),)
        )
        center(c, "680 Ω", (805, y - 24), 16)
    if parallel:
        for node in (fork, merge):
            pg.draw.circle(c.screen, SUN, node, 5)
    progress = (phase - 0.70) / 0.30
    end = (1058, 409)
    pg.draw.line(c.screen, FOAM, merge, end, 3)
    lamp(c, 982, 409, c.reduced_motion or progress >= 0.46, 0.46 <= progress < 0.65)
    center(c, "LED", (982, 373), 15, FOAM)
    path = ((1010, 409), end) if c.reduced_motion else (merge, end)
    pulse(c.screen, path, progress, steady=c.reduced_motion)


def draw_branch(c, n, alt, lane, phase):
    """Show how the selected switch configuration affects one LED path."""
    switched = n == 3 or (n == 4 and lane == 381)
    on = not (alt and (n == 1 or switched))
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
        add_resistor(751)
        center(c, "100 Ω", (751, lane - 32), 16)
        if alt:
            add_resistor(853)
            center(c, "220 Ω", (853, lane - 32), 16)
    else:
        x = 744 if n == 1 else 854
        add_resistor(x)
    if lane != 409:
        points.append((1011, lane))
    points.append((1011, 409))
    current_path(c, points, (phase - 0.10) / 0.80, on, arrow=((968, lane), (1008, lane)), resistors=spans)
    if switched:
        if not on:
            c.box((717, lane - 3, 82, 7), DEEP)
            pg.draw.line(c.screen, SUN, (717, lane), (799, lane - 32), 4)
        for x in (717, 799):
            pg.draw.circle(c.screen, FOAM, (x, lane), 6)
    lamp(c, 905 if n == 1 else 939, lane, on, 0.70 <= phase < 0.82, dim=n == 2 and alt)
    if n == 4:
        center(c, "1" if lane == 381 else "2", (939, lane), 15, INK if on else WHITE)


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
    c.button(
        (592, 496, 183, 44), "Remove bridge" if demo.alternate else "Bridge gap", demo.bridge_gap, MINT, INK
    )

    def point(column, r):
        """Map a demonstration socket to the miniature board, including the center gap."""
        return 860 + (column - 2) * 35, 342 + r * 19 + (27 if r >= 5 else 0)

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
    for column in range(2, 9):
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
    if demo.alternate:
        a, b = point(demo.bridge_column, 4), point(demo.bridge_column, 5)
        for width, color in ((8, INK), (4, "#b93923")):
            pg.draw.line(c.screen, color, a, b, width)
        for tip in (a, b):
            pg.draw.circle(c.screen, INK, tip, 6)
            pg.draw.circle(c.screen, "#e06138", tip, 4)
    pulse(c.screen, [start, end], phase, CYAN, steady=c.reduced_motion, radius=6)
    pg.draw.circle(c.screen, "#a5520e", point(col, row), 11, 3)
    pg.draw.circle(c.screen, GOLD, point(col, row), 9, 2)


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
    instrument(c, (834, 351, 265, 116), "M to ground", voltage, f"{voltage:.2f} V", leads_left=True)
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


def passive_demo(c, demo, n, phase):
    """Choose the strip, loop or measurement example for the current lesson."""
    if n == 0:
        strip_demo(c, demo, phase)
        return
    alt = int(demo.alternate)
    if n in (3, 4):
        # Cover both lever positions, including the open tip above the wire.
        lane = 409 if n == 3 else 381
        lever = pg.Rect(704, lane - 42, 108, 56)
        c.targets.append((lever, demo.toggle))
        pg.draw.rect(c.screen, MINT, lever, 2, border_radius=6)
        center(c, "Switch open" if alt else "Switch closed", (688, 517), 17, MINT)
    else:
        changes = {
            1: ("Reverse LED", "Flip back"),
            2: ("Add 220 Ω", "Remove 220 Ω"),
            5: ("Try 2,000 ohms", "Try 1,000 ohms"),
            6: ("Add second path", "Use one path"),
        }
        c.button((592, 496, 183, 44), changes[n][alt], demo.toggle, MINT, INK)
    if n == 5:
        divider_demo(c, demo, phase)
        return
    draw_loop(c, n, alt, phase)
    if n == 1:
        # The bar marks the cathode. Flip it along with the terminals on the lamp.
        c.targets.append((pg.Rect(835, 357, 140, 103), demo.toggle))
        for x, pin in zip((853, 957), ("AK", "KA")[alt]):
            center(c, pin, (x, 382), 18, SUN)
        cathode = 905 + (-32 if alt else 32)
        c.box((cathode - 2, 392, 5, 35), SUN)
        center(c, ("Forward", "Reversed")[alt], (905, 455), 16, MUTED)
    if n in (2, 6):
        if n == 2:
            total = 100 + 220 * alt
            value, limit, unit = 3200 // total, 32, "mA"
            center(c, f"3.2 V / {total} Ω", (848, 462), 17, SUN)
        else:
            value, limit, unit = 680 // (1 + alt), 680, "Ω"
        c.box((799, 490, 303, 56), "#092a31", EDGE)
        center(c, f"{value} {unit}", (851, 518), 20, MINT)
        scale_bar(c, (906, 512, 176, 12), value / limit)
        return
    states = ("Both lamps on", "Only lamp 2 is on") if n == 4 else ("Lamp on", "Lamp off")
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
            "NOT": f"NOT {terms[0]}",
        }.get(module.op, f" {module.op} ".join(terms))
        if module.label == "MCU • program":
            expr = "Runs selected program"
        labels = (*terms, *(p for p, _ in module.supply))
        return module.label, "  ".join(labels), out, expr
    if pins[0].startswith("D"):
        return module.label, pins[0], pins[1], f"Stores {pins[0]} on Tick"
    if module.led:
        return module.label, "  ".join(pins), "–", "Anode / cathode"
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


def nano_reference(c, module, values, top):
    """Show the powered Nano and the real header pins used in this practice circuit."""
    names = {"V": "Regulated 5 V", "G": "Ground", "I": "Input", "J": "Inhibit", "E": "Output"}
    board = pg.Rect(98, top + 22, 346, 139)
    c.screen.blit(nano_image(board.size, True), board)
    center(c, "Arduino Nano Classic", (board.centerx, top + 7), 16, PRINT, True)
    c.box((467, top, 244, 23), PRINT)
    for x, word in ((476, "Nano pin"), (550, "Lesson"), (615, "Reading")):
        c.text(word, x, top + 3, 14, WHITE)
    for j, pin in enumerate(module.pins):
        y = top + 23 + j * 22
        bit = values.get(pin)
        color = RUBY if pin == "V" else "#76e9b6" if bit else PRINT
        location = nano_pad(board, pin)
        pg.draw.circle(c.screen, PAPER, location, 8)
        pg.draw.circle(c.screen, color, location, 6)
        c.box((467, y, 244, 22), TINT)
        c.text(NANO_NAMES[pin], 476, y + 3, 14, RUBY if pin == "V" else PRINT)
        c.text(pin, 558, y + 3, 14, PRINT)
        reading = names[pin] if bit is None else f"{bit}  {'High' if bit else 'Low'}"
        c.text(reading, 615, y + 3, 14, PRINT)
    c.text(module_notes(module), 98, board.bottom + 8, 14, PRINT, width=610)


def pin_diagram(game, top):
    """Try one part in isolation without changing the lesson, board or target table."""
    c, module = game.c, game.sheet_module
    pins = trainer_pins(module)
    passive = bool(module.led or module.ohms)
    memory = module.label == "D flip-flop"
    buttons = bool(module.power and not module.ground)
    inputs = [p.board for p in pins if p.kind == ("Output" if buttons else "Input")]
    bits = tuple((game.pin_setting >> i) & 1 for i in reversed(range(len(inputs))))
    values = dict(zip(inputs, bits))
    if module.op:
        program = game.program if module.label == "MCU • program" else None
        values[module.pins[-1]] = (
            programmed_output(program, bits[0]) if program else int(FUNCTIONS[module.op](bits))
        )
    if memory:
        values[module.pins[-1]] = game.pin_stored
    live = not passive or game.pin_setting == 0
    phase = ((game.now - game.pin_started) / 2.4) % 1

    def change(mask=None):
        """Update a practice input only while its component sheet is still selected."""
        if game.sheet_module is not module:
            return
        if mask is None:
            game.pin_setting = (game.pin_setting + 1) % (2 if passive else 2 ** len(inputs))
        else:
            game.pin_setting ^= mask
        game.pin_started = game.now

    def tick():
        """Clock the displayed example and restart the pin transition animation."""
        if game.sheet_module is not module:
            return
        # Toggle D and Tick can arrive together before the next redraw.
        game.pin_stored = game.pin_setting
        game.pin_started = game.now
        game.pin_tick_at = game.time

    label = "Next input"
    if passive:
        label = "Open path" if live else "Close path"
    elif buttons and len(inputs) == 1:
        label = "Toggle button"
    if memory:
        label = "Toggle D"
        c.button((463, top - 51, 81, 33), "Tick", tick, GOLD, INK)
    c.button((558, top - 51, 151, 33), label, change, SEA, WHITE)
    if module.is_controller:
        nano_reference(c, module, values, top)
        return
    body = pg.Rect(202, top, 158, 116)
    leads = draw_pinout(c, body, pins, levels=values)
    center(c, module.label, (body.centerx, top + 24), 15, PRINT, True)
    state = bits if buttons else (live if passive else values[module.pins[-1]],)
    draw_live_part(c, module, (281, top + 58), state)
    if passive:
        center(c, "Current flows" if live else "Open circuit", (281, top + 94), 15, PRINT)
    elif buttons:
        center(c, "Click to toggle", (281, top + 94), 15, PRINT)
        for i in range(len(bits)):
            x = 281 + 2 * button_offset(i, len(bits))
            mask = 1 << (len(bits) - i - 1)
            c.targets.append((pg.Rect(x - 16, top + 42, 32, 32), partial(change, mask)))
    for pin in pins:
        lead = leads[pin.board]
        if buttons and pin.board == module.power:
            x, y = lead[0]
            center(c, "+5 V", (x - 29, y + 19), 15, RUBY)
            if any(bits):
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
    if outputs:
        pin_voltage(c, end + 4, outputs)
    note_top = top + 124
    if memory:
        age = None if c.reduced_motion or game.pin_tick_at is None else game.time - game.pin_tick_at
        c.box((98, note_top, 350, 25), DEEP, EDGE)
        clock_wave(c.screen, (110, note_top + 5, 76, 15), age)
        center(c, "Rising edge copies D into Q", (314, note_top + 12), 14, MINT)
        note_top += 28
    wrap(c, module_notes(module), (98, note_top, 350 if outputs else 613, 704 - note_top), 15, PRINT, 2)


def module_notes(module):
    """Explain the displayed component's pins and behavior in beginner terms."""
    if module.label == "MCU • program":
        return "Power the Nano at 5V and GND. D4 (E) follows the selected program."
    if module.op:
        return {
            "MASK": "D4 (E) copies D2 (I) while D3 (J) is low.",
            "COPY": "5V and GND run the Nano. D2 (I) reads A as a voltage relative to GND.",
            "NOT": "Connect VCC to + and GND to −. Y flips A.",
            "AND": "Connect VCC and GND. A and B must both be high to make Y high.",
            "OR": "Connect VCC and GND. Either input high makes Y high.",
            "XOR": "Connect VCC and GND. Y is high when A and B differ.",
            "NAND": "Connect VCC and GND. Y is low only when both inputs are high.",
            "NOR": "Connect VCC and GND. Y is high only when both inputs are low.",
        }[module.op]
    if module.pins[0].startswith("D"):
        return "Q holds that value until the next Tick."
    if module.led:
        return "Current enters at A and leaves at K. Add a series resistor to limit the current."
    if module.ohms:
        return "A resistor limits current. Either end can face the LED."
    return "Connect VIN to +5 V. Press for 5 V at the output, then release for 0 V."


def draw_datasheet(game):
    """A single page for the current challenge, independent of the live test."""
    c, level = game.c, game.level
    c.box((65, 22, 1150, 740), PAPER)
    c.box((65, 22, 1150, 8), RUBY)
    c.text("SIGNAL ISLAND    /    TRAINING MODULES", 98, 48, 15, RUBY, True)
    c.text(f"SI-{display_number(game.number):02}     •     1 / 1", 871, 49, 16, PRINT)
    c.button((1031, 44, 150, 39), "Back", game.back)
    c.text(topic(game.number)[0], 97, 81, 28, PRINT)
    wrap(c, level.goal, (478, 85, 704, 40), 16, PRINT, 2)
    c.box((98, 128, 1084, 2), RUBY)
    c.text("1    Parts on the board", 98, 145, 15, RUBY, True)
    c.text("Select a part for its pinout", 481, 145, 15, PRINT)
    c.text("3    Target function table", 742, 145, 15, RUBY, True)
    columns = (108, 274, 401, 520)
    pin_rows = [("Module", "Input labels", "Output labels", "Function"), *map(pin_row, level.modules)]
    height = min(32, 288 // len(pin_rows))
    for j, row in enumerate(pin_rows):
        y = 180 + j * height
        c.box((98, y, 614, height), PRINT if not j else (TINT if j % 2 else PAPER))
        if j:
            module = level.modules[j - 1]
            rect = pg.Rect(98, y, 614, height)
            c.targets.append((rect, partial(game.select_pin_demo, module)))
            if module is game.sheet_module:
                c.box(rect, "#d5ebf4")
                c.box((98, y, 5, height), EDGE)
            elif rect.collidepoint(game.pointer):
                pg.draw.rect(c.screen, EDGE, rect, 1)
        for x, label in zip(columns, row):
            c.text(label, x, y + (height - 19) // 2, 15, WHITE if not j else PRINT)
    end = 180 + len(pin_rows) * height
    c.box((98, end, 614, 1), RULE)
    top = end + 65
    c.text("2    Pin configuration", 98, end + 23, 15, RUBY, True)
    c.text("Practice only", 334, end + 23, 15, PRINT)
    pin_diagram(game, top)

    inputs = level.inputs.split()
    settings = game.example.bits if game.sheet_return == "lesson" else game.bits
    current = "".join(str(settings[k]) for k in inputs)
    labels = [*inputs, *level.outputs]
    step = min(41, 409 // len(level.table))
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
        for j, bit in enumerate(bits + row):
            center(
                c, bit, (742 + round((j + 0.5) * w), y + step // 2), 16, PRINT if j < len(inputs) else RUBY
            )
    end_table = 211 + step * len(level.table)
    c.box((divider, 211, 2, end_table - 211), RULE)
    c.box((742, end_table, 440, 1), RULE)
    note = "Black shows button settings. Red shows the expected beacon values. 0 is low and 1 is high."
    if game.number == 13:
        note = "Read L1 first, then L0. L1 counts twos and L0 counts ones. Binary 10 means two crates."
    elif game.number == 20:
        note = "Read each pair as twos then ones. Q is the count now, L shows it and D is the next count. Tick copies both D bits to Q together."
    elif "Q0" in level.pins:
        note = "Black shows inputs and current Q. Red shows lights and D. All Q bits take their D values together on Tick."
    wrap(c, note, (742, end_table + 11, 440, 80), 15, PRINT, 3)
    c.box((98, 704, 1084, 2), RUBY)
    c.text(
        "Pin numbers refer to the trainer. Board shows the label printed by each contact.",
        98,
        720,
        15,
        PRINT,
    )
    c.box((849, 721, 21, 16), "#ffebc0")
    source = "example" if game.sheet_return == "lesson" else "board"
    c.text(f"Highlighted row follows the {source}", 882, 719, 15, PRINT)
