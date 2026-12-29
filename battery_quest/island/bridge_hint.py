"""Teach the open switch and the missing wire as two different kinds of gap."""

from dataclasses import dataclass
from functools import lru_cache
from math import cos, sin

import pygame as pg

from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_branches import miniature, series_links
from battery_quest.island.island_circuit import Circuit
from battery_quest.island.island_flow import lamp_routes
from battery_quest.island.island_parts import pixel_part
from battery_quest.island.island_polarity import supply
from battery_quest.island.island_pulse import LOW_TRACE, YELLOW, pulse
from battery_quest.island.practice_choice import KEYS, choose, draw_choice


PRACTICE_SWITCH = pg.Rect(461, 476, 358, 58)
LOOP_PART_CENTERS = (395, 640, 885)
CHECK = "Check circuit marks the issue. Explain gives free help at that spot."
BYPASS_PROMPT = "Flip the switch. What happens to the lamp?"


@lru_cache(maxsize=1)
def closing_fault(circuit):
    """Test the mounted layout with the switch closed without touching the live board."""
    closed = Circuit(circuit.lesson, circuit.pins, circuit.wires, contacts=circuit.contacts)
    if closed.short:
        return "Closing the switch would join the power rails directly."
    if closed.bare_leds:
        return "Closing the switch would send current to the lamp without a resistor."
    if closed.reversed_led:
        return "Closing the switch would feed the lamp’s − leg. The lamp faces the wrong way."


def wiring_fault(circuit, switch_open):
    if circuit.short:
        nodes = circuit.nodes
        if (not switch_open and "S2" in nodes and nodes["+"] != nodes["-"]
                and {nodes["S1"], nodes["S2"]} == {nodes["+"], nodes["-"]}):
            return "The closed switch joins the power rails. Open it to stop the short."
        return "A wire joins the power rails directly. Fix the short before adding another lead."
    if circuit.bare_leds:
        return "Current can reach the lamp without a resistor to protect it."
    if circuit.reversed_led:
        return "The lamp faces the wrong way. Look for + where current enters and − where it leaves."
    if switch_open and circuit.error and "S1" in circuit.nodes:
        return closing_fault(circuit)


def bridge_hint(game, number=1, *, practice=False):
    """Follow the player's wiring through a mistake, a gap or a proven switch loop."""
    circuit, opened = game.circuit, game.switch_open
    if note := wiring_fault(circuit, opened):
        return BridgeHint((note, CHECK), opened)
    if game.moving_wire:
        return BridgeHint((
            "Finish moving the loose end to see which links work.",
            "On the board, Esc puts the end back in its original hole.",
        ), opened)
    if len(circuit.parts) < len(circuit.lesson.modules):
        return BridgeHint((
            "Place the lamp, striped resistor and switch.",
            "All three parts belong on one path from the red rail back to the blue rail.",
        ), opened)
    if links := series_links(circuit, circuit.lesson.networks):
        gaps = links.joined.count(False)
        if gaps:
            name = "gap" if gaps == 1 else "gaps"
            question = ("Follow the loop from the red rail. Where does the path stop?" if number == 1
                        else "Look for a break between the parts or between a part and a rail.")
            return BridgeHint((circuit.lesson.hints[number - 1], f"{gaps} {name} left. {question}"), opened, gaps)
        if not circuit.error:
            parts = {pin: part for part in circuit.parts for pin in part.pins}
            path = tuple(parts[pin] for _, pin in links.pairs[:-1])
            observation = ("The switch is open and the lamp is off. The switch breaks the loop." if opened
                           else "The switch is closed and the lamp is on. Current has a complete loop.")
            task = trial[1] if (trial := game.trial) else "All tasks checked. Choose Finish level."
            return BridgeHint((observation, task), opened, 0, path, practice)
    if any(all(part.label != "Closed switch" for part in route) for route in lamp_routes(circuit)):
        return BridgeHint(("The lamp lights along a path that skips the switch.", CHECK), opened)
    return BridgeHint(("Trace one loop through the lamp, resistor and switch.", CHECK), opened)


def bypass_practice(game, lines):
    """Copy only a checked switch bypass on a protected, conducting lamp loop."""
    circuit = game.circuit
    if (game.number != 3 or not game.marked_wire or game.marked_wire != circuit.fault_wire
            or len(circuit.parts) != len(circuit.lesson.modules)):
        return
    copies = tuple(Circuit(circuit.lesson, circuit.pins, circuit.wires, opened, contacts=circuit.contacts)
                   for opened in (False, True))
    _, opened = copies
    junction = opened.nodes["S1"]
    if (junction != opened.nodes["S2"] or junction != opened.net(game.marked_wire[0])
            or any(copy.short or copy.bare_leds or "A" not in copy.lit for copy in copies)):
        return
    routes = lamp_routes(opened)
    if len(routes) != 1 or len(routes[0]) != 2:
        return
    path = routes[0]
    nodes = [opened.nodes["+"]]
    for part in path:
        a, b = (opened.nodes[pin] for pin in part.pins)
        nodes.append(b if a == nodes[-1] else a)
    if junction not in nodes:
        return
    switch = next(part for part in circuit.parts if part.pins == ("S1", "S2"))
    index = nodes.index(junction)
    return BridgeHint((BYPASS_PROMPT, *lines[1:]), game.switch_open, 0,
                      path[:index] + (switch,) + path[index:], practice=True, copies=copies)


@dataclass
class BridgeHint:
    lines: tuple
    switch_open: bool
    gaps: int | None = None
    path: tuple = ()
    practice: bool = False
    preview_open: bool | None = None
    painted: bool = False
    copies: tuple = ()

    @property
    def practice_keys(self):
        return KEYS[0] if self.practice else ()

    @property
    def shown_open(self):
        return self.switch_open if self.preview_open is None else self.preview_open

    @property
    def switch_x(self):
        return next(x for x, part in zip(LOOP_PART_CENTERS, self.path, strict=True) if part.pins == ("S1", "S2"))

    @property
    def copy_switch(self):
        return pg.Rect(self.switch_x - 66, 251, 132, 132) if self.copies else None

    def event(self, c, page, event):
        if not (self.practice and page == 0 and self.painted):
            return False
        contacts = (contact,) if (contact := self.copy_switch) else ()
        if choose(event, (PRACTICE_SWITCH,), contacts) is not None:
            self.preview_open = not self.shown_open
            c.press(PRACTICE_SWITCH.center)
            return True
        return False

    def reply(self):
        if self.copies:
            switch = "open" if self.shown_open else "closed"
            lamp = "on" if "A" in self.copies[self.shown_open].lit else "off"
            return Reaction(f"Switch {switch}. The lamp stays {lamp}.")
        return Reaction("In the copy, opening the switch stops current." if self.preview_open
                        else "In the copy, closing the switch lets current flow.")

    def draw(self, c, page, age):
        if page != (0 if self.practice else 1) or self.gaps is None:
            return False
        c.box((98, 133, 1084, 457), DEEP, MINT)
        c.box((106, 141, 1068, 441), SEA, EDGE)
        if self.gaps:
            self.draw_gaps(c)
        elif self.path:
            self.draw_loop(c, age)
        self.painted = True
        return True

    def draw_gaps(self, c):
        """Count joined pairs without showing which pair would solve the puzzle."""
        title = f"{self.gaps} {'gap' if self.gaps == 1 else 'gaps'} left"
        center(c, title, (640, 198), 40, SUN, True)
        for i, x in enumerate((253, 511, 769, 1027)):
            joined = i < 4 - self.gaps
            ink = MINT if joined else GOLD
            c.box((x - 110, 263, 220, 170), DEEP, EDGE)
            if joined:
                pg.draw.line(c.screen, ink, (x - 48, 324), (x + 48, 324), 6)
            else:
                for dx in (-45, -23, 23, 45):
                    c.box((x + dx - 5, 321, 10, 6), LOW_TRACE)
            for dx in (-56, 56):
                pg.draw.circle(c.screen, ink, (x + dx, 324), 12, 4)
            center(c, "Joined" if joined else "Gap", (x, 394), 29, ink)
        center(c, "An open switch breaks the loop even when every wire is in place.", (640, 503), 28, FOAM)

    def draw_loop(self, c, age):
        """Show the switch position separately from the path that lights the lamp."""
        y, left, right = 317, 204, 1076
        switch_x = self.switch_x
        hinge, landing = switch_x - 49, switch_x + 49
        opened = self.shown_open
        position = c.menu.motion(c, ("bridge switch copy", id(self)), int(opened), .23).value(c.animation_time)
        shut = position < .01
        lit = "A" in self.copies[opened].lit if self.copies else shut
        ink = YELLOW if lit else LOW_TRACE
        switch_ink = (FOAM if self.copies else YELLOW) if shut else LOW_TRACE
        title = "Checked circuit copy" if self.copies else "Practice copy" if self.practice else "Your switch loop"
        center(c, title, (640, 178 if self.copies else 191), 39, SUN, True)
        points = self.draw_bypass(c, left, right, switch_x, y, ink) if self.copies else ((left, y), (right, y))
        near, far = (points[1][0], points[-2][0]) if self.copies else (left, right)
        pg.draw.line(c.screen, switch_ink, (near, y), (hinge, y), 6)
        pg.draw.line(c.screen, switch_ink, (landing, y), (far, y), 6)
        angle = position * .65
        blade = (hinge + round(98 * cos(angle)), y - round(98 * sin(angle)))
        pg.draw.line(c.screen, switch_ink if shut else WHITE, (hinge, y), blade, 7)
        for x in (hinge, landing):
            pg.draw.circle(c.screen, DEEP, (x, y), 11)
            pg.draw.circle(c.screen, switch_ink if shut else WHITE, (x, y), 9, 3)
        if lit:
            if self.copies and c.reduced_motion:
                pulse(c.screen, points[2:4], 0, steady=True, radius=8)
            elif c.reduced_motion:
                for a, b in ((left + 37, 345), (455, 579), (701, 824), (943, right - 37)):
                    pulse(c.screen, ((a, y), (b, y)), 0, steady=True, radius=7)
            else:
                pulse(c.screen, points, (age % 2.8) / 2.7, radius=7)
        for x, part in zip(LOOP_PART_CENTERS, self.path, strict=True):
            if x == switch_x:
                image = pixel_part(part, (not shut,), 2)
                c.screen.blit(image, image.get_rect(center=(x, y + 50)))
                if opened:
                    label = "Switch open" if position > .99 else "Opening…"
                else:
                    label = "Switch closed" if shut else "Closing…"
            else:
                image = pg.transform.scale_by(miniature(part, True, lit), 3 if part.led else 2)
                c.screen.blit(image, image.get_rect(center=(x, y)))
                label = ("Lamp on" if lit else "Lamp off") if part.led else f"{part.ohms:g} Ω"
            center(c, label, (x, y + 88), 28, MINT if lit else FOAM)
        supply(c, left, y, True)
        supply(c, right, y, False)
        if self.practice:
            draw_choice(c, PRACTICE_SWITCH, 1, "Close switch" if opened else "Open switch", GOLD if opened else MINT,
                        contact=self.copy_switch)
        else:
            center(c, "Current flows" if lit else "Current stops at the switch", (640, 502), 29, MINT if lit else FOAM)

    def draw_bypass(self, c, left, right, switch_x, y, ink):
        """Draw the proved alternate connection around the copied switch."""
        near, far = switch_x - 94, switch_x + 94
        top = y - 86
        points = ((left, y), (near, y), (near, top), (far, top), (far, y), (right, y))
        pg.draw.lines(c.screen, ink, False, points, 6)
        for x in (near, far):
            c.box((x - 7, y - 7, 15, 15), ink)
        center(c, "Other path", (switch_x, top - 17), 21, FOAM)
        return points
