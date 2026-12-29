"""Browse pictures and pin labels without changing the active practice circuit."""

from functools import partial

import pygame as pg

from battery_quest.common.console import MINT, TILE, WHITE, font
from battery_quest.island.clock_art import control
from battery_quest.island.fixture_names import fixture_name
from battery_quest.island.guide_buttons import keycap
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_parts import pixel_part


OPEN = pg.Rect(98, 133, 309, 43)
BACK = pg.Rect(1010, 40, 192, 60)
PREV = pg.Rect(596, 40, 102, 60)
NEXT = pg.Rect(860, 40, 102, 60)
ACCEPT = pg.Rect(911, 674, 291, 65)
FULL_REFERENCE = pg.Rect(625, 674, 268, 65)
PER_PAGE = 12


def table_size(level):
    """Keep practice controls still even on a partly filled last page."""
    rows = 1 + min(PER_PAGE, len(level.modules))
    return rows, min(32, 288 // rows)


def label_size(text, size, width):
    """Fit even the longest pin group without dropping its last contact."""
    while size > 14 and font(size).size(text)[0] > width:
        size -= 1
    return size


def labels(m):
    """Give matching parts distinct names using the lettering on their terminals."""
    pins = m.pins
    if m.led:
        legs = f"+ {pins[0]}    − {pins[1]}"
        if m.fixture:
            return fixture_name(m), f"{m.label}    {legs}"
        return m.label, legs
    if m.ohms:
        return m.label, f"Ends   {pins[0]}    {pins[1]}"
    if m.is_button:
        return m.label, "    ".join(m.terminals)
    if m.label == "D flip-flop":
        return m.label, f"Save {pins[0]} in {pins[1]} on Tick"
    if m.is_controller:
        return "Nano", "    ".join(pins)
    contacts = (*pins[:-1], *(name for name, _ in m.supply))
    return f"{m.label}    Out {pins[-1]}", "  ".join(contacts)


class PartPicker:
    """Only confirming a different part should start a new practice trace."""

    def __init__(self, game, *, from_board=False):
        self.modules = game.level.modules
        self.focus = self.modules.index(game.sheet_module)
        self.from_board = from_board
        self.drawn = None

    @property
    def page(self):
        return self.focus // PER_PAGE

    @property
    def pages(self):
        return (len(self.modules) + PER_PAGE - 1) // PER_PAGE

    def cards(self):
        start = self.page * PER_PAGE
        count = min(PER_PAGE, len(self.modules) - start)
        rows = (count + 1) // 2
        step = min(215, 550 // rows)
        y = 116 + (550 - rows * step) // 2
        x = 364 if count == 1 else 76
        return tuple((start + i, pg.Rect(x + i // rows * 574, y + i % rows * step, 552, step - 10))
                     for i in range(count))

    def select(self, game, index):
        if (game.mode != "part_picker" or game.part_picker is not self
                or self.drawn != self.focus or index // PER_PAGE != self.page):
            return
        module = self.modules[index]
        if game.sheet_module is not module:
            game.select_pin_demo(module)
        if self.from_board:
            game.part_reference = "part"
            game.mode = "sheet"
            game.c.targets.clear()
        else:
            game.back()

    def open_full(self, game):
        """Open the level table directly from the illustrated entry screen."""
        if (self.from_board and game.mode == game.drawn_mode == "part_picker"
                and game.part_picker is self and self.drawn is not None):
            game.part_reference = "full"
            game.mode = "sheet"
            game.c.targets.clear()

    def turn(self, direction):
        if self.drawn is None or self.drawn // PER_PAGE != self.page:
            return
        first = (self.page + direction) % self.pages * PER_PAGE
        self.focus = min(first + self.focus % PER_PAGE, len(self.modules) - 1)

    def key(self, game, key):
        c = game.c
        if key in (pg.K_ESCAPE, pg.K_F3):
            c.press(BACK.center)
            game.back()
        elif key == pg.K_d and self.from_board:
            c.press(FULL_REFERENCE.center)
            self.open_full(game)
        elif key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE):
            if self.drawn == self.focus:
                c.press(ACCEPT.center)
                self.select(game, self.focus)
        elif key in (pg.K_DOWN, pg.K_UP):
            self.focus = (self.focus + (1 if key == pg.K_DOWN else -1)) % len(self.modules)
        elif key in (pg.K_LEFT, pg.K_RIGHT):
            cards = self.cards()
            rows = (len(cards) + 1) // 2
            row = self.focus % PER_PAGE % rows
            column = 0 if key == pg.K_LEFT else rows
            self.focus = cards[min(row + column, len(cards) - 1)][0]
        elif key in (pg.K_PAGEUP, pg.K_PAGEDOWN) and self.pages > 1:
            c.press((PREV if key == pg.K_PAGEUP else NEXT).center)
            self.turn(-1 if key == pg.K_PAGEUP else 1)

    def draw(self, game):
        c = game.c
        self.drawn = self.focus
        c.board_buttons = True
        c.box((36, 22, 1208, 740), DEEP, EDGE)
        c.box((38, 24, 1204, 4), MINT)
        c.text("Choose a part", 76, 55, 30, MINT, True)
        control(c, BACK, "Back", game.back, "Esc", FOAM, 26)
        if self.pages > 1:
            control(c, PREV, "Prev", partial(self.turn, -1), fill=TILE)
            control(c, NEXT, "Next", partial(self.turn, 1), fill=TILE)
            center(c, f"{self.page + 1} / {self.pages}", (780, 70), 26, WHITE)
        else:
            center(c, f"Part {self.focus + 1} of {len(self.modules)}", (751, 70), 27, FOAM)
        for i, rect in self.cards():
            self.card(game, i, rect)
        for i, direction in enumerate(("Left", "Right", "Up", "Down")):
            c.screen.blit(keycap(direction), (77 + 48 * i, 690))
        c.text("Choose", 279, 690, 26, WHITE)
        module = self.modules[self.focus]
        if game.sheet_return == "lesson":
            text = "Lesson"
        elif module.pins[0] in game.pins:
            text = f"On board B{game.pins[module.pins[0]][1] + 1}"
        else:
            text = "Off board"
        center(c, text, (513 if self.from_board else 660, 706), 25, FOAM)
        if self.from_board:
            control(c, FULL_REFERENCE, "Full datasheet", partial(self.open_full, game), "D", FOAM, 26)
        control(c, ACCEPT, "Open", partial(self.select, game, self.focus), "Enter", MINT, 27)

    def card(self, game, index, rect):
        c, m = game.c, self.modules[index]
        active = index == self.focus
        hot = rect.collidepoint(c.pointer)
        lift = round(c.menu.slide(c, ("part", index), 4 if hot or active else 0))
        c.game_button(rect, "", partial(self.select, game, index), SEA if not active else "#21595b", hot=hot)
        scale = min(4, (rect.h - 12) // 20)
        picture = pixel_part(m, (), scale)
        x = rect.x + (120 if scale == 4 else 98)
        y = rect.centery - 2
        c.screen.blit(picture, picture.get_rect(center=(x, y - lift)))
        left = rect.x + (242 if scale == 4 else 194)
        name, contacts = labels(m)
        size = 32 if rect.h >= 100 else 28
        width = rect.right - 40 - left
        c.text(name, left, y - size - 5, label_size(name, size, width), MINT if active else WHITE)
        c.text(contacts, left, y + 3, label_size(contacts, size - 3, width), FOAM)
        if active:
            x = rect.right - 25
            pg.draw.polygon(c.screen, SUN, ((x - 9, y - 12), (x + 5, y), (x - 9, y + 12)))
            c.box((rect.left + 4, y - 24, 6, 48), MINT)
