"""The Cargo Count guide introduces place value before showing the gates."""

from functools import partial

import pygame as pg

from battery_quest.common.console import INK, MINT, TILE, WHITE
from battery_quest.island.fixtures import capture_frame
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_parts import ordered_lamps, pixel_part

CARGO_COUNT = 13

COUNTING_TITLE = "Counting in binary"
COUNTING_INTRO = (
    "Two digits. That’s all I get in binary. 0 is dark, 1 is lit. Each digit is a bit. "
    "I count pairs of crates on the left and singles on the right. Ready to try it?"
)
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
