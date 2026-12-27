"""Program two sampled bits to take a ferry around four distinct stops."""

from functools import partial

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island import ferry_harbor
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_pulse import CLOCK_RISE_TIME, clock_wave


DRAFT = tuple(tuple(pg.Rect(x, 228 + 67 * row, 103, 55) for x in (221, 336)) for row in range(4))
LOAD = pg.Rect(100, 498, 495, 59)
TICK = pg.Rect(966, 498, 221, 59)
TRIP = tuple(pg.Rect(621 + 116 * index, 413, 102, 74) for index in range(5))
READ_COLOR = "#594527"
CAPTURE_COLOR = "#22645d"


def word(value):
    return f"{value:02b}"


class Counter:
    """A loaded row gives both next-state bits for one shared clock edge."""

    def __init__(self, start=0):
        self.q = start
        self.draft = (0, 0, 0, 0)
        self.active = self.draft
        self.route = [start]
        self.done = False
        self.action = None
        self.edit_pad = None
        self.changed_rows = ()
        self.last_tick = None

    @property
    def dirty(self):
        return self.draft != self.active

    @property
    def sampled(self):
        return self.active[self.q]

    @property
    def repeated(self):
        return self.route[-1] in self.route[:-1]

    @property
    def closed(self):
        return len(self.route) == 5 and self.route[-1] == self.route[0]

    def edit(self, row, column):
        """Toggle one draft bit without disturbing the circuit or the ferry."""
        draft = list(self.draft)
        draft[row] ^= 2 >> column
        self.draft = tuple(draft)
        self.edit_pad = (row, column)
        self.action = "edit"

    def load(self):
        """Try a changed program from the current port, without clocking it."""
        self.changed_rows = tuple(i for i, (draft, active) in enumerate(zip(self.draft, self.active, strict=True))
                                  if draft != active)
        if self.changed_rows:
            self.active = self.draft
            self.route = [self.q]
        self.action = "load"

    def tick(self):
        """Read the active row once and commit its two bits together."""
        old, new = self.q, self.sampled
        if self.repeated:
            self.route = [old]
        self.q = new
        self.route.append(new)
        self.done |= self.closed
        self.last_tick = (old, new)
        self.action = "tick"

    def controls(self):
        for row, buttons in enumerate(DRAFT):
            for column, rect in enumerate(buttons):
                yield rect, pg.K_1 + 2 * row + column, partial(self.edit, row, column)
        yield LOAD, pg.K_l, self.load
        yield TICK, pg.K_t, self.tick

    def advice(self):
        if self.closed and self.dirty and self.action == "tick":
            return "cheer", (
                "The chip's route brought us home! Your draft is still separate.",
                "We visited four stops on the loaded plan. Tick always reads the chip.",
                "Compare your new draft in Test run. Your real trip stays here.",
            )
        if self.closed and not self.dirty:
            return "cheer", (
                "Four different stops and back home! Both digits were read together on every Tick.",
                "There are six ways around the bay. Can you find another?",
                "Try a different draft in Test run. Your badge stays safe.",
            )
        if self.dirty:
            row = self.edit_pad[0] if self.action == "edit" else self.q
            changed = self.draft[row] != self.active[row]
            clue = (f"Row {word(row)} has a new plan. The chip still says {word(self.active[row])}."
                    if changed else "Some rows still differ. Look for the crossed equals signs.")
            if self.action == "tick":
                old, new = self.last_tick
                clue = (f"We stayed at {word(old)}. Tick read {word(old)} from the chip, even with a new draft."
                        if old == new else
                        f"Tick read {word(new)} from row {word(old)} on the chip. Your draft is still separate.")
            return "think", (
                clue,
                "Try Test run. Compare the route on the chip with your draft, one Tick at a time.",
                "Load copies every row to the chip. The ferry stays here until you Tick.",
            )
        if self.repeated:
            old, new = self.route[-2:]
            cause = (f"The ferry returned to {word(new)} instead of its start at {word(self.route[0])}."
                     if len(self.route) == 5 else f"The ferry repeated {word(new)} too soon. Which row sent it there?")
            return "oops", (
                cause,
                f"We set off from {word(old)}. Follow that row across to the chip.",
                "Check that row in your draft. Could a different turn keep the loop going?"
                if len(self.route) < 5 else "Compare the first and last stops. Which turn should bring us home?",
            )
        if len(self.route) == 4:
            return "think", (
                "Four stops! Will the next Tick bring the ferry home?",
                "Compare Next with the first stop on your trip.",
                "Both digits on the chip come from the row where you are now.",
            )
        if self.action == "load":
            return "think", (
                f"Loaded! Start a fresh trip from {word(self.q)}." if self.changed_rows else
                "The chip already has this plan. Your trip continues.",
                "Follow the bright row to the right. Where will the next Tick take us?",
                "On the clock's upward step, the ferry takes both digits together.",
            )
        if self.action == "tick":
            old, new = self.last_tick
            return "think", (
                f"Row {word(old)} brought us to {word(new)}. Which row will we read now?",
                "Saved is Q, your current stop. Next is D, ready for another Tick.",
                "A stop can lead to only one place. Watch for a short loop.",
            )
        return "think", (
            "Each row is a stop. Change the big draft digits to plan where it leads.",
            "Tap a digit or use keys 1 to 8. Load copies your plan to the chip.",
            "Tick follows the plan on the chip. Can you get home on the fourth Tick?",
        )

    def draw(self, c, age, bind=lambda action: action):
        if c.reduced_motion:
            age = None
        origin = self.last_tick[0] if self.action == "tick" else None
        landing = origin is not None and age is not None and CLOCK_RISE_TIME <= age < ferry_harbor.ARRIVAL
        actions = {tuple(rect): bind(action) for rect, _, action in self.controls()}
        c.box((75, 166, 1130, 412), "#0e464b", MINT)
        c.box((79, 170, 1122, 404), "#0e464b", "#26706d")
        self.draw_table(c, age, actions, origin)
        ferry_harbor.draw(c, self, age, tuple(dict.fromkeys(self.route)))
        self.draw_trip(c, origin is not None, landing)
        self.draw_clock(c, age, origin, landing)
        _button(c, TICK, "Tick  [T]", actions[tuple(TICK)], MINT, INK)

    def draw_table(self, c, age, actions, origin):
        c.box((90, 180, 515, 386), DEEP, EDGE)
        c.box((98, 186, 499, 36), SEA)
        for x, label, ink in ((154, "Row", WHITE), (330, "Draft", SUN), (538, "On chip", MINT)):
            center(c, label, (x, 204), 24, ink)
        for row, buttons in enumerate(DRAFT):
            y = buttons[0].centery
            here = self.q == row
            read = row == origin
            rising = read and age is not None and 0 <= age < CLOCK_RISE_TIME
            c.box((98, y - 30, 499, 61), "#205262" if here else "#142d43", MINT if here else EDGE)
            if here:
                pg.draw.polygon(c.screen, MINT, [(106, y - 10), (106, y + 10), (119, y)])
            if rising:
                c.box((123, y - 23, 68, 49), READ_COLOR)
            center(c, word(row), (157, y + 1), 27, SUN if read else WHITE, True)
            if read:
                _pair_bracket(c, 157, y + 21, SUN)
            for column, rect in enumerate(buttons):
                bit = self.draft[row] >> (1 - column) & 1
                _bit_button(c, rect, 2 * row + column + 1, bit, actions[tuple(rect)])
                if self.action == "edit" and self.edit_pad == (row, column) and age is not None and age < .26:
                    pg.draw.rect(c.screen, WHITE, rect.inflate(2, 2), 2)
            same = self.draft[row] == self.active[row]
            for dy in (-6, 3):
                c.box((451, y + dy, 24, 4), FOAM if same else SUN)
            if not same:
                pg.draw.line(c.screen, SUN, (454, y + 12), (472, y - 13), 4)
            wrote = self.action == "load" and row in self.changed_rows
            flash = age is not None and 0 <= age < .36
            fill = DEEP
            if rising:
                fill = READ_COLOR
            elif flash and wrote:
                fill = CAPTURE_COLOR
            c.box((485, y - 22, 105, 45), fill, MINT if here else EDGE)
            center(c, word(self.active[row]), (538, y - 2), 27, SUN if read else MINT if here else FOAM, True)
            if read or wrote:
                # Bracket the pair as one word. The mint row arrow still marks where the ferry is now.
                _pair_bracket(c, 538, y + 17, SUN if read else MINT)
            if wrote and flash:
                # A write moves into each changed cell together on Load.
                x = 437 + round(46 * age / .36)
                pg.draw.polygon(c.screen, MINT, [(x, y + 19), (x, y + 27), (x + 9, y + 23)])
        if self.dirty:
            _button(c, LOAD, "Load draft onto chip  [L]", actions[tuple(LOAD)], GOLD, INK)
        else:
            _button(c, LOAD, "Draft loaded  [L]", actions[tuple(LOAD)], TILE, WHITE)

    def draw_trip(self, c, clocked, landing):
        for index, rect in enumerate(TRIP):
            x = rect.centerx
            present = index < len(self.route)
            last = index == len(self.route) - 1
            read = clocked and index == len(self.route) - 2
            saved = clocked and last
            early = last and self.repeated and not self.closed
            color = SUN if early else MINT if present else FOAM
            label = ("Start", "1", "2", "3", "4")[index]
            if early:
                label = "Again"
            elif self.closed and last:
                label = "Home"
            fill = CAPTURE_COLOR if landing and saved else SEA if present else DEEP
            c.box(rect, fill, color if last else EDGE)
            center(c, label, (x, 431), 21, color)
            if present:
                ink = SUN if read else MINT if saved else color
                center(c, word(self.route[index]), (x, 465), 27 if read or saved else 24, ink, True)
                if read or saved:
                    _pair_bracket(c, x, 481, ink)
            else:
                c.box((x - 12, 463, 24, 4), EDGE)
            if index < 4:
                pg.draw.polygon(c.screen, FOAM, [(x + 54, 443), (x + 54, 457), (x + 63, 450)])

    def draw_clock(self, c, age, origin, landing):
        c.box((620, 498, 333, 59), DEEP, EDGE)
        for x, label, value, color in ((668, "Row", origin, SUN), (786, "Saved", self.q, MINT),
                                       (905, "Next", self.sampled, FOAM)):
            saved = label == "Saved"
            fill = CAPTURE_COLOR if landing and saved else SEA if value is not None else DEEP
            c.box((x - 39, 503, 78, 49), fill, color if value is not None else EDGE)
            center(c, label, (x, 514), 19, color if value is not None else FOAM)
            if value is None:
                c.box((x - 10, 536, 20, 3), EDGE)
            else:
                center(c, word(value), (x, 536), 25, color, True)
        clock_wave(c.screen, (712, 518, 32, 15), age if origin is not None else None)
        pg.draw.polygon(c.screen, FOAM, [(840, 521), (840, 533), (851, 527)])


def _pair_bracket(c, x, bottom, color):
    """Mark the two digits as the same sampled or saved word."""
    pg.draw.lines(c.screen, color, False,
                  ((x - 27, bottom - 4), (x - 27, bottom), (x + 27, bottom), (x + 27, bottom - 4)), 3)


def _face(c, rect, action, fill):
    c.button(rect, "", action, fill)
    pressed = c.press_point and rect.collidepoint(c.press_point)
    age = c.press_age if pressed and not c.reduced_motion else None
    return rect.centery - 1 + board_buttons.face_depth(age)


def _button(c, rect, text, action, fill, ink):
    y = _face(c, rect, action, fill)
    center(c, text, (rect.centerx, y), 25, ink)


def _bit_button(c, rect, key, bit, action):
    """Separate the small shortcut tile from the digit the player changes."""
    y = _face(c, rect, action, GOLD if bit else TILE)
    c.box((rect.x + 10, y - 14, 29, 31), DEEP)
    c.box((rect.x + 10, y - 15, 29, 28), SEA, FOAM)
    center(c, key, (rect.x + 24, y - 1), 20, WHITE)
    center(c, bit, (rect.x + 70, y + 1), 30, INK if bit else WHITE, True)
