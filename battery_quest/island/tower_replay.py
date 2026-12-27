"""Read a pair of T flip-flops on one recorded edge, then predict the next one."""

from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, WHITE, font
from battery_quest.island import deck_guide
from battery_quest.island.clock_art import control
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_pulse import along, arc_lengths, clock_wave
from battery_quest.island.swap_replay import CLOSE, NEXT, PREV, STEPS, tab
from battery_quest.island.workshop_tower import NIGHT, SOURCES, Reading, arrow, draw_clock


TITLES = ("1   Before", "2   One Tick", "3   Predict next")
MARKS = tuple(pg.Rect(489 + 174 * i, 480, 163, 70) for i in range(4))
CORAL = "#ffab8d"
FEEDBACK = ((603, 326), (603, 315), (707, 315), (707, 306))


class TowerReplay:
    """Only snapshots. An answer cannot Tick, edit a rule or finish the player's lap."""

    scene = "fpga.tower-replay"

    def __init__(self, game, reading: Reading, close):
        self.game, self.close = game, close
        self.recorded, self.source, self.upcoming, self.next_source = reading
        self.guess = None
        self.shown = None
        self.select(0)

    def select(self, step):
        self.step = step
        self.since = self.game.time
        self.revealed = False

    def reveal(self):
        self.revealed = True

    def move(self, delta):
        # The same button becomes Done. Wait until its new label is visible.
        if self.step != self.shown:
            return
        if self.step == 2 and delta == 1:
            self.close()
        elif self.step + delta >= 0:
            self.select(self.step + delta)

    def choose(self, mark):
        if self.shown == self.step == 2:
            self.guess = mark
            self.select(2)

    def key(self, key):
        if key in (pg.K_ESCAPE, pg.K_v):
            self.close()
        elif key == pg.K_SPACE:
            self.reveal()
        elif key == pg.K_LEFT:
            self.move(-1)
        elif key in (pg.K_RIGHT, pg.K_RETURN):
            self.move(1)
        elif pg.K_0 <= key <= pg.K_3:
            self.choose(key - pg.K_0)

    def explain(self):
        edge = self.recorded
        if self.step == 0:
            if self.source < 2:
                return "think", "Each window remembers a bit. A 0 tells it to stay. A 1 tells it to flip."
            old = edge.before & 1
            if self.source == 2:
                return "lens", f"The right window held {old}. Q0 gives that old bit to the top chip."
            return "lens", f"The right window held {old}. NOT Q0 gives the top chip the opposite bit, {1 - old}."
        if self.step == 1:
            rule = ("Both held", "Only Q0 flipped", "Only Q1 flipped", "Both flipped")[edge.inputs]
            result = (f"The hand stayed at {edge.after}." if edge.before == edge.after
                      else f"The hand moved from {edge.before} to {edge.after}.")
            return "watch", f"Both chips read together. {rule}. {result}"
        if self.guess is None:
            if self.source != self.next_source or (edge.inputs & 1) != (self.upcoming.inputs & 1):
                return "think", "You changed the rules. Use the new ones to predict the next mark."
            if edge.inputs != self.upcoming.inputs:
                return "think", "Q0 changed. Look at the top rule again. Which mark comes next?"
            return "think", "Use the two rules again. Pick the next mark without moving the clock."
        wrong = self.guess ^ self.upcoming.after
        if not wrong:
            return "cheer", f"Yes! The next Tick would land on {self.guess}. The real clock is still at {edge.after}."
        bit = 0 if wrong & 1 else 1
        cue = "flip" if self.upcoming.inputs & (1 << bit) else "stay the same"
        return "oops", f"Check Q{bit}. Its bit should {cue}. Try another mark."

    def draw(self):
        c = self.game.c
        self.shown = self.step
        age = max(0, self.game.time - self.since)
        motion = age if self.step == 1 and not c.reduced_motion else None
        edge = self.upcoming if self.step == 2 else self.recorded
        c.box((44, 22, 1192, 738), DEEP, EDGE)
        c.text("Clock replay", 76, 54, 24, SUN, True)
        center(c, "0 holds     1 flips", (688, 68), 28, FOAM)
        control(c, CLOSE, "Close", self.close, "Esc")
        for i, rect in enumerate(STEPS):
            tab(c, rect, TITLES[i], partial(self.select, i), self.step == i)
        draw_clock(c, edge.after if self.step == 1 else edge.before, edge, motion)
        c.box((474, 182, 714, 229), SEA, EDGE)
        for x, title in ((570, "Now" if self.step == 2 else "Before"), (743, "Rule"),
                         (931, "Next Tick" if self.step == 2 else "At Tick"),
                         (1112, "Guess" if self.step == 2 else "After")):
            center(c, title, (x, 209), 26, FOAM)
        answer = (None, edge.after, self.guess)[self.step]
        source = self.next_source if self.step == 2 else self.source
        for i, y in ((1, 272), (0, 359)):
            row(c, y, i, edge, source, answer, motion, self.step == 2)
        if source >= 2:
            pg.draw.lines(c.screen, GOLD, False, FEEDBACK, 4)
            pg.draw.polygon(c.screen, GOLD, [(707, 303), (697, 314), (717, 314)])
            if not c.reduced_motion and self.step != 1 and age < .6:
                lengths = arc_lengths(FEEDBACK)
                x, y = along(FEEDBACK, lengths, lengths[-1] * age / .6)[1]
                c.box((x - 5, y - 5, 11, 11), WHITE, INK)

        c.box((474, 420, 714, 144), SEA, EDGE)
        if self.step == 2:
            center(c, "Pick the next mark   [0–3]", (828, 448), 27, SUN)
            for mark, rect in enumerate(MARKS):
                tab(c, rect, f"{mark:02b} = {mark}", partial(self.choose, mark), self.guess == mark)
        else:
            clock_wave(c.screen, (506, 468, 186, 49), motion)
            label = "Both chips wait" if not self.step else "Both chips read"
            center(c, label, (928, 460), 27, MINT)
            pos = edge.before if not self.step else edge.after
            center(c, f"{pos:02b} = {pos}", (928, 519), 32, WHITE, True)

        mood, line = self.explain()
        deck_guide.draw_guide(c, (147, 664), mood, age)
        deck_guide.speech(c, "Current rules" if self.step == 2 else "Last Tick", line, age,
                          self.revealed, self.reveal, size=26)
        control(c, PREV, "Back", partial(self.move, -1) if self.step else None, "Left")
        control(c, NEXT, "Done" if self.step == 2 else "Next", partial(self.move, 1), "Right", MINT)


def row(c, y, i, edge, source, answer, motion, practice):
    old = edge.before >> i & 1
    toggle = edge.inputs >> i & 1
    accent = GOLD if toggle else FOAM
    feedback = source >= 2
    c.box((490, y - 33, 160, 66), NIGHT, GOLD if feedback and not i else EDGE)
    center(c, f"Q{i} = {old}", (570, y), 30, WHITE)
    c.box((666, y - 33, 154, 66), DEEP, GOLD if feedback and i else EDGE)
    center(c, SOURCES[source] if i else str(toggle), (743, y), 29, SUN if feedback and i else WHITE)
    for x in range(870, 1000, 32):
        c.box((x, y - 39, 13, 78), FOAM)
    c.box((847, y - 31, 169, 62), NIGHT, accent)
    center(c, "1  Flip" if toggle else "0  Hold", (931, y), 29, accent)
    arrow(c.screen, 1039, y, accent)
    value = "?" if answer is None else answer >> i & 1
    right = value == (edge.after >> i & 1)
    color = FOAM if answer is None else MINT if right else CORAL
    if toggle and motion is not None and motion < .32:
        # Both changing tiles turn on the same frame, including the wrap from 3 to 0.
        height = max(4, round(66 * abs(1 - motion / .16)))
        tile = pg.Surface((104, 66))
        tile.fill(color)
        face = font(35, True).render(str(old if motion < .16 else value), True, INK)
        tile.blit(face, face.get_rect(center=(52, 33)))
        c.screen.blit(pg.transform.scale(tile, (104, height)), (1060, y - height // 2))
    else:
        c.box((1060, y - 33, 104, 66), color)
        if practice and answer is not None:
            center(c, value, (1092, y), 35, INK, True)
            if right:
                pg.draw.lines(c.screen, INK, False, [(1121, y), (1130, y + 10), (1150, y - 12)], 6)
            else:
                for dy in (-12, 12):
                    pg.draw.line(c.screen, INK, (1124, y + dy), (1148, y - dy), 5)
        else:
            center(c, value, (1112, y), 35, INK, True)
