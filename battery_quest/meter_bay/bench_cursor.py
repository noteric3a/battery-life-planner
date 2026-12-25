"""Aim a meter probe at real contacts without changing a measurement."""

import pygame as pg

from battery_quest.island.island_board import ARROW_STEPS, point, step_contact
from battery_quest.meter_bay.bench_board import pad, probe_target


def cycle_pad(rig, h, backwards=False):
    """Visit labeled pads in board order, including both upper power rails."""
    pads = [pad(name) for name in "+-" + rig.points]
    if backwards:
        pads.reverse()
    x, y = point(h)
    for contact in pads:
        u, v = point(contact)
        if (backwards and (v, u) < (y, x)) or (not backwards and (v, u) > (y, x)):
            return contact
    return pads[0]


class ProbeCursor:
    """The pointer in the window and the keyboard target use the same contact map."""

    def __init__(self):
        self.target = None
        self.column = None

    def clear(self):
        self.target = self.column = None

    def start(self, s, pointer=None):
        """Use existing guidance only. An unguided lab never looks up the solution."""
        hover, _ = probe_target(s.rig, pointer)
        if s.moving:
            target = getattr(s, s.moving)
        elif hover and hover != s.red:
            target = hover
        elif name := s.next_pad():
            target = pad(name)
        elif s.red:
            target = cycle_pad(s.rig, s.red)
        else:
            target = pad("+")
        self.target, self.column = target, target[2]

    def navigate(self, rig, key, backwards):
        if key == pg.K_TAB:
            self.target = cycle_pad(rig, self.target, backwards)
        elif key in ARROW_STEPS:
            # The center of a hole under a bare lead can hit a different
            # electrical contact. Stop only where the pointer would agree.
            self.target = step_contact(
                self.target, key, self.column, lambda h: probe_target(rig, point(h))[0] == h
            )
        else:
            return False
        if key not in (pg.K_UP, pg.K_DOWN):
            self.column = self.target[2]
        return True
