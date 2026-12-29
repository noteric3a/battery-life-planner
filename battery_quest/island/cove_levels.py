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
    led,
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
        "Program the MCU so the exit sign lights while A is off and goes dark while A is on.",
        "I would leave the wires in position and change the program. A cues I, and I want E to light the sign "
        "while the stage is free.",
        "Open Program MCU. Which program makes output E do the opposite of input I?",
        "Wire + to V, − to G and A to I. Connect E to L and K through a resistor to −. Load Invert.",
        (button, part("MCU • program", "V G I E", "COPY"), led("L K", fixture="sign"), light[1]),
        "A",
        "L",
        "1 0",
        programmable=True,
    ),
    digital(
        "Curtain call",
        "Raise the curtain (L) only when A requests it, B is off and C confirms the stage is clear.",
        "I let I through while J is low. Even then I hold the curtain until the crew gives cue C. Please try the "
        "request with and without that cue.",
        "I would raise the curtain only on E and C together. Give both to AND so it can call the entrance.",
        "Wire + to V, − to G, A to I and B to J.\n"
        "Wire E to P1, C to P2 and P to L. Join K to R1 and R2 to −.",
        (three, cpu, both, *light),
        "A B C",
        "L",
        "0 0 0 0 0 1 0 0",
        requirements=(
            "Raise the curtain (L) when A asks to begin and C confirms the stage is clear.",
            "Keep the curtain down whenever B calls a stop.",
        ),
    ),
    digital(
        "Freeze frame",
        "Store A on each Tick. The lamp L should show the saved value Q0 until the next Tick.",
        "D0 holds the next pose, Q0 the last. I can change the next pose freely, then I call Tick and Q0 takes "
        "it. Take it from the top, please.",
        "I’d give the button to D0 and the lamp to Q0. Hold the button setting while you call Tick.",
        "Wire A to D0 and Q0 to L. Join K to R1 and R2 to −. Turn A on and press Tick.",
        (button, memory, *light),
        "A Q0",
        "L D0",
        "00 10 01 11",
    ),
    digital(
        "Backbeat",
        "Make L alternate on every Tick with no buttons. L shows Q0, and D0 must always be its opposite.",
        "I set the opposite pose at D through NOT and hold Q until the tick. Then I get precisely one change on "
        "the beat.",
        "I’d keep the lamp on Q0. From the same Q0, go through NOT to prepare what D0 will take next.",
        "Wire Q0 to L and Q0 to N1. Join N to D0. Wire K to R1 and R2 to −. Press Tick twice.",
        (memory, inv, *light),
        "Q0",
        "L D0",
        "01 10",
    ),
    digital(
        "Radio scanner",
        "Tune between West and East on Tick while Scan A is on. Listen B holds the current channel. "
        "Use L to send Q0 to the radio.",
        "The radio reads the saved bit. Each scan changes the channel. Listening should keep the one you already found.",
        "Try a Tick while scanning. Then turn on Listen and Tick again. Does the radio stay tuned?",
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
        "On my count, both dancers step together. Read L1 and then L0. I get 01 for A alone and 10 for B alone.",
        "I’d give each button its own memory and each lamp its own resistor. Then I can cue the pair together.",
        "Wire A to D0 and B to D1.\n"
        + two_lamps,
        (buttons, memory, second_bit, *lights),
        "A B Q1 Q0",
        "L1 L0 D1 D0",
        "0000 0100 1000 1100 0010 0110 1010 1110 0001 0101 1001 1101 0011 0111 1011 1111",
    ),
    digital(
        "Inspection belt",
        "On Tick, queue a recheck in Q0 if A and B differ and send old Q0 to Q1. Drive L0 with Q0 and L1 with Q1.",
        "Two inspectors report on each parcel. When they disagree, mark it for a recheck. "
        "At the exit, use the mark from the previous Tick to route the parcel.",
        "XOR can compare the inspectors. Which output still has the old mark when Tick samples both chips?",
        "Wire A to X1 and B to X2. Join X to D0. Wire Q0 to D1 for the one-tick delay.\n"
        + two_lamps,
        (buttons, xor, memory, second_bit, *lights),
        "A B Q1 Q0",
        "L1 L0 D1 D0",
        "0000 0110 1000 1110 0001 0111 1001 1111 0001 0111 1001 1111 0000 0110 1000 1110",
    ),
    digital(
        "Packing counter",
        "With A on, each Tick adds one carton. A off holds the count. The fourth carton seals the batch and resets to 00.",
        "One Tick can count one carton. I need every fourth one to finish the batch. Watch how both bits can "
        "change together on one Tick.",
        "When A is on, flip Q0. Flip Q1 only if A and the old Q0 are both on.",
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
        ("10-", "Turn Scan A on with Listen B off, then Tick to change channel."),
        ("11-", "Turn Listen B on and Tick. The radio should stay on this channel."),
        ("10-", "Turn Listen B off and Tick to scan again."),
    ),
    43: (
        ("1001", "Set A on and B off. Tick to store 01."),
        ("0110", "Set A off and B on. Tick to store 10."),
        ("1111", "Turn both on. Tick to store 11."),
    ),
    44: (
        ("10-1", "Set A on and B off. Tick to queue a recheck at L0."),
        ("1110", "Set both on. Tick to clear the queue and send its old mark to L1."),
        ("0000", "Turn both off. Tick to set the exit back to Pass."),
    ),
    45: (
        ("1--", "Turn A on and Tick to count a carton."),
        ("1--", "Count one more carton. Which bits changed?"),
        ("0--", "Turn A off and Tick. Does the count hold?"),
        ("1--", "Turn A on and Tick to continue packing."),
    ),
}

TOPICS = {
    38: (
        "Programming an output",
        "I keep the wiring in place while I change the program. The controller still reads I, and I choose "
        "whether E repeats the cue or reverses it.",
        "Change the program and test both button states.",
    ),
    39: (
        "Two checks in a row",
        "I let I reach E while J is low. Then I give E and the crew’s cue to AND. Only when both arrive together "
        "do I raise my curtain.",
        "Turn on A and C together. What happens when B comes on?",
    ),
    40: (
        "Saving one bit",
        "I set the next pose at D and hold the current one at Q. When Tick raises the clock from 0 to 1, Q takes "
        "D’s value. I hold it as the clock falls.",
        "Turn A on. Compare D0 and Q0 before and after Tick.",
    ),
    41: (
        "Clocked feedback",
        "I return Q through NOT to prepare the opposite pose at D. The flip-flop takes that pose on my next "
        "tick, so each beat brings one change.",
        "Press Tick twice. What does D0 become each time Q0 changes?",
    ),
    42: (
        "Tune and listen",
        "Scan A swaps channels on Tick. Listen B holds the current channel. The radio reads the saved Q0.",
        "Try Tick with Scan on, then again with Listen on.",
    ),
    43: (
        "Two bits together",
        "I call one beat for both flip-flops. Q1 counts twos and Q0 counts ones. "
        "Together I can show 00, 01, 10, or 11.",
        "Store A alone, then B alone. Which light is the twos bit?",
    ),
    44: (
        "One Tick to the exit",
        "Disagreeing reports queue a recheck on Tick. On that same Tick the old mark reaches the exit.",
        "Tick with just A on, then Tick with both on. Follow the mark from Q0 to Q1.",
    ),
    45: (
        "Counting with carry",
        "I reverse Q0 for each carton. When it returns from 1 to 0, I carry and reverse Q1 on the same Tick. "
        "When 11 returns to 00, the fourth carton seals the batch.",
        "Turn A on. Tick through 01 and 10, then pause with A off. Try what happens on the fourth count.",
    ),
}

STORIES = {
    38: (
        "During rehearsal I keep the stage busy. When we clear it, I would like the exit sign to have its entrance.",
        "First I shall wire the button. Then I shall choose the program that brings the sign up on the right cue.",
    ),
    39: (
        "At rehearsal I caught my skirt in the curtain. This time I shall wait for the crew to clear the stage.",
        "I begin on A, I stop on B, and I wait for the all-clear on C. Please give me each cue in turn.",
    ),
    40: (
        "I should like to rehearse a held pose. Choose the next position while I hold the last.",
        "My button prepares the change. My light waits for the beat. When you are ready, please press Tick.",
    ),
    41: (
        "I shall let the light lead this phrase. A flash, a rest, and a flash in time.",
        "I can prepare each new pose from the last one. Please call the beat twice and watch the light return to "
        "its starting position.",
    ),
    42: (
        "I’m taking calls on two channels. Scan between West and East so I can hear from both crews.",
        "When a crew calls in, I’ll press Listen. Please keep the radio where it is until I release it.",
    ),
    43: (
        "I have four positions to show the ferry crew and only two poses in one lamp. I shall bring in a partner.",
        "Red and green each have a place, but I give them a single cue. Please read the two lamps together.",
    ),
    44: (
        "The inspectors have two reports for every parcel. If their reports differ, send that parcel for a recheck.",
        "The parcel takes one more Tick to reach the exit. Can your circuit remember its mark while taking the next report?",
    ),
    45: (
        "The ferry crew needs cartons in batches of four. Can you build a counter for their packing line?",
        "A lets cartons through. Each Tick counts one while A is on. After the fourth, we start an empty batch.",
    ),
}
