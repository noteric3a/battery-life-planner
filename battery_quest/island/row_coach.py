"""Compare two real table rows without naming a replacement wire."""

from typing import NamedTuple

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.island import island_elephant as elephant
from battery_quest.island.island_art import DEEP, center, wrap


class Comparison(NamedTuple):
    missed: int
    matched: int
    pin: str


def comparison(rows, live):
    """Prefer a live mismatch. Keep the comparison stable while browsing."""
    if len(rows) != 8 or any(row.actual not in ("0", "1") for row in rows):
        return
    pairs = []
    for i, row in enumerate(rows):
        if row.passed:
            continue
        for pin, mask in zip("ABC", (4, 2, 1), strict=True):
            j = i ^ mask
            if rows[j].passed:
                pairs.append(Comparison(i, j, pin))
    # Prefer a pair where the goal changes and the student's lamp stays still.
    return min(pairs, key=lambda p: (
        p.missed != live,
        rows[p.missed].target == rows[p.matched].target,
        p.missed, p.matched,
    ), default=None)


def question(number, row):
    if number == 37:
        return ("No wings up. Should L turn on?",
                "One vote. Is that enough to win?",
                "Two yes votes. Does the crew win?",
                "Everyone agrees. What should L do?")[row.inputs.count("1")]
    choice = "B" if row.inputs[2] == "1" else "A"
    return f"C picks {choice}. Does L match {choice}?"


def guide(c, number, rows, boxes, live, focus):
    """Point at the mismatch. The two numbered tags never capture a click."""
    pair = comparison(rows, live)
    if pair is None:
        return
    wrong, right, pin = pair
    first, other = rows[wrong], rows[right]
    stage = 1 if focus == wrong else 2 if focus == right else 0
    if stage == 1:
        line = question(number, first)
        note = f"Look at row {other.inputs} next. Only {pin} changes. Should L change too?"
    elif stage == 2:
        line = f"Only {pin} changed. Did both lights change?"
        if first.target == other.target:
            note = f"Follow {pin} from its button. Where could it affect your lamp when the goal stays the same?"
        else:
            note = f"Follow the wire back from your lamp. Does the signal reaching it change with {pin}?"
    else:
        line = "Start at 1. What did we want? What did we get?"
        note = "Hover over the two numbered rows or use Up and Down. Your board stays as it is."

    y = boxes[wrong].centery
    reply = c.menu.motion(c, ("row reply", number), 3 * wrong + stage, .36)
    age = c.animation_time - reply.start
    reacting = reply.origin != reply.target and age < .52 and not c.reduced_motion
    talking = reacting and int(age * 10) % 2 == 0
    art = elephant.story_sprite(elephant.POINT, True, stage != 2, talking)
    image = pg.transform.scale(art, (round(92 * art.get_width() / art.get_height()), 92))
    lean = round(7 * (1 - age / .52)) if reacting else 0
    c.screen.blit(image, image.get_rect(midright=(187 + lean, y + 9)))

    card = pg.Rect(15, y - 235, 176, 171)
    pg.draw.rect(c.screen, DEEP, card.inflate(6, 6), border_radius=9)
    pg.draw.rect(c.screen, "#fff8df", card, border_radius=8)
    pg.draw.polygon(c.screen, "#fff8df", ((85, card.bottom - 2), (103, card.bottom + 14), (113, card.bottom - 2)))
    center(c, "Compare", (card.centerx, card.y + 20), 17, INK, True)
    for i, row in enumerate((first, other), 1):
        left = card.x + 8 + (i - 1) * 84
        tint = GOLD if i == 1 else MINT
        c.box((left, card.y + 40, 76, 30), DEEP)
        c.box((left, card.y + 40, 24, 30), tint)
        center(c, i, (left + 12, card.y + 55), 15, INK, True)
        for j, bit in enumerate(row.inputs):
            center(c, bit, (left + 32 + 17 * j, card.y + 55), 15, tint if "ABC"[j] == pin else WHITE, True)
        if stage == i:
            c.box((left, card.y + 70, 76, 4), "#147566")
        at = boxes[wrong if i == 1 else right].centery
        c.box((199, at - 14, 31, 28), tint, DEEP)
        center(c, i, (214, at), 17, INK, True)
    wrap(c, line, (card.x + 10, card.y + 84, 156, 80), 17, INK, 3)
    return note
