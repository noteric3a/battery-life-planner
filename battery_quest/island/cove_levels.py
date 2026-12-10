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
two_lamps = "Wire Q0 to L0, K0 to R1 and R2 to −. Wire Q1 to L1, K1 to U1 and U2 to −."

LEVELS = (
    digital(
        "Exit sign",
        "Use the copy controller and NOT gate. Light L while A is off and turn it off when A is on.",
        "I let the controller copy A to E. Then I flip E with NOT, so my exit sign lights while the stage is free.",
        "My sign takes the opposite cue from E. Send E into NOT and let its output light L.",
        "Wire + to V, − to G and A to I. Join E to N1 and N to L. Wire K to R1 and R2 to −.",
        (button, part("MCU • copy", "V G I E", "COPY"), inv, *light),
        "A",
        "L",
        "1 0",
    ),
    digital(
        "Curtain call",
        "Raise the curtain (L) only when A requests it, B is off and C confirms the stage is clear.",
        "I’ll let I through while J is low. Then I’ll wait for the crew’s cue C before the curtain moves.",
        "I need both E and C on together. Use AND to give the curtain its cue.",
        "Wire + to V, − to G, A to I and B to J.\n"
        "Wire E to P1, C to P2 and P to L. Join K to R1 and R2 to −.",
        (three, cpu, both, *light),
        "A B C",
        "L",
        "0 0 0 0 0 1 0 0",
    ),
    digital(
        "Freeze frame",
        "Store A on each Tick. The lamp L should show the saved value Q0 until the next Tick.",
        "I set the upcoming pose at D0. Q0 holds the last one. Change A and see which responds before I call Tick.",
        "I’d bring the button to D0 and let Q0 light L after the tick.",
        "Wire A to D0 and Q0 to L. Join K to R1 and R2 to −. Turn A on and press Tick.",
        (button, memory, *light),
        "A Q0",
        "L D0",
        "00 10 01 11",
    ),
    digital(
        "Backbeat",
        "Make L alternate on every Tick with no buttons. L shows Q0, and D0 must always be its opposite.",
        "I’ll prepare the opposite pose with NOT and feed it back to the flip-flop. I get one change each time I "
        "call Tick.",
        "I use Q0 for the lamp. Feed Q0 through NOT to set up the next tick.",
        "Wire Q0 to L and Q0 to N1. Join N to D0. Wire K to R1 and R2 to −. Press Tick twice.",
        (memory, inv, *light),
        "Q0",
        "L D0",
        "01 10",
    ),
    digital(
        "Pause button",
        "Flip Q0 on Tick only when A is on and B is off. Otherwise hold Q0. Use L to show Q0.",
        "I take my cue from E. On a tick, XOR flips Q0 if E is high. With E low I hold the pose.",
        "I’d test one tick with E high and one with E low. Watch which time Q0 changes.",
        "Wire + to V, − to G, A to I and B to J. Join E to X1 and Q0 to X2. Wire X to D0.\n"
        "Also wire Q0 to L. Join K to R1 and R2 to −. Try Tick with A on, then with B on too.",
        (buttons, cpu, xor, memory, *light),
        "A B Q0",
        "L D0",
        "00 11 00 11 01 10 00 11",
    ),
    digital(
        "Duet",
        "Capture A in Q0 and B in Q1 on the same Tick. L0 and L1 show the two saved bits.",
        "I call one tick for both dancers. Read L1, then L0. I get 01 for A alone and 10 for B alone.",
        "I’d give each button a memory and a light. Each light gets its own resistor.",
        "Wire A to D0 and B to D1.\n"
        + two_lamps,
        (buttons, memory, second_bit, *lights),
        "A B Q1 Q0",
        "L1 L0 D1 D0",
        "0000 0100 1000 1100 0010 0110 1010 1110 0001 0101 1001 1101 0011 0111 1011 1111",
    ),
    digital(
        "Echo step",
        "On Tick, put A XOR B in Q0 and move the old Q0 to Q1. Show Q0 on L0 and Q1 on L1.",
        "I want green to repeat red one beat later. Both flip-flops take their snapshots before either changes.",
        "I’ll let XOR pick the new red step. Q1 should copy the old Q0 when I call Tick.",
        "Wire A to X1 and B to X2. Join X to D0. Wire Q0 to D1 for the one-tick delay.\n"
        + two_lamps,
        (buttons, xor, memory, second_bit, *lights),
        "A B Q1 Q0",
        "L1 L0 D1 D0",
        "0000 0110 1000 1110 0001 0111 1001 1111 0001 0111 1001 1111 0000 0110 1000 1110",
    ),
    digital(
        "Carry the beat",
        "Count 00, 01, 10, 11, then 00 on Tick while A is on. Hold when A is off. L1 and L0 show Q1 and Q0.",
        "Watch my step from 01 to 10. Both lights change on the same beat. I flip the twos bit while counting "
        "only if the ones bit was already 1.",
        "I call Q0 to change when A is on. Q1 gets that cue only when A and the old Q0 are both on.",
        "Wire A to X1 and Q0 to X2. Join X to D0. That makes Q0 flip when A is on.\n"
        "Also wire A to P1 and Q0 to P2. Join P to Y1 and Q1 to Y2. Wire Y to D1.\n"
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
        "I let the controller copy I to E. Then I send E through NOT, so my exit sign lights when the "
        "controller’s output is low.",
        "Turn A on and off. Compare the controller’s answer with the lamp.",
    ),
    39: (
        "Two checks in a row",
        "I let I through to E only when J is low. Then I ask AND to check E against the crew’s cue. Both need to "
        "be high before I raise my curtain.",
        "Turn on A and C together. What happens when B comes on?",
    ),
    40: (
        "Saving one bit",
        "I choose a pose at D and keep the stored one at Q. Tick raises the clock from 0 to 1, and Q copies D on "
        "that rising edge. Q holds when the clock falls.",
        "Turn A on. Compare D0 and Q0 before and after Tick.",
    ),
    41: (
        "Clocked feedback",
        "I send Q back through NOT to set up the opposite pose at D. The flip-flop waits for my tick before it "
        "stores that new value, so I get one move per beat.",
        "Press Tick twice. What does D0 become each time Q0 changes?",
    ),
    42: (
        "Pause and resume",
        "I ask the controller for permission to step. It gives me E high while A is on and B is off. XOR flips "
        "the stored bit with E high and holds it with E low.",
        "Tick with A on. Add B and tick again to pause.",
    ),
    43: (
        "Two bits together",
        "I give both flip-flops the same cue. The left bit, Q1, is the twos place. Q0 is the ones place. I can "
        "hold 00, 01, 10, or 11 to count from zero to three.",
        "Store A alone, then B alone. Which light is the twos bit?",
    ),
    44: (
        "One beat of delay",
        "I’ll let the first register take a 1 when the buttons differ. On the same beat, I give the second "
        "register the old first bit. That’s how I move a signal down the line.",
        "Tick with just A on, then tick with both on. Follow the 1 from Q0 to Q1.",
    ),
    45: (
        "Counting with carry",
        "On each count I turn Q0 over. When it goes from 1 to 0, I carry into Q1 and flip that one too. I make "
        "both changes on the same tick, including the wrap from 11 to 00.",
        "Turn A on. Tick through 01 and 10, then pause with A off.",
    ),
}

STORIES = {
    38: (
        "I keep finding dancers on a busy stage. I want the exit sign lit when the coast is clear.",
        "I’ll have E copy the stage button. A NOT gate will give the sign its own cue.",
    ),
    39: (
        "I caught my tutu in the curtain at rehearsal. I’ll wait for the stage crew’s thumbs-up this time.",
        "I call A to begin, B to stop, and C for a clear stage. We’ll rehearse all three.",
    ),
    40: (
        "I’d like to rehearse a held pose. Pick one and keep it until I call the next beat.",
        "I’ll let your button set the pose and the light remember it. Press Tick when you’re ready for my cue.",
    ),
    41: (
        "I’ll let the light lead. One flash, one rest, then a flash again.",
        "I’ve put the buttons aside. I’ll use the last move to prepare the next one.",
    ),
    42: (
        "I’m calling a pause. Even a ballerina needs a sip of coffee.",
        "I’ll hold my place while B is on. When I release it, A can start the beat again.",
    ),
    43: (
        "I need four poses for the ferry crew. One light gives me two, so I’ll bring in a partner.",
        "I’ll give red and green the same cue. Together, their poses tell us which of the four we’re on.",
    ),
    44: (
        "I’ll dance one step in red and let green echo it a beat later.",
        "I’d watch the two lights on the tick. The new step and its echo arrive together.",
    ),
    45: (
        "I’ll rehearse the lighthouse count with one button before we add the pause cue.",
        "I go from 01 to 10 on a single beat. Both lights trade places. That’s my carry.",
    ),
}
