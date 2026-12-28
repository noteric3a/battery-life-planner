"""Compare real Coral Fork paths without choosing the next jumper."""

from dataclasses import dataclass

import pygame as pg

from battery_quest.common.console import MINT, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_branches import Diagram, fork_goal, measured_paths, miniature
from battery_quest.island.island_polarity import supply
from battery_quest.island.island_pulse import LOW_TRACE, YELLOW, pulse


CHECK = "Check circuit marks the issue. Explain gives free help at that spot."


def coral_hint(game, number):
    """Make the hint follow the committed circuit and its working resistor paths."""
    circuit = game.circuit
    if circuit.short:
        return CoralHint(("A wire joins the power rails. Fix the short before adding a branch.", CHECK))
    if circuit.bare_leds:
        return CoralHint(("Current can reach the lamp without passing through a resistor.", CHECK))
    if circuit.reversed_led:
        return CoralHint(("The lamp is backwards. Look for + where current enters and − where it leaves.", CHECK))
    if game.moving_wire:
        return CoralHint((
            "You’re holding a wire end. Finish the move to see which paths work.",
            "On the board, Esc cancels the move and puts that end back.",
        ))

    actual = measured_paths(circuit)
    ohms = actual.resistance() if actual else None
    installing = len(circuit.parts) < len(circuit.lesson.modules)
    compatible = not installing and circuit.open_groups(circuit.nodes) is not None
    one_per_path = actual and all(sum(part.ohms > 0 for part in lane) == 1 for lane in actual.lanes)
    branches = len(actual.lanes) if compatible and one_per_path else None
    if actual and not installing:
        goal = fork_goal(game.number, circuit, actual)
    else:
        resistors = tuple((part,) for part in circuit.lesson.modules if part.ohms)
        lamp = next(part for part in circuit.lesson.modules if part.led)
        if actual and actual.components[0] == lamp:
            goal = Diagram(resistors, before=(lamp,))
        else:
            goal = Diagram(resistors, after=(lamp,))
    target = goal.resistance()
    if installing:
        concept = "Place the lamp and the two striped resistors."
        if ohms is not None:
            concept = f"The lamp lights through {ohms:g} Ω. Place the remaining resistor from Parts."
        lines = (concept, f"The two resistor paths will combine to {target:g} Ω when both work.")
    elif branches == 2 and not circuit.error:
        lines = (f"Both paths work. Together the resistors give {ohms:g} Ω.",
                 "Current can use either resistor on its way around the loop. Choose Check circuit.")
        goal = None
    elif branches == 1:
        clue = ("Trace the other resistor. It needs a path between the same two points." if number == 1
                else "Compare the two paths. Where does the second one stop?")
        lines = (f"The lamp lights through one {ohms:g} Ω resistor. The goal is {target:g} Ω.", clue)
    elif actual and len(actual.lanes) == 1 and sum(part.ohms > 0 for part in actual.components) == 2:
        lines = (f"Both resistors carry current on one path. In series they add up to {ohms:g} Ω.",
                 "Look for a way to split the path. Each resistor needs its own route before they join again.")
    elif actual:
        lines = (f"The lamp lights through {ohms:g} Ω. Trace where the resistor paths connect.", CHECK)
    elif compatible:
        lines = (circuit.lesson.hints[number - 1], "Trace one path toward the − rail. Where does the connection stop?")
    else:
        lines = ("Trace the path through the lamp and look for two separate resistor branches.", CHECK)
    return CoralHint(lines, ohms, branches, actual, goal)


@dataclass(frozen=True)
class CoralHint:
    lines: tuple
    ohms: float | None = None
    branches: int | None = None
    actual: Diagram | None = None
    goal: Diagram | None = None
    joined = None

    @staticmethod
    def event(c, page, event):
        return False

    def draw(self, c, page, age):
        if page != 1 or (not self.actual and not self.goal):
            return False
        c.box((98, 86, 1084, 476), DEEP, MINT)
        c.box((106, 94, 1068, 460), SEA, EDGE)
        center(c, "Coral paths", (640, 121), 32, SUN, True)
        if self.actual and self.goal:
            self.draw_row(c, "Your circuit", self.actual, 237, age)
            self.draw_row(c, "Target fork", self.goal, 443, None)
        elif self.actual:
            self.draw_row(c, "Your fork", self.actual, 314, age)
            resistor = self.actual.lanes[0][0]
            center(c, f"{resistor.ohms:g} Ω ÷ {self.branches} = {self.ohms:g} Ω", (640, 467), 34, MINT, True)
        else:
            self.draw_row(c, "Target fork", self.goal, 314, None)
            center(c, "Two paths between the same two points", (640, 467), 27, FOAM)
        return True

    @staticmethod
    def draw_row(c, title, diagram, y, age):
        """Show a measured path in its real order, or a still target illustration."""
        c.box((125, y - 87, 1030, 174), DEEP, EDGE)
        center(c, title, (236, y - 22), 24, WHITE)
        center(c, f"{diagram.resistance():g} Ω", (236, y + 22), 31, MINT if age is not None else SUN, True)
        left, right = 389, 1102
        count = len(diagram.before) + max(map(len, diagram.lanes)) + len(diagram.after)
        pitch = (right - left - 90) / count
        start = left + 45 + round(pitch * len(diagram.before))
        end = right - 45 - round(pitch * len(diagram.after))
        heights = (y - 40, y + 40) if len(diagram.lanes) == 2 else (y,)
        paths = [((left, y), (start, y), (start, h), (end, h), (end, y), (right, y))
                 if h != y else ((left, y), (right, y)) for h in heights]
        for path in paths:
            pg.draw.lines(c.screen, YELLOW if age is not None else LOW_TRACE, False, path, 5)
            if age is not None and not c.reduced_motion:
                pulse(c.screen, path, (age % 2.8) / 2.6, radius=6)
        lights = diagram.side_lights()
        for lane, h in zip(diagram.lanes, heights, strict=True):
            if age is not None and c.reduced_motion:
                pulse(c.screen, ((start + 6, h), (start + 43, h)), 0, steady=True, radius=6)
            CoralHint.draw_parts(c, lane, start, end, h, lights)
        CoralHint.draw_parts(c, diagram.before, left + 45, start, y, lights)
        CoralHint.draw_parts(c, diagram.after, end, right - 45, y, lights)
        supply(c, left, y, True)
        supply(c, right, y, False)

    @staticmethod
    def draw_parts(c, parts, left, right, y, lights):
        for i, part in enumerate(parts):
            x = left + round((right - left) * (i + .5) / len(parts))
            image = pg.transform.scale_by(miniature(part, True, True, lights if part.led else None), 2)
            c.screen.blit(image, image.get_rect(center=(x, y)))
            if part.ohms:
                center(c, f"{part.ohms:g} Ω", (x, y + 30), 22, WHITE)
