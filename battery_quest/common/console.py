"""Pixel console artwork and clickable controls. All positions use the same logical canvas."""

from functools import cache

import pygame as pg

from battery_quest.common.menu_motion import MenuMotion
from battery_quest.paths import ASSETS

SIZE = (1280, 784)
BG, PANEL, TILE, LINE = "#101c2b", "#192c40", "#233c51", "#375467"
WHITE, MUTED, MINT, GOLD, RED = "#edf3e9", "#cadbe4", "#75e3bd", "#ffc572", "#ff9990"
INK, BOARD = "#142639", "#e8dfc9"
PIXEL_FONT = ASSETS / "PressStart2P-Regular.ttf"


@cache
def font(size, pixel=False):
    """Use the pixel face at readable sizes and a system face for small text."""
    # The pixel face loses entire strokes at small, fractional glyph sizes.
    if pixel and size >= 16:
        return pg.font.Font(str(PIXEL_FONT), size)
    return pg.font.SysFont("Verdana,DejaVu Sans,Arial", 17 if pixel else size, bold=pixel)


class Console:
    """Draw the shared interface and track clickable regions for the current frame."""

    def __init__(self, screen):
        """Bind the drawing surface and initialize button targets and feedback."""
        self.screen = screen
        self.targets = []
        self.header = self.make_header()
        self.press_point = None
        self.press_on_button = False
        self.wire_keys = False
        self.board_drawer_open = False
        self.reduced_motion = False
        self.press_age = 0
        self.animation_time = 0.0
        self.menu = MenuMotion()
        self.pointer_override = None
        self.board_buttons = False
        self.replay_layout = None
        self.wire_zoom_in_big_board = False
        self.small_window = False
        self.inline_input_keys = True
        self.keyboard_placement = False
        self.keyboard_contact = None
        self.contact_buttons = None
        self.contact_pointer = (-1, -1)
        self.wire_drop = None

    @property
    def pointer(self):
        """Use the editor's pointer when its controls are presented at a new size."""
        return self.pointer_override if self.pointer_override is not None else pg.mouse.get_pos()

    def box(self, rect, color, border=None):
        """Paint a filled panel with an optional one-pixel border."""
        pg.draw.rect(self.screen, color, rect)
        if border:
            pg.draw.rect(self.screen, border, rect, 1)

    def text(self, text, x, y, size=15, color=WHITE, pixel=False, width=None):
        """Draw a label and trim it with an ellipsis if it exceeds the width."""
        face = font(max(size, 14), pixel)
        text = str(text)
        if width and face.size(text)[0] > width:
            while text and face.size(text+"…")[0] > width:
                text = text[:-1]
            text += "…"
        self.screen.blit(face.render(text, True, color), (x, y))

    def press(self, pos):
        """Begin click feedback unless reduced motion is enabled."""
        self.press_on_button = False
        if self.reduced_motion:
            self.press_point = None
            return
        self.press_point = pos
        self.press_age = 0

    def advance(self, seconds):
        """Expire the button animation after its short playback window."""
        self.animation_time += seconds
        self.press_age += seconds
        if self.press_age >= .24:
            self.press_point = None

    @property
    def motion_time(self):
        """Supply a clock for ambient effects when animation is enabled."""
        return None if self.reduced_motion else self.animation_time

    def button_face(self, rect):
        """Offset the pressed button's face without moving its hit area."""
        # Move the artwork only. The hit area stays put during the bounce.
        if self.press_point and rect.collidepoint(self.press_point):
            return rect.move(0, (3, 3, -1, 0)[int(self.press_age / .06)])
        return rect

    def draw_feedback(self):
        """Animate pixel sparks around the most recent press."""
        if not self.press_point or self.press_on_button:
            return
        # A stepped spark burst survives transitions to a different screen.
        x, y = self.press_point
        frame = int(self.press_age / .04)
        radius = 8 + 3 * frame
        size = 3 if frame < 4 else 2
        for dx, dy, color in ((-1, -1, GOLD), (1, -1, MINT), (-1, 1, MINT), (1, 1, GOLD)):
            px, py = x + dx * radius, y + dy * radius - 2 * frame
            self.box((px - size, py, 3 * size, size), color)
            self.box((px, py - size, size, 3 * size), color)

    def game_button(self, rect, caption, action, fill=TILE, color=WHITE, **style):
        """Give a game control a raised face and a fixed hit area, including in mixed menus."""
        from battery_quest.common import board_buttons

        rect = pg.Rect(rect)
        # The bevel contains the entire press flash, even beside a live reading.
        if self.press_point and rect.collidepoint(self.press_point):
            self.press_on_button = True
        if self.keyboard_contact:
            # The board cursor stays on the socket. Let the mouse light the toolbar.
            style.setdefault("hot", rect.collidepoint(self.contact_pointer))
        board_buttons.draw(self, rect, caption, fill, color, **style)
        self.targets.append((rect, action))

    def button(self, rect, caption, action, fill=TILE, color=WHITE, *, picture=None, fold=0, active=False,
               swatch=None, muted=False, age=None, shortcut=None):
        """Draw a labeled control and register its action for this frame."""
        rect = pg.Rect(rect)
        if self.board_buttons and rect.h >= 25 and rect.w >= 24:
            self.game_button(rect, caption, action, fill, color, picture=picture, fold=fold,
                             active=active, swatch=swatch, muted=muted, age=age, shortcut=shortcut)
            return
        self.box(rect.move(0, 3), "#0a1521")
        face = self.button_face(rect)
        self.box(face, fill, LINE)
        if rect.collidepoint(self.pointer):
            pg.draw.rect(self.screen, WHITE, face, 2)
        size = 16
        while size > 14 and font(size).size(caption)[0] > rect.width - 10:
            size -= 1
        image = font(size).render(caption, True, color)
        self.screen.blit(image, image.get_rect(center=face.center))
        self.targets.append((rect, action))

    def hit(self, pos):
        """Dispatch a click to the first button containing the pointer."""
        for rect, action in self.targets:
            if rect.collidepoint(pos):
                self.press(pos)
                action()
                return

    def make_header(self):
        """Build the pixel landscape at low resolution and scale it to the window."""
        # Draw at quarter resolution to keep the skyline and battery on a pixel grid.
        sky = pg.Surface((250, 25))
        sky.fill("#1f3952")
        for x, y, w in ((154, 4, 10), (176, 7, 14), (198, 3, 9), (237, 6, 11)):
            pg.draw.rect(sky, "#769caf", (x, y, w, 1))
            pg.draw.rect(sky, "#769caf", (x+3, y-1, w-5, 1))
        # Stair-step hills and floating copper platforms echo a side-scrolling level.
        for start, peak, color in ((129, 13, "#315569"), (157, 17, "#376579"),
                                   (186, 10, "#315569"), (229, 14, "#376579")):
            for step in range(peak):
                pg.draw.rect(sky, color, (start+step*2, 22-step, (peak-step)*4, step+1))
        for x in range(0, 250, 6):
            pg.draw.rect(sky, "#33585e", (x, 22, 6, 3))
            pg.draw.rect(sky, "#91cba6", (x, 22, 6, 1))
            pg.draw.rect(sky, "#577a72", (x, 24, 4, 1))
        for x in (164, 169, 174):
            pg.draw.rect(sky, "#573f3c", (x, 14, 5, 4))
            pg.draw.rect(sky, "#ca8c62", (x, 14, 4, 2))
        for x in (171, 177):
            pg.draw.rect(sky, "#c08f4e", (x, 8, 2, 3))
            pg.draw.rect(sky, "#ffe7a7", (x, 8, 1, 2))
        # An original battery cartridge sits on the platform.
        pg.draw.rect(sky, "#101c2b", (219, 6, 15, 16))
        pg.draw.rect(sky, "#101c2b", (223, 4, 7, 2))
        pg.draw.rect(sky, "#f5cf89", (220, 7, 13, 14))
        pg.draw.rect(sky, "#243d4a", (222, 9, 9, 10))
        return pg.transform.scale(sky, (SIZE[0], 100))

    def start_frame(self, charge=1.0, *, guided=False):
        """Clear old targets and redraw the header with the current charge."""
        self.targets.clear()
        self.screen.fill(BG)
        self.screen.blit(self.header, (0, 0))
        # The three cartridge segments drain from the top down.
        for i, y in enumerate((64, 52, 40)):
            fraction = max(0, min(1, charge * 3 - i))
            if fraction:
                self.box((1142, y, max(1, round(36 * fraction)), 8), RED if charge < 0.2 else MINT)
        if guided:
            return
        self.text("BATTERY QUEST", 26, 22, 24, WHITE, True)
        self.text("Battery life & power budget planner", 28, 58, 16, "#d7e8e4")


def palette(c, x, y, selected, choose, *, inline=False):
    """Draw selectable jumper colors and name the hovered swatch."""
    from battery_quest.common.wire_picker import check, swatches
    from battery_quest.common.wiring import WIRE_COLORS

    auto, *chips = swatches(x, y)
    hovered = None
    c.button(auto, "Auto", lambda: choose("Auto"), MINT if selected == "Auto" else TILE, INK if selected == "Auto" else WHITE)
    if selected == "Auto" and c.board_buttons:
        check(c, auto)
    for rect, (name, color) in zip(chips, WIRE_COLORS.items(), strict=True):
        c.button(rect, "", lambda n=name: choose(n), color)
        if selected == name:
            if c.board_buttons:
                check(c, rect)
            else:
                pg.draw.rect(c.screen, WHITE, rect, 3)
        if rect.collidepoint(c.pointer):
            if inline:
                hovered = name
            else:
                c.box((rect.x - 19, y - 27, 78, 24), INK, LINE)
                c.text(name, rect.x - 13, y - 24)
    return hovered


def pager(canvas, x, y, count, per_page, page, select):
    """Offer navigation only to valid pages of a result list."""
    pages = max(1, (count+per_page-1)//per_page)
    label = font(14).render(f"{page+1}/{pages}", True, MUTED)
    canvas.screen.blit(label, label.get_rect(center=(x+56, y+14)))
    if page > 0:
        canvas.button((x, y, 29, 27), "<", lambda: select(page-1))
    if page+1 < pages:
        canvas.button((x+83, y, 29, 27), ">", lambda: select(page+1))


def info_button(c, pos, action):
    """Register a circular help control centered at the requested position."""
    rect = pg.Rect(0, 0, 32, 32)
    rect.center = pos
    pg.draw.circle(c.screen, TILE, pos, 15)
    pg.draw.circle(c.screen, MINT, pos, 14, 2)
    image = font(19).render("i", True, WHITE)
    c.screen.blit(image, image.get_rect(center=pos))
    c.targets.append((rect, action))
