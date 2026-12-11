"""Strawberry Elephant's forest walk, trunk gestures and victory jump."""

from functools import cache, lru_cache
from math import pi, sin

import pygame as pg

from battery_quest.paths import ASSETS

NAME = "Strawberry Elephant"
IDLE, POINT, LEAP, STEP, PONDER, PLEASED = range(6)


@cache
def poses():
    """Isolate the four atlas cells and sample them on a common pixel-art grid."""
    atlas = pg.image.load(ASSETS / "strawberry-elephant.png").convert_alpha()
    w, h = atlas.get_width() // 2, atlas.get_height() // 2
    frames = []
    for i in range(4):
        cell = atlas.subsurface(i % 2 * w, i // 2 * h, w, h)
        # Ignore nearly invisible padding so the feet sit on the same baseline.
        art = cell.subsurface(cell.get_bounding_rect(128))
        width = round(54 * art.get_width() / art.get_height())
        frames.append(pg.transform.smoothscale(art, (width, 54)))
    # The big near eye and smaller far eye stay aligned with the pointing trunk.
    ponder = frames[POINT].copy()
    ponder.fill("#df4146", (36, 19, 6, 4))
    pg.draw.lines(ponder, "#5c1426", False, [(36, 22), (38, 20), (41, 21)], 2)
    pg.draw.line(ponder, "#5c1426", (45, 17), (49, 19), 2)
    pleased = frames[POINT].copy()
    for x, width, height in ((36, 6, 7), (45, 5, 5)):
        pleased.fill("#e64248", (x, 20, width, height))
        pg.draw.lines(pleased, "#541326", False, [(x, 24), (x + 2, 21), (x + width - 1, 23)], 2)
    frames.extend((ponder, pleased))
    return frames


@lru_cache(maxsize=48)
def sprite(pose, height, right=True):
    """Scale a pose to the requested height and turn its trunk toward the action."""
    frame = poses()[pose]
    width = round(height * frame.get_width() / frame.get_height())
    image = pg.transform.scale(frame, (width, height))
    return image if right else pg.transform.flip(image, True, False)


def portrait(c, x, floor, height, t, right=True):
    """Gently bob in place in the map, lesson and circuit-check panels."""
    image = sprite(IDLE, min(height, 208), right)
    lift = 0 if c.reduced_motion else round(2 * sin(4 * t))
    width = image.get_width() * 2 // 3
    pg.draw.ellipse(c.screen, "#071c32", (x - width // 2, floor - 5, width, 10))
    c.screen.blit(image, image.get_rect(midbottom=(x, floor - lift)))


def _stride(t, distance, walking, talking, expression):
    """Alternate planted and raised feet by distance so each step follows the walk."""
    if walking:
        beat = distance / 112 % 1
        return (STEP if 0.18 < beat < 0.78 else IDLE), round(6 * sin(pi * beat) ** 2)
    if expression == "pleased":
        return PLEASED, round(7 * sin(pi * (t % 0.65) / 0.65) ** 2)
    if expression == "ponder":
        return PONDER, 0
    return (POINT if talking else IDLE), round(2 * sin(4 * t))


def entrance(c, x, t, distance, walking, right, talking, *, expression=None):
    """Walk into the clearing and raise the trunk beside the story bubble."""
    if c.reduced_motion:
        t, walking = 0, False
    pose, lift = _stride(t, distance, walking, talking, expression)
    image = sprite(pose, 286, right)
    # Anchor the body, leaving extra space for the extended trunk on either side.
    sign = 1 if right else -1
    body = x - sign * 66
    reach = sign * 24 if pose in (POINT, PONDER, PLEASED) else 0
    pg.draw.ellipse(c.screen, "#48313a", (body - 110, 635, 220, 22))
    c.screen.blit(image, image.get_rect(midbottom=(body + reach, 648 - 2 * lift)))


def hint_pose(t, distance, walking, right, talking, *, expression=None):
    """Return a compact visiting pose that stays below the playable sockets."""
    pose, lift = _stride(t, distance, walking, talking, expression)
    return sprite(pose, 144, right), lift


def point_at(c, target, t, pointer):
    """Line up the trunk tip with the marked pin and step aside for the mouse."""
    x, y = target
    right = x > 470
    image = sprite(POINT, 146, right)
    gap = 27 if c.reduced_motion else 27 + round(3 * sin(6 * t))
    # The tip in the pointing frame is just above the elephant's eye line.
    left = x - gap - image.get_width() if right else x + gap
    rect = image.get_rect(topleft=(left, y - round(image.get_height() * 0.42)))
    if not rect.collidepoint(pointer):
        c.screen.blit(image, rect)


def celebrate(c, lift):
    """Spring up during the star reveal, then settle on the victory pier."""
    if c.reduced_motion:
        lift = 0
    image = sprite(LEAP if lift > 8 else IDLE, 214)
    pg.draw.ellipse(c.screen, "#40243a", (69 + lift // 2, 631, 184 - lift, 14))
    c.screen.blit(image, image.get_rect(midbottom=(161, 640 - lift)))
