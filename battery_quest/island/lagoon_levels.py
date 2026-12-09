"""Logic Lagoon practice stops. IDs are save keys, independent of map position."""

from battery_quest.island.island_levels import (
    both,
    button,
    buttons,
    digital,
    either,
    inv,
    light,
    lights,
    part,
    three,
    xor,
)

second_and = part("AND", "T1 T2 T", "AND")
second_or = part("OR", "H1 H2 H", "OR")

LEVELS = (
    digital(
        "First signal",
        "Make the red light L follow button A. Keep the 330 Ω resistor in the path.",
        "The button sends the signal itself. When A is 1, it can light the LED. When A is 0, both ends of the path are at ground.",
        "Use A where you used the positive rail on the pier. Keep the return path to the blue rail.",
        "Wire A to L, K to R1 and R2 to the top − rail. Click A below the hint button to test it.",
        (button, *light),
        "A",
        "L",
        "0 1",
    ),
    digital(
        "Ferry bell",
        "Light L when either dock calls. Keep it lit if both A and B call together.",
        "OR lets either dock call the ferry. Each button gets its own input. The gate sends one answer to the light.",
        "Keep the two buttons separate. Send one to each blue input on OR.",
        "Wire A to O1 and B to O2. Connect O to L, K to R1 and R2 to the top − rail.",
        (buttons, either, *light),
        "A B",
        "L",
        "0 1 1 1",
    ),
    digital(
        "One ticket",
        "Light L when exactly one rider, A or B, asks for the last seat.",
        "XOR gives 1 for two different signals. If both riders want that seat, the crew needs to settle the tie.",
        "Compare the two buttons with XOR. Check what happens when both are 1.",
        "Connect A to X1 and B to X2. Wire X to L, K to R1 and R2 to the top − rail.",
        (buttons, xor, *light),
        "A B",
        "L",
        "0 1 1 0",
    ),
    digital(
        "Loose ropes",
        "Keep warning light L on until both crews report their ropes tied.",
        "NAND flips the answer from AND. Each 1 means a rope is tied. Until both are tied, keep the warning on.",
        "The NAND chip does both steps. Give each crew its own input and take the light signal from P.",
        "Wire A to P1 and B to P2. Connect P to L, K to R1 and R2 to the top − rail.",
        (buttons, part("NAND", "P1 P2 P", "NAND"), *light),
        "A B",
        "L",
        "1 1 1 0",
    ),
    digital(
        "Quiet water",
        "Light L only when both motors A and B are off.",
        "A NOR gate checks for silence. Even one running motor makes its output 0.",
        "Try both buttons off. The gate can supply a high signal even when both inputs are low.",
        "Wire A to O1 and B to O2. Connect O to L, K to R1 and R2 to the top − rail.",
        (buttons, part("NOR", "O1 O2 O", "NOR"), *light),
        "A B",
        "L",
        "1 0 0 0",
    ),
    digital(
        "Double flip",
        "Pass A through both NOT gates so L shows the original signal again.",
        "The first gate flips the message. The second flips it back. Follow the middle wire to see the opposite of A.",
        "Send the first gate’s output into the second gate’s input. Each NOT gate has one of each.",
        "Wire A to N1, N to F1 and F to L. Connect K to R1 and R2 to the top − rail.",
        (button, inv, part("NOT", "F1 F", "NOT"), *light),
        "A",
        "L",
        "0 1",
    ),
    digital(
        "Empty berth",
        "Build NOR from OR and NOT. Light L only if both mooring spaces are empty.",
        "A boat at either space means the berth is busy. Flip that busy signal to get the all-clear light.",
        "Make the busy signal first. Connect that output to the gate that inverts it.",
        "Connect A to O1 and B to O2. Wire O to N1, N to L, K to R1 and R2 to the top − rail.",
        (buttons, either, inv, *light),
        "A B",
        "L",
        "1 0 0 0",
    ),
    digital(
        "Tide lock",
        "Light L if captain A requests passage and the high-tide warning B is off.",
        "A request alone can open this lock. A tide warning always stops it, even with the captain pressing the button.",
        "Invert the warning to get a safe signal. AND needs a request and safe water.",
        "Wire B to N1. Connect A to P1 and N to P2. Wire P to L, K to R1 and R2 to the top − rail.",
        (buttons, inv, both, *light),
        "A B",
        "L",
        "0 0 1 0",
    ),
    digital(
        "Flag match",
        "Light L when flags A and B match, including when both are down.",
        "XOR spots a difference. If you turn that result around, the light tells us the flags agree. This is called XNOR.",
        "Use XOR to spot a difference. Pass its output through NOT to light the beacon on a match.",
        "Connect A to X1 and B to X2. Send X to N1, then N to L. Return K to R1 and R2 to the top − rail.",
        (buttons, xor, inv, *light),
        "A B",
        "L",
        "1 0 0 1",
    ),
    digital(
        "Two beacons",
        "With A off, light red L0 only. With A on, light green L1 only.",
        "One button can feed more than one branch. Give one light the original signal and the other its opposite.",
        "Split A between the green LED and the NOT input. Use one resistor per light.",
        "Wire A to L1 and to N1. Connect N to L0.\n"
        "For red, wire K0 to R1 and R2 to the top − rail. For green, wire K1 to U1 and U2 to the same rail.",
        (button, inv, *lights),
        "A",
        "L1 L0",
        "01 10",
    ),
    digital(
        "Split channel",
        "Route call A to L0 when B is off or L1 when B is on. With no call, keep both lights off.",
        "B chooses a channel. A carries the actual call. Each light needs the call and permission to use its channel.",
        "Feed A to both AND gates. Give one the selector B and give the other its opposite.",
        "Wire A to P1 and T1. Wire B to N1 and T2. Connect N to P2.\n"
        "Connect P to L0 and T to L1. Wire K0 to R1 and K1 to U1. Connect R2 and U2 to the top − rail.",
        (buttons, inv, both, second_and, *lights),
        "A B",
        "L1 L0",
        "00 00 01 10",
    ),
    digital(
        "Crew vote",
        "Light L when at least two of A, B and C vote yes. Three yes votes count too.",
        "A and B can win on their own. If just one says yes, C gets the deciding vote. No one can win alone.",
        "Check A AND B for a win. Also check whether C joins at least one of A or B. Either result wins.",
        "Wire A to P1 and O1. Wire B to P2 and O2. P now means both, and O means at least one.\n"
        "Connect C to T1 and O to T2. Feed P to H1 and T to H2. Wire H to L, K to R1 and R2 to the top − rail.",
        (three, both, either, second_and, second_or, *light),
        "A B C",
        "L",
        "0 0 0 1 0 1 1 1",
    ),
)

# Each trial asks for a contrast the player can observe on the finished board.
TRIALS = {
    26: (("1", "Turn A on to light L."), ("0", "Turn A off. Check that the light goes dark.")),
    27: (
        ("10", "Call from A alone."),
        ("11", "Add B. Both calls should still light L."),
        ("00", "Release both buttons. Watch L go dark."),
    ),
    28: (("01", "Ask for a seat with B alone."), ("11", "Turn both on. Watch L go dark.")),
    29: (("11", "Tie both ropes to clear the warning."), ("10", "Release B to bring it back.")),
    30: (("10", "Run motor A only."), ("00", "Stop both motors. Look for light.")),
    31: (("1", "Set A high. Check the two flips."), ("0", "Set A low. L should follow.")),
    32: (("01", "Fill space B only."), ("00", "Empty both spaces. Watch L turn on.")),
    33: (("10", "Ask for passage with only A on."), ("11", "Raise B as well. Can A get through?")),
    34: (("10", "Raise only A."), ("11", "Raise both flags to make them match.")),
    35: (("1", "Turn A on for green L1."), ("0", "Turn A off for red L0.")),
    36: (
        ("10", "Call with A on and B off. Look for L0."),
        ("11", "Keep the call on. Turn B on for L1."),
        ("01", "Leave B on and release A. Both lights should go dark."),
    ),
    37: (
        ("001", "Try C alone. One vote falls short."),
        ("101", "Vote with A and C only."),
        ("110", "Leave C off and vote with A and B. Either pair wins."),
    ),
}

TOPICS = {
    26: (
        "Reading a signal",
        "A button sends one of two voltages. In this game, 0 means ground and 1 means 5 V. A light with a resistor lets you see the difference.",
        "Turn A on and off. Which signal lights L?",
    ),
    27: (
        "Either input",
        "OR asks whether anyone called. One caller is enough. If both call at once, the answer is still yes. The game powers the gate for you.",
        "Try one caller, then both. Does the light stay on?",
    ),
    28: (
        "Exactly one",
        "Exclusive OR, or XOR, lights up for exactly one of two inputs. Both on and both off give the same result because the inputs match.",
        "Try two riders. Now let one step aside.",
    ),
    29: (
        "The NAND gate",
        "NAND means NOT AND. First ask if both ropes are tied, then flip that answer. One NAND chip handles both steps.",
        "Tie both ropes, then release just one. Watch the warning.",
    ),
    30: (
        "The NOR gate",
        "NOR means NOT OR. OR detects any motor running. NOR reports the opposite, so its light comes on only when both motors are quiet.",
        "Start a motor, then stop both. Which setting lights L?",
    ),
    31: (
        "Two gates in a row",
        "An output can send its answer to the next gate. A NOT gate changes 1 to 0 or 0 to 1. Two flips in a row restore the original value.",
        "Toggle A. Compare the middle signal with the final light.",
    ),
    32: (
        "Building NOR",
        "When a NOR chip is missing, two gates can do its job. OR tells you whether either space is full. NOT changes that answer into an empty-berth signal.",
        "Try one occupied space, then clear both.",
    ),
    33: (
        "Blocking a request",
        "A high tide warning means it is unsafe to pass. Invert that warning to get a safe signal. The captain needs both a request and safe water.",
        "Keep A on. Toggle B to test the tide lock.",
    ),
    34: (
        "Matching signals",
        "The XNOR rule checks for equality. XOR sees a difference. Flipping its result makes both 00 and 11 light the beacon.",
        "Change one flag, then the other. When do they match?",
    ),
    35: (
        "Sharing a signal",
        "One output can drive several inputs. Here one path carries the button signal unchanged. The other path inverts it. Each light gets its own resistor.",
        "Change A. Watch the red and green lights trade places.",
    ),
    36: (
        "One call, two paths",
        "A selector gives one path permission at a time. Each AND gate also needs the call itself. With no call, neither path can light up.",
        "Leave A on while you switch B, then turn A off.",
    ),
    37: (
        "Majority vote",
        "A majority means more than half. For three voters that takes at least two votes. Count a win for A and B together, or for C joined by either of them.",
        "Try C alone. Add A, then see if A and B can win without C.",
    ),
}

STORIES = {
    26: (
        "Our ferry has a new call button. Give it a press. See how it sends a message down the wire?",
        "Before we try gates, let's make that message visible with a light.",
    ),
    27: (
        "The ferry has two docks and just one call light. I'm on the far side with a suitcase full of sneakers.",
        "Make sure either dock can get the captain’s attention, even when we both call.",
    ),
    28: (
        "One seat left! I called for it, and so did a pelican.",
        "Light the boarding sign only when one of us wants a ride. Two requests mean we need a tie-breaker.",
    ),
    29: (
        "I nearly took a swim getting off the ferry. Someone forgot the second rope!",
        "Let's keep a warning light on until both crews have tied up.",
    ),
    30: (
        "Hear that little splash? The baby turtles are coming through.",
        "Give me a light when both motors are quiet so I can listen for the last turtle.",
    ),
    31: (
        "Two keepers pass messages around the bend. Each one always flashes the opposite of what they see.",
        "Can we get my original message back after two flashes?",
    ),
    32: (
        "A boat needs the whole berth, but a dinghy in either space will block it.",
        "The crew used our last NOR chip. Let's build the same rule from two spare gates.",
    ),
    33: (
        "The captain wants to pass under the bridge. At high tide even my dorsal fin would scrape the beams.",
        "Let's give the tide warning the last word.",
    ),
    34: (
        "The flag crew at the far dock is practicing with us. Up together, down together!",
        "Make the light tell me when both flags match. That way I can watch my footwork.",
    ),
    35: (
        "The captain wants a red light for stop and a green one for go.",
        "We have only one button. Let's send its message along two paths.",
    ),
    36: (
        "The cargo crew just called. Was that message for the red dock or the green one?",
        "Use B to pick the dock. Without a call from A, both docks should be quiet.",
    ),
    37: (
        "The crew votes on whether to sail. Three votes total, and I count as just one, even with three shoes.",
        "A pair can carry the vote. Make sure it works for every pair.",
    ),
}
