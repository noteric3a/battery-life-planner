"""The four measurement routes around Meter Bay."""

from functools import partial
from itertools import pairwise
from math import pi, sin

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import INK, MINT, MUTED, WHITE, font
from battery_quest.island.island_art import FOAM, SUN, center, stars, wrap
from battery_quest.island.island_map import SCENERY_SIZE, VIEWPORT, extend_trail, map_clip, map_target, route_point
from battery_quest.meter_bay import rooftop, triple_t
from battery_quest.meter_bay.bench_badges import badge
from battery_quest.meter_bay.rooftop import CYAN, EDGE, NIGHT, PANEL, PINK

# Start on the roof. The three outside turns bend away from the stop names.
TRAIL = (
    (105, 700), (286, 659), (472, 707), (666, 665), (831, 696),
    (832, 520), (660, 488), (479, 538), (289, 484), (111, 526),
    (111, 350), (294, 309), (478, 359), (667, 307), (830, 343),
    (832, 169), (659, 136), (466, 182), (289, 137), (107, 173),
)
STOPS = dict(enumerate(extend_trail(TRAIL), 1))
CHAPTERS = (
    ("Voltage", "V", MINT),
    ("Resistance", "Ω", SUN),
    ("Current", "mA", FOAM),
    ("Oscilloscope", "", "#d3c3ff"),
)


def _route(screen, view, best):
    """Connect stations with illuminated traces and brighten the completed links."""
    for index, following in pairwise(STOPS):
        x, y = view.point(index)
        u, v = view.point(following)
        if min(y, v) > VIEWPORT.bottom or max(y, v) + 12 < VIEWPORT.top:
            continue
        turn = index % 5 == 0
        steps = 17 if turn else 11
        path = [route_point((x, y), (u, v), step / steps, turn) for step in range(steps + 1)]
        color = CYAN if index in best else "#9992cc"
        pg.draw.lines(screen, NIGHT, False, path, 7)
        pg.draw.lines(screen, color, False, path, 2)
        for dot in path[2:-2:3]:
            pg.draw.circle(screen, NIGHT, dot, 5)
            pg.draw.circle(screen, color, dot, 3)


def _sign(c, chapter, point):
    """Place a chapter sign beside its first lab."""
    title, unit, color = chapter
    x, y = point
    width = font(15, True).size(title)[0] + 56
    sign = pg.Rect(0, y - 88, width, 30)
    sign.centerx = x
    pg.draw.rect(c.screen, NIGHT, sign, border_radius=5)
    pg.draw.rect(c.screen, color, sign, 2, border_radius=5)
    c.box((sign.left + 3, sign.top + 3, 33, 24), color)
    if unit:
        center(c, unit, (sign.left + 19, sign.centery), 15, INK, True)
    else:
        trace = [(sign.left + 7 + n, sign.centery - round(7 * sin(n * pi / 12))) for n in range(25)]
        pg.draw.lines(c.screen, INK, False, trace, 2)
    center(c, title, (sign.centerx + 16, sign.centery), 15, color, True)


def _resume_badge(screen, x, y):
    """Mark an unfinished lab with a small play symbol."""
    pg.draw.circle(screen, NIGHT, (x, y), 10)
    pg.draw.polygon(screen, MINT, ((x - 3, y - 5), (x - 3, y + 5), (x + 5, y)))


def _stop(c, view, index, title, best, current, focus, choose, t):
    """Draw a lab marker and make it selectable when unlocked."""
    x, y = view.point(index)
    unlocked = index <= current or index in best
    fill = "#ad3a85" if unlocked else "#3d416b"
    if index in best:
        fill = "#168477"
    label = font(14).render(title, True, WHITE if unlocked else MUTED)
    plaque = label.get_rect(center=(x, y + 43)).inflate(16, 7)
    target = map_target(c, plaque.union(pg.Rect(x - 32, y - 51, 64, 82)), partial(choose, index))
    if not target:
        return
    selected = index == focus or target.collidepoint(pg.mouse.get_pos())
    if selected:
        radius = 31 if c.reduced_motion else 31 + round(2 * sin(t * 4))
        pg.draw.circle(c.screen, NIGHT, (x, y), radius + 1, 5)
        pg.draw.circle(c.screen, WHITE, (x, y), radius, 3)
    pg.draw.circle(c.screen, NIGHT, (x, y + 3), 25)
    pg.draw.circle(c.screen, NIGHT, (x, y), 25)
    ring = CYAN if index in best else PINK if unlocked else MUTED
    pg.draw.circle(c.screen, ring, (x, y), 22)
    pg.draw.circle(c.screen, fill, (x, y), 19)
    pg.draw.line(c.screen, WHITE, (x - 7, y - 14), (x + 6, y - 14), 2)
    center(c, index, (x, y + 1), 15, WHITE, True)
    stars(c, x, y - 41, 10, best.get(index, 0))
    pg.draw.rect(c.screen, NIGHT, plaque, border_radius=5)
    if selected:
        pg.draw.rect(c.screen, WHITE, plaque, 1, border_radius=5)
    c.screen.blit(label, label.get_rect(center=plaque.center))


def draw_bay_map(c, view, lessons, best, focus, current, resume, choose, return_link, t, draw_destination, saved=None,
                 *, save_pending=False):
    """Render the lab trail, saved attempts and selected destination."""
    with map_clip(c.screen):
        view.backdrop(c.screen, rooftop.skyline(SCENERY_SIZE))
        _route(c.screen, view, best)
        view.draw_cursor(c, focus, bay=True)
        for row, chapter in enumerate(CHAPTERS):
            _sign(c, chapter, view.point(row * 5 + 1))
        for index, lesson in enumerate(lessons, 1):
            _stop(c, view, index, lesson.title, best, current, focus, choose, t)
            if index in resume and (index <= current or index in best):
                x, y = view.point(index)
                _resume_badge(c.screen, x + 19, y + 17)
    view.draw_controls(c)

    c.box((946, 70, 334, 714), PANEL, EDGE)
    rooftop.window(c, (967, 86, 292, 171), t)
    triple_t.portrait(c, 1113, 248, 154, t, right=False)
    center(c, triple_t.NAME.upper(), (1113, 280), 16, SUN, True)
    if focus == len(lessons) and focus in best and focus not in resume:
        draw_destination()
        return
    lesson = lessons[focus - 1]
    chapter, _, color = CHAPTERS[(focus - 1) // 5]
    c.box((967, 309, 292, 270), NIGHT, EDGE)
    c.screen.blit(badge(focus), (1207, 314))
    c.text(f"Level {focus:02}   /   {chapter}", 983, 325, 16, color)
    c.text(lesson.title, 983, 361, 16, WHITE, True)
    if saved:
        c.text(saved.progress, 983, 399, 16, MINT)
        y = 421
        for text, color in ((saved.latest, WHITE), (saved.current, MINT)):
            if text:
                board_text.show(c, (983, y, 259, 21), text, color, maximum=17)
                y += 22
        board_text.show(c, (983, y, 259, 25), saved.tips, FOAM, maximum=17, rows=2)
        c.box((983, y + 27, 259, 2), EDGE)
        y += 36
        wrap(c, saved.action, (983, y, 259, 570 - y), 16, WHITE, 3)
    else:
        wrap(c, lesson.intro, (983, 400, 259, 163), 17, MUTED)

    if focus > current and focus not in best:
        hint = (f"Finish level {current} to unlock this one." if focus - 1 == current
                else "Follow the trail to unlock it.")
        center(c, hint, (1113, 616), 16, SUN)
    else:
        verb = "Resume" if focus in resume else "Replay" if focus in best else "Play"
        c.game_button((969, 595, 288, 42), f"{verb} level {focus}", partial(choose, focus), MINT, INK,
                      picture="replay" if verb == "Replay" else "play")
    if return_link:
        caption, action = return_link
        c.button((969, 665, 288, 41), f"{caption}    [R]", action)
    elif current < len(lessons):
        center(c, "Select a locked level to preview it.", (1113, 681), 15, MUTED)

    if resume:
        center(c, f"{len(best)} / {len(lessons)} complete", (1043, 732), 15, FOAM)
        _resume_badge(c.screen, 1146, 732)
        c.text("Level draft" if save_pending else "Saved level", 1163, 722, 15, FOAM)
    else:
        center(c, f"{len(best)} of {len(lessons)} levels complete", (1113, 732), 15, FOAM)
    for index in STOPS:
        x = 970 + (index - 1) * 14 + (index - 1) // 5 * 3
        color = CHAPTERS[(index - 1) // 5][2] if index in best else EDGE
        c.box((x, 754, 11, 8), color)
