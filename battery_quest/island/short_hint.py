"""A power-off cutaway of the metal that joins five breadboard holes."""

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.common.wiring import hole, strip
from battery_quest.island import island_board as board
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.practice_choice import choose


FIXED = hole(0, 1, 0)
ENDS = (hole(0, 1, 4), hole(0, 3, 4), hole(0, 1, 5))
CONTROLS = tuple(pg.Rect(799 + 110 * i, 407, 96, 54) for i in range(3))
CORAL = "#ff9477"
AQUA = "#42cecc"
METAL = "#c4a87c"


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
    return ShortPractice(game, target)


class ShortPractice:
    """Keep the original board frozen while the player tries an isolated jumper."""

    def __init__(self, game, target):
        circuit = game.circuit
        a, b = circuit.short_drivers
        self.labels = tuple("−" if pin == "-" else pin for pin in (a, b))
        if {a, b} == {"+", "-"}:
            intro = "A short joins + and − with nothing to limit the current. Let's look under the holes."
        else:
            pair = " and ".join(self.labels)
            intro = f"{pair} are connected. They can send different voltages, so they need separate paths."
        group = strip(target)
        if circuit.nodes[a] != circuit.nodes[b]:
            clue = "The closed switch joins both sides. Where does each side of the switch lead?"
        elif not circuit.fault_wire:
            clue = "Look at the two pins. Could the metal under the holes join them without a wire?"
        elif group[0] == "bus":
            clue = "This long row shares one metal strip. Follow its wires. Where do the two paths meet?"
        else:
            clue = "Back at the marker, which wires share this strip? Follow them to see where they lead."
        self.lines = (
            intro,
            "Tap a hole or press 1, 2 or 3. Can you put the ends on different strips in two ways?",
            clue,
        )
        # Remember the frozen camera so the window can project these holes
        # into either the Wide or Docked layout.
        self.neighbors = []
        self.rings = []
        for _, _, col, row in board.CONTACTS:
            h = hole(game.page, col, row)
            if h != target and strip(h) == group and game.view.crop.collidepoint(board.point(h)):
                self.neighbors.append(game.view.screen(board.point(h)))
        self.choice = 0
        self.found = set()
        self.changed = None
        self.origin = socket(ENDS[0])

    @property
    def joined(self):
        return strip(ENDS[self.choice]) == strip(FIXED)

    def event(self, c, page, event):
        if page != 1 or (index := choose(event, CONTROLS, CONTACTS)) is None:
            return False
        self.origin = self.tip(c)
        self.choice = index
        self.changed = c.animation_time
        if not self.joined:
            self.found.add(index)
        c.press(CONTROLS[index].center)
        return True

    def reply(self):
        if self.joined:
            return Reaction("Two different holes, one piece of metal. Trace the strip between the ends.", "!")
        result = "A different column has its own strip." if self.choice == 1 else "The metal stops at the center gap."
        if len(self.found) == 2:
            return Reaction(f"{result} You found both ways to separate the wires!")
        return Reaction(f"{result} Where else could you put the gold end?", "?")

    def tip(self, c):
        dest = socket(ENDS[self.choice])
        if c.reduced_motion or self.changed is None:
            return dest
        progress = min(1, max(0, (c.animation_time - self.changed) / .3))
        ease = progress * progress * (3 - 2 * progress)
        return tuple(round(a + (b - a) * ease) for a, b in zip(self.origin, dest, strict=True))

    def reserve_strip(self, clearance):
        """Keep the guide clear of exposed holes on the actual, possibly zoomed strip."""
        bounds = clearance.bounds
        radius = max(6, round(clearance.radius * .64))
        self.rings.clear()
        for x, y in self.neighbors:
            pos = (bounds.x + round((x - board.BOARD.x) * bounds.w / board.BOARD.w),
                   bounds.y + round((y - board.BOARD.y) * bounds.h / board.BOARD.h))
            area = pg.Rect(pos, (1, 1)).inflate(2 * radius + 4, 2 * radius + 4)
            if (bounds.contains(area) and area.collidelist(clearance.occupied) < 0
                    and area.collidelist(clearance.traces) < 0):
                self.rings.append(area)
        return clearance._replace(traces=clearance.traces + tuple(self.rings))

    def draw(self, c, page, age):
        if page == 2:
            for ring in self.rings:
                radius = ring.w // 2
                pg.draw.circle(c.screen, DEEP, ring.center, radius, 5)
                pg.draw.circle(c.screen, MINT, ring.center, radius - 2, 3)
        if page != 1:
            self.changed = None
            return False
        c.box((105, 74, 1070, 487), DEEP, MINT)
        c.box((113, 82, 1054, 471), SEA, EDGE)
        c.text("Under the breadboard", 147, 106, 22, SUN, True)
        c.box((804, 96, 325, 44), DEEP, EDGE)
        for x in (830, 868):
            pg.draw.circle(c.screen, FOAM, (x, 123), 5)
        pg.draw.line(c.screen, WHITE, (830, 123), (862, 106), 4)
        center(c, "Practice  /  Power off", (997, 118), 21)
        c.box((142, 151, 995, 3), EDGE)
        tip = self.tip(c)
        moving = tip != socket(ENDS[self.choice])
        self.cutaway(c, tip, moving)
        self.result(c, moving)
        return True

    def cutaway(self, c, tip, moving):
        pg.draw.rect(c.screen, "#948f81", (142, 171, 608, 356), border_radius=11)
        pg.draw.rect(c.screen, "#f2efe3", (142, 171, 608, 349), border_radius=11)
        c.box((151, 173, 590, 4), WHITE)
        c.box((151, 331, 590, 40), "#cfcabc")
        c.box((151, 331, 590, 5), "#aba798")
        c.box((151, 370, 590, 4), WHITE)
        center(c, "GAP", (208, 352), 18, INK, True)
        active = strip(ENDS[self.choice]) if not moving else None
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
        for i, rect in enumerate(CONTACTS):
            selected = not moving and self.choice == i
            if rect.collidepoint(c.pointer) or CONTROLS[i].collidepoint(c.pointer):
                pg.draw.circle(c.screen, INK, rect.center, 28)
                pg.draw.circle(c.screen, AQUA, rect.center, 26)
            pg.draw.circle(c.screen, INK, rect.center, 23)
            pg.draw.circle(c.screen, GOLD if selected else WHITE, rect.center, 19)
            center(c, i + 1, rect.center, 20, INK, True)
        if moving:
            pg.draw.circle(c.screen, INK, tip, 11)
            pg.draw.circle(c.screen, GOLD, tip, 7)

    def result(self, c, moving):
        c.box((771, 171, 366, 356), DEEP, EDGE)
        color = FOAM if moving else CORAL if self.joined else MINT
        status = "Moving" if moving else "Joined" if self.joined else "Separate"
        center(c, status, (954, 212), 23, color, True)
        for x, ink, label in zip((836, 1072), (AQUA, GOLD), self.labels, strict=True):
            pg.draw.circle(c.screen, ink, (x, 268), 24)
            center(c, label, (x, 268), 22, INK)
        if not moving:
            if self.joined:
                c.box((860, 264, 189, 9), color)
            else:
                for x in (860, 976):
                    c.box((x, 264, 73, 9), color)
            reason = ("One metal strip", "Different columns", "Across the gap")[self.choice]
            center(c, reason, (954, 322), 22, WHITE)
        c.box((796, 348, 316, 2), EDGE)
        center(c, "Move the gold end", (954, 378), 22, SUN)
        for i, rect in enumerate(CONTROLS):
            active = i == self.choice
            hot = rect.collidepoint(c.pointer) or CONTACTS[i].collidepoint(c.pointer)
            c.game_button(rect, str(i + 1), None, GOLD if active else TILE, INK if active else WHITE,
                          primary=True, hot=hot)
            if i in self.found and not (active and moving):
                x, y = rect.right - 10, rect.top + 6
                pg.draw.circle(c.screen, INK, (x, y), 14)
                pg.draw.circle(c.screen, MINT, (x, y), 11)
                pg.draw.lines(c.screen, INK, False, ((x - 6, y), (x - 2, y + 4), (x + 6, y - 5)), 3)
        center(c, f"{len(self.found)} / 2 ways found", (954, 495), 21, MINT if len(self.found) == 2 else FOAM)
