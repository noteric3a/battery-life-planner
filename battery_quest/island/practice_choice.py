"""Numbered controls for read-only experiments in the board guide."""

import pygame as pg


KEYS = ((pg.K_1, pg.K_KP1), (pg.K_2, pg.K_KP2), (pg.K_3, pg.K_KP3),
        (pg.K_4, pg.K_KP4), (pg.K_5, pg.K_KP5), (pg.K_6, pg.K_KP6))


def choose(event, buttons, contacts=()):
    """Accept an ordinary number press or a left click on either matching drawing."""
    if event.type == pg.KEYDOWN:
        if getattr(event, "repeat", False) or getattr(event, "mod", 0) & (pg.KMOD_CTRL | pg.KMOD_ALT | pg.KMOD_GUI):
            return
        return next((i for i, keys in enumerate(KEYS[:len(buttons)]) if event.key in keys), None)
    if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
        return next((i for i, rect in enumerate(buttons)
                     if rect.collidepoint(event.pos) or (i < len(contacts) and contacts[i].collidepoint(event.pos))), None)
