"""Strawberry Elephant's forest walk, trunk gestures and victory jump."""

from functools import cache, lru_cache
from math import pi, sin

import pygame as pg

from battery_quest.island.island_art import place_guide
from battery_quest.paths import ASSETS

NAME = "Strawberry Elephant"
IDLE, POINT, LEAP, STEP = range(4)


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


def _stride(t, distance, walking, talking):
    """Alternate planted and raised feet by distance so each step follows the walk."""
    if walking:
        beat = distance / 112 % 1
        return (STEP if 0.18 < beat < 0.78 else IDLE), round(6 * sin(pi * beat) ** 2)
    return (POINT if talking else IDLE), round(2 * sin(4 * t))


@cache
def story_sprite(pose, right, alert, speaking):
    """Change the brow and jaw without obscuring the eye or the ivory tusk."""
    if not (alert or speaking):
        return sprite(pose, 286, right)
    frame = poses()[pose].copy()
    brow_x, brow_y, jaw_x, jaw_y = {
        IDLE: (38, 17, 42, 30),
        POINT: (36, 19, 39, 30),
        STEP: (42, 17, 44, 29),
    }[pose]
    if alert:
        pg.draw.lines(frame, "#511629", False,
                      [(brow_x - 1, brow_y + 1), (brow_x + 2, brow_y - 1), (brow_x + 5, brow_y)])
    if speaking:
        frame.fill("#581931", (jaw_x, jaw_y, 3, 2))
        frame.fill("#fa926f", (jaw_x + 1, jaw_y + 1, 2, 1))
    width = round(286 * frame.get_width() / frame.get_height())
    image = pg.transform.scale(frame, (width, 286))
    return image if right else pg.transform.flip(image, True, False)


@cache
def reply_sprite(mood, accent, voice):
    """Curl the trunk for a question, point out a warning, or brighten at a discovery."""
    if mood == "warm" and accent:
        # Leave the raised trunk just to the left of the thought bubble.
        leap = poses()[LEAP]
        frame = pg.Surface((leap.get_width() + 4, leap.get_height()), pg.SRCALPHA)
        frame.blit(leap, (0, 0))
        return frame
    pose = POINT if mood == "alert" else IDLE
    frame = poses()[pose].copy()
    ink = "#501528"
    if mood == "warm":
        for x, y in ((40, 22), (49, 21)):
            frame.fill("#d71936", (x - 3, y - 3, 7, 7))
            pg.draw.lines(frame, ink, False, [(x - 3, y + 1), (x, y - 2), (x + 3, y + 1)], 2)
        frame.fill("#ff906d", (36, 26, 4, 2))
    elif mood == "alert":
        for x in (39, 47):
            pg.draw.lines(frame, ink, False, [(x - 3, 17), (x, 15), (x + 3, 17)], 2)
            frame.fill("#fffce3", (x, 21, 2, 2))
    else:
        pg.draw.lines(frame, ink, False, [(36, 17), (39, 14), (43, 15)], 2)
        if accent:
            frame.fill("#fffce3", (40, 21, 2, 2))
    # Leave the tusk to the right of the moving jaw.
    x = 40 if pose == POINT else 42
    if voice or mood == "curious":
        pg.draw.ellipse(frame, ink, (x - 1, 29, 4, 3 + voice))
        if voice == 2:
            frame.fill("#ff9073", (x, 32, 2, 1))
    return frame


def entrance(c, x, t, distance, walking, right, talking, *, mood=None, voice=0):
    """Walk into the clearing and raise the trunk beside the story bubble."""
    if c.reduced_motion:
        t, walking = 0, False
    pose, lift = _stride(t, distance, walking, talking and mood != "alert")
    image = story_sprite(pose, right, mood == "alert", voice == 2)
    # Anchor the body, leaving extra space for the extended trunk on either side.
    sign = 1 if right else -1
    body = x - sign * 66
    reach = sign * 24 if pose == POINT else 0
    pg.draw.ellipse(c.screen, "#48313a", (body - 110, 635, 220, 22))
    c.screen.blit(image, image.get_rect(midbottom=(body + reach, 648 - 2 * lift)))


def hint_pose(t, distance, walking, right, talking, *, mood=None, voice=0):
    """Return a compact visiting pose that stays below the playable sockets."""
    pose, lift = _stride(t, distance, walking, talking)
    if mood:
        return story_sprite(pose, right, mood == "alert", voice == 2), lift
    return sprite(pose, 144, right), lift


def point_at(c, target, t, pointer, *, clearance=None, remember=None):
    """Line up the trunk tip with the marked pin and step aside for the mouse."""
    right = target[0] > 470
    image = sprite(POINT, 146, right)
    sway = 0 if c.reduced_motion else round(3 * sin(6 * t))
    # The tip in the pointing frame is just above the elephant's eye line.
    return place_guide(c, target, pointer, image, right, 27, image.get_height() * .42,
                       clearance=clearance, sway=sway, remember=remember)


def celebrate(c, lift):
    """Spring up during the star reveal, then settle on the victory pier."""
    if c.reduced_motion:
        lift = 0
    image = sprite(LEAP if lift > 8 else IDLE, 214)
    pg.draw.ellipse(c.screen, "#40243a", (69 + lift // 2, 631, 184 - lift, 14))
    c.screen.blit(image, image.get_rect(midbottom=(161, 640 - lift)))
