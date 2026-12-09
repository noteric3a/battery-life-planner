"""Drawing and pointer interaction for the 30-column solderless breadboard."""

from functools import cache, lru_cache
from itertools import pairwise
from math import hypot

import pygame as pg

from artwork import board_art
from board_camera import Camera
from branches import LEDS
from console import GOLD, INK, WHITE, font
from wiring import (
    BOARDS,
    COLUMNS,
    LOWER_MINUS,
    LOWER_PLUS,
    PITCH_ROW,
    ROWS,
    TOP_MINUS,
    TOP_PLUS,
    Nets,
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


@lru_cache(maxsize=16)
def molded_board(index=0):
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
                write(surface, index * COLUMNS + col + 1, point(x, y), 10, PRINT, True)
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
def component_image(art, powered, turns=0, ohms=0):
    if turns:
        image, _ = component_image(art, powered, ohms=ohms)
        left, top, _, _ = outline(art, turns)
        return pg.transform.rotate(image, -90 * turns), (round(-left * STEP), round(-top * STEP))
    if art == "capacitor":
        surface = pg.Surface((36, 28), pg.SRCALPHA)
        for x in (8, 28):
            pg.draw.line(surface, "#899394", (x, 9), (x, 21), 3)
        pg.draw.rect(surface, "#c27f48", (6, 1, 25, 16), border_radius=4)
        write(surface, "104", (9, 2), 10, INK)
        return surface, (8, 21)
    if art == "resistor":
        surface = pg.Surface((76, 28), pg.SRCALPHA)
        pg.draw.line(surface, "#677172", (8, 15), (68, 15), 4)
        pg.draw.rect(surface, "#96b9c6", (18, 6, 40, 16), border_radius=6)
        bands = {220: (2, 2, 0, 0), 330: (3, 3, 0, 0), 1000: (1, 0, 0, 1), 10000: (1, 0, 0, 2)}
        colors = ("#24282d", "#75412d", "#be453a", "#eb963e")
        for x, digit in zip((23, 29, 35, 41, 50), (*bands.get(ohms, ()), 1) if ohms in bands else ()):
            pg.draw.rect(surface, colors[digit], (x, 7, 3, 14))
        return surface, (8, 14)
    if art in BOARDS:
        left, top, right, bottom = outline(art)
        image = pg.transform.rotate(board_art(art, powered), 90)
        size = (round((right - left) * STEP), round((bottom - top) * STEP))
        return pg.transform.smoothscale(image, size), (round(-left * STEP), round(-top * STEP))

    count = len(pins(art))
    surface = pg.Surface(((count - 1) * STEP + 24, 41), pg.SRCALPHA)
    if art in LEDS:
        surface = pg.Surface((36, 24), pg.SRCALPHA)
        pg.draw.lines(surface, "#898e88", False, [(8, 16), (12, 9), (22, 9), (28, 16)], 2)
        lens = {
            ("led", False): "#713d3d",
            ("led", True): "#ed6252",
            ("green_led", False): "#405d4b",
            ("green_led", True): "#6edb7e",
        }[art, bool(powered)]
        pg.draw.circle(surface, "#544d4a", (18, 8), 9)
        pg.draw.circle(surface, lens, (18, 8), 8)
        pg.draw.circle(surface, "#dbd8bc", (15, 5), 2)
        return surface, (8, 16)
    pg.draw.rect(surface, "#135a60", surface.get_rect(), border_radius=5)
    pg.draw.rect(surface, "#68a6a0", surface.get_rect(), 1, border_radius=5)
    if art in {"bme280", "tmp117"}:
        metal = "#c7c1ad" if art == "bme280" else "#455057"
        pg.draw.rect(surface, metal, (55, 4, 19, 12), border_radius=2)
        pg.draw.circle(surface, INK, (60, 8), 2)
    write(surface, {"bme280": "BME280", "tmp117": "TMP117"}.get(art, "LOAD"), (7, 2), 11, WHITE)
    for i, pin in enumerate(pins(art)):
        x = 12 + i * STEP
        write(surface, pin.name, (x, 22), 8, WHITE, True)
        pg.draw.circle(surface, "#dbc489", (x, 33), 5)
    return surface, (12, 33)


def body_rect(art, pos, turns=0):
    image, offset = component_image(art, False, turns)
    x, y = xy(hole(*pos))
    return image.get_rect(topleft=(x - offset[0], y - offset[1]))


def selection_rect(a, b):
    rect = pg.Rect(a, (b[0] - a[0], b[1] - a[1]))
    rect.normalize()
    return rect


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
        self.camera = Camera(SHELL)
        self.pointer = (-100, -100)
        self.selected = self.pending = self.drag = self.armed = self.selected_wire = None
        self.mouse = (-100, -100)
        self.routes = {}
        self.group = set()
        self.box_start = None
        self.click_contact = None
        self.refresh()

    @property
    def board(self):
        return self.app.board

    @property
    def layout(self):
        return self.board.wiring

    @property
    def area(self):
        return pg.Rect(SHELL.x, SHELL.y, SHELL.w + (self.layout.columns(self.page) - COLUMNS) * STEP, SHELL.h)

    def move_pointer(self, point):
        self.pointer = point
        self.mouse = self.camera.world(point)

    def zoom(self, scale, point=None):
        self.camera.magnify(scale, point or SHELL.center, self.area)
        self.move_pointer(self.pointer)

    def extend(self):
        self.app.edits.checkpoint()
        self.layout.extend(self.page)
        self.camera.move(COLUMNS * STEP, 0, self.area)
        self.app.notice = f"Board {self.page + 1} now has {self.layout.columns(self.page)} columns. Its rails continue across the extension."

    def paint_board(self, surface):
        count = self.layout.columns(self.page) // COLUMNS
        step = COLUMNS * STEP
        start = max(0, (self.camera.crop.left - SHELL.right) // step)
        stop = min(count, (self.camera.crop.right - SHELL.left) // step + 1)
        for i in range(start, stop):
            tile = molded_board(i)
            left = 60 if i else 0
            right = 60 + step if i + 1 < count else SHELL.w
            region = pg.Rect(left, 0, right - left, SHELL.h)
            surface.blit(tile, self.camera.local((SHELL.x + i * step + left, SHELL.y)), region)

    def refs(self):
        return self.group or ({self.selected} if self.selected in self.board else set())

    def select(self, refs):
        self.group = set(refs)
        self.selected = next(iter(sorted(self.group)), None)
        self.selected_wire = None

    def rect(self, ref):
        return body_rect(art_of(self.board[ref]), self.layout.positions[ref], self.layout.turns.get(ref, 0))

    def refresh(self):
        self.routes.clear()
        self.nets = Nets(self.board, self.layout, self.app.supplies[0].rail_v)
        self.pad_holes = {
            pin_end(ref, key): h
            for ref, pos in self.layout.positions.items()
            for key, h in locations(art_of(self.board[ref]), pos, self.layout.turns.get(ref, 0)).items()
        }
        self.incomplete = {
            ref: self.nets.issue(self.board, ref)
            for ref in self.board
            if ref not in self.nets.powered and art_of(self.board[ref]) != "capacitor"
        }
        for branch in self.nets.branches:
            voltage = self.nets.drives[branch.source]
            if branch.forward_v >= voltage:
                refs = ", ".join(branch.leds)
                self.incomplete[branch.leds[0]] = (
                    f"{refs} need more than {branch.forward_v:g} V in series. Driver supplies {voltage:g} V."
                )
        self.pin_names = {
            pin_end(ref, p.key): p.name for ref, s in self.board.items() for p in pins(art_of(s))
        }

    def page_to(self, page):
        self.page = page
        self.camera = Camera(SHELL)
        self.routes.clear()
        self.group.clear()
        self.selected = self.selected_wire = None

    def name(self, end):
        if end[0] == "pin":
            return f"{end[1]} · {self.pin_names[end]}"
        if end[0] == "source":
            return f"{self.layout.feeds[end[1]].name} {end[2]}"
        _, _, col, row = end
        names = {TOP_PLUS: "supply +", TOP_MINUS: "ground −", LOWER_PLUS: "lower +", LOWER_MINUS: "lower −"}
        label = names[row] if row in names else ROWS[row]
        return f"{label} {col + 1}"

    def describe(self, ref):
        socket = self.board[ref]
        state = "unpowered"
        if ref in self.nets.powered:
            state = "powered"
        if ref in self.nets.direct_3v3:
            state = "powered via 3V3"
        if art_of(socket) in ("tmp117", "bme280"):
            state += " · I²C open"
        if ref in self.incomplete:
            return self.incomplete[ref]
        if ref in self.nets.signal_ready:
            state = "powered · SDA/SCL wired"
        return f"{ref}  {socket.label}  /  {state}"

    def hit(self, pos):
        """Pins take priority over their part, which covers the holes beneath it."""
        for end, h in self.pad_holes.items():
            if h[1] == self.page and hypot(pos[0] - xy(h)[0], pos[1] - xy(h)[1]) <= 8:
                return end
        for key, feed in self.layout.feeds.items():
            for pole in ("+", "-"):
                end = ("source", key, pole)
                if (
                    feed.page == self.page
                    and hypot(pos[0] - xy(self.end_hole(end))[0], pos[1] - xy(self.end_hole(end))[1]) <= 8
                ):
                    return end
        for ref, spot in self.layout.positions.items():
            if spot[0] == self.page and self.rect(ref).collidepoint(pos):
                return ("body", ref)
        col = round((pos[0] - X0) / STEP)
        if not 0 <= col < self.layout.columns(self.page):
            return None
        for row in range(TOP_PLUS, LOWER_MINUS + 1):
            h = hole(self.page, col, row)
            if (row not in RAIL_Y or rail_hole(col)) and hypot(pos[0] - xy(h)[0], pos[1] - xy(h)[1]) <= 8:
                return h
        return None

    def begin_catalog(self, name):
        self.pending = self.armed = None
        self.drag = (name, None, self.mouse, (0, 0))

    def snapped(self, art, pos, turns=0):
        width, _ = dimensions(art, turns)
        rows = allowed_rows(art, turns)
        origin = body_rect(art, (0, 0, rows[0]), turns).centerx
        left = round((pos[0] - origin) / STEP)
        col = max(0, min(self.layout.columns(self.page) - width, left))
        row = min(rows, key=lambda r: abs(body_rect(art, (self.page, col, r), turns).centery - pos[1]))
        return self.page, col, row

    def drop(self, name, ref, pos, offset):
        art = art_of(self.board[ref]) if ref else self.app.catalog[name].art
        spot = self.snapped(art, (pos[0] - offset[0], pos[1] - offset[1]), self.layout.turns.get(ref, 0))
        if not self.layout.fits(self.board, art, spot, ref):
            self.app.notice = "That space is occupied. Try open holes or use > beside Board for more space."
            return
        self.app.edits.checkpoint()
        if ref is None:
            ref = self.app.place_part(name)
        self.layout.positions[ref] = spot
        self.select([ref])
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
        self.app.edits.checkpoint()
        self.layout.wires.add(wire)
        self.refresh()
        self.app.notice = f"Connected {self.name(start)} to {self.name(end)}."
        if self.nets.shorted:
            self.app.notice = "Power and ground share a net. Right-click a jumper to remove it."

    def remove_wire(self, wire):
        self.app.edits.checkpoint()
        self.layout.wires.discard(wire)
        self.selected_wire = self.pending = None
        self.refresh()
        self.app.notice = "Jumper removed."

    def wire_at(self, pos):
        for wire, path in reversed(list(self.routes.items())):
            if any(near_segment(pos, a, b) for a, b in pairwise(path)):
                return wire
        return None

    def down(self, pos, button):
        self.move_pointer(pos)
        if not SHELL.collidepoint(pos) or not self.area.collidepoint(self.mouse):
            return False
        if button == 2 or (button == 1 and pg.key.get_pressed()[pg.K_SPACE]):
            self.camera.pan_start = pos
            return True
        if button in (4, 5):
            self.zoom(1.25 if button == 4 else 0.8, pos)
            return True
        pos = self.mouse
        wire = self.wire_at(pos)
        end = self.hit(pos)
        if button == 3:
            self.app.edits.context(self.pointer, end, wire)
            return True
        if button != 1:
            return False
        if self.app.edits.join_mode and end and end[0] in ("body", "pin"):
            self.app.edits.finish_join(end[1])
            return True
        if self.app.edits.box_mode or pg.key.get_mods() & pg.KMOD_SHIFT:
            self.box_start, self.click_contact = pos, None
            return True
        if self.armed:
            name, self.armed = self.armed, None
            self.drop(name, None, pos, (0, 0))
            return True
        if end and end[0] in ("pin", "hole", "source"):
            self.box_start, self.click_contact = pos, end
            return True
        if end and end[0] == "body":
            ref = end[1]
            center = self.rect(ref).center
            self.select([ref])
            self.drag = (self.board[ref].label, ref, pos, (pos[0] - center[0], pos[1] - center[1]))
            return True
        self.select([])
        self.box_start, self.click_contact = pos, None
        self.selected_wire = wire
        return True

    def finish_selection(self, pos):
        start, end = self.box_start, self.click_contact
        self.box_start = self.click_contact = None
        self.app.edits.box_mode = False
        if hypot(pos[0] - start[0], pos[1] - start[1]) >= 5:
            area = selection_rect(start, pos)
            self.select(
                ref
                for ref, spot in self.layout.positions.items()
                if spot[0] == self.page and area.colliderect(self.rect(ref))
            )
            self.app.notice = f"{len(self.group)} components selected."
            return
        if end:
            self.choose_pin(end)

    def up(self, point):
        self.move_pointer(point)
        pos = self.mouse
        if self.camera.pan_start:
            self.camera.pan_start = None
            return
        if self.box_start:
            self.finish_selection(pos)
            return
        if not self.drag:
            return
        name, ref, start, offset = self.drag
        self.drag = None
        self.mouse = pos
        if ref is None and hypot(pos[0] - start[0], pos[1] - start[1]) < 4:
            self.armed = name
            self.app.notice = f"Click the board to place {name}. Esc cancels."
            return
        if (
            SHELL.collidepoint(point)
            and self.area.collidepoint(pos)
            and hypot(pos[0] - start[0], pos[1] - start[1]) >= 4
        ):
            self.drop(name, ref, pos, offset)

    def cancel(self):
        self.box_start = self.click_contact = None
        self.pending = self.drag = self.armed = self.selected_wire = None
        self.app.notice = "Drag a part onto the board. Click two contacts to wire them."

    def end_hole(self, end):
        if end[0] == "source":
            feed = self.layout.feeds[end[1]]
            first = LOWER_PLUS if feed.lower else TOP_PLUS
            return ("jack", feed.page, self.layout.columns(feed.page) + 2, first + int(end[2] == "-"))
        return self.pad_holes.get(end, end)

    def wire_color(self, wire):
        endpoints = [self.nets.root(self.nets.endpoint(e)) for e in wire]
        if self.nets.ground in endpoints:
            return BLUE
        if any(n in self.nets.voltages for n in endpoints):
            return RED
        return PURPLE if any(self.pin_names.get(e) == "SCL" for e in wire) else GREEN

    def draw_parts(self, screen):
        for ref, pos in self.layout.positions.items():
            if pos[0] != self.page:
                continue
            art = art_of(self.board[ref])
            image, _ = component_image(
                art,
                self.nets.power_led_on(ref) and ref not in self.incomplete,
                self.layout.turns.get(ref, 0),
                getattr(self.board[ref].profile, "ohms", 0),
            )
            rect = self.rect(ref).move(-self.camera.crop.x, -self.camera.crop.y)
            screen.blit(image, rect)
            if ref in self.refs():
                pg.draw.rect(screen, "#328780", rect.inflate(4, 4), 2, border_radius=3)
            write(screen, ref, (rect.left + 2, rect.top - 14), 10, INK)
        for h in self.pad_holes.values():
            if h[1] != self.page:
                continue
            pg.draw.circle(screen, "#d5b878", self.camera.local(xy(h)), 5)
            pg.draw.circle(screen, "#323e40", self.camera.local(xy(h)), 3)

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
                write(screen, f"→{away[1] + 1}", self.camera.local(points[1]), 10, INK)
            path = route(*points)
            self.routes[wire] = path
            path = [self.camera.local(pt) for pt in path]
            points = [path[0], path[-1]]
            pg.draw.lines(screen, "#6d7069", False, [(x + 1, y + 2) for x, y in path], 5)
            pg.draw.lines(screen, color, False, path, 4)
            for pt in points:
                pg.draw.circle(screen, "#314146", pt, 4)
                pg.draw.circle(screen, color, pt, 2)

        for wire in (self.selected_wire, self.wire_at(self.mouse)):
            if wire in self.routes:
                pg.draw.lines(screen, GOLD, False, [self.camera.local(p) for p in self.routes[wire]], 6)
                for pt in (self.routes[wire][0], self.routes[wire][-1]):
                    pg.draw.circle(screen, "#fff6c7", self.camera.local(pt), 5)

    def draw_sources(self, screen):
        for key, feed in self.layout.feeds.items():
            if feed.page != self.page:
                continue
            for pole, color in (("+", "#df6a58"), ("-", "#496d91")):
                pt = self.camera.local(xy(self.end_hole(("source", key, pole))))
                pg.draw.rect(screen, INK, (pt[0] - 8, pt[1] - 8, 17, 17), border_radius=3)
                pg.draw.circle(screen, color, pt, 5)
                write(screen, pole, pt, 12, WHITE, True)

    def highlight_strip(self, screen, h):
        _, page, col, row = h
        group = [hole(page, col, i) for i in range(row // 5 * 5, row // 5 * 5 + 5)]
        if row in RAIL_Y:
            group = [
                hole(page, i, row)
                for i in range(
                    max(0, (self.camera.crop.left - X0) // STEP),
                    min(self.layout.columns(page), (self.camera.crop.right - X0) // STEP + 1),
                )
                if rail_hole(i)
            ]
        for contact in group:
            hit = self.hit(xy(contact))
            if hit and hit[0] == "body":
                continue
            pg.draw.circle(screen, "#ce9d48", self.camera.local(xy(contact)), 6, 1)

    def draw_pointer(self, screen):
        end = self.hit(self.mouse)
        if self.pending and SHELL.collidepoint(self.pointer) and self.end_hole(self.pending)[1] == self.page:
            start = xy(self.end_hole(self.pending))
            pg.draw.lines(
                screen, "#de982f", False, [self.camera.local(p) for p in route(start, self.mouse)], 3
            )
            pg.draw.circle(screen, GOLD, self.camera.local(start), 8, 2)
        if end and end[0] in ("pin", "hole"):
            h = self.end_hole(end)
            self.highlight_strip(screen, h)
            pt = self.camera.local(xy(h))
            pg.draw.circle(screen, "#d99421", pt, 8, 2)
            label = self.name(end)
            face = font(13)
            rect = pg.Rect(0, 0, face.size(label)[0] + 14, 23)
            rect.midbottom = (pt[0], pt[1] - 10)
            rect.clamp_ip(screen.get_rect())
            pg.draw.rect(screen, INK, rect, border_radius=4)
            write(screen, label, rect.center, 13, WHITE, True)

    def draw(self, canvas):
        view = pg.Surface(self.camera.crop.size)
        view.fill("#101c2b")
        self.paint_board(view)
        self.draw_scene(view)
        canvas.screen.blit(pg.transform.scale(view, SHELL.size), SHELL)
        if self.drag and not SHELL.collidepoint(self.pointer):
            name, ref, _, _ = self.drag
            art = art_of(self.board[ref]) if ref else self.app.catalog[name].art
            profile = self.board[ref].profile if ref else self.app.catalog[name]
            ghost = pg.transform.scale_by(
                component_image(art, False, ohms=getattr(profile, "ohms", 0))[0], 0.45
            )
            ghost.set_alpha(170)
            canvas.screen.blit(ghost, ghost.get_rect(center=self.pointer))

    def draw_scene(self, screen):
        self.draw_parts(screen)
        self.draw_wires(screen)
        self.draw_sources(screen)
        if (
            self.box_start
            and hypot(self.mouse[0] - self.box_start[0], self.mouse[1] - self.box_start[1]) >= 5
        ):
            pg.draw.rect(
                screen,
                "#168887",
                selection_rect(self.camera.local(self.box_start), self.camera.local(self.mouse)),
                2,
            )
            return
        if not self.drag and not self.armed:
            self.draw_pointer(screen)
            return
        name, ref, _, offset = self.drag or (self.armed, None, None, (0, 0))
        art = art_of(self.board[ref]) if ref else self.app.catalog[name].art
        pos = (self.mouse[0] - offset[0], self.mouse[1] - offset[1])
        turns = self.layout.turns.get(ref, 0)
        profile = self.board[ref].profile if ref else self.app.catalog[name]
        image, _ = component_image(art, False, turns, getattr(profile, "ohms", 0))
        ghost = image.copy()
        ghost.set_alpha(150)
        if not SHELL.collidepoint(self.pointer):
            return
        spot = self.snapped(art, pos, turns)
        rect = body_rect(art, spot, turns).move(-self.camera.crop.x, -self.camera.crop.y)
        screen.blit(ghost, rect)
        color = GREEN if self.layout.fits(self.board, art, spot, ref) else RED
        pg.draw.rect(screen, color, rect.inflate(5, 5), 2, border_radius=3)
