"""The selector lesson's two-position Mini datasheet."""

from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island import lesson_zoom, selector_xray
from battery_quest.island.guide_buttons import keycap
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, center
from battery_quest.island.island_pinout import PAPER, PRINT, RUBY
from battery_quest.island.route_guide import symbol

BACK = pg.Rect(1031, 44, 150, 39)
XRAY = pg.Rect(752, 37, 252, 53)
CARDS = pg.Rect(105, 225, 520, 443), pg.Rect(655, 225, 520, 443)
TABS = pg.Rect(120, 115, 508, 56), pg.Rect(652, 115, 508, 56)


class Reference:
    """Study the two paper examples without changing the live selector or its X-ray."""

    def __init__(self):
        self.large = False
        self.selected = 0
        self.hidden = None
        self.started = 0

    def toggle(self, c):
        self.large = not self.large
        self.hidden = None if self.large else under_pointer(c)
        self.started = c.animation_time
        c.targets.clear()

    def choose(self, c, select):
        self.selected = select
        self.started = c.animation_time

    def key(self, c, key):
        if key == pg.K_x:
            c.press(XRAY.center)
            self.toggle(c)
        elif self.large and key in (pg.K_LEFT, pg.K_RIGHT, pg.K_TAB):
            self.choose(c, 1 - self.selected if key == pg.K_TAB else int(key == pg.K_RIGHT))
            c.press(TABS[self.selected].center)


def under_pointer(c):
    """Hiding over a cutaway keeps just that card closed until the cursor leaves it."""
    for i, card in enumerate(CARDS):
        if selector_xray.FACE.move(card.centerx, card.y + 228).collidepoint(c.pointer):
            return i


def example(c, card, select, *, scan=None, allow_hover=True):
    """Hold A at 1 and B at 0 so only the selected route changes."""
    x, y = card.centerx, card.y + 228
    c.box(card.move(4, 6), "#cbc2a7")
    c.box(card, DEEP, EDGE)
    c.box((card.x + 2, card.y + 2, card.w - 4, 70), SEA)
    center(c, f"C = {select} picks {'AB'[select]}", (x, card.y + 38), 26, GOLD, True)
    center(c, "Inputs", (card.x + 70, y - 83), 22, FOAM)
    for index, (pin, value) in enumerate((("A", 1), ("B", 0))):
        row_y = y - 40 + index * 80
        active = index == select
        ink = GOLD if active else "#7794a6"
        tag = pg.Rect(card.x + 24, row_y - 24, 92, 48)
        pg.draw.line(c.screen, ink, tag.midright, (x - 73, row_y), 5)
        c.box(tag, SEA, ink)
        center(c, f"{pin} = {value}", tag.center, 27, GOLD if active else FOAM)

    source = pg.Rect(x - 99, y + 113, 198, 49)
    pg.draw.line(c.screen, MINT, (x, y + 64), source.midtop, 4)
    c.box(source, SEA, MINT)
    center(c, f"Selector C = {select}", source.center, 24, MINT)

    out = pg.Rect(card.right - 118, y - 25, 94, 50)
    pg.draw.line(c.screen, GOLD, (x + 73, y), out.midleft, 5)
    pg.draw.polygon(c.screen, GOLD, ((out.left - 15, y - 8), out.midleft, (out.left - 15, y + 8)))
    c.box(out, SEA, GOLD)
    center(c, "Output", (out.centerx, y - 52), 22, FOAM)
    center(c, f"L = {1 - select}", out.center, 27, GOLD)
    if scan is None:
        scan = selector_xray.reveal(c, ("selector key", select), x, y, allow_hover=allow_hover)
    if scan is None:
        symbol(c, x, y, select)
        return False
    bits = (1, 0, select)
    selector_xray.draw(c, x, y, bits, selector_xray.example(*bits), scan, paper=True)
    return True


def close_up(c, view):
    """Enlarge the same circuit pixels, leaving the controls at their native size."""
    for i, tab in enumerate(TABS):
        active = i == view.selected
        c.game_button(tab, "", partial(view.choose, c, i), GOLD if active else TILE)
        face = c.button_face(tab)
        label = f"C = {i} picks {'AB'[i]}"
        center(c, label, (face.centerx, face.centery - 2), 26, INK if active else WHITE, True)
        cap = keycap("Right" if i else "Left")
        c.screen.blit(cap, cap.get_rect(center=(face.x + 42, face.centery - 2)))

    # The enlarged diagram completely covers the temporary source card.
    card = CARDS[0].move(275, 0)
    scan = 1 if c.reduced_motion else min(1, (c.animation_time - view.started) / .46)
    example(c, card, view.selected, scan=scan)
    diagram = c.screen.subsurface((card.x, card.y + 118, card.w, 282))
    c.screen.blit(pg.transform.scale_by(diagram, 2), (120, 185))


def draw(game):
    c = game.c
    c.board_buttons = True
    c.box((65, 22, 1150, 740), PAPER)
    c.box((65, 22, 1150, 8), RUBY)
    c.button(BACK, "Back [Esc]", game.back, picture="back")
    view = game.selector_reference
    lesson_zoom.action(c, XRAY, "Hide" if view.large else "X-ray", partial(view.toggle, c),
                       FOAM, key="X", picture="lens")
    if view.large:
        c.text("Selector reference", 104, 47, 28, PRINT, True)
        close_up(c, view)
        return
    c.text("Selector reference", 104, 87, 28, PRINT, True)
    c.text("A and B carry values. C chooses which one reaches L.", 105, 146, 26, PRINT)
    c.box((105, 193, 1070, 3), RUBY)
    if view.hidden is not None and under_pointer(c) != view.hidden:
        view.hidden = None
    for i, card in enumerate(CARDS):
        if example(c, card, i, allow_hover=view.hidden != i):
            view.selected = i
    cue = "Move away, then hover again." if view.hidden is not None else "Hover over either slanted shape to see its gates."
    center(c, f"{cue} Gold follows the chosen input, even at 0.", (640, 713), 23, PRINT)
