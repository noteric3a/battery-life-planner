"""A playable guided build. Manual placement and skips use the same wiring recipe."""

from dataclasses import dataclass
from functools import lru_cache
from math import sin, tau

import pygame as pg

from battery_quest.common.console import GOLD, INK, LINE, MINT, MUTED, PANEL, RED, TILE, WHITE, font
from battery_quest.common.speech import SpeechCue, dim_scene
from battery_quest.common.wiring import (
    LOWER_MINUS,
    ROWS,
    TOP_MINUS,
    TOP_PLUS,
    Feed,
    hole,
    normalized_wire,
    pin_end,
)
from battery_quest.paths import ASSETS
from battery_quest.workbench.bench_view import SHELL, body_rect, profile_image


@dataclass(frozen=True)
class Step:
    """Pair one library part with a placement target and its required leads."""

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
        "Pico goes in first. I seat it flat, then bring the supply and ground to the rails.",
        ((pin_end("P1", "right0"), hole(0, 1, TOP_PLUS)), (pin_end("P1", "right2"), hole(0, 3, TOP_MINUS))),
    ),
    Step(
        "Sensors",
        "Bosch BME280",
        (0, 24, 1),
        "Humidity, pressure, temperature. One sensor. I run it from the Pico’s 3.3 V pin.",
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
        "Four pins, four shared strips. I seat the screen beside the sensor and let the clips do the wiring.",
        (),
    ),
    Step(
        "Modules",
        "DS3231 RTC",
        (0, 24, 8),
        "Clock goes across the gap. I jump the disconnected strips to share the display’s power and I²C bus.",
        tuple((pin_end("P3", key), pin_end("P4", key)) for key in ("VDD", "GND", "SDA", "SCL")),
    ),
    Step(
        "Logic",
        "74HC86 XOR",
        (1, 9, 4),
        "Board 2, center gap. I use the first XOR gate. Different inputs give me high at 1Y.",
        xor_leads(1, "P5"),
    ),
    Step(
        "Passives",
        "1,000 Ω resistor",
        (1, 18, 7),
        "1,000 Ω in series. I put it in before the LED so I can limit the current.",
        ((pin_end("P5", "1Y"), pin_end("P6", "1")),),
    ),
    Step(
        "LEDs",
        "Green LED · WP7113GD",
        (1, 21, 8),
        "The LED shares a strip with the resistor. I ground the cathode to close the loop. That’s the K pin.",
        ((pin_end("P7", "K"), hole(1, 22, LOWER_MINUS)),),
    ),
    Step(
        "Outputs",
        "5 V cooling fan",
        (1, 21, 2),
        "5 V across the fan. I’ll check the current it adds when we test the pack.",
        ((pin_end("P8", "V+"), hole(1, 21, TOP_PLUS)), (pin_end("P8", "GND"), hole(1, 22, TOP_MINUS))),
    ),
)

CARD = pg.Rect(37, 241, 184, 183)
HOME = (95, 650)
PART = (264, 337)
RAILS = {TOP_PLUS: "Top + rail", TOP_MINUS: "Top − rail", LOWER_MINUS: "Bottom − rail"}


def wire_tip(lead):
    """Explain the electrical purpose of the current tutorial jumper."""
    a, b = lead
    if a[0] == "hole":
        return "The center gap separates the two halves. Join the blue rails so both share ground."
    if a[2] == "GND" and b[0] == "hole" and b[3] == LOWER_MINUS:
        return "Connect the chip to the bottom blue rail. Next, we'll link that rail to ground."
    if a[2].endswith(("A", "B")) and b[0] == "hole":
        return {
            "1A": "The positive rail holds the first XOR input HIGH.",
            "1B": "Ground holds the second input LOW. With different inputs, output 1Y goes HIGH.",
        }.get(a[2], "Tie each unused input to ground so it has a defined logic level.")
    if a[2] == "K":
        return "K is the LED's cathode. Connecting it to ground completes the path through the resistor."
    if a[2] == "1Y":
        return "Output 1Y drives the LED through this resistor. The LED comes next."
    if b[0] == "hole" and b[3] == TOP_PLUS:
        return "The red rail supplies 5 V. Next, you'll connect the ground pin."
    if b[0] == "hole":
        return "The blue rail provides the return path to the supply."
    return {
        "VDD": "VDD is the supply pin. These devices share the Pico's regulated 3.3 V output.",
        "GND": "Both devices need the same ground reference.",
        "SDA": "SDA carries data between the Pico and the devices on the I²C bus.",
        "SCL": "SCL carries the clock signal that keeps the I²C devices in sync.",
    }[b[2]]


@lru_cache(maxsize=10)
def sprite(pose, left):
    """Load the requested pose, orient it toward the target and double its size."""
    suffix = {"wave": "", "point": "-point", "jump": "-jump", "check": "-point", "grin": "-point"}[pose]
    path = ASSETS / f"triple-t{suffix}.png"
    image = pg.image.load(path).convert_alpha()
    # Render at 40 × 60 and double each pixel without smoothing the edges.
    image = pg.transform.smoothscale(image, (40, 60))
    if pose == "check":
        image.fill("#af6d2d", (13, 10, 6, 2))
        pg.draw.line(image, "#3a1c0d", (13, 11), (18, 12), 2)
        pg.draw.lines(image, "#5d2d14", False, [(20, 8), (22, 6), (25, 7)], 2)
    elif pose == "grin":
        for x in (13, 21):
            image.fill("#d79047", (x, 10, 5, 6))
            pg.draw.lines(image, "#47210e", False, [(x, 14), (x + 2, 12), (x + 4, 14)])
        pg.draw.lines(image, "#40200f", False, [(15, 19), (17, 21), (22, 21), (24, 19)], 2)
        pg.draw.line(image, "#f5d398", (17, 20), (22, 20))
    return pg.transform.scale_by(pg.transform.flip(image, left, False), 2)


def centered(c, text, center, size=16, color=WHITE):
    """Render a tutorial label around the supplied midpoint."""
    label = font(size).render(text, True, color)
    c.screen.blit(label, label.get_rect(center=center))


class Guide:
    """Lead a workbench build from component selection to runtime results."""

    def __init__(self, app):
        """Initialize the guide's motion and prepare the first placement task."""
        self.app = app
        self.index = 0
        self.time = 0
        self.speech = SpeechCue()
        self.position = self.start = self.destination = HOME
        self.flight = 1.0
        self.dragging = self.armed = False
        self.hint = ""
        self.prepare()

    @property
    def finished(self):
        """Report when every part and its required jumpers are in place."""
        return self.index == len(STEPS)

    def prepare(self):
        """Focus the next library category, board page and placement outline."""
        app, bench = self.app, self.app.bench
        self.wire_index = None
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
        self.face_left = self.target.centerx < SHELL.centerx
        side = self.target.right + 49 if self.face_left else self.target.left - 49
        self.by_target = (side, self.target.centery + 10)

    @property
    def wiring(self):
        """Distinguish lead placement from component placement."""
        return self.wire_index is not None

    @property
    def lead(self):
        """Retrieve the two endpoints of the active jumper."""
        return self.step.leads[self.wire_index]

    @property
    def next_end(self):
        """Identify which end to highlight given the current contact selection."""
        a, b = self.lead
        return b if self.app.bench.pending == a else a

    def point(self, end):
        """Project a tutorial pin or rail hole into screen coordinates."""
        bench = self.app.bench
        return bench.camera.screen(bench.point(bench.end_hole(end)))

    def mark_pin(self):
        """Position the guide so both jumper targets remain visible."""
        # Turn between nearby contacts. Leave both rings unobstructed.
        x, y = self.point(self.next_end)
        other = next(end for end in self.lead if end != self.next_end)
        ox, oy = self.point(other)
        self.face_left = x < SHELL.centerx
        if 0 < abs(ox - x) < 112 and abs(oy - y) < 85:
            self.face_left = ox < x
        side = x + (56 if self.face_left else -56)
        if 112 <= abs(ox - x) <= 180:
            side = (x + ox) // 2
            self.face_left = x < side
        self.by_target = (side, y + 11)
        self.move_to(self.by_target)

    def move_to(self, destination, *, celebrate=False):
        """Set the guide's destination and start a jump when motion is enabled."""
        if self.app.settings["reduced_motion"]:
            return
        if self.destination == destination and not celebrate:
            return
        self.start = self.position
        self.destination = destination
        self.flight = 0

    def advance(self, seconds):
        """Update the guide's idle animation and flight between targets."""
        self.time += seconds
        if self.app.settings["reduced_motion"]:
            self.position = self.destination = HOME
            self.flight = 1
            return
        if self.wiring:
            self.move_to(self.by_target)
        elif not self.finished and self.time > 0.8:
            self.move_to(self.by_target if self.armed or self.dragging else PART)
        duration = 0.25 if self.wiring else 0.52
        self.flight = min(1, self.flight + seconds / duration)
        t = self.flight
        if self.wiring:
            t = t * t * (3 - 2 * t)
        x = self.start[0] + (self.destination[0] - self.start[0]) * t
        y = self.start[1] + (self.destination[1] - self.start[1]) * t
        if not self.wiring:
            y -= 4 * 76 * t * (1 - t)
        if self.flight == 1:
            y -= 5 * abs(sin(tau * self.time / 2.4))
        self.position = (round(x), round(y))

    def place(self):
        """Mount the requested part and begin its wiring instructions."""
        if self.finished or self.wiring:
            return
        app = self.app
        ref = app.place_part(self.step.part)
        app.board.wiring.positions[ref] = self.step.spot
        app.bench.refresh()
        self.dragging = self.armed = False
        self.hint = ""
        if self.step.leads:
            self.wire_index = 0
            self.mark_pin()
            return
        self.next_part()

    def next_part(self):
        """Advance the lesson and move the guide back toward the library or home."""
        self.index += 1
        self.prepare()
        self.move_to(HOME if self.finished else PART, celebrate=True)

    def connect(self):
        """Install this lead and highlight the next required wire or part."""
        if not self.wiring:
            return
        bench = self.app.bench
        bench.pending = None
        bench.layout.wires.add(normalized_wire(*self.lead))
        bench.refresh()
        self.hint = ""
        self.wire_index += 1
        if self.wire_index == len(self.step.leads):
            self.next_part()
            return
        self.mark_pin()

    def select_contact(self):
        """Accept either highlighted contact first and guide misplaced clicks."""
        bench = self.app.bench
        # Include the visible ring in the click target, even on scaled displays.
        pointer = pg.Vector2(bench.pointer)
        end = next((e for e in self.lead if pointer.distance_to(self.point(e)) <= 14), None)
        if end is None:
            self.hint = "I marked the next contact in gold. Put the wire there."
            return
        if bench.pending and end != bench.pending:
            self.connect()
            return
        self.hint = ""
        bench.pending = None if end == bench.pending else end
        self.mark_pin()

    def skip_step(self):
        """Complete the current placement and any outstanding leads for this part."""
        self.place()
        while self.wiring:
            self.connect()

    def finish(self):
        """Fill in all remaining tasks and return to the full board view."""
        while not self.finished:
            self.skip_step()
        app = self.app
        app.lesson = None
        app.reset_library()
        app.bench.fit_all()
        app.notice = "All eight parts are wired. Run test compares the batteries for both boards."

    def event(self, event):
        """Interpret tutorial input according to the active placement or wiring task."""
        app = self.app
        if event.type == pg.MOUSEMOTION:
            app.bench.move_pointer(event.pos)
        if event.type == pg.WINDOWFOCUSLOST or (event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE):
            self.dragging = self.armed = False
            self.hint = ""
            if self.wiring:
                app.bench.pending = None
                self.mark_pin()
        if event.type not in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP) or event.button != 1:
            return
        app.bench.move_pointer(event.pos)
        if event.type == pg.MOUSEBUTTONDOWN:
            if self.wiring and SHELL.collidepoint(event.pos):
                self.select_contact()
                return
            if self.finished or self.wiring:
                app.canvas.hit(event.pos)
                return
            if CARD.collidepoint(event.pos):
                self.dragging = True
                self.hint = ""
                self.move_to(self.by_target)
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
        self.hint = "I’d seat it in that outline. Click the board there."

    def draw(self):
        """Render the guided workbench and the instructions for the current step."""
        app, c = self.app, self.app.canvas
        c.text("Guided build", 24, 126, 20, WHITE, True)
        c.text(f"{self.index} / {len(STEPS)} complete", 1044, 127, 17, MINT)
        for i in range(len(STEPS)):
            color = MINT if i < self.index else LINE
            c.box((369 + 73 * i, 132, 64, 10), color)
        app.bench.draw(c, show_tooltip=not self.wiring)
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
        c.text("Triple T", 171, 581, 16, GOLD, True)
        if self.finished:
            c.text("All wired!", 46, 221, 16, MINT, True)
            centered(c, "8 parts · 2 boards", (129, 288))
            centered(c, "Ready to test", (129, 331), 17, GOLD)
            speaking = self.say(c, f"Both boards are powered! I’ll see whether one battery lasts {app.target:g} hours.", 625)
            c.text("Skip tutorial opens your completed circuit in the workbench.", 171, 699, 14, MINT)
            c.button((1040, 586, 185, 43), "Choose battery  >", app.guide_battery, MINT, INK)
            c.button((1040, 651, 185, 39), "Skip tutorial", self.finish)
        else:
            speaking = self.draw_wiring(c) if self.wiring else self.draw_task(c)
            c.button((1040, 651, 185, 39), "Skip tutorial", self.finish)
        if speaking:
            dim_scene(c, (24, 557, 1232, 178))
        self.draw_character(c)

    def say(self, c, words, y, color=WHITE):
        """Show Triple T's current sentence in its own reading area."""
        count = self.speech.letters(c, words, self.time)
        c.text(words[:count], 171, y, 16, color, width=838)
        return count < len(words)

    def endpoint_label(self, end):
        """Pair each rail or pin name with its physical breadboard position."""
        if end[0] == "hole":
            return RAILS[end[3]], f"Column {end[2] + 1}"
        bench = self.app.bench
        _, _, col, row = bench.end_hole(end)
        name = bench.pin_names[end].split(" · ")
        # Logic pins have a physical pin number, signal name and live level.
        signal = name[1] if len(name) > 1 else name[0]
        return f"{end[1]} · {signal}", f"Hole {ROWS[row]}{col + 1}"

    def draw_wiring(self, c):
        """Highlight both ends of the active lead and explain their connection."""
        pending = self.app.bench.pending
        centered(c, f"Wire {self.wire_index + 1} of {len(self.step.leads)}", (129, 210), 19, GOLD)
        centered(c, self.step.part, (129, 237), 14, MUTED)
        c.box((63, 303, 3, 99), LINE)
        for i, end in enumerate(self.lead):
            name, location = self.endpoint_label(end)
            active = end == self.next_end
            color = GOLD if active else MINT
            y = 265 + i * 96
            c.box((37, y, 184, 74), TILE, color if active else LINE)
            pg.draw.circle(c.screen, color, (64, y + 37), 14)
            centered(c, str(i + 1), (64, y + 37), 16, INK)
            c.text(name, 88, y + 14, 16, color, width=130)
            c.text(location, 88, y + 40, 14, WHITE)
            point = self.point(end)
            radius = 10
            if active and not self.app.settings["reduced_motion"]:
                radius += round(1 + sin(self.time * 5))
            pg.draw.circle(c.screen, INK, point, radius + 2, 6)
            pg.draw.circle(c.screen, color, point, radius, 3)
            if end == pending:
                pg.draw.circle(c.screen, MINT, point, 5)
        c.button((44, 467, 171, 38), "Skip wiring", self.skip_step)
        name, location = self.endpoint_label(self.next_end)
        action = "Finish the wire at" if pending else "Start the wire at"
        c.text(f"{action} {name}  ·  {location}", 171, 620, 19)
        speaking = self.say(c, self.hint or wire_tip(self.lead), 662, RED if self.hint else MUTED)
        c.text("Click the two rings in either order. Esc cancels the first click.", 171, 699, 14, MINT)
        c.button((1040, 586, 185, 43), "Skip wire", self.connect)
        return speaking

    def draw_task(self, c):
        """Show the part to pick and its destination on the breadboard."""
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
        task = f"Drag the {self.step.part} to the glowing outline."
        c.text(task, 171, 620, 19)
        speaking = self.say(c, self.hint or self.step.tip, 662, RED if self.hint else MUTED)
        c.button((1040, 586, 185, 43), "Skip step", self.skip_step)
        c.text("Skip step places this part and connects its wires for you.", 171, 699, 14, MINT)
        return speaking

    def draw_character(self, c):
        """Choose the guide's pose and facing direction for the current action."""
        pose = "point"
        if self.destination == HOME:
            pose = "wave"
        if self.flight < 1 and not self.wiring and not self.app.settings["reduced_motion"]:
            pose = "jump"
        elif self.finished:
            pose = "grin"
        elif self.hint:
            pose = "check"
        facing_left = self.destination == PART or (self.destination == self.by_target and self.face_left)
        pic = sprite(pose, facing_left)
        c.screen.blit(pic, pic.get_rect(center=self.position))
