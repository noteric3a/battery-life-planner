"""Legible controls, guide reactions and short rules shared by the clock trainer."""

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.console import INK, TILE, WHITE
from battery_quest.island import guide_buttons, island_dancer, six_seven
from battery_quest.island.island_art import FOAM, SEA, SUN, center

BUBBLE = pg.Rect(241, 609, 980, 139)
PAPER = "#fff6dc"


def control(c, rect, label, action, key=None, fill=TILE, size=26):
    """Keep large lettering and shortcut keys together on the moving face."""
    if action is None:
        board_buttons.draw(c, rect, "", fill, muted=True)
    else:
        c.game_button(rect, "", action, fill)
    pressed = not c.reduced_motion and c.press_point and rect.collidepoint(c.press_point)
    depth = board_buttons.face_depth(c.press_age if pressed else None, muted=action is None)
    y = rect.centery - 2 + depth
    x = rect.centerx
    if key:
        cap = guide_buttons.keycap(key)
        c.screen.blit(cap, cap.get_rect(midright=(rect.right - 13, y)))
        x -= (cap.get_width() + 7) // 2
    ink = INK if fill != TILE else WHITE if action is not None else FOAM
    center(c, label, (x, y), size, ink)


def speaker(game, mood, voice=0, lift=0, lights=None):
    if game.guide == six_seven.NAME:
        if lights is not None:
            six_seven.signal(game.c, 134, 749 - lift, 136, lights, mood=mood, voice=voice)
            return
        pose = six_seven.CHEER if mood == "warm" else six_seven.POINT
        actor = six_seven.sprite(pose, 136, mood=mood, voice=voice)
    else:
        pose = island_dancer.LEAP if mood == "warm" else island_dancer.POINT
        actor = island_dancer.sprite(pose, 143, mood=mood, voice=voice)
    game.c.screen.blit(actor, actor.get_rect(midbottom=(134, 749 - lift)))


def dialogue(game, lines, mood, age, reveal, lift=0, *, lights=None):
    """Each complete thought gets its own line, including while typing."""
    c = game.c
    count = sum(map(len, lines))
    visible = count if age is None else 6 + int(60 * age)
    talking = visible < count
    speaker(game, mood, (0, 1, 2, 1)[visible // 4 % 4] if talking else 0, lift, lights)
    c.box(BUBBLE, PAPER, SUN)
    pg.draw.polygon(c.screen, PAPER, ((212, 682), (244, 657), (244, 687)))
    c.text(game.guide.upper(), 264, 623, 19, SEA, True)
    if talking:
        c.text("Space or tap to reveal", 935, 620, 22, SEA)
        c.targets.append((BUBBLE, reveal))
    for i, line in enumerate(lines):
        c.text(line[:max(0, visible)], 264, 653 + i * 40, 30, INK)
        visible -= len(line)


def rule(kind, inputs):
    """Explain the rule that was sampled. The current switches might differ."""
    if kind == "D":
        return "Copy", f"D was {inputs}. Q copied that bit."
    if kind == "T":
        return (("Keep", "T was 0. Q kept its old value."),
                ("Flip", "T was 1. Q flipped to the opposite bit."))[inputs]
    return (
        ("Keep", "Both inputs were 0. Q stayed the same."),
        ("Reset", "J was 0 and K was 1. That reset Q to 0."),
        ("Set", "J was 1 and K was 0. That set Q to 1."),
        ("Flip", "Both inputs were 1. Q flipped to the opposite bit."),
    )[inputs]
