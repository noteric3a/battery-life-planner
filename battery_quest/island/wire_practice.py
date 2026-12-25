"""A two-strip wiring exercise for the Controls screen. No access to the player's circuit."""

from functools import partial
from math import sin

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.common.wiring import TOP_MINUS, TOP_PLUS, hole, strip
from battery_quest.island import island_board as board
from battery_quest.island.fixtures import capture_frame
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_levels import diode, resistor
from battery_quest.island.island_parts import draw_live_part
from battery_quest.island.island_pulse import pulse

PANEL = pg.Rect(110, 207, 470, 383)
ACTION = pg.Rect(110, 598, 288, 40)
RESET = pg.Rect(406, 598, 174, 40)
R1, R2 = hole(0, 3, 2), hole(0, 7, 2)
A, K = hole(0, 7, 7), hole(0, 11, 7)
PADS = tuple(hole(0, 7, row) for row in range(10))
WIRE = "#198d74"


def practice_action(lesson, c, back, finished):
    """The same button advances the lesson, then takes the player back to the board."""
    if finished != bool(lesson.end):
        # A click may arrive after Reset or Connect but before the next draw.
        return
    if finished:
        if c.animation_time >= lesson.back_ready:
            back()
        return
    lesson.button_step(c)
    if lesson.end:
        # Let the final press finish before a second tap can dismiss its result.
        # Esc, Enter, the header and results reached directly on the board stay immediate.
        lesson.back_ready = c.animation_time + .24


def point(h):
    """The illustrated board is a crop of the real play surface at native scale."""
    x, y = board.point(h)
    return x - board.BOARD.x + PANEL.x, y - board.BOARD.y + PANEL.y


def pad_at(pos):
    if not PANEL.collidepoint(pos):
        return None
    return next((h for h in PADS if pg.Vector2(pos).distance_squared_to(point(h)) <= 13**2), None)


def jumper(a, b):
    """Curve away from the pin labels, even on a wire plugged into the outermost rows."""
    top, bottom = sorted((a, b), key=lambda h: h[3])
    x, y = point(top)
    end = point(bottom)[1]
    mid = (point(PADS[4])[1] + point(PADS[5])[1]) // 2
    return ((x, y), (x + 37, y), (x + 37, mid), (x - 37, mid), (x - 37, end), (x, end))


def lead(c, path, ink):
    pg.draw.lines(c.screen, DEEP, False, path, 8)
    pg.draw.lines(c.screen, ink, False, path, 5)
    for p in (path[0], path[-1]):
        pg.draw.circle(c.screen, DEEP, p, 7)
        pg.draw.circle(c.screen, ink, p, 5)


class WirePractice:
    """Let either terminal or a free hole in its strip complete the same series loop."""

    def __init__(self, modules):
        self.lamp = next((m for m in modules if m.led), diode)
        self.labels = {R1: "R1", R2: "R2", A: self.lamp.pins[0], K: self.lamp.pins[1]}
        self.start = self.end = self.aim = self.miss = None
        self.changed = -1
        self.back_ready = 0

    @property
    def other(self):
        return A if not self.start or strip(self.start) == strip(R2) else R2

    def reset(self, c):
        c.press(RESET.center)
        self.start = self.end = self.aim = self.miss = None
        self.changed = c.animation_time
        self.back_ready = 0

    def pick(self, c, h, pos):
        self.changed = c.animation_time
        self.miss = None
        if not h or self.start and strip(h) == strip(self.start):
            self.miss = pos
        elif self.start:
            self.end = h
        else:
            self.start = h

    def key(self, c, key):
        """Resolve the next action now, even before another frame has been drawn."""
        if key == pg.K_r:
            self.reset(c)
            return True
        if self.end:
            return False
        if key in (pg.K_RETURN, pg.K_KP_ENTER) and self.aim:
            c.press(ACTION.center)
            self.pick(c, self.aim, point(self.aim))
            return True
        if key not in (pg.K_w, pg.K_TAB, pg.K_UP, pg.K_DOWN):
            return False
        self.changed = c.animation_time
        self.miss = None
        c.press(ACTION.center)
        if not self.aim or key == pg.K_w:
            self.aim = self.other if self.start else R2
        elif key == pg.K_TAB:
            self.aim = A if strip(self.aim) == strip(R2) else R2
        else:
            self.aim = PADS[max(0, min(9, self.aim[3] + (1 if key == pg.K_DOWN else -1)))]
        return True

    def event(self, c, event):
        """Consume practice input only. Esc and the regular Back key still leave Controls."""
        if event.type == pg.KEYDOWN:
            if getattr(event, "repeat", False) or getattr(event, "mod", 0) & (
                pg.KMOD_ALT | pg.KMOD_CTRL | pg.KMOD_GUI | pg.KMOD_SHIFT
            ):
                return event.key in (pg.K_RETURN, pg.K_KP_ENTER)
            return self.key(c, event.key)
        if event.type == pg.MOUSEBUTTONDOWN and PANEL.collidepoint(event.pos):
            if event.button == 3:
                self.reset(c)
            elif event.button == 1 and not self.end:
                c.press(event.pos)
                self.aim = None
                self.pick(c, pad_at(event.pos), event.pos)
            return True
        return False

    def instruction(self):
        if self.end:
            return "The wire crosses the gap. Current lights the lamp."
        if self.miss:
            if pad_at(self.miss):
                return "Same strip. Cross the gap to reach the other pin."
            return "Use a marked hole in column 8 on either side."
        if not self.start:
            return ("Move with Up or Down. Enter picks a hole." if self.aim else
                    f"Join R2 to {self.labels[A]}. Start on either marked strip.")
        name = self.labels[self.other]
        if self.aim:
            if strip(self.aim) == strip(self.other):
                return "Press Enter to connect the two strips."
            return f"Press Tab to aim at {name} across the center gap."
        return f"Click {name} or a hole in its strip to finish the wire."

    def action(self):
        if not self.aim:
            return "Aim at a pin [W]", pg.K_w
        if self.start and strip(self.start) == strip(self.aim):
            return f"Find {self.labels[self.other]} [Tab]", pg.K_TAB
        return ("Connect [Enter]" if self.start else "Start wire [Enter]"), pg.K_RETURN

    def button_step(self, c):
        self.key(c, self.action()[1])

    def draw(self, c, pointer, back):
        age = 1 if c.reduced_motion else c.animation_time - self.changed
        c.box((110, 139, 470, 68), DEEP, EDGE)
        c.text("Lamp lit!" if self.end else "Light the lamp", 123, 150, 17, MINT if self.end else SUN, True)
        c.text("Practice only", 451, 149, 16, FOAM)
        c.text(self.instruction(), 123, 177, 16, "#ffb69b" if self.miss else WHITE)
        c.screen.blit(board.plastic(), PANEL, (0, 0, *PANEL.size))
        self.draw_loop(c, pointer, age)
        action = partial(practice_action, self, c, back, bool(self.end))
        if self.end:
            c.button(ACTION, "Back to board [Enter]", action, MINT, INK, picture="back")
        else:
            c.button(ACTION, self.action()[0], action, GOLD, INK, picture="aim")
        c.button(RESET, "Again [R]" if self.end else "Reset [R]", partial(self.reset, c), picture="replay")

    def draw_loop(self, c, pointer, age):
        red = board.arch(point(hole(0, 2, TOP_PLUS)), point(R1))
        blue = board.arch(point(K), point(hole(0, 13, TOP_MINUS)))
        lead(c, red, "#d94337")
        lead(c, blue, "#2076be")
        for row, ink, text in ((TOP_PLUS, "#ad3734", "+ 5 V"), (TOP_MINUS, "#226492", "− 0 V")):
            y = point(hole(0, 1, row))[1]
            c.box((116, y - 10, 65, 21), ink)
            center(c, text, (149, y), 15)
        for row, ink, label in ((4, "#146952", "a–e linked"), (5, "#20628b", "f–j linked")):
            x, y = point(PADS[row])
            pg.draw.line(c.screen, ink, (295, y), (x - 17, y), 2)
            c.box((179, y - 14, 118, 29), ink)
            center(c, label, (238, y), 16)
        center(c, "Center gap", (237, 439), 16, INK, True)
        c.box((291, 298, 64, 26), SEA)
        center(c, "330 Ω", (322, 311), 15)

        for h in (self.start, self.end):
            if h:
                pin = R2 if strip(h) == strip(R2) else A
                if pin != h:
                    pg.draw.line(c.screen, "#71cdb6", point(pin), point(h), 12)
        for h in PADS:
            pg.draw.circle(c.screen, "#197057" if h[3] < 5 else "#226492", point(h), 10, 3)
        target = self.aim or pad_at(pointer)
        if self.end:
            path = jumper(self.start, self.end)
            lead(c, path, WIRE)
        elif self.start:
            tip = target if target and strip(target) == strip(self.other) else self.other
            path = jumper(self.start, tip)
            board.draw_dashes(c.screen, path, WIRE, min(1, age / .23))

        for left, right, part in ((R1, R2, resistor), (A, K, self.lamp)):
            pg.draw.line(c.screen, "#475560", point(left), point(right), 6)
            pg.draw.line(c.screen, "#d2e4eb", point(left), point(right), 2)
            x, y = point(left)
            lit = bool(self.end and part.led)
            draw_live_part(c, part, (x + 50, y), (lit, capture_frame(age) if lit else 0))
        if self.end:
            # Current always flows through the resistor first, in either wiring order.
            if c.reduced_motion:
                pulse(c.screen, path[1:3], 0, steady=True)
            else:
                trace = (*red, point(R2), *path, point(A), *blue)
                pulse(c.screen, trace, (age % 2.4) / 2.1, radius=5)
        for pin, label in self.labels.items():
            pos = point(pin)
            pg.draw.circle(c.screen, DEEP, pos, 13)
            pg.draw.circle(c.screen, "#9fdef7", pos, 11)
            center(c, label, pos, 14, INK)
        if not self.end:
            if self.start:
                self.mark(c, point(self.start), MINT, 15)
            same_strip = target and self.start and strip(target) == strip(self.start)
            if not self.aim and (not target or same_strip):
                target = self.other if self.start else R2
            size = 17 if c.reduced_motion else 17 + round(2 * sin(c.animation_time * 6))
            x, y = point(target)
            marker = round(c.menu.slide(c, "practice hole", y))
            self.mark(c, (x, marker), GOLD, size)
            if self.miss:
                x, y = self.miss
                offset = round(4 * sin(age * 60)) if age < .28 else 0
                self.mark(c, (x + offset, y), "#ff735d", 12)

    @staticmethod
    def mark(c, pos, color, radius):
        x, y = pos
        for dx in (-1, 1):
            for dy in (-1, 1):
                a, b = x + radius * dx, y + radius * dy
                corner = [(a - 7 * dx, b), (a, b), (a, b - 7 * dy)]
                pg.draw.lines(c.screen, DEEP, False, corner, 6)
                pg.draw.lines(c.screen, color, False, corner, 3)
