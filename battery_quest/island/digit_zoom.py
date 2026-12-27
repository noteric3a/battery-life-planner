"""Magnify one editable digit beside the same address on the chip."""

from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.island import deck_guide
from battery_quest.island.clock_art import control
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.signal_deck import BACK, HELP
from battery_quest.island.workshop_digit import GLASS, SEGMENTS, SHAPES, draw_segment, sign, target


ZOOM = pg.Rect(944, 108, 252, 45)
DONE = pg.Rect(981, 675, 208, 54)
ROWS = tuple(pg.Rect(366 + 211 * i, 103, 200, 60) for i in range(4))
ARROWS = (pg.Rect(217, 104, 64, 57), pg.Rect(289, 104, 64, 57))
BARS = tuple(pg.Rect(*(round(n * 1.5) for n in shape)).move(105, 222) for shape in SHAPES)
STORED = tuple(rect.move(710, 0) for rect in BARS)


class DigitZoom:
    """Edit the actual draft. Only the station has Load and Tick controls."""

    scene = "fpga.digit-zoom"

    def __init__(self, game, board, close):
        self.game, self.board, self.close = game, board, close
        self.changed = False
        self.started = None
        self.parked = None
        self.say()
        if board.preview != board.zoom_row:
            self.act(partial(board.select, board.zoom_row))

    def say(self, clue=0):
        self.since = self.game.time
        self.revealed = False
        self.clue = clue

    def reveal(self):
        self.revealed = True

    def help(self):
        self.say((self.clue + 1) % 3)

    def act(self, action):
        action()
        self.changed = True
        self.parked = self.game.c.pointer
        self.started = self.game.time
        self.say()

    def bind(self, action):
        return partial(self.act, action)

    def key(self, key):
        if key == pg.K_SPACE:
            self.reveal()
        elif key in (pg.K_ESCAPE, pg.K_v, pg.K_RETURN):
            self.close()
        elif key == pg.K_h:
            self.game.c.press(HELP.center)
            self.help()
        else:
            for rect, code, action in self.board.editor_controls(ROWS, BARS):
                if key == code:
                    self.game.c.press(rect.center)
                    self.act(action)
                    return

    def explain(self):
        board = self.board
        row = board.preview
        changed = board.draft[row] != board.active[row]
        if self.clue == 1:
            if changed:
                return "lens", "Compare one bar at a time. Can you spot a change that hasn't reached the chip?"
            return "lens", "Both copies match. Try flipping one draft bar. What happens on the right?"
        if self.clue == 2:
            return "loaded", "Done keeps your edits. Back at the bench, Load copies every changed row to the chip."
        if changed:
            return "draft", f"Your draft for {row} has changed. Does it look like the number in the middle?"
        if board.checks.get(row) is False:
            return "lens", f"This sign missed its check. What would turn the shape on the left into a {row}?"
        if board.checks.get(row):
            return "cheer", f"This {row} passed! Pick another row to see how its bars make a different shape."
        return "lens", f"Make a {row} on the left. Tap a bar or press its letter or number to flip it."

    def draw(self):
        c, board = self.game.c, self.board
        age = self.game.time - self.since
        motion = None if c.reduced_motion or self.started is None else self.game.time - self.started
        row = board.preview
        c.box((44, 22, 1192, 738), DEEP, EDGE)
        c.text("Digit zoom", 78, 54, 25, SUN, True)
        center(c, f"Compare row {row:02b}. Live count Q stays at {board.q:02b}.", (664, 67), 25, FOAM)
        control(c, BACK, "Close", self.close, "Esc")
        c.box((75, 103, 277, 58), SEA)
        center(c, "Pick a row", (145, 132), 23, WHITE)
        board.draw_arrows(c, ARROWS, self.bind)
        board.draw_rows(c, ROWS, motion, self.bind)
        for x, label, ink in ((75, f"Draft {row:02b}", GOLD), (785, f"On chip {row:02b}", MINT)):
            sign(c, pg.Rect(x, 174, 420, 405), ink)
            center(c, label, (x + 210, 197), 23, ink, True)
        target(c, (640, 269), row, zoom=True)
        # A parked pointer must not hide the bar a keyboard user just changed.
        focus = board.edited if self.changed and board.action == "bar" else None
        if self.parked != c.pointer:
            self.parked = None
            focus = next((i for i, rect in enumerate(BARS) if rect.collidepoint(c.pointer)), focus)
        board.draw_bars(c, BARS, motion, self.bind, zoom=True, focus=focus)
        for i, rect in enumerate(STORED):
            draw_segment(c, rect, lit=bool(board.active[row] & (1 << i)), live=True, focused=i == focus)
        comparison(c, board, row, focus)
        mood, clue = self.explain()
        deck_guide.draw_guide(c, (147, 664), mood, age)
        deck_guide.speech(c, f"Row {row:02b}    ·    {self.clue + 1} of 3", clue, age,
                          self.revealed, self.reveal, size=26)
        control(c, HELP, "More help", self.help, "H")
        control(c, DONE, "Done", self.close, "Enter", MINT)


def comparison(c, board, row, index):
    """Compare the selected bar, never the solution."""
    c.box((509, 378, 262, 185), SEA, EDGE)
    if index is None:
        center(c, "Compare", (640, 416), 22, SUN, True)
        center(c, "Point to a bar", (640, 466), 25, WHITE)
        center(c, "on the draft.", (640, 502), 25, WHITE)
        return
    center(c, f"Bar {SEGMENTS[index].upper()}", (640, 415), 25, WHITE, True)
    for x, name, ink, mask in ((576, "Draft", GOLD, board.draft[row]), (704, "Chip", MINT, board.active[row])):
        lit = mask & (1 << index)
        center(c, name, (x, 464), 23, ink)
        c.box((x - 52, 490, 104, 55), ink if lit else GLASS, ink)
        center(c, "On" if lit else "Off", (x, 517), 26, INK if lit else WHITE)
