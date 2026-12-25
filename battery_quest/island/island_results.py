"""Shared controls below the star reveal on the island and in Meter Bay."""

from functools import partial
from typing import Callable, NamedTuple

import pygame as pg

from battery_quest.common import board_buttons, board_text
from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.common.menu_keys import MenuKeys
from battery_quest.island.island_choices import MODIFIERS
from battery_quest.island.island_progress import retry_save
from battery_quest.island.island_victory import REVEAL, score_visible


class Button(NamedTuple):
    rect: pg.Rect
    label: str
    picture: str
    action: Callable


ONWARD = 2
ENTER = (pg.K_RETURN, pg.K_KP_ENTER)
RESULT_KEYS = {
    pg.K_LEFT: pg.Rect(306, 746, 41, 35), pg.K_RIGHT: pg.Rect(350, 746, 41, 35),
    pg.K_UP: pg.Rect(394, 746, 41, 35), pg.K_DOWN: pg.Rect(438, 746, 41, 35),
    pg.K_TAB: pg.Rect(550, 746, 60, 35), pg.K_RETURN: pg.Rect(689, 746, 84, 35),
    pg.K_ESCAPE: pg.Rect(858, 746, 62, 35),
}


def choices(g, leave, label, onward, *, finish=False, restart=False, bonus=None):
    """Use the same destinations and hit areas for clicks, focus and confirmation."""
    buttons = [
        Button(pg.Rect(356, 592, 136, 50), "Map", "map", leave),
        Button(pg.Rect(509, 592, 136, 50), "Replay", "replay", partial(g.request_entry, g.number)),
        Button(pg.Rect(662, 592, 258, 50), label, "finish" if finish else "play", onward),
    ]
    lower = pg.Rect(356, 650, 564, 36)
    if restart:
        rect = pg.Rect(356, 650, 194, 36) if bonus else lower
        buttons.append(Button(rect, "Start over", "erase", partial(g.request_entry, g.number, restart=True)))
    if bonus:
        rect = pg.Rect(560, 650, 360, 36) if restart else lower
        buttons.append(Button(rect, *bonus))
    if g.save_error:
        buttons.append(Button(pg.Rect(788, 698, 150, 38), "Retry save", "save", partial(retry_save, g)))
    return buttons


class VictoryMenu:
    """Keep the selected route through a canceled preview. Each win starts on Next."""

    def __init__(self, game):
        self.game = game
        self.focus = ONWARD
        self.column = None
        self.keys = MenuKeys()
        self.skipped_at = -1

    def start(self):
        self.game.win_started = self.game.time
        self.game.c.targets.clear()
        self.focus = ONWARD
        self.column = None
        self.keys = MenuKeys()
        self.skipped_at = -1

    def skip(self):
        """Settle the stars once. Later clicks must never rewind the celebration."""
        g = self.game
        g.win_started = min(g.win_started, g.time - REVEAL)

    def buttons(self):
        buttons = self.game.victory_buttons()
        if self.focus >= len(buttons):  # A successful retry removes its own button.
            self.focus = ONWARD
            self.column = None
        return buttons

    def key(self, event):
        g, key = self.game, event.key
        mods = getattr(event, "mod", 0) & MODIFIERS
        if getattr(event, "repeat", False) or (mods and (key != pg.K_TAB or mods & ~pg.KMOD_SHIFT)):
            return
        if key == pg.K_SPACE or key in ENTER and not score_visible(g):
            self.skip()
            self.keys.press(g.c, pg.K_RETURN)
            return
        buttons = self.buttons()
        if key in ENTER or key == pg.K_ESCAPE:
            button = buttons[0 if key == pg.K_ESCAPE else self.focus]
            g.c.press(button.rect.center)
            g.c.targets.clear()
            button.action()
            return
        if key not in (pg.K_TAB, pg.K_LEFT, pg.K_RIGHT, pg.K_UP, pg.K_DOWN):
            return
        self.skip()
        previous = self.focus
        current = buttons[self.focus].rect
        if key in (pg.K_UP, pg.K_DOWN):
            # Going down to a wide button and back up returns to the original column.
            self.column = self.column or current.centerx
            rows = sorted({b.rect.y for b in buttons})
            row = rows[(rows.index(current.y) + (1 if key == pg.K_DOWN else -1)) % len(rows)]
            group = [i for i, b in enumerate(buttons) if b.rect.y == row]
            self.focus = min(group, key=lambda i: abs(buttons[i].rect.centerx - self.column))
        else:
            self.column = None
            group = [i for i, b in enumerate(buttons) if b.rect.y == current.y]
            if key == pg.K_TAB or len(group) == 1:
                group = list(range(len(buttons)))
            step = -1 if key == pg.K_LEFT or mods & pg.KMOD_SHIFT else 1
            self.focus = group[(group.index(self.focus) + step) % len(group)]
        moved = self.focus != previous
        if moved:
            # A different route is a deliberate choice after revealing the score.
            self.skipped_at = -1
        self.keys.press(g.c, key, "" if moved else "1 row")

    def tap(self, showing_score, key):
        """Honor the label in the frame the player clicked, even across the reveal."""
        if key == pg.K_RETURN:
            now = self.game.c.animation_time
            if not showing_score:
                self.skipped_at = now
                key = pg.K_SPACE
            elif now - self.skipped_at < .25:
                # A second tap on Skip must not also select the next level.
                return
        self.key(pg.event.Event(pg.KEYDOWN, key=key, mod=0))

    def draw(self, pointer):
        """Animate the brackets behind the keys, leaving all captions and targets still."""
        g, c = self.game, self.game.c
        buttons = self.buttons()
        focus = buttons[self.focus].rect
        top = round(c.menu.slide(c, "result-top", focus.top)) - 3
        bottom = round(c.menu.slide(c, "result-bottom", focus.bottom)) + 3
        for attr, direction in (("left", 1), ("right", -1)):
            x = round(c.menu.slide(c, ("result", attr), getattr(focus, attr))) - direction * 4
            for y, dy in ((top, 1), (bottom, -1)):
                points = ((x + direction * 12, y), (x, y), (x, y + dy * 10))
                pg.draw.lines(c.screen, board_buttons.RIM, False, points, 6)
                pg.draw.lines(c.screen, GOLD, False, points, 3)
        for i, (rect, label, picture, action) in enumerate(buttons):
            fill = GOLD if picture == "save" else MINT if i == self.focus else TILE
            board_buttons.draw(c, rect, label, fill, WHITE if fill == TILE else INK,
                               picture=picture, hot=rect.collidepoint(pointer), primary=picture == "play")
            c.targets.append((rect, action))
        c.box((298, 744, 684, 40), board_buttons.RIM)
        visible = score_visible(g)
        notice = self.keys.draw(c, RESULT_KEYS, partial(self.tap, visible))
        for x, width, label in ((485, 61, notice or "Move"), (617, 68, "Cycle"),
                                (780, 72, "Select" if visible else "Skip"), (927, 51, "Map")):
            board_text.show(c, (x, 746, width, 34), label, GOLD if label == notice else WHITE,
                            19 if c.small_window else 16)
        # Register the backdrop last so it cannot swallow a press on a key.
        if not c.reduced_motion and g.time - g.win_started < REVEAL:
            c.targets.append((c.screen.get_rect(), self.skip))
