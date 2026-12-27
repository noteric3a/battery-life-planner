"""A free pin-finding game using the Nano and the connections the player checked."""

import pygame as pg

from battery_quest.common.console import MINT, WHITE
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, EDGE, SEA, SUN, center
from battery_quest.island.nano_pads import Header
from battery_quest.island.practice_choice import choose


def nano_at(game, target):
    """Use the actual marked Nano pad. Leave conflicts and empty rails to their own guides."""
    circuit = game.circuit
    if (not target or "V" not in circuit.required_rails or target != circuit.fault_hole
            or circuit.short or circuit.bare_leds or circuit.missing_feed or circuit.fault_wire):
        return
    if game.marked_case:
        if game.marked_case.pin != "I" or not circuit.nano_inputs_crossed():
            return
        pin = "I"
    elif circuit.controller_fault:
        pin, rail = circuit.controller_fault
        if circuit.wrong_feed(pin, rail):
            return
    elif circuit.floating_input in ("I", "J"):
        pin = circuit.floating_input
    else:
        return
    if target == circuit.pins[pin]:
        return NanoPractice(circuit, pin, bool(game.marked_case))


class NanoPractice:
    """Trace callouts to real header pads. A selection only changes the guide's reply."""

    def __init__(self, circuit, pin, crossed):
        self.pin = pin
        self.power = pin in ("V", "G")
        self.pins = ("V", "G") if self.power else ("E", "J", "I") if "J" in circuit.nodes else ("E", "I")
        self.header = Header(self.pins)
        self.controls = self.header.controls
        self.contacts = self.header.contacts
        self.choice = self.changed = None
        self.replies = {
            "V": "V brings in power. Look for + and a 5 V reading.",
            "G": "G is the way back. Is it connected to 0 V?",
            "E": "E sends a signal out. Which pin takes a signal in?",
            "I": "Pin I reads the signal. An open pin has no clear 0 or 1.",
            "J": "J can block the signal. When J is 1, E stays at 0.",
        }
        if self.power:
            self.summary = circuit.error
            self.advice = "Trace both power pins."
            question = "Which pin brings in 5 V?" if pin == "V" else "Which pin is the way back?"
            last = "Check the strip. Is the printed sign enough?"
        elif crossed:
            self.summary = "The Nano reads the other button."
            self.advice = "Trace one button at a time."
            question = "Which pin reads the main signal?"
            self.replies.update(I="B reaches pin I. Is B the main signal?",
                                J="A reaches pin J. What happens when A blocks the signal?")
            last = "Try one button at a time. Which one blocks the signal?"
        else:
            self.summary = f"The Nano has no clear 0 or 1 at {pin}."
            self.advice = f"Follow the strip at {pin}."
            question = "Which pin reads the main signal?" if pin == "I" else "Which pin can block the signal?"
            last = f"Follow {pin} back along the strip. Is anything sending it a signal?"
        self.lines = (f"{self.summary} Let's find that pin on the board.",
                      "Tap a ring or press its number. What does the pin do?", last)
        self.question = question

    def event(self, c, page, event):
        if page != 1 or (index := choose(event, self.controls, self.header.targets)) is None:
            return False
        self.choice = index
        self.changed = c.animation_time
        c.press(self.controls[index].center)
        return True

    def reply(self):
        pin = self.pins[self.choice]
        return Reaction(self.replies[pin], "bulb" if pin == self.pin else "?")

    def draw(self, c, page, age):
        if page != 1:
            self.changed = None
            return False
        c.screen.fill(DEEP)
        for rect, color in (((20, 12, 1240, 574), MINT), ((28, 20, 1224, 558), EDGE)):
            pg.draw.rect(c.screen, color, rect, 3)
        c.box((32, 24, 1216, 550), SEA)
        c.text("Find the pin", 48, 40, 28, SUN, True)
        center(c, self.question, (888, 53), 34, WHITE)
        c.box((48, 82, 1184, 3), EDGE)
        c.box((520, 103, 3, 457), EDGE)
        since = None if c.reduced_motion or self.changed is None else c.animation_time - self.changed
        self.header.draw(c, self.choice, since)
        return True
