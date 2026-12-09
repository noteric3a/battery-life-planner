"""Drawing and pointer interaction for the 30-column solderless breadboard."""

from functools import cache
from math import hypot

import pygame as pg

from artwork import board_art
from console import GOLD, INK, WHITE, font
from wiring import (
    BOARDS,
    COLUMNS,
    LOWER_MINUS,
    LOWER_PLUS,
    Nets,
    PITCH_ROW,
    ROWS,
    TOP_MINUS,
    TOP_PLUS,
    allowed_rows,
    art_of,
    dimensions,
    hole,
    locations,
    normalized_wire,
    outline,
    pin_end,
    pins,
    rail_hole,
)

SHELL = pg.Rect(251, 178, 724, 357)
STEP, X0, Y0 = 20, 321, 253
RAIL_Y = {TOP_PLUS: 201, TOP_MINUS: 220, LOWER_PLUS: 498, LOWER_MINUS: 517}
RED, BLUE, GREEN, PURPLE = "#cb5b50", "#437da3", "#309975", "#8966ac"
PLASTIC, PRINT = "#ede9de", "#545c5e"


def xy(end):
    _, _, col, row = end
    y = RAIL_Y[row] if row in RAIL_Y else Y0 + STEP * PITCH_ROW[row]
    return X0 + STEP * col, y


def write(surface, value, pos, size=12, color=PRINT, center=False):
    image = font(size).render(str(value), True, color)
    rect = image.get_rect(center=pos) if center else image.get_rect(topleft=pos)
    surface.blit(image, rect)


@cache
def molded_board():
    """Render the fixed insulating body and 400 recessed contacts once."""
    surface = pg.Surface(SHELL.size, pg.SRCALPHA)
    body = surface.get_rect()
    pg.draw.rect(surface, "#9c9e96", body, border_radius=13)
    pg.draw.rect(surface, PLASTIC, body.inflate(-3, -5).move(0, -1), border_radius=12)
    pg.draw.rect(surface, "#f9f6ed", body.inflate(-8, -9).move(0, -1), 2, border_radius=10)

    def point(x, y):
        return x - SHELL.x, y - SHELL.y

    def line(color, x1, y1, x2, y2, width=1):
        pg.draw.line(surface, color, point(x1, y1), point(x2, y2), width)

    for y in (232, 487):
        line("#c3bfb3", 258, y, 968, y)
        line("#faf8f0", 258, y + 2, 968, y + 2)
    pg.draw.rect(surface, "#d1cec3", (9, 351 - SHELL.y, 706, 23), border_radius=5)
    line("#b3b0a6", 263, 353, 963, 353, 2)
    line("#fbf8ef", 263, 376, 963, 376, 2)
    for row, y in RAIL_Y.items():
        positive = row in (TOP_PLUS, LOWER_PLUS)
        color = RED if positive else BLUE
        dy = -7 if positive else 7
        line(color, 304, y + dy, 920, y + dy, 2)
        for x in (292, 936):
            write(surface, "+" if positive else "−", point(x, y), 15, color, True)
    for col in range(COLUMNS):
        x = X0 + STEP * col
        if col == 0 or (col + 1) % 5 == 0:
            for y in (241, 484):
                write(surface, col + 1, point(x, y), 10, PRINT, True)
        for row in range(TOP_PLUS, LOWER_MINUS + 1):
            if row in RAIL_Y and not rail_hole(col):
                continue
            _, y = xy(hole(0, col, row))
            sx, sy = point(x, y)
            pg.draw.rect(surface, "#faf9f1", (sx - 5, sy - 5, 11, 11), border_radius=2)
            pg.draw.rect(surface, "#a9a79c", (sx - 5, sy - 5, 10, 10), border_radius=2)
            pg.draw.rect(surface, "#575957", (sx - 3, sy - 3, 7, 7), border_radius=1)
            pg.draw.rect(surface, "#292f30", (sx - 2, sy - 2, 5, 5))
            pg.draw.line(surface, "#82786a", (sx - 1, sy + 1), (sx + 1, sy + 1))
    for row, name in enumerate(ROWS):
        _, y = xy(hole(0, 0, row))
        for x in (294, 934):
            write(surface, name.lower(), point(x, y), 12, PRINT, True)
    return surface


@cache
def component_image(art, powered):
    if art in BOARDS:
        left, top, right, bottom = outline(art)
        image = pg.transform.rotate(board_art(art, powered), 90)
        size = (round((right - left) * STEP), round((bottom - top) * STEP))
        return pg.transform.smoothscale(image, size), (round(-left * STEP), round(-top * STEP))

    count = len(pins(art))
    surface = pg.Surface(((count - 1) * STEP + 24, 41), pg.SRCALPHA)
    if art == "led":
        for x in (12, 32):
            pg.draw.line(surface, "#9e9990", (x, 20), (x, 35), 3)
        pg.draw.rect(surface, "#c7a97a", (8, 23, 9, 10), border_radius=2)
        pg.draw.line(surface, "#685440", (8, 26), (16, 26), 2)
        pg.draw.circle(surface, "#873939", (23, 14), 13)
        pg.draw.circle(surface, "#ec6255" if powered else "#ac4944", (23, 13), 10)
        pg.draw.circle(surface, "#ffd2ad", (20, 9), 3)
        pg.draw.rect(surface, "#8b3938", (9, 21, 28, 4), border_radius=1)
        return surface, (12, 35)
    pg.draw.rect(surface, "#135a60", surface.get_rect(), border_radius=5)
    pg.draw.rect(surface, "#68a6a0", surface.get_rect(), 1, border_radius=5)
    write(surface, {"bme280": "BME280", "tmp117": "TMP117"}.get(art, "LOAD"), (7, 2), 11, WHITE)
    for i, pin in enumerate(pins(art)):
        x = 12 + i * STEP
        write(surface, pin.name, (x, 22), 8, WHITE, True)
        pg.draw.circle(surface, "#dbc489", (x, 33), 5)
    return surface, (12, 33)


def body_rect(art, pos):
    image, offset = component_image(art, False)
    x, y = xy(hole(*pos))
    return image.get_rect(topleft=(x - offset[0], y - offset[1]))


def near_segment(point, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy) / max(1, dx * dx + dy * dy)
    t = min(1, max(0, t))
    return hypot(point[0] - a[0] - t * dx, point[1] - a[1] - t * dy) <= 4


def route(a, b):
    """Bend each insulated lead across the middle of its vertical travel."""
    ax, ay = a
    bx, by = b
    mid = (ay + by) // 2
    if abs(ay - by) < 28:
        mid = min(ay, by) - 16
    bend = min(9, abs(bx - ax) // 3, abs(ay - mid) // 2, abs(by - mid) // 2)
    sx = 1 if bx >= ax else -1
    sa = 1 if mid >= ay else -1
    sb = 1 if by >= mid else -1
    return [a, (ax, mid - sa * bend), (ax + sx * bend, mid), (bx - sx * bend, mid), (bx, mid + sb * bend), b]


class BenchView:
    def __init__(self, app):
        self.app = app
        self.page = 0
        self.selected = self.pending = self.drag = self.armed = self.selected_wire = None
        self.mouse = (-100, -100)
        self.routes = {}
        self.refresh()

    @property
    def board(self):
        return self.app.board

    @property
    def layout(self):
        return self.board.wiring

    def refresh(self):
        self.nets = Nets(self.board, self.layout)
        self.pad_holes = {
            pin_end(ref, key): h
            for ref, pos in self.layout.positions.items()
            for key, h in locations(art_of(self.board[ref]), pos).items()
        }
        self.pin_names = {
            pin_end(ref, p.key): p.name for ref, s in self.board.items() for p in pins(art_of(s))
        }

    def page_to(self, page):
        self.page = page
        self.selected = self.selected_wire = None

    def name(self, end):
        if end[0] == "pin":
            return f"{end[1]} · {self.pin_names[end]}"
        _, page, col, row = end
        names = {TOP_PLUS: "supply +", TOP_MINUS: "ground −", LOWER_PLUS: "lower +", LOWER_MINUS: "lower −"}
        label = names[row] if row in names else ROWS[row]
        return f"{label} {col + 1}"

    def describe(self, ref):
        socket = self.board[ref]
        state = "unpowered"
        if ref in self.nets.powered:
            state = "powered"
        if art_of(socket) in ("tmp117", "bme280"):
            state += " · I²C open"
        if ref in self.nets.signal_ready:
            state = "powered · SDA/SCL wired"
        return f"{ref}  {socket.label}  /  {state}"

    def hit(self, pos):
        """Pins take priority over their part, which covers the holes beneath it."""
        for end, h in self.pad_holes.items():
            if h[1] == self.page and hypot(pos[0] - xy(h)[0], pos[1] - xy(h)[1]) <= 8:
                return end
        for ref, spot in self.layout.positions.items():
            if spot[0] == self.page and body_rect(art_of(self.board[ref]), spot).collidepoint(pos):
                return ("body", ref)
        col = round((pos[0] - X0) / STEP)
        if not 0 <= col < COLUMNS:
            return None
        for row in range(TOP_PLUS, LOWER_MINUS + 1):
            h = hole(self.page, col, row)
            if (row not in RAIL_Y or rail_hole(col)) and hypot(pos[0] - xy(h)[0], pos[1] - xy(h)[1]) <= 8:
                return h
        return None

    def begin_catalog(self, name):
        self.pending = self.armed = None
        self.drag = (name, None, self.mouse, (0, 0))

    def snapped(self, art, pos):
        width, _ = dimensions(art)
        origin = body_rect(art, (0, 0, allowed_rows(art)[0])).centerx
        left = round((pos[0] - origin) / STEP)
        col = max(0, min(COLUMNS - width, left))
        row = min(allowed_rows(art), key=lambda r: abs(body_rect(art, (self.page, col, r)).centery - pos[1]))
        return self.page, col, row

    def drop(self, name, ref, pos, offset):
        art = art_of(self.board[ref]) if ref else self.app.catalog[name].art
        spot = self.snapped(art, (pos[0] - offset[0], pos[1] - offset[1]))
        if not self.layout.fits(self.board, art, spot, ref):
            self.app.notice = "That space is occupied. Try open holes or use > beside Board for more space."
            return
        if ref is None:
            ref = self.app.place_part(name)
        self.layout.positions[ref] = spot
        self.selected = ref
        self.refresh()
        self.app.notice = f"{ref} placed. Click a pin, then its destination to add a jumper."

    def choose_pin(self, end):
        if self.pending is None:
            self.pending = end
            self.selected_wire = None
            self.app.notice = f"From {self.name(end)} — click a pin or hole to finish. Esc cancels."
            return
        start, self.pending = self.pending, None
        if start == end:
            return
        wire = normalized_wire(start, end)
        if wire in self.layout.wires:
            self.selected_wire = wire
            self.app.notice = "This jumper already exists. Delete removes it."
            return
        self.layout.wires.add(wire)
        self.refresh()
        self.app.notice = f"Connected {self.name(start)} to {self.name(end)}."
        if self.nets.shorted:
            self.app.notice = "Power and ground share a net. Right-click a jumper to remove it."

    def remove_wire(self, wire):
        self.layout.wires.discard(wire)
        self.selected_wire = self.pending = None
        self.refresh()
        self.app.notice = "Jumper removed."

    def wire_at(self, pos):
        for wire, path in reversed(list(self.routes.items())):
            if any(near_segment(pos, a, b) for a, b in zip(path, path[1:])):
                return wire
        return None

    def down(self, pos, button):
        self.mouse = pos
        if not SHELL.collidepoint(pos):
            return False
        wire = self.wire_at(pos)
        if button == 3 and wire:
            self.remove_wire(wire)
            return True
        if button != 1:
            self.cancel()
            return True
        if self.armed:
            name, self.armed = self.armed, None
            self.drop(name, None, pos, (0, 0))
            return True
        end = self.hit(pos)
        if end and end[0] in ("pin", "hole"):
            self.choose_pin(end)
            return True
        if end and end[0] == "body":
            ref = end[1]
            center = body_rect(art_of(self.board[ref]), self.layout.positions[ref]).center
            self.selected, self.selected_wire = ref, None
            self.drag = (self.board[ref].label, ref, pos, (pos[0] - center[0], pos[1] - center[1]))
            return True
        self.selected_wire = wire
        return True

    def up(self, pos):
        if not self.drag:
            return
        name, ref, start, offset = self.drag
        self.drag = None
        self.mouse = pos
        if ref is None and hypot(pos[0] - start[0], pos[1] - start[1]) < 4:
            self.armed = name
            self.app.notice = f"Click the board to place {name}. Esc cancels."
            return
        if SHELL.collidepoint(pos) and hypot(pos[0] - start[0], pos[1] - start[1]) >= 4:
            self.drop(name, ref, pos, offset)

    def cancel(self):
        self.pending = self.drag = self.armed = self.selected_wire = None
        self.app.notice = "Drag a part onto the board. Click two contacts to wire them."

    def end_hole(self, end):
        return self.pad_holes.get(end, end)

    def wire_color(self, wire):
        endpoints = [self.nets.root(self.nets.endpoint(e)) for e in wire]
        if self.nets.ground in endpoints:
            return BLUE
        if self.nets.positive in endpoints:
            return RED
        return PURPLE if any(self.pin_names.get(e) == "SCL" for e in wire) else GREEN

    def draw_parts(self, screen):
        for ref, pos in self.layout.positions.items():
            if pos[0] != self.page:
                continue
            art = art_of(self.board[ref])
            image, _ = component_image(art, ref in self.nets.powered)
            rect = body_rect(art, pos)
            screen.blit(image, rect)
            if ref == self.selected:
                pg.draw.rect(screen, "#328780", rect.inflate(4, 4), 2, border_radius=3)
            write(screen, ref, (rect.left + 2, rect.top - 14), 10, INK)
        for end, h in self.pad_holes.items():
            if h[1] != self.page:
                continue
            pg.draw.circle(screen, "#d5b878", xy(h), 5)
            pg.draw.circle(screen, "#323e40", xy(h), 3)

    def draw_wires(self, screen):
        self.routes.clear()
        for wire in sorted(self.layout.wires):
            a, b = (self.end_hole(e) for e in wire)
            if self.page not in (a[1], b[1]):
                continue
            color = self.wire_color(wire)
            points = (xy(a), xy(b))
            if a[1] != b[1]:
                local, away = (a, b) if a[1] == self.page else (b, a)
                points = (xy(local), (xy(local)[0] + 8, xy(local)[1] - 15))
                write(screen, f"→{away[1] + 1}", points[1], 10, INK)
            path = route(*points)
            self.routes[wire] = path
            pg.draw.lines(screen, "#6d7069", False, [(x + 1, y + 2) for x, y in path], 5)
            pg.draw.lines(screen, GOLD if wire == self.selected_wire else color, False, path, 4)
            for pt in points:
                pg.draw.circle(screen, "#314146", pt, 4)
                pg.draw.circle(screen, color, pt, 2)

    def highlight_strip(self, screen, h):
        _, page, col, row = h
        group = [hole(page, col, i) for i in range(row // 5 * 5, row // 5 * 5 + 5)]
        if row in RAIL_Y:
            group = [hole(page, i, row) for i in range(COLUMNS) if rail_hole(i)]
        for contact in group:
            hit = self.hit(xy(contact))
            if hit and hit[0] == "body":
                continue
            pg.draw.circle(screen, "#ce9d48", xy(contact), 6, 1)

    def draw_pointer(self, screen):
        end = self.hit(self.mouse)
        if self.pending and SHELL.collidepoint(self.mouse) and self.end_hole(self.pending)[1] == self.page:
            start = xy(self.end_hole(self.pending))
            pg.draw.lines(screen, "#de982f", False, route(start, self.mouse), 3)
            pg.draw.circle(screen, GOLD, start, 8, 2)
        if end and end[0] in ("pin", "hole"):
            h = self.end_hole(end)
            self.highlight_strip(screen, h)
            pt = xy(h)
            pg.draw.circle(screen, "#d99421", pt, 8, 2)
            label = self.name(end)
            face = font(13)
            rect = pg.Rect(0, 0, face.size(label)[0] + 14, 23)
            rect.midbottom = (pt[0], pt[1] - 10)
            rect.clamp_ip(SHELL)
            pg.draw.rect(screen, INK, rect, border_radius=4)
            write(screen, label, rect.center, 13, WHITE, True)

    def draw(self, canvas):
        screen = canvas.screen
        pg.draw.rect(screen, "#080f19", SHELL.move(0, 4), border_radius=14)
        screen.blit(molded_board(), SHELL)
        self.draw_parts(screen)
        self.draw_wires(screen)
        if not self.drag and not self.armed:
            self.draw_pointer(screen)
            return
        name, ref, _, offset = self.drag or (self.armed, None, None, (0, 0))
        art = art_of(self.board[ref]) if ref else self.app.catalog[name].art
        pos = (self.mouse[0] - offset[0], self.mouse[1] - offset[1])
        image, _ = component_image(art, False)
        ghost = image.copy()
        ghost.set_alpha(150)
        if not SHELL.collidepoint(self.mouse):
            ghost = pg.transform.scale_by(ghost, 0.45)
            screen.blit(ghost, ghost.get_rect(center=self.mouse))
            return
        spot = self.snapped(art, pos)
        rect = body_rect(art, spot)
        screen.blit(ghost, rect)
        color = GREEN if self.layout.fits(self.board, art, spot, ref) else RED
        pg.draw.rect(screen, color, rect.inflate(5, 5), 2, border_radius=3)
