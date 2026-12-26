"""Read-only comparisons for a lamp identified by Check circuit."""

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island.fixture_names import fixture_name
from battery_quest.island.fixtures import capture_frame
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_levels import resistor
from battery_quest.island.island_parts import pixel_part
from battery_quest.island.island_polarity import polarity_key
from battery_quest.island.island_pulse import YELLOW, pulse, resistor_body
from battery_quest.island.practice_choice import choose


CHOICES = tuple(pg.Rect(346 + 303 * i, 475, 282, 53) for i in range(2))
EXAMPLES = tuple(pg.Rect(136, 151 + 155 * i, 1008, 142) for i in range(2))
CORAL = "#ff9183"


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
    """Study one change between two practice paths. Neither controls the real lamp."""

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
                f"{warning} That can damage the light.",
                "Trace both drawings. Which wire lets current go around the resistor?",
                f"Start at {a} or {k}. Can you trace a path through the light that skips every resistor?",
            )
        else:
            self.lines = (
                f"{name} is wired backwards. Look for its two legs, {a} and {k}.",
                f"Compare the + and − ends. Which way lets current enter {a} and leave {k}?",
                f"Follow the strip at {a} and its wires. Which side of the circuit do they lead to?",
            )

    def reply(self):
        a, k = self.lamp.pins
        if self.protection:
            if self.selection:
                return Reaction("One path! The same current goes through the resistor and the light.")
            return Reaction("I left the switch open. See how the red wire goes around the resistor?", "!")
        if self.selection:
            return Reaction(f"There it is! Current enters {a} and leaves {k}. Follow the gold trail.")
        return Reaction(f"The + supply leads to {k}. Which leg of the light has a + beside it?", "?")

    def event(self, c, page, event):
        if page != 1 or (index := choose(event, CHOICES, EXAMPLES)) is None:
            return False
        self.selection = index
        self.since = c.animation_time
        c.press(CHOICES[index].center)
        return True

    def draw(self, c, page, age):
        if page != 1:
            return False
        if self.since is None:
            self.since = c.animation_time
        elapsed = None if c.reduced_motion else c.animation_time - self.since
        c.box((97, 72, 1086, 488), DEEP, MINT)
        c.box((105, 80, 1070, 472), SEA, EDGE)
        title = "Resistor check" if self.protection else "One-way light"
        c.text(title, 147, 109, 22, SUN, True)
        c.text("Practice only   •   Tap a path or press 1 or 2", 620, 104, 21, WHITE)
        labels = ("Shortcut", "One path") if self.protection else ("Backwards", "Forwards")
        for i, rect in enumerate(EXAMPLES):
            active = self.selection == i
            edge = GOLD if active else WHITE if rect.collidepoint(c.pointer) else EDGE
            c.box(rect, DEEP)
            pg.draw.rect(c.screen, edge, rect, 3 if active else 2)
            center(c, str(i + 1), (179, rect.centery), 23, GOLD if active else FOAM, True)
            self.path(c, rect.centery, bool(i), elapsed if active else None)
            c.game_button(CHOICES[i], f"[{i + 1}] {labels[i]}", None,
                          GOLD if active else TILE, INK if active else WHITE, primary=True)
        return True

    def path(self, c, y, lit, elapsed):
        """Only the forward, current-limited example gets a flow animation."""
        bypass = self.protection and not lit
        left, right = 252, 863
        rx, lx = 440, 670
        ink = YELLOW if lit else FOAM
        pg.draw.line(c.screen, ink, (left, y), (right, y), 5)
        if bypass:
            # Open the supply before showing a wire around the resistor.
            c.box((286, y - 5, 39, 10), DEEP)
            pg.draw.line(c.screen, WHITE, (286, y), (323, y - 24), 5)
            for x in (286, 325):
                pg.draw.circle(c.screen, WHITE, (x, y), 6)
            path = ((351, y), (351, y - 40), (529, y - 40), (529, y))
            pg.draw.lines(c.screen, CORAL, False, path, 6)
            for xy in (path[0], path[-1]):
                pg.draw.circle(c.screen, CORAL, xy, 8)
        sprite = pixel_part(resistor, (), 3)
        c.screen.blit(sprite, sprite.get_rect(center=(rx, y)))
        center(c, "Resistor", (rx, y + 43), 20, WHITE)
        if lit:
            if elapsed is None:
                for a, b in ((288, 334), (793, 825)):
                    pulse(c.screen, ((a, y), (b, y)), 0, steady=True)
            else:
                path = ((left + 32, y), *resistor_body(rx, y, 55), (right - 32, y))
                pulse(c.screen, path, elapsed % 2 / 2, resistors=((1, 2),))
        polarity_key(c, self.lamp, (lx, y), lit, large=True, frame=capture_frame(elapsed) if lit else 0)
        if not lit:
            # The marker points at the fault. It never travels along an unsafe path.
            x, top = (rx, y - 40) if bypass else (lx + 88, y - 42)
            bounce = 0 if elapsed is None else round(6 * abs(1 - elapsed % 1.5 / .75))
            pg.draw.polygon(c.screen, CORAL, [(x, top + 21), (x - 10, top + 8), (x + 10, top + 8)])
            pg.draw.circle(c.screen, INK, (x, top - bounce), 17)
            pg.draw.circle(c.screen, CORAL, (x, top - bounce), 14)
            center(c, "!", (x, top - bounce), 18, INK, True)
        for x, positive in ((left, lit or bypass), (right, not lit and not bypass)):
            pg.draw.circle(c.screen, CORAL if positive else FOAM, (x, y), 25)
            center(c, "+" if positive else "−", (x, y - 2), 31, INK)
            center(c, "5 V" if positive else "0 V", (x, y + 43), 19, WHITE)
        if lit:
            note = "Lights up", "Current limited" if self.protection else f"In at {self.lamp.pins[0]}"
        elif bypass:
            note = "Power off", "Unsafe shortcut"
        else:
            note = "Stays dark", f"+ meets {self.lamp.pins[1]}"
        center(c, note[0], (1011, y - 17), 24, MINT if lit else CORAL)
        center(c, note[1], (1011, y + 17), 20, WHITE)
