"""Optional next-Q guesses and feedback for the edge that actually happened."""

from functools import partial
from typing import NamedTuple

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island.clock_art import BUBBLE, PAPER, control
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center


PREDICT = pg.Rect(516, 41, 246, 58)
GUESSES = tuple(pg.Rect(258 + 166 * bit, 684, 156, 53) for bit in (0, 1))
CARDS = tuple(pg.Rect(614 + i * 199, 624, 185, 49) for i in range(3))
COMPARE = pg.Rect(603, 614, 610, 129)
WRONG = "#7f3828"
MATCH = "#276b52"


class Edge(NamedTuple):
    inputs: int
    before: int
    after: int
    guess: int | None


def mood(chip):
    if chip.edge is None or chip.guess is not None or chip.edge.guess is None:
        return "think"
    return "warm" if chip.edge.guess == chip.edge.after else "alert"


def draw(game, chip, age, choose):
    """Keep the prediction and the lamp pattern visibly separate."""
    c = game.c
    c.box(BUBBLE, PAPER, SUN)
    c.text(game.guide.upper(), 257, 620, 20, SEA)
    c.text("Guess Q, then Tick", 257, 647, 25, INK)
    for bit, rect in enumerate(GUESSES):
        control(c, rect, f"Q = {bit}", partial(choose, bit), str(bit + 3), GOLD if chip.guess == bit else TILE)
    c.box(COMPARE, "#e8dfc7", "#be9e77")
    if chip.edge is None or chip.guess is not None:
        picked = chip.guess if chip.guess is not None else "-"
        cards(c, ("Old Q", "Guess", "Next Q"), (chip.q, picked, "?"), GOLD if chip.guess is not None else EDGE)
        c.text("Which bit will the clock save?", 617, 679, 25, INK)
        c.text("Changing an input clears your guess.", 617, 709, 24, SEA)
        return

    edge = chip.edge
    if edge.guess is None:
        title, color = "Tick without a guess", SEA
    elif edge.guess == edge.after:
        title, color = "Your guess matched", MATCH
    else:
        title, color = "Your guess differed", WRONG
    cards(c, ("Old Q", "Guess", "Saved Q"), (edge.before, edge.guess if edge.guess is not None else "-", edge.after),
          MINT if color == MATCH else GOLD if color == WRONG else FOAM)
    if age is not None and 0 <= age < .42:
        pad = round(6 * (1 - age / .42))
        pg.draw.rect(c.screen, MINT if color != WRONG else SUN, CARDS[-1].inflate(pad * 2, pad * 2), 2)
    c.text(title, 617, 678, 26, color)
    if chip.done:
        outcome = "All three patterns complete!" if all(p.done for p in game.clock_lab.chips) else "Pattern complete!"
    else:
        outcome = "Light matched." if chip.samples[-1].hit else "Light missed."
    c.text(f"{outcome}  Replay [W] explains.", 617, 708, 23, INK)


def cards(c, labels, values, accent):
    for i, (rect, label, bit) in enumerate(zip(CARDS, labels, values, strict=True)):
        c.box(rect, DEEP, accent if i in (1, 2) else EDGE)
        c.text(label, rect.left + 11, rect.y + 9, 24, FOAM)
        center(c, bit, (rect.right - 28, rect.centery), 27, SUN if bit == 1 else WHITE, True)
