"""An unscored majority experiment. Only votes cast by the player earn stamps."""

from math import pi, sin

import pygame as pg

from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.island.fixtures import voter
from battery_quest.island.guide_reaction import elephant_pose
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_parts import ordered_lamps, pixel_part

VOTE = 37
PAIRS = ("AB", "AC", "BC")
STEPS = (
    ("100", "Tap any bird to vote yes. Will one wing light the lamp?"),
    ("101", "Keep that wing up. What happens if one more bird joins in?"),
    ("111", "Two birds won. What if the last one joins them?"),
    ("110", "Lower one wing. Can a different pair win too?"),
)


def voters(bits):
    """Keep names independent of the order in which switches were pressed."""
    return "".join(pin for pin in "ABC" if bits[pin])


class VoteGuide:
    """Remember a player's examples inside this lesson, never on the board."""

    def __init__(self):
        self.tried = set()
        self.choices = {}
        self.before = {}

    def record(self, bits):
        pair = voters(bits)
        if pair in PAIRS:
            self.tried.add(pair)

    def matches(self, demo):
        if demo.step == demo.last_step:
            return len(self.tried) == len(PAIRS)
        raised = voters(demo.bits)
        if demo.step == 3 and raised == self.choices.get(1):
            return False
        return len(raised) == STEPS[demo.step][0].count("1")

    def change(self, demo, step):
        """Use the player's row for Next and Back. Show me gives a compatible example."""
        if step < demo.step and step in self.before:
            return self.before[step]
        if step != demo.step + 1:
            return STEPS[step - 1][0] if step else "000"
        pattern = "".join(str(demo.bits[p]) for p in "ABC")
        self.before[demo.step] = pattern
        if not self.matches(demo):
            pattern = STEPS[demo.step][0]
            if demo.step == 1 and self.choices.get(0) == "B":
                pattern = "011"
            elif demo.step == 3 and self.choices.get(1) == "AB":
                pattern = "101"
        self.choices[demo.step] = "".join(p for p, bit in zip("ABC", pattern, strict=True) if bit == "1")
        return pattern

    def heading(self, demo):
        if demo.step == demo.last_step:
            return "All pairs tried!" if self.matches(demo) else "Find every pair"
        if self.matches(demo):
            return ("One vote", "A majority!", "All three!", "New pair!")[demo.step]
        return ("One wing up", "Find a pair", "All wings up", "Switch pairs")[demo.step]

    def clue(self, demo):
        raised = voters(demo.bits)
        names = " + ".join(raised)
        if demo.step == demo.last_step:
            if self.matches(demo):
                return "You tested every pair! On the board, start with a single yes vote."
            return "Try two birds at a time to stamp each pair. Or go to the board when you’re ready."
        if self.matches(demo):
            return (f"{names} alone leaves the lamp dark. How many more votes might we need?",
                    f"{names} wins! Two out of three is more than half. That’s a majority.",
                    "All three agree. Did the lamp change when the last bird joined?",
                    f"{names} wins too! Does it matter which two birds vote yes?")[demo.step]
        if demo.step == 3 and len(raised) == 2:
            return f"{names} still wins. Swap one of those birds for the bird with its wing down."
        if demo.step == 3 and len(raised) == 3 and self.choices.get(1):
            return f"You tried {' + '.join(self.choices[1])}. Lower one wing to find a different winning pair."
        goal = STEPS[demo.step][0].count("1")
        if len(raised) > goal:
            return "Too many wings for this test. Tap a bird again to lower its wing."
        if demo.step and not raised:
            return "No wings up yet. Each bird gets one vote. Tap any bird to start."
        if demo.step in (2, 3) and len(raised) == 1:
            return f"{names} is voting alone. Invite another bird and watch the lamp."
        return STEPS[demo.step][1]


def vote_guide(c, demo, *, large=False):
    """Point from a familiar show of hands to a count and the actual lamp."""
    count = sum(demo.bits.values())
    done = demo.step == demo.last_step
    mark = "bulb" if demo.step_matched else "?" if not done and count else None
    caption = f"{len(demo.vote.tried)} of 3 pairs" if done else f"{count} of 3 votes"
    elephant_pose(c, demo, 4 * demo.step + count, caption, mark, large, point=bool(count))
    if large:
        return
    center(c, "A majority is more than half", (334, 410), 21, WHITE)
    lamp = ordered_lamps(demo.level)[0]
    for n in range(4):
        x = 188 + 97 * n
        on = int(demo.level.table[(1 << n) - 1][0])
        current = count == n
        c.box((x - 45, 436, 90, 136), SEA if current else DEEP, MINT if current else EDGE)
        center(c, f"{n} yes", (x, 458), 19, MINT if current else WHITE)
        for i in range(3):
            c.box((x - 33 + i * 24, 478, 18, 10), SUN if i < n else DEEP, SUN if i < n else FOAM)
        image = pixel_part(lamp, (on, 0), 3)
        c.screen.blit(image, image.get_rect(center=(x, 521)))
        center(c, "ON" if on else "OFF", (x, 554), 18, SUN if on else FOAM)


def pair_stamps(c, demo):
    """Stamp only exact pairs. Three yes votes never fill three stamps."""
    center(c, "Pairs tried", (644, 519), 18, WHITE)
    center(c, f"{len(demo.vote.tried)} of 3", (644, 545), 18, MINT, True)
    raised = voters(demo.bits)
    for j, pair in enumerate(PAIRS):
        x = 779 + 136 * j
        found = pair in demo.vote.tried
        mark = c.menu.motion(c, (demo, "stamp", pair), int(found), .37)
        age = c.animation_time - mark.start
        hop = 0
        if not c.reduced_motion and mark.target > mark.origin and age < .37:
            hop = round(7 * sin(pi * age / .37))
        c.box((x - 62, 502, 124, 62), SEA, GOLD if raised == pair else MINT if found else EDGE)
        for offset, pin in zip((-31, 5), pair, strict=True):
            bird = pg.transform.scale_by(voter(pin, found), 2)
            c.screen.blit(bird, bird.get_rect(center=(x + offset, 523 - hop)))
        center(c, " + ".join(pair), (x - 13, 550), 17, WHITE)
        c.box((x + 29, 523, 22, 22), DEEP, MINT if found else FOAM)
        if found:
            pg.draw.lines(c.screen, MINT, False, ((x + 33, 533), (x + 39, 539), (x + 47, 528)), 4)
