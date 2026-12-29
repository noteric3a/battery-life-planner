"""A two-strip wiring exercise for the Controls screen. No access to the player's circuit."""

from functools import partial
from math import sin

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.common.wiring import TOP_MINUS, TOP_PLUS, hole, strip
from battery_quest.island import island_board as board, spare_holes as spare
from battery_quest.island.fixtures import capture_frame
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_levels import diode, resistor
from battery_quest.island.island_parts import draw_live_part
from battery_quest.island.island_pulse import pulse

PANEL = pg.Rect(110, 207, 470, 383)
REPAIR_BOARD = pg.Rect(PANEL.x, PANEL.y, PANEL.w - 15, PANEL.h)
ACTION = pg.Rect(110, 598, 288, 40)
RESET = pg.Rect(406, 598, 174, 40)
LEFT = pg.Rect(110, 598, 182, 40)
MIDDLE = pg.Rect(300, 598, 154, 40)
RIGHT = pg.Rect(462, 598, 118, 40)
R1, R2 = hole(0, 3, 2), hole(0, 7, 2)
A, K = hole(0, 7, 7), hole(0, 11, 7)
PADS = tuple(hole(0, 7, row) for row in range(10))
WIRE = "#198d74"


def practice_action(lesson, c, back, finished):
    """The same button advances the lesson, then takes the player back to the board."""
    if finished != bool(lesson.end) or getattr(lesson, "repair", None):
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


def pad_at(pos, pads=PADS):
    if not PANEL.collidepoint(pos):
        return None
    cursor = pg.Vector2(pos)
    return next((h for h in pads if cursor.distance_squared_to(point(h)) <= 13**2), None)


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


def repair_wire(a, b):
    """Route between the socket centers, leaving neighboring holes selectable."""
    x, y = point(a)
    u, v = point(b)
    dx = 12 if x <= u else -12
    if x == u:
        return ((x, y), (x + dx, y), (u + dx, v), (u, v))
    gap = (point(PADS[4])[1] + point(PADS[5])[1]) // 2
    mid = gap
    if max(y, v) < gap:
        mid = max(y, v) + 12
    elif min(y, v) > gap:
        mid = min(y, v) - 12
    return ((x, y), (x + dx, y), (x + dx, mid), (u - dx, mid), (u - dx, v), (u, v))


def lock_pad(c, h, label, repair):
    """Place a tiny padlock toward the part, clear of the next empty hole."""
    x, y = point(h)
    anode = repair.layout.lamp[0]
    if h in repair.layout.lamp:
        board.draw_led_pad(c.screen, (x, y), label, h == anode,
                           board.LED_PLUS if h == anode else board.LED_MINUS)
    else:
        pg.draw.circle(c.screen, DEEP, (x, y), 12)
        pg.draw.circle(c.screen, "#9fdef7", (x, y), 10)
        center(c, label, (x, y), 14, INK)
    x += 18 if h in (repair.layout.resistor[0], anode) else -18
    pg.draw.rect(c.screen, DEEP, (x - 5, y - 8, 10, 9), 2, border_radius=3)
    c.box((x - 7, y - 2, 15, 12), DEEP)
    c.box((x - 5, y, 11, 8), GOLD)
    c.box((x, y + 2, 2, 4), DEEP)


def supply_labels(c):
    for row, ink, text in ((TOP_PLUS, "#ad3734", "+ 5 V"), (TOP_MINUS, "#226492", "− 0 V")):
        y = point(hole(0, 1, row))[1]
        c.box((116, y - 10, 65, 21), ink)
        center(c, text, (149, y), 15)


class WirePractice:
    """Let either terminal or a free hole in its strip complete the same series loop."""

    def __init__(self, modules):
        self.lamp = next((m for m in modules if m.led), diode)
        self.labels = {R1: "R1", R2: "R2", A: self.lamp.pins[0], K: self.lamp.pins[1]}
        self.start = self.end = self.aim = self.miss = None
        self.repair = self.pointer = None
        self.changed = -1
        self.back_ready = 0

    @property
    def other(self):
        return A if not self.start or strip(self.start) == strip(R2) else R2

    def reset(self, c):
        if self.repair:
            return
        c.press(RESET.center)
        self.start = self.end = self.aim = self.miss = None
        self.changed = c.animation_time
        self.back_ready = 0

    def transfer(self, c, *, keyboard=False):
        if self.end and not self.repair and (keyboard or c.animation_time >= self.back_ready):
            self.aim = None
            self.repair = spare.Repair(self.lamp)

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
        if self.repair:
            return self.repair_key(c, key)
        if key == pg.K_r:
            self.reset(c)
            return True
        if self.end and key == pg.K_t:
            c.press(MIDDLE.center)
            self.transfer(c, keyboard=True)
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
            mod = getattr(event, "mod", 0) & (pg.KMOD_ALT | pg.KMOD_CTRL | pg.KMOD_GUI | pg.KMOD_SHIFT)
            if getattr(event, "repeat", False) and not (self.repair and event.key in spare.DIRECTION):
                return event.key in (pg.K_RETURN, pg.K_KP_ENTER)
            if mod and not (self.repair and event.key == pg.K_z and not mod & ~pg.KMOD_CTRL):
                return event.key in (pg.K_RETURN, pg.K_KP_ENTER)
            return self.key(c, event.key)
        if event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN):
            if self.repair and self.pointer != event.pos:
                self.repair.hover = pad_at(event.pos, spare.PADS)
                if self.repair.hover:
                    self.repair.aim = None
            self.pointer = event.pos
        if event.type == pg.MOUSEBUTTONDOWN and PANEL.collidepoint(event.pos):
            if self.repair:
                if event.button == 3:
                    self.repair.undo()
                elif event.button == 1:
                    c.press(event.pos)
                    self.repair.aim = None
                    self.repair.choose(pad_at(event.pos, spare.PADS), c.animation_time)
            elif event.button == 3:
                self.reset(c)
            elif event.button == 1 and not self.end:
                c.press(event.pos)
                self.aim = None
                self.pick(c, pad_at(event.pos), event.pos)
            return True
        return False

    def repair_key(self, c, key):
        p = self.repair
        if key == pg.K_r:
            c.press(RIGHT.center)
            p.reset()
        elif key in (pg.K_BACKSPACE, pg.K_z):
            c.press(MIDDLE.center)
            p.undo()
        elif key in (pg.K_RETURN, pg.K_KP_ENTER) and not p.lit:
            c.press(LEFT.center)
            p.enter(c.animation_time)
        elif key in spare.DIRECTION or key in (pg.K_w, pg.K_TAB):
            if not p.end:
                p.move(key)
        else:
            return False
        return True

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
        if self.repair:
            self.draw_repair(c, back)
            return
        age = 1 if c.reduced_motion else c.animation_time - self.changed
        c.box((110, 139, 470, 68), DEEP, EDGE)
        c.text("Lamp lit!" if self.end else "Light the lamp", 123, 150, 17, MINT if self.end else SUN, True)
        c.text("Practice only", 451, 149, 16, FOAM)
        c.text(self.instruction(), 123, 177, 16, "#ffb69b" if self.miss else WHITE)
        c.screen.blit(board.plastic(), PANEL, (0, 0, *PANEL.size))
        self.draw_loop(c, pointer, age)
        action = partial(practice_action, self, c, back, bool(self.end))
        if self.end:
            c.button(LEFT, "Back [Enter]", action, MINT, INK, picture="back")
            c.button(MIDDLE, "Repair [T]", partial(self.transfer, c), GOLD, INK)
            c.button(RIGHT, "Again [R]", partial(self.reset, c), picture="replay")
        else:
            c.button(ACTION, self.action()[0], action, GOLD, INK, picture="aim")
            c.button(RESET, "Reset [R]", partial(self.reset, c), picture="replay")

    def draw_loop(self, c, pointer, age):
        red = board.arch(point(hole(0, 2, TOP_PLUS)), point(R1))
        blue = board.arch(point(K), point(hole(0, 13, TOP_MINUS)))
        lead(c, red, "#d94337")
        lead(c, blue, "#2076be")
        supply_labels(c)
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
            if pin in (A, K):
                board.draw_led_pad(c.screen, pos, label, pin == A, board.LED_PLUS if pin == A else board.LED_MINUS)
                continue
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

    def draw_repair(self, c, back):
        p = self.repair
        c.box((110, 139, 470, 68), DEEP, EDGE)
        c.text("Lamp on!" if p.lit else "Relight the lamp", 123, 150, 16, MINT if p.lit else SUN, True)
        c.text("Practice only", 451, 149, 16, FOAM)
        c.text(p.note(), 123, 177, 17, "#ffa58c" if p.warning or p.end and not p.lit else WHITE)
        self.draw_repair_board(c, p)
        label = p.action()

        def act():
            if label == p.action():
                if p.lit:
                    back()
                else:
                    p.enter(c.animation_time)

        c.button(LEFT, label, act, MINT if p.lit else GOLD, INK)
        c.button(MIDDLE, "Undo [Z]" if p.end else "Cancel [Z]", p.undo, muted=not p.start)
        c.button(RIGHT, "Again [R]", p.reset, picture="replay")

    @staticmethod
    def draw_repair_board(c, p, *, reveal_strip=False):
        """Draw the actual fixture with both plugs positioned at their contact centers."""
        age = 1 if c.reduced_motion else c.animation_time - p.changed
        # Stop before the partial sixteenth column. Every visible square is addressable.
        c.screen.blit(board.plastic(), REPAIR_BOARD, (0, 0, *REPAIR_BOARD.size))
        focus = p.aim or p.hover
        if reveal_strip and focus:
            _, _, column, row = focus
            row -= row % 5
            x, y = point(hole(0, column, row))
            bottom = point(hole(0, column, row + 4))[1]
            pg.draw.rect(c.screen, "#197057", (x - 12, y - 12, 24, bottom - y + 24), 3, border_radius=8)
        for (a, b), color in zip(p.layout.wires, ("#d94337", "#2076be"), strict=True):
            lead(c, repair_wire(a, b), color)
        supply_labels(c)
        if p.end:
            path = repair_wire(p.start, p.end)
            lead(c, path, WIRE if p.lit else "#d66834")
            if p.lit:
                if strip(p.start) != strip(p.layout.resistor[1]):
                    path = path[::-1]
                pulse(c.screen, path, (age % 1.45) / 1.2, steady=c.reduced_motion, radius=4)
        elif p.start:
            if focus and focus != p.start and focus not in p.occupied:
                board.draw_dashes(c.screen, repair_wire(p.start, focus), WIRE, min(1, age / .16))
            pg.draw.circle(c.screen, DEEP, point(p.start), 9)
            pg.draw.circle(c.screen, MINT, point(p.start), 6)
        for (left, right), part in ((p.layout.resistor, resistor), (p.layout.lamp, p.lamp)):
            pg.draw.line(c.screen, "#475560", point(left), point(right), 6)
            pg.draw.line(c.screen, "#d2e4eb", point(left), point(right), 2)
            x, y = point(left)
            lit = p.lit and part.led
            draw_live_part(c, part, (x + 50, y), (lit, capture_frame(age) if lit else 0))
            lock_pad(c, left, part.pins[0], p)
            lock_pad(c, right, part.pins[1], p)
        if p.end:
            for plug in (p.start, p.end):
                pg.draw.circle(c.screen, MINT if p.lit else "#d66834", point(plug), 10, 2)
        if focus and (not p.end or focus in (p.start, p.end)):
            WirePractice.mark(c, point(focus), "#ff7665" if focus in p.occupied else GOLD, 13)

    @staticmethod
    def mark(c, pos, color, radius):
        x, y = pos
        for dx in (-1, 1):
            for dy in (-1, 1):
                a, b = x + radius * dx, y + radius * dy
                corner = [(a - 7 * dx, b), (a, b), (a, b - 7 * dy)]
                pg.draw.lines(c.screen, DEEP, False, corner, 6)
                pg.draw.lines(c.screen, color, False, corner, 3)
