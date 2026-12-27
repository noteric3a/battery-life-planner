"""Triple T's rooftop lab poses, shared with the workbench tutorial."""

from functools import cache
from math import pi, sin

import pygame as pg

from battery_quest.island.island_art import place_guide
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


def point_at(c, target, t, pointer, *, clearance=None):
    """Line up Triple T's fingertip with the suspect probe and leave room to move it."""
    right = target[0] > 470
    image = _sprite("point", 138, right)
    place_guide(c, target, pointer, image, right, 24, 56, clearance=clearance, sway=round(4 * sin(6 * t)))


def hint_pose(t, distance, walking, right, talking):
    """Bound onto the bench and point toward the hint while speaking."""
    if walking:
        lift = round(16 * sin(pi * distance / 104) ** 2)
        pose = "jump" if lift > 3 else "wave"
    else:
        lift = round(3 * sin(4 * t))
        pose = "point" if talking else "wave"
    return _sprite(pose, 156, right), lift


@cache
def reply_sprite(mood, accent, voice):
    """Use the tutorial's 40 by 60 grid for the eyes, brow and moving mouth."""
    if mood == "warm" and accent:
        return _sprite("jump", 156, True)
    pose = "point" if mood == "alert" else "wave"
    face = pg.transform.scale(tutorial_sprite(pose, left=False), (40, 60))
    ink, shine = "#391f1d", "#ffe4a0"
    if mood == "warm":
        for x in (14, 22):
            face.fill("#bf6e27", (x - 3, 10, 6, 5))
            pg.draw.lines(face, ink, False, [(x - 3, 13), (x, 10), (x + 2, 13)], 2)
    elif mood == "alert":
        for x in (15, 23):
            pg.draw.lines(face, ink, False, [(x - 3, 8), (x, 6), (x + 3, 8)])
    else:
        pg.draw.lines(face, ink, False, [(11, 8), (14, 6), (17, 7)], 2)
        if accent:
            face.fill(shine, (14, 11, 2, 2))
    if mood != "warm" or voice:
        face.fill("#b86020", (16, 20, 8, 5))
        if not voice and mood == "alert":
            face.fill(ink, (16, 21, 7, 2))
        else:
            pg.draw.ellipse(face, ink, (17, 20, 6, 3 + voice))
            if voice == 2:
                face.fill("#fc8561", (19, 23, 3, 1))
    return pg.transform.scale(face, (104, 156))


def celebrate(c, lift):
    """Jump to greet each earned star and wave when the results settle."""
    image = _sprite("jump" if lift > 8 else "wave", 242, True)
    pg.draw.ellipse(c.screen, "#161335", (98 + lift // 2, 631, 126 - lift, 14))
    c.screen.blit(image, image.get_rect(midbottom=(161, 640 - lift)))
