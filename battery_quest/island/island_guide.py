"""Free lessons and one-page references for the Signal Island trainer."""

from functools import partial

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
from battery_quest.island.island_circuit import FUNCTIONS
from battery_quest.island.island_levels import BOOT_CAMP
from battery_quest.island.island_nano import NANO_NAMES
from battery_quest.island.island_parts import draw_live_part, nano_image, nano_pad
from battery_quest.island.island_pulse import CYAN, YELLOW, clock_wave, pulse, resistor_body
from battery_quest.island.island_route import display_number
from battery_quest.island.island_scenery import dock_view, lesson_frame, pennant
from battery_quest.island.island_signals import digital_demo, lamp
from battery_quest.island.island_trials import input_action

LESSON_BACK = pg.Rect(851, 621, 108, 49)
LESSON_NEXT = pg.Rect(975, 621, 162, 49)

# The example uses the level's own specification, never the player's wires.
# Each prompt describes an experiment, without prescribing a wiring route.
TOPICS = (
    (
        "Breadboard strips",
        "I’ll show you the metal clips under my board. Each group of five holes in a numbered column shares one "
        "clip. I use a jumper when I want to join separate clips, like the ones across the center gap.",
        "Pick a hole, then bridge the gap. Which holes join it?",
    ),
    (
        "LED polarity",
        "I check which way my LED faces before I set sail. Current enters at the anode (A) and leaves at the "
        "cathode (K). I put a resistor anywhere along that same path to limit the current.",
        "Reverse the LED in this protected circuit. Does it still light?",
    ),
    (
        "Limiting current",
        "I keep my lamp’s current in check with a resistor. To find the current in amps, I divide the voltage "
        "across that resistor by its resistance in ohms. In series I get that same current through the LED.",
        "The resistors share 3.2 V. Start with 100 Ω and add 220 Ω in series. What happens to the current?",
    ),
    (
        "Switches in series",
        "I can stop the whole loop with one switch. When I close it, current has a route through. When I open "
        "it, I leave a gap that stops the current everywhere in the loop.",
        "Click the switch in the loop to open it. Click again to close it.",
    ),
    (
        "Parallel branches",
        "I give each buoy its own route across the supply. Each parallel branch gets the full voltage. If I open "
        "one branch, I can still steer by the light on the other.",
        "Click the top switch. What happens to the other lamp?",
    ),
    (
        "Voltage dividers",
        "I need half the supply for my tide gauge. With two resistors in series, each takes a share of the "
        "voltage. When their resistances are equal, I read half the supply across the bottom one.",
        "1 kΩ means 1,000 ohms. Try 2 kΩ on the bottom.",
    ),
    (
        "Parallel resistance",
        "I like a second route through the reef. Adding a parallel path lowers the total resistance. With two "
        "equal resistors, I get half the resistance of either one alone.",
        "Add a second path. Watch the combined resistance change.",
    ),
    (
        "The NOT gate",
        "I trace one bit into NOT and watch it flip. At A = 0 I get 1 at the output. At A = 1 I get 0.",
        "Toggle A. Watch the beacon show the opposite value.",
    ),
    (
        "The two-input AND gate",
        "I’m checking for two keys at once. AND gives me a 1 when both inputs are 1. Try leaving one at 0 and "
        "see if I get anything out.",
        "Turn on A, then B. Turn either one off and watch L.",
    ),
    (
        "Chaining OR gates",
        "I hear a call as soon as either input to OR is 1. Two calls still count. I’ll pass that answer to "
        "another OR so I can listen for a third caller.",
        "Try one call, then all three. When does the beacon go dark?",
    ),
    (
        "Odd parity",
        "I ask XOR if two inputs differ. Different gives me 1. Two raised flags give me 0. A second XOR lets me "
        "count which of the three-flag patterns has an odd number raised.",
        "Turn on one, two, then three flags. Look for the pattern.",
    ),
    (
        "Building NAND",
        "I say NAND as two moves. Find AND, then flip it. I can get a 0 only when both inputs were on to begin with.",
        "Set A and B to 1. What changes when you release just one?",
    ),
    (
        "A veto signal",
        "I’ll test for either launch request with OR. NOT gives me a safe signal when the storm warning is low. "
        "Now I want AND to check that I have a request and safe water.",
        "Leave A on and toggle the storm sensor C.",
    ),
    (
        "A half adder",
        "I count each button as one crate. XOR lights L0 for one crate. AND lights L1 when both buttons are on, "
        "so I carry the pair into the twos place. I read L1 before L0.",
        "Compare one button with two. Read the number as L1 then L0.",
    ),
    (
        "A multiplexer",
        "I use a multiplexer to choose a channel. C at 0 sends me A. C at 1 sends me B. I can change the other "
        "input while the selected channel stays the same.",
        "Make A and B different. Toggle C to switch channels.",
    ),
    (
        "Power and input",
        "I connect 5V and GND to keep my Nano running. Then I send A to D2 (I) as its own cue. The Nano reads D2 "
        "relative to GND and copies the bit to D4 (E).",
        "Try the powered example. Change A and watch the copy.",
    ),
    (
        "An input mask",
        "I let I through to E while J is low. When J goes high, I hold E low. My programming stays the same, so "
        "swapping the input pins changes which cue does what.",
        "Turn on A, then use B to block and release the signal.",
    ),
    (
        "Emergency override",
        "I’ve set a separate entrance for the rescue cue. I’ll use OR to let either the controller’s result or C "
        "light my beacon. Each signal gets its own input.",
        "Set B to block A. Can you still light L with C?",
    ),
    (
        "Storing the opposite",
        "I keep one bit in each flip-flop. I set the next value at D. On a rising clock edge, Q copies D. "
        "Between ticks I can change D and Q holds its pose.",
        "Press Tick, change A and compare D0 with Q0. Tick again.",
    ),
    (
        "Feedback and toggling",
        "I feed the stored bit back through XOR to prepare its next move. XOR with 0 holds the bit, and XOR with "
        "1 flips it. I’ll call Tick when it’s time to store the result.",
        "Turn A on and tick twice. Turn A off and tick again.",
    ),
    (
        "Finite state machines",
        "I choreograph four poses with two bits. Q1 is worth two and Q0 is worth one. Both flip-flops take their "
        "cues on the same tick, so I get one coordinated move.",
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
        ("1", "Press A. A high signal can light the LED through a resistor."),
        ("0", "Press A again. What happens when both ends are at 0 V?"),
    ),
    27: (
        ("10", "Turn on A alone. Is one input enough?"),
        ("11", "Turn on B too. Does OR stay on?"),
        ("01", "Turn off A. B alone still gives a high output."),
    ),
    28: (
        ("10", "Turn on A. Compare this result with OR."),
        ("11", "Turn on B too. XOR treats matching inputs differently."),
        ("01", "Release A. Do the two signals match now?"),
    ),
    29: (
        ("10", "Switch A on. Is the output still high?"),
        ("11", "Add B. Compare the result with AND."),
        ("01", "Release A. NAND is high again."),
    ),
    30: (
        ("01", "Turn B on. One high input is enough to turn NOR off."),
        ("11", "Add A. Can two high inputs turn the light back on?"),
        ("00", "Release both buttons. Look for the only setting that lights L."),
    ),
    31: (
        ("1", "Turn on A. Read the value between the two inverters."),
        ("0", "Turn A off. What does the second flip restore?"),
    ),
    32: (
        ("10", "Put a boat in space A. Follow the busy signal through NOT."),
        ("00", "Clear space A. Watch NOT turn a 0 into a 1."),
    ),
    33: (
        ("10", "Request passage with A while the tide is low."),
        ("11", "Raise the warning B. What happens to the safe signal?"),
        ("01", "Release A. Can the warning open the lock on its own?"),
    ),
    34: (
        ("10", "Raise only A. Which gate spots the difference?"),
        ("11", "Raise B too. Watch the match light come on."),
        ("00", "Lower both flags. Do they still match?"),
    ),
    35: (
        ("1", "Press A. Follow both branches. Which light gets a 1?"),
        ("0", "Release A. Watch the two lights trade places."),
    ),
    36: (
        ("10", "Call with A. B is 0, so the call goes to L0."),
        ("11", "Keep A on and press B. Which light gets the call now?"),
        ("01", "Release A. Can B light a channel without a call?"),
    ),
    37: (
        ("100", "Vote with A. Can a single voter light the lamp?"),
        ("101", "Add C to reach two votes. Which light switches on?"),
        ("111", "Add B too. Three votes still make a majority."),
        ("110", "Release C. A and B can win without it."),
    ),
    38: (
        ("1", "Turn on A and watch the MCU copy it. What does NOT do next?"),
        ("0", "Switch A off. Follow the low signal into the inverter."),
    ),
    39: (
        ("100", "Turn on A. Is the MCU output enough on its own?"),
        ("101", "Turn on C too. Watch the AND gate pass the request."),
        ("111", "Add B. Does the MCU still let the request through?"),
    ),
    40: (
        ("1", "Turn A on. Compare D0 with Q0 before pressing Tick."),
        ("0", "Turn A off. The lamp waits for Tick. Try it."),
    ),
    41: (
        ("", "Compare Q0 and D0. Press Tick to store the opposite bit."),
        ("", "The new Q0 feeds back to NOT. Tick again to flip it back."),
    ),
    42: (
        ("10", "Set A on and B off. Press Tick to flip the bit."),
        ("11", "Turn B on too. Press Tick. Does the bit still flip?"),
        ("10", "Release B and press Tick to let the bit flip again."),
    ),
    43: (
        ("10", "Turn A on and press Tick. Which bit stores A?"),
        ("11", "Turn B on and tick again. Now both bits are set."),
        ("01", "Release A and press Tick. Which bit holds its value?"),
    ),
    44: (
        ("10", "Turn on A only. Press Tick to store a 1 at Q0."),
        ("11", "Turn on B too. Press Tick. Where did the old Q0 go?"),
        ("11", "Leave both on. Press Tick again. What reaches Q1?"),
    ),
    45: (
        ("1", "Turn A on. Tick and compare the two bits."),
        ("1", "Tick again. Does a 1 in Q0 make the twos bit flip?"),
        ("0", "Turn A off and press Tick. Both bits should hold."),
    ),
    7: (
        ("1", "A starts at 0, so L is on. Turn A on."),
        ("0", "See the opposite result? Turn A off again."),
    ),
    8: (
        ("10", "Turn on just A. Will one key open the door?"),
        ("11", "One key was not enough. Now turn on B too."),
        ("01", "Both keys worked! Leave B on and switch A off."),
    ),
    9: (
        ("100", "Turn on A alone. One call is enough."),
        ("110", "Add B. OR stays on with two callers."),
        ("111", "Now add C. The second OR hears that call too."),
    ),
    10: (
        ("100", "Turn on just A. One flag gives 1."),
        ("110", "Add B. Two flags cancel. Compare that with OR."),
        ("111", "Now add C. Three is odd, so the light returns."),
    ),
    11: (
        ("10", "Turn on A alone. NAND stays on."),
        ("11", "Turn on B too. AND is now 1. What does NOT do?"),
        ("01", "Turn A off. Watch the inverted result."),
    ),
    12: (
        ("100", "Turn on A to request a launch in clear weather."),
        ("101", "Keep A on. Turn on storm sensor C. Can the boat leave?"),
        ("111", "Add a request from B. Can two captains override the storm?"),
        ("110", "Clear the storm by turning off C. Watch the final AND gate."),
    ),
    13: (
        ("10", "Load one crate with A. Which light shows one?"),
        ("11", "Add a second crate with B. Watch the carry light L1."),
        ("01", "Unload A. Which gate detects the one remaining crate?"),
    ),
    14: (
        ("100", "Turn A on. With C off, the selector listens to A."),
        ("101", "Turn C on to select B. Does A still reach the lamp?"),
        ("111", "Turn on B. Follow the lower path through the gates."),
        ("011", "Switch A off. Does it matter while B is selected?"),
    ),
    BOOT_CAMP: (
        ("1", "Press A to send 5 V to D2. The Nano copies that high signal to D4."),
        ("0", "Release A. D2 reads 0 V and the lamp goes dark. The Nano still has power."),
    ),
    16: (
        ("10", "Turn on A to send a request to I."),
        ("11", "Turn on B too. Watch the stop signal at J block the request."),
        ("10", "Release B. Does the request get through again?"),
    ),
    17: (
        ("100", "Turn on A. Follow the request through the MCU and OR."),
        ("110", "Use B to block the request. Check the chip output E."),
        ("111", "Turn C on. Which path lights L while E stays low?"),
        ("011", "Turn A off. Can the emergency signal work on its own?"),
    ),
    # On memory levels these are the button settings at a clock edge.
    # Changing an input alone never counts as observing a stored value.
    18: (
        ("0", "Set A to 0 so NOT sends 1 to D0. Press Tick to store it."),
        ("1", "Set A to 1. Q0 waits while D0 changes. Tick to store 0."),
    ),
    19: (
        ("1", "Turn on A. Press Tick to flip the stored bit."),
        ("1", "Keep A on. Press Tick again. Watch Q0 feed back into XOR."),
        ("0", "Turn A off and press Tick. Why does Q0 stay the same?"),
    ),
    20: (
        ("10", "Start the counter. Watch the ones bit change from 0 to 1."),
        ("10", "Tick from 01 to 10. The ones bit resets and carries into the twos bit."),
        ("10", "Tick to reach 11. Only the ones bit flips this time."),
        ("10", "One more Tick. With just two bits, 11 wraps back to 00."),
        ("11", "Block the count with B. Tick to see both bits hold."),
    ),
}


class Example:
    """An isolated preview. Switching a lesson input never changes the real test."""

    def __init__(self, level, index=None):
        """Prepare the lesson's practice inputs, guided steps and breadboard selection."""
        self.index = index
        self.level = level
        self.counting = CountingGuide() if index == CARGO_COUNT else None
        self.bits = dict.fromkeys(level.inputs.split(), 0)
        self.changed = False
        self.alternate = False
        self.step = 0
        self.started = None
        self.clocked = False
        self.powered = index != BOOT_CAMP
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

    def coach(self, n):
        """Explain the current gate experiment and prompt for the next input pattern."""
        if n == BOOT_CAMP and not self.powered:
            return "Connect 5V (V) to + and GND (G) to −. These two leads power the Nano."
        steps = GATE_STEPS[n]
        if self.step >= len(steps):
            return "Try any combination, or take it to the board."
        target, text = steps[self.step]
        previous = steps[self.step - 1][0] if self.step else "0" * len(target)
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
        """Find the next input action needed to reach the guided example."""
        steps = GATE_STEPS.get(self.index, ())
        if self.powered and self.step < len(steps):
            return input_action(self.bits, steps[self.step][0])

    @property
    def clock_step(self):
        """Expose the next action only for examples that store a bit."""
        if "Q0" in self.bits:
            return self.next_input

    def next_setting(self):
        """Describe the remaining input adjustment, or return an empty prompt."""
        steps = GATE_STEPS.get(self.index, ())
        if self.index == BOOT_CAMP and not self.powered:
            return "Power the Nano"
        if self.step >= len(steps):
            return ""
        if action := self.next_input:
            return action[1]
        return ""

    @property
    def buttons(self):
        """List the player-controlled inputs, excluding bits stored by the circuit."""
        return [pin for pin in self.bits if not pin.startswith("Q")]

    def advance(self, *, tick=False):
        """Credit a matching input pattern after any required clock edge."""
        n = self.index
        if n not in GATE_STEPS or self.step >= len(GATE_STEPS[n]) or ("Q0" in self.bits and not tick):
            return
        bits = "".join(str(self.bits[name]) for name in self.buttons)
        if bits == GATE_STEPS[n][self.step][0]:
            self.step += 1

    def connect_nano(self):
        """Connect the two supply leads without changing the practice button."""
        self.powered = True
        self.started = None

    @property
    def result(self):
        """Look up the output bits for the current inputs and stored state."""
        if self.index == BOOT_CAMP and not self.powered:
            return {"L": None}
        index = int("".join(map(str, self.bits.values())), 2)
        return dict(zip(self.level.outputs, map(int, self.level.table[index]), strict=True))

    def toggle(self, name=None):
        """Change an input or switch between the two passive demonstrations."""
        self.changed = True
        self.started = None
        self.clocked = False
        if name is None:
            self.alternate = not self.alternate
            return
        self.bits[name] ^= 1
        self.advance()

    def tick(self):
        """Capture D values in the corresponding Q bits and advance the clock exercise."""
        self.changed = True
        self.started = None
        self.clocked = True
        next_bits = {"Q" + p[1:]: v for p, v in self.result.items() if p.startswith("D")}
        self.bits.update(next_bits)
        self.advance(tick=True)


def skip_button(c, back):
    """Draw the lesson bypass control with its pixel expression."""
    # A pixel face avoids missing emoji glyphs in SDL's platform fonts.
    rect = pg.Rect(142, 621, 282, 49)
    c.button(rect, "", back)
    x, y = c.button_face(rect).center
    center(c, "I already know this", (x - 18, y), 16)
    x += 95
    for w, h in ((26, 14), (22, 22), (14, 26)):
        c.box((x - w // 2, y - h // 2, w, h), GOLD)
    for dx in (-8, 2):
        c.box((x + dx, y - 5, 7, 2), INK)
        c.box((x + dx, y - 3, 3, 3), INK)
    c.box((x - 4, y + 4, 8, 2), INK)
    c.box((x - 6, y + 6, 2, 2), INK)
    c.box((x + 4, y + 6, 2, 2), INK)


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
    c.box((559, 222, 578, 355), DEEP, EDGE)
    c.text("TRY IT", 589, 248, 16, MINT, True)
    if n in GATE_STEPS:
        prompt = demo.coach(n)
        count = len(GATE_STEPS[n])
        c.text(f"{demo.step} / {count} tried", 980, 245, 16, SUN)
    wrap(c, prompt, (589, 280, 517, 56), 17, WHITE, 4)
    if setting := demo.next_setting():
        c.text(setting, 706, 245, 15, FOAM, width=258)
    if demo.started is None:
        demo.started = game.now
    elapsed = game.now - demo.started
    phase = (elapsed / 2.6) % 1
    if demo.bits:
        age = elapsed if demo.clocked and not c.reduced_motion else None
        digital_demo(c, demo, n, phase, tick_age=age)
        if "Q0" not in demo.bits:
            center(c, "1   High", (785, 555), 15, YELLOW)
            center(c, "0   Low", (911, 555), 15, CYAN)
    else:
        passive_demo(c, demo, n, phase)
    if demo.counting is None:
        skip_button(c, game.back)
    elif not demo.step:
        c.button(LESSON_BACK, "<   Back", game.review_counting)
    if demo.changed and demo.step >= len(GATE_STEPS.get(n, ())):
        c.button((891, 621, 246, 49), "Go to board   >", game.back, MINT, INK)
    elif demo.counting is None:
        center(c, "Follow the steps or skip", (1004, 645), 16, MUTED)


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
    # A single pulse splits at the fork. Only conducting branches carry it to the return.
    parallel = n == 4 or (n == 6 and alt)
    active = n in (2, 4, 6) or not alt
    current_path(c, [(642, 409), (689, 409)], phase / 0.10, active)
    current_path(c, [(1011, 409), (1058, 409)], (phase - 0.90) / 0.10, active)
    for lane in (381, 450) if parallel else (409,):
        draw_branch(c, n, alt, lane, phase)
    if parallel:
        for x in (689, 1011):
            pg.draw.circle(c.screen, SUN, (x, 409), 5)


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
        x = {1: 744, 3: 854, 4: 854, 6: 850}[n]
        add_resistor(x)
        if n == 6:
            center(c, "680 Ω", (x, lane - 25), 16)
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
    if n != 6:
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
        # The meter senses the center tap without drawing current.
        points = [
            (682, 345),
            (733, 345),
            *resistor(733, 377, True),
            (733, 409),
            *resistor(733, 441, True),
            (733, 473),
            (682, 473),
        ]
        current_path(c, points, phase, arrow=points[:2], resistors=((2, 10), (12, 20)))
        center(c, "5 V", (656, 345), 16, SUN)
        center(c, "0 V", (656, 473), 16, FOAM)
        center(c, "1 kΩ", (666, 377), 17)
        center(c, ("1 kΩ", "2 kΩ")[alt], (666, 441), 17)
        pg.draw.circle(c.screen, SUN, (733, 409), 5)
        pg.draw.line(c.screen, FOAM, (733, 409), (819, 409), 3)
        center(c, "M", (838, 409), 17, SUN)
        center(c, ("5 V × 1,000 / 2,000", "5 V × 2,000 / 3,000")[alt], (963, 408), 17)
        note = ("Meter reads 2.50 V", "Meter reads 3.33 V")[alt]
    else:
        draw_loop(c, n, alt, phase)
        if n == 1:
            for x, pin in zip((853, 957), ("AK", "KA")[alt]):
                center(c, pin, (x, 382), 18, SUN)
            center(c, ("Forward", "Reversed")[alt], (905, 455), 16, MUTED)
        elif n == 2:
            center(c, ("3.2 V / 100 Ω", "3.2 V / (100 + 220) Ω")[alt], (848, 462), 17, SUN)
        note = {
            1: ("Lamp on", "Lamp off"),
            2: ("32 mA", "10 mA"),
            3: ("Lamp on", "Lamp off"),
            4: ("Both lamps on", "Only lamp 2 is on"),
            6: ("680 Ω", "680 Ω / 2 = 340 Ω"),
        }[n][alt]
    center(c, note, (945, 517), 17, FOAM)


# These are trainer pin names. No physical package numbering or part ratings apply.
PAPER, PRINT, RUBY, RULE, TINT = "#fffefa", "#202e3b", "#ab2036", "#b9c5cb", "#edf1f3"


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
        return module.label, "  ".join(terms), out, expr
    if pins[0].startswith("D"):
        return module.label, pins[0], pins[1], f"Stores {pins[0]} on Tick"
    if module.led:
        return module.label, "  ".join(pins), "–", "Anode / cathode"
    if module.ohms:
        return module.label, "  ".join(pins), "–", "Limits current"
    return module.label, "–", "  ".join(pins), "Switch sets 0 or 1"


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
    name, incoming, outgoing, _ = pin_row(module)
    passive = bool(module.led or module.ohms)
    memory = module.pins[0].startswith("D")
    buttons = module.label.startswith("Button")
    pins = module.pins if buttons else module.pins[:-1]
    inputs = [p for p in pins if p not in ("V", "G")]
    bits = tuple(map(int, f"{game.pin_setting:0{len(inputs)}b}"))
    values = dict(zip(inputs, bits))
    if module.op:
        values[module.pins[-1]] = int(FUNCTIONS[module.op](bits))
    if memory:
        values[module.pins[-1]] = game.pin_stored
    if passive:
        incoming, outgoing = module.pins
    live = not passive or game.pin_setting == 0
    phase = ((game.now - game.pin_started) / 2.4) % 1

    def change():
        """Update a practice input only while its component sheet is still selected."""
        if game.sheet_module is not module:
            return
        game.pin_setting = (game.pin_setting + 1) % (2 ** len(inputs))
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
    if memory:
        label = "Toggle D"
        c.button((463, top - 51, 81, 33), "Tick", tick, GOLD, INK)
        age = None if c.reduced_motion or game.pin_tick_at is None else game.time - game.pin_tick_at
        c.box((467, top + 82, 242, 42), DEEP)
        clock_wave(c.screen, (479, top + 94, 76, 18), age)
        center(c, "Rising edge", (635, top + 103), 16, MINT)
    c.button((558, top - 51, 151, 33), label, change, SEA, WHITE)
    if module.is_controller:
        nano_reference(c, module, values, top)
        return
    c.box((202, top, 158, 116), TINT, PRINT)
    center(c, name, (281, top + 24), 15, PRINT, True)
    state = bits if buttons else (live if passive else values[module.pins[-1]],)
    draw_live_part(c, module, (281, top + 58), state)
    if passive:
        caption = "Current flows" if live else "Open circuit"
    else:
        caption = "1 high   /   0 low"
    center(c, caption, (281, top + 94), 15, PRINT)
    for labels, edge, direction in ((incoming.split(), 202, -1), (outgoing.split(), 360, 1)):
        if labels == ["–"]:
            continue
        for j, pin in enumerate(labels):
            y = top + round(116 * (j + 1) / (len(labels) + 1))
            x = edge + direction * 45
            start, end = sorted((x, edge))
            pg.draw.line(c.screen, PRINT, (start, y), (end, y), 3)
            pg.draw.circle(c.screen, RUBY, (x, y), 4)
            label = pin
            if not passive and pin in values:
                label = f"{pin}={values[pin]}"
            center(c, label, (x + direction * 28, y), 15, PRINT)
            if passive or pin in ("V", "G"):
                continue
            color = YELLOW if values[pin] else CYAN
            # Q holds its stored value independently of D until the player ticks.
            stage = phase if buttons or memory else (phase * 2 - int(direction > 0))
            pulse(c.screen, [(start, y), (end, y)], stage, color, steady=c.reduced_motion, radius=6)
    if passive and live:
        y = top + 58
        # Draw after both leads so the moving dot stays visible on its way out.
        start = 360 if c.reduced_motion else 157
        path = [(start, y), (405, y)]
        if module.ohms and not c.reduced_motion:
            path[1:1] = resistor_body(281, y)
        pulse(
            c.screen,
            path,
            phase,
            steady=c.reduced_motion,
            radius=6,
            resistors=((1, 2),) if module.ohms else (),
        )


def module_notes(module):
    """Explain the displayed component's pins and behavior in beginner terms."""
    if module.op:
        return {
            "MASK": "Power the Nano at 5V and GND. D4 (E) copies D2 (I) while D3 (J) is low.",
            "COPY": "5V and GND run the Nano. D2 (I) reads A as a voltage relative to GND.",
            "NOT": "The output is high when the input is low, and low when the input is high. Power is built in.",
            "AND": "Both inputs must be high for a high output. Either low input turns the output off. Power is built in.",
            "OR": "One or both inputs high gives a high output. Only two low inputs give a low output. Power is built in.",
            "XOR": "Different inputs give a high output. Matching inputs give a low output. Power is built in.",
            "NAND": "Only two high inputs give a low output. Every other pair gives a high output. Power is built in.",
            "NOR": "Only two low inputs give a high output. Either high input makes the output low. Power is built in.",
        }[module.op]
    if module.pins[0].startswith("D"):
        d, q = module.pins
        return f"Tick raises the clock from 0 to 1. At that instant, {q} copies {d} and holds it."
    if module.led:
        a, k = module.pins
        return f"{a} is the anode. {k} is the cathode. Run from a signal through the LED and a separate resistor to minus."
    if module.ohms:
        return (
            "A resistor limits current. Use one per LED. Either end can face the LED, on either side of it."
        )
    return "Each button sends 0 or 1 from its amber output. One output can feed several inputs. Keep outputs separate."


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
    c.text("1    Pin functions", 98, 145, 15, RUBY, True)
    c.text("Click a row to see its pinout", 481, 145, 15, PRINT)
    c.text("3    Target function table", 742, 145, 15, RUBY, True)
    columns = (108, 274, 412, 513)
    pin_rows = [("Module", "In / power", "Out", "Function"), *map(pin_row, level.modules)]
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
    c.text("2    Pin demo   ·   practice only", 98, end + 23, 15, RUBY, True)
    pin_diagram(game, top)
    wrap(c, module_notes(game.sheet_module), (467, top, 243, 136), 16, PRINT, 3)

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
        "Signal Island trainer pins only. Use the manufacturer's pinout for a physical chip.",
        98,
        720,
        15,
        PRINT,
    )
    c.box((849, 721, 21, 16), "#ffebc0")
    source = "example" if game.sheet_return == "lesson" else "board"
    c.text(f"Highlighted row follows the {source}", 882, 719, 15, PRINT)
