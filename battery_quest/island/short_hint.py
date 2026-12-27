"""Compare two isolated button signals or inspect the metal under the board."""

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.common.wiring import hole, strip
from battery_quest.island import button_pair, rail_practice
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.practice_choice import choose, draw_choice
from battery_quest.island.rail_closeup import ColumnDetail, RowDetail, direct_wire
from battery_quest.island.rail_practice import AQUA, METAL
from battery_quest.island.strip_guide import ContactPhoto, StripGuide


FIXED = hole(0, 1, 0)
ENDS = (hole(0, 1, 4), hole(0, 3, 4), hole(0, 1, 5))
CONTROLS = tuple(pg.Rect(799 + 110 * i, 407, 96, 54) for i in range(3))
CORAL = "#ff9477"


def socket(h):
    _, _, col, row = h
    return 316 + 67 * col, 202 + 26 * row + (62 if row >= 5 else 0)


CONTACTS = tuple(pg.Rect(socket(h), (1, 1)).inflate(54, 54) for h in ENDS)


def short_at(game, target):
    """Use the actual two sources caught by Check, even from the far end of a lead."""
    circuit = game.circuit
    if not circuit.short or not circuit.short_drivers or not target or game.marked_case:
        return
    # A pier lab can mark a shared feed whose removal breaks two parallel
    # shorts. Follow that proven repair, even if a later wire closed the first path.
    wire = circuit.fault_wire
    if (repair := game.pier_fix) and repair.recovered and game.marked_wire == repair.wire:
        wire = repair.wire
    if target not in (wire or (circuit.fault_hole,)):
        return
    return ShortPractice(game, target, wire)


class ShortPractice(StripGuide):
    """Keep the original board frozen while the player compares strips."""

    def __init__(self, game, target, wire):
        super().__init__(game, target)
        self.closeup = direct_wire(game, wire, target)
        self.signals = button_pair.comparison(game)
        # A rail can be involved through several leads or another board. The
        # physical strip determines the exercise, not the electrical net.
        self.power_rows = strip(target)[0] == "bus" and not self.signals
        self.row_detail = None
        self.column_detail = None
        if self.power_rows:
            self.fixed, self.ends, self.contacts = rail_practice.markers(target[3])
            if not self.closeup:
                self.row_detail = RowDetail(game, target)
            task = "Which two spots are on a different strip from the star? Tap 1, 2 or 3."
        else:
            self.fixed, self.ends, self.contacts = FIXED, ENDS, CONTACTS
            if not self.signals:
                self.column_detail = ColumnDetail(game, target)
            task = "Tap a hole or press 1, 2 or 3. Can you put the ends on different strips in two ways?"
        self.detail = self.closeup or self.row_detail or self.column_detail
        # Follow only the marked jumper, never an arbitrary path through the short.
        if self.detail and wire and wire in game.wires and target in wire:
            other = wire[1] if target == wire[0] else wire[0]
            diagram = direct_wire(game, wire, other)
            if not diagram:
                diagram = RowDetail(game, other) if strip(other)[0] == "bus" else ColumnDetail(game, other)
            self.other_end = ContactPhoto(game, other, diagram)
            self.other_clue = ("Same wire, other end. Which two rows does it join?" if self.closeup
                               else "Same wire, other end. What else touches this strip?")
        circuit = game.circuit
        a, b = circuit.short_drivers
        self.labels = tuple("−" if pin == "-" else pin for pin in (a, b))
        if {a, b} == {"+", "-"}:
            intro = "A short joins + and − with nothing to limit the current. Let's look under the holes."
        else:
            pair = " and ".join(self.labels)
            intro = f"{pair} are connected. They can send different voltages, so they need separate paths."
        if self.signals:
            intro, task = self.signals.intro, self.signals.task
            self.contacts = self.signals.contacts
        if self.signals and circuit.fault_wire:
            clue = f"Trace the wires from {a} and {b}. Where do their paths meet?"
        elif circuit.nodes[a] != circuit.nodes[b]:
            clue = "The closed switch joins both sides. Where does each side of the switch lead?"
        elif self.column_detail:
            question = "Which wires touch it?" if circuit.fault_wire else "Can two pins meet here without a wire?"
            clue = f"{self.column_detail.span} share one metal strip. {question}"
        elif not circuit.fault_wire:
            clue = "Look at the two pins. Could the metal under the holes join them without a wire?"
        elif self.closeup:
            clue = "Follow the marked wire from + to −. Does it pass through a resistor?"
        else:
            clue = "This long row is one strip. Where do the wires meet?"
        self.lines = intro, task, clue
        self.choice = 0
        self.found = set()
        self.changed = None
        self.origin = self.contacts[0].center

    @property
    def joined(self):
        return strip(self.ends[self.choice]) == strip(self.fixed)

    def event(self, c, page, event):
        if self.signals:
            return page == 1 and self.signals.event(c, event)
        if page != 1 or (index := choose(event, CONTROLS, self.contacts)) is None:
            return False
        self.origin = self.tip(c)
        self.choice = index
        self.changed = c.animation_time
        if not self.joined:
            self.found.add(index)
        c.press(CONTROLS[index].center)
        return True

    def reply(self):
        if self.signals:
            return self.signals.reply()
        if self.power_rows:
            return rail_practice.reply(self.choice, self.found)
        if self.joined:
            return Reaction("Two different holes, one piece of metal. Trace the strip between the ends.", "!")
        result = "A different column has its own strip." if self.choice == 1 else "The metal stops at the center gap."
        if len(self.found) == 2:
            return Reaction(f"{result} You found both ways to separate the wires!")
        return Reaction(f"{result} Where else could you put the gold end?", "?")

    def tip(self, c):
        dest = self.contacts[self.choice].center
        if c.reduced_motion or self.changed is None:
            return dest
        progress = min(1, max(0, (c.animation_time - self.changed) / .3))
        ease = progress * progress * (3 - 2 * progress)
        return tuple(round(a + (b - a) * ease) for a, b in zip(self.origin, dest, strict=True))

    def draw(self, c, page, age):
        self.show_strip(c, page)
        if page != 1:
            self.changed = None
            return False
        if self.signals:
            self.signals.draw(c)
            return True
        c.box((105, 74, 1070, 487), DEEP, MINT)
        c.box((113, 82, 1054, 471), SEA, EDGE)
        c.text("Under the power rows" if self.power_rows else "Under the breadboard", 147, 106, 22, SUN, True)
        c.box((804, 96, 325, 44), DEEP, EDGE)
        for x in (830, 868):
            pg.draw.circle(c.screen, FOAM, (x, 123), 5)
        pg.draw.line(c.screen, WHITE, (830, 123), (862, 106), 4)
        center(c, "Practice  /  Power off", (997, 118), 21)
        c.box((142, 151, 995, 3), EDGE)
        tip = self.tip(c)
        moving = tip != self.contacts[self.choice].center
        self.cutaway(c, tip, moving)
        self.result(c, moving)
        return True

    def cutaway(self, c, tip, moving):
        pg.draw.rect(c.screen, "#948f81", (142, 171, 608, 356), border_radius=11)
        pg.draw.rect(c.screen, "#f2efe3", (142, 171, 608, 349), border_radius=11)
        c.box((151, 173, 590, 4), WHITE)
        active = strip(self.ends[self.choice]) if not moving else None
        if self.power_rows:
            rail_practice.cutaway(c, active, self.fixed)
        else:
            self.columns(c, tip, active)
        for i, rect in enumerate(self.contacts):
            selected = not moving and self.choice == i
            if rect.collidepoint(c.pointer) or CONTROLS[i].collidepoint(c.pointer):
                pg.draw.circle(c.screen, INK, rect.center, 28)
                pg.draw.circle(c.screen, AQUA, rect.center, 26)
            pg.draw.circle(c.screen, INK, rect.center, 23)
            pg.draw.circle(c.screen, GOLD if selected else WHITE, rect.center, 19)
            center(c, i + 1, rect.center, 24 if self.power_rows else 20, INK, True)
        if moving:
            pg.draw.circle(c.screen, INK, tip, 11)
            pg.draw.circle(c.screen, GOLD, tip, 7)

    def columns(self, c, tip, active):
        c.box((151, 331, 590, 40), "#cfcabc")
        c.box((151, 331, 590, 5), "#aba798")
        c.box((151, 370, 590, 4), WHITE)
        center(c, "GAP", (208, 352), 18, INK, True)
        for col in range(5):
            for first in (0, 5):
                top = hole(0, col, first)
                x, y = socket(top)
                metal = AQUA if top == FIXED else METAL
                if strip(top) == active:
                    metal = CORAL if self.joined else GOLD
                c.box((x - 14, y - 14, 29, 133), "#86745c")
                c.box((x - 12, y - 12, 25, 129), metal)
                c.box((x - 12, y - 12, 3, 129), "#ffebb8")
                for j in range(5):
                    cy = y + j * 26
                    c.box((x - 8, cy - 8, 17, 18), "#ffeabe")
                    c.box((x - 8, cy - 8, 17, 15), "#796444")
                    c.box((x - 6, cy - 6, 13, 12), INK)
        left, right = (207, 202), (687, 351)
        fixed = socket(FIXED)
        for color, path in ((AQUA, (left, fixed)), (GOLD, (right, (tip[0], right[1]), tip))):
            for width, ink in ((15, INK), (9, color)):
                pg.draw.lines(c.screen, ink, False, path, width)
                for p in path[1:-1]:
                    pg.draw.circle(c.screen, ink, p, width // 2)
            pg.draw.line(c.screen, "#fff3c8" if color == GOLD else "#caffff",
                         (path[0][0], path[0][1] - 3), (path[1][0], path[1][1] - 3), 2)
        for label, pos, color in zip(self.labels, (left, right), (AQUA, GOLD), strict=True):
            x, y = pos
            c.box((x - 39, y - 23, 78, 46), INK)
            c.box((x - 35, y - 19, 70, 38), color)
            c.box((x - 35, y - 19, 70, 4), WHITE)
            center(c, label, pos, 27, INK)
        pg.draw.circle(c.screen, INK, fixed, 13)
        pg.draw.circle(c.screen, AQUA, fixed, 8)

    def result(self, c, moving):
        c.box((771, 171, 366, 356), DEEP, EDGE)
        if moving:
            status, color = "Moving", FOAM
        elif self.joined:
            status, color = ("Same strip", AQUA) if self.power_rows else ("Joined", CORAL)
        else:
            status, color = "Separate", MINT
        center(c, status, (954, 212), 23, color, True)
        if self.power_rows:
            rail_practice.star(c, (836, 268))
            pg.draw.circle(c.screen, GOLD, (1072, 268), 24)
            center(c, self.choice + 1, (1072, 268), 22, INK, True)
        else:
            for x, ink, label in zip((836, 1072), (AQUA, GOLD), self.labels, strict=True):
                pg.draw.circle(c.screen, ink, (x, 268), 24)
                center(c, label, (x, 268), 22, INK)
        if not moving:
            if self.joined:
                c.box((860, 264, 189, 9), color)
            else:
                for x in (860, 976):
                    c.box((x, 264, 73, 9), color)
            reasons = ("One long row", "Two long rows", "Five-hole strip") if self.power_rows else (
                "One metal strip", "Different columns", "Across the gap")
            center(c, reasons[self.choice], (954, 322), 24, WHITE)
        c.box((796, 348, 316, 2), EDGE)
        center(c, "Move the gold dot" if self.power_rows else "Move the gold end", (954, 378), 24, SUN)
        for i, rect in enumerate(CONTROLS):
            active = i == self.choice
            draw_choice(c, rect, i + 1, "", GOLD if active else TILE, contact=self.contacts[i])
            if i in self.found and not (active and moving):
                x, y = rect.right - 10, rect.top + 6
                pg.draw.circle(c.screen, INK, (x, y), 14)
                pg.draw.circle(c.screen, MINT, (x, y), 11)
                pg.draw.lines(c.screen, INK, False, ((x - 6, y), (x - 2, y + 4), (x + 6, y - 5)), 3)
        noun = "spots" if self.power_rows else "ways"
        center(c, f"{len(self.found)} / 2 {noun} found", (954, 495), 24, MINT if len(self.found) == 2 else FOAM)
