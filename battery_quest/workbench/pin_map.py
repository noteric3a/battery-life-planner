"""An interactive top view with one focus shared by the mouse, keys and board cursor."""

from functools import lru_cache
import textwrap
import webbrowser

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.console import GOLD, INK, LINE, MINT, MUTED, PANEL, TILE, WHITE
from battery_quest.common.contact_motion import draw_contacts
from battery_quest.common.wiring import BOARDS, LOGIC, ROWS, hole, normalized_wire, pin_end, pins
from battery_quest.workbench.artwork import board_art, pin_positions
from battery_quest.workbench.chip_view import CHIP_BACK, draw_chip
from battery_quest.workbench.wire_cursor import at

LOCATE = pg.Rect(830, 696, 169, 40)
CONNECT = pg.Rect(1010, 696, 246, 40)
BACK = pg.Rect(818, 115, 158, 36)
SPARE = pg.Rect(1010, 606, 228, 40)
SOCKETS = tuple(pg.Rect(1016 + i * 44, 355, 40, 82) for i in range(5))
ROLES = {
    "vin": "Power input", "ground": "Ground", "3v3": "3.3 V rail", "reserved": "Special function",
    "gpio": "Digital I/O", "control": "Control pin", "output": "Output", "input": "Input",
}


@lru_cache(maxsize=24)
def keys(art):
    """Keep hit areas fixed while the pointer and button artwork move."""
    if art in LOGIC:
        return {p.key: pg.Rect(58 + 100 * p.column, 505 if p.pitch else 267, 90, 33)
                for p in pins(art)}
    rect = board_art(art).get_rect(midtop=(334, 216))
    return {f"{side}{row}": pg.Rect(x, rect.top + y - 8, 184, 16)
            for side, x in (("left", rect.left - 170), ("right", rect.right - 14))
            for row, y in enumerate(pin_positions(art))}


def adjacent(art, key, code, reverse):
    """Arrow keys follow the diagram. Tab follows the physical pin order."""
    targets = keys(art)
    order = list(targets)
    if code == pg.K_TAB:
        return order[(order.index(key) + (-1 if reverse else 1)) % len(order)]
    if code in (pg.K_HOME, pg.K_END):
        return order[0 if code == pg.K_HOME else -1]
    box = targets[key]
    horizontal = code in (pg.K_LEFT, pg.K_RIGHT)
    line = [k for k, v in targets.items() if (v.centery == box.centery if horizontal else v.centerx == box.centerx)]
    line.sort(key=lambda k: targets[k].left if horizontal else targets[k].top)
    step = -1 if code in (pg.K_LEFT, pg.K_UP) else 1
    return line[max(0, min(len(line) - 1, line.index(key) + step))]


def shared_strip(b, pin):
    """Resolve five physical sockets, even when a part covers an old wire end."""
    _, page, col, row = b.pad_holes[pin]
    first = row // 5 * 5
    contacts = [hole(page, col, first + i) for i in range(5)]
    leads = {h: 0 for h in contacts}
    for wire in b.layout.wires:
        for end in wire:
            h = b.end_hole(end)
            if h in leads:
                leads[h] += 1
    sockets = [(h, at(b, *h[1:]), leads[h]) for h in contacts]
    free = [h for h, end, count in sockets if end == h and not count and h != b.pending]
    return sockets, min(free, key=lambda h: abs(h[3] - row), default=None)


class PinMap:
    def __init__(self):
        self.pointer = (-1, -1)
        self.key = None
        self.opened = -1
        self.strip_pin = None

    def open(self, app, ref):
        app.pin_ref = ref
        self.opened = app.canvas.animation_time
        self.pointer = (-1, -1)
        self.strip_pin = None
        b = app.bench
        self.key = None
        for end in (b.cursor.target, b.pending):
            if end and end[:2] == ("pin", ref):
                self.key = end[2]
                break
        app.canvas.targets.clear()
        app.notice = "Arrows move between pins. Tab cycles through the labels. F finds the pin on the board. Esc returns."

    def event(self, app, event):
        art = app.board[app.pin_ref].profile.art
        targets = keys(art)
        if event.type in (pg.WINDOWLEAVE, pg.WINDOWFOCUSLOST):
            self.pointer = (-1, -1)
        if event.type == pg.MOUSEMOTION:
            self.pointer = event.pos
            for key, rect in targets.items():
                if rect.collidepoint(event.pos):
                    self.key = key
                    break
        if event.type != pg.KEYDOWN:
            return
        code, mod = event.key, getattr(event, "mod", 0)
        if mod & (pg.KMOD_CTRL | pg.KMOD_GUI | pg.KMOD_ALT) or mod & pg.KMOD_SHIFT and code != pg.K_TAB:
            return
        self.pointer = (-1, -1)
        if self.key not in targets:
            self.key = next(iter(targets))
        if code in (pg.K_TAB, pg.K_UP, pg.K_DOWN, pg.K_LEFT, pg.K_RIGHT, pg.K_HOME, pg.K_END):
            self.key = adjacent(art, self.key, code, mod & pg.KMOD_SHIFT)
        elif not getattr(event, "repeat", False):
            if code in (pg.K_ESCAPE, pg.K_p):
                app.canvas.press((CHIP_BACK if art in LOGIC else BACK).center)
                app.back()
            elif code == pg.K_s and art in BOARDS:
                self.find_socket(app)
            elif code in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_f):
                self.return_to_pin(app, self.key, code != pg.K_f)

    def find_socket(self, app, index=None):
        """Locate only. A player can inspect a neighboring hole with a wire in hand."""
        pin = pin_end(app.pin_ref, self.key)
        if pin not in app.bench.pad_holes:
            return
        sockets, spare = shared_strip(app.bench, pin)
        end = spare if index is None else sockets[index][1]
        if end:
            self.focus(app, end, False)
        elif index is None:
            app.canvas.press(SPARE.center)
            app.notice = "No free holes on this strip. F finds the pin itself."

    def return_to_pin(self, app, key, connect=True):
        """Keep both the visible marker and the pending wire on the real rotated contact."""
        end = pin_end(app.pin_ref, key)
        if end not in app.bench.pad_holes:
            app.notice = "Place this part on a board before starting a jumper."
            return
        self.focus(app, end, connect)

    def focus(self, app, end, connect):
        b = app.bench
        app.back()
        page = b.end_hole(end)[1]
        if b.page != page:
            b.page_to(page)
        b.cursor.aim(b, end)
        point = b.camera.screen(b.point(b.end_hole(end)))
        app.canvas.press(point)
        if connect:
            b.choose_pin(end)
            if b.selected_wire:
                b.cursor.clear()
        else:
            app.notice = ""
            b.cursor.location = f"Found {b.name(end)} on Board {page + 1}."

    def draw(self, app):
        c, ref, b = app.canvas, app.pin_ref, app.bench
        art = app.board[ref].profile.art
        boxes = keys(art)
        if self.key not in boxes:
            self.key = next(iter(boxes))
        pin = next(p for p in pins(art) if p.key == self.key)
        end = pin_end(ref, pin.key)
        if art in LOGIC:
            draw_chip(app, boxes, pin)
        else:
            self.controller(app, art, boxes, pin)
        box = boxes[self.key]
        arrival = (c.animation_time - self.opened) / .18
        if not c.reduced_motion and arrival < 1:
            draw_contacts(c.screen, arrival, [(box, GOLD, False)], [])
        x = round(c.menu.slide(c, "pin column", box.left))
        y = round(c.menu.slide(c, "pin row", box.centery))
        for i in range(5):
            c.box((x - 9, y - 5 + i * 2, 8 - abs(2 - i) * 3, 2), GOLD)
        if end not in b.pad_holes:
            return
        _, page, col, row = b.pad_holes[end]
        label = f"{ref}   {pin.name}     /     Board {page + 1}   {ROWS[row]}{col+1}"
        detail, color = b.preview(end)
        if not detail:
            detail = "Choose a pin to start a wire."
        c.text(label, 25, 694, 16, WHITE, True, width=790)
        c.text(detail, 25, 716, 16, color, width=785)
        action = "Start wire"
        if b.pending:
            action = "Finish wire"
            if b.pending == end:
                action = "Cancel wire"
            elif normalized_wire(b.pending, end) in b.layout.wires:
                action = "Select wire"
        c.button(LOCATE, "Find pin [F]", lambda: self.return_to_pin(app, self.key, False), picture="aim")
        c.button(CONNECT, action + " [Enter]", lambda: self.return_to_pin(app, self.key), color, INK, picture="bolt")

    def controller(self, app, art, boxes, pin):
        c, ref, b = app.canvas, app.pin_ref, app.bench
        board = BOARDS[art]
        c.text(board["model"], 24, 128, 18, WHITE, True)
        c.button(BACK, "Sandbox", app.back, picture="back")
        c.box((24, 166, 620, 510), PANEL, LINE)
        c.text("TOP VIEW", 40, 182, 14, MINT, True)
        pic = board_art(art, b.nets.power_led_on(ref))
        rect = pic.get_rect(midtop=(334, 216))
        c.screen.blit(pic, rect)
        for p in pins(art):
            box = boxes[p.key]
            selected = pin.key == p.key
            left = p.key.startswith("left")
            pad = rect.left + 9 if left else rect.right - 10
            cy = box.centery
            start = rect.left - 17 if left else rect.right + 17
            if selected:
                face = pg.Rect(box.left if left else start + 2, box.top, 152, box.h)
                c.box(face, GOLD)
                pg.draw.rect(c.screen, GOLD, (pad - 7, cy - 7, 15, 15), 2)
            pg.draw.line(c.screen, GOLD if selected else LINE, (start, cy),
                         (pad - 6 if left else pad + 6, cy), 2)
            c.text(p.name, box.left + 3 if left else start + 5, cy - 9, 14, INK if selected else WHITE)
            c.targets.append((box, lambda k=p.key: self.return_to_pin(app, k)))
        c.text("Select a label or a copper pad to use that pin.", 47, 633, 16, MUTED)
        c.box((660, 166, 316, 510), PANEL, LINE)
        c.text(board["revision"], 676, 183, 15, WHITE, width=287)
        c.text("Onboard LEDs", 676, 227, 14, MINT, True)
        for i, (name, function, _, _) in enumerate(board["leds"]):
            c.text(name, 677, 257 + i * 24, 13, GOLD)
            c.text(function, 724, 257 + i * 24, 13, WHITE)
        for i, note in enumerate(board["notes"]):
            c.text(note, 677, 371 + i * 21, 13, MUTED, width=285)
        for i, line in enumerate(textwrap.wrap(app.board[ref].profile.basis, 34)):
            c.text(line, 677, 470 + i * 18, 13, WHITE)
        c.button((676, 616, 131, 36), "Edit load", lambda: app.dialogs.edit(app, ref), picture="tools")
        c.button((820, 616, 138, 36), "Official pinout", lambda: webbrowser.open(board["pinout"]))
        self.strip(app, pin)

    def strip(self, app, pin):
        """Show the five holes of this column using the actual mounting position."""
        c, ref, b = app.canvas, app.pin_ref, app.bench
        end = pin_end(ref, pin.key)
        c.box((992, 166, 264, 510), PANEL, LINE)
        c.text("Board socket", 1010, 185, 16, MINT, True)
        c.text(pin.name, 1010, 227, 19, WHITE, width=230)
        c.text(ROLES[pin.role], 1010, 255, 16, MUTED)
        if end not in b.pad_holes:
            return
        _, page, col, row = b.pad_holes[end]
        c.text(f"Board {page+1} / {ROWS[row]}{col+1}", 1010, 306, 16, GOLD, True, width=232)
        sockets, spare = shared_strip(b, end)
        c.box((1010, 349, 228, 96), "#e9e2cd")
        c.box((1032, 373, 181, 6), "#be8c4b")
        detail = "Click a row to find its hole."
        focus = row % 5
        for i, (h, target, leads) in enumerate(sockets):
            area = SOCKETS[i]
            x, y = area.centerx, 376
            name = ROWS[h[3]]
            chosen = target == end
            hot = area.collidepoint(self.pointer)
            if hot:
                if target:
                    focus = i
                    status = b.name(target) if target[0] == "pin" else "Open hole"
                    if leads:
                        status = f"{leads} wire end" + ("s" if leads != 1 else "")
                    elif target == b.pending:
                        status = "Wire started here"
                else:
                    status = "Covered by a part"
                detail = f"{name}{col+1}   {status}"
            c.box((x-8, y-8, 16, 16), "#8e8b7e")
            c.box((x-6, y-6, 12, 12), INK)
            if not target:
                for offset in range(-6, 7, 3):
                    for sign in (-1, 1):
                        c.box((x+offset-2, y+sign*offset-2, 4, 4), "#c4cbd1")
            elif target[0] == "pin":
                c.box((x-3, y-3, 6, 6), GOLD)
            if leads or (target and target == b.pending):
                c.box((x-3, y-19, 6, 15), INK)
                c.box((x-1, y-19, 3, 14), "#ff884f" if leads else MINT)
            cap = pg.Rect(area.x, 401, area.w, 33)
            board_buttons.draw(c, cap, name, GOLD if chosen else TILE, INK if chosen else WHITE,
                               hot=hot and bool(target), muted=not target)
            if target:
                c.targets.append((area, lambda n=i: self.find_socket(app, n)))
        x = round(c.menu.slide(c, "strip focus", SOCKETS[focus].centerx))
        pg.draw.rect(c.screen, "#087466", (x-12, 364, 24, 24), 3)
        if self.strip_pin != end:
            self.strip_pin = end
            self.strip_changed = c.animation_time
        phase = (c.animation_time - self.strip_changed) / .22
        if not c.reduced_motion and phase < 1:
            draw_contacts(c.screen, phase, [], [((1036, 376), (1212, 376))])
        c.text(detail, 1010, 459, 15, MINT, width=230)
        c.text("All five share one strip.", 1010, 495, 15, WHITE)
        c.text("× marks a covered hole.", 1010, 518, 15, MUTED)
        count = sum(n for _, _, n in sockets)
        c.text(f"Wire ends on strip   {count}", 1010, 559, 15, WHITE)
        if spare:
            label = f"Find spare {ROWS[spare[3]]}{col+1} [S]"
            c.button(SPARE, label, lambda: self.find_socket(app), picture="aim")
        else:
            c.text("No free holes here.", 1010, 615, 16, GOLD)
