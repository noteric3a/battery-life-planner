"""Shared transport for Check and Logic Board. Steady checks stay at the result."""

from functools import partial

import pygame as pg

from battery_quest.common.console import INK, MINT, TILE, WHITE
from battery_quest.island import replay_gates

BAR = pg.Rect(598, 8, 326, 56)
PREV = pg.Rect(600, 12, 64, 48)
PAUSE = pg.Rect(674, 12, 174, 48)
NEXT = pg.Rect(858, 12, 64, 48)
KEYS = {pg.K_LEFT: PREV, pg.K_p: PAUSE, pg.K_RIGHT: NEXT}
SKIP = (pg.K_SPACE, pg.K_RETURN, pg.K_KP_ENTER)


def key(g, event):
    """Consume transport keys before they can reach the board underneath."""
    if g.mode != "flow":
        # An extra Escape must not lift the probes, nor Enter restart Check.
        return g.drawn_mode == "flow" and event.key in (*KEYS, *SKIP, pg.K_ESCAPE, pg.K_TAB)
    if event.key in SKIP:
        return g.drawn_mode != "flow" or getattr(event, "repeat", False)
    if event.key == pg.K_TAB:
        mods = getattr(event, "mod", 0)
        if (g.drawn_pause and not getattr(event, "repeat", False)
                and not mods & (pg.KMOD_CTRL | pg.KMOD_ALT | pg.KMOD_GUI)):
            replay_gates.cycle(g, -1 if mods & pg.KMOD_SHIFT else 1)
        return True
    if event.key not in KEYS:
        return False
    if (g.drawn_mode != "flow" or getattr(event, "repeat", False)
            or getattr(event, "mod", 0) & (pg.KMOD_SHIFT | pg.KMOD_CTRL | pg.KMOD_ALT | pg.KMOD_GUI)):
        return True
    if event.key == pg.K_p or not g.c.reduced_motion:
        g.c.hit(KEYS[event.key].center)
    return True


def draw(g):
    """Register native controls once. Wide projects the same painted buttons."""
    c = g.c
    g.drawn_pause = g.flow_paused
    if c.reduced_motion:
        pause = pg.Rect(600, 12, 322, 48)
    else:
        pause = PAUSE
        c.button(PREV, "", partial(g.step_flow, -1), picture="step-back", muted=g.flow_phase <= 0)
        c.button(NEXT, "", partial(g.step_flow, 1), picture="step-next", muted=g.flow_phase >= g.flow.stages)
    if g.flow_paused:
        c.button(pause, "Resume   [P]", g.toggle_flow, MINT, INK, picture="play")
    else:
        c.button(pause, "Pause   [P]", g.toggle_flow, TILE, WHITE, picture="pause")
