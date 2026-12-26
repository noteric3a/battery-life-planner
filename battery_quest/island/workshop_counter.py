"""Program two sampled bits to take a ferry around four distinct stops."""

from functools import partial
from math import pi, sin

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center


DRAFT = tuple(tuple(pg.Rect(x, 233 + 60 * row, 82, 46) for x in (211, 308)) for row in range(4))
LOAD = pg.Rect(109, 496, 412, 51)
TICK = pg.Rect(909, 479, 260, 49)
PORTS = ((640, 266), (1098, 266), (640, 361), (1098, 361))
ARRIVAL = .46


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
        if self.closed and not self.dirty:
            return "cheer", (
                "You visited all four stops and came back! Every clock edge sampled both bits together.",
                "Another order can make a different loop through the same four stops.",
                "The highlighted row is your current stop. Tick reads both bits in that row at once.",
            )
        if self.dirty:
            return "think", (
                "Your draft has changed. What will the ferry do before you load it?",
                "Load puts the draft on the chip. Saved Q only changes on Tick.",
                "Read the highlighted row. Its two loaded bits pick the next stop together.",
            )
        if self.repeated:
            old, new = self.route[-2:]
            cause = (f"The ferry returned to {word(new)} instead of its start at {word(self.route[0])}."
                     if len(self.route) == 5 else f"The ferry repeated {word(new)} before visiting all four stops.")
            return "oops", (
                cause + " Which row sent it there?",
                f"Tick used the loaded row for {word(old)}. Read both bits before changing the draft.",
                "Trace where each stop sends the ferry. Can you find an unvisited stop or a shorter loop?",
            )
        if len(self.route) == 4:
            return "think", (
                "All four stops are marked. Will the next Tick bring the ferry back to where it started?",
                "The Return card shows the start. Compare it with the two bits at Next D.",
                "A loop needs to close at its first stop. Check which loaded row will decide the return.",
            )
        return "think", (
            "Each row is a stop. Pick its next stop with the two draft bits. Load, then Tick to move.",
            "Draft is your plan. On chip shows what the highlighted row will actually do on Tick.",
            "Visit new stops on the first three ticks. The fourth tick should return to your starting stop.",
        )

    def draw(self, c, age, bind=lambda action: action):
        actions = {tuple(rect): bind(action) for rect, _, action in self.controls()}
        c.box((75, 166, 1130, 412), "#0e464b", MINT)
        c.box((79, 170, 1122, 404), "#0e464b", "#26706d")
        for x in (88, 1192):
            for y in (180, 564):
                c.box((x - 5, y - 5, 10, 10), "#adbac7", DEEP)
                c.box((x - 3, y - 1, 6, 2), SEA)
        self.draw_table(c, age, actions)
        self.draw_route(c, age, actions)

    def draw_table(self, c, age, actions):
        c.box((94, 187, 442, 373), DEEP, EDGE)
        c.box((100, 193, 430, 31), SEA)
        for x, label in ((151, "Stop Q"), (252, "Draft D1"), (349, "Draft D0"), (465, "On chip")):
            center(c, label, (x, 208), 18, FOAM)
        for row, buttons in enumerate(DRAFT):
            y = buttons[0].centery
            selected = row == self.q
            c.box((103, y - 27, 424, 54), "#23525c" if selected else "#142d43", MINT if selected else EDGE)
            c.box((112, y - 19, 78, 38), SEA if selected else DEEP, MINT if selected else EDGE)
            center(c, word(row), (151, y), 22, WHITE, True)
            if selected:
                pg.draw.polygon(c.screen, MINT, ((115, y - 6), (115, y + 6), (123, y)))
            for column, rect in enumerate(buttons):
                bit = self.draft[row] >> (1 - column) & 1
                c.button(rect, f"[{row * 2 + column + 1}]  {bit}", actions[tuple(rect)],
                         GOLD if bit else TILE, INK if bit else WHITE)
                if self.edit_pad == (row, column) and self.action == "edit" and age is not None and age < .26:
                    pg.draw.rect(c.screen, WHITE, rect.inflate(4, 4), 2)
            c.box((413, y - 19, 104, 38), DEEP, MINT if selected else EDGE)
            center(c, word(self.active[row]), (465, y), 22, MINT if selected else FOAM, True)
            if self.action == "load" and row in self.changed_rows and age is not None and age < .38:
                x = 392 + round(113 * age / .38)
                c.box((x, y + 20, 9, 3), MINT)
        caption = "Load draft  [L]" if self.dirty else "Loaded  [L]"
        c.button(LOAD, caption, actions[tuple(LOAD)], GOLD if self.dirty else TILE, INK if self.dirty else WHITE)

    def draw_route(self, c, age, actions):
        c.box((549, 187, 638, 373), DEEP, EDGE)
        c.box((555, 193, 626, 31), SEA)
        visited = tuple(dict.fromkeys(self.route))
        c.text("Ferry route", 570, 199, 18, WHITE)
        center(c, f"{len(visited)} / 4 stops", (1100, 208), 18, MINT if len(visited) == 4 else FOAM)
        self.draw_harbor(c, age, visited)
        for index in range(5):
            rect = pg.Rect(566 + 122 * index, 427, 116, 41)
            if index < 4:
                seen = index < len(visited)
                label = word(visited[index]) if seen else "· ·"
                ink = MINT if seen else FOAM
            elif self.closed:
                label, ink = f"Loop {word(self.q)}", MINT
            elif self.repeated:
                label, ink = f"Again {word(self.q)}", SUN
            else:
                label, ink = f"Return {word(self.route[0])}", FOAM
            c.box(rect, SEA if ink == MINT else DEEP, ink if ink != FOAM else EDGE)
            center(c, label, rect.center, 18, ink)
        c.box((566, 475, 321, 55), "#142d43", EDGE)
        for x, label, value, ink in ((636, "Saved Q", self.q, MINT), (810, "Next D", self.sampled, GOLD)):
            center(c, label, (x, 487), 16, FOAM)
            center(c, word(value), (x, 510), 23, ink, True)
        pg.draw.lines(c.screen, FOAM, False, ((713, 506), (726, 506), (726, 496), (738, 496)), 2)
        c.button(TICK, "Tick  [T]", actions[tuple(TICK)], MINT, INK)
        center(c, self.status(), (870, 544), 16, SUN if self.repeated and not self.closed else FOAM)

    def status(self):
        if self.closed:
            return f"Route closed at {word(self.q)}. All four stops visited."
        if self.action == "load":
            return "Loaded both bits. Saved Q stayed put." if self.changed_rows else "The chip already has this draft."
        if self.dirty:
            return "Draft changed. Next D still comes from the chip."
        if self.action == "tick":
            old, new = self.last_tick
            if self.repeated:
                return f"Tick read {word(old)} and saved {word(new)}. That stop was already visited."
            return f"Tick read both bits of row {word(old)}. Saved Q is now {word(new)}."
        return "Tick samples both bits in the highlighted row."

    def draw_harbor(self, c, age, visited):
        c.box((566, 229, 604, 190), "#123e57", EDGE)
        for row in range(6):
            for x in range(584 + 17 * (row % 2), 1146, 51):
                c.box((x, 247 + 27 * row, 21, 2), "#245571")
                c.box((x + 8, 244 + 27 * row, 15, 2), "#245571")
        now_x, now_y = PORTS[self.q]
        ferry = (now_x, now_y + 28)
        if self.action == "tick" and self.last_tick is not None:
            old, new = self.last_tick
            old_x, old_y = PORTS[old]
            start, end = (old_x, old_y + 28), ferry
            if old != new:
                pg.draw.line(c.screen, "#5a9cae", start, end, 2)
            if age is not None and age < ARRIVAL:
                phase = max(0, age / ARRIVAL)
                blend = phase * phase * (3 - 2 * phase)
                ferry = (round(start[0] + (end[0] - start[0]) * blend),
                         round(start[1] + (end[1] - start[1]) * blend - 8 * sin(pi * phase)))
        for index, (x, y) in enumerate(PORTS):
            port(c, x, y, index, index in visited, index == self.q)
        draw_ferry(c, *ferry)


def port(c, x, y, index, visited, current):
    """Keep each dock marked by its state and a visible visit check."""
    c.box((x - 44, y - 20, 88, 40), "#201e33")
    c.box((x - 41, y - 17, 82, 34), "#ab704f", GOLD if current else "#d29a66")
    for offset in (-12, -6, 10):
        c.box((x - 39, y + offset, 78, 2), "#774b47")
    c.box((x - 28, y - 13, 56, 28), DEEP, GOLD if current else EDGE)
    center(c, word(index), (x, y + 1), 18, GOLD if current else WHITE, True)
    if visited:
        c.box((x + 26, y - 22, 22, 20), DEEP, MINT)
        pg.draw.lines(c.screen, MINT, False, ((x + 31, y - 12), (x + 35, y - 8), (x + 42, y - 16)), 2)


def draw_ferry(c, x, y):
    """Draw a small, stepped hull over its wake in the harbor."""
    c.box((x - 28, y + 12, 57, 2), "#69b0c4")
    c.box((x - 19, y + 16, 39, 2), "#3f809a")
    c.box((x - 23, y - 1, 47, 9), DEEP)
    c.box((x - 19, y + 8, 39, 4), DEEP)
    c.box((x - 21, y, 43, 4), "#ffcc77")
    c.box((x - 17, y + 4, 35, 5), "#d37849")
    c.box((x - 13, y - 10, 27, 10), "#fff0bc", DEEP)
    c.box((x - 8, y - 8, 6, 5), "#407988")
    c.box((x + 3, y - 8, 6, 5), "#407988")
    c.box((x - 7, y - 14, 12, 4), "#ee8f61")
