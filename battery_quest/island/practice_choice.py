"""Keyboard shortcuts and their matching circuit contacts in the board guide."""

from functools import lru_cache

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.button_art import icon, letters
from battery_quest.common.console import TILE, WHITE
from battery_quest.island.guide_buttons import keycap


KEYS = ((pg.K_1, pg.K_KP1), (pg.K_2, pg.K_KP2), (pg.K_3, pg.K_KP3),
        (pg.K_4, pg.K_KP4), (pg.K_5, pg.K_KP5), (pg.K_6, pg.K_KP6))


def choose(event, buttons, contacts=(), *, numbers=None):
    """Accept an ordinary number press or a left click on either matching drawing."""
    if event.type == pg.KEYDOWN:
        if getattr(event, "repeat", False) or getattr(event, "mod", 0) & (pg.KMOD_CTRL | pg.KMOD_ALT | pg.KMOD_GUI):
            return
        keys = KEYS[:len(buttons)] if numbers is None else (KEYS[n - 1] for n in numbers)
        return next((i for i, pair in enumerate(keys) if event.key in pair), None)
    if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
        return next((i for i, rect in enumerate(buttons)
                     if rect.collidepoint(event.pos) or (i < len(contacts) and contacts[i].collidepoint(event.pos))), None)


@lru_cache(maxsize=128)
def caption(label, ink, width):
    """Use whole four- or three-pixel strokes, even on the six-key memory panel."""
    label = " ".join(label.upper().split())
    for scale, compact in ((2, False), (2, True), (1.5, False), (1.5, True)):
        word = letters(label, ink, False, 2, compact)
        if word.get_width() * scale <= width:
            return pg.transform.scale_by(word, scale)
    return board_buttons.caption(label, ink, width, 36, False)


@lru_cache(maxsize=32)
def emblem(name):
    return pg.transform.scale_by(icon(name), 1.5)


def draw_choice(c, rect, key, label, fill=TILE, *, contact=None, picture=None, action=None):
    """Light the same key from either hit area. Hover never changes the selected signal."""
    hot = rect.collidepoint(c.pointer) or (contact is not None and contact.collidepoint(c.pointer))
    c.game_button(rect, "", action, fill, hot=hot)
    pressed = not c.reduced_motion and c.press_point and rect.collidepoint(c.press_point)
    y = rect.centery - 2 + board_buttons.face_depth(c.press_age if pressed else None)
    ink = WHITE if fill == TILE else board_buttons.NAVY
    area = rect.inflate(-20, 0)
    if label:
        cap = keycap(str(key))
        width = max(30, cap.get_width())
        c.screen.blit(cap, cap.get_rect(center=(area.left + width // 2, y)))
        area.left += width + 10
        area.width -= width + 10
    badge = emblem(picture) if picture else None
    extra = badge.get_width() + 10 if badge else 0
    word = caption(label or str(key), ink, area.width - extra)
    x = area.centerx - (word.get_width() + extra) // 2
    if badge:
        c.screen.blit(badge, badge.get_rect(midleft=(x, y)))
    c.screen.blit(word, word.get_rect(midleft=(x + extra, y)))
    if contact is not None:
        amount = 1 if c.reduced_motion else c.menu.slide(c, ("practice", rect.topleft), int(hot))
        if hot:
            highlight(c, contact, amount)


def highlight(c, contact, amount):
    """Frame the clickable drawing without covering the pin, bit or path in the middle."""
    offset = 4 + round(4 * (1 - amount))
    box = contact.inflate(-2 * offset, -2 * offset)
    for x, dx in ((box.left, 9), (box.right, -9)):
        for y, dy in ((box.top, 9), (box.bottom, -9)):
            corner = ((x + dx, y), (x, y), (x, y + dy))
            pg.draw.lines(c.screen, board_buttons.RIM, False, corner, 6)
            pg.draw.lines(c.screen, "#fff39a", False, corner, 3)
