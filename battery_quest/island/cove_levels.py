"""Short controller and clock exercises leading up to the lighthouse counter.

IDs 38–45 are permanent save keys. The map interleaves them with the original
Chip Cove and Memory Point stops. In state tables the lights show the stored
bits first, followed by the D inputs that will be sampled together on Tick.
"""

from battery_quest.island.island_levels import (
    both,
    button,
    buttons,
    cpu,
    digital,
    inv,
    light,
    lights,
    memory,
    part,
    three,
    xor,
)

second_bit = part("D flip-flop", "D1 Q1")
two_lamps = "Connect Q0 to L0, K0 to R1 and R2 to −. Connect Q1 to L1, K1 to U1 and U2 to −."

LEVELS = (
    digital(
        "Exit sign",
        "Use the copy controller and NOT gate. Light L while A is off and turn it off when A is on.",
        "A tells us the stage is busy. The controller copies A to E. We need the exit sign to do the opposite.",
        "Use V and G for the controller supply. Put the NOT gate between the controller and the light.",
        "Connect + to V, − to G and A to I. Wire E to N1 and N to L. Return K through R1 and R2 to −.",
        (button, part("MCU • copy", "V G I E", "COPY"), inv, *light),
        "A",
        "L",
        "1 0",
    ),
    digital(
        "Curtain call",
        "Raise the curtain (L) only when A requests it, B is off and C confirms the stage is clear.",
        "The controller lets I through when J is low. Even with permission at E, we still need the crew’s signal C.",
        "A requests and B blocks. Use AND to check the controller’s answer and the crew’s signal together.",
        "Connect + to V, − to G, A to I and B to J. Wire E to P1, C to P2 and P to L. Join K to R1 and R2 to −.",
        (three, cpu, both, *light),
        "A B C",
        "L",
        "0 0 0 0 0 1 0 0",
    ),
    digital(
        "Freeze frame",
        "Store A on each Tick. The lamp L should show the saved value Q0 until the next Tick.",
        "D0 is waiting for the next beat. Q0 holds the last move. Change A and see which one changes right away.",
        "The button sets the next value at D0. The lamp must read the stored value at Q0.",
        "Wire A to D0 and Q0 to L. Connect K to R1 and R2 to −. Turn A on and press Tick.",
        (button, memory, *light),
        "A Q0",
        "L D0",
        "00 10 01 11",
    ),
    digital(
        "Backbeat",
        "Make L alternate on every Tick with no buttons. L shows Q0, and D0 must always be its opposite.",
        "Feed a copy of the stored bit back through NOT. The flip-flop waits for Tick, so we get one change per beat.",
        "Q0 can drive both the lamp and the input of NOT. Let the inverted signal choose the next bit.",
        "Wire Q0 to L and also to N1. Wire N to D0. Connect K to R1 and R2 to −. Tick twice.",
        (memory, inv, *light),
        "Q0",
        "L D0",
        "01 10",
    ),
    digital(
        "Pause button",
        "Flip Q0 on Tick only when A is on and B is off. Otherwise hold Q0. Use L to show Q0.",
        "The controller turns two buttons into one permission signal E. XOR can use that signal to flip a bit or leave it alone.",
        "The controller passes I while J is low. Feed E and the saved bit into XOR to decide the next bit.",
        "Connect + to V, − to G, A to I and B to J. Wire E to X1 and Q0 to X2. Wire X to D0.\n"
        "Give Q0 a second path to L. Connect K to R1 and R2 to −. Try Tick with A on, then add B to pause.",
        (buttons, cpu, xor, memory, *light),
        "A B Q0",
        "L D0",
        "00 11 00 11 01 10 00 11",
    ),
    digital(
        "Duet",
        "Capture A in Q0 and B in Q1 on the same Tick. L0 and L1 show the two saved bits.",
        "Two flip-flops share one beat. Read the lights from L1 to L0. A alone makes 01 and B alone makes 10 after Tick.",
        "Build two copies of the first memory circuit. Each light needs its own resistor and return to −.",
        "Connect A to D0 and B to D1. " + two_lamps,
        (buttons, memory, second_bit, *lights),
        "A B Q1 Q0",
        "L1 L0 D1 D0",
        "0000 0100 1000 1100 0010 0110 1010 1110 0001 0101 1001 1101 0011 0111 1011 1111",
    ),
    digital(
        "Echo step",
        "On Tick, put A XOR B in Q0 and move the old Q0 to Q1. Show Q0 on L0 and Q1 on L1.",
        "The green light repeats the red light one beat later. Both flip-flops read their inputs before either one changes.",
        "XOR supplies the new bit. The other flip-flop needs the previous bit, so feed it from the first flip-flop’s output.",
        "Send A to X1 and B to X2. Connect X to D0. Branch Q0 to D1 to delay that bit by one Tick.\n"
        + two_lamps,
        (buttons, xor, memory, second_bit, *lights),
        "A B Q1 Q0",
        "L1 L0 D1 D0",
        "0000 0110 1000 1110 0001 0111 1001 1111 0001 0111 1001 1111 0000 0110 1000 1110",
    ),
    digital(
        "Carry the beat",
        "Count 00, 01, 10, 11, then 00 on Tick while A is on. Hold when A is off. L1 and L0 show Q1 and Q0.",
        "To go from 01 to 10, both lights flip together. The twos bit flips only if we’re counting and the ones bit was already 1.",
        "XOR flips a bit when its other input is 1. Use A for the ones bit. Use A AND Q0 for the twos bit.",
        "Send A to X1 and Q0 to X2. Wire X to D0. This flips the ones bit when A is on.\n"
        "Branch A to P1 and Q0 to P2. Send P to Y1 and Q1 to Y2. Wire Y to D1 to flip the twos bit on a carry.\n"
        + two_lamps,
        (button, xor, memory, both, part("XOR", "Y1 Y2 Y", "XOR"), second_bit, *lights),
        "A Q1 Q0",
        "L1 L0 D1 D0",
        "0000 0101 1010 1111 0001 0110 1011 1100",
    ),
)

TRIALS = {
    38: (("1", "Turn A on. The exit sign goes dark."), ("0", "Turn A off to light the sign.")),
    39: (
        ("100", "Turn A on alone. Wait for the crew."),
        ("101", "Add C to light the curtain signal."),
        ("111", "Turn B on too. Watch it block the request."),
    ),
    40: (("11", "Turn A on and tick to store 1."), ("00", "Turn A off, then tick to store 0.")),
    41: (("-", "Press Tick to flip the light."), ("-", "Tick again to bring it back.")),
    42: (
        ("10-", "Turn A on and B off. Tick to flip the bit."),
        ("11-", "Turn B on too. Tick to hold the bit."),
        ("10-", "Release B and tick to resume."),
    ),
    43: (
        ("1001", "Set A on and B off. Tick to store 01."),
        ("0110", "Set A off and B on. Tick to store 10."),
        ("1111", "Turn both on. Tick to store 11."),
    ),
    44: (
        ("10-1", "Set A on and B off. Tick to light L0."),
        ("1110", "Turn B on too. Tick to move the 1 to L1."),
        ("0000", "Turn both off and tick to clear L1."),
    ),
    45: (
        ("1--", "Turn A on and tick to count."),
        ("1--", "Tick again. Which bits changed?"),
        ("0--", "Turn A off and tick to hold both bits."),
        ("1--", "Turn A on and tick to continue."),
    ),
}

TOPICS = {
    38: (
        "Inverting an output",
        "The controller copies input I to output E. A NOT gate after E flips that value. The result can light a sign when the original signal is low.",
        "Turn A on and off. Compare the controller’s answer with the lamp.",
    ),
    39: (
        "Two checks in a row",
        "A controller can check two conditions first. Its program sends I to E only while J is low. AND then checks E and one more signal. Both must be high.",
        "Turn on A and C together. What happens when B comes on?",
    ),
    40: (
        "Saving one bit",
        "A flip-flop remembers one bit, 0 or 1. Press Tick to raise the clock from 0 to 1. On this rising edge, Q copies D. When the clock falls, Q stays put.",
        "Turn A on. Compare D0 and Q0 before and after Tick.",
    ),
    41: (
        "Clocked feedback",
        "Feedback sends an output back to an input. NOT reverses the stored bit to prepare the next one. The clock keeps the loop from changing again until the next Tick.",
        "Press Tick twice. What does D0 become each time Q0 changes?",
    ),
    42: (
        "Pause and resume",
        "An enable signal decides whether to take a step. This controller enables a step only when A is on and B is off. XOR with 1 flips the stored bit. XOR with 0 preserves it.",
        "Tick with A on. Add B and tick again to pause.",
    ),
    43: (
        "Two bits together",
        "Two flip-flops can take a snapshot on the same tick. Read Q1 first and Q0 second. The pairs 00, 01, 10 and 11 stand for zero, one, two and three.",
        "Store A alone, then B alone. Which light is the twos bit?",
    ),
    44: (
        "One beat of delay",
        "A shift register moves bits along a chain. The first cell takes a 1 when the buttons differ. On that same tick, the second cell takes the first cell’s old value.",
        "Tick with just A on, then tick with both on. Follow the 1 from Q0 to Q1.",
    ),
    45: (
        "Counting with carry",
        "Each count flips Q0. When Q0 goes from 1 to 0, we carry into Q1 and flip it too. Both changes happen on the same Tick. With two bits, 11 wraps around to 00.",
        "Turn A on. Tick through 01 and 10, then pause with A off.",
    ),
}

STORIES = {
    38: (
        "The dancers keep following our exit sign onto a busy stage! A lit sign should mean the coast is clear.",
        "The controller tells us when the stage is busy. Can you turn that into an all-clear signal?",
    ),
    39: (
        "The curtain caught my tutu at rehearsal. This time I want a thumbs-up from the stage crew before it moves.",
        "A asks to begin, B calls a stop and C says the stage is clear. Let’s check all three.",
    ),
    40: (
        "Welcome to Memory Point! Let’s play freeze dance. Pick a pose, then hold it until the next beat.",
        "Your button picks the pose. The light remembers it. Press Tick to give us a beat.",
    ),
    41: (
        "Can the light lead the dance this time? I want a flash, a rest, then a flash again.",
        "I’ve put the buttons away. Let the light’s last move decide its next one.",
    ),
    42: (
        "I need a pause button. Even a ballerina has to stop for a sip of coffee!",
        "When B is on, keep my place in the dance. When I release it, let A start the beat again.",
    ),
    43: (
        "The ferry crew can see us now, but one light only gives us two signals. Let’s bring in a partner.",
        "Red and green can hold four poses together. Make them take their cues on the very same beat.",
    ),
    44: (
        "I love a good echo. I’ll do a step in red, and you copy it in green one beat later.",
        "The buttons choose the red step. Watch carefully when the new step and the echo happen together.",
    ),
    45: (
        "The lighthouse is just ahead. Let’s practice its count with one button before we add the pause control.",
        "Watch the lights go from 01 to 10. They trade places on a single beat. That’s the carry!",
    ),
}
