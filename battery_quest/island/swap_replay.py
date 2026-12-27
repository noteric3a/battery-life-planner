"""Step through one recorded pair of D flip-flops, without running the clock again."""

from functools import partial

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.island import deck_guide
from battery_quest.island.clock_art import control
from battery_quest.island.deck_board import DARK, METAL, PCB, SILK, TRACK
from battery_quest.island.gate_display import TRACE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_pulse import along, arc_lengths, clock_wave
from battery_quest.island.signal_deck import BACK
from battery_quest.island.workshop_swap import AQUA, COPPER, PURPLE, Capture


REPLAY = pg.Rect(925, 108, 271, 45)
CLOSE = BACK.copy()  # Keep the edge of the exit button clear of the live Reset button.
PREV = pg.Rect(981, 604, 208, 54)
NEXT = pg.Rect(981, 675, 208, 54)
STEPS = tuple(pg.Rect(75 + i * 382, 109, 366, 55) for i in range(3))
ROUTES = (
    (pg.Rect(114, 199, 295, 51), 1, pg.K_a, "From Q1  [A]"),
    (pg.Rect(508, 199, 264, 51), None, pg.K_c, "Both wires  [C]"),
    (pg.Rect(871, 199, 295, 51), 0, pg.K_b, "From Q0  [B]"),
)
CHIPS = {1: pg.Rect(114, 277, 295, 200), 0: pg.Rect(871, 277, 295, 200)}
WIRES = {
    1: ((408, 326), (518, 326), (762, 427), (872, 427)),
    0: ((872, 326), (762, 326), (518, 427), (408, 427)),
}
COLORS = {1: COPPER, 0: AQUA}
TITLES = ("1   Before Tick", "2   Clock rises", "3   After Tick")


class SwapReplay:
    """Keep the frozen receipt separate from every live station control."""

    scene = "fpga.swap-replay"

    def __init__(self, game, capture: Capture, close):
        self.game = game
        self.capture = capture
        self.close = close
        self.focus = None
        self.select(0)

    def select(self, step):
        self.step = step
        self.since = self.game.time
        self.revealed = False

    def follow(self, source):
        self.focus = source
        self.select(self.step)

    def reveal(self):
        self.revealed = True

    def key(self, key):
        if key in (pg.K_ESCAPE, pg.K_v):
            self.close()
        elif key == pg.K_SPACE:
            self.reveal()
        elif key == pg.K_LEFT and self.step:
            self.select(self.step - 1)
        elif key in (pg.K_RIGHT, pg.K_RETURN):
            self.select((self.step + 1) % 3)
        else:
            for _, source, code, _ in ROUTES:
                if key == code:
                    self.follow(source)

    def explain(self):
        source = self.focus
        if source is None:
            return (
                "Q shows the saved bit. Follow each wire to the other chip's input, D.",
                "The clock rises once. Both chips read D together, before either Q changes.",
                f"Together they saved {self.capture.sampled:02b}. The inputs can change while Q holds that pair.",
            )[self.step]
        dest = 1 - source
        value = self.capture.old >> source & 1
        return (
            f"Q{source} held {value}. Follow the arrow across to D{dest}. The wires cross without joining.",
            f"D{dest} gets {value} from Q{source}. Both chips read their inputs at the same instant.",
            f"Q{dest} now holds {value}, the bit from Q{source}. It stays there until the next Tick.",
        )[self.step]

    def draw(self):
        c = self.game.c
        age = self.game.time - self.since
        phase = 1 if c.reduced_motion else min(1, max(0, age) / .72)
        c.box((44, 22, 1192, 738), DEEP, EDGE)
        c.text("Tick replay", 76, 54, 24, SUN, True)
        center(c, "Your guess", (556, 68), 25, FOAM)
        word(c, self.capture.guess, 694, 68)
        control(c, CLOSE, "Close", self.close, "Esc")
        for i, rect in enumerate(STEPS):
            tab(c, rect, TITLES[i], partial(self.select, i), self.step == i)

        c.box((75, 180, 1130, 398), PCB, MINT)
        c.box((80, 185, 1120, 388), PCB, TRACK)
        for rect, source, _, label in ROUTES:
            tab(c, rect, label, partial(self.follow, source), self.focus == source)
        crossing(c, self.capture.old, self.focus, phase, self.step)
        if self.step == 2:
            center(c, "Saved", (574, 295), 25, SILK, True)
            word(c, self.capture.sampled, 723, 295)
            center(c, "You matched!" if self.capture.matched else "Compare with your guess",
                   (640, 455), 24, MINT if self.capture.matched else GOLD)
        for index, rect in CHIPS.items():
            chip(c, rect, index, self.capture, self.step, self.focus, phase)
        clock(c, self.step, phase)

        mood = ("compare", "snap", "cheer" if self.capture.matched else "think")[self.step]
        deck_guide.draw_guide(c, (147, 664), mood, age)
        deck_guide.speech(c, f"Last Tick   ·   {self.step + 1} of 3", self.explain(), age,
                          self.revealed, self.reveal, size=24)
        control(c, PREV, "Back", partial(self.select, self.step - 1) if self.step else None, "Left")
        control(c, NEXT, "Again" if self.step == 2 else "Next",
                partial(self.select, (self.step + 1) % 3), "Right", MINT)


def tab(c, rect, label, action, chosen):
    """Keep large action labels aligned with the bevel as it moves."""
    c.button(rect, "", action, active=chosen)
    age = c.press_age if c.press_point and rect.collidepoint(c.press_point) and not c.reduced_motion else None
    depth = board_buttons.face_depth(age, chosen)
    center(c, label, (rect.centerx, rect.centery - 1 + depth), 24, INK if chosen else WHITE)


def word(c, pair, x, y):
    for i in (1, 0):
        bit = pair >> i & 1
        pos = (x - 30 if i else x + 30, y)
        c.box((pos[0] - 25, pos[1] - 25, 51, 51), DARK, TRACE[bit])
        center(c, bit, pos, 28, TRACE[bit], True)


def crossing(c, old, focus, phase, step):
    """Draw the chosen path on top. The outline separates the nets at the crossing."""
    order = (0, 1) if focus == 1 else (1, 0)
    for source in order:
        path = WIRES[source]
        active = step < 2 and (focus is None or source == focus)
        ink = COLORS[source] if active else TRACK
        pg.draw.lines(c.screen, DARK, False, path, 22)
        pg.draw.lines(c.screen, ink, False, path, 10 if active else 5)
        x, y = path[-1]
        sign = 1 if source else -1
        tip = x - 16 * sign
        pg.draw.polygon(c.screen, ink, ((tip, y), (tip - 20 * sign, y - 14), (tip - 20 * sign, y + 14)))
    # The old values no longer drive these wires once the outputs change.
    if step == 2:
        return
    for source in order:
        if focus is not None and source != focus:
            continue
        path = WIRES[source]
        lengths = arc_lengths(path)
        # Stagger the two visual tracers at the crossing. Both inputs are
        # already stable here. The only sampling event is in the next step.
        progress = phase if step == 0 else 1
        if focus is None:
            progress = min(1, max(0, progress * 1.48 - (.48 if not source else 0)))
        offset = 41 + (lengths[-1] - 111) * progress
        x, y = along(path, lengths, offset)[1]
        token = pg.Rect(x - 21, y - 21, 43, 43)
        c.box(token.inflate(6, 6), DARK)
        c.box(token, COLORS[source], WHITE)
        center(c, old >> source & 1, token.center, 23, INK, True)


def chip(c, rect, index, capture, step, focus, phase):
    """At the sampling edge keep Q old. After it, show the saved copy and hide the next puzzle."""
    x, y = rect.topleft
    for leg in range(x + 12, rect.right - 12, 33):
        for top in (y - 8, rect.bottom - 2):
            c.box((leg, top, 16, 11), METAL, DARK)
            c.box((leg + 2, top + 2, 12, 2), WHITE)
    c.box(rect, "#393858", MINT if step == 1 else PURPLE)
    c.box(rect.inflate(-12, -12), DARK, "#736ba9")
    for output, cy in ((True, 326), (False, 427)):
        source = index if output and step < 2 else 1 - index
        highlight = focus is None or focus == source
        label = f"Q{index}" if output else f"D{index}"
        note = ("Saved" if step == 2 else "Old bit") if output else ("Input", "Read now", "Next input")[step]
        field = pg.Rect(x + 15, cy - 38, rect.w - 30, 76)
        accent = COLORS[source] if highlight else EDGE
        if step == 2 and not output:
            highlight, accent = False, TRACK
        elif step == 1 and not output:
            accent = GOLD
        c.box(field, SEA if highlight else DEEP, accent)
        inside = rect.right - 56 if index else rect.left + 56
        name_x = rect.centerx - 39 if index else rect.centerx + 39
        if not output and step == 2:
            center(c, f"{label}   {note}", field.center, 24, SILK)
            continue
        center(c, label, (name_x, cy - 14), 25, WHITE, True)
        center(c, note, (name_x, cy + 17), 22, SILK)
        pair = capture.old if output and step < 2 else capture.sampled
        bit = pair >> index & 1
        panel = pg.Rect(inside - 34, cy - 31, 68, 62)
        if (step == 2 and output) or (step == 1 and not output):
            grow = round(8 * (1 - phase) ** 2)
            c.box(panel.inflate(8 + grow, 8 + grow), accent)
        c.box(panel, DARK, accent)
        center(c, bit, (inside, cy), 35, TRACE[bit], True)


def clock(c, step, phase):
    """A single shared line and one marker at the selected part of the pulse."""
    ink = MINT if step == 1 else METAL
    for rect in CHIPS.values():
        x, y = rect.midbottom
        pg.draw.lines(c.screen, ink, False, ((x, y), (x, 531), (640, 531)), 6)
        pg.draw.polygon(c.screen, ink, ((x - 14, y), (x, y - 14), (x + 14, y)))
    c.box((420, 498, 440, 64), DARK, TRACK)
    center(c, "Shared clock", (543, 531), 24, WHITE)
    clock_wave(c.screen, (681, 517, 148, 28))
    x, y = ((698, 545), (718, 545 - round(28 * phase)), (779, 517))[step]
    c.box((x - 7, y - 7, 15, 15), GOLD, INK)
