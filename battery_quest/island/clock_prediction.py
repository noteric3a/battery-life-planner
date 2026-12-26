"""Optional next-Q guesses and a receipt for the edge that actually happened."""

from functools import partial
from typing import NamedTuple

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, wrap


PREDICT = pg.Rect(535, 62, 211, 46)
GUESSES = tuple(pg.Rect(319 + 145 * bit, 666, 134, 49) for bit in (0, 1))
CARDS = tuple(pg.Rect(630 + i * 175, 618, 161, 46) for i in range(3))
COMPARE = pg.Rect(624, 610, 535, 115)
WRONG = "#7f3828"
MATCH = "#276b52"


class Edge(NamedTuple):
    inputs: int
    before: int
    after: int
    guess: int | None


def explanation(kind, edge):
    """Read the rule from the actual inputs held at the completed edge."""
    if kind == "D":
        return f"D was {edge.inputs}. The edge copied D into Q."
    if kind == "T":
        return ("T was 1. The edge flipped the old Q." if edge.inputs else
                "T was 0. The edge kept the old Q.")
    return (
        "J was 0 and K was 0. The edge kept the old Q.",
        "J was 0 and K was 1. The edge reset Q to 0.",
        "J was 1 and K was 0. The edge set Q to 1.",
        "J and K were 1. The edge flipped the old Q.",
    )[edge.inputs]


def draw(c, chip, age, choose):
    """Show a hidden next bit before Tick and compare with saved Q afterward."""
    c.text("Choose a guess, then Tick", 319, 642, 17, SEA)
    for bit, rect in enumerate(GUESSES):
        picked = chip.guess == bit
        c.button(rect, f"Guess {bit}  [{bit + 3}]", partial(choose, bit),
                 GOLD if picked else TILE, INK if picked else WHITE)
    c.box(COMPARE, "#e8dfc7", "#be9e77")
    if chip.edge is None or chip.guess is not None:
        picked = chip.guess if chip.guess is not None else "-"
        cards(c, ("Old Q", "Guess", "Next Q"), (chip.q, picked, "?"), GOLD if chip.guess is not None else EDGE)
        prompt = "Use the inputs and old Q. Changing an input clears your guess."
        wrap(c, prompt, (633, 677, 513, 31), 19, INK, 2)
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
    c.text(title, 634, 672, 21, color)
    c.text(explanation(chip.kind, edge), 634, 697, 17, INK)


def cards(c, labels, values, accent):
    for i, (rect, label, bit) in enumerate(zip(CARDS, labels, values, strict=True)):
        c.box(rect, DEEP, accent if i in (1, 2) else EDGE)
        c.text(label, rect.left + 11, rect.y + 13, 17, FOAM)
        center(c, bit, (rect.right - 26, rect.centery), 27, SUN if bit == 1 else WHITE, True)
