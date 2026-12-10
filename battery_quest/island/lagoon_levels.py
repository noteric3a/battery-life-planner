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
    resistance,
    three,
    xor,
)

second_and = part("AND", "T1 T2 T", "AND")
second_or = part("OR", "H1 H2 H", "OR")
flag_spare = resistance("U1 U2", 1000, optional=True)

LEVELS = (
    digital(
        "First signal",
        "Make the red light L follow button A. Keep the 330 Ω resistor in the path.",
        "Press? I get 1 at A and the lamp can light. Release? I get 0, with both ends of the path at ground.",
        "I’d let A make the signal. Follow it from the button through the LED branch.",
        "Wire A to L and K to R1. Connect R2 to the top − rail. Press A to test.",
        (button, *light),
        "A",
        "L",
        "0 1",
    ),
    digital(
        "Ferry bell",
        "Light L when either dock calls. Keep it lit if both A and B call together.",
        "A calls. B calls. Both call? I want each of those to light the same lamp. I’ll try all three.",
        "I’d give A and B a separate OR input each. Try one dock, then the other, then both.",
        "Wire A to O1, B to O2 and O to L. Connect K to R1 and R2 to the top − rail.",
        (buttons, either, *light),
        "A B",
        "L",
        "0 1 1 1",
    ),
    digital(
        "One ticket",
        "Light L when exactly one rider, A or B, asks for the last seat.",
        "One request? A rider. Two? A tie. I want XOR to spot one request and leave L dark for a tie.",
        "I’d try A alone, B alone, then both. Which ones give XOR two different inputs?",
        "Wire A to X1, B to X2 and X to L. Connect K to R1 and R2 to the top − rail.",
        (buttons, xor, *light),
        "A B",
        "L",
        "0 1 1 0",
    ),
    digital(
        "Loose ropes",
        "Keep warning light L on until both crews report their ropes tied.",
        "One loose rope? I want a warning. Two tied? I want it dark. My guess is AND for both tied, then a flip.",
        "I’d use NAND for the warning. It sends 0 when I’ve got both ropes tied.",
        "Wire A to P1, B to P2 and P to L. Connect K to R1 and R2 to the top − rail.",
        (buttons, part("NAND", "P1 P2 P", "NAND"), *light),
        "A B",
        "L",
        "1 1 1 0",
    ),
    digital(
        "Quiet water",
        "Light L only when both motors A and B are off.",
        "Motor A off. Motor B off. NOR gives me a 1. I’ll try one motor and see what happens to quiet water.",
        "I’d leave one motor on for a test. Then I’d switch both off. When do I get a light?",
        "Wire A to O1, B to O2 and O to L. Connect K to R1 and R2 to the top − rail.",
        (buttons, part("NOR", "O1 O2 O", "NOR"), *light),
        "A B",
        "L",
        "1 0 0 0",
    ),
    digital(
        "Double flip",
        "Pass A through both NOT gates so L shows the original signal again.",
        "First NOT flips it. Second NOT flips it again. Wait. I think the final lamp should copy A.",
        "I’d send A through both NOT gates. Check the middle and the end with A at each setting.",
        "Wire A to N1, N to F1 and F to L. Connect K to R1 and R2 to the top − rail.",
        (button, inv, part("NOT", "F1 F", "NOT"), *light),
        "A",
        "L",
        "0 1",
    ),
    digital(
        "Empty berth",
        "Build NOR from OR and NOT. Light L only if both mooring spaces are empty.",
        "One boat in either space makes the berth busy. I can check that with OR. Then I flip it to ask whether "
        "both spaces are free.",
        "My first check is busy. OR gives me that answer. Now what does NOT say when I pass it along?",
        "Wire A to O1 and B to O2. Wire O to N1 and N to L. Connect K to R1 and R2 to the top − rail.",
        (buttons, either, inv, *light),
        "A B",
        "L",
        "1 0 0 0",
    ),
    digital(
        "Tide lock",
        "Light L if captain A requests passage and the high-tide warning B is off.",
        "A asks. B warns. I’ve got a hunch the easiest test is to hold A on and see when B stops it.",
        "I’d flip B to get safe water, then ask AND if I have both safe water and a request.",
        "Wire B to N1. Wire A to P1 and N to P2. Connect P to L, K to R1 and R2 to the top − rail.",
        (buttons, inv, both, *light),
        "A B",
        "L",
        "0 0 1 0",
    ),
    digital(
        "Flag match",
        "Light L when flags A and B match, including when both are down.",
        "Up together? A match. Down together? Also a match. I’ll start by checking for a difference, then flip "
        "that answer.",
        "I’d find the mismatch with XOR. One flip turns it into a match signal.",
        "Wire A to X1 and B to X2. Wire X to N1 and N to L. Connect K to R1 and R2 to the top − rail.",
        (buttons, xor, inv, *light, flag_spare),
        "A B",
        "L",
        "1 0 0 1",
    ),
    digital(
        "Two beacons",
        "With A off, light red L0 only. With A on, light green L1 only.",
        "One button. Two answers. I’ll let green copy A and get red to do the reverse. Try both positions.",
        "My green path can go straight through. On the red path I need one flip, so I’d put NOT there.",
        "Wire A to both L1 and N1. Wire N to L0.\n"
        "Run K0 to R1 and K1 to U1. Connect both R2 and U2 to the top − rail.",
        (button, inv, *lights),
        "A",
        "L1 L0",
        "01 10",
    ),
    digital(
        "Split channel",
        "Route call A to L0 when B is off or L1 when B is on. With no call, keep both lights off.",
        "I hear A. B picks a dock. What if B picks one and A goes quiet? I want both lamps dark.",
        "I’d give both AND gates the call. Then I give one B and the other NOT B, so only one has permission.",
        "Wire A to P1 and T1. Wire B to N1 and T2. Connect N to P2.\n"
        "Run P to L0 and T to L1. Wire K0 to R1 and K1 to U1. Run R2 and U2 to the top − rail.",
        (buttons, inv, both, second_and, *lights),
        "A B",
        "L1 L0",
        "00 00 01 10",
    ),
    digital(
        "Crew vote",
        "Light L when at least two of A, B and C vote yes. Three yes votes count too.",
        "Three votes. Two to win. I can count A and B together, or C with either one. Try every pair. What do I get?",
        "I’d test A and B first. Then leave just one of them on and see whether C can finish the pair.",
        "Wire A to P1 and O1. Wire B to P2 and O2. Connect C to T1 and O to T2.\n"
        "Wire P to H1 and T to H2. Run H to L, K to R1 and R2 to the top − rail.",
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
        "Press. I get 1. Let go. I get 0. I want to see if I can read that change on the LED.",
        "Turn A on and off. Which signal lights L?",
    ),
    27: (
        "Either input",
        "Dock A calls? I want the bell. Dock B calls? Same thing. I use OR and test both callers together too. "
        "Still a 1.",
        "Try one caller, then both. Does the light stay on?",
    ),
    28: (
        "Exactly one",
        "One rider? I expect XOR to light the lamp. Two? I expect it to go dark. Is the last seat spoken for by "
        "exactly one rider? That’s my test.",
        "Try two riders. Now let one step aside.",
    ),
    29: (
        "The NAND gate",
        "Both ropes tied? I expect NAND to send 0 and put the warning out. I’ll untie just one rope to check "
        "that it comes back.",
        "Tie both ropes, then release just one. Watch the warning.",
    ),
    30: (
        "The NOR gate",
        "I start one motor. NOR gives me 0. What if I start both? Still 0. I only get a light when both motors are off.",
        "Start a motor, then stop both. Which setting lights L?",
    ),
    31: (
        "Two gates in a row",
        "I send a bit in. First NOT flips it. Second NOT flips it back. My test? Check the bit in the middle and "
        "the one at the end.",
        "Toggle A. Compare the middle signal with the final light.",
    ),
    32: (
        "Building NOR",
        "Out of NOR chips. What can I use? OR spots any occupied space. I flip that answer with NOT to find out "
        "when both spaces are free.",
        "Try one occupied space, then clear both.",
    ),
    33: (
        "Blocking a request",
        "I have a request. Is the tide safe? I flip the warning with NOT, then let AND check both answers. I "
        "need a 1 from each to open the lock.",
        "Keep A on. Toggle B to test the tide lock.",
    ),
    34: (
        "Matching signals",
        "Up and down? XOR sees a mismatch. I flip that answer with NOT. Now up together and down together both "
        "match. I’ll try the two matches.",
        "Change one flag, then the other. When do they match?",
    ),
    35: (
        "Sharing a signal",
        "I have one signal. Can I split it? I send A straight to green, and through NOT to red. Each light gets "
        "its own resistor. Try A both ways.",
        "Change A. Watch the red and green lights trade places.",
    ),
    36: (
        "One call, two paths",
        "A makes the call. B picks the dock. I give each AND one route and a copy of A. What if I pick a dock "
        "with no call? Both lights stay off.",
        "Leave A on while you switch B, then turn A off.",
    ),
    37: (
        "Majority vote",
        "I need two votes. A and B? Yes. C with either one? Also yes. Try each pair. I want the same result from "
        "all three tests.",
        "Try C alone. Add A, then see if A and B can win without C.",
    ),
}

STORIES = {
    26: (
        "I brought three things. A button. A lamp. A hunch.",
        "Press. Release. I want to see if I can spot both signals just by watching the lamp.",
    ),
    27: (
        "I called from this dock. Somebody called from the other. Who rings the bell?",
        "I’ll try a call from A, a call from B, and then both. My bet is the bell rings every time.",
    ),
    28: (
        "I raised my hand for the last seat. So did a pelican. One seat. Two hands. Oops.",
        "I’ll test one rider first. Then two. If there’s a tie, I want the lamp dark.",
    ),
    29: (
        "I tied one rope. Look, the other’s still flapping around. I could use a warning light for that.",
        "I’ll tie both to clear the warning, then pull one loose. Does the light come back?",
    ),
    30: (
        "I heard a splash. Turtles! Can I give them five quiet minutes?",
        "I’ll run one motor, then both, then none. I only want the lookout’s lamp on for quiet water.",
    ),
    31: (
        "I passed a message to one keeper. They flipped it. Then the next keeper flipped it again.",
        "Wait. Did I get my first message back? I’ll peek between the keepers, then check the lamp.",
    ),
    32: (
        "I opened the drawer. No NOR. I checked under the berry basket. Still no NOR.",
        "I do have OR and NOT. What if I put them in a row? I’ll try it with both spaces empty.",
    ),
    33: (
        "I can see the captain asking to pass. I can also see the tide creeping up. Hmm.",
        "I’ll leave their request on while I raise the warning. My bet? The lock stays shut.",
    ),
    34: (
        "I tried both flags up. Match. Both down? Same thing. That’s two ways to agree.",
        "I’ll look for the mismatch first. Then I can flip the result and try those two matches again.",
    ),
    35: (
        "I have one button. I have two lamps. Wait. Can I make them take turns?",
        "Green follows A. Red does the reverse. I’ll try a press and a release and watch both.",
    ),
    36: (
        "I got a cargo call. Which dock? I’d like one light for each.",
        "B picks the dock. A makes the call. I’ll try changing the dock with A off. Do I get any light at all?",
    ),
    37: (
        "I’ve got one vote. I counted the paws, too. Still one vote.",
        "I need a second yes. Which friend? I don’t think it matters. I’ll test each pair to see.",
    ),
}
