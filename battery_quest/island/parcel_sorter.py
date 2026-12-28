"""Route two parcels using the signals on a finished Split channel board."""

from functools import partial

import pygame as pg

from battery_quest.common.console import MINT, RED, TILE, WHITE
from battery_quest.common.contact_motion import along, arc_lengths
from battery_quest.island.clock_art import control
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_choices import MODIFIERS


SPLIT_CHANNEL = 36
BAYS = ("West", "East")
OUTS = ("L0", "L1")
TRACKS = ((300, 435), (980, 435))
LOADER = (640, 263)
JUNCTION = (640, 369)
BELTS = tuple((LOADER, JUNCTION, (x, JUNCTION[1]), (x, y - 30)) for x, y in TRACKS)
BELT_LENGTHS = tuple(arc_lengths(belt) for belt in BELTS)
BACK = pg.Rect(94, 638, 220, 66)
LOAD = pg.Rect(332, 638, 244, 66)
ROUTE = pg.Rect(594, 638, 280, 66)
SEND = pg.Rect(892, 638, 294, 66)
KEYS = {pg.K_ESCAPE: BACK, pg.K_1: LOAD, pg.K_KP1: LOAD, pg.K_2: ROUTE, pg.K_KP2: ROUTE,
        pg.K_RETURN: SEND, pg.K_KP_ENTER: SEND}


def parcel(c, pos, bay):
    """Stamp the destination independently of the direction of travel."""
    x, y = pos
    c.box((x - 42, y - 26, 84, 52), "#c48954", DEEP)
    c.box((x - 41, y - 24, 82, 4), "#f8c68a")
    c.box((x - 15, y - 22, 30, 44), "#f2dbad")
    center(c, BAYS[bay][0], (x, y), 21, DEEP, True)


class ParcelSorter:
    """Sample this circuit without touching its wiring, live switches or progress."""

    def __init__(self, game):
        self.game = game
        self.route = game.bits["B"]
        self.order = (1 - self.route, self.route)
        self.reset()

    def reset(self):
        self.sorted = 0
        self.loaded = False
        self.message = ""
        self.receipt = None

    def restart(self):
        if self.complete:
            self.reset()

    @property
    def signals(self):
        g = self.game
        row = g.row_for({"A": int(self.loaded), "B": self.route})
        return tuple(row.actual[g.level.outputs.index(pin)] if row else "?" for pin in OUTS)

    @property
    def complete(self):
        return self.sorted == len(self.order)

    def toggle(self, control_name):
        if self.complete:
            return
        if control_name == "A":
            self.loaded = not self.loaded
        else:
            self.route = 1 - self.route
        self.message = "Bay selected. Load a parcel to send." if control_name == "B" and not self.loaded else ""
        self.receipt = None

    def send(self):
        if self.complete:
            return
        self.receipt = None
        signals = self.signals
        if "!" in signals:
            self.message = "Unsafe output. Check the board."
        elif "?" in signals:
            self.message = "A line has no signal."
        elif signals.count("1") == 2:
            self.message = "Both bays are receiving."
        elif not self.loaded:
            self.message = "Load the parcel first."
        elif "1" not in signals:
            self.message = "Neither bay received the parcel."
        else:
            bay = signals.index("1")
            target = self.order[self.sorted]
            self.receipt = (bay, target, self.game.c.animation_time)
            if bay == target:
                self.sorted += 1
                self.loaded = False
                self.message = "Both parcels delivered!" if self.complete else f"Delivered to {BAYS[bay]}."
            else:
                self.message = f"Reached {BAYS[bay]}. Try that parcel again."

    def event(self, event):
        c = self.game.c
        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1 and getattr(event, "clicks", 1) == 1:
            c.hit(event.pos)
        elif (event.type == pg.KEYDOWN and not getattr(event, "repeat", False)
              and not getattr(event, "mod", 0) & MODIFIERS):
            button = KEYS.get(event.key)
            if button:
                c.hit(button.center)

    def draw(self):
        g = self.game
        c = g.c
        c.box((43, 35, 1194, 714), SEA, EDGE)
        center(c, "Parcel sorter", (640, 90), 38, SUN, True)
        if self.complete:
            target = "2 of 2 delivered"
        else:
            target = f"Parcel {self.sorted + 1} of 2   •   Destination: {BAYS[self.order[self.sorted]]}"
        center(c, target, (640, 150), 31, WHITE)

        for x, y in TRACKS:
            pg.draw.lines(c.screen, EDGE, False, (LOADER, JUNCTION, (x, JUNCTION[1]), (x, y)), 7)
        x, y = TRACKS[self.route]
        pg.draw.lines(c.screen, SUN, False, (LOADER, JUNCTION, (x, JUNCTION[1]), (x, y)), 7)
        pg.draw.polygon(c.screen, SUN, ((x - 12, y - 18), (x + 12, y - 18), (x, y)))
        colors = {"0": FOAM, "1": MINT, "?": SUN, "!": RED}
        for i, ((x, y), signal) in enumerate(zip(TRACKS, self.signals, strict=True)):
            rejected = self.receipt is not None and self.receipt[0] == i and self.receipt[1] != i
            rim = RED if rejected else colors[signal] if signal == "1" else EDGE
            c.box((x - 121, y, 242, 113), DEEP, rim)
            center(c, BAYS[i], (x, y + 29), 32, WHITE, True)
            center(c, f"{OUTS[i]}  {signal}", (x, y + 77), 27, colors[signal])

        c.box((540, 205, 200, 91), DEEP, EDGE)
        if not self.loaded:
            center(c, "Feed empty", (640, 247), 28, FOAM)
        if self.receipt is not None:
            bay, target, when = self.receipt
            elapsed = max(0, c.animation_time - when)
            if bay == target:
                travel = 1 if c.reduced_motion else min(1, elapsed / .45)
            else:
                travel = 0 if c.reduced_motion else max(0, 1 - abs(1 - elapsed / .45))
            lengths = BELT_LENGTHS[bay]
            _, pos = along(BELTS[bay], lengths, travel * lengths[-1])
            parcel(c, pos, target)
        elif self.loaded:
            parcel(c, LOADER, self.order[self.sorted])
        center(c, self.message, (640, 589), 30, SUN)

        control(c, BACK, "Back", g.back, "ESC")
        load = None if self.complete else partial(self.toggle, "A")
        route = None if self.complete else partial(self.toggle, "B")
        control(c, LOAD, "A Loaded" if self.loaded else "A Load", load, "1", MINT if self.loaded else TILE)
        control(c, ROUTE, f"B {BAYS[self.route]}", route, "2")
        action = self.restart if self.complete else self.send
        control(c, SEND, "Sort again" if self.complete else "Send", action, "ENTER", MINT)
