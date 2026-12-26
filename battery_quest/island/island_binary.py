"""The Cargo Count guide introduces place value before showing the gates."""

from functools import partial
from math import pi, sin

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island import island_elephant as elephant
from battery_quest.island.fixtures import capture_frame
from battery_quest.island.guide_reaction import thought
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_parts import ordered_lamps, pixel_part

CARGO_COUNT = 13

COUNTING_TITLE = "Counting in binary"
RESPONSES = ("No crates yet", "One short", "That's two!", "One extra")
COUNT_STEPS = (
    ("Start at zero", "Empty basket. Two dark lamps. I read 00. What if I add one crate?"),
    ("Count one", "One crate. I light the ones lamp. I read twos first, then ones. That’s 01."),
    ("Carry a pair", "Two loose crates become one pair in Twos. Ones is empty. I read the new bits as 10."),
    ("Count three", "One pair. One single. I get 11. For four I need one more place on the left. That gives me 100."),
)
TWOS_BIT = pg.Rect(602, 325, 237, 150)
ONES_BIT = pg.Rect(857, 325, 237, 150)
MISS_CLUES = {
    0: "Both places are dark. What does each place add when lit?",
    1: "That's one short. Are both lights worth the same number of crates?",
    3: "That's one extra. Which place is counting the single crate?",
}
CARRY_TIME = .76


def crate_count(number):
    """Format an ordinary crate count beside its written bits."""
    return f"{number} {'crate' if number == 1 else 'crates'}"


class CountingGuide:
    """Step through four counts and let the player build the bits for two."""

    total = len(COUNT_STEPS) + 1

    def __init__(self):
        """Open at zero with the knowledge-skip control available."""
        self.page = 0
        self.answer = 0
        self.checked = False
        self.complete = False
        self.can_skip = True
        self.carry = None
        self.loads = {}

    def change_load(self, demo, step):
        """Remember each valid switch choice. Use the sample only for Show me."""
        if step > demo.step and demo.step_matched:
            self.loads[demo.step] = "".join(str(demo.bits[p]) for p in demo.buttons)
        if step < demo.step and step in self.loads:
            return self.loads[step]
        if step == 0:
            return "00"
        return self.loads.get(step - 1, demo.exercises[step - 1][0])

    def adder_clue(self, demo):
        """Explain the visible total without prescribing one particular switch."""
        count = sum(demo.bits.values())
        if demo.step == demo.last_step:
            return "Try any load. On the board, Shift-click holds a button. Open the truth table to test a row."
        if demo.step_matched:
            if count == 2:
                return "A pair! AND lights Twos. No singles are left, so XOR turns Ones off. I read 10."
            pin = "A" if demo.bits["A"] else "B"
            return f"{pin} alone works! XOR lights Ones. I read 01. Does the other button work on its own?"
        if count == 0 and demo.step:
            return "Both buttons are off. Each one adds a crate. How many do we need?"
        if count == 2 and not demo.step:
            return "That’s a pair. Can you leave just one crate? Watch which light changes."
        return demo.exercises[demo.step][1]

    @property
    def practicing(self):
        """Show the answer controls after the four counting examples."""
        return self.page == len(COUNT_STEPS)

    @property
    def solved(self):
        """Require a checked answer of one pair and zero singles."""
        return self.checked and self.answer == 2

    @property
    def progress(self):
        """Include the practice page in the guide’s progress."""
        return f"Step {self.page + 1} of {self.total}"

    @property
    def heading(self):
        """Label the current action in the guide's dialogue."""
        if self.practicing and self.checked:
            return RESPONSES[self.answer]
        return "Show two crates" if self.practicing else COUNT_STEPS[self.page][0]

    @property
    def prompt(self):
        """Explain carry or respond to the player's practice answer."""
        if not self.practicing:
            return COUNT_STEPS[self.page][1]
        if self.solved:
            return "Yes! I read 10. One pair. Zero singles. Can I get two gates to light those bits for me?"
        if self.checked:
            return f"Wait. {self.answer:02b} shows {crate_count(self.answer)}. {MISS_CLUES[self.answer]}"
        return "Show two crates. Click a card to flip its bit or use the arrow keys. Then check your answer."

    @property
    def next_label(self):
        """Name the action that actually happens on the current page."""
        if self.solved:
            return "See the adder   >"
        if self.practicing:
            return "Check answer"
        return "Try it   >" if self.page == len(COUNT_STEPS) - 1 else "Add a crate   +"

    def advance(self):
        """Add a crate, start practice, check the answer or open the adder."""
        self.can_skip = False
        if not self.practicing:
            self.page += 1
            self.carry = object() if self.page == 2 else None
            if self.practicing:
                self.answer = 0
                self.checked = False
        elif self.solved:
            self.complete = True
        else:
            self.checked = True

    def back(self):
        """Return to the previous count or reopen the completed practice."""
        self.carry = None
        if self.complete:
            self.complete = False
        elif self.page:
            self.page -= 1

    def flip(self, weight):
        """Change one practice bit and ask the player to check it again."""
        self.answer ^= weight
        self.checked = False


def cargo_guide(c, demo, *, large=False):
    """Keep the same reaction through zoom. The drawing owns no hit targets."""
    checked = demo.practicing and demo.checked
    phase = demo.page if not checked else demo.total + demo.answer
    if checked:
        if demo.solved:
            caption, mark = "Ready for gates!", "bulb"
        else:
            caption, mark = "Compare the pallets", "?"
    elif demo.practicing:
        caption, mark = "Set your bits", None
    else:
        caption, mark = ("Start with 00", "A single crate", "A pair of crates", "A pair and one")[demo.page], None
    _guide_pose(c, demo, phase, caption, mark, large, point=demo.page == 2)
    if not large:
        bit_key(c)


def _guide_pose(c, demo, phase, caption, mark, large, *, point=False):
    """Use the same gestures and reserved space throughout the crate lesson."""
    x, floor, height = (559, 776, 54) if large else (313, 369, 138)
    motion = c.menu.motion(c, (demo, "elephant"), phase)
    age = c.animation_time - motion.start
    active = motion.origin != motion.target and not c.reduced_motion
    solved = mark == "bulb"
    lift = 0
    if mark == "?":
        speaking = active and age < .87 and int(age * 8) % 2 == 0
        pose = elephant.story_sprite(elephant.POINT, True, True, speaking)
        image = pg.transform.scale(pose, (round(pose.get_width() * height / pose.get_height()), height))
    elif solved and active and age < .56:
        lift = round(height * .14 * sin(pi * age / .56))
        image = elephant.sprite(elephant.LEAP, height)
    else:
        pose = elephant.POINT if solved or point else elephant.IDLE
        image = elephant.sprite(pose, height)
        if not c.reduced_motion:
            lift = round(2 * sin(4 * age))
    width = image.get_width() * 2 // 3
    pg.draw.ellipse(c.screen, "#071c32", (x - width // 2, floor - 4, width, 9))
    c.screen.blit(image, image.get_rect(midbottom=(x, floor - lift)))
    if large:
        badge = pg.Rect(640, 720, 227, 50)
        c.box(badge, SEA, MINT if solved else EDGE)
        center(c, caption, badge.center, 20, MINT if solved else WHITE)
    if mark:
        icon = thought(mark)
        if large:
            icon = pg.transform.scale(icon, (34, 34))
        at = (615, 735) if large else (470, 241)
        c.screen.blit(icon, icon.get_rect(center=at))


def adder_guide(c, demo, *, large=False):
    """Match each gate's rule to its real lamp, in the primer's reading order."""
    count = sum(demo.bits.values())
    free = demo.step == demo.last_step
    if free:
        caption, mark = "Try a new load", None
    elif demo.step_matched:
        caption, mark = "Load matched!", "bulb"
    else:
        goal = demo.exercises[demo.step][0].count("1")
        caption = f"Goal  ·  {crate_count(goal)}"
        mark = "?" if abs(count - goal) > 1 or count == 2 else None
    _guide_pose(c, demo, 3 * demo.step + count, caption, mark, large, point=bool(count))
    if large:
        return
    center(c, "When does each light turn on?", (334, 411), 20, WHITE)
    rules = ((235, "AND", "Both buttons"), (433, "XOR", "Just one button"))
    result = demo.result
    for lamp, (x, gate, rule) in zip(ordered_lamps(demo.level), rules, strict=True):
        pin = lamp.pins[0]
        bit = result[pin]
        motion = c.menu.motion(c, (demo, "load", pin), bit)
        age = c.animation_time - motion.start if motion.target > motion.origin and not c.reduced_motion else None
        frame = pixel_part(lamp, (bit, capture_frame(age)), 3)
        c.box((x - 92, 436, 184, 139), SEA if bit else DEEP, SUN if bit else EDGE)
        center(c, gate, (x, 459), 19, SUN if bit else FOAM, True)
        center(c, rule, (x, 487), 19, WHITE)
        c.screen.blit(frame, frame.get_rect(center=(x - 33, 534)))
        center(c, f"{pin} = {bit}", (x + 45, 534), 20, SUN if bit else FOAM)


def adder_tray(c, demo):
    """Keep the input sum separate from the two outputs that encode it."""
    a, b = demo.bits["A"], demo.bits["B"]
    result = demo.result
    c.box((571, 506, 240, 62), SEA, EDGE)
    center(c, "A + B", (689, 522), 18, FOAM)
    center(c, f"{a} + {b}  =  {crate_count(a + b)}", (690, 550), 21, WHITE)
    pg.draw.line(c.screen, MINT, (819, 537), (842, 537), 4)
    pg.draw.polygon(c.screen, MINT, ((846, 537), (835, 529), (835, 545)))
    for x, pin, name in ((919, "L1", "Twos"), (1059, "L0", "Ones")):
        bit = result[pin]
        c.box((x - 65, 506, 130, 62), SEA, SUN if bit else EDGE)
        center(c, name, (x - 17, 522), 18, SUN if bit else FOAM)
        center(c, bit, (x + 39, 522), 19, SUN if bit else WHITE, True)
        c.box((x - 36, 561, 72, 3), "#d18e5f")
    # Move the load as a unit. The two crates keep their spacing even on a quick reversal.
    tray = c.menu.motion(c, (demo, "pallet"), 919 if a and b else 1059, .48)
    middle = round(tray.value(c.animation_time))
    for pin, on in demo.bits.items():
        x = middle + ((-15 if pin == "A" else 15) if a and b else 0)
        drop = c.menu.motion(c, (demo, "drop", pin), on, .31)
        if on:
            y = 550 - round(6 * (1 - drop.value(c.animation_time)))
            _loose_crate(c, x, y)


def bit_key(c):
    """Explain light state and place value independently of the player's answer."""
    center(c, "Each light shows one bit", (334, 416), 21, WHITE)
    c.box((143, 439, 382, 46), SEA, EDGE)
    for x, on in ((251, False), (417, True)):
        ink = GOLD if on else FOAM
        pg.draw.circle(c.screen, ink, (x - 58, 460), 13)
        pg.draw.circle(c.screen, WHITE if on else DEEP, (x - 58, 460), 9)
        c.box((x - 65, 473, 14, 5), ink)
        center(c, "1 = on" if on else "0 = off", (x + 21, 462), 22, ink)
    center(c, "Read the left light first", (334, 506), 20, WHITE)
    for x, place in ((235, "Twos"), (433, "Ones")):
        c.box((x - 92, 529, 184, 46), SEA, EDGE)
        if place == "Twos":
            _loose_crate(c, x - 65, 551)
        _loose_crate(c, x - 36, 551)
        center(c, place, (x + 38, 552), 21, WHITE)


def draw_counting(c, demo, level):
    """Show the two digit positions, the crates they represent, and binary order."""
    c.box((559, 308, 578, 269), DEEP, EDGE)
    practicing = demo.practicing
    count = demo.answer if practicing else demo.page
    cards = (("Twos", 2, TWOS_BIT, "Left"), ("Ones", 1, ONES_BIT, "Right"))
    for lamp, (place, weight, box, key) in zip(ordered_lamps(level), cards, strict=True):
        bit = int(bool(count & weight))
        if practicing and not demo.solved:
            c.button(box, "", partial(demo.flip, weight), SEA if bit else TILE)
            box = c.button_face(box)
        else:
            c.box(box, SEA, EDGE)
        x, y = box.centerx, box.top
        center(c, f"{place}   ·   {lamp.pins[0]}", (x, y + 22), 16, FOAM)
        # Each pile lands only when its bit rises. Adding a single to an
        # existing pair leaves the pair on its pallet.
        lift = c.menu.motion(c, (demo, weight), bit, .72)
        age = c.animation_time - lift.start if lift.target > lift.origin and not c.reduced_motion else None
        image = pixel_part(lamp, (bit, capture_frame(age)), 3)
        c.screen.blit(image, image.get_rect(center=(x - 24, y + 71)))
        center(c, bit, (x + 57, y + 71), 24, SUN if bit else WHITE, True)
        if practicing and not demo.solved:
            pg.draw.rect(c.screen, MINT, box, 2)
            center(c, f"Click or press {key}", (x, y + 123), 16, MINT)
        else:
            center(c, crate_count(weight * bit), (x, y + 123), 16, SUN if bit else FOAM)

    if practicing and not demo.checked:
        center(c, f"Your bits   {count:02b}", (848, 511), 21, WHITE)
    elif practicing and not demo.solved:
        draw_comparison(c, count)
    elif not practicing and count == 2:
        age = None
        if demo.carry is not None and not c.reduced_motion:
            started = c.menu.motion(c, (demo, demo.carry), 1).start
            age = c.animation_time - started
        draw_carry(c, age)
    else:
        center(c, f"Binary {count:02b}   =   {crate_count(count)}", (848, 511), 21, SUN)

    if not practicing:
        marker = round(c.menu.slide(c, (demo, "binary"), 654 + count * 129))
        c.box((marker - 25, 568, 50, 3), SUN)
        for value in range(len(COUNT_STEPS)):
            x = 654 + value * 129
            active = value == count
            c.box((x - 31, 539, 62, 27), MINT if active else SEA, EDGE)
            center(c, f"{value:02b}", (x, 552), 15, INK if active else FOAM)
            if value < len(COUNT_STEPS) - 1:
                center(c, "›", (x + 64, 551), 21, FOAM)


def draw_comparison(c, count):
    """Show the amount the player chose and the requested amount side by side."""
    for x, label, value, color in ((624, f"Your bits {count:02b}", count, SUN), (867, "Goal", 2, MINT)):
        c.box((x, 486, 205, 64), SEA, EDGE)
        center(c, label, (x + 102, 503), 17, FOAM)
        for i in range(value):
            _loose_crate(c, x + 53 + (2 * i - value + 1) * 15, 529)
        c.box((x + 10, 539, 86, 3), "#d18e5f")
        center(c, crate_count(value), (x + 149, 529), 21, color)


def _loose_crate(c, x, y):
    """A warm timber crate shares the level's pallet lamp colors."""
    c.box((x - 13, y - 9, 26, 19), INK)
    c.box((x - 11, y - 7, 22, 15), "#b25e3b")
    c.box((x - 9, y - 6, 18, 12), "#f9ae61")
    c.box((x - 11, y - 7, 22, 2), "#fff0a6")
    pg.draw.line(c.screen, "#81433e", (x - 8, y - 4), (x + 8, y + 5), 3)
    pg.draw.line(c.screen, "#c06e42", (x + 8, y - 4), (x - 8, y + 5), 2)


def draw_carry(c, age):
    """Two visible crates leave Ones and settle on the same Twos pallet."""
    c.box((579, 480, 538, 55), SEA, EDGE)
    center(c, "One pair", (713, 492), 18, MINT)
    center(c, "01 + 01 = 10", (848, 492), 18, SUN)
    center(c, "Two singles", (996, 492), 18, FOAM)
    starts, ends = (956, 1014), (698, 728)
    c.box((669, 529, 88, 4), "#d18e5f")
    c.box((669, 523, 3, 5), "#d18e5f")
    c.box((754, 523, 3, 5), "#d18e5f")
    for x in starts:
        pg.draw.rect(c.screen, "#6d95a4", (x - 12, 508, 24, 21), 1)
    pg.draw.line(c.screen, "#87bfae", (795, 518), (904, 518), 2)
    pg.draw.polygon(c.screen, MINT, ((788, 518), (799, 513), (799, 523)))

    # Keep the crates loose through the page turn before sliding them together.
    land = .22
    progress = 1 if age is None else max(0, min(1, (age - land) / (CARRY_TIME - land)))
    eased = progress * progress * (3 - 2 * progress)
    drop = 0 if age is None else round(5 * max(0, 1 - age / land))
    for i, (start, end) in enumerate(zip(starts, ends, strict=True)):
        x = round(start + (end - start) * eased)
        _loose_crate(c, x, 518 - (drop if i else 0))
    if progress == 1:
        c.box((680, 530, 5, 4), SUN)
        c.box((741, 530, 5, 4), SUN)
