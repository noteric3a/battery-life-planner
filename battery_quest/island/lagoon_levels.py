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
        "I watch A first. When it’s 1, I have a signal that can light the LED. When it’s 0, both ends of the "
        "path are at ground.",
        "I’d send the button’s signal from A through the LED branch.",
        "Wire A to L and K to R1. Connect R2 to the top − rail. Press A to test.",
        (button, *light),
        "A",
        "L",
        "0 1",
    ),
    digital(
        "Ferry bell",
        "Light L when either dock calls. Keep it lit if both A and B call together.",
        "I’ve got two docks asking for one ferry. I want A alone, B alone, and both together to ring the same bell.",
        "I’d give A and B separate OR inputs. See whether a call from each dock lights L.",
        "Wire A to O1, B to O2 and O to L. Connect K to R1 and R2 to the top − rail.",
        (buttons, either, *light),
        "A B",
        "L",
        "0 1 1 1",
    ),
    digital(
        "One ticket",
        "Light L when exactly one rider, A or B, asks for the last seat.",
        "I can spot a single request with XOR. If the two riders tie, I want the last-seat light to stay off.",
        "I’d try A alone, then B alone, then both. XOR lights up when the two inputs differ.",
        "Wire A to X1, B to X2 and X to L. Connect K to R1 and R2 to the top − rail.",
        (buttons, xor, *light),
        "A B",
        "L",
        "0 1 1 0",
    ),
    digital(
        "Loose ropes",
        "Keep warning light L on until both crews report their ropes tied.",
        "NAND flips the answer from AND. Each 1 means a rope is tied. Until both are tied, keep the warning on.",
        "Give each rope a NAND input. Both tied? The light goes out.",
        "Wire A to P1, B to P2 and P to L. Connect K to R1 and R2 to the top − rail.",
        (buttons, part("NAND", "P1 P2 P", "NAND"), *light),
        "A B",
        "L",
        "1 1 1 0",
    ),
    digital(
        "Quiet water",
        "Light L only when both motors A and B are off.",
        "I’m listening for both motors to fall quiet. NOR gives me a 1 when A and B are both off.",
        "I’d try the motors one at a time, then switch both off. See when L comes on.",
        "Wire A to O1, B to O2 and O to L. Connect K to R1 and R2 to the top − rail.",
        (buttons, part("NOR", "O1 O2 O", "NOR"), *light),
        "A B",
        "L",
        "1 0 0 0",
    ),
    digital(
        "Double flip",
        "Pass A through both NOT gates so L shows the original signal again.",
        "The first gate flips the message. The second flips it back. Follow the middle wire to see the opposite of A.",
        "Send A through one NOT gate, then the other.",
        "Wire A to N1, N to F1 and F to L. Connect K to R1 and R2 to the top − rail.",
        (button, inv, part("NOT", "F1 F", "NOT"), *light),
        "A",
        "L",
        "0 1",
    ),
    digital(
        "Empty berth",
        "Build NOR from OR and NOT. Light L only if both mooring spaces are empty.",
        "I check each space for a boat. OR tells me when either one is full. I’ll flip that result for my "
        "all-clear light.",
        "I’d get the busy answer from OR first, then let NOT turn it into an empty-berth signal.",
        "Wire A to O1 and B to O2. Wire O to N1 and N to L. Connect K to R1 and R2 to the top − rail.",
        (buttons, either, inv, *light),
        "A B",
        "L",
        "1 0 0 0",
    ),
    digital(
        "Tide lock",
        "Light L if captain A requests passage and the high-tide warning B is off.",
        "I’ll pass on A while the tide warning B is low. I want the lock closed any time B goes high.",
        "I’d flip B to get a safe-water signal. Give AND that signal and the captain’s request.",
        "Wire B to N1. Wire A to P1 and N to P2. Connect P to L, K to R1 and R2 to the top − rail.",
        (buttons, inv, both, *light),
        "A B",
        "L",
        "0 0 1 0",
    ),
    digital(
        "Flag match",
        "Light L when flags A and B match, including when both are down.",
        "I count two ways to match. Both flags up or both down. I’ll use XOR to find a difference, then turn "
        "that result around.",
        "My first check is XOR for a mismatch. Flip it with NOT to light L for a match.",
        "Wire A to X1 and B to X2. Wire X to N1 and N to L. Connect K to R1 and R2 to the top − rail.",
        (buttons, xor, inv, *light, flag_spare),
        "A B",
        "L",
        "1 0 0 1",
    ),
    digital(
        "Two beacons",
        "With A off, light red L0 only. With A on, light green L1 only.",
        "I can send A along two branches. Green gets A as it is. Red gets the flipped answer.",
        "I’d send A straight to green and put a NOT gate on its way to red.",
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
        "I’m following the call on A. B picks the channel. I want the chosen light to turn on only if a call is there.",
        "I’d give both AND gates A. One gets B for permission, and the other gets NOT B.",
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
        "I’m counting pairs. A and B can carry the vote. If one of them says yes, a yes from C puts them over the line.",
        "I’d try A and B together first. Then see what C does when only one of them says yes.",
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
        "I watch the signal at A. When I press the button, I read 1 at A and the LED lights. When I release it, "
        "I read 0 and the LED goes dark.",
        "Turn A on and off. Which signal lights L?",
    ),
    27: (
        "Either input",
        "I give A and B separate OR inputs. The gate sends me a 1 when either one is called, including when both "
        "docks call together.",
        "Try one caller, then both. Does the light stay on?",
    ),
    28: (
        "Exactly one",
        "I ask XOR whether exactly one rider wants the seat. One request lights L. When both put a hand up, I get 0.",
        "Try two riders. Now let one step aside.",
    ),
    29: (
        "The NAND gate",
        "I expect NAND to put the warning out once both ropes are tied. NOT flips that same answer for my green "
        "light. I’ll follow the point where the signal splits.",
        "Tie both ropes, then release just one. Watch the warning.",
    ),
    30: (
        "The NOR gate",
        "I can check for quiet with NOR. One motor running sends me 0. I get 1 only when both motors are off.",
        "Start a motor, then stop both. Which setting lights L?",
    ),
    31: (
        "Two gates in a row",
        "I keep an eye on the middle signal. The first NOT flips it, and the second flips it back. I should get "
        "the same answer out that I put in.",
        "Toggle A. Compare the middle signal with the final light.",
    ),
    32: (
        "Building NOR",
        "I can make my own NOR. OR says a space is full when either sensor is on. I run that answer through NOT "
        "to find out whether both spaces are free.",
        "Try one occupied space, then clear both.",
    ),
    33: (
        "Blocking a request",
        "I’ll flip the tide warning to get a safe-water signal. Then I give the captain’s request and safe water "
        "to AND. I need both to let the boat pass.",
        "Keep A on. Toggle B to test the tide lock.",
    ),
    34: (
        "Matching signals",
        "I use XOR to find a mismatch. NOT flips the result so up together and down together both count as a match.",
        "Change one flag, then the other. When do they match?",
    ),
    35: (
        "Sharing a signal",
        "I can send a single output to more than one input. I give one light A unchanged and send the other "
        "through NOT. Each light gets its own resistor.",
        "Change A. Watch the red and green lights trade places.",
    ),
    36: (
        "One call, two paths",
        "I use B to choose a path. That’s one permission at a time. Each AND also needs the call from A, so both "
        "lights stay off when A is low.",
        "Leave A on while you switch B, then turn A off.",
    ),
    37: (
        "Majority vote",
        "I count a majority once I see two votes out of three. A and B can get me there, or C can join either "
        "one. Try the pairs and see if each works.",
        "Try C alone. Add A, then see if A and B can win without C.",
    ),
}

STORIES = {
    26: (
        "I’m Strawberry Elephant. I’ve got a call button, a light, and a hunch we can make the ferry crew’s signal visible.",
        "I’ll try the button both ways before I reach for a gate. Watch the light with me.",
    ),
    27: (
        "I’m across the water with a basket full of berries. I want either dock to be able to ring the ferry bell.",
        "I’ll try one dock at a time, then call from both. The bell should ring all three times.",
    ),
    28: (
        "I called for the last seat. A pelican did, too. I make that a tie.",
        "I’ll light the lamp for exactly one request. If we both ask, I want it dark.",
    ),
    29: (
        "I nearly slid right off the landing. I think the green all-clear lost a jumper.",
        "I’ll start with the red warning. It still works, so let’s follow what it sends.",
    ),
    30: (
        "I heard a splash. Baby turtles! I’d like both motors quiet while they pass.",
        "I’ll give the lookout a light when both motors are off.",
    ),
    31: (
        "I gave the first keeper a signal. They flipped it. Then the next keeper flipped it again.",
        "I think I’ve got my original signal back. Let’s check the middle and the end.",
    ),
    32: (
        "I checked the shelf. We used our last NOR chip.",
        "I still need to know whether both spaces are free. I’m betting two spare gates can tell me.",
    ),
    33: (
        "I can see the captain waiting at the bridge. I’d watch the tide warning, even with a request coming in.",
        "I’d like that warning to keep the lock closed whenever the water is high.",
    ),
    34: (
        "I can match the flags two ways. Up together or down together.",
        "I think I can find the mismatch first and then flip the answer.",
    ),
    35: (
        "I have one button and two lights. I’ll send its signal straight to the green beacon.",
        "I want red to do the reverse. Let’s flip the signal on that branch and test both lights.",
    ),
    36: (
        "I heard the cargo call. I’m checking which dock it’s for before I light anything.",
        "I’ll use B to choose. If no call comes in on A, I want both docks quiet.",
    ),
    37: (
        "I only get one vote, even with all these paws. I’ve spotted a pattern, though.",
        "I expect any pair of yes votes to carry it. Try a different pair each time.",
    ),
}
