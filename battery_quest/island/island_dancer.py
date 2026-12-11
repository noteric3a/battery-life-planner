"""Ballerina Coppachina's four poses, all on one consistent pixel grid."""

from functools import cache
from math import pi, sin

import pygame as pg

from battery_quest.paths import ASSETS

NAME = "Ballerina Coppachina"
IDLE, POINT, LEAP, STEP, FOCUS, SMILE = range(6)


@cache
def poses():
    """Cut the dancer's four poses from the sprite atlas at a shared scale."""
    atlas = pg.image.load(ASSETS / "coppachina.png").convert_alpha()
    w, h = atlas.get_width() // 2, atlas.get_height() // 2
    cells = [atlas.subsurface(i % 2 * w, i // 2 * h, w, h) for i in range(4)]
    frames = [cell.subsurface(cell.get_bounding_rect(128)) for cell in cells]
    # Use the same scale for all poses so the cup stays the same size during a leap.
    unit = 64 / frames[IDLE].get_height()
    frames = [pg.transform.smoothscale_by(image, unit) for image in frames]
    focus = frames[POINT].copy()
    focus.fill("#f0bb90", (17, 15, 6, 3))
    pg.draw.lines(focus, "#70412f", False, [(16, 15), (18, 14), (22, 16)], 2)
    pg.draw.line(focus, "#70412f", (29, 13), (32, 14), 2)
    smile = frames[POINT].copy()
    for x, y, width in ((16, 15, 8), (28, 14, 5)):
        smile.fill("#f0be93", (x, y, width, 6))
        pg.draw.lines(smile, "#734633", False, [(x, y + 4), (x + 3, y + 2), (x + width - 1, y + 4)])
    frames.extend((focus, smile))
    return frames


@cache
def sprite(pose, height, right=True):
    """Scale the selected dance pose and turn it toward the active scene."""
    image = pg.transform.scale_by(poses()[pose], height / 64)
    return image if right else pg.transform.flip(image, True, False)


def portrait(c, x, floor, height, t, right):
    """Balance on pointe, with a little curl of rising steam."""
    t = 0 if c.reduced_motion else t
    lift = round(2 * sin(4 * t))
    image = sprite(IDLE, height, right)
    rect = image.get_rect(midbottom=(x, floor - lift))
    pg.draw.ellipse(c.screen, "#071c32", (x - 36, floor - 4, 72, 9))
    c.screen.blit(image, rect)
    for j in range(5):
        dx = round(4 * sin(3 * t + j))
        c.box((x + dx, rect.top - 3 * j - 2, 4, 3), "#afc2c9")


def hint_pose(t, distance, walking, right, talking, height=155, *, expression=None):
    """Choose a step, leap or pointing pose for a guide entrance."""
    pose, lift = IDLE, 0
    if walking:
        beat = (distance / 180) % 1
        pose = LEAP if 0.20 < beat < 0.79 else STEP
        lift = round(height * 0.126 * sin(pi * beat) ** 2)
    elif expression == "pleased":
        pose, lift = SMILE, -round(5 * sin(4 * t) ** 2)
    elif expression == "ponder":
        pose = FOCUS
    elif talking:
        pose = POINT
    return sprite(pose, height, right), lift


def entrance(c, x, t, distance, walking, right, talking, *, expression=None):
    """Step onto the stage, leap into place, then face the dialogue bubble."""
    image, lift = hint_pose(t, distance, walking, right, talking, 348, expression=expression)
    pg.draw.ellipse(c.screen, "#48313a", (x - 92 + lift // 2, 636, 184 - lift, 21))
    y = 300 - lift - round(3 * sin(t * 4))
    c.screen.blit(image, image.get_rect(midtop=(x, y)))


def point_at(c, target, t, pointer):
    """Keep her outstretched hand beside the ring and move aside for the mouse."""
    x, y = target
    right = x > 470
    image = sprite(POINT, 164, right)
    gap = 26 + round(4 * sin(6 * t))
    left = x - gap - image.get_width() if right else x + gap
    rect = image.get_rect(topleft=(left, y - 65))
    if rect.collidepoint(pointer):
        return
    c.screen.blit(image, rect)


def celebrate(c, lift):
    """The pointed toes leave the pier on each star's approach."""
    image = sprite(LEAP if lift > 8 else STEP, 236)
    pg.draw.ellipse(c.screen, "#40243a", (98 + lift // 2, 631, 126 - lift, 14))
    c.screen.blit(image, image.get_rect(midtop=(161, 402 - lift)))
