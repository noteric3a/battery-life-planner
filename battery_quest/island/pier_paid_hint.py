"""Read the real pier wiring without choosing a route for the player."""

from dataclasses import dataclass

import pygame as pg

from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_branches import miniature, series_links
from battery_quest.island.island_polarity import polarity_key
from battery_quest.island.series_repair_hint import compare_resistors


def pier_hint(game, number):
    """Give each paid tip a concept and a live check, with a fixed page count."""
    circuit = game.circuit
    safe_passage = game.number == 2
    check = "Check circuit marks the issue. Explain gives free help at that spot."
    if circuit.short:
        return PierHint(("The power rails are joined directly. A new wire won’t fix that.", check))
    if circuit.bare_leds:
        if safe_passage:
            return PierHint(("The lamp has a path that skips both resistors. Trace it before adding a wire.", check))
        return PierHint(("The lamp has a path that skips the resistor. Trace that path before adding a wire.", check))
    if circuit.reversed_led:
        return PierHint(("The lamp is wired backwards. The + leg is where current enters.", check))
    if safe_passage and game.moving_wire:
        return PierHint((
            "You’re holding one end of a wire. Finish the move to see how the path changes.",
            "On the board, Esc cancels the move and puts that end back.",
        ))
    if safe_passage and game.first_path:
        return resistor_hint(circuit, game.first_path, number)
    if len(circuit.parts) != len(circuit.lesson.modules):
        if safe_passage:
            return PierHint((
                "Place the lamp and both striped resistors first.",
                "The 100 Ω and 220 Ω resistors add up to 320 Ω when they share one loop.",
            ))
        return PierHint((
            "Place the lamp and the striped 330 Ω resistor first.",
            "Leave the pins clear so you can connect the two parts to the power rails.",
        ))
    if not (links := series_links(circuit, circuit.lesson.networks)):
        if safe_passage and circuit.lit:
            return PierHint((
                "The lamp lights. Do both resistors share one path through it?",
                "Trace each resistor. Does one path go around the other resistor or around the lamp?",
            ))
        return PierHint(("A connection already rules out a working loop. Trace the wires you’ve placed.", check))

    joined = sum(links.joined)
    total = len(links.joined)
    gaps = total - joined
    if not gaps:
        if safe_passage:
            lines = (
                "Your loop is closed. Both resistors add up to 320 Ω in the lamp’s path.",
                "All four links are connected. Choose Check circuit when you’re ready.",
            )
        else:
            lines = (
                "Your loop is closed. The lamp and resistor are both in the same path.",
                "All three links are connected. Choose Check circuit when you’re ready.",
            )
    else:
        count = f"{gaps} {'gap' if gaps == 1 else 'gaps'} left."
        clue = ("Follow a connected strip until the path stops." if number == 1
                else "Which part end still needs a path to another part or a rail?")
        if joined == 0:
            choice = "a part" if safe_passage else "either part"
            clue = f"Pick {choice} to start the path. Leave the two power rails separate."
        elif safe_passage and gaps == 1:
            clue = "The lamp stays dark while one end is open. Follow the path to the break."
        lines = circuit.lesson.hints[number - 1], f"{count} {clue}"
    return PierHint(lines, joined, tuple(circuit.lesson.modules) if number == 2 else (), total)


def resistor_hint(circuit, path, number):
    """The lamp can light before the circuit reaches the target resistance."""
    resistor = next(part for part in path.components if part.ohms)
    other = next(part for part in circuit.lesson.modules if part.ohms and part != resistor)
    goal = resistor.ohms + other.ohms
    concept = f"The lamp lights through {resistor.ohms:g} Ω. The goal is {goal:g} Ω in one loop."
    label = "Outside loop"
    if other not in circuit.parts:
        clue = f"Find the {other.ohms:g} Ω resistor in Parts. Match its colored stripes."
        label = "In Parts"
    elif circuit.nodes[other.pins[0]] == circuit.nodes[other.pins[1]]:
        clue = f"Both ends of the {other.ohms:g} Ω resistor meet. Trace the path that goes around it."
    elif number == 2:
        clue = f"Trace the {other.ohms:g} Ω resistor. Where could it share the lamp’s path?"
    else:
        clue = f"Look for the {other.ohms:g} Ω resistor. Both resistors need to share the lamp’s loop."
    return PierHint((concept, clue), comparison=(resistor, other, label))


@dataclass(frozen=True)
class PierHint:
    lines: tuple
    joined: int | None = None
    parts: tuple = ()
    total: int = 3
    comparison: tuple = ()

    @staticmethod
    def event(c, page, event):
        return False

    def draw(self, c, page, age):
        """Count links on a separate card without drawing a route or naming a pair."""
        if page != 1:
            return False
        if self.comparison:
            c.box((102, 84, 1076, 484), DEEP, MINT)
            c.box((111, 93, 1058, 466), SEA, EDGE)
            compare_resistors(c, *self.comparison)
            return True
        if self.joined is None:
            return False
        height = 398 if self.parts else 264
        panel = pg.Rect(172, 122, 936, height)
        c.box(panel, DEEP, MINT)
        c.box(panel.inflate(-16, -16), SEA, EDGE)
        center(c, f"{self.joined} of {self.total} links connected", (640, 170), 34, SUN, True)
        stride, width = (260, 216) if self.total == 3 else (204, 178)
        for i in range(self.total):
            x = 640 + (2 * i + 1 - self.total) * stride // 2
            connected = i < self.joined
            ink = MINT if connected else GOLD
            c.box((x - width // 2, 212, width, 137), DEEP, EDGE)
            y = 254
            for dx in (-39, 39):
                pg.draw.circle(c.screen, ink, (x + dx, y), 9, 0 if connected else 3)
            if connected:
                c.box((x - 39, y - 3, 78, 6), ink)
            else:
                for dx in (-27, -16, 11, 22):
                    c.box((x + dx, y - 2, 5, 4), FOAM)
            center(c, "Connected" if connected else "Gap", (x, 311), 27, ink)
        if self.parts and self.total == 3:
            lamp, resistor = self.parts
            polarity_key(c, lamp, (380, 415), self.joined == 3, practice=True)
            center(c, "Follow the signs", (380, 482), 27, WHITE)
            image = pg.transform.scale_by(miniature(resistor, True, False), 2)
            c.screen.blit(image, image.get_rect(center=(900, 415)))
            center(c, "330 Ω · Either way", (900, 482), 27, WHITE)
        elif self.parts:
            resistors = tuple(part for part in self.parts if part.ohms)
            for part, x in zip(resistors, (370, 640), strict=True):
                image = pg.transform.scale_by(miniature(part, True, False), 2)
                c.screen.blit(image, image.get_rect(center=(x, 420)))
                center(c, f"{part.ohms:g} Ω", (x, 482), 27, WHITE)
            center(c, "+", (505, 420), 34, SUN, True)
            center(c, "=", (778, 420), 34, SUN, True)
            center(c, f"{sum(part.ohms for part in resistors):g} Ω", (910, 420), 34, MINT, True)
            center(c, "Goal", (910, 482), 27, WHITE)
        return True
