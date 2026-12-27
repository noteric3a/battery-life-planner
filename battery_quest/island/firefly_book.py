"""Compare only observed JK cases and mark a missing test to try on the live board."""

from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.island import deck_guide, firefly_art
from battery_quest.island.clock_art import control
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_pulse import clock_wave
from battery_quest.island.signal_deck import BACK
from battery_quest.island.swap_replay import tab
from battery_quest.island.workshop_firefly import FLAG, LIGHT, flag


PAIRS = tuple(pg.Rect(171 + 237 * i, 109, 226, 63) for i in range(4))
ARROWS = pg.Rect(77, 109, 80, 63), pg.Rect(1123, 109, 80, 63)
ACTIONS = tuple(pg.Rect(948, 275 + 168 * i, 232, 78) for i in range(2))
DONE = pg.Rect(981, 674, 208, 55)
HELP = pg.Rect(981, 603, 208, 55)


class FieldBook:
    """The book can set a marker. Only the station can sample a new result."""

    scene = "fpga.field-book"

    def __init__(self, game, board, close):
        self.game, self.board, self.close = game, board, close
        self.changed = False
        self.shown = None
        self.select(board.flag[0] if board.flag else board.inputs)

    def select(self, row):
        self.row = row % 4
        self.replaying = None
        self.say()

    def say(self, clue=0):
        self.clue = clue
        self.revealed = False
        self.since = self.game.time

    def reveal(self):
        self.revealed = True

    def help(self):
        self.say((self.clue + 1) % 3)

    def turn(self, step):
        if self.row == self.shown:
            self.select(self.row + step)

    def choose(self, start):
        if self.shown != self.row:
            return  # The old row's Replay button may be a Flag button now.
        key = self.row, start
        if key in self.board.seen:
            self.replaying = start
            self.play_at = self.game.time
            self.say()
        else:
            self.board.mark(key)
            self.changed = True
            self.close()

    def key(self, key):
        if key in (pg.K_ESCAPE, pg.K_v, pg.K_RETURN):
            self.close()
        elif key == pg.K_SPACE:
            self.reveal()
        elif key == pg.K_h:
            self.help()
        elif key in (pg.K_LEFT, pg.K_RIGHT):
            self.select(self.row + (1 if key == pg.K_RIGHT else -1))
        elif key in (pg.K_a, pg.K_b):
            self.choose(int(key == pg.K_b))

    def explain(self):
        board = self.board
        if self.clue == 1:
            return "think", "Each line shows one test. Above, the light starts off. Below, it starts on."
        if self.clue == 2:
            if board.done:
                return "cheer", "Try another pair. Which one could make the light blink?"
            return "lantern", "Flag a missing test to try in the grove. Only a real Tick fills the box."
        if self.replaying is not None:
            start = self.replaying
            result = board.seen[self.row, start]
            change = (f"stayed {LIGHT[start]}" if start == result
                      else f"changed from {LIGHT[start]} to {LIGHT[result]}")
            return "lantern", f"The light {change}. Your live light stays as you left it."
        rule = board.rule(self.row)
        if rule:
            return "compare", f"You found {rule}. Compare the two starts. What happened after one Tick?"
        if board.flag and board.flag[0] == self.row:
            return "think", "Keep your flag, unflag it or move it to a different test."
        return "lantern", "Pick a switch pair. Flag a missing test or replay one you've done."

    def draw(self):
        c = self.game.c
        self.shown = self.row
        c.box((44, 22, 1192, 738), DEEP, EDGE)
        c.text("Field book", 79, 54, 24, SUN, True)
        center(c, "Pick a switch pair", (637, 67), 28, WHITE)
        control(c, BACK, "Close", self.close, "Esc")
        for i, rect in enumerate(ARROWS):
            control(c, rect, "", partial(self.turn, 1 if i else -1), ("Left", "Right")[i])
        for row, rect in enumerate(PAIRS):
            j, k = divmod(row, 2)
            tab(c, rect, f"J {j}     K {k}", partial(self.select, row), row == self.row)
        c.box((76, 189, 1128, 389), SEA, EDGE)
        for x, heading in ((225, "Start"), (502, "One Tick"), (780, "After Tick")):
            center(c, heading, (x, 218), 27, FOAM)
        rule = self.board.rule(self.row)
        center(c, rule or "Test both starts", (1063, 218), 26, MINT if rule else FOAM)
        for start, rect in enumerate(ACTIONS):
            key = self.row, start
            result = self.board.seen.get(key)
            marked = key == self.board.flag
            age = None
            if self.replaying == start and not c.reduced_motion:
                age = max(0, self.game.time - self.play_at)
            lane(c, rect.centery, start, result, marked, self.replaying == start, age)
            label = "Replay" if result is not None else "Unflag" if marked else "Flag"
            control(c, rect, label, partial(self.choose, start), "AB"[start],
                    MINT if result is not None else FLAG if marked else GOLD, size=29)

        mood, text = self.explain()
        age = self.game.time - self.since
        deck_guide.draw_guide(c, (147, 664), mood, age)
        deck_guide.speech(c, f"{len(self.board.seen)} of 8 recorded", text, age,
                          self.revealed, self.reveal, size=26)
        control(c, HELP, "More help", self.help, "H")
        control(c, DONE, "Done", self.close, "Enter", MINT)


def lane(c, y, start, result, marked, chosen, age):
    """Show two separate observations. Never compute the answer to an untested case."""
    c.box((92, y - 72, 820, 144), DEEP, MINT if chosen else EDGE)
    for x, state in ((225, start), (780, result)):
        if state is None:
            center(c, "?", (x, y), 45, SUN, True)
            if marked:
                flag(c, x + 57, y)
            continue
        firefly_art.specimen(c, x - 39, y, state, age if x == 780 else None)
        center(c, LIGHT[state].upper(), (x + 79, y), 25, SUN if state else FOAM, True)
    ink = MINT if chosen else FOAM
    pg.draw.line(c.screen, ink, (357, y), (628, y), 5)
    pg.draw.polygon(c.screen, ink, [(623, y - 12), (640, y), (623, y + 12)])
    for x in (456, 493, 530):
        c.box((x, y - 49, 15, 98), FOAM)
    c.box((420, y - 40, 164, 80), "#132345", ink)
    clock_wave(c.screen, (443, y - 17, 118, 34), age)
    if age is not None and .17 <= age < .51:
        x = 585 + round((age - .17) * 130)
        c.box((x - 7, y - 7, 15, 15), GOLD, INK)
