"""On-screen keys for menus, instruments and end-of-level choices."""

from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, TILE, WHITE


ARROWS = {pg.K_LEFT: "back", pg.K_RIGHT: "forward", pg.K_UP: "up", pg.K_DOWN: "down"}
MODIFIER_KEYS = (
    pg.K_LSHIFT, pg.K_RSHIFT, pg.K_LCTRL, pg.K_RCTRL,
    pg.K_LALT, pg.K_RALT, pg.K_LGUI, pg.K_RGUI,
)
CAPTIONS = {
    pg.K_TAB: "Tab", pg.K_RETURN: "Enter", pg.K_SPACE: "Space", pg.K_ESCAPE: "Esc", pg.K_F10: "F10",
}


class MenuKeys:
    """Drive the same short press from the physical key and its fixed tap target."""

    def __init__(self):
        self.key = None
        self.since = -1
        self.notice = ""

    def press(self, c, key, notice=""):
        self.key = key
        self.since = c.animation_time
        self.notice = notice

    def draw(self, c, controls, activate, *, captions=CAPTIONS):
        age = c.animation_time - self.since
        notice = self.notice if 0 <= age < .9 else ""
        for key, box in controls.items():
            current = key == self.key
            blocked = current and notice
            c.game_button(box, captions.get(key, CAPTIONS.get(key, "")), partial(activate, key),
                          GOLD if blocked else TILE, INK if blocked else WHITE,
                          picture=ARROWS.get(key), age=age if current else -1)
        return notice
