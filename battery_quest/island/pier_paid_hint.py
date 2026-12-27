"""Read the real pier wiring without choosing a route for the player."""

from dataclasses import dataclass

import pygame as pg

from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_branches import miniature, series_links
from battery_quest.island.island_polarity import polarity_key


def pier_hint(circuit, number):
    """Give each paid tip a concept and a live check, with a fixed page count."""
    check = "Check circuit marks the issue. Explain gives free help at that spot."
    if circuit.short:
        return PierHint(("The power rails are joined directly. A new wire won’t fix that.", check))
    if circuit.bare_leds:
        return PierHint(("The lamp has a path that skips the resistor. Trace that path before adding a wire.", check))
    if circuit.reversed_led:
        return PierHint(("The lamp is wired backwards. The + leg is where current enters.", check))
    if len(circuit.parts) != len(circuit.lesson.modules):
        return PierHint((
            "Place the lamp and the striped 330 Ω resistor first.",
            "Leave the pins clear so you can connect the two parts to the power rails.",
        ))
    if not (links := series_links(circuit, circuit.lesson.networks)):
        return PierHint(("A connection already rules out a working loop. Trace the wires you’ve placed.", check))

    joined = sum(links.joined)
    gaps = len(links.joined) - joined
    if not gaps:
        lines = (
            "Your loop is closed. The lamp and resistor are both in the same path.",
            "All three links are connected. Choose Check circuit when you’re ready.",
        )
    else:
        count = f"{gaps} {'gap' if gaps == 1 else 'gaps'} left."
        clue = ("Follow a connected strip until the path stops." if number == 1
                else "Which part end still needs a path to another part or a rail?")
        if joined == 0:
            clue = "Pick either part to start the path. Leave the two power rails separate."
        lines = circuit.lesson.hints[number - 1], f"{count} {clue}"
    return PierHint(lines, joined, tuple(circuit.lesson.modules) if number == 2 else ())


@dataclass(frozen=True)
class PierHint:
    lines: tuple
    joined: int | None = None
    parts: tuple = ()

    @staticmethod
    def event(c, page, event):
        return False

    def draw(self, c, page, age):
        """Count links on a separate card without drawing a route or naming a pair."""
        if page != 1 or self.joined is None:
            return False
        height = 398 if self.parts else 264
        panel = pg.Rect(172, 122, 936, height)
        c.box(panel, DEEP, MINT)
        c.box(panel.inflate(-16, -16), SEA, EDGE)
        center(c, f"{self.joined} of 3 links connected", (640, 170), 34, SUN, True)
        for i, x in enumerate((380, 640, 900)):
            connected = i < self.joined
            ink = MINT if connected else GOLD
            c.box((x - 108, 212, 216, 137), DEEP, EDGE)
            y = 254
            for dx in (-39, 39):
                pg.draw.circle(c.screen, ink, (x + dx, y), 9, 0 if connected else 3)
            if connected:
                c.box((x - 39, y - 3, 78, 6), ink)
            else:
                for dx in (-27, -16, 11, 22):
                    c.box((x + dx, y - 2, 5, 4), FOAM)
            center(c, "Connected" if connected else "Gap", (x, 311), 27, ink)
        if self.parts:
            lamp, resistor = self.parts
            polarity_key(c, lamp, (380, 415), self.joined == 3, practice=True)
            center(c, "Follow the signs", (380, 482), 27, WHITE)
            image = pg.transform.scale_by(miniature(resistor, True, False), 2)
            c.screen.blit(image, image.get_rect(center=(900, 415)))
            center(c, "330 Ω · Either way", (900, 482), 27, WHITE)
        return True
