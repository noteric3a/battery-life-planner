"""Show why a glowing lamp still needs the other series resistor."""

import pygame as pg

from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_branches import miniature
from battery_quest.island.island_polarity import supply
from battery_quest.island.island_pulse import LOW_TRACE, YELLOW, pulse


def series_repair_at(game, target):
    """Use the checked insert repair and the parts in the actual conducting path."""
    repair, route = game.pier_fix, game.first_path
    if (game.number != 2 or game.circuit.short or game.circuit.bare_leds
            or not repair or not repair.insert or not route
            or game.marked_wire != repair.wire or target not in repair.wire):
        return
    return SeriesRepairGuide(route, repair.insert)


class SeriesRepairGuide:
    """Compare the resistors and show the gap that remains during the repair."""

    def __init__(self, route, missing):
        self.resistor = next(part for part in route.components if part.ohms)
        self.lamp = next(part for part in route.components if part.led)
        self.missing = missing
        self.parts = (route.components[0], missing, route.components[1])
        self.goal = self.resistor.ohms + missing.ohms
        self.since = None
        self.lines = (
            f"The lamp lights through {self.resistor.ohms:g} Ω. The goal is {self.goal:g} Ω in one loop.",
            f"Find the {missing.ohms:g} Ω resistor by its stripes. Add it to the same loop.",
            "The lamp stays dark while an end is open. Join both ends before Check.",
        )

    @staticmethod
    def event(c, page, event):
        return False

    def draw(self, c, page, age):
        if page != 2:
            self.since = None
        if not page:
            return False
        c.box((102, 84, 1076, 484), DEEP, MINT)
        c.box((111, 93, 1058, 466), SEA, EDGE)
        if page == 1:
            self.compare(c)
        else:
            if self.since is None:
                self.since = c.animation_time
            center(c, "Finish the loop", (640, 142), 31, SUN, True)
            self.path(c, 253, closed=False)
            self.path(c, 435, closed=True)
        return True

    def compare(self, c):
        """Match the color bands and show how the two values add up."""
        compare_resistors(c, self.resistor, self.missing, "To add")

    def path(self, c, y, *, closed):
        """Illustrate an open end and a completed path without board coordinates."""
        c.box((149, y - 61, 982, 137), DEEP, EDGE)
        center(c, "Loop closed" if closed else "Loop open", (270, y - 20), 30, SUN)
        center(c, "Lamp on" if closed else "Lamp off", (270, y + 24), 29, MINT if closed else FOAM)
        left, right = 422, 1083
        if closed:
            pg.draw.line(c.screen, YELLOW, (left, y), (right, y), 5)
            if c.reduced_motion:
                pulse(c.screen, ((980, y), (1040, y)), 0, steady=True)
            else:
                phase = (c.animation_time - self.since) / 1.8
                pulse(c.screen, ((left + 32, y), (right - 32, y)), phase)
        else:
            pg.draw.line(c.screen, LOW_TRACE, (left, y), (789, y), 5)
            pg.draw.line(c.screen, LOW_TRACE, (839, y), (right, y), 5)
            for x in (789, 839):
                pg.draw.circle(c.screen, "#ff9183", (x, y), 7, 3)
        for x, part in zip((565, 725, 925), self.parts, strict=True):
            image = pg.transform.scale_by(miniature(part, True, closed), 2 if part.ohms else 3)
            c.screen.blit(image, image.get_rect(center=(x, y)))
            if part.ohms:
                center(c, f"{part.ohms:g} Ω", (x, y + 45), 25, GOLD if part == self.missing else WHITE)
        supply(c, left, y, True)
        supply(c, right, y, False)


def compare_resistors(c, resistor, other, other_label):
    """Show the resistor in the circuit and the part that completes the target value."""
    center(c, "Compare the resistors", (640, 142), 31, SUN, True)
    for x, part, label, value in (
        (305, resistor, "In the loop", resistor.ohms),
        (640, other, other_label, other.ohms),
        (975, None, "Goal", resistor.ohms + other.ohms),
    ):
        c.box((x - 121, 205, 242, 269), DEEP, GOLD if part == other else EDGE)
        center(c, label, (x, 253), 29, GOLD if part == other else WHITE)
        if part:
            image = pg.transform.scale_by(miniature(part, True, False), 3)
            c.screen.blit(image, image.get_rect(center=(x, 331)))
        center(c, f"{value:g} Ω", (x, 419 if part else 342), 36, MINT if part is None else WHITE, True)
    center(c, "+", (472, 332), 42, SUN, True)
    center(c, "=", (807, 332), 42, SUN, True)
