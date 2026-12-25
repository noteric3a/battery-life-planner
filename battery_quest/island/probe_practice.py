"""A separate, unscored hand meter on the Controls screen."""

from functools import partial

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.common.wiring import TOP_MINUS, TOP_PLUS, hole
from battery_quest.island import island_board as board
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, wrap
from battery_quest.island.island_circuit import Circuit, pin_holes
from battery_quest.island.island_levels import Lesson
from battery_quest.island.island_meter import Probe, difference, lead_voltages, tip_to_ground
from battery_quest.island.probe_motion import ProbeTravel, TIP_COLORS
from battery_quest.island.wire_practice import ACTION, RESET, WirePractice, practice_action


SURFACE = pg.Rect(110, 255, 470, 223)
INSET = 8
MOVE = (pg.Rect(110, 486, 151, 40), pg.Rect(265, 486, 151, 40))
SWAP = pg.Rect(420, 486, 160, 40)
ROWS = tuple(pg.Rect(620, 193 + 102 * i, 536, 94) for i in range(4))
HIGH, LOW = hole(0, 4, TOP_PLUS), hole(0, 12, TOP_MINUS)
SPARE, GROUND = hole(0, 8, 2), hole(0, 4, TOP_MINUS)
EXAMPLES = (
    ((HIGH, LOW), 5, "Place both tips", "Put red on +5 V and black on 0 V. Red is five volts higher."),
    ((LOW, HIGH), -5, "Swap the tips", "Now red is lower than black. The same two contacts give a negative reading."),
    ((LOW, SPARE), None, "Try a free strip", "A tip on a free strip has no path to a supply. OPEN means the voltage is unknown."),
    ((LOW, GROUND), 0, "Use the same rail", "Two holes on one rail have the same voltage. Their difference is zero."),
)
ENTER = (pg.K_RETURN, pg.K_KP_ENTER)
ARROWS = (pg.K_UP, pg.K_DOWN, pg.K_LEFT, pg.K_RIGHT)


def point(h):
    x, y = board.point(h)
    return x - board.BOARD.x + SURFACE.x - INSET, y - board.BOARD.y + SURFACE.y


PADS = tuple(h for h in board.CONTACTS if SURFACE.collidepoint(point(h)))


def pad_at(pos):
    return next((h for h in PADS if pg.Vector2(pos).distance_squared_to(point(h)) <= 12**2), None)


def reading(value):
    return "OPEN" if value is None else f"{value:.2f} V"


class ProbePractice:
    """Measure real rail and strip connections without ever touching the active puzzle."""

    def __init__(self):
        lesson = Lesson("Practice meter", "", "", (), (), table=("",))
        self.circuit = Circuit(lesson, pin_holes(lesson, ()), ())
        self.travel = ProbeTravel()
        self.seen = set()
        self.marks = ()
        self.tips = ()
        self.leads = ()
        self.value = self.current = self.aim = self.moving = self.miss = None
        self.changed = -1
        self.back_ready = 0

    @property
    def end(self):
        return len(self.seen) == len(EXAMPLES)

    @property
    def next_example(self):
        return next((i for i in range(4) if i not in self.seen), None)

    def set_tips(self, c, tips):
        def points(pair):
            return tuple(point(pair[i]) if i < len(pair) else None for i in (0, 1))

        self.changed = c.animation_time
        if c.reduced_motion:
            self.travel.flights.clear()
        else:
            self.travel.paths(points(self.tips), points(tips), self.changed)
        self.marks = tuple(h for i, h in enumerate(tips) if i >= len(self.tips) or self.tips[i] != h)
        self.tips = tips
        self.current = self.value = self.miss = self.moving = self.aim = None
        if len(tips) == 2:
            self.leads = lead_voltages(self.circuit, Probe("Practice", *tips))
            signal = difference(self.leads)
            self.value = signal[0] if signal is not None else None
            self.current = next(i for i, (_, value, *_) in enumerate(EXAMPLES) if self.value == value)
            self.seen.add(self.current)
        else:
            self.leads = tuple(tip_to_ground(self.circuit, h) for h in tips)

    def example(self, c, i):
        c.press(ROWS[i].center)
        self.set_tips(c, EXAMPLES[i][0])

    def button_step(self, c):
        self.example(c, self.next_example)
        c.press(ACTION.center)

    def reset(self, c):
        self.seen.clear()
        self.back_ready = 0
        self.set_tips(c, ())
        c.press(RESET.center)

    def move(self, c, i):
        if len(self.tips) == 2:
            c.press(MOVE[i].center)
            self.moving = None if self.moving == i else i
            self.aim = self.miss = None
            self.marks = (self.tips[i],)
            self.changed = c.animation_time

    def swap(self, c):
        if len(self.tips) == 2:
            c.press(SWAP.center)
            self.set_tips(c, self.tips[::-1])

    def place(self, c, h, pos):
        other = self.tips[1 - self.moving] if self.moving is not None else (
            self.tips[0] if len(self.tips) == 1 else None
        )
        c.press(pos)
        if h is None or h == other:
            self.miss = pos
            self.marks = ()
            self.changed = c.animation_time
        elif self.moving is not None:
            pair = list(self.tips)
            pair[self.moving] = h
            self.set_tips(c, tuple(pair))
        else:
            self.set_tips(c, (*self.tips, h) if len(self.tips) < 2 else (h,))

    def step(self, key):
        if self.aim is None:
            self.aim = self.tips[self.moving] if self.moving is not None else LOW if len(self.tips) == 1 else HIGH
        else:
            axis = 2 if key in (pg.K_LEFT, pg.K_RIGHT) else 3
            direction = 1 if key in (pg.K_RIGHT, pg.K_DOWN) else -1
            here = self.aim
            candidates = [h for h in PADS if (h[axis] - here[axis]) * direction > 0]
            if candidates:
                other = 3 if axis == 2 else 2
                self.aim = min(candidates, key=lambda h: (abs(h[other] - here[other]), abs(h[axis] - here[axis])))
        self.miss = None

    def event(self, c, event):
        if event.type == pg.MOUSEBUTTONDOWN and SURFACE.collidepoint(event.pos):
            if event.button == 3:
                if self.moving is None:
                    self.set_tips(c, ())
                else:
                    self.move(c, self.moving)
            elif event.button == 1:
                self.aim = None
                self.place(c, pad_at(event.pos), event.pos)
            return True
        if event.type != pg.KEYDOWN:
            return False
        k = event.key
        if getattr(event, "repeat", False) or getattr(event, "mod", 0) & (
            pg.KMOD_ALT | pg.KMOD_CTRL | pg.KMOD_GUI | pg.KMOD_SHIFT
        ):
            return k in ENTER
        if k == pg.K_r:
            self.reset(c)
        elif k == pg.K_BACKSPACE:
            self.set_tips(c, ())
        elif k == pg.K_s:
            self.swap(c)
        elif k == pg.K_TAB:
            self.move(c, 1 - self.moving if self.moving is not None else 0)
        elif k == pg.K_w and self.aim:
            self.aim = self.miss = None
        elif k in ARROWS or k == pg.K_w:
            self.step(k)
        elif k in ENTER and self.aim:
            self.place(c, self.aim, point(self.aim))
        elif k in ENTER and not self.end:
            self.button_step(c)
        elif pg.K_1 <= k <= pg.K_4:
            self.example(c, k - pg.K_1)
        else:
            return False
        return True

    def instruction(self):
        if self.miss:
            return ("Occupied. Pick a different hole for this tip." if pad_at(self.miss)
                    else "Choose a square hole on a rail or free strip.")
        if self.aim:
            return "Arrows aim. Enter places the tip. W stops aiming."
        if self.moving is not None:
            color = ("red", "black")[self.moving]
            return f"Choose a new hole for {color}. The reading holds."
        if not self.tips:
            return "Click a hole for red or try the green button."
        if len(self.tips) == 1:
            return "Now place black in a different hole."
        if self.value is None:
            which = ("Both tips" if self.leads == (None, None) else
                     "Red" if self.leads[0] is None else "Black")
            return which + (" are" if which == "Both tips" else " is") + " on a strip with no supply."
        if self.value == 0:
            return "Both tips read the same voltage."
        return "Red is higher than black." if self.value > 0 else "Red is lower than black."

    def draw(self, c, pointer, back):
        self.draw_meter(c)
        self.draw_board(c, pointer)
        for i, name in enumerate(("Move red", "Move black")):
            selected = self.moving == i
            c.button(MOVE[i], "Cancel move" if selected else name, partial(self.move, c, i),
                     MINT if selected else TILE, INK if selected else WHITE, muted=len(self.tips) < 2)
        c.button(SWAP, "Swap [S]", partial(self.swap, c), picture="swap", muted=len(self.tips) < 2)
        c.box((110, 537, 470, 51), DEEP, EDGE)
        center(c, self.instruction(), (345, 562), 16, "#ffb69b" if self.miss else WHITE)
        label = "Back to board" if self.end else EXAMPLES[self.next_example][2]
        c.button(ACTION, label, partial(practice_action, self, c, back, self.end), MINT, INK,
                 picture="back" if self.end else "probe")
        c.button(RESET, "Again [R]" if self.end else "Reset [R]", partial(self.reset, c), picture="replay")
        c.text("Try four readings", 620, 150, 18, SUN, True)
        center(c, f"{len(self.seen)} / 4", (1102, 160), 17, MINT, True)
        for i, (rect, (_, value, name, note)) in enumerate(zip(ROWS, EXAMPLES, strict=True)):
            current = i == self.current
            color = MINT if i in self.seen else FOAM
            c.box(rect, DEEP, color if current else EDGE)
            c.button((633, rect.y + 9, 310, 34), f"{i + 1}  {name}", partial(self.example, c, i),
                     MINT if current else TILE, INK if current else WHITE, active=current)
            center(c, reading(value), (1038, rect.y + 25), 18, color, True)
            if i in self.seen:
                y = rect.y + 24
                pg.draw.lines(c.screen, MINT, False, ((1125, y), (1131, y + 6), (1143, y - 7)), 4)
            wrap(c, note, (634, rect.y + 48, 508, 42), 16, WHITE, 1)
            c.targets.append((rect, partial(self.example, c, i)))
            if current:
                t = 1 if c.reduced_motion else min(1, (c.animation_time - self.changed) / .24)
                c.box((rect.x, rect.y, 5, round(rect.h * t)), MINT)
        c.box((110, 646, 1059, 67), DEEP, EDGE)
        wrap(c, "Enter tries the next reading. Tab picks a tip to move. Click a hole or use W, arrows and Enter. "
             "Backspace clears the tips. Esc returns to your board with its original reading.",
             (131, 656, 1018, 49), 17, FOAM, 4)

    def draw_meter(self, c):
        screen = c.screen
        for inset, color in ((0, DEEP), (3, "#c17128"), (6, SUN), (12, DEEP), (15, "#0d2d3a")):
            board_buttons.step(screen, pg.Rect(110, 139, 470, 111).inflate(-2 * inset, -2 * inset), color, 7)
        for i, (name, tint) in enumerate((("Red", "#ffada1"), ("Black", FOAM))):
            text = "—" if len(self.leads) <= i else "OPEN" if self.leads[i] is None else reading(self.leads[i][0])
            center(c, f"{name}  {text}", (236 + i * 218, 173), 18, tint)
        c.box((335, 172, 20, 4), WHITE)
        text = reading(self.value) if len(self.tips) == 2 else "— V"
        center(c, text, (345, 211), 26, MINT if self.value is not None else SUN, True)

    def draw_board(self, c, pointer):
        screen = c.screen
        screen.blit(board.plastic(), SURFACE, (INSET, 0, *SURFACE.size))
        for h, ink, label in ((HIGH, "#ad3734", "+ 5 V"), (LOW, "#226492", "− 0 V")):
            y = point(h)[1]
            c.box((113, y - 10, 60, 21), ink)
            center(c, label, (143, y), 15)
        c.box((113, 339, 60, 121), SEA)
        center(c, "Free", (143, 361), 15, WHITE)
        center(c, "strips", (143, 379), 15)
        c.box((142, 400, 3, 44), MINT)
        for y in (400, 421, 442):
            c.box((139, y - 3, 9, 9), FOAM, DEEP)
        for h in (HIGH, LOW, SPARE, GROUND):
            pg.draw.circle(screen, "#237369", point(h), 10, 2)
        clip = screen.get_clip()
        screen.set_clip(clip.clip(SURFACE))
        target = self.aim or pad_at(pointer)
        if target:
            x, y = point(target)
            cursor = tuple(round(c.menu.slide(c, ("probe aim", axis), v)) for axis, v in enumerate((x, y)))
            WirePractice.mark(c, cursor, GOLD, 14)
        if c.reduced_motion:
            self.travel.flights.clear()
        else:
            self.travel.draw(screen, c.animation_time)
            age = (c.animation_time - self.changed) / .23
            if 0 <= age < 1:
                for h in self.marks:
                    WirePractice.mark(c, point(h), MINT, 13 + round((1 - age) * 9))
        for i, h in enumerate(self.tips):
            x, y = point(h)
            ink = TIP_COLORS[i]
            pg.draw.circle(screen, DEEP, (x, y), 11)
            pg.draw.circle(screen, ink, (x, y), 10)
            center(c, ("+", "−")[i], (x, y), 15, WHITE, True)
            if i == self.moving:
                WirePractice.mark(c, (x, y), MINT, 15)
        if self.miss:
            p = 1 if c.reduced_motion else min(1, (c.animation_time - self.changed) / .22)
            WirePractice.mark(c, self.miss, "#ff7654", 12 + round(3 * (1 - p)))
        screen.set_clip(clip)
