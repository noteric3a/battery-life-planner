"""Drawing and pointer interaction for the 30-column solderless breadboard."""

from decimal import Decimal
from functools import cache, lru_cache
from itertools import pairwise
from math import ceil, hypot, sqrt

import pygame as pg

from battery_quest.common.board_camera import Camera
from battery_quest.common.branches import LED_COLORS, LEDS
from battery_quest.common.console import GOLD, INK, MINT, WHITE, font
from battery_quest.common.led_flame import draw_led_flame
from battery_quest.common.wiring import (
    BOARDS,
    COLUMNS,
    IC_ART,
    LOGIC,
    LOWER_MINUS,
    LOWER_PLUS,
    MODULES,
    PITCH_ROW,
    ROWS,
    TOP_MINUS,
    TOP_PLUS,
    WIRE_COLORS,
    Feed,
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
    strip,
)
from battery_quest.workbench import board_picker
from battery_quest.workbench.artwork import board_art
from battery_quest.workbench.bench_motion import BenchMotion, crosshair, ghost_lead
from battery_quest.workbench.chip_view import live_package
from battery_quest.workbench.header_leads import header_route
from battery_quest.workbench.placement import Placement, reveal
from battery_quest.workbench.wire_cursor import SHORT_RISK, SUPPLY_RISK, WireCursor

SHELL = pg.Rect(251, 178, 724, 357)
STEP, X0, Y0 = 20, 321, 253
RAIL_Y = {TOP_PLUS: 201, TOP_MINUS: 220, LOWER_PLUS: 498, LOWER_MINUS: 517}
RED, BLUE, GREEN, PURPLE = "#cb5b50", "#437da3", "#309975", "#8966ac"
PLASTIC, PRINT = "#ede9de", "#545c5e"
WARNING = "#ff9387"


def xy(end):
    """Convert a contact's column and row to its position on one board."""
    _, _, col, row = end
    y = RAIL_Y[row] if row in RAIL_Y else Y0 + STEP * PITCH_ROW[row]
    return X0 + STEP * col, y


def write(surface, value, pos, size=12, color=PRINT, center=False):
    """Draw a board label from its upper left corner or center."""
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
        """Translate shell coordinates to the cached board surface."""
        return x - SHELL.x, y - SHELL.y

    def line(color, x1, y1, x2, y2, width=1):
        """Draw a segment using the same shell origin as the holes."""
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


BAND_NAMES = ("black", "brown", "red", "orange", "yellow", "green", "blue", "violet", "gray", "white")
BAND_COLORS = dict(
    zip(
        BAND_NAMES,
        (
            "#1e2026",
            "#844921",
            "#d32f37",
            "#ff9028",
            "#f3d140",
            "#34874f",
            "#235eb0",
            "#8b4ab2",
            "#86878a",
            "#fff7eb",
        ),
    )
)
BAND_COLORS.update(gold="#d2a43f", silver="#ccd1d4")


def resistor_bands(ohms):
    """Three significant digits, a multiplier, and the MRS25's 1% tolerance."""
    value = Decimal(str(ohms))
    if not value.is_finite() or value <= 0:
        return ()
    exponent = value.adjusted() - 2
    if not -2 <= exponent <= 9:
        return ()
    digits = value.scaleb(-exponent)
    if digits != int(digits):
        return ()
    multiplier = {-2: "silver", -1: "gold"}.get(exponent, BAND_NAMES[exponent])
    return tuple(BAND_NAMES[int(d)] for d in str(int(digits))) + (multiplier, "brown")


def module_face(surface, art, powered):
    """Draw a small carrier with room below the artwork for every header label."""
    module = MODULES.get(art, {})
    style = module.get("style", "chip")
    label = module.get("label", "LOAD")
    colors = {
        "Sensors": "#135a60",
        "Outputs": "#375790",
        "Modules": "#604581",
        "Displays": "#234565",
        "LEDs": "#333941",
    }
    pg.draw.rect(surface, colors[module.get("category", "Sensors")], surface.get_rect(), border_radius=5)
    pg.draw.rect(surface, "#82aaa4", surface.get_rect(), 1, border_radius=5)
    if not module:
        # A tiny waveform display fits on the two-pin carrier without obscuring V+ or GND.
        surface.fill("#092334", (4, 3, 36, 16))
        for x in range(7, 39, 5):
            surface.fill("#234759", (x, 5, 1, 12))
        for y in (7, 11, 15):
            surface.fill("#234759", (6, y, 31, 1))
        if powered:
            pg.draw.lines(surface, MINT, False, ((6, 13), (13, 13), (13, 7), (21, 7),
                                                (21, 13), (29, 13), (29, 7), (36, 7)), 2)
        else:
            surface.fill("#74a1a1", (7, 12, 29, 2))
        surface.fill(GOLD if powered else "#87505a", (35, 16, 3, 2))
        return
    x = surface.get_width() - 13
    write(surface, label, (4, 3), 9 if x < 60 else 10, WHITE)
    dark, metal = "#18232e", "#c3cdcc"
    light = "#ff604e" if powered else "#844345"
    if style in {"matrix", "digits", "oled"}:
        pg.draw.rect(surface, dark, (x - 22, 2, 33, 15), border_radius=2)
        if style == "matrix":
            for dx in range(-19, 11, 4):
                for y in (5, 9, 13):
                    pg.draw.rect(surface, light, (x + dx, y, 2, 2))
        if style == "digits":
            write(surface, "12:34", (x - 6, 9), 10, light, True)
        if style == "oled" and powered:
            for y, width in ((5, 24), (9, 14), (13, 20)):
                pg.draw.line(surface, "#71efff", (x - 18, y), (x - 18 + width, y))
        return
    if style in {"optic", "clock", "motor", "buzzer", "fan", "rgb"}:
        pg.draw.circle(surface, dark, (x, 10), 8)
        pg.draw.circle(surface, metal, (x, 10), 6)
        pg.draw.circle(surface, dark, (x, 10), 3)
        if style == "fan":
            for dx, dy in ((0, 4), (0, -4), (4, 0), (-4, 0)):
                pg.draw.circle(surface, dark, (x + dx, 10 + dy), 2)
        if style == "rgb":
            for dx, color in zip((-4, 0, 4), ("#ff655d", "#6bffb8", "#5095ff")):
                pg.draw.circle(surface, color, (x + dx, 10), 2)
        if style == "clock":
            pg.draw.lines(surface, dark, False, [(x, 5), (x, 10), (x + 4, 11)], 2)
        return
    if style == "servo":
        pg.draw.circle(surface, dark, (x, 10), 8)
        pg.draw.line(surface, WHITE, (x - 9, 13), (x + 9, 6), 4)
        pg.draw.circle(surface, metal, (x, 10), 3)
        return
    if style == "radio":
        pg.draw.lines(
            surface,
            GOLD,
            False,
            [(x - 35 + i * 4, y) for i in range(10) for y in ((5, 14) if i % 2 else (14, 5))],
            2,
        )
        x -= 53
    shell = {
        "gps": "#e5b168",
        "relay": "#4a92e2",
        "soil": GOLD,
        "sd": metal,
        "imu": dark,
        "radio": metal,
    }.get(style, "#bcbbaa")
    pg.draw.rect(surface, dark, (x - 10, 3, 20, 14), border_radius=2)
    pg.draw.rect(surface, shell, (x - 8, 4, 16, 12), border_radius=2)
    pg.draw.circle(surface, dark, (x - 3, 8), 2)
    if style == "imu":
        pg.draw.lines(surface, WHITE, False, [(x - 4, 6), (x - 4, 13), (x + 5, 13)])
    if style == "sd":
        pg.draw.rect(surface, dark, (x - 6, 9, 12, 7))


def profile_image(profile, powered, turns=0, *, art_hint=""):
    """Pass component values through to the matching sprite renderer."""
    if profile is None:
        return component_image(art_hint, powered, turns)
    return component_image(profile.art or art_hint, powered, turns, profile.ohms, profile.capacitance_nf)


def dip_image(art, powered):
    """DIP-14 seen from above, notch on the left and pin 1 at lower left."""
    surface = pg.Surface((140, 78), pg.SRCALPHA)
    pg.draw.rect(surface, "#202630", (0, 13, 140, 52), border_radius=5)
    pg.draw.rect(surface, "#373c42", (2, 15, 136, 48), 2, border_radius=4)
    pg.draw.circle(surface, "#11141a", (0, 39), 8)
    pg.draw.circle(surface, GOLD, (10, 43), 2)
    for pin in pins(art):
        x, y = 10 + pin.column * STEP, 9 + pin.pitch * STEP
        direction = 1 if pin.pitch == 0 else -1
        pg.draw.rect(surface, "#b7bfc4", (x - 4, min(y, y + direction * 9), 9, 10))
        color = {"vin": "#ff9782", "ground": "#92c9ff", "output": GOLD}.get(pin.role, WHITE)
        label = "NC" if pin.role == "reserved" else pin.key
        write(surface, label, (x, y + direction * 16), 8, color, True)
    text = f"{art.upper()}  {LOGIC[art]['gate']}"
    write(surface, text, (71, 39), 11, "#75e3bd" if powered else "#bcc2c6", True)
    return surface, (10, 9)


def imported_chip(art, powered):
    """Draw a package below its virtual power contacts, clear of its supply leads."""
    surface = pg.Surface((44, 41), pg.SRCALPHA)
    package = surface.subsurface((0, 18, 44, 23))
    metal = "#aab8c2"
    body = (4, 8, 36, 13)
    if art == "ic_grid":
        body = (12, 2, 20, 20)
        pg.draw.rect(package, metal, (11, 3, 22, 20), border_radius=3)
    else:
        step = 7 if art in ("ic", "ic_dip") else 5
        for x in range(7, 38, step):
            pg.draw.rect(package, metal, (x, 4, step - 3, 19))
    pg.draw.rect(package, "#242c35", body, border_radius=3)
    if art == "ic_dip":
        pg.draw.circle(package, "#101923", (4, 14), 4)
    pg.draw.circle(package, GOLD, (body[0] + 4, body[1] + 3), 1)
    write(package, "IC", (24, 14), 10, MINT if powered else WHITE, True)
    for x, pin in zip((12, 32), pins(art), strict=True):
        pg.draw.circle(surface, "#dbc489", (x, 8), 5)
        write(surface, pin.name, (x, 17), 8, INK, True)
    return surface, (12, 8)


@cache
def component_image(art, powered, turns=0, ohms=0, capacitance_nf=100):
    """Return the oriented sprite and its placement anchor offset."""
    if turns:
        image, _ = component_image(art, powered, ohms=ohms, capacitance_nf=capacitance_nf)
        left, top, _, _ = outline(art, turns)
        return pg.transform.rotate(image, -90 * turns), (round(-left * STEP), round(-top * STEP))
    if art in LOGIC:
        return dip_image(art, powered)
    if art in IC_ART:
        return imported_chip(art, powered)
    if art == "capacitor":
        surface = pg.Surface((36, 28), pg.SRCALPHA)
        for x in (8, 28):
            pg.draw.line(surface, "#899394", (x, 9), (x, 21), 3)
        pg.draw.rect(surface, "#c27f48", (6, 1, 25, 16), border_radius=4)
        pf = str(int(capacitance_nf * 1000))
        write(surface, pf[:2] + str(len(pf) - 2), (9, 2), 10, INK)
        return surface, (8, 21)
    if art == "resistor":
        surface = pg.Surface((76, 28), pg.SRCALPHA)
        pg.draw.line(surface, "#677172", (8, 15), (68, 15), 4)
        pg.draw.rect(surface, "#648998", (13, 5, 51, 19), border_radius=7)
        pg.draw.rect(surface, "#a1c7cf", (14, 6, 49, 16), border_radius=6)
        for x, name in zip((18, 26, 34, 42, 55), resistor_bands(ohms)):
            pg.draw.rect(surface, BAND_COLORS[name], (x, 6, 5, 16), border_radius=1)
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
        lens = LED_COLORS[art][bool(powered)]
        pg.draw.circle(surface, "#544d4a", (18, 8), 9)
        pg.draw.circle(surface, lens, (18, 8), 8)
        pg.draw.circle(surface, "#dbd8bc", (15, 5), 2)
        return surface, (8, 16)
    module_face(surface, art, powered)
    for i, pin in enumerate(pins(art)):
        x = 12 + i * STEP
        write(surface, pin.name, (x, 22), 8, WHITE, True)
        pg.draw.circle(surface, "#dbc489", (x, 33), 5)
    return surface, (12, 33)


def body_rect(art, pos, turns=0):
    """Align the rotated body with its anchor on a single board."""
    image, offset = component_image(art, False, turns)
    x, y = xy(hole(*pos))
    return image.get_rect(topleft=(x - offset[0], y - offset[1]))


def selection_rect(a, b):
    """Normalize a drag in any direction into a selection rectangle."""
    rect = pg.Rect(a, (b[0] - a[0], b[1] - a[1]))
    rect.normalize()
    return rect


def near_segment(point, a, b):
    """Test the pointer against a four-pixel margin around a wire segment."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy) / max(1, dx * dx + dy * dy)
    t = min(1, max(0, t))
    return hypot(point[0] - a[0] - t * dx, point[1] - a[1] - t * dy) <= 4


def route(a, b, mid=None):
    """Bend each insulated lead across the middle of its vertical travel."""
    ax, ay = a
    bx, by = b
    if ax == bx:
        return [a, b]
    if mid is None:
        mid = (ay + by) // 2
        if abs(ay - by) < 28:
            mid = min(ay, by) - 16
    bend = min(9, abs(bx - ax) // 3, abs(ay - mid) // 2, abs(by - mid) // 2)
    sx = 1 if bx >= ax else -1
    sa = 1 if mid >= ay else -1
    sb = 1 if by >= mid else -1
    return [
        a,
        (ax, mid - sa * bend),
        (ax + sx * bend, mid),
        (bx - sx * bend, mid),
        (bx, mid + sb * bend),
        b,
    ]


class BenchView:
    """Render the workbench board and map pointer positions back to contacts."""

    def __init__(self, app, *, draft=None):
        """Initialize the camera, selection and gestures for the loaded project."""
        self.app = app
        self.draft = draft
        self.change_preview = None
        self.ink = "Auto"
        self.page = 0
        self.camera = Camera(SHELL)
        self.motion = BenchMotion()
        self.cursor = WireCursor()
        self.placement = Placement()
        self.pointer = (-100, -100)
        self.selected = self.pending = self.drag = self.armed = self.selected_wire = None
        self.hover_end = None
        self.mouse = (-100, -100)
        self.routes = {}
        self.group = set()
        self.box_start = None
        self.click_contact = None
        self.refresh()
        self.fit_all()

    @property
    def board(self):
        """Follow the application's current project as designs are replaced."""
        return self.draft if self.draft is not None else self.app.board

    @property
    def layout(self):
        """Get physical positions and wiring from the active project."""
        return self.board.wiring

    @property
    def viewport(self):
        """The library and toolbars own their pixels throughout the dock animation."""
        if not self.change_preview and self.app.planner and self.app.planner.panels and not self.app.lesson:
            return self.camera.frame.clip(SHELL)
        return self.camera.frame

    @property
    def area(self):
        """Bound every breadboard in the camera's world coordinates."""
        return SHELL.unionall(list(self.panels.values())) if self.panels else SHELL

    def arrange(self):
        """Lay out pages in a grid with space for the widest board."""
        pages = self.layout.page_ids()
        self.panels = {}
        columns = max(1, ceil(sqrt(len(pages))))
        widths = [SHELL.w + (self.layout.columns(p) - COLUMNS) * STEP for p in pages]
        stride = max(widths, default=SHELL.w) + 32
        for i, (page, width) in enumerate(zip(pages, widths)):
            self.panels[page] = pg.Rect(
                SHELL.x + i % columns * stride, SHELL.y + i // columns * (SHELL.h + 32), width, SHELL.h
            )
        if self.page not in self.panels:
            self.page = next(iter(self.panels), 0)

    def offset(self, page):
        """Find the translation from the first board origin to this page."""
        panel = self.panels[page]
        return panel.x - SHELL.x, panel.y - SHELL.y

    def point(self, contact):
        """Locate a contact in the shared scene across all board pages."""
        x, y = xy(contact)
        dx, dy = self.offset(contact[1])
        return x + dx, y + dy

    def board_at(self, pos):
        """Find the page under a world point, allowing gaps between boards."""
        return next((p for p, rect in self.panels.items() if rect.collidepoint(pos)), None)

    def visible_socket(self):
        """Find an exposed hole near the center of a zoomed patch with no labeled stops."""
        visible = self.camera.crop.clip(self.panels[self.page])
        if not visible:
            return None
        left = self.point(hole(self.page, 0, 0))[0]
        first = max(0, ceil((visible.left - left) / STEP))
        last = min(self.layout.columns(self.page), ceil((visible.right - left) / STEP))
        center = pg.Vector2(visible.center)
        points = (self.point(hole(self.page, x, y)) for x in range(first, last)
                  for y in range(TOP_PLUS, LOWER_MINUS + 1))
        for point in sorted(filter(visible.collidepoint, points), key=center.distance_squared_to):
            if (end := self.hit(point)) and end[0] != "body":
                return end
        return None

    def fit_all(self):
        """Frame every board and refresh the pointer's world position."""
        self.camera.fit(self.area, self.area.center)
        self.move_pointer(self.pointer)

    def move_pointer(self, point):
        """Track the mouse in both screen and world coordinates."""
        self.pointer = point
        self.mouse = self.camera.world(point)

    def zoom(self, scale, point=None):
        """Scale around the pointer or the center of the workbench."""
        if self.cursor.target:
            point = self.camera.screen(self.point(self.end_hole(self.cursor.target)))
        self.camera.magnify(scale, point or self.camera.frame.center, self.area)
        self.move_pointer(self.pointer)

    def starter_board(self):
        """Offer the standard pair of power jumpers only on an empty workbench."""
        if not self.panels:
            self.add_board(powered=True)

    def add_board(self, *, powered=False):
        """Create one page and fit it alongside the existing boards."""
        self.app.edits.checkpoint(track_view=True)
        page = self.layout.add_board()
        if powered:
            self.layout.set_feed("S1", Feed(page=page))
        self.refresh()
        self.page_to(page)
        self.fit_all()
        self.app.canvas.targets.clear()
        if not self.armed:
            self.app.notice = ("Top rails connected. Choose a part with F2 or press W to wire." if powered else
                               f"Added Board {page + 1}. Connect its rails to an output or jumper them to a powered board.")

    def request_remove_board(self):
        """Ask before deleting a board that has parts, jumpers or supplies."""
        page = self.page
        if page not in self.panels:
            return
        refs, wires, feeds = self.layout.board_contents(page)
        if not (refs or wires or feeds):
            self.remove_board(page)
            return
        counts = [f"{len(items)} {label}{'s' if len(items) != 1 else ''}"
                  for items, label in ((refs, "part"), (wires, "jumper"), (feeds, "power output")) if items]
        message = "This removes " + ", ".join(counts) + ". "
        if len(self.panels) == 1:
            message += "This is your last board. You can start again with a powered or blank board. "
        message += "Undo restores the entire board."
        self.app.dialogs.confirm(
            f"Remove Board {page + 1}?", message, lambda: self.remove_board(page), "Remove board", protect_board=True
        )

    def remove_board(self, page):
        """Record an undo point, remove the page and refit the remaining boards."""
        previous_board = self.viewport.copy()
        self.app.edits.checkpoint(track_view=True)
        self.layout.remove_board(page, self.board)
        self.cancel()
        self.select([])
        self.refresh()
        self.fit_all()
        self.app.board_input_covers += (previous_board,)
        self.app.canvas.targets.clear()
        self.app.notice = f"Removed Board {page + 1}. Undo restores the board and its wiring."

    def paint_board(self, surface):
        """Blit only visible sections of each molded breadboard."""
        for page, panel in self.panels.items():
            if not self.camera.crop.colliderect(panel):
                continue
            count = self.layout.columns(page) // COLUMNS
            step = COLUMNS * STEP
            start = max(0, (self.camera.crop.left - panel.x - SHELL.w) // step)
            stop = min(count, (self.camera.crop.right - panel.x) // step + 1)
            for i in range(start, stop):
                left = 60 if i else 0
                right = 60 + step if i + 1 < count else SHELL.w
                region = pg.Rect(left, 0, right - left, SHELL.h)
                surface.blit(
                    molded_board(i), self.camera.local((panel.x + i * step + left, panel.y)), region
                )

    def refs(self):
        """Resolve the current group or single selection to component IDs."""
        return self.group or ({self.selected} if self.selected in self.board else set())

    def select(self, refs):
        """Set the selected components and clear any wire selection."""
        self.group = set(refs)
        self.selected = next(iter(sorted(self.group)), None)
        self.selected_wire = None

    def selection_bounds(self):
        """Bound a selection including outer pins and wire bends."""
        refs = self.refs()
        bodies = [self.rect(r) for r in refs]
        area = bodies[0].unionall(bodies[1:])
        for pin, pad in self.pad_holes.items():
            if pin[1] in refs:
                area.union_ip(pg.Rect(self.point(pad), (1, 1)).inflate(16, 16))
        for wire in self.layout.wires:
            if all(end[0] == "pin" and end[1] in refs for end in wire):
                for point in self.wire_path(wire):
                    area.union_ip(pg.Rect(point, (1, 1)).inflate(8, 8))
        return area

    def reveal_selection(self):
        self.reveal_area(self.selection_bounds())

    def reveal_area(self, area):
        """Widen the view only as far as needed to show the whole area."""
        cam = self.camera
        scale = min(cam.crop.w / (area.w + 36), cam.crop.h / (area.h + 36))
        if scale < 1:
            cam.magnify(scale, cam.frame.center, self.area)
        reveal(self, area.inflate(8, 8))
        # A stationary pointer over the old view should not cover a new part.
        self.move_pointer((-100, -100))

    def rect(self, ref):
        """Get a component's body bounds in the shared board scene."""
        pos = self.layout.positions[ref]
        return self.part_rect(art_of(self.board[ref]), pos, self.layout.turns.get(ref, 0))

    def part_rect(self, art, pos, turns):
        return body_rect(art, pos, turns).move(self.offset(pos[0]))

    def refresh(self):
        """Rebuild nets, contact labels and power diagnostics after an edit."""
        self.arrange()
        self.routes.clear()
        self.nets = Nets(self.board, self.layout, self.app.supply.rail_v)
        self.pad_holes = {
            pin_end(ref, key): h
            for ref, pos in self.layout.positions.items()
            for key, h in locations(art_of(self.board[ref]), pos, self.layout.turns.get(ref, 0)).items()
        }
        self.incomplete = {
            ref: self.nets.issue(self.board, ref)
            for ref in self.board
            if (ref not in self.nets.powered or ref in self.nets.input_errors)
            and art_of(self.board[ref]) != "capacitor"
        }
        self.idle_loads = set()
        for branch in self.nets.branches:
            if branch.off:
                continue
            voltage = self.nets.drives[branch.source]
            if branch.forward_v >= voltage:
                self.incomplete.update(dict.fromkeys(branch.members, branch.voltage_issue(voltage)))
            elif not (self.nets.shorted or self.nets.parallel_sources) and branch.active_duty(self.board) == 0:
                self.idle_loads.update(branch.members)
        self.pin_names = {
            pin_end(ref, p.key): p.name for ref, s in self.board.items() for p in pins(art_of(s))
        }
        for ref, socket in self.board.items():
            if art_of(socket) not in LOGIC:
                continue
            for pin in pins(art_of(socket)):
                if pin.role in ("input", "output"):
                    state = self.nets.logic_state(ref, pin.key)
                    self.pin_names[pin_end(ref, pin.key)] += f" · {state}"
        self.cursor.validate(self)

    def page_to(self, page):
        """Center the view on a board and clear the previous selection."""
        self.arrange()
        if page not in self.panels:
            return
        self.cursor.clear()
        self.page = page
        self.camera.crop.center = self.panels[page].center
        self.camera.crop.clamp_ip(self.area)
        self.move_pointer(self.pointer)
        self.routes.clear()
        if self.armed:
            self.placement.spot = self.placement.initial(self)
            self.placement.show(self)
            return
        self.group.clear()
        self.selected = self.selected_wire = None

    def name(self, end, *, on_board=False):
        """Format a pin or breadboard contact for the hover label."""
        prefix = ""
        if on_board and len(self.panels) > 1:
            prefix = f"B{self.layout.endpoint_page(end) + 1} / "
        if end[0] == "pin":
            return f"{prefix}{end[1]} · {self.pin_names[end]}"
        if end[0] == "source":
            return f"{prefix}{self.layout.feeds[end[1]].name} {end[2]}"
        _, _, col, row = end
        names = {TOP_PLUS: "supply +", TOP_MINUS: "ground −", LOWER_PLUS: "lower +", LOWER_MINUS: "lower −"}
        label = names[row] if row in names else ROWS[row]
        return f"{prefix}{label} {col + 1}"

    def power_summary(self, local):
        """Keep a connected idle branch separate from a wiring fault."""
        connected = local & (self.nets.powered - self.incomplete.keys())
        counts = f"{len(connected)}/{len(local)}"
        idle = len(connected & self.idle_loads)
        return f"{counts} connected · {idle} idle" if idle else f"{counts} powered"

    def lit(self, ref):
        return self.nets.power_led_on(ref) and ref not in self.incomplete and ref not in self.idle_loads

    def describe(self, ref):
        """Summarize the selected part and its electrical status."""
        socket = self.board[ref]
        state = "unpowered"
        if ref in self.nets.powered:
            state = "powered"
        if ref in self.nets.direct_3v3:
            state = "powered via 3V3"
        if self.nets.nets(ref, "sda"):
            state += " · I²C open"
        if ref in self.incomplete:
            return self.incomplete[ref]
        if ref in self.idle_loads:
            state = "connected · idle (0% active)"
        elif ref in self.nets.off:
            state = "connected · logic off"
        if art_of(socket) in LOGIC:
            outputs = [p.key for p in pins(art_of(socket)) if p.role == "output"]
            state = "  ".join(f"{key} {self.nets.logic_state(ref, key)}" for key in sorted(outputs))
        if ref in self.nets.signal_ready:
            state = "powered · SDA/SCL wired"
        return f"{ref}  {socket.label}  /  {state}"

    def hit(self, pos):
        """Pins take priority over their part, which covers the holes beneath it."""
        page = self.board_at(pos)
        if page is None:
            return None
        for end, h in self.pad_holes.items():
            if h[1] == page and hypot(pos[0] - self.point(h)[0], pos[1] - self.point(h)[1]) <= 8:
                return end
        for key, feed in self.layout.feeds.items():
            for pole in ("+", "-"):
                end = ("source", key, pole)
                if (
                    feed.page == page
                    and hypot(
                        pos[0] - self.point(self.end_hole(end))[0],
                        pos[1] - self.point(self.end_hole(end))[1],
                    )
                    <= 8
                ):
                    return end
        for ref, spot in self.layout.positions.items():
            if spot[0] == page and self.rect(ref).collidepoint(pos):
                return ("body", ref)
        col = round((pos[0] - self.offset(page)[0] - X0) / STEP)
        if not 0 <= col < self.layout.columns(page):
            return None
        for row in range(TOP_PLUS, LOWER_MINUS + 1):
            h = hole(page, col, row)
            if (row not in RAIL_Y or rail_hole(col)) and hypot(
                pos[0] - self.point(h)[0], pos[1] - self.point(h)[1]
            ) <= 8:
                return h
        return None

    def begin_catalog(self, name):
        """Start dragging a library part and cancel pending wiring."""
        if self.app.planner and self.app.planner.panels and self.camera.frame != SHELL:
            # Let an early pick reach the whole board. Measure the gesture in a
            # single frame of reference even if the library was still opening.
            self.app.planner.changed = -1
            self.app.planner.prepare(self.app)
        self.cursor.clear()
        self.placement.reset()
        self.pending = self.armed = None
        self.drag = (name, None, self.mouse, (0, 0))

    def snapped(self, art, pos, turns=0, page=None):
        """Choose a legal anchor row and column near the drop position."""
        page = self.board_at(pos) if page is None else page
        if page is None:
            return None
        dx, dy = self.offset(page)
        pos = pos[0] - dx, pos[1] - dy
        width, _ = dimensions(art, turns)
        rows = allowed_rows(art, turns)
        origin = body_rect(art, (0, 0, rows[0]), turns).centerx
        left = round((pos[0] - origin) / STEP)
        col = max(0, min(self.layout.columns(page) - width, left))
        row = min(rows, key=lambda r: abs(body_rect(art, (page, col, r), turns).centery - pos[1]))
        return page, col, row

    def drop(self, name, ref, pos, offset):
        """Place or move a component after checking its footprint."""
        art = art_of(self.board[ref]) if ref else self.app.catalog[name].art
        spot = self.snapped(
            art, (pos[0] - offset[0], pos[1] - offset[1]), self.layout.turns.get(ref, 0), self.board_at(pos)
        )
        return self.place_at(name, ref, spot, self.layout.turns.get(ref, 0))

    def place_at(self, name, ref, spot, turns):
        """Use the exact preview anchor and orientation for mouse or keyboard placement."""
        art = art_of(self.board[ref]) if ref else self.app.catalog[name].art
        if spot is None:
            self.app.notice = "Choose a spot on a breadboard. The space between boards is empty."
            return
        if not self.layout.fits(self.board, art, spot, ref, turns):
            self.motion.rejected = self.part_rect(art, spot, turns)
            self.app.notice = ("That space is occupied. Tab finds a free spot. Use + Board for more room."
                               if self.armed and self.app.planner else
                               "That space is occupied. Try open holes or add another breadboard with + Board.")
            return
        if ref and self.layout.positions[ref] == spot and self.layout.turns.get(ref, 0) == turns:
            self.app.notice = f"{ref} stayed in place."
            return True
        if ref and ref == self.placement.ref and self.layout.positions[ref][0] != spot[0]:
            self.app.edits.checkpoint_move(spot[0])
        else:
            self.app.edits.checkpoint()
        if ref is None:
            ref = self.app.place_part(name)
        self.page = spot[0]
        self.layout.positions[ref] = spot
        if turns or ref in self.layout.turns:
            self.layout.turns[ref] = turns
        self.select([ref])
        self.refresh()
        self.app.notice = f"{ref} placed."
        return True

    def choose_pin(self, end):
        """Begin or finish a jumper and report any resulting rail short."""
        if self.pending is None:
            self.pending = end
            self.selected_wire = None
            self.app.notice = f"From {self.name(end, on_board=True)} · Choose another pin or hole. Esc cancels."
            return
        start, self.pending = self.pending, None
        if start == end:
            self.app.notice = "Jumper cancelled. Choose two different contacts."
            return
        wire = normalized_wire(start, end)
        if wire in self.layout.wires:
            self.selected_wire = wire
            self.app.notice = "This jumper already exists. Delete removes it."
            return
        self.app.edits.checkpoint()
        self.layout.wires.add(wire)
        self.layout.paint(wire, self.ink)
        previous = self.nets.reversed_led_for.values()
        self.refresh()
        self.app.notice = f"Connected {self.name(start, on_board=True)} to {self.name(end, on_board=True)}."
        a, b = self.end_hole(start), self.end_hole(end)
        if a[0] == b[0] == "hole" and strip(a) == strip(b):
            self.app.notice = (
                "Jumper added. These contacts already share a strip, so the load is unchanged."
            )
        if self.nets.shorted:
            self.app.notice = "Power and ground share a net. Undo or remove this jumper."
        elif self.nets.parallel_sources:
            self.app.notice = "Two supply outputs are connected. Undo or remove this jumper."
        elif led := next((ref for ref in self.nets.reversed_led_for.values() if ref not in previous), None):
            self.app.notice = self.nets.issue(self.board, led)

    def remove_wire(self, wire):
        """Save an undo point and disconnect the chosen jumper."""
        self.app.edits.checkpoint()
        self.layout.remove_wires([wire])
        self.selected_wire = self.pending = None
        self.refresh()
        self.app.notice = "Jumper removed."

    def wire_at(self, pos):
        """Find the topmost routed jumper near the pointer."""
        for wire, path in reversed(list(self.routes.items())):
            if any(near_segment(pos, a, b) for a, b in pairwise(path)):
                return wire
        return None

    def down(self, pos, button):
        """Route a pointer press to the appropriate board editing gesture."""
        self.move_pointer(pos)
        if not self.panels or not self.viewport.collidepoint(pos) or button not in (1, 2, 3):
            return False
        if button == 2 or (button == 1 and pg.key.get_pressed()[pg.K_SPACE]):
            self.camera.pan_button = button
            self.camera.pan_start = pos
            return True
        pos = self.mouse
        page = self.board_at(pos)
        if page is not None and self.page != page:
            self.page = page
            if not self.armed:
                self.select([])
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
            p = self.placement
            p.held = p.keyboard = False
            p.spot = self.snapped(p.art(self), pos, p.turns)
            if p.spot:
                p.commit(self)
            else:
                self.app.notice = "Choose a spot on a breadboard. The space between boards is empty."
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
        """Resolve a box drag or a click on the starting contact."""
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
            self.move_pointer((-100, -100))
            self.app.notice = f"{len(self.group)} components selected."
            return
        if end:
            self.choose_pin(end)

    def up(self, point):
        """Finish the current drag, selection or contact click."""
        self.move_pointer(point)
        pos = self.mouse
        if self.box_start:
            self.finish_selection(pos)
            return
        if not self.drag:
            return
        name, ref, start, offset = self.drag
        self.drag = None
        self.mouse = pos
        if ref is None and hypot(pos[0] - start[0], pos[1] - start[1]) < 4:
            self.placement.start(self, name, keyboard=False)
            return
        if hypot(pos[0] - start[0], pos[1] - start[1]) >= 4:
            if self.viewport.collidepoint(point) and self.board_at(pos) is not None:
                self.drop(name, ref, pos, offset)
            else:
                if ref:
                    self.motion.rejected = self.rect(ref)
                self.app.notice = "Drop cancelled. Release over a breadboard to place the part."

    def cancel(self):
        """Clear transient gestures and return to ordinary board editing."""
        self.cursor.clear()
        if self.armed and self.app.planner:
            self.app.planner.close_placement(self.app)
        placement = self.placement
        origin = self.panels.get(placement.original_page)
        preview_elsewhere = origin is not None and self.page != placement.original_page
        if self.armed and origin is not None:
            self.page = placement.original_page
        if self.armed and placement.before:
            crop, _ = placement.before
            mounted = placement.ref in self.layout.positions
            origin_moved = origin is not None and origin.topleft != placement.original_panel
            if self.camera.crop.size == crop.size:
                if mounted and origin_moved:
                    self.camera.crop, self.camera.zoom = placement.origin_view(self)
                else:
                    self.camera.crop = crop.copy()
            elif mounted and (origin_moved or preview_elsewhere):
                # Keep the zoom chosen during placement while bringing the mounted part back into view.
                x, y = self.rect(placement.ref).center
                if not self.camera.crop.collidepoint(x, y):
                    self.camera.move(x - self.camera.crop.centerx, y - self.camera.crop.centery, self.area)
            self.move_pointer(self.pointer)
        self.placement.reset()
        self.box_start = self.click_contact = None
        self.pending = self.drag = self.armed = self.selected_wire = None
        self.app.notice = ""

    def end_hole(self, end):
        """Resolve a pin or supply terminal to its physical board hole."""
        if end[0] == "source":
            feed = self.layout.feeds[end[1]]
            first = LOWER_PLUS if feed.lower else TOP_PLUS
            return ("jack", feed.page, self.layout.columns(feed.page) + 2, first + int(end[2] == "-"))
        return self.pad_holes.get(end, end)

    def pick_color(self, color):
        """Set the drawing color and repaint the selected jumper if present."""
        wire = self.selected_wire
        if wire is None:
            self.ink = color
            self.app.notice = f"New jumpers · {color}. Select a wire to recolor it."
            return
        if self.layout.colors.get(wire, "Auto") != color:
            self.app.edits.checkpoint()
            self.layout.paint(wire, color)
        self.app.notice = f"Jumper · {color}. Press Esc to deselect."

    def wire_color(self, wire):
        """Prefer a saved color, otherwise infer one from the connected pins."""
        if wire in self.layout.colors:
            return WIRE_COLORS[self.layout.colors[wire]]
        endpoints = [self.nets.root(self.nets.endpoint(e)) for e in wire]
        if self.nets.ground in endpoints:
            return BLUE
        if any(n in self.nets.voltages for n in endpoints):
            return RED
        return PURPLE if any(self.pin_names.get(e) == "SCL" for e in wire) else GREEN

    def draw_parts(self, screen):
        """Render mounted parts and their accessible contacts."""
        lifting = self.placement.ref if self.armed else None
        for ref in self.layout.positions:
            socket = self.board[ref]
            art = art_of(socket)
            lit = self.lit(ref)
            turns = self.layout.turns.get(ref, 0)
            image, _ = profile_image(
                socket.profile, lit, turns, art_hint=socket.art_hint,
            )
            if art in LOGIC:
                image = live_package(self, ref, art, turns, image)
            rect = self.rect(ref).move(-self.camera.crop.x, -self.camera.crop.y)
            if ref == lifting:
                # Show the old footprint without printing a second set of labels through the preview.
                pg.draw.rect(screen, "#9a917e", rect, 1)
                for x, side in ((rect.left, 1), (rect.right - 1, -1)):
                    for y, direction in ((rect.top, 1), (rect.bottom - 1, -1)):
                        pg.draw.lines(screen, "#957251", False, ((x + 8 * side, y), (x, y), (x, y + 8 * direction)), 2)
                continue
            if lit and art in LEDS:
                dx, dy = ((0, -4), (4, 0), (0, 4), (-4, 0))[turns]
                draw_led_flame(
                    screen, (rect.centerx + dx, rect.centery + dy), art, self.app.canvas.motion_time, scale=1,
                )
            screen.blit(image, rect)
            if ref in self.refs():
                pg.draw.rect(screen, "#328780", rect.inflate(4, 4), 2, border_radius=3)
            if self.app.settings["labels"] and not (self.use_badges() and len(pins(art)) == 2):
                write(screen, ref, (rect.left + 2, rect.top - 14), 10, INK)
        for end, h in self.pad_holes.items():
            if end[1] == lifting:
                continue
            pg.draw.circle(screen, "#d5b878", self.camera.local(self.point(h)), 5)
            pg.draw.circle(screen, "#323e40", self.camera.local(self.point(h)), 3)

    def use_badges(self):
        """A full-size label fits between rows once their screen pitch reaches 32 pixels."""
        return self.app.planner and self.camera.frame.h * STEP >= 32 * self.camera.crop.h

    def draw_badges(self, canvas):
        """Keep two-terminal identifiers clear of the part, its leads and the sockets."""
        if not self.app.settings["labels"] or not self.use_badges():
            return
        frame = self.camera.frame
        occupied, labels = [], []
        for ref in self.layout.positions:
            if self.armed and ref == self.placement.ref:
                continue
            body = self.rect(ref)
            if not self.camera.crop.colliderect(body):
                continue
            x, y = self.camera.screen(body.topleft)
            r, bottom = self.camera.screen(body.bottomright)
            box = pg.Rect(x, y, r - x, bottom - y)
            occupied.append(box.inflate(8, 8))
            contacts = pins(art_of(self.board[ref]))
            if len(contacts) == 2:
                pad = self.point(self.pad_holes[pin_end(ref, contacts[0].key)])
                labels.append((ref, box, pad))
        if not labels:
            return
        wires = list(self.routes)
        if self.app.edits.join_mode:
            wires.extend(self.app.edits.join_mode.added)
        paths = [[self.camera.screen(p) for p in self.routes.get(wire) or self.wire_path(wire)] for wire in wires]
        for ref, box, (x, y) in labels:
            image = font(14).render(ref, True, WHITE)
            image = image.subsurface(image.get_bounding_rect())
            tag = image.get_rect().inflate(6, 4)
            spots = []
            for dy in (-STEP // 2, STEP // 2):
                cy = self.camera.screen((x, y + dy))[1]
                for left in (box.left - tag.w - 6, box.right + 6):
                    tag.midleft = (left, cy)
                    if frame.contains(tag) and tag.collidelist(occupied) < 0:
                        spots.append(tag.copy())
            if not spots:
                continue
            tag = min(spots, key=lambda rect: sum(bool(rect.clipline(a, z)) for path in paths for a, z in pairwise(path)))
            occupied.append(tag)
            canvas.box(tag, INK)
            canvas.screen.blit(image, image.get_rect(center=tag.center))

    def wire_path(self, wire):
        """Keep the same visible bends for targeting, previews and seated jumpers."""
        points = [self.point(self.end_hole(e)) for e in wire]
        if path := header_route(self, wire, points):
            return path
        if all(e[0] == "pin" for e in wire) and wire[0][1] != wire[1][1]:
            pair = [pins(art_of(self.board[e[1]])) for e in wire]
            if all(len(group) == 2 for group in pair):
                first = [e[2] == group[0].key for e, group in zip(wire, pair)]
                if first[0] == first[1]:
                    # Matching poles use opposite sides of the parts. Keep the long
                    # runs between holes so either jumper can be selected on its own.
                    return self.paired_path(wire, points, pair, first[0])
        for i, end in enumerate(wire):
            if end[0] != "pin" or art_of(self.board[end[1]]) not in LOGIC:
                continue
            body = self.rect(end[1])
            x, y = points[i]
            tx, ty = points[1 - i]
            if (y < body.centery and ty <= body.bottom) or (y >= body.centery and ty >= body.top):
                continue
            side = body.left - 10 if x < body.centerx else body.right + 10
            exit_y = body.top - 9 if y < body.centery else body.bottom + 9
            approach = (exit_y + ty) // 2
            approach = min(body.top - 10, approach) if ty < y else max(body.bottom + 10, approach)
            path = [(x, y), (x, exit_y), (side, exit_y), (side, approach), (tx, approach), (tx, ty)]
            return path[::-1] if i else path
        return route(*points)

    def paired_path(self, wire, points, pair, first):
        """Use all four pads so turning either part cannot merge the two lanes."""
        left, right = (self.rect(e[1]) for e in wire)
        vertical = abs(left.centery - right.centery) > abs(left.centerx - right.centerx)
        axis = 0 if vertical else 1
        edges = [[self.point(self.end_hole(pin_end(e[1], p.key)))[axis] for p in group]
                 for e, group in zip(wire, pair)]
        low = first == (sum(a - z for a, z in edges) <= 0)
        mid = min(map(min, edges)) - 10 if low else max(map(max, edges)) + 10
        # Stay in the gap between rows, outside the lenses. Otherwise the line
        # appears to run through a third lamp sitting between these two parts.
        margin = left.union(right).inflate(8, 8)
        start, stop = (margin.left, margin.right) if vertical else (margin.top, margin.bottom)
        if start <= mid < stop:
            mid += -STEP if low else STEP
            if not vertical:
                # The outside rows have less room between the pins and the rail.
                page = self.layout.positions[wire[0][1]][0]
                if page == self.layout.positions[wire[1][1]][0]:
                    top = self.point(hole(page, 0, TOP_MINUS))[1] + 10
                    bottom = self.point(hole(page, 0, LOWER_PLUS))[1] - 10
                    mid = max(top, min(bottom, mid))
        if vertical:
            return [p[::-1] for p in route(points[0][::-1], points[1][::-1], mid)]
        return route(*points, mid)

    def draw_wires(self, screen):
        """Paint the same routes used for pointer hit testing."""
        for wire, path in self.routes.items():
            color = self.wire_color(wire)
            path = [self.camera.local(pt) for pt in path]
            points = [path[0], path[-1]]
            pg.draw.lines(screen, "#6d7069", False, [(x + 1, y + 2) for x, y in path], 5)
            pg.draw.lines(screen, color, False, path, 4)
            for pt in points:
                pg.draw.circle(screen, "#314146", pt, 4)
                pg.draw.circle(screen, color, pt, 2)

        hovered = None
        if (self.app.settings["wire_hover"] and self.viewport.collidepoint(self.pointer)
                and not (self.cursor.target or self.app.edits.join_mode or self.app.edits.swap or self.armed or self.drag)):
            hovered = self.wire_at(self.mouse)
        for wire in (self.selected_wire, hovered):
            if wire in self.routes:
                path = [self.camera.local(p) for p in self.routes[wire]]
                pg.draw.lines(screen, GOLD, False, path, 8)
                if wire != hovered:
                    pg.draw.lines(screen, self.wire_color(wire), False, path, 4)
                for pt in (self.routes[wire][0], self.routes[wire][-1]):
                    pg.draw.circle(screen, "#fff6c7", self.camera.local(pt), 5)

    def draw_sources(self, screen):
        """Mark the positive and return terminals of every supply."""
        for key in self.layout.feeds:
            for pole, color in (("+", "#df6a58"), ("-", "#496d91")):
                pt = self.camera.local(self.point(self.end_hole(("source", key, pole))))
                pg.draw.rect(screen, INK, (pt[0] - 8, pt[1] - 8, 17, 17), border_radius=3)
                pg.draw.circle(screen, color, pt, 5)
                write(screen, pole, pt, 12, WHITE, True)

    def highlight_strip(self, screen, h):
        """Outline the other holes electrically joined to this contact."""
        _, page, col, row = h
        group = [hole(page, col, i) for i in range(row // 5 * 5, row // 5 * 5 + 5)]
        if row in RAIL_Y:
            group = [
                hole(page, i, row)
                for i in range(
                    max(0, (self.camera.crop.left - self.offset(page)[0] - X0) // STEP),
                    min(
                        self.layout.columns(page),
                        (self.camera.crop.right - self.offset(page)[0] - X0) // STEP + 1,
                    ),
                )
                if rail_hole(i)
            ]
        for contact in group:
            hit = self.hit(self.point(contact))
            if hit and hit[0] == "body":
                continue
            pg.draw.circle(screen, "#ce9d48", self.camera.local(self.point(contact)), 6, 1)

    def preview(self, end):
        """Explain what joining two contacts would do, without changing any nets."""
        if not end or not self.pending:
            return "", MINT
        if end == self.pending:
            return "Same contact · cancel", GOLD
        if normalized_wire(self.pending, end) in self.layout.wires:
            return "Existing wire · select", GOLD
        a, z = (self.nets.root(self.nets.endpoint(e)) for e in (self.pending, end))
        if a == z:
            return "Already linked · extra wire", GOLD
        if a in self.nets.voltages and z in self.nets.voltages:
            return SUPPLY_RISK, WARNING
        if self.nets.ground in (a, z) and (a in self.nets.voltages or z in self.nets.voltages):
            return SHORT_RISK, WARNING
        return "Connect wire", MINT

    def draw_pointer(self, screen):
        """Snap to the actual endpoint, including a chip's routed leads and supply jacks."""
        end = self.hover_end
        if self.pending and (self.cursor.target or self.viewport.collidepoint(self.pointer)):
            start = self.point(self.end_hole(self.pending))
            if end and end != self.pending:
                wire = normalized_wire(self.pending, end)
                path = self.wire_path(wire)
                if wire[0] != self.pending:
                    path.reverse()
            else:
                path = [] if end else route(start, self.mouse)
            color = WIRE_COLORS.get(self.ink, "#ffba40")
            if self.preview_color == WARNING:
                color = "#ff695c"
            ghost_lead(screen, [self.camera.local(p) for p in path], color, self.app.canvas.motion_time)
            pg.draw.circle(screen, GOLD, self.camera.local(start), 8, 2)
        if end and (self.app.settings["pin_hints"] or self.cursor.target or self.preview_color == WARNING):
            h = self.end_hole(end)
            if end[0] != "source" and self.app.settings["pin_hints"]:
                self.highlight_strip(screen, h)
            pt = self.camera.local(self.point(h))
            if not self.cursor.target:
                pg.draw.circle(screen, "#d99421", pt, 8, 2)
            if end[0] == "source":
                self.contact_label = self.name(end, on_board=True)
                return
            row = h[3]
            shared = "rail" if row in RAIL_Y else f"{h[2] + 1}{'a–e' if row < 5 else 'f–j'}"
            name = self.name(end, on_board=True)
            if end[0] == "pin":
                name += f"  ·  {ROWS[row]}{h[2] + 1}"
            self.contact_label = f"{name}  ·  shared {shared}"

    def draw_target(self, c):
        """Keep the marker and the pending-wire advice readable at any camera scale."""
        frame = self.camera.frame
        if not self.hover_end:
            return
        tip = self.camera.screen(self.point(self.end_hole(self.hover_end)))
        radius = max(10, round(8 * frame.w / self.camera.crop.w))
        if self.cursor.target:
            old_clip = c.screen.get_clip()
            c.screen.set_clip(self.viewport.clip(old_clip))
            crosshair(c, tip, radius, self.preview_color, self.cursor.changed)
            c.screen.set_clip(old_clip)
        if not self.contact_label:
            return
        if self.app.planner and (self.cursor.target or self.pending):
            # Dock these labels outside the plastic. A floating hint can hide
            # the first end of a jumper or cover an entire adjacent header.
            self.app.planner.contact_bar(c, self)
            return
        label = font(15).render(self.contact_label, True, WHITE)
        lines = [label]
        if self.preview_text:
            lines.append(font(15).render(self.preview_text, True, self.preview_color))
        rect = pg.Rect(0, 0, min(frame.w, max(s.get_width() for s in lines) + 16), 8 + 20 * len(lines))
        rect.midbottom = (tip[0], tip[1] - radius - 8)
        if rect.top < frame.top:
            rect.top = tip[1] + radius + 8
        rect.clamp_ip(frame)
        c.box(rect, INK, self.preview_color)
        for i, line in enumerate(lines):
            c.screen.blit(line, (rect.x + 8, rect.y + 4 + 20 * i), (0, 0, rect.w - 16, 20))

    def draw_region(self, target, region, destination):
        """Render one scene tile and restore the full camera crop afterward."""
        # Limit temporary surface size even when fitting many boards into one view.
        full = self.camera.crop
        self.camera.crop = region
        try:
            image = pg.Surface(region.size)
            image.fill("#101c2b")
            self.paint_board(image)
            self.draw_scene(image)
            if destination.width > region.width and destination.width < 2 * region.width:
                # Keep fine pin labels intact at the fractional scale of the big board.
                image = pg.transform.scale_by(image, 2)
            if image.get_size() != destination.size:
                scale = pg.transform.smoothscale if destination.width < image.get_width() else pg.transform.scale
                image = scale(image, destination.size)
            target.blit(image, destination)
        finally:
            self.camera.crop = full

    def draw(self, canvas, *, show_tooltip=True):
        """Compose the board view with fixed-size badges and hover text."""
        self.contact_label = None
        self.hover_end = self.cursor.target
        if (not self.hover_end and not self.armed and not self.box_start
                and not self.app.edits.join_mode and not self.app.edits.swap
                and self.viewport.collidepoint(self.pointer)):
            end = self.hit(self.mouse)
            if end and end[0] != "body":
                self.hover_end = end
        self.preview_text, self.preview_color = self.preview(self.hover_end)
        self.routes = {wire: self.wire_path(wire) for wire in sorted(self.layout.wires)}
        self.motion.observe(self)
        if not self.panels:
            board_picker.draw(canvas, self, SHELL.center)
            return
        frame = self.camera.frame
        clip = canvas.screen.get_clip()
        canvas.screen.set_clip(clip.clip(self.viewport))
        crop = self.camera.crop
        if crop.w <= 2200 and crop.h <= 1200:
            self.draw_region(canvas.screen, crop, frame)
        else:
            canvas.screen.fill("#101c2b", frame)
            visible = crop.clip(self.area)
            for y in range(visible.top, visible.bottom, 1024):
                for x in range(visible.left, visible.right, 1536):
                    region = visible.clip((x, y, 1536, 1024))
                    corner = self.camera.screen(region.topleft)
                    opposite = self.camera.screen(region.bottomright)
                    destination = pg.Rect(corner, (opposite[0] - corner[0], opposite[1] - corner[1]))
                    self.draw_region(canvas.screen, region, destination)
        for page, panel in self.panels.items():
            if len(self.panels) > 1:
                pos = self.camera.screen((panel.left + 5, panel.top))
                pos = (pos[0], max(frame.top, pos[1] - 20))
                badge = pg.Rect(pos, (62, 18))
                if frame.contains(badge):
                    pg.draw.rect(canvas.screen, INK, badge, border_radius=3)
                    write(
                        canvas.screen,
                        f"Board {page + 1}",
                        badge.center,
                        12,
                        GOLD if page == self.page else WHITE,
                        True,
                    )
        self.draw_badges(canvas)
        if self.motion.copied:
            self.motion.copy_badges(canvas.screen, self)
        self.motion.land(canvas, self)
        canvas.screen.set_clip(clip)
        # Render the tooltip after zooming so the text keeps its screen size.
        if show_tooltip:
            self.draw_target(canvas)
        if self.drag and not self.viewport.collidepoint(self.pointer):
            name, ref, _, _ = self.drag
            profile = self.board[ref].profile if ref else self.app.catalog[name]
            hint = self.board[ref].art_hint if ref else ""
            ghost = pg.transform.scale_by(profile_image(profile, False, art_hint=hint)[0], 0.45)
            ghost.set_alpha(170)
            canvas.screen.blit(ghost, ghost.get_rect(center=self.pointer))

    def draw_scene(self, screen):
        """Layer parts, leads, supply terminals and editing previews."""
        self.draw_wires(screen)
        self.motion.draw(screen, self)
        self.draw_parts(screen)
        for wire, path in self.routes.items():
            for end, point, bend in zip(wire, (path[0], path[-1]), (path[1], path[-2])):
                if end[0] == "pin":
                    color = GOLD if wire == self.selected_wire else self.wire_color(wire)
                    center = self.camera.local(point)
                    if art_of(self.board[end[1]]) in BOARDS and bend[0] == point[0]:
                        # Seat the plug on the visible side of the header. Keep the pad ring exposed.
                        direction = 1 if bend[1] > point[1] else -1
                        reach = min(12, abs(bend[1] - point[1]))
                        if reach > 5:
                            base = (center[0], center[1] + direction * 5)
                            tip = (center[0], center[1] + direction * reach)
                            pg.draw.line(screen, INK, base, tip, 6)
                            pg.draw.line(screen, color, base, tip, 4)
                    pg.draw.circle(screen, color, center, 2)
        self.draw_sources(screen)
        if preview := self.change_preview or self.app.planner and self.app.edits.swap:
            preview.draw_leads(self, screen)
            return
        if self.app.planner and self.app.edits.join_mode:
            self.app.edits.join_mode.draw_leads(self, screen)
            return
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
        name, ref, _, offset = self.drag or (self.armed, self.placement.ref, None, (0, 0))
        art = art_of(self.board[ref]) if ref else self.app.catalog[name].art
        pos = (self.mouse[0] - offset[0], self.mouse[1] - offset[1])
        turns = self.layout.turns.get(ref, 0) if self.drag else self.placement.turns
        profile = self.board[ref].profile if ref else self.app.catalog[name]
        image, _ = profile_image(profile, False, turns, art_hint=art)
        ghost = image.copy()
        ghost.set_alpha(205 if self.armed else 150)
        if not self.viewport.collidepoint(self.pointer) and not (self.armed and self.placement.spot):
            return
        spot = self.placement.spot if self.armed else None
        if spot is None:
            spot = self.snapped(art, pos, turns, self.board_at(self.mouse))
        if spot is None:
            return
        rect = (
            body_rect(art, spot, turns)
            .move(self.offset(spot[0]))
            .move(-self.camera.crop.x, -self.camera.crop.y)
        )
        for h in locations(art, spot, turns).values():
            self.highlight_strip(screen, h)
        screen.blit(ghost, self.placement.body(self, rect, art, spot) if self.armed else rect)
        valid = self.layout.fits(self.board, art, spot, ref, turns)
        color = GREEN if valid else RED
        pg.draw.rect(screen, color, rect.inflate(5, 5), 2, border_radius=3)
        if self.armed:
            self.placement.draw(self, screen, rect, art, spot, valid)
