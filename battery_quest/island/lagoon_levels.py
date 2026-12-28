"""Logic Grove practice stops. IDs are save keys, independent of map position."""

from battery_quest.island.island_levels import (
    Module,
    both,
    button,
    buttons,
    digital,
    either,
    inv,
    led,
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
third_button = Module("Button", ("C",), power="C+")
boat_light = (led("L K", fixture="boat"), light[1])
post_light = (led("L K", fixture="post"), light[1])
buoy_light = (led("L K", fixture="buoy"), light[1])
safe_light = (led("L1 K1", green=True, fixture="post"), resistance("U1 U2"))

LEVELS = (
    digital(
        "First signal",
        "Power the button from the top + rail. Make the red light L follow A through the 330 Ω resistor.",
        "Quick check at A. I feed PWR with 5 V. Press? I read 5 V at A. Release? Back to 0 V. Watch L follow it.",
        "I’d start with PWR on the top + rail. Then I can use A to see whether the button makes the lamp follow.",
        "The 330 Ω resistor and berry lamp share one path. The resistor can sit on either side of the lamp.",
        (button, *light),
        "A",
        "L",
        "0 1",
    ),
    digital(
        "Ferry bell",
        "Light the ferry signal only when at least one dock calls (A or B) and the captain enables departures (C).",
        "A calls. B calls. Either counts. I still want C before I ring the bell. Try a call with the permit off.",
        "I want two answers first. Has either dock called? Do I have permission? The bell needs both.",
        "Combine the two dock calls, then check the captain’s permission. Keep the lantern and resistor in one path.",
        (buttons, either, *boat_light, third_button, both),
        "A B C",
        "L",
        "0 0 0 1 0 1 0 1",
        requirements=(
            "Light the bell on the ferry when either dock calls (A or B) and the captain gives permission (C).",
            "Keep the light off without a call or without permission.",
        ),
    ),
    digital(
        "One ticket",
        "Light the boarding lamp for exactly one rider (A or B). The crew override C can open boarding in any case.",
        "One request? I’ve got a rider. Two? That’s a tie. I want the crew to be able to settle it with C.",
        "I’d run the same tie twice. Both riders on, C off. Then C on. Watch what changes.",
        "Wire A and B to X1 and X2. Feed X and C to O1 and O2. Connect O to L, K to R1 and R2 to −.",
        (buttons, xor, *post_light, third_button, either),
        "A B C",
        "L",
        "0 1 1 1 1 1 0 1",
    ),
    digital(
        "Mooring repair",
        "Repair the missing signal. The red warning L stays on until both ropes are tied. Then green L1 turns on.",
        "Red works. Green doesn’t. Where does the signal stop? I’ll start at the warning output and follow it.",
        "I’ve got one good clue, the red warning. I want green to show the reverse of that same signal.",
        "Reconnect the warning output P to the inverter input N1. Green L1 follows N.",
        (buttons, part("NAND", "P1 P2 P", "NAND"), *buoy_light, inv, *safe_light),
        "A B",
        "L L1",
        "10 10 10 01",
    ),
    digital(
        "Quiet water",
        "Light the lookout post when both motors A and B are off and the lookout confirms clear water with C.",
        "Motor A? Off. Motor B? Off. NOR gives me quiet water. I still need C before I want the lookout’s light.",
        "I’d leave C on and try one motor. Then the other. Which time does my lookout lose the light?",
        "Wire A and B to O1 and O2. Feed O and C to P1 and P2. Connect P to L, K to R1 and R2 to −.",
        (buttons, part("NOR", "O1 O2 O", "NOR"), *post_light, third_button, both),
        "A B C",
        "L",
        "0 1 0 0 0 0 0 0",
        guided_input="C",
    ),
    digital(
        "Harbor relay",
        "Use two NOT gates. The boat lamp L shows the opposite of A. The dock lamp L1 repeats A.",
        "First keeper flips my signal. Second keeper flips it again. Hang on. I think I’ve got the original call "
        "back at the dock.",
        "I follow the first output to two places. The relay shows the flip. One more NOT should give me A back.",
        "Feed A to N1. Send N to L and F1, and F to L1. Give each LED a resistor to ground.",
        (button, inv, part("NOT", "F1 F", "NOT"), *boat_light, *safe_light),
        "A",
        "L L1",
        "10 01",
    ),
    digital(
        "Empty berth",
        "Build NOR with OR and NOT. Light L only when spaces A and B are both empty.",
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
        "Light the matching flag signal only when A and B agree and the flag watcher enables it with C.",
        "Up together? A match. Down together? Also a match. I want to show it only when C says the watcher is looking.",
        "I’ll look for different flags with XOR first. Then I flip the answer and check C.",
        "Wire A and B to X1 and X2, X to N1, and N and C to P1 and P2. Run P to L and K through a resistor to −.",
        (buttons, xor, inv, *post_light, third_button, both, flag_spare),
        "A B C",
        "L",
        "0 1 0 0 0 0 0 1",
        requirements=(
            "Light the flag signal when A and B are both raised or both lowered, with C on.",
            "Keep the signal dark while the flags differ or when C is off.",
        ),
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
        (three, both, either, second_and, second_or, *buoy_light),
        "A B C",
        "L",
        "0 0 0 1 0 1 1 1",
    ),
)

# Each trial asks for a contrast the player can observe on the finished board.
TRIALS = {
    26: (
        ("1", "Click A on the right or Shift-click its face on the board. A gold lock means it stays pressed."),
        ("0", "Click A on the right again to release it. Watch the lock disappear and the berry go dark."),
    ),
    27: (
        ("100", "Call from A with departures disabled."),
        ("101", "Give the captain’s permission with C."),
        ("001", "Clear both calls while departures stay enabled."),
    ),
    28: (("110", "Make both riders request a seat. The boarding lamp stays off."),
         ("111", "Use C to override the tie."), ("010", "Let B request a seat alone.")),
    29: (("11", "Tie both ropes. The green lamp should replace the warning."),
         ("10", "Release rope B. Watch the warning return.")),
    30: (("001", "Confirm quiet water with C."),
         ("101", "Start motor A while C stays on.")),
    31: (("1", "Turn A on. The first NOT should darken the boat. The second should light the dock."),
         ("0", "Turn A off. Does the boat light up as the dock goes dark?")),
    32: (("01", "Fill space B only."), ("00", "Empty both spaces. Watch L turn on.")),
    33: (("10", "Ask for passage with only A on."), ("11", "Raise B as well. Can A get through?")),
    34: (("111", "Raise both flags and enable the watcher."), ("110", "Disable the watcher while the flags match.")),
    35: (("1", "Turn A on for green L1."), ("0", "Turn A off for red L0.")),
    36: (
        ("10", "Call with A on and B off. Look for L0."),
        ("11", "Keep the call on. Turn B on for L1."),
        ("01", "Leave B on and release A. Both lights should go dark."),
    ),
    37: (
        ("001", "Pick just one vote from A, B or C."),
        ("101", "Turn on C and either A or B. Leave the other vote off."),
        ("110", "Turn on A and B. Leave C off."),
    ),
}

TOPICS = {
    26: (
        "Reading a signal",
        "I start at PWR. 5 V. I press A and read 1 (5 V). I let go and read 0 (ground). Can I see both readings "
        "on the lamp?",
        "Turn A on and off. Which signal lights L?",
    ),
    27: (
        "Calls and permission",
        "I have a call. OR says yes. A permit? That’s a separate test. I hand both answers to AND and ring the "
        "bell when both are high.",
        "Try a call with the permit off, then turn the permit on.",
    ),
    28: (
        "One ticket or an override",
        "One rider? I expect XOR to light the lamp. Two? I expect it to go dark. Then I can add the crew’s "
        "override through OR. Watch the wire between the gates.",
        "Try both riders, then turn on the crew override.",
    ),
    29: (
        "Trace a broken connection",
        "Both ropes tied? I expect NAND to send 0. I flip that bit with NOT for the green lamp. If I lose green "
        "alone, where do the two signals split?",
        "Tie both ropes. Which light should come on?",
    ),
    30: (
        "A quiet watch",
        "I want both motors quiet. NOR checks that. I also want the lookout on duty. I give both answers to AND. "
        "Then I look for L.",
        "Turn on the lookout. Start one motor and watch the lights.",
    ),
    31: (
        "Two gates in a row",
        "The first NOT sends one signal to two places. It lights the boat at L and feeds the second NOT. "
        "That gate flips it again for the dock at L1. Green means enabled, even when a gate sends 0.",
        "Toggle A. Compare the middle signal with the final light.",
    ),
    32: (
        "Building NOR",
        "A boat sends 1 when it docks. OR tells me if either space is busy. NOT lights the berth signal "
        "only when both spaces are free.",
        "Try one occupied space, then clear both.",
    ),
    33: (
        "Blocking a request",
        "This time I flip only B, the high tide warning. A goes straight to AND. The lock opens when "
        "the captain asks and the tide is low.",
        "Keep A on. Toggle B to test the tide lock.",
    ),
    34: (
        "Match two flags",
        "Up and down? XOR sees a mismatch. I flip that answer with NOT. Now up together and down together both "
        "match. I still need the permit to show it.",
        "Raise both flags, then toggle the permit.",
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
        "Wait. One more check. I’ll have the bell wait for the captain’s permit, whichever dock called.",
    ),
    28: (
        "I raised my hand for the last seat. So did a pelican. One seat. Two hands. Oops.",
        "I’ll test one rider first. Then two. If we tie, I want the crew to have a button of their own.",
    ),
    29: (
        "I tied both ropes. No green light. Huh. Did a jumper come loose?",
        "Red still works. That’s my clue. I’ll follow the signal from there and look for a gap.",
    ),
    30: (
        "I heard a splash. Turtles! Can I give them five quiet minutes?",
        "First I’ll stop both motors. Then I’ll turn on the lookout. I want the lamp to show when I’ve done both.",
    ),
    31: (
        "I passed a message to one keeper. They flipped it. Then the next keeper flipped it again.",
        "Watch the boat after the first flip. Does the dock get my original message back after the second?",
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
        "I want one last check. I’ll switch off the captain’s permit and see if I can keep the lamp dark even "
        "with a match.",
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
