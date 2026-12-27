"""Teach supply and signal separately on a copy of the gate Check found."""

from typing import NamedTuple

import pygame as pg

from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.common.logic import OPERATIONS
from battery_quest.island.gate_display import TRACE, gate_values, moving_bit
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_parts import symbol
from battery_quest.island.practice_choice import choose, draw_choice


class PowerClue(NamedTuple):
    pin: str
    summary: str
    question: str
    follow_up: str


def power_clue(g):
    """Match the first failed supply in Check, including a second button bank."""
    c = g.circuit
    if not g.level.table or not c.error or c.short or c.bare_leds or g.installing:
        return
    if c.unpowered_buttons:
        bank = c.unpowered_buttons[0]
        pin, rail = bank.power, "+"
        names = " / ".join(bank.pins)
        summary = f"{names}   ·   No power"
        question = f"Look at {pin}. Can {names} send a signal without power?"
        follow_up = f"A button can stay down without power. Which row could supply {pin}?"
    elif c.gate_supply_faults:
        gate = next(iter(c.gate_supply_faults))
        pin, rail = c.gate_supply_faults[gate]
        summary = f"{gate.op}   ·   Check {pin}"
        question = f"What reaches {pin}? The {gate.op} gate needs power before it can send a bit."
        if gate.enable:
            follow_up = f"{pin} is power. EN lets the gate send a signal. Can EN do both jobs?"
        elif rail == "+":
            follow_up = f"Find {pin} on the chip. Which sign marks the way in?"
        else:
            follow_up = f"Look at the sign on {pin}. Where could the return path go?"
    elif g.enable_clue:
        pin = g.enable_clue.gate.enable
        return PowerClue(pin, g.enable_clue.summary,
                         f"The NOT gate has power. What reaches {pin}, its enable pin?",
                         "EN must stay low to pass the test. Can its signal change when a button moves?")
    elif c.controller_fault:
        pin, rail = c.controller_fault
        summary = f"Where does {pin} lead?"
        question = f"Look at the Nano’s {pin} pin. Can you trace a complete power path?"
        follow_up = "V brings power in. G is the way back. Can you trace both paths?"
    else:
        return
    if c.wrong_feed(pin, rail):
        return PowerClue(pin, f"Check {pin} before adding power",
                         f"Something else shares the power path at {pin}. Don't add another wire yet.",
                         "Trace the strip at both ends. Which connection belongs on a separate path?")
    if c.missing_feed:
        return PowerClue(pin, f"{pin} reaches an unpowered row",
                         f"Follow {pin} to the long row. What does OPEN tell you?",
                         "A printed sign stays the same even when the row has no power. Look for a reading.")
    return PowerClue(pin, summary, question, follow_up)


def power_at(g, target):
    """Do not mask an unsafe feed, an open rail or a fault in a different part."""
    c = g.circuit
    if (not target or not c.gate_supply_faults or c.unpowered_buttons or not g.live
            or c.short or c.bare_leds or c.missing_feed or c.fault_wire or g.marked_case):
        return
    gate = next(iter(c.gate_supply_faults))
    pin, rail = c.gate_supply_faults[gate]
    if (gate.op in OPERATIONS and g.pins.get(pin) == c.fault_hole == target
            and not c.wrong_feed(pin, rail)):
        values, supply = gate_values(g, gate)
        return PowerPractice(gate, pin, values[:-1], supply)


# The two switches sit on separate paths. The input samples never power the chip.
Y = (207, 481)
BUTTONS = (pg.Rect(143, 173, 272, 68), pg.Rect(143, 447, 272, 68), pg.Rect(143, 310, 272, 68))
SWITCHES = (pg.Rect(475, 164, 119, 75), pg.Rect(475, 438, 119, 75), pg.Rect(438, 269, 164, 150))


class PowerPractice:
    """Try supply, return (or active-low enable) and example inputs independently."""

    def __init__(self, gate, pin, inputs, supply):
        self.gate, self.pin = gate, pin
        self.links = list(supply)
        # A practice signal lets a student isolate power even with unfinished data wiring.
        self.bits = tuple(0 if bit is None else int(bit) for bit in inputs)
        self.action = self.changed = None
        self.summary = (f"{gate.op} has no return path at {pin}." if pin == gate.ground
                        else f"{gate.op} has no power at {pin}.")
        self.advice = f"Trace the power path at {pin}. What reaches it?"
        self.lines = (
            f"{self.summary} The input signal can't power the chip.",
            "Try the switches on this copy. When does the ? turn into a 0 or 1?",
            f"Back at {pin}, follow the strip under the holes. Where does the power path stop?",
        )

    @property
    def output(self):
        if all(self.links):
            return int(OPERATIONS[self.gate.op](self.bits))

    def event(self, c, page, event):
        if page != 1 or (choice := choose(event, BUTTONS, SWITCHES)) is None:
            return False
        if choice == 2:
            a = self.bits[0]
            self.bits = (1 - a,) if len(self.bits) == 1 else (a ^ self.bits[1], 1 - self.bits[1])
        else:
            self.links[choice] = not self.links[choice]
        self.action, self.changed = choice, c.animation_time
        c.press(BUTTONS[choice].center)
        return True

    def reply(self):
        if not self.links[0]:
            return Reaction("The power switch is open. Changing an input can't wake this gate.", "?")
        if not self.links[1]:
            if self.gate.enable:
                return Reaction("Power is on. EN still needs a low signal to let NOT send a bit.", "?")
            return Reaction("Power has a way in. Can you find the break in the way back?", "?")
        if self.output:
            return Reaction("The gate sends 1. Open one switch and watch what happens to the output.")
        return Reaction("This practice gate sends a real signal, 0. Open one switch. What changes?")

    def draw(self, c, page, age):
        if page != 1:
            self.changed = None
            return False
        since = None if c.reduced_motion or self.changed is None else c.animation_time - self.changed
        c.box((109, 75, 1062, 489), DEEP, MINT)
        c.box((117, 83, 1046, 473), SEA, EDGE)
        c.text("Wake the gate", 147, 111, 24, SUN, True)
        c.text("Practice copy   /   Your board stays put", 701, 110, 22, WHITE)
        c.box((141, 155, 999, 3), EDGE)
        for i, y in enumerate(Y):
            self._switch(c, i, y, since)
        self._chip(c, since)
        return True

    def _switch(self, c, i, y, since):
        enabled = self.links[i]
        label = "Power" if i == 0 else ("EN low" if self.gate.enable else "Return")
        color = "#ff9980" if i == 0 else "#75cdff"
        pin = self.gate.supply[i][0]
        draw_choice(c, BUTTONS[i], i + 1, label, MINT if enabled else GOLD, contact=SWITCHES[i])
        tint = color if enabled else TRACE[None]
        pg.draw.line(c.screen, color, (415, y), (496, y), 6)
        pg.draw.lines(c.screen, tint, False, [(571, y), (769, y), (769, 258 if not i else 430)], 6)
        lift = 0 if enabled else 1
        if self.action == i and since is not None and since < .16:
            # Keep the electrical state visible even during the switch animation.
            lift *= .4 + .6 * min(1, since / .12)
            pg.draw.circle(c.screen, SUN, (571, y), 13 + round(since * 55), 3)
        pg.draw.line(c.screen, SUN, (496, y), (571 - round(12 * lift), y - round(34 * lift)), 7)
        for x in (496, 571):
            pg.draw.circle(c.screen, DEEP, (x, y), 11)
            pg.draw.circle(c.screen, WHITE, (x, y), 9, 3)
        c.box((640, y - 20, 98, 40), DEEP, tint)
        center(c, pin.replace("-", "−"), (689, y), 29, tint)
        center(c, ("5 V" if not i else "0 V") if enabled else "OPEN", (880, y), 26, tint)

    def _chip(self, c, since):
        out = self.output
        powered = out is not None
        gate = self.gate
        draw_choice(c, BUTTONS[2], 3, "Change", FOAM, contact=SWITCHES[2], picture="swap")
        center(c, "Sample inputs" if len(self.bits) == 2 else "Sample input", (280, 283), 24, WHITE)
        c.box((655, 251, 228, 186), DEEP, MINT if powered else EDGE)
        center(c, gate.op, (769, 282), 21, WHITE, True)
        image = pg.transform.scale_by(symbol(gate.op), 10)
        image.set_alpha(255 if powered else 108)
        c.screen.blit(image, (694, 289))
        # The green lamp means the gate can drive its output, including a logic zero.
        lamp = (692, 416)
        if powered and since is not None and .36 <= since < .59:
            pg.draw.circle(c.screen, MINT, lamp, 11 + round(20 * (since - .36)), 2)
        pg.draw.circle(c.screen, MINT if powered else EDGE, lamp, 8)
        pg.draw.circle(c.screen, WHITE if powered else DEEP, (690, 414), 3)
        center(c, "ACTIVE" if powered else "IDLE", (783, 416), 22, MINT if powered else TRACE[None], True)
        centers = ((344, 344),) if len(self.bits) == 1 else ((303, 324), (385, 364))
        for pin, bit, (start, y) in zip(gate.pins[:-1], self.bits, centers, strict=True):
            pos = ((580, start), (618, start), (618, y), (696, y))
            c.box((459, start - 27, 122, 54), DEEP, TRACE[bit])
            center(c, f"{pin} = {bit}", (520, start), 27, TRACE[bit])
            pg.draw.lines(c.screen, TRACE[bit], False, pos, 5)
            if since is not None and .13 <= since < .47:
                moving_bit(c.screen, pos, bit, (since - .13) / .34, size=7)
        path = ((842, 344), (968, 344))
        if powered:
            pg.draw.line(c.screen, TRACE[out], *path, 6)
            if since is not None and .49 <= since < .85:
                moving_bit(c.screen, path, out, (since - .49) / .36, size=7)
        else:
            for x in range(843, 960, 21):
                c.box((x, 341, 12, 6), TRACE[None])
        c.box((968, 275, 152, 138), DEEP, TRACE[out])
        center(c, f"OUT  {gate.pins[-1]}", (1044, 251), 24, WHITE)
        center(c, str(out) if powered else "?", (1044, 344), 52, TRACE[out], True)
        center(c, ("High" if out else "Low") if powered else "No signal", (1044, 444), 24, TRACE[out])
