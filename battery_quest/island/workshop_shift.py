"""Parcel ferry, a three-stage serial register on a shared rising edge."""

from functools import cache, partial
from math import pi, sin
from typing import NamedTuple

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, RED, TILE, WHITE
from battery_quest.island import guide_buttons
from battery_quest.island.clock_art import control
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_pulse import clock_wave


INPUTS = tuple(pg.Rect(203 + 111 * bit, 490, 100, 66) for bit in (0, 1))
TICK = pg.Rect(586, 490, 229, 66)
FERRIES = tuple(pg.Rect(853, 224 + 66 * i, 322, 59) for i in range(2))
SEND = pg.Rect(853, 498, 322, 59)
TARGETS = (0b101, 0b110)
# Sending both from reset takes at least four rising edges, in either order.
SHORTEST = 4
NAMES = ("Pier ferry", "Reef ferry")
SCENE = pg.Rect(90, 182, 738, 288)
BERTHS = (24, 78, 132, 186, 232)
TRAVEL = .48
INK_BLUE = "#172842"
WOOD = "#a96949"
BRASS = "#ffcd76"
GLASS = "#a9eacb"
WAKE = "#67bfba"
BIT_INK = ("#c7e0fa", "#ffdf91")


class Transfer(NamedTuple):
    serial: int
    before: int
    after: int


class Dispatch(NamedTuple):
    ferry: int
    word: int
    result: str


class Shift:
    """A local training board clears storage when opened or Reset is chosen."""

    def __init__(self):
        self.serial = self.saved = self.ferry = 0
        self.sent = set()
        self.last_send = self.action = None
        self.mismatched_bits = 0
        self.history = ()
        self.ticks = 0
        self.finished_in = None

    @property
    def last_tick(self):
        return self.history[-1] if self.history else None

    @property
    def ready(self):
        """Only a ferry still at the dock can make use of this word."""
        return next((i for i, code in enumerate(TARGETS) if code == self.saved and i not in self.sent), None)

    @property
    def done(self):
        return len(self.sent) == len(TARGETS)

    def set_input(self, bit):
        self.serial = bit
        self.action = "input"

    def select(self, ferry):
        if ferry != self.ferry:
            self.mismatched_bits = 0
        self.ferry = ferry
        self.action = "select"

    def tick(self):
        before = self.saved
        # Each berth samples its upstream value from before the same rising edge.
        self.saved = self.serial << 2 | before >> 1
        if self.saved != before:
            self.mismatched_bits = 0
        # Four edges cover a parcel from entering Q2 to leaving Q0.
        self.history = (*self.history[-3:], Transfer(self.serial, before, self.saved))
        self.ticks += 1
        self.action = "tick"

    def send(self):
        if self.ferry in self.sent:
            result = "already"
        elif self.saved == TARGETS[self.ferry]:
            self.sent.add(self.ferry)
            if self.done:
                self.finished_in = self.ticks
            result = "sent"
        else:
            result = "mismatch"
        self.last_send = Dispatch(self.ferry, self.saved, result)
        self.mismatched_bits = self.saved ^ TARGETS[self.ferry] if result == "mismatch" else 0
        self.action = "send"

    def controls(self):
        for bit, rect in enumerate(INPUTS):
            yield rect, pg.K_0 + bit, partial(self.set_input, bit)
        for i, rect in enumerate(FERRIES):
            yield rect, (pg.K_a, pg.K_b)[i], partial(self.select, i)
        yield TICK, pg.K_t, self.tick
        yield SEND, pg.K_p, self.send

    def advice(self):
        if self.done:
            best = self.finished_in == SHORTEST
            return "cheer", (
                f"Both ferries sailed in {self.finished_in} Ticks! " + (
                    "You found the shortest route!" if best else "You can reuse bits between ferries."
                ),
                "Replay a Tick. Can you follow one parcel all the way to the exit?",
                "Reset keeps your badge. " + (
                    "Can the other ferry sail first in four Ticks too?" if best else "Can you send both in four Ticks?"
                ),
            )
        failed = self.action == "send" and bool(self.mismatched_bits)
        if self.ready == self.ferry:
            return "skipper", (
                "All three saved bits match! Send the code before you move the parcels.",
                "D waits on the left. Only the three saved boxes count for Send.",
                "Send checks the saved bits and leaves them in place.",
            )
        if self.ready is not None:
            return ("oops" if failed else "compare"), (
                "Hold that code! Could it fit the other ferry?",
                "Read Saved from left to right. Check both ferry codes for the same pattern.",
                "Switching ferries keeps all three bits. Send tests the one you select.",
            )
        direction = "On one Tick, each box copies its left neighbor. The last parcel drops out."
        prediction = "Which parcel has to travel the farthest to reach the end of the code?"
        if self.ferry in self.sent:
            return "skipper", (
                "That ferry has sailed. Select the one still waiting.",
                "Your saved parcels stay here. Can you reuse any of them?",
                direction,
            )
        if failed:
            return "oops", (
                "This code didn't fit. Compare the marked bits with the selected ferry.",
                direction, prediction,
            )
        if self.action == "tick":
            return "think", (
                "The saved code stayed the same. These marks still apply." if self.mismatched_bits else
                "What just moved? Open Replay and follow one parcel from the top row.",
                direction, prediction,
            )
        if self.action == "input":
            return "think", (
                f"D is {self.serial} and waits for Tick. The marked Saved bits still differ." if self.mismatched_bits else
                f"D is set to {self.serial}. It waits here until Tick. Which box will copy it?",
                direction, prediction,
            )
        if self.mismatched_bits:
            return "think", ("Compare the marked saved bits with this ferry's code.", direction, prediction)
        return "hello", (
            "Pick 0 or 1 for D. Tick moves the parcels one spot to the right.",
            "Match the three saved bits to a ferry code, then press Send.",
            prediction,
        )

    def draw(self, c, age, bind=lambda action: action):
        c.box((75, 166, 1130, 412), DEEP, EDGE)
        motion = age if not c.reduced_motion and age is not None and age >= 0 else None
        self.draw_deck(c, motion)
        self.draw_manifest(c, motion, bind)
        c.box((90, 482, 738, 81), SEA, EDGE)
        center(c, "Set D", (147, 523), 25, WHITE)
        for bit, rect in enumerate(INPUTS):
            selected = bit == self.serial
            c.game_button(rect, "", bind(partial(self.set_input, bit)), GOLD if selected else TILE)
            box = c.button_face(rect)
            center(c, bit, (box.centerx, box.centery - 1), 32, INK if selected else WHITE, True)
        clock_wave(c.screen, (435, 508, 129, 31), motion if self.action == "tick" else None)
        control(c, TICK, "Tick", bind(self.tick), "T", MINT, 31)

    def draw_deck(self, c, motion):
        scene = harbor().copy()
        for x in BERTHS[:4]:
            deck(scene, x)
        sailing = self.action == "tick" and motion is not None and motion < TRAVEL
        if sailing:
            t = motion / TRAVEL
            progress = t * t * (3 - 2 * t)
            before = self.last_tick.before
            # The switch still drives D while a copy travels to Q2.
            parcel(scene, BERTHS[0], 49, self.serial)
            for i, bit in enumerate((self.last_tick.serial, *bits(before))):
                a, b = BERTHS[i:i + 2]
                x = a + round((b - a) * progress)
                y = 49 - round(9 * sin(pi * t))
                parcel(scene, x, y, bit)
        else:
            lift = 0
            if self.action == "input" and motion is not None and motion < .28:
                lift = round(6 * sin(pi * motion / .28))
            parcel(scene, BERTHS[0], 49 - lift, self.serial)
            for x, bit in zip(BERTHS[1:4], bits(self.saved), strict=True):
                parcel(scene, x, 49, bit)
        c.screen.blit(pg.transform.scale_by(scene, 3), SCENE)
        pg.draw.rect(c.screen, EDGE, SCENE, 2)
        c.text(f"Ticks  {self.ticks}", 109, 191, 21, SUN, True)
        for x, label in zip(BERTHS, ("D", "Q2", "Q1", "Q0", "Exit"), strict=True):
            mid = SCENE.x + x * 3
            c.box((mid - 38, 228, 76, 39), INK_BLUE)
            center(c, label, (mid, 248), 24, FOAM if label == "Exit" else WHITE, label != "Exit")
        for x, bit, wrong in zip(BERTHS[1:4], bits(self.saved), bits(self.mismatched_bits), strict=True):
            label = pg.Rect(0, 0, 77, 41)
            label.center = (SCENE.x + x * 3, 397)
            c.box(label, DEEP, MINT if sailing else EDGE)
            center(c, bit, label.center, 27, BIT_INK[bit], True)
            if wrong:
                mark_mismatch(c, label)
        center(c, f"D = {self.serial}", (SCENE.x + BERTHS[0] * 3, 397), 25, WHITE)
        edge = self.last_tick
        receipt = ("Set D, then Tick to move one spot." if edge is None
                   else f"Last Tick    D = {edge.serial}     ·     {edge.before:03b} to {edge.after:03b}")
        center(c, receipt, (SCENE.centerx, 448), 25, WHITE)

    def draw_manifest(self, c, motion, bind):
        """Line up the two ferry codes and the saved bits so each column can be compared."""
        c.box((843, 182, 342, 381), SEA, EDGE)
        c.text("Ferries", 858, 194, 21, SUN, True)
        center(c, f"{len(self.sent)}/2 sent", (1114, 203), 23, MINT)
        for i, (rect, name, target) in enumerate(zip(FERRIES, NAMES, TARGETS, strict=True)):
            active = i == self.ferry
            c.game_button(rect, "", bind(partial(self.select, i)), GOLD if active else TILE)
            y = c.button_face(rect).centery - 1
            cap = guide_buttons.keycap("AB"[i])
            c.screen.blit(cap, cap.get_rect(center=(rect.x + 26, y)))
            center(c, name.split()[0], (945, y), 26, INK if active else WHITE)
            draw_word(c, target, y)
            if i in self.sent:
                c.box((1138, y - 14, 28, 28), INK_BLUE)
                pg.draw.lines(c.screen, MINT, False, ((1143, y), (1150, y + 7), (1161, y - 7)), 4)

        sent = self.ferry in self.sent
        failed = bool(self.mismatched_bits)
        ready = self.ready == self.ferry
        frame = RED if failed else MINT if ready or sent else EDGE
        c.box((853, 356, 322, 133), DEEP, frame)
        center(c, "Saved", (925, 382), 26, WHITE)
        draw_word(c, self.saved, 382, TARGETS[self.ferry] if failed else None)
        message, ink = "Compare the codes", FOAM
        if failed:
            message, ink = "Code mismatch", RED
        elif sent:
            message, ink = f"{NAMES[self.ferry]} sent!", MINT
        elif ready:
            message, ink = "Ready to sail", MINT
        center(c, message, (1014, 424), 23, ink)
        self.draw_dispatch(c, motion, failed)
        control(c, SEND, "Send code", bind(self.send), "P", MINT if ready else TILE, 28)

    def draw_dispatch(self, c, motion, failed):
        """The selected ferry either sails or waits at a visible stop marker."""
        lane = pg.Rect(864, 442, 300, 39)
        c.box(lane, "#274a60")
        for x in range(lane.x + 6, lane.right - 12, 19):
            c.box((x, lane.bottom - 6, 11, 2), "#4b8190")
        left, right, water = lane.x + 35, lane.right - 61, lane.y + 32
        sent = self.ferry in self.sent
        if sent:
            fraction = 1.0
            if self.action == "send" and self.last_send.result == "sent" and motion is not None:
                fraction = min(1, motion / .82)
            boat = left + round((right - left) * fraction)
            for i in range(1, 5):
                x = boat - 22 - (8 + round(8 * fraction)) * i
                if x >= lane.left + 3:
                    c.box((x, water + i % 2 * 2, 10, 3), WAKE)
        elif failed and self.action == "send" and motion is not None and motion < .30:
            boat = left + round(5 * sin(motion * 42))
        else:
            boat = left
        if self.action == "select" and motion is not None and motion < .32:
            water -= round(4 * sin(pi * motion / .32))
        hull = ("#ffb76c", "#e9a9c5")[self.ferry]
        pg.draw.polygon(c.screen, INK_BLUE, ((boat - 30, water - 14), (boat + 30, water - 14),
                                            (boat + 20, water + 3), (boat - 20, water + 3)))
        pg.draw.polygon(c.screen, hull, ((boat - 26, water - 11), (boat + 25, water - 11),
                                        (boat + 18, water), (boat - 18, water)))
        c.box((boat - 15, water - 24, 30, 12), hull)
        c.box((boat - 18, water - 27, 36, 4), WHITE)
        for dx in (-11, -2, 7):
            c.box((boat + dx, water - 21, 5, 6), DEEP)
        c.box((boat - 21, water - 8, 41, 3), WHITE)
        mark = lane.right - 16
        if sent:
            pg.draw.lines(c.screen, MINT, False, [(mark - 9, water - 13), (mark - 3, water - 7),
                                                 (mark + 8, water - 21)], 4)
        elif failed:
            for dy in (-8, 8):
                pg.draw.line(c.screen, RED, (mark - 8, water - 14 + dy), (mark + 8, water - 14 - dy), 4)
        else:
            c.box((mark - 2, water - 25, 4, 21), FOAM)


def draw_word(c, word, y, compare=None):
    for i, value in enumerate(bits(word)):
        x = 1019 + i * 44
        wrong = compare is not None and value != bits(compare)[i]
        tile = pg.Rect(x - 19, y - 19, 39, 39)
        c.box(tile, INK_BLUE, RED if wrong else EDGE)
        center(c, value, (x, y), 24, BIT_INK[value], True)
        if wrong:
            mark_mismatch(c, tile)


def mark_mismatch(c, tile):
    """Link the same incorrect saved bit in the register and the ferry's code."""
    pg.draw.rect(c.screen, RED, tile, 3)
    c.box((tile.centerx - 12, tile.bottom + 1, 24, 4), RED)


def bits(word):
    return (word >> 2, word >> 1 & 1, word & 1)


@cache
def harbor():
    """Paint a small, layered waterfront for sharp 3× scaling."""
    s = pg.Surface((246, 96))
    for y, h, color in ((0, 9, "#314667"), (9, 9, "#385775"), (18, 7, "#496981"),
                        (25, 5, "#6e7f89"), (30, 51, "#285468"), (81, 15, INK_BLUE)):
        s.fill(color, (0, y, 246, h))
    pg.draw.circle(s, "#e8b78a", (212, 18), 13)
    pg.draw.circle(s, "#ffe7ad", (212, 18), 10)
    for x, y, w in ((7, 26, 28), (36, 19, 15), (54, 23, 31), (161, 25, 23), (192, 27, 40)):
        s.fill("#40597a", (x, y, w, 31 - y))
        s.fill("#7d829b", (x + 2, y - 1, w - 4, 2))
    for i in range(88):
        x, y = i * 29 % 245, 33 + i * 13 % 46
        s.fill("#438694" if i % 3 else WAKE, (x, y, 4 + i % 6, 1))
    s.fill(INK_BLUE, (2, 60, 207, 8))
    s.fill(WOOD, (3, 61, 206, 5))
    s.fill(BRASS, (3, 61, 205, 1))
    for x in range(9, 206, 8):
        s.fill("#714838", (x, 63, 1, 3))
    for x in (53, 107, 161, 214):
        pg.draw.line(s, GLASS, (x - 5, 49), (x + 5, 49), 2)
        pg.draw.polygon(s, GLASS, [(x + 4, 45), (x + 9, 49), (x + 4, 53)])
    pg.draw.polygon(s, INK_BLUE, [(215, 59), (244, 59), (239, 70), (220, 70)])
    pg.draw.polygon(s, "#be6565", [(216, 60), (243, 60), (239, 65), (220, 65)])
    s.fill(BRASS, (217, 60, 26, 2))
    return s


def deck(s, x):
    s.fill(INK_BLUE, (x - 16, 38, 32, 28))
    s.fill("#547b88", (x - 14, 39, 28, 20))
    s.fill("#315e76", (x - 12, 41, 24, 17))
    for dx in (-16, 13):
        s.fill(WOOD, (x + dx, 38, 3, 30))
        s.fill(BRASS, (x + dx, 38, 3, 2))
    s.fill("#d98d56", (x - 14, 58, 28, 5))
    s.fill(BRASS, (x - 13, 58, 26, 1))


def parcel(s, x, y, bit):
    side, cover = ("#426b91", "#7daacb") if bit == 0 else ("#c97946", "#ebad61")
    s.fill(INK_BLUE, (x - 11, y - 8, 22, 17))
    s.fill(side, (x - 10, y - 6, 20, 14))
    s.fill(cover, (x - 9, y - 7, 18, 4))
    s.fill(INK_BLUE, (x - 5, y - 4, 10, 10))
    ink = BIT_INK[bit]
    if bit == 0:
        pg.draw.rect(s, ink, (x - 3, y - 3, 7, 8), 2)
    else:
        s.fill(ink, (x, y - 3, 2, 8))
        s.fill(ink, (x - 2, y - 2, 2, 2))
        s.fill(ink, (x - 2, y + 3, 6, 2))
