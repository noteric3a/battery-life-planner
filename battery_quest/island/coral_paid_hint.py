"""Compare real Coral Fork paths without choosing the next jumper."""

from dataclasses import dataclass

from battery_quest.common.console import MINT
from battery_quest.island.fork_hint_view import draw_fork_row
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_branches import Diagram, fork_goal, measured_paths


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
            draw_fork_row(c, "Your circuit", self.actual, 237, age)
            draw_fork_row(c, "Target fork", self.goal, 443, None)
        elif self.actual:
            draw_fork_row(c, "Your fork", self.actual, 314, age)
            resistor = self.actual.lanes[0][0]
            center(c, f"{resistor.ohms:g} Ω ÷ {self.branches} = {self.ohms:g} Ω", (640, 467), 34, MINT, True)
        else:
            draw_fork_row(c, "Target fork", self.goal, 314, None)
            center(c, "Two paths between the same two points", (640, 467), 27, FOAM)
        return True
