"""Explain the mounted Half Tide meter using its real divider and tap."""

from dataclasses import dataclass

import pygame as pg

from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_gauges import instrument
from battery_quest.island.island_meter import meter, sample
from battery_quest.island.island_pulse import YELLOW, pulse, resistor_body
from battery_quest.island.tide_hint import READINGS, divider_midpoint, resistor_sprite


CHECK = "Check circuit marks the issue. Explain gives free help at that spot."
LEVELS = (223, 337, 451)
CONTACT_X = 494


def tide_hint(game, number):
    """Follow the committed mounted circuit even while hand probes are in use."""
    circuit = game.circuit
    nodes = circuit.nodes
    if circuit.short:
        display = "SHORT" if "M" in nodes else "IN PARTS"
        warning = "A wire joins the power rails. Fix the short before taking a reading."
        if "M" in nodes and game.tips is None:
            warning = "The board meter reads SHORT. A wire joins the power rails."
        return TidePaidHint((warning, CHECK), display, show_diagram=False)

    reading = meter(circuit)
    value = sample(reading, 0) if reading is not None else None
    display = "IN PARTS" if "M" not in nodes else "OPEN" if value is None else f"{value:.2f} V"
    if game.moving_wire:
        lines = ("You’re holding a wire end. Finish the move to see the new meter reading.",
                 "On the board, Esc cancels the move and puts that end back.")
        return TidePaidHint(lines, display, value, show_diagram=False)

    midpoint = divider_midpoint(circuit)
    chain_ready = midpoint is not None
    points = nodes["+"], midpoint, nodes["-"]
    sense = nodes.get("M")
    tap = points.index(sense) if chain_ready and sense in points else None
    if "M" not in nodes:
        lines = ("Place the board meter from Parts to read the divider.",
                 "The target is 2.50 V. Look for a point halfway between 5 V and 0 V.")
    else:
        lines = mounted_hint(circuit, value, display, tap, chain_ready, number)
        if game.tips is not None:
            lines = f"M to ground reads {display}. The meter face shows your hand probes.", lines[1]
    return TidePaidHint(lines, display, value, tap, chain_ready)


def mounted_hint(circuit, value, display, tap, chain_ready, number):
    reading = f"The board meter reads {display}."
    if tap == 1 and not circuit.error:
        return (f"{reading} That’s halfway between the rails.",
                "The two equal resistors share the 5 V drop. Choose Check circuit when you’re ready.")
    if tap in (0, 2):
        rail = "+ rail" if tap == 0 else "− rail"
        clue = ("Compare that reading with the target. Where do the two resistors meet?" if number == 1
                else "Move the meter lead away from the rail. Look for the point where the resistors meet.")
        return f"{reading} Its lead reaches the {rail}.", clue
    if chain_ready and value is None:
        return (f"{reading} The divider is in place.",
                "Follow the two resistors to their shared point. Which strip reads halfway between the rails?")
    if not chain_ready:
        resistors = [part for part in circuit.parts if part.ohms]
        if len(resistors) < 2:
            return (reading, "Place both striped resistors so you can make a single path between the rails.")
        if any(circuit.nodes[a] == circuit.nodes[b] for a, b in (part.pins for part in resistors)):
            return (reading, "Both ends of a resistor meet. Trace the wire or strip going around it.")
        return (f"{reading} Trace the path from one rail to the other.",
                "The resistors need to sit end to end. Their shared point gives half the supply.")
    return (reading, "Trace the meter lead. Is it on the same strip as the point where the resistors meet?")


@dataclass(frozen=True)
class TidePaidHint:
    lines: tuple
    display: str
    value: float | None = None
    tap: int | None = None
    chain_ready: bool = False
    show_diagram: bool = True

    @staticmethod
    def event(c, page, event):
        return False

    def draw(self, c, page, age):
        """Compare the actual meter with an unlabelled-by-pin divider."""
        if page != 1 or not self.show_diagram:
            return False
        c.box((124, 100, 1032, 440), DEEP, MINT)
        c.box((132, 108, 1016, 424), SEA, EDGE)
        c.box((156, 128, 506, 380), DEEP, EDGE)
        title = "Your divider" if self.chain_ready else "Divider example"
        center(c, title, (409, 164), 30, SUN, True)
        self.draw_divider(c, age)

        meter_face = pg.Rect(748, 245, 333, 145)
        if self.chain_ready and self.display != "IN PARTS":
            bottom = LEVELS[-1]
            reference = ((CONTACT_X, bottom), (CONTACT_X, bottom + 15), (728, bottom + 15),
                         (728, meter_face.centery + 18), (meter_face.left + 19, meter_face.centery + 18))
            pg.draw.lines(c.screen, "#a1b1c5", False, reference, 5)
        if self.tap is not None:
            y = LEVELS[self.tap]
            lead = ((CONTACT_X, y), (701, y), (701, meter_face.centery - 18),
                    (meter_face.left + 19, meter_face.centery - 18))
            pg.draw.lines(c.screen, "#ff7064", False, lead, 5)
            pg.draw.circle(c.screen, GOLD, (CONTACT_X, y), 10, 3)
        center(c, "Your board", (914, 204), 30, SUN, True)
        instrument(c, meter_face, "M to ground", self.value, self.display, leads_left=True)
        center(c, "Target 2.50 V", (914, 449), 28, MINT)
        return True

    def draw_divider(self, c, age):
        """Animate only a proven resistor path. The red sensing lead carries no current."""
        top, middle, bottom = LEVELS
        path = [(CONTACT_X, top)]
        pg.draw.line(c.screen, WHITE if self.chain_ready else FOAM, (CONTACT_X, top), (CONTACT_X, bottom), 4)
        for y in ((top + middle) // 2, (middle + bottom) // 2):
            image = resistor_sprite()
            c.screen.blit(image, image.get_rect(center=(CONTACT_X, y)))
            center(c, "1 kΩ", (557, y), 23, WHITE)
            path.extend(resistor_body(CONTACT_X, y, 37, vertical=True))
        path.append((CONTACT_X, bottom))
        if self.chain_ready and not c.reduced_motion:
            pulse(c.screen, path, (age % 2.8) / 2.6, YELLOW, radius=6, resistors=((1, 2), (3, 4)))
        for i, (y, volts, name) in enumerate(zip(LEVELS, READINGS, ("+ rail", "Midpoint", "− rail"), strict=True)):
            ink = GOLD if self.tap == i else MINT if i == 1 else FOAM
            center(c, name, (281, y - 14), 25, WHITE)
            center(c, f"{volts:.2f} V", (281, y + 16), 26, ink, True)
            pg.draw.circle(c.screen, ink, (CONTACT_X, y), 9)
