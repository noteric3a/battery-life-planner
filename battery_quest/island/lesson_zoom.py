"""Two sizes of the same playable lesson. Only the demonstration is magnified."""

from contextlib import contextmanager
from functools import lru_cache
from typing import NamedTuple

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.button_art import icon, letters
from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE, font
from battery_quest.island.guide_buttons import keycap
from battery_quest.island.island_art import DEEP, FOAM


class Controls(NamedTuple):
    """Navigation stays at native resolution outside the circuit."""

    zoom: pg.Rect
    skip: pg.Rect
    retry: pg.Rect
    sheet: pg.Rect
    back: pg.Rect
    next: pg.Rect


GUIDE = Controls(
    pg.Rect(986, 71, 218, 58), pg.Rect(76, 628, 218, 60),
    pg.Rect(310, 628, 218, 60), pg.Rect(559, 628, 238, 60),
    pg.Rect(813, 628, 136, 60), pg.Rect(965, 628, 239, 60),
)
LARGE = Controls(
    pg.Rect(1005, 23, 199, 56), pg.Rect(62, 720, 192, 52),
    pg.Rect(478, 720, 202, 52), pg.Rect(266, 720, 198, 52),
    pg.Rect(894, 720, 108, 52), pg.Rect(1014, 720, 204, 52),
)
DIAGRAM = pg.Rect(559, 308, 578, 269)
INVERTER = pg.Rect(559, 308, 578, 307)


def toggle(c, demo):
    """Keep the running example and its clock. Retire only the old click areas."""
    demo.controls = GUIDE if demo.controls is LARGE else LARGE
    c.targets.clear()
    c.press(demo.controls.zoom.center)


def point(demo, pos):
    """Map keyboard presses and click areas to the same pair of pixels."""
    if demo.controls is GUIDE:
        return pos
    x, y = pos
    top = 96 if demo.index == 7 else 116
    return 62 + (x - DIAGRAM.x) * 2, top + (y - DIAGRAM.y) * 2


@contextmanager
def circuit(c, demo):
    """Draw the original pixels once, then enlarge only the live diagram and its controls."""
    area = INVERTER if demo.index == 7 else DIAGRAM
    large = demo.controls is LARGE
    if large:
        area_out = pg.Rect(point(demo, area.topleft), (area.w * 2, area.h * 2))
        original, press = c.pointer_override, c.press_point
        first = len(c.targets)

        def local(pos):
            if pos is None or not area_out.collidepoint(pos):
                return None
            return area.x + (pos[0] - area_out.x) // 2, area.y + (pos[1] - area_out.y) // 2

        c.pointer_override = local(c.pointer) or (-1, -1)
        c.press_point = local(press)
    try:
        yield area
    finally:
        if large:
            c.pointer_override, c.press_point = original, press
    if large:
        # The destination completely covers the source. Never resize the
        # shared Rect objects used by the normal guide or the next lesson.
        c.screen.blit(pg.transform.scale(c.screen.subsurface(area), area_out.size), area_out)
        c.targets[first:] = [
            (pg.Rect(point(demo, r.topleft), (r.w * 2, r.h * 2)), action)
            for r, action in c.targets[first:]
        ]
        area = area_out
    # Land the four corners instead of moving a control under the cursor.
    slide = c.menu.motion(c, (demo, "magnify"), int(large), .24)
    if slide.origin == slide.target or c.reduced_motion:
        return
    rest = abs(slide.target - slide.value(c.animation_time))
    if rest <= 0:
        return
    length = 12 + round(22 * rest)
    rim = area.inflate(6 + round(10 * rest), 6 + round(10 * rest))
    for x, dx in ((rim.left, length), (rim.right, -length)):
        for y, dy in ((rim.top, length), (rim.bottom, -length)):
            pts = [(x + dx, y), (x, y), (x, y + dy)]
            pg.draw.lines(c.screen, DEEP, False, pts, 6)
            pg.draw.lines(c.screen, GOLD if large else MINT, False, pts, 3)


@lru_cache(maxsize=64)
def artwork(label, width, ink, key, picture):
    """Use whole pixel strokes. Keep the shortcut even on the smaller buttons."""
    word = letters(label.upper(), ink, False, 2, True)
    parts = [pg.transform.scale_by(word, 2 if label == "Next" else 1.5)]
    if key:
        parts.append(keycap(key))
    if sum(i.get_width() + 8 for i in parts) > width - 12:
        parts[0] = font(22).render(label, True, ink)
    if picture:
        badge = pg.transform.scale_by(icon(picture), 1.5)
        if sum(i.get_width() + 8 for i in parts) + badge.get_width() <= width - 20:
            parts.insert(0, badge)
    return parts


def action(c, rect, label, callback, fill=TILE, *, key=None, picture=None):
    """Move the legend, icon and key together as the face depresses."""
    c.game_button(rect, "", callback, fill)
    pressed = not c.reduced_motion and c.press_point and rect.collidepoint(c.press_point)
    depth = board_buttons.face_depth(c.press_age if pressed else None)
    parts = artwork(label, rect.w, WHITE if fill == TILE else INK, key, picture)
    width = sum(i.get_width() for i in parts) + 8 * (len(parts) - 1)
    x = rect.centerx - width // 2
    for image in parts:
        c.screen.blit(image, image.get_rect(midleft=(x, rect.centery - 2 + depth)))
        x += image.get_width() + 8


def button(c, demo):
    """Keep the same keyboard shortcut in both views."""
    enlarged = demo.controls is LARGE
    action(c, demo.controls.zoom, "Zoom out" if enlarged else "Zoom", lambda: toggle(c, demo),
           FOAM, key="Z", picture="lens")


@lru_cache(maxsize=48)
def shortcut(name, label, stacked):
    """Enlarge the two-pixel letters to whole three- or four-pixel strokes."""
    glyphs = letters(name, INK, False, 2, 1)
    keys = pg.transform.scale_by(glyphs, 1.5 if stacked else 2)
    text = font(19 if stacked else 23).render(label, True, WHITE)
    width = max(keys.get_width() + 14, text.get_width()) if stacked else keys.get_width() + text.get_width() + 33
    pair = pg.Surface((width, 52 if stacked else 42), pg.SRCALPHA)
    rect = keys.get_rect(center=(width // 2, 14)) if stacked else keys.get_rect(midleft=(10, 21))
    pair.fill(GOLD if name == "ENTER" else FOAM, rect.inflate(14 if stacked else 20, 6 if stacked else 10))
    pair.blit(keys, rect)
    pair.blit(text, text.get_rect(center=(width // 2, 39)) if stacked else text.get_rect(midright=(width, 21)))
    return pair


def shortcuts(c, demo, options):
    """The extra NOT truth rows leave room for the shortcuts between the footer buttons."""
    large = demo.controls is LARGE
    stacked = large and demo.index == 7
    x, y, gap = (679, 746, 10) if stacked else (640, 686 if large else 728, 30)
    pairs = [shortcut(key, label, stacked) for key, label in options]
    x -= (sum(pair.get_width() for pair in pairs) + gap * (len(pairs) - 1)) // 2
    for pair in pairs:
        c.screen.blit(pair, pair.get_rect(midleft=(x, y)))
        x += pair.get_width() + gap
