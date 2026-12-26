"""Compare two copies of the player's ferry program, one rising edge at a time."""

from math import pi, sin

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island import deck_guide
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_pulse import clock_wave
from battery_quest.island.signal_deck import BACK
from battery_quest.island.workshop_counter import word


TEST_RUN = pg.Rect(925, 108, 271, 45)
RESTART = pg.Rect(759, 45, 231, 45)
PREVIOUS = pg.Rect(981, 604, 208, 54)
STEP = pg.Rect(981, 675, 208, 54)
DOCKS = (395, 568, 741, 914, 1087)


def _loop(trip):
    return len(trip) == 5 and len(set(trip[:4])) == 4 and trip[4] == trip[0]


class RouteTrial:
    """Two fresh trips from the same port. No actions or references to the live station."""

    scene = "fpga.route-trial"

    def __init__(self, game, board, close):
        self.game = game
        self.close = close
        self.chip, self.draft = board.active, board.draft
        self.start = board.q
        self.restart()

    def restart(self):
        self.trips = ((self.start,), (self.start,))
        self.show(False)

    @property
    def step(self):
        return len(self.trips[0]) - 1

    def show(self, sailing):
        self.since = self.game.time
        self.sailing = sailing
        self.revealed = False

    def advance(self):
        if self.step == 4:
            return
        # Each copy reads its own old stop. Never follow the other ferry after a split.
        chip, draft = self.trips
        self.trips = (chip + (self.chip[chip[-1]],), draft + (self.draft[draft[-1]],))
        self.show(True)

    def previous(self):
        if self.step:
            self.trips = tuple(trip[:-1] for trip in self.trips)
            self.show(False)

    def reveal(self):
        self.revealed = True

    def key(self, key):
        if key == pg.K_SPACE:
            self.reveal()
            return
        for keys, rect, action in (
            ((pg.K_ESCAPE, pg.K_v), BACK, self.close),
            ((pg.K_r,), RESTART, self.restart),
            ((pg.K_LEFT,), PREVIOUS, self.previous),
            ((pg.K_t, pg.K_RIGHT, pg.K_RETURN), STEP, self.advance),
        ):
            if key in keys:
                self.game.c.press(rect.center)
                action()
                return

    def explain(self):
        chip, draft = self.trips
        if not self.step:
            if self.chip == self.draft:
                return "skipper", "Both plans match. Try a Tick. Where do you think the two ferries will go?"
            return "compare", "The lower ferry tries your draft. Will the paths split in four Ticks?"
        if self.step == 4:
            if _loop(chip) and _loop(draft):
                return "cheer", "Both plans visited every stop and came home. Try it on the real ferry!"
            if _loop(chip):
                return "compare", "Only the chip made a full loop. Go back one step at a time. Where did the draft turn?"
            if _loop(draft):
                return "cheer", "Your draft made a full loop! The real ferry still uses the chip until you Load."
            return "think", "No full loop yet. Look for an early repeat or a last stop away from home."
        if chip[-2] == draft[-2] and chip[-1] != draft[-1]:
            return "compare", f"Look at row {word(chip[-2])}. The chip sent us to {word(chip[-1])}. Your draft sent us to {word(draft[-1])}."
        if chip[-2] != draft[-2]:
            if chip[-1] == draft[-1]:
                return "skipper", "The routes met again. Which two rows brought the ferries here?"
            return "compare", "Each ferry reads its own row. Follow the two arrows from the last stops."
        if chip[-1] == chip[-2]:
            return "think", f"Both ferries stayed at {word(chip[-1])}. Which row sent them back to the same stop?"
        if self.chip != self.draft:
            return "think", "Both plans agree on that row. Do they agree on the next one?"
        return "skipper", "One Tick reads both digits together. Try another step and watch the stops."

    def draw(self):
        c = self.game.c
        age = self.game.time - self.since
        motion = age if self.sailing and not c.reduced_motion else None
        c.box((44, 22, 1192, 738), DEEP, EDGE)
        c.text("Test run", 80, 55, 26, SUN, True)
        center(c, f"Tick  {self.step} / 4", (478, 68), 26, WHITE)
        clock_wave(c.screen, (604, 54, 101, 27), motion)
        c.button(RESTART, "Restart  [R]", self.restart)
        c.button(BACK, "Close  [Esc]", self.close, picture="back")
        c.box((75, 108, 1130, 47), SEA)
        center(c, f"Two practice ferries start at {word(self.start)}. Your real ferry stays put.", (640, 131), 26, WHITE)
        _lane(c, 170, "On chip", self.trips[0], MINT, motion)
        _lane(c, 381, "Draft", self.trips[1], GOLD, motion)
        mood, line = self.explain()
        deck_guide.draw_guide(c, (147, 664), mood, age)
        deck_guide.speech(c, "Practice only", line, age, self.revealed, self.reveal, size=26)
        c.button(PREVIOUS, "Back  [Left]", self.previous, muted=self.step == 0)
        if self.step < 4:
            c.button(STEP, "Tick  [T]", self.advance, MINT, INK, picture="play")
        else:
            c.button(STEP, "4 / 4 Ticks", self.advance, TILE, WHITE, muted=True)


def _lane(c, y, title, trip, color, age):
    c.box((75, y, 1130, 196), "#123651", color)
    c.box((88, y + 14, 206, 168), DEEP, EDGE)
    center(c, title, (191, y + 45), 23, color, True)
    step = len(trip) - 1
    label = f"From {word(trip[-2])}" if step else "Start"
    if step == 4:
        label = "Full loop!" if _loop(trip) else "Check path"
    center(c, label, (191, y + 96), 24, WHITE)
    if 0 < step < 4:
        center(c, "to", (144, y + 140), 24, WHITE)
    center(c, word(trip[-1]), (211 if 0 < step < 4 else 191, y + 141), 32, color, True)
    for n, x in enumerate(DOCKS):
        seen = n <= step
        here = n == step
        center(c, "Start" if n == 0 else f"Tick {n}", (x, y + 30), 22, color if here else WHITE)
        if n:
            c.box((x - 113, y + 86, 49, 4), color if seen else EDGE)
            pg.draw.polygon(c.screen, color if seen else EDGE, [(x - 69, y + 77), (x - 69, y + 98), (x - 56, y + 87)])
        c.box((x - 53, y + 53, 106, 68), DEEP, color if here else EDGE)
        if seen:
            center(c, word(trip[n]), (x, y + 88), 31, color if here else WHITE, True)
        else:
            c.box((x - 16, y + 85, 32, 4), EDGE)
        c.box((x - 45, y + 126, 90, 5), "#bb8155" if seen else EDGE)
        for dx in (-40, 34):
            c.box((x + dx, y + 122, 6, 16), "#eead6c" if seen else EDGE)
    for x in range(315, 1165, 52):
        c.box((x, y + 165, 32, 3), EDGE)
        c.box((x + 22, y + 173, 18, 3), EDGE)
    phase = min(1, max(0, age / .52)) if age is not None else 1
    travel = phase * phase * (3 - 2 * phase)
    x = round(DOCKS[step] - 173 * (1 - travel))
    _boat(c, x, y + 163 - round(6 * sin(phase * pi)), color)


def _boat(c, x, y, color):
    c.box((x - 44, y + 14, 77, 4), FOAM)
    c.box((x - 20, y - 14, 36, 15), "#ffeac4")
    for dx in (-15, -3, 9):
        c.box((x + dx, y - 11, 5, 8), DEEP)
    c.box((x - 25, y - 18, 44, 5), color)
    c.box((x - 10, y - 24, 6, 7), WHITE)
    pg.draw.polygon(c.screen, color, [(x - 31, y), (x + 35, y), (x + 20, y + 13), (x - 23, y + 13)])
    c.box((x - 24, y + 5, 47, 3), DEEP)
