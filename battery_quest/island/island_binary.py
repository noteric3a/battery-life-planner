"""The Cargo Count guide introduces place value before showing the gates."""

from functools import partial

import pygame as pg

from battery_quest.common.console import INK, MINT, TILE, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_signals import lamp

CARGO_COUNT = 13

COUNTING_TITLE = "Counting in binary"
COUNTING_INTRO = (
    "Binary has just two digits, 0 and 1. Each digit is a bit. A lit lamp means 1. "
    "A dark lamp means 0. Read from left to right. The left lamp is worth two crates. "
    "The right lamp is worth one crate."
)
COUNT_STEPS = (
    ("Start at zero", "Both bits are 0. Press Add a crate to begin counting."),
    ("Count one", "One crate lights the ones lamp. Read twos first, then ones. One crate is written 01."),
    ("Carry a pair", "Two ones make a pair. Turn on the twos lamp and clear the ones lamp. Two is written 10."),
    ("Count three", "One pair and one single make 11. Four needs a new place on the left, so it is written 100."),
)
TWOS_BIT = pg.Rect(602, 325, 237, 150)
ONES_BIT = pg.Rect(857, 325, 237, 150)


def crate_count(number):
    """Format an ordinary crate count beside its written bits."""
    return f"{number} {'crate' if number == 1 else 'crates'}"


class CountingGuide:
    """Step through four counts and let the player build the bits for two."""

    def __init__(self):
        """Open at zero with the knowledge-skip control available."""
        self.page = 0
        self.answer = 0
        self.checked = False
        self.complete = False
        self.can_skip = True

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
        return f"Step {self.page + 1} of {len(COUNT_STEPS) + 1}"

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
            return "Exactly. Binary 10 shows one pair and zero singles. Now see how two gates set these lamps."
        if self.checked:
            return f"{self.answer:02b} shows {crate_count(self.answer)}. Try one pair in twos and leave ones empty."
        return "Click the lamps to show two crates. Then check your answer."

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
            if self.practicing:
                self.answer = 0
                self.checked = False
        elif self.solved:
            self.complete = True
        else:
            self.checked = True

    def back(self):
        """Return to the previous count or reopen the completed practice."""
        if self.complete:
            self.complete = False
        elif self.page:
            self.page -= 1

    def flip(self, weight):
        """Change one practice bit and ask the player to check it again."""
        self.answer ^= weight
        self.checked = False


def crate(c, x, y, loaded):
    """Show one crate or its empty storage position beneath a bit."""
    rect = pg.Rect(x - 11, y - 10, 22, 20)
    c.box(rect, "#ac713b" if loaded else DEEP, "#e7ad62" if loaded else EDGE)
    if loaded:
        c.box((x - 9, y + 4, 18, 3), "#70452d")
        pg.draw.line(c.screen, "#ffd48d", (x - 7, y + 4), (x + 6, y - 6), 2)


def draw_counting(c, demo):
    """Show the two digit positions, the crates they represent, and binary order."""
    c.box((559, 308, 578, 269), DEEP, EDGE)
    practicing = demo.practicing
    count = demo.answer if practicing else demo.page
    for place, weight, pin, box in (("Twos", 2, "L1", TWOS_BIT), ("Ones", 1, "L0", ONES_BIT)):
        bit = int(bool(count & weight))
        if practicing and not demo.solved:
            c.button(box, "", partial(demo.flip, weight), SEA if bit else TILE)
            box = c.button_face(box)
        else:
            c.box(box, SEA, EDGE)
        x, y = box.centerx, box.top
        center(c, f"{place}   ·   {pin}", (x, y + 24), 16, FOAM)
        lamp(c, x - 34, y + 70, bit, False)
        center(c, bit, (x + 25, y + 70), 24, SUN if bit else WHITE, True)
        for i in range(weight):
            crate(c, x + (2 * i - weight + 1) * 13, y + 122, bool(bit and (not practicing or demo.checked)))

    if practicing and not demo.checked:
        center(c, f"Your bits   {count:02b}", (848, 511), 21, WHITE)
    else:
        center(c, f"Binary {count:02b}   =   {crate_count(count)}", (848, 511), 21, SUN)

    if not practicing:
        for value in range(len(COUNT_STEPS)):
            x = 654 + value * 129
            active = value == count
            c.box((x - 31, 539, 62, 27), MINT if active else SEA, EDGE)
            center(c, f"{value:02b}", (x, 552), 15, INK if active else FOAM)
            if value < len(COUNT_STEPS) - 1:
                center(c, "›", (x + 64, 551), 21, FOAM)
