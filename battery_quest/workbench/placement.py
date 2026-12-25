"""A reversible part preview. Keep the design and its jumper ends intact until Drop."""

from copy import copy
from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, RED, TILE, WHITE
from battery_quest.common.contact_motion import draw_contacts
from battery_quest.common.menu_keys import ARROWS as ICONS
from battery_quest.common.wiring import ROWS, allowed_rows, art_of, dimensions, locations

ARROWS = {pg.K_LEFT: (-1, 0), pg.K_RIGHT: (1, 0), pg.K_UP: (0, -1), pg.K_DOWN: (0, 1)}
ACCEPT = pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE
MOVE_KEYS = {
    pg.K_LEFT: pg.Rect(862, 741, 40, 36), pg.K_UP: pg.Rect(912, 741, 40, 36),
    pg.K_DOWN: pg.Rect(962, 741, 40, 36), pg.K_RIGHT: pg.Rect(1012, 741, 40, 36),
    pg.K_h: pg.Rect(1068, 741, 200, 36),
}


def reveal(b, rect):
    """Pan only if a part would leave the visible area. Large bodies stay centered."""
    visible = b.camera.crop.inflate(-24, -24)
    dx = min(0, rect.left - visible.left) + max(0, rect.right - visible.right)
    dy = min(0, rect.top - visible.top) + max(0, rect.bottom - visible.bottom)
    if rect.w > visible.w:
        dx = rect.centerx - visible.centerx
    if rect.h > visible.h:
        dy = rect.centery - visible.centery
    if dx or dy:
        b.camera.move(dx, dy, b.area)
        b.move_pointer(b.pointer)


def cycle_part(b, backwards):
    """Follow the visible boards and rows in reading order."""
    order = sorted(b.layout.positions, key=lambda name: (b.layout.positions[name][0],
                   b.rect(name).centery, b.rect(name).centerx, name))
    if not order:
        b.app.notice = "Press F2 to find a part, then Enter to pick it up."
        return
    if b.selected in order:
        ref = order[(order.index(b.selected) + (-1 if backwards else 1)) % len(order)]
    else:
        ref = order[-1 if backwards else 0]
    if b.layout.positions[ref][0] != b.page:
        b.page_to(b.layout.positions[ref][0])
    # The last pin under a stationary mouse no longer owns the board highlight.
    b.move_pointer((-100, -100))
    b.select([ref])
    reveal(b, b.rect(ref))
    b.app.notice = f"{ref}   {b.board[ref].label}    ·    E   Actions     M   Move     R   Rotate     Tab   Next part"


class Placement:
    def __init__(self):
        self.reset()

    def reset(self):
        self.ref = self.spot = self.before = self.original_page = None
        self.original_panel = self.original_area = None
        self.turns = 0
        self.shown = None
        self.changed = -1
        self.keyboard = False
        self.held = False
        self.pressed = None
        self.key_at = -1
        self.origin = self.destination = None

    def start(self, b, name, ref=None, *, keyboard=True):
        self.reset()
        self.ref = ref
        self.before = b.camera.crop.copy(), b.camera.zoom
        self.original_page = b.page
        panel = b.panels.get(b.page)
        self.original_panel = panel.topleft if panel is not None else None
        self.original_area = b.area
        self.turns = b.layout.turns.get(ref, 0)
        self.keyboard = keyboard
        b.cursor.clear()
        b.pending = b.selected_wire = b.drag = None
        b.app.edits.box_mode = False
        b.app.edits.join_mode = None
        b.armed = name
        self.spot = b.layout.positions[ref] if ref else self.initial(b)
        self.show(b)
        if not keyboard and self.spot:
            b.app.notice = f"Click the board to place {name}. Arrows adjust. R rotates. Esc cancels."

    def move_part(self, b, ref):
        self.start(b, b.board[ref].label, ref)
        b.app.planner.dock(b.app, False)

    def origin_view(self, b):
        """Locate the pre-lift view after boards have changed their grid positions."""
        crop, zoom = self.before
        area = b.area
        if area != self.original_area and crop.contains(self.original_area):
            camera = copy(b.camera)
            camera.crop = crop.copy()
            camera.fit(area, area.center)
            return camera.crop, camera.zoom
        panel = b.panels.get(self.original_page)
        if panel is not None and self.original_panel is not None:
            x, y = self.original_panel
            crop = crop.move(panel.x - x, panel.y - y)
        return crop, zoom

    def art(self, b):
        return art_of(b.board[self.ref]) if self.ref else b.app.catalog[b.armed].art

    def initial(self, b):
        """Start close to the middle of the visible board, preferring unoccupied holes."""
        if not b.panels:
            return None
        area = b.camera.crop.clip(b.panels[b.page])
        point = (area or b.panels[b.page]).center
        art = self.art(b)
        _, x, y = b.snapped(art, point, self.turns, b.page)
        width = b.layout.columns(b.page) - dimensions(art, self.turns)[0] + 1
        choices = ((b.page, c, r) for c in range(width) for r in allowed_rows(art, self.turns))
        for spot in sorted(choices, key=lambda p: abs(p[1] - x) + abs(p[2] - y)):
            if b.layout.fits(b.board, art, spot, self.ref, self.turns):
                return spot
        return b.page, x, y

    def target(self, b):
        if self.spot:
            return self.spot
        if b.viewport.collidepoint(b.pointer):
            return b.snapped(self.art(b), b.mouse, self.turns)

    def follow(self, b, pos):
        """After an explicit move, crossing the board must not shift the chosen holes."""
        if self.held or not b.viewport.collidepoint(pos):
            return
        self.spot = b.snapped(self.art(b), b.camera.world(pos), self.turns)
        if self.spot:
            b.page = self.spot[0]
        self.keyboard = False

    def ready(self, b, spot):
        return b.layout.fits(b.board, self.art(b), spot, self.ref, self.turns)

    def show(self, b):
        if not self.spot:
            b.app.notice = "Choose a powered or blank board, or press Esc to cancel."
            return
        b.page = self.spot[0]
        reveal(b, b.part_rect(self.art(b), self.spot, self.turns))
        b.app.notice = ("Spot held. Click a hole to place there, or use H to follow the mouse." if self.held
                        else "Click to place. Arrows move. R rotates. Tab finds a free spot.")
        if len(b.panels) > 1:
            b.app.notice += "   PgUp / PgDn   Boards"

    def label(self, b):
        spot = self.target(b)
        if not spot:
            return f"Place {b.armed} on open holes   ·   Esc cancels"
        _, page, x, y = next(iter(locations(self.art(b), spot, self.turns).values()))
        state = "Ready" if self.ready(b, spot) else "Occupied"
        return f"{state}    ·    {b.armed}    ·    Board {page + 1}    {ROWS[y]}{x+1}    ·    {self.turns*90}°"

    def seek(self, b, reverse):
        self.keyboard = True
        self.held = True
        if not self.spot:
            self.spot = self.initial(b)
            self.show(b)
            return
        art = self.art(b)
        page, column, row = self.spot
        rows = allowed_rows(art, self.turns)
        width = b.layout.columns(page) - dimensions(art, self.turns)[0] + 1
        count = width * len(rows)
        here = rows.index(row) * width + column
        for step in range(1, count):
            j, i = divmod((here + (-step if reverse else step)) % count, width)
            spot = page, i, rows[j]
            if self.ready(b, spot):
                self.spot = spot
                self.show(b)
                return
        b.motion.rejected = b.part_rect(art, self.spot, self.turns)
        b.app.notice = "No other free spot in this orientation. Try R or choose + Board."

    def commit(self, b):
        spot = self.target(b)
        if not spot:
            self.spot = self.initial(b)
            self.show(b)
            return
        if b.place_at(b.armed, self.ref, spot, self.turns):
            if self.keyboard:
                first = next(iter(locations(self.art(b), spot, self.turns).values()))
                b.app.canvas.press(b.camera.screen(b.point(first)))
            b.armed = None
            if b.app.planner:
                b.app.planner.close_placement(b.app)
            self.reset()

    def rotate(self, b):
        self.keyboard = True
        self.spot = self.target(b) or self.initial(b)
        if not self.spot:
            self.show(b)
            return
        art = self.art(b)
        page, col, row = self.spot
        for advance in (1, 2, 3):
            turns = (self.turns + advance) % 4
            if rows := allowed_rows(art, turns):
                self.turns = turns
                limit = b.layout.columns(page) - dimensions(art, turns)[0]
                self.spot = (page, min(limit, col), min(rows, key=lambda r: abs(r - row)))
                self.show(b)
                return
        b.app.notice = "This part has one orientation."

    def key(self, b, event):
        code, mod = event.key, getattr(event, "mod", 0)
        if mod & (pg.KMOD_CTRL | pg.KMOD_GUI | pg.KMOD_ALT):
            return code in (pg.K_x, pg.K_y, pg.K_v, pg.K_c) or (code == pg.K_z and bool(mod & pg.KMOD_SHIFT))
        if code in (pg.K_DELETE, pg.K_BACKSPACE, pg.K_m, pg.K_e):
            return True
        if code not in (*MOVE_KEYS, *ACCEPT, pg.K_TAB, pg.K_PAGEUP, pg.K_PAGEDOWN, pg.K_r):
            return False
        if mod & pg.KMOD_SHIFT and code != pg.K_TAB:
            return True
        self.keyboard = True
        if code == pg.K_h:
            if not getattr(event, "repeat", False):
                self.adjust(b, code)
            return True
        if code == pg.K_r or code in ACCEPT:
            if not getattr(event, "repeat", False):
                (self.rotate if code == pg.K_r else self.commit)(b)
            return True
        if code == pg.K_TAB:
            self.seek(b, mod & pg.KMOD_SHIFT)
            return True
        self.adjust(b, code)
        return True

    def adjust(self, b, code, *, clicked=False):
        if not b.armed or b.app.planner.busy(b):
            return
        self.pressed, self.key_at = code, b.app.canvas.animation_time
        self.spot = self.target(b) or self.initial(b)
        if not self.spot:
            self.show(b)
            return
        if code == pg.K_h:
            if clicked:
                b.app.dismiss_press = b.app.planner.pointer, self.key_at, b.app.active_dialog()
            self.held = not self.held
            if not self.held:
                self.follow(b, b.pointer)
            self.show(b)
            return
        self.held = self.keyboard = True
        page, col, row = self.spot
        if code in (pg.K_PAGEUP, pg.K_PAGEDOWN):
            pages = sorted(b.panels)
            index = pages.index(page) + (1 if code == pg.K_PAGEDOWN else -1)
            if 0 <= index < len(pages):
                page = pages[index]
        dx, dy = ARROWS.get(code, (0, 0))
        art = self.art(b)
        rows = allowed_rows(art, self.turns)
        limit = b.layout.columns(page) - dimensions(art, self.turns)[0]
        self.spot = page, max(0, min(col + dx, limit)), rows[max(0, min(rows.index(row) + dy, len(rows)-1))]
        self.show(b)

    def draw_drop(self, b, seek, place, *, compact=False):
        """Keep the pin outline, the drop action and its recovery in agreement."""
        c = b.app.canvas
        spot = self.target(b)
        blocked = spot is not None and not self.ready(b, spot)
        find = "Free spot"
        c.button(seek, find, partial(self.seek, b, False), GOLD if blocked else TILE, INK if blocked else WHITE)
        label = "Blocked" if blocked else "Place"
        picture = "warning" if blocked else "parts"
        c.button(place, label, partial(self.commit, b), RED if blocked else MINT, INK,
                 picture=None if compact else picture)

    def draw_keys(self, b):
        c = b.app.canvas
        c.text("Move", 804, 748, 16, WHITE)
        for key, rect in MOVE_KEYS.items():
            age = c.animation_time - self.key_at if key == self.pressed else -1
            label, icon, fill, ink = "", ICONS.get(key), TILE, WHITE
            if key == pg.K_h:
                label = "Follow mouse [H]" if self.held else "Hold spot [H]"
                icon = "mouse" if self.held else "aim"
                fill, ink = (GOLD if self.held else MINT), INK
            c.game_button(rect, label, partial(self.adjust, b, key, clicked=True), fill, ink,
                          picture=icon, age=age, hot=rect.collidepoint(b.app.planner.pointer))

    def body(self, b, rect, art, spot):
        """Slide the part between nearby keyboard positions, never across a board switch."""
        c = b.app.canvas
        state = (art, spot, self.turns)
        destination = pg.Vector2(rect.topleft) + b.camera.crop.topleft
        if c.reduced_motion or not self.keyboard:
            self.origin = self.destination = destination
        if state != self.shown:
            last = self.destination
            if (self.shown and self.shown[1][0] == spot[0] and self.turns == self.shown[2]
                    and last.distance_to(destination) <= 65):
                self.origin = self.position(c)
            else:
                self.origin = destination
            self.destination = destination
            self.shown, self.changed = state, c.animation_time
        return b.camera.local(round(self.position(c)))

    def position(self, c):
        phase = min(1, (c.animation_time - self.changed) / .11)
        return self.origin.lerp(self.destination, 1 - (1 - phase) ** 3)

    def draw(self, b, screen, rect, art, spot, valid):
        """Keep the bracket and contact markers on the exact drop target."""
        c = b.app.canvas
        phase = (c.animation_time - self.changed) / .15
        if not c.reduced_motion and phase < 1:
            draw_contacts(screen, phase, [(rect, GOLD, False)], [])
        for h in locations(art, spot, self.turns).values():
            x, y = b.camera.local(b.point(h))
            pg.draw.rect(screen, INK, (x - 5, y - 5, 11, 11))
            pg.draw.rect(screen, MINT if valid else GOLD, (x - 4, y - 4, 9, 9), 2)
            pg.draw.rect(screen, GOLD, (x - 1, y - 1, 3, 3))
