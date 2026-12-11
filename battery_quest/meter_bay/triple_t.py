"""Triple T's rooftop lab poses, shared with the workbench tutorial."""

from functools import cache
from math import pi, sin

import pygame as pg

from battery_quest.workbench.tutorial import sprite as tutorial_sprite

NAME = "Triple T"


@cache
def _sprite(pose, height, right):
    """Keep the tutorial's pixel grid and facing direction at each portrait size."""
    image = tutorial_sprite(pose, left=not right)
    return pg.transform.scale(image, (round(height * 2 / 3), height))


def portrait(c, x, floor, height, t, right=True, *, pointing=False):
    """Wave to the player or turn toward the instructions in the next panel."""
    lift = 0 if c.reduced_motion else round(2 * sin(4 * t))
    image = _sprite("point" if pointing else "wave", height, right)
    pg.draw.ellipse(c.screen, "#0c0c23", (x - height // 4, floor - 4, height // 2, 8))
    c.screen.blit(image, image.get_rect(midbottom=(x, floor - lift)))


def point_at(c, target, t, pointer):
    """Line up Triple T's fingertip with the suspect probe and leave room to move it."""
    x, y = target
    right = x > 470
    image = _sprite("point", 138, right)
    gap = 24 + round(4 * sin(6 * t))
    left = x - gap - image.get_width() if right else x + gap
    rect = image.get_rect(topleft=(left, y - 56))
    if not rect.collidepoint(pointer):
        c.screen.blit(image, rect)


def hint_pose(t, distance, walking, right, talking, *, expression=None):
    """Bound onto the bench and point toward the hint while speaking."""
    if walking:
        lift = round(16 * sin(pi * distance / 104) ** 2)
        pose = "jump" if lift > 3 else "wave"
    elif expression == "pleased":
        lift = -round(4 * sin(4 * t) ** 2)
        pose = "grin"
    elif expression == "ponder":
        lift, pose = 0, "check"
    else:
        lift = round(3 * sin(4 * t))
        pose = "point" if talking else "wave"
    return _sprite(pose, 156, right), lift


def celebrate(c, lift):
    """Jump to greet each earned star and wave when the results settle."""
    image = _sprite("jump" if lift > 8 else "wave", 242, True)
    pg.draw.ellipse(c.screen, "#161335", (98 + lift // 2, 631, 126 - lift, 14))
    c.screen.blit(image, image.get_rect(midbottom=(161, 640 - lift)))
