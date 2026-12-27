"""Ballerina Coppachina's four poses, all on one consistent pixel grid."""

from functools import cache
from math import pi, sin

import pygame as pg

from battery_quest.island.island_art import place_guide
from battery_quest.paths import ASSETS

NAME = "Ballerina Coppachina"
IDLE, POINT, LEAP, STEP = range(4)
MOUTH = ((20, 22), (25, 22), (27, 20), (28, 21))


@cache
def poses():
    """Cut the dancer's four poses from the sprite atlas at a shared scale."""
    atlas = pg.image.load(ASSETS / "coppachina.png").convert_alpha()
    w, h = atlas.get_width() // 2, atlas.get_height() // 2
    cells = [atlas.subsurface(i % 2 * w, i // 2 * h, w, h) for i in range(4)]
    frames = [cell.subsurface(cell.get_bounding_rect(128)) for cell in cells]
    # Use the same scale for all poses so the cup stays the same size during a leap.
    unit = 64 / frames[IDLE].get_height()
    return [pg.transform.smoothscale_by(image, unit) for image in frames]


@cache
def sprite(pose, height, right=True, *, mood=None, voice=0):
    """Ink expressions before scaling and turning the selected dance pose."""
    frame = expression(pose, mood, voice) if mood else poses()[pose]
    image = pg.transform.scale_by(frame, height / 64)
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


def expression(pose, mood, voice):
    """Ink the cup's face on the atlas grid, so the lip stays with the dance pose."""
    face = poses()[pose].copy()
    x, y = MOUTH[pose]
    ink, rim = "#573126", "#edbb91"
    if voice or mood == "alert":
        face.fill(rim, (x - 3, y - 1, 7, 3))
        if voice == 2:
            pg.draw.ellipse(face, ink, (x - 2, y - 1, 5, 4))
            face.fill("#c26651", (x - 1, y + 1, 3, 1))
        elif voice:
            pg.draw.line(face, ink, (x - 2, y), (x + 2, y))
        else:
            pg.draw.lines(face, ink, False, [(x - 2, y + 1), (x, y), (x + 2, y + 1)])
    elif mood == "warm":
        pg.draw.lines(face, ink, False, [(x - 3, y - 1), (x - 1, y + 1), (x + 1, y + 1), (x + 3, y - 1)])
    return face


@cache
def reply_sprite(pose, mood, voice):
    """Use the same 64-pixel stage for a planted foot and a leap."""
    frame = expression(pose, mood, voice)
    stage = pg.Surface((48, 64), pg.SRCALPHA)
    stage.blit(frame, frame.get_rect(midtop=(24, 0)))
    return stage


def hint_pose(t, distance, walking, right, talking, height=155, *, mood=None, voice=0):
    """Choose a step, leap or pointing pose for a guide entrance."""
    pose, lift = IDLE, 0
    if walking:
        # Keep the original dance tempo during the faster story entrance.
        beat = (distance / (225 if mood else 180)) % 1
        pose = LEAP if 0.20 < beat < 0.79 else STEP
        lift = round(height * 0.126 * sin(pi * beat) ** 2)
    elif talking:
        pose = POINT
    return sprite(pose, height, right, mood=mood, voice=voice), lift


def entrance(c, x, t, distance, walking, right, talking, *, mood=None, voice=0):
    """Step onto the stage, leap into place, then face the dialogue bubble."""
    image, lift = hint_pose(t, distance, walking, right, talking, 348, mood=mood, voice=voice)
    pg.draw.ellipse(c.screen, "#48313a", (x - 92 + lift // 2, 636, 184 - lift, 21))
    y = 300 - lift - round(3 * sin(t * 4))
    c.screen.blit(image, image.get_rect(midtop=(x, y)))


def point_at(c, target, t, pointer, *, clearance=None, remember=None):
    """Keep her outstretched hand beside the ring and move aside for the mouse."""
    right = target[0] > 470
    image = sprite(POINT, 164, right)
    return place_guide(c, target, pointer, image, right, 26, 65,
                       clearance=clearance, sway=round(4 * sin(6 * t)), remember=remember)


def celebrate(c, lift):
    """The pointed toes leave the pier on each star's approach."""
    image = sprite(LEAP if lift > 8 else STEP, 236)
    pg.draw.ellipse(c.screen, "#40243a", (98 + lift // 2, 631, 126 - lift, 14))
    c.screen.blit(image, image.get_rect(midtop=(161, 402 - lift)))
