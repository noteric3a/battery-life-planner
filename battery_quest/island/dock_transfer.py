"""The first fresh tutorial finish checks a second lantern on a rearranged board."""

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island import spare_holes, wire_practice
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN
from battery_quest.island.island_choices import MODIFIERS


BOARD = pg.Rect(44, 125, 730, 615)
SIDE = pg.Rect(804, 125, 432, 296)
ACTION = pg.Rect(804, 449, 432, 62)
UNDO = pg.Rect(804, 529, 206, 55)
RESET = pg.Rect(1030, 529, 206, 55)
STRIP = pg.Rect(804, 603, 432, 55)
BACK = pg.Rect(804, 676, 432, 55)


def point(hole):
    """Project a physical contact onto the enlarged repair board."""
    original = wire_practice.REPAIR_BOARD
    x, y = wire_practice.point(hole)
    return (BOARD.x + round((x - original.x) * BOARD.w / original.w),
            BOARD.y + round((y - original.y) * BOARD.h / original.h))


def hole_at(pos):
    """Use the same scale for the sockets that are seen and pressed."""
    if not BOARD.collidepoint(pos):
        return None
    original = wire_practice.REPAIR_BOARD
    x, y = pos
    native = (original.x + (x - BOARD.x) * original.w // BOARD.w,
              original.y + (y - BOARD.y) * original.h // BOARD.h)
    return wire_practice.pad_at(native, spare_holes.PADS)


class DockTransfer:
    def __init__(self, level):
        lamp = next(part for part in level.modules if part.led)
        self.repair = spare_holes.Repair(lamp, spare_holes.DOCK)
        self.show_strip = False
        self.painted_lit = None
        self.confirmed = False

    @property
    def lit(self):
        return self.repair.lit

    def action(self, game):
        if self.painted_lit != self.lit or game.mode != "dock_transfer":
            return
        if self.lit:
            if game.ready:
                self.confirmed = True
                game.complete()
        else:
            self.repair.enter(game.c.animation_time)

    def toggle_strip(self):
        self.show_strip = not self.show_strip

    def event(self, game, event):
        """Retire the old action before a lit lantern can be signed off."""
        if self.painted_lit != self.lit:
            return
        c, repair = game.c, self.repair
        if event.type == pg.MOUSEMOTION:
            repair.hover = hole_at(event.pos)
            if repair.hover:
                repair.aim = None
            return
        if event.type == pg.MOUSEBUTTONDOWN:
            if BOARD.collidepoint(event.pos):
                if event.button == 1:
                    repair.aim = None
                    c.press(event.pos)
                    repair.choose(hole_at(event.pos), c.animation_time)
                elif event.button == 3:
                    repair.undo()
            elif event.button == 1:
                c.hit(event.pos)
            return
        if event.type != pg.KEYDOWN or not c.targets:
            return
        key = event.key
        mod = getattr(event, "mod", 0) & MODIFIERS
        if mod and not (key == pg.K_z and not mod & ~pg.KMOD_CTRL):
            return
        if getattr(event, "repeat", False) and key not in spare_holes.DIRECTION:
            return
        if key in spare_holes.DIRECTION or key in (pg.K_w, pg.K_TAB):
            if not repair.end:
                repair.move(key)
            return
        control = {
            pg.K_RETURN: (ACTION, lambda: self.action(game)),
            pg.K_KP_ENTER: (ACTION, lambda: self.action(game)),
            pg.K_z: (UNDO, repair.undo),
            pg.K_BACKSPACE: (UNDO, repair.undo),
            pg.K_r: (RESET, repair.reset),
            pg.K_h: (STRIP, self.toggle_strip),
            pg.K_ESCAPE: (BACK, game.back),
        }.get(key)
        if control:
            rect, action = control
            c.press(rect.center)
            action()

    def draw(self, game):
        c, repair = game.c, self.repair
        self.painted_lit = self.lit
        c.box((0, 0, 1280, 105), SEA)
        c.text("SPARE LANTERN", 44, 22, 29, SUN, True)
        board_text.show(c, (44, 62, 1192, 30), "Light the spare lantern with one jumper.", WHITE, 27)
        # Draw the same pixel board as Controls, then scale the board without scaling its UI.
        wire_practice.WirePractice.draw_repair_board(c, repair, reveal_strip=self.show_strip)
        view = c.screen.subsurface(wire_practice.REPAIR_BOARD)
        c.screen.blit(pg.transform.scale(view, BOARD.size), BOARD)
        pg.draw.rect(c.screen, EDGE, BOARD, 2)
        c.box(SIDE, SEA, EDGE)
        state = "Lantern lit" if self.lit else "Lantern dark"
        board_text.show(c, (828, 155, 384, 51), state, MINT if self.lit else SUN, 34)
        hint = "Ready for Level 1." if self.lit else repair.note()
        board_text.show(c, (828, 226, 384, 93), hint, FOAM, 27, rows=3)
        if self.show_strip and not self.lit:
            tip = ("Outlined holes share one metal strip." if repair.aim or repair.hover
                   else "Point to a hole to reveal its strip.")
            board_text.show(c, (828, 338, 384, 65), tip, MINT, 24, rows=2)
        label = "Finish tutorial" if self.lit else repair.action().partition(" [")[0]
        c.game_button(ACTION, label, lambda: self.action(game), MINT, INK,
                      shortcut="Enter", primary=True)
        c.game_button(UNDO, "Undo", repair.undo, TILE, shortcut="Z", picture="undo", muted=not repair.start)
        c.game_button(RESET, "Reset", repair.reset, TILE, shortcut="R", picture="replay")
        c.game_button(STRIP, "Hide strip" if self.show_strip else "Show strip", self.toggle_strip,
                      TILE, shortcut="H", picture="lens")
        c.game_button(BACK, "Back to board", game.back, TILE, shortcut="Esc", picture="back")
