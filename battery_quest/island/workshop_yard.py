"""An animated coastal railway linking the FPGA workshop stations."""

from functools import cache, partial
from math import cos, pi, sin

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.console import GOLD, INK, TILE, WHITE
from battery_quest.island.island_art import EDGE, SEA, SUN, center, star
from battery_quest.island.yard_art import shop_sign


CENTERS = (31, 94, 157, 219, 282, 345)
CLOCK_STOP, GROVE_STOP = 4, 5
STOPS = tuple(pg.Rect(76 + x * 3 - 85, 488, 170, 83) for x in CENTERS)
HOUSES = tuple(pg.Rect(rect.x, top, rect.w, 459 - top)
               for rect, top in zip(STOPS, (247, 240, 223, 234, 203, 213), strict=True))
NIGHT, SHADOW, CREAM = "#161e3d", "#2a3657", "#fff2bc"
TEAL, LIME, AMBER = "#168594", "#9df5c6", "#faa456"


def guide(focus, complete):
    clues = (
        ("Two lights trade places on one Tick. Can you predict both lights?",
         "Q shows the bit a chip remembers. D takes in the next 0 or 1.",
         "Trace both wires. On a Tick, both chips read D before either light changes."),
        ("Plan a ferry trip. Visit four stops once each and loop back home.",
         "Each stop has two digits. Can you spot the difference between 01 and 10?",
         "Pick one place to go after 00. Each row of your plan needs a next stop."),
        ("Part of each number is wrong. Can you fix the station sign?",
         "Each of the seven bars has a switch. Which bar turns this 6 into an 8?",
         "Try a change on the draft sign first. Load copies your fixes to the live sign."),
        ("Each parcel carries a 0 or a 1. Can you line up three to match a ferry code?",
         "Each Tick brings a parcel in on the left and sends one out on the right.",
         "Trace the 1 on a Tick. Each spot takes the parcel its neighbor had before."),
        ("Help the tower visit 0, 1, 2 and 3 in a loop. Try counting up or down.",
         "A Tick with T at 0 holds the old bit. With T at 1 it flips the bit.",
         "Both chips read the old bits. What if they both flip on one Tick?"),
        ("Try each pair of switches with the light starting off and starting on.",
         "J and K set a rule. The light can change only when you Tick.",
         "Try both starts with the same switches. Does the light end up the same way?"),
    )[focus]
    if complete:
        return "cheer", ("All six badges! Pick a station to revisit. Reset starts a fresh try.", *clues[1:])
    return "hello", clues


def badges(c, completed, current, age):
    for i, earned in enumerate(completed):
        x = 588 + i * 42
        c.box((x - 19, 48, 38, 38), SEA, SUN if i == current else EDGE)
        if earned:
            star(c.screen, x, 66, 15, 1)
            if i == current and age is not None and 0 <= age < .65:
                t = age / .65
                for j in range(8):
                    a = j * pi / 4
                    px = x + round(cos(a) * (16 + t * 15))
                    py = 66 + round(sin(a) * (15 + t * 16))
                    r = 1 + round(2 * (1 - t))
                    c.box((px - r, py - r, 2*r, 2*r), CREAM if j % 2 else GOLD)
        else:
            center(c, i + 1, (x, 68), 17, WHITE, True)


def _tree(s, x, y, size):
    s.fill(SHADOW, (x - 1, y - size, 3, size))
    for k in range(3):
        h = size // 2
        top = y - size - 5 + k * (size // 4)
        pg.draw.polygon(s, "#154753", [(x, top), (x + h // 2, top + h), (x - h // 2, top + h)])
        pg.draw.polygon(s, "#297967", [(x, top), (x - h // 2, top + h), (x, top + h - 3)])
        pg.draw.line(s, "#7fbe76", (x, top), (x - h // 3, top + h - 4))


def _house(s, x, index):
    """Tile roofs and distinct lit signs identify the island workshops."""
    dark, base, shine = (("#8d3748", "#d84d4c", "#ff9257"),
                         ("#224668", "#217580", "#5ad4ac"),
                         ("#433464", "#77589d", "#c991da"),
                         ("#5e4a35", "#a66c45", "#f1c771"))[index]
    if index == 0:
        s.fill(NIGHT, (x - 35, 31, 11, 20))
        s.fill("#af5260", (x - 33, 33, 7, 15))
        s.fill("#ff9257", (x - 36, 30, 13, 3))
    elif index == 1:
        for dx in (-32, 29):
            s.fill(NIGHT, (x + dx, 29, 5, 23))
            s.fill(TEAL, (x + dx + 1, 30, 3, 18))
            s.fill(LIME, (x + dx - 2, 27, 9, 4))
    elif index == 2:
        s.fill(NIGHT, (x - 4, 22, 8, 11))
        s.fill("#9e8fbe", (x - 1, 20, 2, 12))
        s.fill(shine, (x - 8, 22, 16, 2))
        s.fill(CREAM, (x + 6, 20, 2, 2))
    else:
        s.fill(NIGHT, (x + 28, 25, 6, 24))
        s.fill(AMBER, (x + 30, 26, 2, 20))
        s.fill(NIGHT, (x + 25, 24, 17, 4))
        s.fill(CREAM, (x + 28, 24, 12, 1))
        s.fill(NIGHT, (x + 39, 27, 2, 8))
        s.fill(AMBER, (x + 37, 33, 6, 5))
    for dx in (-29, 19):
        s.fill(NIGHT, (x + dx, 41, 10, 15))
        s.fill("#9d5752", (x + dx + 2, 43, 6, 12))
        s.fill(CREAM, (x + dx, 40, 10, 2))
    s.fill(NIGHT, (x - 38, 55, 77, 27))
    s.fill("#db8853", (x - 36, 58, 73, 21))
    for dx in (-30, -18, 18, 30):
        s.fill(CREAM, (x + dx - 5, 60, 11, 18))
        s.fill(SHADOW, (x + dx - 4, 61, 9, 15))
        for i in (-3, 1):
            for j in (62, 68):
                s.fill("#ffe895" if j == 62 else AMBER, (x + dx + i, j, 3, 5))
    for row in range(7):
        w = 30 + 2 * row
        s.fill(NIGHT, (x - w - 2, 42 + row * 2, 2 * w + 5, 6))
        s.fill(dark, (x - w, 43 + row * 2, 2 * w + 1, 3))
        for j in range(-w, w - 3, 6):
            s.fill(shine if row % 3 == 0 else base, (x + j, 43 + row * 2, 5, 2))
    s.fill(NIGHT, (x - 12, 58, 25, 24))
    for j in (-10, 1):
        s.fill(dark, (x + j, 60, 10, 20))
        s.fill(shine, (x + j, 60, 10, 2))
        s.fill(CREAM, (x + j + 2, 64, 6, 6))


def _tower(s, x):
    """A tall copper-roofed station with room for the working dial."""
    s.fill(NIGHT, (x - 26, 70, 52, 13))
    s.fill("#536785", (x - 24, 72, 48, 9))
    s.fill("#9aaeb7", (x - 24, 72, 48, 2))
    s.fill(NIGHT, (x - 19, 34, 38, 43))
    s.fill("#838c9f", (x - 17, 37, 34, 37))
    s.fill("#586983", (x + 12, 39, 5, 35))
    s.fill("#acbcc2", (x - 16, 40, 4, 33))
    for y in (52, 58, 64, 70):
        s.fill("#697b91", (x - 16, y, 32, 1))
        for dx in (-13 + y % 4, 7 - y % 4):
            s.fill("#697b91", (x + dx, y, 1, 4))
    for dx in (-15, 11):
        s.fill(NIGHT, (x + dx, 57, 5, 11))
        s.fill(AMBER, (x + dx + 1, 59, 3, 7))
    s.fill(NIGHT, (x - 8, 63, 16, 16))
    s.fill("#496f76", (x - 6, 65, 12, 13))
    s.fill("#b8d3cb", (x - 5, 66, 2, 10))
    s.fill(AMBER, (x + 3, 71, 2, 2))
    s.fill(NIGHT, (x - 22, 29, 44, 8))
    for y, width, color in ((17, 12, "#3d6474"), (20, 19, "#467f80"), (23, 24, "#258083"),
                            (26, 31, "#206475"), (29, 40, "#20596b"), (32, 43, "#193e5b")):
        s.fill(NIGHT, (x - width // 2 - 1, y, width + 2, 5))
        s.fill(color, (x - width // 2, y, width, 3))
        s.fill("#8ac5ad", (x - width // 2 + 2, y, width // 2, 1))
    s.fill(NIGHT, (x - 2, 14, 5, 6))
    s.fill(GOLD, (x - 1, 14, 3, 3))
    s.fill(NIGHT, (x - 21, 49, 42, 5))
    s.fill("#c8854d", (x - 19, 50, 38, 2))


def _clock(s, x, focus, age):
    y = 40
    surround = ((-14, -8), (-8, -14), (8, -14), (14, -8), (14, 8), (8, 14), (-8, 14), (-14, 8))
    pg.draw.polygon(s, NIGHT, [(x + dx, y + dy) for dx, dy in surround])
    pg.draw.circle(s, "#b57450", (x, y), 13)
    pg.draw.circle(s, GOLD if focus else "#d7975a", (x, y), 11)
    pg.draw.circle(s, CREAM if focus else "#e8cf9b", (x, y), 9)
    for dx, dy in ((0, -7), (7, 0), (0, 7), (-7, 0)):
        s.fill("#a17460", (x + dx - 1, y + dy - 1, 2, 2))
    pg.draw.line(s, "#417a7f", (x, y), (x - 4, y - 3), 2)
    if age is not None:
        tick = max(0, age - .32) / .76
        step = 1 - (1 - min(1, tick % 1 * 4)) ** 3
        angle = (int(tick) + step) * pi / 2
    else:
        angle = 0
    tip = x + round(sin(angle) * 7), y - round(cos(angle) * 7)
    pg.draw.line(s, NIGHT, (x, y), tip, 2)
    s.fill("#a25247", (x - 1, y - 1, 3, 3))
    s.fill(CREAM, (x, y, 1, 1))


def _grove(s, x):
    """An amber-lit observatory set into a stand of firs."""
    _tree(s, x - 26, 81, 37)
    _tree(s, x + 22, 81, 42)
    _tree(s, x + 28, 81, 25)
    s.fill(NIGHT, (x - 24, 71, 49, 10))
    s.fill("#896046", (x - 22, 73, 45, 5))
    s.fill("#dab272", (x - 22, 73, 45, 1))
    for dx in (-17, 14):
        s.fill("#5a4439", (x + dx, 76, 4, 5))
    s.fill(NIGHT, (x - 22, 51, 45, 23))
    s.fill("#366951", (x - 20, 53, 41, 19))
    s.fill("#184f45", (x - 20, 64, 41, 7))
    for dx in (-16, 9):
        s.fill(NIGHT, (x + dx - 1, 56, 10, 12))
        s.fill(AMBER, (x + dx, 57, 8, 10))
        s.fill(CREAM, (x + dx + 1, 57, 6, 4))
        s.fill("#835645", (x + dx + 3, 57, 1, 10))
    s.fill(NIGHT, (x - 6, 57, 12, 17))
    s.fill("#8bb7a4", (x - 4, 59, 8, 13))
    s.fill("#2a665a", (x - 3, 60, 6, 12))
    s.fill(CREAM, (x + 1, 65, 2, 1))
    for y, half in ((35, 7), (38, 13), (42, 17), (46, 20)):
        s.fill(NIGHT, (x - half - 2, y, 2 * half + 5, 8))
        s.fill("#337d6c", (x - half, y + 2, 2 * half + 1, 6))
        s.fill("#8fca9d", (x - half + 1, y + 2, half + 1, 1))
    pg.draw.line(s, "#174f4b", (x + 4, 38), (x + 10, 51), 2)
    pg.draw.line(s, LIME, (x - 5, 38), (x - 10, 50), 2)
    s.fill(NIGHT, (x - 24, 51, 49, 5))
    s.fill("#c78655", (x - 21, 51, 43, 2))
    pg.draw.line(s, NIGHT, (x + 5, 37), (x + 16, 25), 7)
    pg.draw.line(s, "#d79b60", (x + 5, 35), (x + 15, 25), 4)
    pg.draw.line(s, NIGHT, (x + 13, 22), (x + 20, 28), 4)
    pg.draw.line(s, LIME, (x + 15, 22), (x + 20, 26), 2)
    for dx, y in ((-30, 73), (-25, 78), (20, 76), (25, 71)):
        s.fill("#b5cc77", (x + dx, y, 4, 1))


def _firefly(s, x, age):
    """Let the bright lantern and wings read separately at small sizes."""
    t = 0 if age is None else max(0, age) * 4
    fx = x - 12 + round(7 * sin(t))
    fy = 26 + round(4 * sin(t * 1.7))
    glow = 5 + round((1 + sin(t * 2)) / 2)
    pg.draw.circle(s, "#b58b69", (fx, fy + 1), glow)
    pg.draw.circle(s, "#ebae61", (fx, fy + 2), 4)
    s.fill(NIGHT, (fx - 3, fy - 1, 7, 6))
    s.fill(GOLD, (fx - 2, fy + 1, 5, 3))
    s.fill(CREAM, (fx - 1, fy + 1, 3, 2))
    lift = 1 + round((1 + sin(t * 6)) / 2)
    s.fill(NIGHT, (fx - 6, fy - lift - 2, 5, 4))
    s.fill(NIGHT, (fx + 2, fy - lift - 2, 5, 4))
    s.fill("#bce9bf", (fx - 5, fy - lift - 1, 4, 2))
    s.fill("#bce9bf", (fx + 2, fy - lift - 1, 4, 2))
    for i, (dx, dy) in enumerate(((-28, 39), (-22, 44), (23, 34), (28, 45))):
        spark = sin(t * 2 + i * 1.5)
        s.fill(GOLD if spark > .2 else "#c28e69", (x + dx, dy, 2, 2))


@cache
def _coast():
    s = pg.Surface((376, 136))
    for i, sky in enumerate(("#575397", "#8069a4", "#bb779c", "#ea908b", "#ffb87c", "#ffde99")):
        s.fill(sky, (0, 11 * i, 376, 11))
    pg.draw.circle(s, "#ffbc76", (248, 35), 18)
    pg.draw.circle(s, CREAM, (248, 35), 14)
    for x, y, w in ((11, 17, 35), (94, 29, 51), (145, 13, 41), (221, 43, 44), (281, 17, 41), (340, 23, 38)):
        for offset, color in ((2, "#ac728b"), (0, "#ffb88b")):
            for dx, dy, width in ((0, 0, w), (5, -2, w - 10), (13, -5, 10), (21, -3, 9)):
                s.fill(color, (x + dx, y + dy + offset, width, 3))
        s.fill(CREAM, (x + 14, y - 5, 8, 1))
    for y, amp, col in ((44, 9, "#906285"), (53, 6, "#594f78"), (59, 4, "#40567b")):
        for x in range(0, 376, 2):
            h = y + round(amp * (sin(x / 17 + y) + .46 * cos(x / 7)))
            s.fill(col, (x, h, 2, 70 - h))
    s.fill("#3686a4", (0, 63, 376, 24))
    for i in range(62):
        x, y = i * 97 % 376, 64 + i * 7 % 17
        s.fill("#73c3c3" if abs(x - 248) > 17 else SUN, (x, y, i % 9 + 3, 1))
    for x in (0, 11, 22, 97, 109, 120, 143, 153, 217, 226, 263, 276, 347, 359, 374):
        _tree(s, x, 81, 15 + x * 7 % 24)
    for index, x in enumerate(CENTERS[:CLOCK_STOP]):
        facade = pg.Surface((96, 83), pg.SRCALPHA)
        _house(facade, 48, index)
        s.blit(pg.transform.scale(facade, (58, 83)), (x - 29, 0))
    _tower(s, CENTERS[CLOCK_STOP])
    _grove(s, CENTERS[GROVE_STOP])
    s.fill(NIGHT, (0, 81, 376, 55))
    s.fill("#e3af71", (0, 81, 376, 2))
    s.fill("#a8664c", (0, 83, 376, 9))
    for x in range(0, 376, 11):
        s.fill("#6e4744", (x, 83, 2, 9))
        s.fill("#e7a966", (x + 3, 85, 5, 1))
        s.fill("#845549", (x + 2, 97, 7, 5))
    for y in (93, 100):
        s.fill("#a69db3", (0, y, 376, 3))
        s.fill("#f1d5ad", (0, y, 376, 1))
    s.fill("#234558", (0, 105, 376, 31))
    for x in range(0, 376, 7):
        s.fill("#326376", (x, 106, 3, 28))
    return s


def _engine(s, x, now, moving):
    """Short brass shunter. The driving rod and wheels move together."""
    for dx, y, w, h, color in (
        (-21, 71, 21, 20, NIGHT), (-19, 73, 17, 17, TEAL), (-23, 69, 24, 4, NIGHT),
        (-22, 69, 22, 2, SUN), (-17, 75, 12, 8, NIGHT), (-16, 76, 10, 6, LIME),
        (-12, 76, 2, 6, TEAL), (10, 70, 6, 12, NIGHT), (8, 68, 10, 4, NIGHT),
        (9, 68, 8, 2, AMBER), (-4, 77, 26, 14, NIGHT), (-2, 79, 21, 9, "#de5149"),
        (-2, 79, 21, 3, "#ff8c56"), (4, 79, 3, 9, SUN), (16, 79, 3, 9, AMBER),
        (19, 80, 4, 4, CREAM), (-24, 88, 49, 4, NIGHT), (-23, 89, 47, 2, AMBER),
    ):
        s.fill(color, (x + dx, y, w, h))
    for dx in (-14, 0, 14):
        for rad, color in ((5, NIGHT), (3, "#8186aa"), (2, SHADOW)):
            pg.draw.circle(s, color, (x + dx, 91), rad)
    phase = x / 5 if moving else 0
    s.fill(CREAM, (x - 14 + round(2 * cos(phase)), 90 + round(2 * sin(phase)), 29, 2))
    for i in range(3):
        p = (now * .65 + i / 3) % 1
        cx, cy = x + 13 - round(p * 15), 66 - round(6 * p)
        if p < .85:
            pg.draw.circle(s, "#ffe5c4", (cx, cy), 1 + round(2 * p))


def _sign_button(c, rect, i, title, bright, select):
    c.button(rect, "", select, GOLD if bright else TILE)
    pressed = c.press_point and rect.collidepoint(c.press_point)
    depth = board_buttons.face_depth(c.press_age if pressed and not c.reduced_motion else None)
    y = rect.centery - 1 + depth
    c.box((rect.x + 11, y - 19, 36, 38), NIGHT, CREAM if bright else EDGE)
    center(c, i + 1, (rect.x + 29, y + 1), 20, SUN if bright else WHITE, True)
    first, last = title.split(" ", 1) if i == 0 else title.rsplit(" ", 1)
    for line, dy in ((first, -15), (last, 14)):
        center(c, line, (rect.x + 105, y + dy), 25, INK if bright else WHITE)


def draw(c, stations, completed, focus, visit):
    scene = _coast().copy()
    now = 0 if c.reduced_motion else c.animation_time
    train = c.menu.motion(c, "yard train", CENTERS[focus], .52)
    position = round(train.value(c.animation_time))
    for i, x in enumerate(CENTERS[:CLOCK_STOP]):
        shop_sign(scene, x, i, now - train.start if i == focus and not c.reduced_motion else None)
    tower_focused = focus == CLOCK_STOP
    dial = c.menu.motion(c, "yard clock", int(tower_focused))
    clock_age = now - dial.start if tower_focused and not c.reduced_motion else None
    _clock(scene, CENTERS[CLOCK_STOP], tower_focused, clock_age)
    grove_focused = focus == GROVE_STOP
    fly = c.menu.motion(c, "yard firefly", int(grove_focused))
    fly_age = now - fly.start if grove_focused and not c.reduced_motion else None
    _firefly(scene, CENTERS[GROVE_STOP], fly_age)
    for i, x in enumerate(CENTERS):
        if i == focus:
            y = 5 + round(sin(now * 5))
            for offset, color in ((2, NIGHT), (0, SUN)):
                pg.draw.polygon(scene, color, [(x - 7, y + offset), (x + 7, y + offset), (x, y + 7 + offset)])
        for dx in (-27, 27):
            scene.fill(NIGHT, (x + dx, 69, 2, 13))
            scene.fill(NIGHT, (x + dx - 2, 64, 6, 7))
            scene.fill(LIME if completed[i] else AMBER, (x + dx - 1, 65, 4, 4))
    _engine(scene, position, now, position != CENTERS[focus])
    c.screen.blit(pg.transform.scale_by(scene, 3), (76, 168))
    pg.draw.rect(c.screen, EDGE, (75, 166, 1130, 412), 2)
    for i, (rect, station) in enumerate(zip(STOPS, stations, strict=True)):
        select = partial(visit, i)
        c.targets.append((HOUSES[i], select))
        if completed[i]:
            star(c.screen, rect.right - 26, 204, 18, 1)
        _sign_button(c, rect, i, station.title, i == focus, select)
