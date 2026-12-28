"""Show which Reef lights branch is carrying current and how a second branch helps."""

from dataclasses import dataclass

from battery_quest.common.console import MINT
from battery_quest.island.fork_hint_view import draw_fork_row
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_branches import Diagram, fork_goal, measured_paths, series_reading


CHECK = "Check circuit marks the issue. Explain gives free help at that spot."


def reef_hint(game, number=1):
    """Use the real lamp route and keep the target separate from the measured path."""
    circuit = game.circuit
    if circuit.short:
        return ReefHint(("A wire joins the power rails directly. Fix the short before adding a branch.", CHECK))
    if circuit.bare_leds:
        return ReefHint(("Current can reach the lamp without a resistor to protect it.", CHECK))
    if circuit.reversed_led:
        return ReefHint(("The lamp is backwards. Look for + where current enters and − where it leaves.", CHECK))
    if game.moving_wire:
        return ReefHint((
            "Finish moving the wire end to see which branch works.",
            "On the board, Esc puts the end back in its original hole.",
        ))
    actual = measured_paths(circuit)
    shared, left, right, lamp = circuit.lesson.modules
    lanes = ((left,), (right,))
    branches = {left, right}
    parts = set(actual.components) if actual else set()
    if actual and {shared, lamp} <= parts and branches & parts:
        goal = fork_goal(21, circuit, actual)
    else:
        goal = Diagram(lanes, before=(shared,), after=(lamp,))
    installing = len(circuit.parts) < len(circuit.lesson.modules)
    compatible = not installing and circuit.open_groups(circuit.nodes) is not None
    target = goal.caption(21)
    if installing:
        lines = ("Place the lamp and all three striped resistors.",
                 "The 100 Ω resistor belongs on the shared path. The other two each need a branch.")
    elif actual and not circuit.error:
        lines = (f"Both branches work and share the lamp and 100 Ω resistor. The loop has {target}.",
                 "More current takes the 470 Ω branch. Choose Check circuit or try a break to compare the paths.")
        goal = None
    elif compatible and actual and len(actual.lanes) == 1 and {shared, lamp} <= parts and len(branches & parts) == 1:
        working, missing = (left, right) if left in parts else (right, left)
        clue = (f"Follow the ends of the {missing.ohms:g} Ω resistor. Where does that path stop?" if number == 1
                else f"The {missing.ohms:g} Ω path needs to reach the same split and join as the working branch.")
        lines = (f"The {working.ohms:g} Ω branch lights the lamp. Its loop has {actual.caption(21)}.", clue)
    elif actual and len(actual.lanes) == 1 and branches <= parts:
        lines = ("The 470 Ω and 1 kΩ resistors carry current on the same path.",
                 "Give them separate paths between the same two points. Keep 100 Ω on the run they share.")
    elif actual and shared not in parts:
        lines = ("The lamp lights, but its path skips the 100 Ω resistor.",
                 "It belongs on the shared path. Use Check circuit to see what to fix.")
    elif actual:
        lines = (f"A path lights the lamp through {actual.caption(21)}. The goal uses both branches.", CHECK)
    elif compatible:
        lines = (circuit.lesson.hints[number - 1], "Follow the shared path. Where could it split and meet again?")
    else:
        lines = ("Look for one path through the lamp and 100 Ω, with a fork for the other resistors.", CHECK)
    return ReefHint(lines, actual, goal)


@dataclass(frozen=True)
class ReefHint:
    lines: tuple
    actual: Diagram | None = None
    goal: Diagram | None = None

    @property
    def ohms(self):
        return self.actual.resistance() if self.actual else None

    @property
    def currents(self):
        """Read the lamp loop with the game's ideal supply and forward drop."""
        equivalent = self.ohms
        if not self.actual or not equivalent:
            return ()
        resistances = tuple(sum(part.ohms for part in lane) for lane in self.actual.lanes)
        if not all(resistances):
            return ()
        lamp = next(part for part in self.actual.components if part.led)
        milliamps = series_reading(lamp, equivalent)[1]
        conductance = tuple(1 / ohms for ohms in resistances)
        total = sum(conductance)
        return tuple(milliamps * share / total for share in conductance)

    @staticmethod
    def event(c, page, event):
        return False

    def draw(self, c, page, age):
        if page != 1 or not (self.actual or self.goal):
            return False
        c.box((98, 86, 1084, 476), DEEP, MINT)
        c.box((106, 94, 1068, 460), SEA, EDGE)
        center(c, "Reef branches", (640, 121), 32, SUN, True)
        currents = self.currents if self.actual and len(self.actual.lanes) == 2 else ()
        if self.actual:
            y = 237 if self.goal else 303
            draw_fork_row(c, "Lamp path", self.actual, y, age, currents=currents)
        if self.goal:
            y = 443 if self.actual else 303
            draw_fork_row(c, "Target loop", self.goal, y, None)
        if not self.goal and currents:
            caption = f"Shared path ≈ {sum(currents):.2f} mA   ·   Readings rounded"
            center(c, caption, (640, 461), 26, MINT)
        elif not self.actual:
            center(c, "Two branches split and rejoin. The lamp shares their path.", (640, 461), 26, FOAM)
        return True
