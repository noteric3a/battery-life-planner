"""A playable guided build. Manual placement and skips use the same wiring recipe."""

from dataclasses import dataclass
from functools import lru_cache
from math import sin, tau

import pygame as pg

from battery_quest.common.console import BG, GOLD, INK, LINE, MINT, MUTED, PANEL, RED, TILE, WHITE, font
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
from battery_quest.workbench.bench_motion import crosshair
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

GUIDED = pg.Rect(112, 56, 1056, 521)
CARD = pg.Rect(16, 591, 207, 146)
LIST = pg.Rect(979, 8, 195, 37)
SKIP_WIRING = pg.Rect(16, 699, 207, 38)
CONTACTS = (pg.Rect(16, 591, 207, 48), pg.Rect(16, 643, 207, 48))
OPEN_BENCH = pg.Rect(1040, 651, 205, 39)
CHOOSE_PACK = pg.Rect(1040, 586, 205, 43)
HOME = (267, 682)
PART = (267, 642)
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


@lru_cache(maxsize=6)
def sprite(pose, left):
    """Load the requested pose, orient it toward the target and double its size."""
    suffix = {"wave": "", "point": "-point", "jump": "-jump"}[pose]
    path = ASSETS / f"triple-t{suffix}.png"
    image = pg.image.load(path).convert_alpha()
    # Render at 40 × 60 and double each pixel without smoothing the edges.
    image = pg.transform.smoothscale(image, (40, 60))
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
        app.bench.camera.frame = GUIDED
        self.show_list = False
        self.list_time = self.miss_time = -1
        self.index = 0
        self.time = 0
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
        bench.cursor.clear()
        self.wire_index = None
        self.dragging = self.armed = False
        self.time = 0
        self.hint = ""
        if self.finished:
            bench.fit_all()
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
        corner = bench.camera.screen(self.target.topleft)
        far = bench.camera.screen(self.target.bottomright)
        self.target = pg.Rect(corner, (far[0] - corner[0], far[1] - corner[1]))
        self.face_left = self.target.centerx < GUIDED.centerx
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
        self.face_left = x < GUIDED.centerx
        if 0 < abs(ox - x) < 112 and abs(oy - y) < 85:
            self.face_left = ox < x
        side = x + (56 if self.face_left else -56)
        if 112 <= abs(ox - x) <= 180:
            side = (x + ox) // 2
            self.face_left = x < side
        # Give neighboring pins and the printed legend the same clearance as the two rings.
        bench = self.app.bench
        obstacles = []
        for ref, spot in bench.layout.positions.items():
            if spot[0] == bench.page:
                body = bench.rect(ref)
                a, b = bench.camera.screen(body.topleft), bench.camera.screen(body.bottomright)
                obstacles.append(pg.Rect(a, (b[0] - a[0], b[1] - a[1])).inflate(6, 6))
        for point in ((x, y), (ox, oy)):
            obstacles.append(pg.Rect(point, (1, 1)).inflate(32, 32))
        room = pg.Rect(8, 54, 1190, 524)
        options = [(side, y + 11)]
        for sign in (1 if self.face_left else -1, -1 if self.face_left else 1):
            for dx in (60, 90, 123, 154, 196):
                for dy in (11, -94, 104):
                    options.append((x + sign * dx, max(122, min(510, y + dy))))
        options += [(55, max(122, min(510, y))), (1154, max(122, min(510, y)))]
        for pos in options:
            sprite_area = pg.Rect(0, 0, 80, 130)
            sprite_area.center = pos
            if room.contains(sprite_area) and sprite_area.collidelist(obstacles) == -1:
                self.by_target = pos
                self.face_left = x < pos[0]
                break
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
            lift = 76 + .45 * abs(self.start[1] - self.destination[1])
            y = max(70, y - 4 * lift * t * (1 - t))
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
        bench.cursor.clear()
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
            self.miss_time = self.app.canvas.animation_time
            return
        self.pick(end)

    def pick(self, end):
        """The numbered cards and the two rings operate the same jumper."""
        bench = self.app.bench
        if bench.pending and end != bench.pending:
            self.connect()
            return
        self.hint = ""
        bench.pending = None if end == bench.pending else end
        self.mark_pin()

    def key(self, event):
        """Practice choosing both contacts before wiring in the open Sandbox."""
        app, key = self.app, event.key
        b, c = app.bench, app.canvas
        mod = getattr(event, "mod", 0)
        if (self.dragging or getattr(event, "repeat", False) or mod & (pg.KMOD_ALT | pg.KMOD_GUI | pg.KMOD_CTRL)
                or mod & pg.KMOD_SHIFT and key != pg.K_TAB):
            return
        enter = key in (pg.K_RETURN, pg.K_KP_ENTER)
        if key == pg.K_b:
            c.press(LIST.center)
            self.toggle_list()
        elif self.show_list:
            return
        elif self.finished:
            if enter:
                c.press(OPEN_BENCH.center)
                self.finish()
            elif key == pg.K_t:
                c.press(CHOOSE_PACK.center)
                app.guide_battery()
        elif not self.wiring:
            if enter and self.armed:
                c.press(self.target.center)
                self.place()
            elif enter:
                c.press(CARD.center)
                self.armed = True
                self.move_to(self.by_target)
                self.hint = "Press Enter to place the part on the glowing outline."
        elif key == pg.K_w:
            if b.cursor.target:
                b.cursor.clear()
            else:
                b.cursor.aim(b, self.next_end)
        elif key in (pg.K_TAB, pg.K_LEFT, pg.K_RIGHT, pg.K_UP, pg.K_DOWN):
            end = self.next_end
            if b.cursor.target:
                end = self.lead[1 - self.lead.index(b.cursor.target)]
            b.cursor.aim(b, end)
        elif enter or key in (pg.K_1, pg.K_2, pg.K_KP1, pg.K_KP2):
            end = (b.cursor.target or self.next_end) if enter else self.lead[int(key in (pg.K_2, pg.K_KP2))]
            b.cursor.aim(b, end)
            c.press(CONTACTS[self.lead.index(end)].center)
            self.pick(end)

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
        app.bench.camera.frame = SHELL
        app.reset_library()
        app.bench.fit_all()
        app.notice = "All eight parts are wired. Run test compares the batteries for both boards."

    def event(self, event):
        """Interpret tutorial input according to the active placement or wiring task."""
        app = self.app
        if self.show_list and (event.type in (pg.MOUSEBUTTONDOWN, pg.WINDOWFOCUSLOST)
                               or (event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE)):
            self.show_list = False
            app.canvas.targets.clear()
            return
        if event.type == pg.KEYDOWN and event.key != pg.K_ESCAPE:
            self.key(event)
            return
        if self.show_list:
            return
        if event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN) and GUIDED.collidepoint(event.pos):
            app.bench.cursor.clear()
        if event.type == pg.MOUSEMOTION:
            app.bench.move_pointer(event.pos)
        if event.type == pg.WINDOWFOCUSLOST or (event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE):
            app.bench.cursor.clear()
            self.dragging = self.armed = False
            self.hint = ""
            if self.wiring:
                app.bench.pending = None
                self.mark_pin()
        if event.type not in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP) or event.button != 1:
            return
        app.bench.move_pointer(event.pos)
        if event.type == pg.MOUSEBUTTONDOWN:
            if self.wiring:
                for i, card in enumerate(CONTACTS):
                    if card.collidepoint(event.pos):
                        app.bench.cursor.clear()
                        app.canvas.press(event.pos)
                        self.pick(self.lead[i])
                        return
            if self.wiring and GUIDED.collidepoint(event.pos):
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
            if GUIDED.collidepoint(event.pos):
                self.hint = "Click the glowing outline." if self.armed else "Choose the part below the board first."
                self.miss_time = app.canvas.animation_time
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
        self.hint = "Click the glowing outline to seat the part."

    def toggle_list(self):
        """Keep the next step visible while the full build list is tucked away."""
        self.show_list = not self.show_list
        self.list_time = self.app.canvas.animation_time
        self.app.canvas.targets.clear()

    def draw_list(self, c):
        panel = pg.Rect(LIST.right - 258, LIST.bottom + 6, 258, 302)
        clip = c.screen.get_clip()
        phase = 1 if c.reduced_motion else min(1, (c.animation_time - self.list_time) / .15)
        height = round(panel.h * (1 - (1 - phase) ** 3))
        c.screen.set_clip((panel.x, panel.y, panel.w, height))
        c.box(panel, PANEL, MINT)
        for i, step in enumerate(STEPS):
            y = panel.y + 15 + 36 * i
            color = MINT if i < self.index else MUTED
            if i == self.index:
                c.box((panel.x + 6, y - 6, 246, 30), TILE, GOLD)
                color = GOLD
            c.text(f"{i + 1:02}", panel.x + 16, y, 15, color)
            c.text(step.category, panel.x + 52, y, 16, color)
            if i < self.index:
                x = panel.right - 41
                pg.draw.lines(c.screen, MINT, False, [(x, y + 9), (x + 6, y + 14), (x + 15, y + 3)], 3)
        c.screen.set_clip(clip)

    def draw(self):
        """Give the highlighted part and its sockets most of the window."""
        app, c = self.app, self.app.canvas
        c.screen.fill(BG)
        c.box((0, 0, 1280, 50), "#1f3952")
        c.text("Guided build", 20, 16, 18, WHITE, True)
        c.text(f"{self.index} / {len(STEPS)}", 269, 14, 18, MINT)
        for i in range(len(STEPS)):
            c.box((346 + 40 * i, 18, 34, 12), MINT if i < self.index else LINE)
        stage = "Ready to test" if self.finished else f"Board {self.step.spot[0]+1}   /   {self.step.category}"
        c.text(stage, 699, 15, 16, GOLD)
        c.button(LIST, "Build list [B]", self.toggle_list, picture="tasks",
                 fold=-1 if self.show_list else 1, active=self.show_list)
        app.bench.draw(c, show_tooltip=False)
        c.box((8, 584, 1264, 162), PANEL, LINE)
        c.text("Triple T", 322, 600, 16, GOLD, True)
        self.draw_character(c)
        if self.finished:
            c.box(CARD, TILE, MINT)
            centered(c, "All wired!", (120, 638), 19, MINT)
            centered(c, "8 parts · 2 boards", (120, 676))
            self.explain(c, f"Can one battery run both boards for {app.target:g} hours?",
                         "Choose a battery, run the simulation and see which parts use the most energy.",
                         "Open workbench keeps the whole circuit and the default battery.")
            c.button(CHOOSE_PACK, "Choose battery [T]", app.guide_battery, MINT, INK, picture="battery")
        elif self.wiring:
            self.draw_wiring(c)
        else:
            self.draw_task(c)
        label = "Workbench [Enter]" if self.finished else "Skip tutorial"
        c.button(OPEN_BENCH, label, self.finish)
        if self.show_list:
            self.draw_list(c)

    def explain(self, c, action, detail, help_text):
        c.text(action, 322, 627, 18, WHITE, width=700)
        words = detail.split()
        for y in (657, 678):
            line = ""
            while words and font(15).size(line + words[0])[0] < 695:
                line += words.pop(0) + " "
            c.text(line, 322, y, 15, RED if self.wiring and self.hint else MUTED)
        c.text(help_text, 322, 710, 14, MINT, width=700)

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
        cursor = self.app.bench.cursor
        count = f"Wire {self.wire_index + 1} of {len(self.step.leads)}"
        c.text(f"{self.step.part}   /   {count}", 508, 597, 16, MINT)
        for i, end in enumerate(self.lead):
            name, location = self.endpoint_label(end)
            active = end == self.next_end
            color = GOLD if active else MINT
            card = CONTACTS[i]
            face = c.button_face(card)
            y = face.y
            c.box(card.move(0, 3), INK)
            c.box(face, TILE, color if active or cursor.target == end or card.collidepoint(self.app.bench.pointer) else LINE)
            pg.draw.circle(c.screen, color, (40, y + 24), 13)
            centered(c, str(i + 1), (40, y + 24), 16, INK)
            c.text(name, 62, y + 3, 15, color, width=154)
            c.text(location, 62, y + 24, 14, WHITE)
            point = self.point(end)
            radius = 12
            if active and not c.reduced_motion:
                radius += round(1 + sin(self.time * 5))
                radius += round(5 * max(0, 1 - (c.animation_time - self.miss_time) / .25))
            pg.draw.circle(c.screen, INK, point, radius + 2, 6)
            pg.draw.circle(c.screen, color, point, radius, 3)
            if end == pending:
                pg.draw.circle(c.screen, MINT, point, 5)
            if end == cursor.target:
                crosshair(c, point, 17, WHITE, cursor.changed)
        c.button(SKIP_WIRING, "Skip rest of wiring", self.skip_step)
        name, location = self.endpoint_label(self.next_end)
        action = "Finish the wire at" if pending else "Start the wire at"
        help_text = "Click the rings or press 1 and 2 in either order. W aims at a ring. Esc cancels."
        if pending and cursor.target == pending:
            help_text = "Press Tab to aim at the other ring, then Enter to connect. Esc cancels."
        elif cursor.target:
            help_text = "Tab switches rings. Enter picks the ring with white corners. Esc cancels."
        self.explain(c, f"{action} {name}  ·  {location}", self.hint or wire_tip(self.lead), help_text)
        c.button((1040, 586, 205, 43), "Skip wire", self.connect)

    def draw_task(self, c):
        """Show the part to pick and its destination on the breadboard."""
        part = self.profile
        c.box(CARD, TILE, MINT if self.armed or self.dragging else GOLD)
        image = profile_image(part, True)[0]
        bounds = image.get_rect().fit(pg.Rect(0, 0, 166, 62))
        scale = pg.transform.scale if bounds.w > image.get_width() else pg.transform.smoothscale
        icon = scale(image, bounds.size)
        c.screen.blit(icon, icon.get_rect(center=(120, 634)))
        centered(c, self.step.part, (120, 684), 14)
        centered(c, "Enter to place" if self.armed else "Click, drag or Enter", (120, 713), 16, GOLD)
        rating = f"{part.active_ma:g} mA  /  {part.rail_v:g} V" if part.rail_v else f"{part.ohms:,.0f} Ω"
        c.text(rating, 508, 597, 16, MINT)
        ghost = pg.transform.scale(image, self.target.size)
        ghost.set_alpha(110)
        c.screen.blit(ghost, self.target)
        edge = self.target.inflate(10, 10)
        pulse = 0 if c.reduced_motion else round(1 + sin(self.time * 5))
        pg.draw.rect(c.screen, "#114f55", edge.inflate(4, 4), 4 + pulse, border_radius=5)
        pg.draw.rect(c.screen, MINT, edge, 2 + pulse, border_radius=4)
        if self.dragging:
            ghost.set_alpha(215)
            c.screen.blit(ghost, ghost.get_rect(center=self.app.bench.pointer))
        task = self.hint or f"Drag the {self.step.part} to the glowing outline."
        self.explain(c, task, self.step.tip, "Click the part and its outline, or press Enter to pick up, then Enter to place.")
        c.button((1040, 586, 205, 43), "Skip step", self.skip_step)

    def draw_character(self, c):
        """Choose the guide's pose and facing direction for the current action."""
        pose = "point"
        if self.destination == HOME:
            pose = "wave"
        if self.flight < 1 and not self.wiring and not self.app.settings["reduced_motion"]:
            pose = "jump"
        facing_left = self.destination == PART or (self.destination == self.by_target and self.face_left)
        pic = sprite(pose, facing_left)
        c.screen.blit(pic, pic.get_rect(center=self.position))
