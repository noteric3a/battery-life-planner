"""A playable guided build. Manual placement and skips use the same wiring recipe."""

from dataclasses import dataclass
from functools import lru_cache
from math import sin
from pathlib import Path

import pygame as pg

from bench_view import body_rect, profile_image
from console import GOLD, INK, LINE, MINT, MUTED, PANEL, TILE, WHITE, font
from wiring import (
    LOWER_MINUS,
    TOP_MINUS,
    TOP_PLUS,
    Feed,
    hole,
    normalized_wire,
    pin_end,
)


@dataclass(frozen=True)
class Step:
    category: str
    part: str
    spot: tuple
    tip: str
    leads: tuple


def xor_leads(page, ref):
    """Power the XOR package and set gate 1 high, tying all unused inputs low."""
    leads = [
        (pin_end(ref, "VCC"), hole(page, 9, TOP_PLUS)),
        (pin_end(ref, "GND"), hole(page, 15, LOWER_MINUS)),
        (hole(page, 27, TOP_MINUS), hole(page, 27, LOWER_MINUS)),
        (pin_end(ref, "1A"), hole(page, 4, TOP_PLUS)),
    ]
    for key, col in (("1B", 10), ("2A", 12), ("2B", 13)):
        leads.append((pin_end(ref, key), hole(page, col, LOWER_MINUS)))
    for key, col in (("4B", 10), ("4A", 12), ("3B", 13), ("3A", 14)):
        leads.append((pin_end(ref, key), hole(page, col, TOP_MINUS)))
    return tuple(leads)


STEPS = (
    Step(
        "Boards",
        "Raspberry Pi Pico",
        (0, 1, 2),
        "The Pico controls our circuit. I'll wire its power and ground when you drop it.",
        ((hole(0, 1, TOP_PLUS), pin_end("P1", "right0")), (hole(0, 3, TOP_MINUS), pin_end("P1", "right2"))),
    ),
    Step(
        "Sensors",
        "Bosch BME280",
        (0, 24, 1),
        "This sensor measures humidity, pressure and temperature. The Pico supplies 3.3 V.",
        (
            (pin_end("P1", "right4"), pin_end("P2", "VDD")),
            (pin_end("P2", "GND"), hole(0, 25, TOP_MINUS)),
            (pin_end("P1", "left18"), pin_end("P2", "SDA")),
            (pin_end("P1", "left19"), pin_end("P2", "SCL")),
        ),
    ),
    Step(
        "Displays",
        "SSD1306 OLED",
        (0, 24, 4),
        "The screen shares all four sensor strips. The breadboard connects their pins for us.",
        (),
    ),
    Step(
        "Modules",
        "DS3231 RTC",
        (0, 24, 8),
        "This clock keeps time. I'll bridge the center gap so it can share the I²C bus.",
        tuple((pin_end("P3", key), pin_end("P4", key)) for key in ("VDD", "GND", "SDA", "SCL")),
    ),
    Step(
        "Logic",
        "74HC86 XOR",
        (1, 9, 4),
        "On board 2, the XOR chip straddles the gap. Its first output goes HIGH when the inputs differ.",
        xor_leads(1, "P5"),
    ),
    Step(
        "Passives",
        "1,000 Ω resistor",
        (1, 18, 7),
        "This resistor limits the LED current. We'll close its open end in the next step.",
        ((pin_end("P5", "1Y"), pin_end("P6", "1")),),
    ),
    Step(
        "LEDs",
        "Green LED · WP7113GD",
        (1, 21, 8),
        "The LED shares a strip with the resistor. Watch it light when I connect the return.",
        ((pin_end("P7", "K"), hole(1, 22, LOWER_MINUS)),),
    ),
    Step(
        "Outputs",
        "5 V cooling fan",
        (1, 21, 2),
        "The fan runs from the 5 V rails. Look for its share of the load in the runtime test.",
        ((pin_end("P8", "V+"), hole(1, 21, TOP_PLUS)), (pin_end("P8", "GND"), hole(1, 22, TOP_MINUS))),
    ),
)

CARD = pg.Rect(37, 241, 184, 183)
HOME = (95, 650)
PART = (264, 337)


@lru_cache(maxsize=6)
def sprite(pose, left):
    suffix = {"wave": "", "point": "-point", "jump": "-jump"}[pose]
    path = Path(__file__).with_name("assets") / f"triple-t{suffix}.png"
    image = pg.image.load(path).convert_alpha()
    image = pg.transform.smoothscale(image, (80, 120))
    return pg.transform.flip(image, left, False)


def centered(c, text, center, size=16, color=WHITE):
    label = font(size).render(text, True, color)
    c.screen.blit(label, label.get_rect(center=center))


class Guide:
    def __init__(self, app):
        self.app = app
        self.index = 0
        self.time = 0
        self.position = self.start = self.destination = HOME
        self.flight = 1.0
        self.dragging = self.armed = False
        self.hint = ""
        self.prepare()

    @property
    def finished(self):
        return self.index == len(STEPS)

    def prepare(self):
        app, bench = self.app, self.app.bench
        self.dragging = self.armed = False
        self.time = 0
        self.hint = ""
        if self.finished:
            return
        self.step = STEPS[self.index]
        app.filter_parts(self.step.category)
        page = self.step.spot[0]
        if page not in bench.panels:
            app.board.wiring.set_feed("S2", Feed("Logic supply", page, False, 5))
            bench.refresh()
        bench.page_to(page)
        self.profile = app.catalog[self.step.part]
        self.target = body_rect(self.profile.art, self.step.spot).move(bench.offset(page))
        self.target.topleft = bench.camera.screen(self.target.topleft)
        self.face_left = self.target.centerx < 610
        side = self.target.right + 49 if self.face_left else self.target.left - 49
        self.by_target = (side, self.target.centery + 10)

    def hop(self, destination, *, celebrate=False):
        if self.app.settings["reduced_motion"]:
            return
        if self.destination == destination and not celebrate:
            return
        self.start = self.position
        self.destination = destination
        self.flight = 0

    def advance(self, seconds):
        self.time += seconds
        if self.app.settings["reduced_motion"]:
            self.position = self.destination = HOME
            self.flight = 1
            return
        if not self.finished and self.time > 0.8:
            pointing_at_board = self.armed or self.dragging or self.time % 5 > 2.5
            self.hop(self.by_target if pointing_at_board else PART)
        self.flight = min(1, self.flight + seconds / 0.52)
        t = self.flight
        x = self.start[0] + (self.destination[0] - self.start[0]) * t
        y = self.start[1] + (self.destination[1] - self.start[1]) * t - 4 * 76 * t * (1 - t)
        self.position = (round(x), round(y))

    def place(self):
        if self.finished:
            return
        app = self.app
        ref = app.place_part(self.step.part)
        layout = app.board.wiring
        layout.positions[ref] = self.step.spot
        layout.wires.update(normalized_wire(a, b) for a, b in self.step.leads)
        app.bench.refresh()
        self.index += 1
        self.prepare()
        self.hop(HOME if self.finished else PART, celebrate=True)

    def finish(self):
        while not self.finished:
            self.place()
        app = self.app
        app.lesson = None
        app.reset_library()
        app.bench.fit_all()
        app.notice = "All eight parts are wired. Run test compares the batteries for both boards."

    def run(self):
        self.finish()
        self.app.start_test()

    def event(self, event):
        app = self.app
        if event.type == pg.MOUSEMOTION:
            app.bench.move_pointer(event.pos)
        if event.type == pg.WINDOWFOCUSLOST or (event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE):
            self.dragging = self.armed = False
            self.hint = ""
        if event.type not in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP) or event.button != 1:
            return
        app.bench.move_pointer(event.pos)
        if event.type == pg.MOUSEBUTTONDOWN:
            if not self.finished and CARD.collidepoint(event.pos):
                self.dragging = True
                self.hint = ""
                self.hop(self.by_target)
                return
            if self.armed and self.target.inflate(24, 24).collidepoint(event.pos):
                self.place()
                return
            app.canvas.hit(event.pos)
            return
        if not self.dragging:
            return
        self.dragging = False
        if self.target.inflate(24, 24).collidepoint(event.pos):
            self.place()
            return
        self.armed = True
        self.hint = "Click the glowing outline to place it."

    def draw(self):
        app, c = self.app, self.app.canvas
        c.text("Guided build", 24, 126, 20, WHITE, True)
        c.text(f"{self.index} / {len(STEPS)} placed", 1044, 127, 17, MINT)
        for i in range(len(STEPS)):
            color = MINT if i < self.index else LINE
            c.box((369 + 73 * i, 132, 64, 10), color)
        app.bench.draw(c)
        c.box((24, 178, 211, 357), PANEL, LINE)
        c.box((992, 178, 264, 357), PANEL, LINE)
        c.text("Build list", 1011, 196, 16, MINT, True)
        for i, step in enumerate(STEPS):
            y = 238 + 36 * i
            color = MINT if i < self.index else MUTED
            if i == self.index:
                c.box((1005, y - 6, 238, 30), TILE, GOLD)
                color = GOLD
            c.text(f"{i + 1:02}", 1020, y, 15, color)
            c.text(step.category, 1062, y, 16, color)
            if i < self.index:
                pg.draw.lines(c.screen, MINT, False, [(1209, y + 9), (1214, y + 14), (1224, y + 3)], 3)
        c.box((24, 557, 1232, 178), PANEL, LINE)
        c.text("triple t", 171, 581, 16, GOLD, True)
        if self.finished:
            c.text("All wired!", 46, 221, 16, MINT, True)
            centered(c, "8 parts · 2 boards", (129, 288))
            centered(c, "Ready to test", (129, 331), 17, GOLD)
            c.text("You built a working circuit across two breadboards!", 171, 625, 20)
            c.text(
                "Run the test to see how long your battery lasts, or keep building.", 171, 664, 16, MUTED
            )
            c.button((1040, 586, 185, 43), "Run test  >", self.run, MINT, INK)
            c.button((1040, 651, 185, 39), "Keep building", self.finish)
        else:
            self.draw_task(c)
        self.draw_character(c)

    def draw_task(self, c):
        part = self.profile
        centered(c, self.step.category, (129, 211), 19, GOLD)
        c.box(CARD, TILE, GOLD)
        image = profile_image(part, True)[0]
        bounds = image.get_rect().fit(pg.Rect(0, 0, 160, 89))
        scale = pg.transform.scale if bounds.w > image.get_width() else pg.transform.smoothscale
        icon = scale(image, bounds.size)
        c.screen.blit(icon, icon.get_rect(center=(129, 305)))
        centered(c, self.step.part, (129, 370), 14)
        rating = f"{part.active_ma:g} mA  /  {part.rail_v:g} V" if part.rail_v else f"{part.ohms:,.0f} Ω"
        centered(c, rating, (129, 396), 14, MINT)
        centered(c, "Drag this part", (129, 461), 17)
        centered(c, f"Board {self.step.spot[0] + 1}", (129, 493), 15, MUTED)
        ghost = image.copy()
        ghost.set_alpha(110)
        c.screen.blit(ghost, self.target)
        edge = self.target.inflate(10, 10)
        pulse = 0 if self.app.settings["reduced_motion"] else round(1 + sin(self.time * 5))
        pg.draw.rect(c.screen, "#114f55", edge.inflate(4, 4), 4 + pulse, border_radius=5)
        pg.draw.rect(c.screen, MINT, edge, 2 + pulse, border_radius=4)
        if self.dragging:
            c.screen.blit(image, image.get_rect(center=self.app.bench.pointer))
        task = self.hint or f"Drag the {self.step.part} to the glowing outline."
        c.text(task, 171, 620, 19)
        c.text(self.step.tip, 171, 662, 15, MUTED, width=838)
        c.button((1040, 586, 185, 43), "Skip step", self.place)
        c.button((1040, 651, 185, 39), "Skip tutorial", self.finish)
        c.text("Skipping places and wires the parts for you.", 171, 699, 14, MINT)

    def draw_character(self, c):
        pose = "point"
        if self.destination == HOME:
            pose = "wave"
        if self.flight < 1 and not self.app.settings["reduced_motion"]:
            pose = "jump"
        facing_left = self.destination == PART or (self.destination == self.by_target and self.face_left)
        pic = sprite(pose, facing_left)
        c.screen.blit(pic, pic.get_rect(center=self.position))
