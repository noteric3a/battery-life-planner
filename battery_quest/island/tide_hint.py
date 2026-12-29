"""A separate voltmeter for comparing points on the Half tide divider."""

from functools import cache

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.common.wiring import strip
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_gauges import instrument
from battery_quest.island.island_parts import resistor
from battery_quest.island.island_pulse import pulse, resistor_body
from battery_quest.island.practice_choice import choose, draw_choice


TAPS = tuple(pg.Rect(202, 182 + i * 133, 192, 58) for i in range(3))
CONTACTS = tuple(pg.Rect(534, rect.centery - 23, 46, 46) for rect in TAPS)
INK_RED = "#ff7064"
READINGS = (5.0, 2.5, 0.0)  # Each of the two equal resistors drops half the 5 V supply.


def divider_midpoint(circuit):
    """Recognize the junction of the actual two-resistor series divider."""
    if circuit.short:
        return
    nodes = circuit.nodes
    if not all(name in nodes for name in ("R1", "R2", "T1", "T2")):
        return
    r = {nodes["R1"], nodes["R2"]}
    t = {nodes["T1"], nodes["T2"]}
    # A complete chain has one shared node. Both remaining ends are supply rails.
    if len(r & t) == 1 and (r ^ t) == {nodes["+"], nodes["-"]}:
        return next(iter(r & t))


def rail_tap(circuit):
    """Find the meter reading that comes from a rail on a complete divider."""
    nodes = circuit.nodes
    if "M" in nodes and divider_midpoint(circuit) is not None:
        return {nodes["+"]: 0, nodes["-"]: 2}.get(nodes["M"])


def meter_repair_lead(circuit):
    """Find a single meter jumper to a rail or a completely unused strip."""
    nodes = circuit.nodes
    if "M" not in nodes or divider_midpoint(circuit) is None:
        return
    if nodes["M"] in (nodes["+"], nodes["-"]):
        if (lead := circuit.strip_lead("M")) and strip(lead.fixed)[0] == "bus":
            return lead
        return
    return circuit.empty_strip_lead("M")


def practice_at(game, target):
    """Only illustrate a rail reading when the two series resistors really are in place."""
    if game.number == 5 and target is not None and game.pins.get("M") == target:
        if (tap := rail_tap(game.circuit)) is not None:
            return TapPractice(tap)


@cache
def resistor_sprite():
    image = pg.Surface((54, 18), pg.SRCALPHA)
    resistor(image, 1000)
    return pg.transform.scale_by(pg.transform.rotate(image, -90), 2)


class TapPractice:
    """A high-impedance meter measures a potential difference without loading the example."""

    def __init__(self, rail):
        self.tap = rail
        self.visited = {rail}
        self.changed = None
        self.lines = (
            f"M reads {self.volts:.1f} V. Trace its path to the long + or − strip. What else shares it?",
            "Try all three points. Which reading is half the supply voltage?",
            "Back on your board, which holes share the voltage you want? Follow the metal strips.",
        )

    @property
    def volts(self):
        return READINGS[self.tap]

    def reply(self):
        return (
            Reaction("5.0 V here. How much of that voltage drops across just one resistor?", "?"),
            Reaction("2.5 V! These two equal resistors each take half of the 5 V drop."),
            Reaction("0.0 V here. Both meter leads reach the same point. What if you move just one?", "?"),
        )[self.tap]

    def event(self, c, page, event):
        if page != 1 or (tap := choose(event, TAPS, CONTACTS)) is None:
            return False
        self.tap = tap
        self.visited.add(tap)
        self.changed = c.animation_time
        c.press(TAPS[tap].center)
        return True

    def draw(self, c, page, age):
        if page != 1:
            return False
        c.box((152, 76, 976, 487), DEEP, MINT)
        c.box((160, 84, 960, 471), SEA, EDGE)
        c.text("Move the red lead", 203, 115, 22, SUN, True)
        c.text("Practice only    /    Your wires stay put", 653, 112, 20, WHITE)
        c.box((194, 157, 892, 3), EDGE)
        for i, rect in enumerate(TAPS):
            selected = i == self.tap
            # HintVisit dispatches taps itself, separately from the speech controls.
            label = ("Top", "Middle", "Bottom")[i]
            draw_choice(c, rect, i + 1, label, GOLD if selected else TILE, contact=CONTACTS[i])
            value = f"{READINGS[i]:.1f} V" if i in self.visited else "?"
            center(c, value, (rect.centerx, rect.bottom + 20), 26, MINT if selected else FOAM)
        y = TAPS[self.tap].centery
        pg.draw.polygon(c.screen, GOLD, ((407, y - 10), (407, y + 10), (421, y)))
        self.divider(c)
        self.meter(c)
        return True  # Keep the real board's contact ring behind this practice page.

    def divider(self, c):
        x = 557
        top, mid, low = (r.centery for r in TAPS)
        path = [(x, top)]
        pg.draw.line(c.screen, WHITE, (x, top), (x, low), 5)
        for y in ((top + mid) // 2, (mid + low) // 2):
            image = resistor_sprite()
            c.screen.blit(image, image.get_rect(center=(x, y)))
            center(c, "1 kΩ", (487, y), 26, WHITE)
            path.extend(resistor_body(x, y, 37, vertical=True))
        path.append((x, low))
        if not c.reduced_motion:
            pulse(c.screen, path, (c.animation_time % 2.6) / 2.6, radius=6,
                  resistors=((1, 2), (3, 4)))
        for i, rect in enumerate(TAPS):
            center(c, ("5 V", "", "0 V")[i], (487, rect.centery), 26, SUN if not i else FOAM)
            pos = (x, rect.centery)
            pg.draw.circle(c.screen, GOLD if self.tap == i else WHITE, pos, 11)
            pg.draw.circle(c.screen, DEEP, pos, 6)
            if CONTACTS[i].collidepoint(c.pointer):
                pg.draw.circle(c.screen, MINT, pos, 18, 2)
            if self.tap == i and self.changed is not None and not c.reduced_motion:
                age = c.animation_time - self.changed
                if 0 <= age < .36:
                    pg.draw.circle(c.screen, SUN, pos, 26 - round(13 * age / .36), 3)

    def meter(self, c):
        # Only the resistor chain carries current. The sensing leads never get flow markers.
        y = TAPS[self.tap].centery
        low = TAPS[-1].centery
        red = ((557, y), (705, y), (705, 326), (788, 326))
        black = ((557, low + 8), (557, low + 26), (740, low + 26), (740, 362), (788, 362))
        for path, ink in ((black, "#a1b1c5"), (red, INK_RED)):
            pg.draw.lines(c.screen, DEEP, False, path, 10)
            pg.draw.lines(c.screen, ink, False, path, 5)
        c.box((585, y - 18, 44, 36), INK_RED, WHITE)
        center(c, "M", (607, y + 1), 23, INK, True)
        center(c, "0 V", (663, low + 46), 25, FOAM)
        instrument(c, (769, 283, 288, 122), "M to ground", self.volts, f"{self.volts:.2f} V", leads_left=True)
        center(c, "Voltage", (916, 241), 20, WHITE, True)
        center(c, "Black stays at 0 V", (916, 447), 26, FOAM)
