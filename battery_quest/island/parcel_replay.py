"""Follow a single sample across the most recent four real parcel shifts."""

from functools import cache, partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island import deck_guide
from battery_quest.island.clock_art import control
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_pulse import clock_wave
from battery_quest.island.signal_deck import BACK
from battery_quest.island.workshop_shift import INK_BLUE, bits, parcel


SLOTS = ("D", "Q2", "Q1", "Q0", "Out")
DOCKS = (295, 489, 683, 877, 1071)
BEFORE = tuple(pg.Rect(x - 86, 193, 172, 109) for x in DOCKS[:-1])
AFTER = tuple(pg.Rect(x - 86, 443, 172, 109) for x in DOCKS[1:])
TABS = tuple(pg.Rect(422 + 144 * i, 42, 135, 54) for i in range(4))
ALL = pg.Rect(972, 109, 223, 48)
AGAIN = pg.Rect(978, 214, 211, 65)
PREV = pg.Rect(981, 604, 208, 54)
NEXT = pg.Rect(981, 675, 208, 54)


class ParcelReplay:
    """Read immutable transfers. A tag follows one arrival, even past equal bits."""

    scene = "fpga.parcel-replay"

    def __init__(self, game, history, total, close):
        self.game, self.close = game, close
        self.history = history
        self.first = total - len(history) + 1
        self.tag = None
        self.select(len(history) - 1)

    @property
    def edge(self):
        return self.history[self.step]

    @property
    def source(self):
        # An arrival begins at D and takes four edges to leave Q0.
        return None if self.tag is None else self.step - self.tag

    def select(self, step):
        if 0 <= step < len(self.history):
            self.step = step
            self.since = self.game.time
            self.revealed = False

    def follow(self, source):
        self.tag = None if source is None else self.step - source
        self.select(self.step)

    def on_this_tick(self, action, value):
        """Crates and relative controls belong to the Tick the player actually saw."""
        painted = self.step

        def press():
            if self.step == painted:
                action(value)

        return press

    def reveal(self):
        self.revealed = True

    def key(self, key):
        if key in (pg.K_v, pg.K_ESCAPE):
            self.close()
        elif key == pg.K_SPACE:
            self.reveal()
        elif key == pg.K_TAB:
            self.follow((self.source + 1) % 4 if self.source in range(4) else 0)
        elif key == pg.K_c:
            self.follow(None)
        elif key == pg.K_RETURN:
            self.select(self.step)
        elif key in (pg.K_LEFT, pg.K_RIGHT):
            self.select(self.step + (1 if key == pg.K_RIGHT else -1))

    def explain(self):
        i = self.source
        if i is None:
            if len(self.history) == 1:
                return "skipper", "One Tick moves all four parcels together. Tap a parcel to follow its path."
            return "skipper", "Tap a parcel. Use Earlier or Later to follow it across recorded Ticks."
        if i < 0:
            return "think", "Your parcel hasn't arrived yet. Go to a later Tick or pick a parcel here."
        if i > 3:
            return "think", "Your parcel already left. Go to an earlier Tick or pick a parcel here."
        if i == 0:
            return "porter", f"Q2 copied {self.edge.serial} from D. The input stayed put while its copy moved right."
        if i == 3:
            return "porter", f"The old {self.edge.before & 1} left Q0. It no longer counts toward the three saved bits."
        value = bits(self.edge.before)[i - 1]
        return "porter", f"{SLOTS[i+1]} copied the {value} from {SLOTS[i]}. All three boxes read their neighbors at once."

    def draw(self):
        c = self.game.c
        age = self.game.time - self.since
        motion = None if c.reduced_motion else age
        c.box((44, 22, 1192, 738), DEEP, EDGE)
        c.text("Parcel replay", 76, 53, 23, SUN, True)
        control(c, BACK, "Close", self.close, "Esc")
        for i, tab in enumerate(TABS[:len(self.history)]):
            control(c, tab, f"Tick {self.first + i}", partial(self.select, i),
                    fill=MINT if i == self.step else TILE, size=24)
        c.box((75, 108, 1130, 50), SEA)
        c.text("Tap a parcel or press Tab to follow it through time.", 98, 116, 25, WHITE)
        control(c, ALL, "Show all", partial(self.follow, None), "C", MINT if self.tag is None else TILE)
        self.draw_shift(c, motion)
        mood, message = self.explain()
        deck_guide.draw_guide(c, (147, 664), mood, age)
        if mood == "porter":
            value = (self.edge.serial, *bits(self.edge.before))[self.source]
            lift = 0 if motion is None else round(14 * max(0, 1 - motion / .34) ** 2)
            crate(c, (147, 690 + lift), value, 2)
            for x in (124, 160):
                c.box((x, 690 + lift, 11, 13), INK_BLUE)
                c.box((x + 2, 692 + lift, 7, 9), MINT)
                c.box((x + 2, 692 + lift, 7, 3), WHITE)
        deck_guide.speech(c, f"Tick {self.first + self.step}   ·   Replay", message, age,
                          self.revealed, self.reveal, size=26)
        prev = self.on_this_tick(self.select, self.step - 1) if self.step else None
        following = self.on_this_tick(self.select, self.step + 1) if self.step + 1 < len(self.history) else None
        control(c, PREV, "Earlier", prev, "Left")
        control(c, NEXT, "Later", following, "Right", MINT if following else TILE)

    def draw_shift(self, c, motion):
        edge = self.edge
        before = (edge.serial, *bits(edge.before))
        after = (*bits(edge.after), edge.before & 1)
        c.box((75, 173, 1130, 405), "#123b52", EDGE)
        c.box((78, 306, 1124, 133), "#164c62")
        for x in range(90, 1180, 41):
            c.box((x, 320 + x % 9 * 12, 16, 3), "#276378")
        for y in (BEFORE[0].bottom - 5, AFTER[0].bottom - 5):
            c.box((208, y, 954, 10), "#9a6045")
            c.box((208, y, 954, 3), "#efbc75")
            for x in range(222, 1150, 40):
                c.box((x, y + 4, 4, 4), INK_BLUE)
        center(c, "Before", (142, 224), 24, WHITE)
        center(c, f"{edge.before:03b}", (142, 262), 26, FOAM, True)
        center(c, "After", (142, 477), 24, WHITE)
        center(c, f"{edge.after:03b}", (142, 518), 26, SUN, True)
        center(c, "One Tick", (161, 341), 23, MINT)
        clock_wave(c.screen, (99, 369, 124, 34), motion)
        control(c, AGAIN, "Again", self.on_this_tick(self.select, self.step), "Enter", size=25)
        focus = self.source
        progress = .5 if motion is None else min(1, max(0, motion / 1.1))
        for i, (start, end) in enumerate(zip(BEFORE, AFTER, strict=True)):
            picked = focus == i
            follow = self.on_this_tick(self.follow, i)
            dock(c, start, SLOTS[i], before[i], picked, follow)
            dock(c, end, SLOTS[i+1], after[i], picked, follow)
            track(c, start.midbottom, end.midtop, before[i], progress, picked, focus in range(4))
        center(c, "Saved", (300, 476), 24, FOAM)
        center(c, "Q2  Q1  Q0", (300, 518), 24, WHITE)


@cache
def crate_sprite(value, scale):
    sprite = pg.Surface((22, 17), pg.SRCALPHA)
    parcel(sprite, 11, 8, value)
    return pg.transform.scale_by(sprite, scale)


def crate(c, pos, value, scale):
    image = crate_sprite(value, scale)
    c.screen.blit(image, image.get_rect(center=pos))


def dock(c, rect, label, value, picked, follow):
    c.game_button(rect, "", follow, GOLD if picked else TILE)
    x, y = c.button_face(rect).center
    center(c, label, (x - 46, y - 1), 25, INK if picked else WHITE)
    crate(c, (x + 27, y - 2), value, 4)


def track(c, start, end, bit, progress, picked, tracing):
    """Arrows join successive snapshots, with the same travel time for every copy."""
    x, y = start
    dx, dy = end[0] - x, end[1] - y
    ink = GOLD if picked else EDGE if tracing else FOAM
    a, b = (x + 8, y + 9), (end[0] - 15, end[1] - 12)
    pg.draw.line(c.screen, INK_BLUE, a, b, 16)
    pg.draw.line(c.screen, ink, a, b, 8)
    pg.draw.polygon(c.screen, ink, (b, (b[0] - 30, b[1] - 5), (b[0] - 13, b[1] - 26)))
    if (not tracing or picked) and progress < 1:
        t = .23 + .54 * progress
        pos = (x + round(t * dx), y + round(t * dy))
        if picked:
            pg.draw.circle(c.screen, SUN, pos, 30)
        crate(c, pos, bit, 2)
