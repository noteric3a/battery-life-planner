"""Six Seven, the aurora station penguin. Draw the two mittens independently."""

from functools import cache
from math import sin

import pygame as pg

from battery_quest.island.island_art import place_guide

NAME = "Six Seven"
IDLE, LEFT, RIGHT, CHEER, POINT, DOWN = range(6)
SIGNALS = {"00": DOWN, "01": RIGHT, "11": CHEER, "10": LEFT}
INK, BLUE, DARK = "#120f32", "#35497b", "#24345a"
ICE, SNOW, FOAM = "#8acfe5", "#fffbe4", "#c6f9fa"
RED, ROSE, PEACH = "#ae2a54", "#fa495e", "#ff9c78"
SUN, GOLD = "#fff485", "#ffab30"


def mitten(s, x, y, direction):
    """A turned-up palm with a gold cuff and separate thumb."""
    arm = [(30 if direction < 0 else 50, 44), (x - direction * 5, y + 9), (x, y + 3)]
    for col, width in ((INK, 11), (BLUE, 7), (DARK, 4)):
        pg.draw.lines(s, col, False, arm, width)
    for dx, dy, w, h, col in (
        (-5, 3, 11, 6, INK), (-4, 4, 9, 3, GOLD), (-3, 4, 6, 1, SUN),
        (-10, -4, 21, 8, INK), (-8, -6, 17, 12, INK), (-8, -3, 17, 6, ICE),
        (-7, -4, 15, 5, SNOW), (-8, -3, 4, 3, FOAM),
    ):
        s.fill(col, (x + dx, y + dy, w, h))
    pg.draw.circle(s, INK, (x - 6 * direction, y - 5), 4)
    pg.draw.circle(s, SNOW, (x - 6 * direction, y - 5), 2)


@cache
def frame(pose, right, blink, talking, mood=None, voice=0):
    s = pg.Surface((81, 70), pg.SRCALPHA)
    oval = lambda color, *r: pg.draw.ellipse(s, color, r)
    # Each mitten can move independently. Rest both at mid-height between waves.
    high, low = 31, 47
    for d in (-1, 1):
        lift = pose == CHEER or (pose == LEFT and d < 0) or (pose == RIGHT and d > 0)
        y = high if lift else low if pose in (LEFT, RIGHT, DOWN) else 39
        if pose == POINT and right == (d > 0):
            y = 27
        mitten(s, 40 + 29 * d, y, d)
        x = 40 + 10 * d
        oval(INK, x - 10, 59, 21, 11)
        oval(GOLD, x - 8, 60, 17, 8)
        s.fill(SUN, (x - 5, 63, 8, 2))
    oval(INK, 20, 30, 41, 36)
    oval(BLUE, 22, 32, 37, 31)
    oval(DARK, 25, 32, 31, 31)
    # A varsity jersey with a hand-lettered 67. Never mirror the numerals.
    s.fill(INK, (23, 44, 35, 17))
    s.fill("#008a9f", (24, 45, 33, 15))
    s.fill("#15caba", (27, 45, 26, 14))
    for x, rows in ((32, (7, 4, 7, 5, 7)), (42, (7, 1, 1, 2, 2))):
        for j, bits in enumerate(rows):
            for i in range(3):
                if bits & (4 >> i):
                    s.fill(DARK, (x + i * 2, 49 + j * 2, 3, 3))
                    s.fill(SNOW, (x + i * 2, 48 + j * 2, 2, 2))
    oval(INK, 17, 9, 47, 39)
    oval(BLUE, 19, 10, 43, 35)
    oval(DARK, 20, 14, 41, 31)
    dx = 2 if right else -2
    for d in (-1, 1):
        x = 40 + d * 9 + dx
        oval(ICE, x - 10, 20, 21, 24)
        oval(SNOW, x - 9, 20, 19, 22)
    oval(SNOW, 27 + dx, 30, 27, 12)
    opening = voice or 3 * int(talking)
    smiling = (pose == CHEER and not mood) or ((pose == CHEER or mood == "warm") and not opening)
    for d in (-1, 1):
        x = 40 + d * 10 + dx
        s.fill(PEACH, (x - 3 + d * 2, 35, 6, 2))
        if blink or smiling:
            pg.draw.lines(s, INK, False, [(x - 3, 31), (x, 28), (x + 3, 31)], 2)
        else:
            s.fill(INK, (x - 2, 25, 6, 9))
            s.fill(SNOW, (x - 1, 26, 3, 3))
            s.fill(BLUE, (x, 32, 3, 1))
            if mood == "alert":
                pg.draw.line(s, INK, (x - 4, 24 - d), (x + 4, 24 + d), 2)
    x = 40 + dx
    oval(INK, x - 7, 31, 15, 8 + opening)
    oval(GOLD, x - 6, 32, 13, 5)
    s.fill(SUN, (x - 4, 33, 6, 2))
    if opening:
        s.fill(ROSE, (x - 3, 39 if talking else 37 + voice, 7, 2 if talking else 1))
    # Pom-pom, ribbed knit cap, and ear protectors.
    oval(INK, 18, 4, 45, 19)
    oval(RED, 20, 6, 41, 17)
    oval(ROSE, 23, 6, 34, 15)
    oval(INK, 26, 0, 14, 10)
    oval(SUN, 28, 1, 10, 7)
    for x in range(25, 59, 6):
        s.fill(PEACH, (x, 11 + abs(x - 40) // 5, 2, 5))
    for rect, ink in (((16, 16, 49, 8), INK), ((18, 17, 45, 5), ROSE), ((19, 17, 41, 2), PEACH)):
        s.fill(ink, rect)
    for x in (16, 57):
        s.fill(INK, (x, 22, 9, 14))
        s.fill(RED, (x + 1, 23, 7, 11))
        s.fill(ROSE, (x + 2, 23, 5, 8))
        s.fill(SUN, (x + 3, 25, 3, 4))
    return s


@cache
def sprite(pose, height, right=True, blink=False, talking=False, mood=None, voice=0):
    return pg.transform.scale_by(frame(pose, right, blink, talking, mood, voice), height / 70)


def hint_pose(t, distance, walking, right, talking, height=155, *, mood=None, voice=0):
    phase = distance / 35 if walking else 5 * t
    pose = (IDLE, LEFT, IDLE, RIGHT)[int(phase) % 4]
    speaking = mood is None and talking and int(t * 7) % 2 == 1
    image = sprite(pose, height, right, t % 3.7 > 3.54, speaking, mood, voice)
    return image, round(height * (0.07 if walking else 0.02) * abs(sin(phase)))


def portrait(c, x, floor, height, t, *, right=True):
    image, lift = hint_pose(0 if c.reduced_motion else t, 0, False, right, False, height)
    pg.draw.ellipse(c.screen, INK, (x - height // 3, floor - 6, 2 * height // 3, 12))
    c.screen.blit(image, image.get_rect(midbottom=(x, floor - lift)))


def signal(c, x, floor, height, pair, t=0, *, talking=False, mood=None, voice=0):
    """The left mitten represents L1, the right L0. Lift both together for 11."""
    speaking = talking and int(t * 7) % 2 == 1
    image = sprite(SIGNALS[pair], height, False, t % 3.7 > 3.54, speaking, mood, voice)
    pg.draw.ellipse(c.screen, INK, (x - height // 3, floor - 6, 2 * height // 3, 12))
    c.screen.blit(image, image.get_rect(midbottom=(x, floor)))


def entrance(c, x, t, distance, walking, right, talking, *, mood=None, voice=0):
    image, lift = hint_pose(t, distance, walking, right, talking and not mood, 322, mood=mood, voice=voice)
    pg.draw.ellipse(c.screen, INK, (x - 111, 638, 222, 22))
    c.screen.blit(image, image.get_rect(midbottom=(x, 649 - lift)))


def point_at(c, target, t, pointer, *, clearance=None, remember=None):
    right = target[0] > 470
    image = sprite(POINT, 140, right)
    return place_guide(c, target, pointer, image, right, 28, image.get_height() // 2 - 16,
                       clearance=clearance, remember=remember)


def celebrate(c, lift):
    image = sprite(CHEER, 231)
    pg.draw.ellipse(c.screen, INK, (86, 631, 151, 14))
    c.screen.blit(image, image.get_rect(midbottom=(161, 640 - lift)))
