"""Keyboard access to the battery workbench's pins, holes and supply jacks."""

from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, TILE, WHITE
from battery_quest.common.menu_keys import ARROWS as ICONS
from battery_quest.common.wiring import LOWER_MINUS, LOWER_PLUS, TOP_MINUS, TOP_PLUS, hole, normalized_wire, rail_hole


RAILS = TOP_PLUS, TOP_MINUS, LOWER_PLUS, LOWER_MINUS
ARROWS = {pg.K_LEFT: (-1, 0), pg.K_RIGHT: (1, 0), pg.K_UP: (0, -1), pg.K_DOWN: (0, 1)}
ACCEPT = pg.K_RETURN, pg.K_KP_ENTER
SHORT_RISK = "Would short power to ground"
SUPPLY_RISK = "Would join two supplies"
WARNINGS = {SHORT_RISK: "Short", SUPPLY_RISK: "Join"}
BUTTONS = {
    pg.K_LEFT: pg.Rect(663, 741, 40, 36), pg.K_UP: pg.Rect(713, 741, 40, 36),
    pg.K_DOWN: pg.Rect(763, 741, 40, 36), pg.K_RIGHT: pg.Rect(813, 741, 40, 36),
    pg.K_TAB: pg.Rect(869, 741, 110, 36), pg.K_RETURN: pg.Rect(995, 741, 174, 36),
    pg.K_ESCAPE: pg.Rect(1185, 741, 83, 36),
}


def at(b, page, col, row):
    """Resolve the same physical end as a click. A covered hole is never a target."""
    width = b.layout.columns(page)
    if col == width + 2 and row in RAILS:
        spot = ("jack", page, col, row)
    elif 0 <= col < width and (row not in RAILS or rail_hole(col)):
        spot = hole(page, col, row)
    else:
        return None
    end = b.hit(b.point(spot))
    if end and end[0] != "body":
        return end
    return None


def order(b, end):
    _, _, col, row = b.end_hole(end)
    return row, col


def stops(b):
    """Visit every rail, mounted pin, source and exposed wire end in reading order."""
    page = b.page
    candidates = {hole(page, 0, row) for row in RAILS}
    candidates.update(end for end, h in b.pad_holes.items() if h[1] == page)
    for key, feed in b.layout.feeds.items():
        if feed.page == page:
            candidates.update(("source", key, pole) for pole in "+-")
    for wire in b.layout.wires:
        for end in wire:
            if end[:2] == ("hole", page):
                candidates.add(end)
    return sorted((end for end in candidates if b.hit(b.point(b.end_hole(end))) == end),
                  key=lambda end: order(b, end))


def neighbor(b, current, key, column):
    """Skip plastic and empty rail gaps. Return to the original column after a gap."""
    dx, dy = ARROWS[key]
    _, page, col, row = b.end_hole(current)
    if dy:
        col = column
    while True:
        col += dx
        row += dy
        if not (0 <= col <= b.layout.columns(page) + 2 and TOP_PLUS <= row <= LOWER_MINUS):
            return current
        x = col
        if dy and row in RAILS and col < b.layout.columns(page) and not rail_hole(col):
            x -= 1
        if end := at(b, page, x, row):
            return end


class WireCursor:
    """Keep aim separate from the mouse, the loose wire and saved board contents."""

    def __init__(self):
        self.target = self.column = None
        self.changed = -1
        self.location = ""
        self.key_at = -1
        self.pressed = self.clicked = self.aim_pointer = None

    def clear(self):
        self.target = self.column = None
        self.location = ""
        self.pressed = self.clicked = self.aim_pointer = None

    def validate(self, b, *, keep_in_view=False):
        """A project edit can remove a pin, move a supply or cover a free hole."""
        end = self.target
        if end is None:
            return
        if ((end[0] == "pin" and end not in b.pad_holes)
                or (end[0] == "source" and end[1] not in b.layout.feeds)):
            self.clear()
            return
        contact = b.end_hole(end)
        _, page, col, row = contact
        if (page != b.page or page not in b.panels or at(b, page, col, row) != end
                or (keep_in_view and not self.visible_area(b).collidepoint(b.point(contact)))):
            self.clear()

    def aim(self, b, end, vertical=False):
        h = b.end_hole(end)
        self.aim_pointer = b.pointer
        if not vertical:
            self.column = h[2]
        if self.target != end:
            self.location = ""
            self.target = end
            self.changed = b.app.canvas.animation_time
        self.keep_visible(b)

    def visible_area(self, b):
        """Leave room for the Aim corners near the camera edge."""
        cam = b.camera
        pad = max(12, round(13 * cam.crop.w / cam.frame.w))
        return cam.crop.inflate(-2 * pad, -2 * pad)

    def keep_visible(self, b):
        # Move only at the viewport edge.
        cam = b.camera
        visible = self.visible_area(b)
        x, y = b.point(b.end_hole(self.target))
        if visible.collidepoint(x, y):
            return
        cam.move(x - max(visible.left, min(visible.right, x)),
                 y - max(visible.top, min(visible.bottom, y)), b.area)
        b.move_pointer(b.pointer)

    def toggle(self, b):
        if b.drag or b.armed or b.box_start or b.camera.pan_button or b.app.edits.join_mode or b.app.edits.box_mode:
            return
        if not b.panels:
            b.app.notice = "Choose a powered or blank board before wiring."
            return
        # Crossing the board on the way to a button keeps Aim parked. W over
        # a different contact deliberately retargets it, W again releases it.
        if b.viewport.collidepoint(b.pointer) and b.pointer != self.aim_pointer:
            end = b.hit(b.mouse)
            if end and end != self.target and end[0] != "body":
                if b.page != b.layout.endpoint_page(end):
                    b.page = b.layout.endpoint_page(end)
                    b.select([])
                self.aim(b, end)
                return
        if self.target:
            self.clear()
            return
        if (b.pending and b.layout.endpoint_page(b.pending) == b.page
                and b.hit(b.point(b.end_hole(b.pending))) == b.pending):
            self.aim(b, b.pending)
            return
        targets = stops(b)
        visible = [end for end in targets if b.camera.crop.collidepoint(b.point(b.end_hole(end)))]
        if not visible and (end := b.visible_socket()):
            self.aim(b, end)
            return
        choices = visible or targets
        first = next((end for end in choices if end[0] == "pin"), choices[0])
        self.aim(b, first)

    def tab(self, b, reverse):
        ends = stops(b)
        if reverse:
            ends.reverse()
        here = order(b, self.target)
        for end in ends:
            spot = order(b, end)
            if reverse and spot < here or not reverse and spot > here:
                return end
        return ends[0]

    def change_board(self, b, direction):
        pages = sorted(b.panels)
        index = pages.index(b.page) + direction
        if not 0 <= index < len(pages):
            return
        page = pages[index]
        kind, _, col, row = b.end_hole(self.target)
        b.page_to(page)
        width = b.layout.columns(page)
        slot = width + 2 if kind == "jack" else min(col, width - 1)
        end = at(b, page, slot, row)
        self.aim(b, end or stops(b)[0])

    def key(self, b, event):
        key, mod = event.key, getattr(event, "mod", 0)
        if mod & (pg.KMOD_CTRL | pg.KMOD_ALT | pg.KMOD_GUI) or (mod & pg.KMOD_SHIFT and key != pg.K_TAB):
            return False
        self.validate(b)
        if key == pg.K_w:
            if not getattr(event, "repeat", False):
                self.toggle(b)
            return True
        if not self.target:
            return False
        if key in (pg.K_DELETE, pg.K_BACKSPACE) and not b.selected_wire:
            # Delete should never remove a part selected before the wire cursor opened.
            b.app.notice = "Select a wire by connecting its two ends again. Delete removes the selected wire."
            return True
        if key in ACCEPT and getattr(event, "repeat", False):
            return True
        if key == pg.K_KP_ENTER:
            key = pg.K_RETURN
        if key not in BUTTONS and key not in (pg.K_PAGEUP, pg.K_PAGEDOWN):
            return False
        self.activate(b, key, reverse=bool(mod & pg.KMOD_SHIFT))
        return True

    def activate(self, b, key, *, reverse=False, clicked=False):
        """Use the live socket, including when several inputs precede the next frame."""
        if clicked:
            self.validate(b)
            if not self.target:
                return
        c = b.app.canvas
        if key == pg.K_RETURN and clicked and self.clicked == self.target and c.animation_time - self.key_at < .24:
            # Start becomes Cancel and Finish becomes Start under a double click.
            return
        self.clicked = self.target if clicked and key == pg.K_RETURN else None
        self.pressed, self.key_at = key, c.animation_time
        if key == pg.K_ESCAPE:
            c.press(b.camera.screen(b.point(b.end_hole(self.target))))
            if b.pending or b.selected_wire:
                b.cancel()
            else:
                self.clear()
        elif key == pg.K_RETURN:
            c.press(b.camera.screen(b.point(b.end_hole(self.target))))
            b.choose_pin(self.target)
            if b.selected_wire:
                self.clear()
        elif key == pg.K_TAB:
            self.aim(b, self.tab(b, reverse))
        elif key in ARROWS:
            end = neighbor(b, self.target, key, self.column)
            self.aim(b, end, vertical=key in (pg.K_UP, pg.K_DOWN))
        elif key in (pg.K_PAGEUP, pg.K_PAGEDOWN):
            self.change_board(b, 1 if key == pg.K_PAGEDOWN else -1)
        if clicked and not self.target:
            # The clipboard's Paste button can reappear under Exit or Select.
            b.app.dismiss_press = b.pointer, c.animation_time, b.app.active_dialog()

    def hint(self, b):
        """Keep key instructions beside the notice, clear of the target and its label."""
        boards = "   PgUp/Dn boards" if len(b.panels) > 1 else ""
        return f"Arrows move   Tab pins{boards}   Enter {self.action(b).lower()}   Esc exit"

    def action(self, b):
        if not b.pending:
            return "Start"
        if self.target == b.pending:
            return "Cancel"
        return "Select" if normalized_wire(self.target, b.pending) in b.layout.wires else "Finish"

    def draw_keys(self, b):
        """Keep the controls fixed beside the wiring notice in both editor layouts."""
        c = b.app.canvas
        warning = WARNINGS.get(b.preview_text)
        confirm = warning or self.action(b)
        color = b.preview_color if warning else GOLD
        labels = {pg.K_TAB: "Tab", pg.K_RETURN: confirm + " [Enter]", pg.K_ESCAPE: "Esc"}
        for key, rect in BUTTONS.items():
            submit = key == pg.K_RETURN
            age = c.animation_time - self.key_at if key == self.pressed else -1
            icon = "warning" if submit and warning else ICONS.get(key)
            c.game_button(rect, labels.get(key, ""), partial(self.activate, b, key, clicked=True),
                          color if submit else TILE, INK if submit else WHITE, picture=icon, age=age)
