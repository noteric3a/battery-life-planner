"""Compare two powered button outputs on separate, isolated practice wires."""

import pygame as pg

from battery_quest.common.console import GOLD, MINT, TILE, WHITE
from battery_quest.island.gate_display import TRACE, gate_buttons, moving_bit
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_parts import practice_cap
from battery_quest.island.practice_choice import choose, draw_choice


def comparison(g):
    """Use only the two actual powered buttons diagnosed by Check."""
    circuit = g.circuit
    if not circuit.short_drivers:
        return
    first, second = circuit.short_drivers
    order = gate_buttons(g)
    drivers = {pin for part in circuit.parts if part.is_button for pin in part.pins}
    pair = {first, second}
    if not pair.issubset(drivers.intersection(order)) or pair & circuit.undriven_buttons:
        return
    node = circuit.nodes[first]
    active = {p for p in circuit.lesson.drivers if p not in circuit.undriven and circuit.nodes.get(p) == node}
    if active != pair:
        return
    return ButtonPair(circuit.short_drivers, tuple(g.bits[p] for p in circuit.short_drivers),
                      tuple(order.index(p) + 1 for p in circuit.short_drivers))


class ButtonPair:
    """Sample the held caps once. Neither the wires nor the practice bits feed the real solver."""

    contacts = (pg.Rect(157, 202, 144, 146), pg.Rect(979, 202, 144, 146))
    controls = (pg.Rect(154, 364, 330, 62), pg.Rect(796, 364, 330, 62))

    def __init__(self, pins, bits, keys):
        self.pins, self.bits, self.keys = pins, bits, keys
        self.changed = [None, None]
        self.seen = set()
        self.record()
        a, b = pins
        self.intro = f"{a} and {b} share a path. What if one sends 1 and the other sends 0?"
        self.task = "Try one button at a time. Can you make each side read 5 V on its own?"

    def record(self):
        if self.bits[0] != self.bits[1]:
            self.seen.add(self.bits)

    def event(self, c, event):
        index = choose(event, self.controls, self.contacts, numbers=self.keys)
        if index is None:
            return False
        self.bits = tuple(bit ^ (i == index) for i, bit in enumerate(self.bits))
        self.changed[index] = c.animation_time
        self.record()
        c.press(self.controls[index].center)
        return True

    def reply(self):
        if self.bits[0] == self.bits[1]:
            if len(self.seen) == 2:
                return Reaction("They match now. Either one can change, so keep their paths apart.")
            action = "Release" if self.bits[0] else "Press"
            return Reaction(f"Both send {self.bits[0]} now. {action} just one. Will they still match?", "?")
        if len(self.seen) == 2:
            return Reaction("You found both! One wire can't be at 5 V and 0 V at once.")
        high, low = self.pins if self.bits[0] else self.pins[::-1]
        return Reaction(f"{high} sends 5 V and {low} sends 0 V. Can you swap those readings?", "!")

    def draw(self, c):
        c.box((105, 74, 1070, 487), DEEP, MINT)
        c.box((113, 82, 1054, 471), SEA, EDGE)
        c.text("Two button signals", 147, 106, 22, SUN, True)
        center(c, "Practice only  ·  Separate wires", (949, 118), 24, WHITE)
        c.box((142, 151, 995, 3), EDGE)
        c.box((140, 169, 1000, 184), DEEP, EDGE)
        for i in range(2):
            self.side(c, i)
        self.compare(c)
        self.observations(c)

    def side(self, c, i):
        value = self.bits[i]
        direction = 1 if i == 0 else -1
        elapsed = 1 if c.reduced_motion or self.changed[i] is None else c.animation_time - self.changed[i]
        x, y = self.contacts[i].center
        center(c, self.pins[i], (x, 188), 23, SUN, True)
        depth = value * 2
        if elapsed < .14:
            depth = round(2 - depth + (2 * depth - 2) * elapsed / .14)
        cap = practice_cap(value, True, depth)
        c.screen.blit(cap, cap.get_rect(center=(x, y)))

        # Both lines stop at their own sockets. An equal reading never closes the gap.
        start, end = (x + direction * 56, y), (x + direction * 257, y)
        color = TRACE[value]
        pg.draw.line(c.screen, EDGE, start, end, 14)
        pg.draw.line(c.screen, color, start, end, 7)
        if .14 <= elapsed < .48:
            moving_bit(c.screen, (start, end), value, (elapsed - .14) / .34, stop=16, size=10)
        pg.draw.circle(c.screen, color, end, 17)
        pg.draw.circle(c.screen, DEEP, end, 10)
        if .48 <= elapsed < .66:
            pg.draw.circle(c.screen, color, end, 19 + round((elapsed - .48) * 56), 3)
        mid = x + direction * 165
        center(c, f"{5 * value} V", (mid, 226), 33, color, True)
        center(c, "High  ·  1" if value else "Low  ·  0", (mid, 315), 25, WHITE)

        action = "Release" if value else "Press"
        draw_choice(c, self.controls[i], self.keys[i], f"{action} {self.pins[i]}",
                    GOLD if value else MINT, contact=self.contacts[i], picture="up" if value else "down")

    def compare(self, c):
        same = self.bits[0] == self.bits[1]
        ink = FOAM if same else GOLD
        center(c, "Same now" if same else "Different", (640, 222), 20, ink, True)
        for y in (263, 281):
            c.box((604, y, 72, 9), ink)
        if not same:
            for i in range(9):
                c.box((655 - 5 * i, 251 + 5 * i, 11, 11), GOLD)
        center(c, "Keep apart", (640, 394), 20, SUN, True)

    def observations(self, c):
        """Mark the two comparisons the player observed, never a safe connection."""
        c.box((142, 447, 995, 3), EDGE)
        center(c, "Try both", (265, 495), 22, WHITE, True)
        for i, pair in enumerate(((1, 0), (0, 1))):
            x = 399 + 376 * i
            active = pair == self.bits
            c.box((x, 464, 350, 65), TILE if active else DEEP, SUN if active else EDGE)
            center(c, f"{self.pins[i]} higher", (x + 81, 496), 25, WHITE)
            if pair in self.seen:
                for j, bit in enumerate(pair):
                    center(c, f"{self.pins[j]} = {bit}", (x + 199 + 98 * j, 496), 24, TRACE[bit])
            else:
                for j in (0, 1):
                    c.box((x + 184 + 98 * j, 494, 31, 5), EDGE)
