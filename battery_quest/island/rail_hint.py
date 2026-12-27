"""Trace an isolated supply jumper without energizing the checked circuit."""

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.common.wiring import LOWER_PLUS, TOP_PLUS, hole, strip
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, EDGE, SEA, SUN, center
from battery_quest.island.island_circuit import rail_name
from battery_quest.island.practice_choice import choose, draw_choice

POINTS = ((340, 400), (640, 303), (940, 400))
CONTROLS = tuple(pg.Rect(x - 124, 477, 248, 55) for x, _ in POINTS)
CONTACTS = tuple(pg.Rect(x - 40, y - 37, 80, 74) for x, y in POINTS)
ORIGIN = (490, 207)


def rail_at(game, target):
    """Only explain a checked, unpowered rail feeding a fixed supply pin."""
    circuit = game.circuit
    feed = circuit.missing_feed
    if (not target or target != circuit.fault_hole or not feed or game.marked_case
            or circuit.short or circuit.bare_leds or circuit.rail_label(target) != "OPEN"):
        return
    for pin, required in circuit.required_rails.items():
        if required == feed and circuit.nodes[pin] == circuit.net(target) and not circuit.wrong_feed(pin, feed):
            return RailPractice(pin, feed, target)


class RailPractice:
    """Move one end of a jumper between two rail holes and a separate strip."""

    def __init__(self, pin, feed, target):
        self.pin = pin
        self.positive = feed == "+"
        self.printed_plus = target[3] in (TOP_PLUS, LOWER_PLUS)
        self.voltage = "5 V" if self.positive else "0 V"
        self.summary = f"{rail_name(target)} has no supply."
        self.lines = (
            f"{pin} reaches this long row of holes. The sign is printed on it. OPEN means no supply.",
            "Move the gold wire to each numbered hole. When does the bottom reading change?",
            f"Back at {pin}, look past the printed sign. Which strip already reads {self.voltage}?",
        )
        row = target[3]
        self.ends = (hole(0, 1, row), hole(0, 7, 2), hole(0, 13, row))
        self.load = hole(0, 14, row)
        self.choice = self.changed = None
        self.found = set()

    @property
    def reading(self):
        if self.choice is not None and strip(self.ends[self.choice]) == strip(self.load):
            return self.voltage
        return "OPEN"

    def reply(self):
        if self.reading == "OPEN":
            return Reaction(f"The five middle holes share {self.voltage}. See the gap before the long row?", "?")
        if self.printed_plus != self.positive:
            if len(self.found) == 2:
                return Reaction(f"Both ends work! The sign stayed put. All these holes now read {self.voltage}.")
            return Reaction(f"The sign stayed put, but this row reads {self.voltage}. Match signs to avoid mix-ups.", "!")
        if len(self.found) == 2:
            return Reaction(f"Both ends work! A metal strip joins the whole row. Each hole reads {self.voltage}.")
        if not self.positive:
            return Reaction("0 V is a connection to ground. OPEN means there is no connection here.")
        return Reaction("The whole row now reads 5 V. Can another hole do that too?")

    def event(self, c, page, event):
        if page != 1 or (index := choose(event, CONTROLS, CONTACTS)) is None:
            return False
        self.choice = index
        self.changed = c.animation_time
        if self.reading != "OPEN":
            self.found.add(index)
        c.press(CONTROLS[index].center)
        return True

    def draw(self, c, page, age):
        if page != 1:
            self.changed = None
            return False
        c.box((109, 75, 1062, 489), DEEP, MINT)
        c.box((117, 83, 1046, 473), SEA, EDGE)
        c.text("Which holes are linked?", 147, 114, 20, SUN, True)
        c.text("Practice only  /  Your board stays put", 739, 114, 20, WHITE)
        c.box((141, 155, 999, 3), EDGE)
        c.box((153, 169, 974, 287), "#e9e6d9", INK)
        ink = "#932e38" if self.positive else "#195985"
        live = "#e45d43" if self.positive else "#2688b8"
        linked = self.reading != "OPEN"
        for y, label in ((207, self.voltage), (400, self.reading)):
            connected = label != "OPEN"
            self._metal(c, [(x, y) for x in range(290, 1000, 50)], live if connected else None)
            plus = self.positive if y == 207 else self.printed_plus
            center(c, "+" if plus else "−", (264, y), 36, "#932e38" if plus else "#195985")
            c.box((164, y - 23, 81, 49), INK, DEEP)
            center(c, "DC" if y == 207 else self.pin, (205, y), 21, WHITE, True)
            c.box((1003, y - 25, 109, 50), ink if connected else "#874209", DEEP)
            center(c, label, (1057, y), 22, WHITE, True)
        self._metal(c, [(640, y) for y in range(259, 348, 22)], live if self.choice == 1 else None)
        center(c, "One short strip", (838, 288), 22, INK)
        center(c, "5 holes", (838, 320), 25, INK)
        self._jumper(c, linked)
        for i, ((x, y), rect, name) in enumerate(zip(POINTS, CONTROLS, ("Left", "Middle", "Right"), strict=True)):
            active = i == self.choice
            pg.draw.circle(c.screen, DEEP, (x, y), 18, 4)
            pg.draw.circle(c.screen, GOLD if active else WHITE, (x, y), 14, 4)
            center(c, i + 1, (x + 36, y) if i == 1 else (x, y + 34), 23, INK, True)
            draw_choice(c, rect, i + 1, name, GOLD if active else MINT, contact=CONTACTS[i])
        return True

    @staticmethod
    def _metal(c, holes, color):
        pg.draw.line(c.screen, "#b9ae96", holes[0], holes[-1], 18)
        if color:
            pg.draw.line(c.screen, color, holes[0], holes[-1], 10)
        for x, y in holes:
            c.box((x - 8, y - 8, 16, 16), INK, "#6d716d")

    def _jumper(self, c, linked):
        tip = POINTS[self.choice] if self.choice is not None else (490, 325)
        bend = 276 if self.choice == 0 else 303 if self.choice == 1 else 373
        path = (ORIGIN, tip) if self.choice is None else (ORIGIN, (490, bend), (tip[0], bend), tip)
        for width, color in ((15, DEEP), (9, GOLD)):
            pg.draw.lines(c.screen, color, False, path, width)
            for x, y in path[1:-1]:
                c.box((x - width // 2, y - width // 2, width, width), color)
        for pos in (ORIGIN, tip):
            pg.draw.circle(c.screen, DEEP, pos, 10)
            pg.draw.circle(c.screen, GOLD, pos, 6)
        if c.reduced_motion or self.changed is None:
            return
        # The reading changes on contact. This brief highlight traces the metal, not current.
        age = c.animation_time - self.changed
        if age < .18:
            pg.draw.circle(c.screen, INK, tip, 20 + round(age * 32), 3)
        elif age < .58:
            fraction = (age - .18) / .4
            for x, y in (((290, 400), (990, 400)) if linked else ((640, 259), (640, 347))):
                point = tuple(round(a + (b - a) * fraction) for a, b in zip(tip, (x, y), strict=True))
                pg.draw.circle(c.screen, DEEP, point, 8)
                pg.draw.circle(c.screen, SUN, point, 5)
