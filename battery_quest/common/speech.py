"""Shared typewriter timing and lighting for the game's spoken dialogue."""

from functools import cache

import pygame as pg

LETTERS_PER_SECOND = 52


def visible_letters(c, text, age):
    """Reveal at a steady rate and show the full line in reduced motion."""
    if c.reduced_motion:
        return len(text)
    return max(0, min(len(text), int(age * LETTERS_PER_SECOND)))


class SpeechCue:
    """Keep a live guide's current line from restarting on every frame."""

    def __init__(self):
        self.key = None
        self.started = 0
        self.finished = False

    def letters(self, c, text, now, *, key=None, not_before=0):
        """Start a new cue only when its words or activity change."""
        key = text if key is None else key
        if key != self.key:
            self.key = key
            self.started = max(now, not_before)
            self.finished = False
        return len(text) if self.finished else visible_letters(c, text, now - self.started)

    def finish(self):
        """Reveal the rest of this line if the player starts the activity early."""
        self.finished = True


@cache
def shade(size):
    """Cache the same stationary lighting for every dialogue scene."""
    overlay = pg.Surface(size, pg.SRCALPHA)
    overlay.fill((4, 12, 26, 149))
    return overlay


def dim_scene(c, *foreground):
    """Dim the scene while keeping any already-drawn dialogue panels readable."""
    screen = c.screen
    regions = [pg.Rect(bounds).clip(screen.get_rect()) for bounds in foreground]
    saved = [(screen.subsurface(rect).copy(), rect) for rect in regions if rect.width and rect.height]
    screen.blit(shade(screen.get_size()), (0, 0))
    screen.blits(saved, doreturn=False)
