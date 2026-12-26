"""A free pin-finding game using the Nano and the connections the player checked."""

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, EDGE, SEA, SUN, center
from battery_quest.island.island_nano import NANO_NAMES
from battery_quest.island.island_parts import nano_image, nano_pad
from battery_quest.island.practice_choice import choose

ROLES = {
    "V": ("+", "Power"), "G": ("−", "Ground"),
    "I": (None, "Input"), "J": ("×", "Block"), "E": (None, "Output"),
}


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
        self.chip = pg.Rect(320, 178 if self.power else 267, 640, 257)
        xs = (365, 715, 1015) if len(self.pins) == 3 else (390, 955)
        self.controls = tuple(pg.Rect(x - 122, 476 if self.power else 172, 244, 54) for x in xs)
        self.choice = self.changed = None
        self.replies = {
            "V": "V brings in power. Look for the + sign and a 5 V reading.",
            "G": "G is ground. It gives current a path back. A gap and 0 V are different.",
            "E": "E sends a signal out. Which pin listens to a button?",
            "I": "I reads the incoming signal. An open pin has no reliable 0 or 1.",
            "J": "J is the blocker. A 1 here keeps E low, even when I reads 1.",
        }
        if self.power:
            self.summary = f"The Nano is missing a power path at {pin}."
            self.advice = "Trace both power pins."
            question = "Which pin brings in 5 V?" if pin == "V" else "Which pin is the way back?"
            last = "Look for a real voltage reading on the strip. Is the printed sign enough?"
        elif crossed:
            self.summary = "The Nano reads the other button."
            self.advice = "Trace one button at a time."
            question = "Which pin reads the main signal?"
            self.replies.update(I="B reaches I on your board. Which button did you want I to read?",
                                J="A reaches J on your board. What happens when this button blocks the signal?")
            last = "Try one button at a time. Which one should send the signal? Which one should block it?"
        else:
            self.summary = f"The Nano has no clear 0 or 1 at {pin}."
            self.advice = f"Follow the strip at {pin}."
            question = "Which pin reads the main signal?" if pin == "I" else "Which pin can block the signal?"
            last = f"Follow {pin} back along the strip. Is anything sending it a signal?"
        self.lines = (f"{self.summary} Let's find that pin on the board.",
                      "Tap a pin or press its number. See what job it does.", last)
        self.question = question

    @property
    def contacts(self):
        return tuple(pg.Rect(x - 18, y - 23, 36, 46)
                     for x, y in (nano_pad(self.chip, pin) for pin in self.pins))

    def event(self, c, page, event):
        if page != 1 or (index := choose(event, self.controls, self.contacts)) is None:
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
        c.box((109, 75, 1062, 489), DEEP, MINT)
        c.box((117, 83, 1046, 473), SEA, EDGE)
        c.text("Find the pin", 147, 114, 20, SUN, True)
        c.text(self.question, 453, 111, 24, WHITE)
        c.box((141, 155, 999, 3), EDGE)
        c.screen.blit(nano_image(self.chip.size, not self.power), self.chip)
        if self.choice is not None:
            selected = self.pins[self.choice]
            symbol, role = ROLES[selected]
            x, y = (1056 if selected == "E" else 217), self.chip.centery
            c.box((x - 72, y - 69, 144, 138), DEEP, GOLD)
            center(c, NANO_NAMES[selected], (x, y - 43), 22, WHITE, True)
            if symbol:
                center(c, symbol, (x, y - 4), 48, GOLD)
            else:
                c.box((x - 26, y - 5, 44, 10), GOLD)
                for step in range(5):
                    c.box((x + 4 + 5 * step, y - 23 + 5 * step, 5, 46 - 10 * step), GOLD)
            center(c, role, (x, y + 42), 25, WHITE)
        for i, (pin, rect, contact) in enumerate(zip(self.pins, self.controls, self.contacts, strict=True)):
            active = i == self.choice
            color = GOLD if active else MINT
            end = contact.center
            start = rect.midtop if self.power else rect.midbottom
            y = 454 if self.power else 246
            path = (start, (start[0], y), (end[0], y), end)
            for width, ink in ((11, DEEP), (5, color)):
                pg.draw.lines(c.screen, ink, False, path, width)
            pg.draw.circle(c.screen, DEEP, end, 17, 9)
            pg.draw.circle(c.screen, color, end, 15, 5)
            if active and self.changed is not None and not c.reduced_motion:
                elapsed = c.animation_time - self.changed
                if elapsed < .4:
                    pg.draw.circle(c.screen, SUN, end, 18 + round(elapsed * 9), 3)
            c.game_button(rect, f"[{i + 1}]   {pin}  /  {NANO_NAMES[pin]}", None, color, INK)
        return True
