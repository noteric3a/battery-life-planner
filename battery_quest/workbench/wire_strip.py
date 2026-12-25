"""Pick colors in the toolbar when probes or the docked guide occupy the board."""

import pygame as pg

from battery_quest.common import board_buttons, board_text
from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.common.menu_motion import ease
from battery_quest.common.wire_picker import ARROWS, DIGITS, NAMES, WirePicker, cable
from battery_quest.common.wiring import WIRE_COLORS
from battery_quest.island import island_board as board
from battery_quest.island.island_art import SEA
from battery_quest.island.island_choices import MODIFIERS


HANDLE = pg.Rect(668, 30, 108, 32)


class WireStrip(WirePicker):
    """Borrow the probe toolbar. Keep the readings, zoom controls and aim visible."""

    def __init__(self):
        self.focus = None
        self.open = False
        self.changed = -1
        self.picked = None
        self.key_at = -1
        self.last_click = None
        self.place_row(False)

    def place_row(self, docked, offset=0):
        """Follow the toolbar as Guide slides in, leaving the last rail exposed."""
        y = 619 + offset if docked else 731
        if hasattr(self, "row") and self.row.y == y:
            return
        self.row = pg.Rect(16, y, 909, 47)
        self.legend = pg.Rect(19, min(676 + offset, 745) if docked else 691, 700, 38)
        self.keys = [pg.Rect(222, y + 6, 81, 36)]
        self.keys.extend(pg.Rect(309 + i * 49, y + 6, 44, 36) for i in range(len(WIRE_COLORS)))
        self.pick = pg.Rect(714, y + 6, 115, 36)
        self.cancel = pg.Rect(837, y + 6, 78, 36)

    def close(self, c):
        self.open = False
        self.changed = c.animation_time
        self.focus = None

    def event(self, w, app, g, event):
        c = g.c
        down = event.type == pg.MOUSEBUTTONDOWN
        key = event.type == pg.KEYDOWN
        if self.open and event.type == pg.MOUSEWHEEL:
            return True
        if not (down or key or self.open and event.type == pg.MOUSEMOTION):
            return False
        if down and self.last_click:
            pos, when = self.last_click
            self.last_click = None
            # A double click on a spool must not land on Clear tips or Move black.
            if c.animation_time - when < .25 and pg.Vector2(pos).distance_squared_to(event.pos) <= 25:
                w.swallow_up = event.button
                return True
        self.picked = None
        mod = getattr(event, "mod", 0)
        hotkey = key and event.key == pg.K_c and not mod & MODIFIERS
        handle = (down and event.button == 1 and g.tips is not None and not w.panels
                  and not w.drawer and HANDLE.collidepoint(event.pos))
        if hotkey or handle:
            if self.open:
                if not getattr(event, "repeat", False):
                    self.close(c)
            elif (g.mode == "play" and (g.tips is not None or w.panels or "colors" not in w.controls)
                  and not (g.moving_wire or g.wire_marker or g.view.pan_button or g.view.space)
                  and g.drag is None and g.moving is None and not getattr(event, "repeat", False)):
                if w.drawer:
                    w.toggle(w.drawer, c)
                    w.last_drawer = None
                self.place_row(w.panels, w.board_frame().bottom - board.BOARD.bottom)
                self.open = True
                self.changed = c.animation_time
                self.key_at = -1
                self.last_click = None
            else:
                return False
            if down:
                w.swallow_up = event.button
            return True
        if not self.open:
            return False
        color = g.wires.get(g.selected, g.ink)

        def choose(value):
            self.close(c)
            self.picked = value
            g.pick_color(value)
            if g is app.campaign:
                g.drafts.save(g)
            else:
                g.autosave()

        if key:
            if event.key in ARROWS:
                self.key_at = c.animation_time
            if mod & MODIFIERS and event.key in (*DIGITS, pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE, pg.K_c):
                return True
            if self.key(event, color, choose):
                return True
            if event.key in (pg.K_LCTRL, pg.K_RCTRL, pg.K_LALT, pg.K_RALT, pg.K_LGUI, pg.K_RGUI):
                return True
            if not getattr(event, "repeat", False):
                self.close(c)
            return event.key == pg.K_ESCAPE
        if not down:
            w.cursor = event.pos
            if any(r.collidepoint(event.pos) for r in self.keys):
                self.point(event.pos)
            return True
        if not self.row.collidepoint(event.pos):
            if self.legend.collidepoint(event.pos):
                w.swallow_up = event.button
                return True
            self.close(c)
            if w.board_frame().collidepoint(event.pos):
                w.swallow_up = event.button
                return True
            return False
        w.swallow_up = event.button
        if event.button == 1:
            for i, box in enumerate(self.keys):
                if box.collidepoint(event.pos):
                    choose(NAMES[i])
                    break
            else:
                if self.pick.collidepoint(event.pos):
                    choose(color if self.focus is None else NAMES[self.focus])
                elif self.cancel.collidepoint(event.pos):
                    self.close(c)
        if not self.open:
            self.last_click = event.pos, c.animation_time
        return True

    def handle(self, c, g, cursor):
        board_buttons.draw(c, HANDLE, "Color [C]", swatch=WIRE_COLORS.get(g.ink, MINT),
                           hot=HANDLE.collidepoint(cursor), active=self.open, age=c.animation_time - self.changed)

    def draw_row(self, c, g, workspace):
        age = c.animation_time - self.changed
        if not self.open and not (self.picked and 0 <= age < 1.25):
            return
        self.place_row(workspace.panels, workspace.board_frame().bottom - board.BOARD.bottom)
        cursor = workspace.cursor
        # The Try button remains live beside the gate. Share the actual painted
        # bounds with the hit test so the legend never intercepts that click.
        self.legend.width = 496 if g.gate_focus.target(g) is not None else 700
        legend = self.legend.copy()
        c.box(legend, SEA)
        if not self.open:
            color = WIRE_COLORS.get(self.picked, MINT)
            cable(c, 31, legend.centery + 3, color, 1 if c.reduced_motion else ease(age, .27))
            label = "Wire color" if g.selected else "Next wire"
            board_text.show(c, (98, legend.y, 225, legend.h), f"{label}   ·   {self.picked}", MINT, 20)
            if c.keyboard_contact:
                board_text.show(c, (325, legend.y, 188, legend.h), board.address(c.keyboard_contact), GOLD, 18)
            return
        keys = (("0-8", "Color"), ("ARROWS", "Browse"), ("ENTER", "Pick"), ("ESC", "Cancel"))
        if c.keyboard_contact and legend.width > 600:
            board_text.show(c, (29, legend.y, 116, legend.h), board.address(c.keyboard_contact), GOLD, 18)
            legend.left += 127
            legend.width -= 127
        board_text.key_row(c, legend.inflate(-18, 0), keys, "ARROWS", c.animation_time - self.key_at)
        color = g.wires.get(g.selected, g.ink)
        index = NAMES.index(color) if self.focus is None else self.focus
        y = self.row.top
        c.box(self.row, SEA, MINT)
        mark = c.menu.motion(c, "toolbar color", self.keys[index].centerx, .12)
        since = max(mark.start, self.changed)
        phase = 1 if c.reduced_motion else ease(c.animation_time - since, .22)
        cable(c, 29, y + 28, WIRE_COLORS.get(NAMES[index], MINT), phase)
        board_text.show(c, (94, y + 2, 120, 20), "Recolor" if g.selected else "Next wire", WHITE, 17)
        board_text.show(c, (94, y + 22, 120, 23), NAMES[index], GOLD, 20)
        self.draw_spools(c, color)
        x = round(mark.value(c.animation_time))
        for offset, width in enumerate((16, 12, 8, 4)):
            c.box((x - width // 2, y + 1 + offset * 2, width, 2), GOLD)
        if not c.reduced_motion and 0 <= age < .2:
            board_buttons.rim_flash(c, self.row, age / .2)
        board_buttons.draw(c, self.pick, "Pick", MINT, INK, hot=self.pick.collidepoint(cursor), age=-1)
        board_buttons.draw(c, self.cancel, "Esc", hot=self.cancel.collidepoint(cursor), age=-1)
