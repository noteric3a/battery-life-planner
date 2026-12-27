"""Read-only comparisons for a lamp identified by Check circuit."""

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island.fixture_names import fixture_name
from battery_quest.island.fixtures import capture_frame
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_levels import resistor
from battery_quest.island.island_parts import pixel_part
from battery_quest.island.island_polarity import PIN_BLUE, PIN_RED, PRACTICE_SPACING, polarity_key
from battery_quest.island.island_pulse import YELLOW, pulse, resistor_body
from battery_quest.island.practice_choice import choose, draw_choice


CHOICES = tuple(pg.Rect(346 + 303 * i, 475, 282, 53) for i in range(2))
EXAMPLES = tuple(pg.Rect(76, 151 + 155 * i, 1128, 142) for i in range(2))
SERIES_PATHS = tuple(pg.Rect(76, 147 + 132 * i, 1128, 123) for i in range(3))
SERIES_BUTTONS = tuple(pg.Rect(90, row.y + 14, 292, 56) for row in SERIES_PATHS)
CORAL = "#ff9183"


def supply(c, x, y, positive):
    """Use round ends and voltage labels to separate the supply from fixed LED markings."""
    pg.draw.circle(c.screen, WHITE, (x, y), 28)
    pg.draw.circle(c.screen, PIN_RED if positive else PIN_BLUE, (x, y), 25)
    c.box((x - 14, y - 3, 28, 6), WHITE)
    if positive:
        c.box((x - 3, y - 14, 6, 28), WHITE)
    center(c, "5 V" if positive else "0 V", (x, y + 43), 24, WHITE)


def trace(c, left, right, rx, y, elapsed, period):
    """The same marker passes through the resistor and both LED legs on a straight path."""
    if elapsed is None:
        for a, b in ((left + 35, left + 67), (right - 64, right - 34)):
            pulse(c.screen, ((a, y), (b, y)), 0, steady=True)
        return None
    path = ((left + 35, y), *resistor_body(rx, y, 55), (right - 35, y))
    phase = elapsed % period / period
    pulse(c.screen, path, phase, resistors=((1, 2),))
    return path[0][0] + (path[-1][0] - path[0][0]) * phase


def lamp_at(game, target):
    """Match the solver's diagnosis, including faults that only occur on another input row."""
    circuit = game.circuit
    if circuit.short or game.marked_case:
        return
    if circuit.bare_leds:
        pin = min(circuit.bare_leds)
        # Light the pier can mark a removable jumper on either leg, even at a spare hole.
        repair = game.pier_fix
        if target == game.pins[pin] or (game.number == 1 and repair and target == repair.end
                                       and game.marked_wire == repair.wire):
            lamp = next(m for m in circuit.parts if m.led and m.pins[0] == pin)
            example = ""
            if game.live and pin not in game.live.unprotected:
                row = next(r for r in circuit.rows if pin in r.unprotected)
                inputs = zip(circuit.lesson.inputs.split(), row.inputs, strict=True)
                example = ", ".join(f"{name}={bit}" for name, bit in inputs)
            return LampTrace(lamp, protection=True, example=example)
    elif (lamp := circuit.reversed_led) and target == game.pins[lamp.pins[0]]:
        return LampTrace(lamp, protection=False)


class LampTrace:
    """Compare practice paths without controlling the real lamp."""

    def __init__(self, lamp, *, protection, example=""):
        self.lamp = lamp
        self.protection = protection
        self.selection = 0
        self.since = None
        name = fixture_name(lamp) if lamp.fixture else lamp.label
        a, k = lamp.pins
        if protection:
            warning = (f"With {example}, {name} can get power without a resistor."
                       if example else f"{name} can get power without a resistor in its path.")
            self.lines = (
                f"{warning} Too much current can damage it.",
                "Try all three paths. In which one could current go around the resistor?",
                f"Follow {a} and {k} on your board. Does every path through the light also go through a resistor?",
            )
        else:
            self.lines = (
                f"{name} is wired backwards. Look for its two legs, {a} and {k}.",
                "The circles show the power supply. Which row matches the + and − on the lamp?",
                f"Follow the strip at {a} and its wires. Which side of the circuit do they lead to?",
            )

    def reply(self):
        a, k = self.lamp.pins
        if self.protection:
            if self.selection == 0:
                return Reaction("The switch is open for safety. The red wire goes around the resistor.", "!")
            return Reaction(("The resistor comes first. Follow the only path through both parts."
                             if self.selection == 1 else
                             "The lamp comes first. The same current still passes through both parts."))
        if self.selection:
            return Reaction(f"There it is! Current enters {a} and leaves {k}. Follow the gold trail.")
        return Reaction(f"In this row, the + supply meets {k}. Which lamp leg has a + sign?", "?")

    def event(self, c, page, event):
        buttons, paths = (SERIES_BUTTONS, SERIES_PATHS) if self.protection else (CHOICES, EXAMPLES)
        if page != 1 or (index := choose(event, buttons, paths)) is None:
            return False
        self.selection = index
        self.since = c.animation_time
        c.press(buttons[index].center)
        return True

    def draw(self, c, page, age):
        if page != 1:
            return False
        if self.since is None:
            self.since = c.animation_time
        elapsed = None if c.reduced_motion else c.animation_time - self.since
        panel = pg.Rect(42, 64, 1196, 496)
        c.box(panel, DEEP)
        pg.draw.rect(c.screen, MINT, panel, 2)
        inner = panel.inflate(-16, -16)
        c.box(inner, SEA)
        pg.draw.rect(c.screen, EDGE, inner, 2)
        if self.protection:
            c.text("Resistor check", 90, 98, 24, SUN, True)
            c.text("Practice only   •   Tap a path or press 1, 2 or 3", 578, 96, 24, WHITE)
            for i, row in enumerate(SERIES_PATHS):
                self.series_row(c, i, row, elapsed if self.selection == i else None)
            return True
        c.text("One-way light", 90, 98, 24, SUN, True)
        c.text("Practice only   •   Tap a path or press 1 or 2", 578, 96, 24, WHITE)
        labels = ("Backwards", "Forwards")
        for i, rect in enumerate(EXAMPLES):
            active = self.selection == i
            edge = GOLD if active else WHITE if rect.collidepoint(c.pointer) else EDGE
            c.box(rect, DEEP)
            pg.draw.rect(c.screen, edge, rect, 3 if active else 2)
            center(c, str(i + 1), (123, rect.centery), 25, GOLD if active else FOAM, True)
            self.polarity_path(c, rect.centery, bool(i), elapsed if active else None)
            draw_choice(c, CHOICES[i], i + 1, labels[i], GOLD if active else TILE, contact=rect)
        return True

    def series_row(self, c, index, row, elapsed):
        """Draw the bypass open and compare the two complete series loops."""
        active = self.selection == index
        c.box(row, DEEP)
        edge = GOLD if active else WHITE if row.collidepoint(c.pointer) else EDGE
        pg.draw.rect(c.screen, edge, row, 3 if active else 2)
        label = ("Bypass", "Resistor first", "Lamp first")[index]
        draw_choice(c, SERIES_BUTTONS[index], index + 1, label, GOLD if active else TILE, contact=row)
        protected = index != 0
        note = "Switch open for safety" if not protected else "Lights up   •   One path"
        center(c, note, (SERIES_BUTTONS[index].centerx, row.y + 94), 22, MINT if protected else CORAL)

        left, right, y = 438, 1148, row.centery - 3
        rx, lx = (968, 690) if index == 2 else (649, 926)
        if protected:
            pg.draw.line(c.screen, YELLOW, (left, y), (right, y), 5)
        else:
            self.shortcut(c, left, right, rx, y)
        sprite = pixel_part(resistor, (), 3)
        c.screen.blit(sprite, sprite.get_rect(center=(rx, y)))
        center(c, "Resistor", (rx, y + 43), 25, WHITE)
        head = trace(c, left, right, rx, y, elapsed, 2.2) if protected else None
        frame = capture_frame(elapsed) if protected else 0
        polarity_key(c, self.lamp, (lx, y), protected, frame=frame, practice=True, head=head)
        for x, positive in ((left, True), (right, False)):
            supply(c, x, y, positive)

    @staticmethod
    def shortcut(c, left, right, rx, y):
        """Show the jumper and electrical gap without sending current past the switch."""
        start, end = left + 44, left + 88
        pg.draw.line(c.screen, FOAM, (left, y), (start, y), 5)
        pg.draw.line(c.screen, FOAM, (end, y), (right, y), 5)
        pg.draw.line(c.screen, WHITE, (start, y), (end - 5, y - 21), 5)
        for x in (start, end):
            pg.draw.circle(c.screen, WHITE, (x, y), 7)
            pg.draw.circle(c.screen, DEEP, (x, y), 3)
        center(c, "Open", ((start + end) // 2, y + 43), 22, WHITE)
        bypass = ((rx - 85, y), (rx - 85, y - 39), (rx + 85, y - 39), (rx + 85, y))
        pg.draw.lines(c.screen, CORAL, False, bypass, 6)
        for xy in (bypass[0], bypass[-1]):
            pg.draw.circle(c.screen, CORAL, xy, 7)

    def polarity_path(self, c, y, lit, elapsed):
        """Only the forward, current-limited example gets a flow animation."""
        left, right = 206, 922
        rx, lx = 365, 645
        ink = YELLOW if lit else FOAM
        pg.draw.line(c.screen, ink, (left, y), (right, y), 5)
        sprite = pixel_part(resistor, (), 3)
        c.screen.blit(sprite, sprite.get_rect(center=(rx, y)))
        center(c, "Resistor", (rx, y + 43), 25, WHITE)
        head = trace(c, left, right, rx, y, elapsed, 2) if lit else None
        frame = capture_frame(elapsed) if lit else 0
        polarity_key(c, self.lamp, (lx, y), lit, frame=frame, practice=True, head=head)
        if not lit:
            # The marker points at the fault. It never travels along an unsafe path.
            x, top = lx + PRACTICE_SPACING, y - 47
            bounce = 0 if elapsed is None else round(3 * abs(1 - elapsed % 1.5 / .75))
            pg.draw.polygon(c.screen, CORAL, [(x, top + 21), (x - 10, top + 8), (x + 10, top + 8)])
            pg.draw.circle(c.screen, INK, (x, top - bounce), 16)
            pg.draw.circle(c.screen, CORAL, (x, top - bounce), 14)
            center(c, "!", (x, top - bounce), 18, INK, True)
        for x, positive in ((left, lit), (right, not lit)):
            supply(c, x, y, positive)
        if lit:
            note = "Lights up", f"In at {self.lamp.pins[0]}"
        else:
            note = "Stays dark", f"+ meets {self.lamp.pins[1]}"
        center(c, note[0], (1071, y - 19), 27, MINT if lit else CORAL)
        center(c, note[1], (1071, y + 19), 27, WHITE)
