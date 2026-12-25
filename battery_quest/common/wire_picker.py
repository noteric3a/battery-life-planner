"""A small color rack shared by the full-width campaign and Sandbox boards."""

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.common.wiring import WIRE_COLORS


NAMES = ("Auto", *WIRE_COLORS)
DIGITS = {key: i for row in (range(pg.K_0, pg.K_9), (
    pg.K_KP0, pg.K_KP1, pg.K_KP2, pg.K_KP3, pg.K_KP4, pg.K_KP5, pg.K_KP6, pg.K_KP7, pg.K_KP8
)) for i, key in enumerate(row)}
ARROWS = (pg.K_LEFT, pg.K_RIGHT, pg.K_UP, pg.K_DOWN, pg.K_TAB)
MODS = pg.KMOD_CTRL | pg.KMOD_ALT | pg.KMOD_GUI


def swatches(x, y):
    """The guide and the projected board share these native hit areas."""
    yield pg.Rect(x, y, 56, 30)
    for i in range(len(WIRE_COLORS)):
        yield pg.Rect(x + 64 + 35 * i, y, 30, 30)


def check(c, rect):
    """Leave a white tick on the current spool even when browsing a different one."""
    x, y = rect.right - 5, rect.bottom - 5
    c.box((x - 7, y - 7, 14, 14), board_buttons.RIM)
    c.box((x - 6, y - 6, 12, 12), "#196256")
    for dx, dy in ((-5, -1), (-3, 1), (-1, 3), (1, 1), (3, -1), (5, -3)):
        c.box((x + dx - 1, y + dy - 1, 2, 3), WHITE)


def cable(c, x, y, color, progress):
    """A bent jumper between two metal tips. Its highlight follows the insulation."""
    shade = board_buttons.RIM
    c.box((x, y - 3, 56, 6), shade)
    c.box((x + 1, y - 1, 54, 2), "#bddaf1")
    points = [(x + a, y + b) for a, b in ((8, 0), (14, 0), (14, -6),
                                           (42, -6), (42, 0), (48, 0))]
    for width, ink in ((8, shade), (4, color)):
        pg.draw.lines(c.screen, ink, False, points, width)
    if 0 < progress < 1:
        c.box((x + 14 + round(24 * progress), y - 7, 5, 3), WHITE)
    for dx in (6, 44):
        c.box((x + dx, y - 5, 6, 10), shade)
        c.box((x + dx + 1, y - 4, 4, 7), "#c3d8e7")


class WirePicker:
    """Keep a tentative choice separate from applied ink and from electrical inputs."""

    def __init__(self, panel):
        self.focus = None
        self.place(panel)

    def place(self, panel):
        """Keep hit areas on the visible spools when the panel changes edges."""
        x, y = panel.centerx - 189, panel.y + 44
        self.keys = [pg.Rect(x, y, 66, 36)]
        self.keys.extend(pg.Rect(x + 71 + 39 * i, y, 34, 36) for i in range(len(WIRE_COLORS)))

    def point(self, pos):
        self.focus = next((i for i, box in enumerate(self.keys) if box.collidepoint(pos)), None)

    def key(self, event, selected, choose):
        """Return False for commands belonging to the window, such as Undo or F2."""
        k = event.key
        mod = getattr(event, "mod", 0)
        if mod & MODS:
            return False
        if k in ARROWS:
            at = self.focus if self.focus is not None else NAMES.index(selected)
            back = k in (pg.K_LEFT, pg.K_UP) or k == pg.K_TAB and mod & pg.KMOD_SHIFT
            self.focus = (at + (-1 if back else 1)) % len(NAMES)
        elif k in DIGITS or k in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE):
            if not getattr(event, "repeat", False) and not mod & pg.KMOD_SHIFT:
                i = DIGITS.get(k, self.focus)
                choose(selected if i is None else NAMES[i])
        elif k not in (pg.K_LSHIFT, pg.K_RSHIFT, pg.K_9, pg.K_KP9, pg.K_DELETE, pg.K_BACKSPACE):
            return False
        return True

    def draw(self, c, color, changing, choose=None):
        """The active choice has a tick. A gold pointer tracks the preview."""
        index = self.focus if self.focus is not None else NAMES.index(color)
        name = NAMES[index]
        x, y = self.keys[0].topleft
        mark = c.menu.motion(c, ("wire choice", x), self.keys[index].centerx, .12)
        phase = 1 if c.reduced_motion else min(1, (c.animation_time - mark.start) / mark.duration)
        cable(c, x, y - 18, WIRE_COLORS.get(name, MINT), phase)
        title = "Recolor" if changing else "New wire"
        c.text(f"{title}  ·  {name}", x + 65, y - 31, 16, WHITE)
        for direction in (-1, 1):
            for i in range(5):
                dx = direction * (8 + 2 * (2 - abs(2 - i)))
                c.box((x + 257 + dx, y - 27 + i * 2, 4, 2), MINT)
        c.text("Enter to pick", x + 282, y - 31, 15, MINT)
        self.draw_spools(c, color, choose)
        cx = round(mark.value(c.animation_time))
        for row, width in enumerate((12, 8, 4)):
            c.box((cx - width // 2, y - 10 + row * 2, width, 2), GOLD)
        c.text("0–8  Quick pick", x, y + 42, 14, WHITE)
        c.text("Esc  Cancel", x + 290, y + 42, 14, WHITE)

    def draw_spools(self, c, color, choose=None):
        """Use the same digit, insulation and selection mark in either layout."""
        for i, box in enumerate(self.keys):
            value = NAMES[i]
            fill = WIRE_COLORS.get(value, MINT if color == "Auto" else TILE)
            ink = INK if value in ("Yellow", "Orange") or not i and value == color else WHITE
            board_buttons.draw(c, box, str(i) if i else "0 Auto", fill, ink, hot=self.focus == i, age=-1)
            if value == color:
                check(c, box)
            if choose:
                c.targets.append((box, lambda n=value: choose(n)))
