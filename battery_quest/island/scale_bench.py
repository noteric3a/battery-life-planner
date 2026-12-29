"""Diagnose two freight scale copies without changing the original bridge."""

from functools import cache, partial

import pygame as pg

from battery_quest.common.console import INK, MINT, RED, TILE, WHITE
from battery_quest.island import island_board as board
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SUN, center
from battery_quest.island.island_choices import MODIFIERS
from battery_quest.island.scale_circuit import LINKS, MAX_CARGO_V, MIN_CARGO_V, ScaleCircuit, ScaleReadings, cargo_in_range


DOCK_NAMES = ("A", "B")
POST_NAMES = ("Tap L", "Tap R", "0 V", "Spare")
LAYOUTS = ((0, 1, 2, 3), (3, 1, 0, 2))
POST_COLUMNS = (158, 337, 515, 693)
BOARD = pg.Rect(30, 166, 802, 360)
CABINET = pg.Rect(62, 197, 738, 289)
TRAY = pg.Rect(336, 230, 192, 76)
BACK = pg.Rect(1065, 20, 185, 46)
DOCKS = (pg.Rect(856, 120, 192, 45), pg.Rect(1058, 120, 192, 45))
EMPTY = pg.Rect(61, 548, 167, 49)
CARGO = pg.Rect(246, 548, 168, 49)
RED_PROBE = pg.Rect(61, 616, 167, 48)
BLACK_PROBE = pg.Rect(246, 616, 168, 48)
CLEAR = pg.Rect(61, 684, 167, 48)
PRIMARY = pg.Rect(975, 674, 275, 53)
CHOOSE = (pg.Rect(872, 584, 185, 50), pg.Rect(1062, 584, 185, 50))
REPLACEMENTS = tuple(pg.Rect(853 + 134 * index, 575, 129, 51) for index in range(len(LINKS)))
KEYS = {
    pg.K_ESCAPE: BACK, pg.K_RETURN: PRIMARY, pg.K_KP_ENTER: PRIMARY,
    pg.K_e: EMPTY, pg.K_t: CARGO, pg.K_r: RED_PROBE, pg.K_b: BLACK_PROBE, pg.K_c: CLEAR,
}
PHASE_KEYS = {
    "measure": {pg.K_1: DOCKS[0], pg.K_2: DOCKS[1], pg.K_7: CHOOSE[0], pg.K_8: CHOOSE[1]},
    "repair": dict(zip((pg.K_4, pg.K_5, pg.K_6), REPLACEMENTS, strict=True)),
    "passed": {},
}
MOVE_TIME = .28
PANEL = "#133a52"


@cache
def cabinet_board():
    """Reuse the breadboard shell at the fixed size of the covered service board."""
    return pg.transform.smoothscale(board.plastic(), BOARD.size)


def volts(value):
    if value is None:
        return "OPEN"
    return f"{0 if abs(value) < .005 else value:.2f} V"


def crate(c, y):
    """Paint the same cargo silhouette at rest and during placement."""
    c.box((415, y, 38, 34), "#653b22")
    c.box((418, y + 3, 32, 28), "#cc8d4b")
    for x in (422, 441):
        c.box((x, y + 4, 5, 26), "#eed18c")


class ScaleBench:
    """Run an optional two-order investigation on electrically independent copies."""

    def __init__(self, game):
        self.game = game
        self.scale = ScaleCircuit(game.circuit)
        self.job = 0
        self.begin()

    def begin(self):
        reference = self.scale.reference_dock ^ self.job
        broken = LINKS[self.job + 1]
        self.benches = tuple(ScaleReadings(self.scale, LINKS[0] if i == reference else broken) for i in range(2))
        self.index = self.tip = self.focus = 0
        self.phase = "measure"
        self.replacement = None
        self.receipt = None
        self.feedback = ""
        self.cargo_move = None
        self.game.c.targets.clear()

    @property
    def bench(self):
        return self.benches[self.index]

    def post_rect(self, post):
        column = LAYOUTS[self.job].index(post)
        return pg.Rect(POST_COLUMNS[column] - 73, 387, 146, 75)

    def select(self, dock):
        self.index = dock
        self.feedback = ""

    def set_load(self, loaded):
        if self.bench.loaded != loaded:
            self.cargo_move = self.index, self.game.c.animation_time
            self.bench.loaded = loaded
            self.feedback = ""

    def pick_probe(self, tip):
        self.tip = tip

    def seat(self, post):
        self.focus = post
        self.bench.tips[self.tip] = post
        self.tip = 1 - self.tip
        self.feedback = ""

    def clear(self):
        self.bench.tips[:] = None, None
        self.tip = 0
        self.feedback = ""

    def log(self):
        if None in self.bench.tips:
            self.feedback = "Place both probes."
        elif self.bench.tips[0] == self.bench.tips[1]:
            self.feedback = "Both tips are on the same post."
        elif not self.bench.log():
            self.feedback = "OPEN. Try a connected post."
        elif self.bench.difference(self.bench.loaded) is None:
            self.feedback = "One tap saved. Measure the other to 0 V."
        else:
            self.feedback = "Voltage difference saved."

    def choose(self, dock):
        values = tuple(bench.difference(True) for bench in self.benches)
        if None in values or sum(cargo_in_range(value) for value in values) != 1:
            tested = any(bench.logged for bench in self.benches)
            self.feedback = "Which test could tell the scales apart?" if tested else "Log a reading first."
        elif cargo_in_range(values[dock]):
            self.feedback = f"Dock {DOCK_NAMES[dock]} meets the cargo target."
        else:
            self.select(dock)
            self.phase = "repair"
            self.game.c.targets.clear()

    def replace(self, link):
        if link == self.replacement:
            return
        self.replacement = link
        self.receipt = None
        self.bench.install(link)
        self.feedback = ""

    def retest(self):
        if self.replacement is None:
            self.feedback = "Choose a replacement link first."
            return
        self.receipt = tuple(self.bench.value(loaded, 0, 1) for loaded in (False, True))
        if self.bench.passes:
            self.phase = "passed"
            self.feedback = "Passed the empty and cargo checks."
            self.game.c.targets.clear()
        else:
            self.feedback = "Still outside the cargo target."

    def onward(self):
        if self.job == len(LAYOUTS) - 1:
            self.game.back()
        else:
            self.job += 1
            self.begin()

    def event(self, event):
        c = self.game.c
        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1 and getattr(event, "clicks", 1) == 1:
            c.hit(event.pos)
        elif (event.type == pg.KEYDOWN and not getattr(event, "repeat", False)
              and not getattr(event, "mod", 0) & MODIFIERS):
            if event.key in (pg.K_LEFT, pg.K_RIGHT):
                order = LAYOUTS[self.job]
                step = -1 if event.key == pg.K_LEFT else 1
                self.focus = order[(order.index(self.focus) + step) % len(order)]
            elif event.key == pg.K_SPACE:
                c.hit(self.post_rect(self.focus).center)
            elif button := KEYS.get(event.key) or PHASE_KEYS[self.phase].get(event.key):
                c.hit(button.center)

    def button(self, rect, caption, action, *, active=False, picture=None):
        c = self.game.c
        c.game_button(rect, caption, action, MINT if active else TILE, INK if active else WHITE,
                      muted=action is None, picture=picture)
        if action is None:
            c.targets.pop()

    def draw(self):
        c = self.game.c
        c.targets.clear()
        c.screen.fill(DEEP)
        c.text("Scale bench", 30, 21, 29, WHITE, True)
        c.text(f"Work order {self.job + 1} / {len(LAYOUTS)}", 32, 61, 20, FOAM)
        self.button(BACK, "Back [Esc]", self.game.back, picture="back")
        if self.job == 0:
            c.text("Find and repair the scale that fails the cargo check.", 30, 95, 21, WHITE)
        for dock, rect in enumerate(DOCKS):
            action = partial(self.select, dock) if self.phase == "measure" else None
            self.button(rect, f"Dock {DOCK_NAMES[dock]} [{dock + 1}]", action, active=self.index == dock)
        self.draw_bench()
        self.draw_meter()
        self.draw_actions()
        if self.receipt is not None:
            self.draw_receipt()

    def draw_scale(self):
        c = self.game.c
        c.box(TRAY, "#1b3b4b", "#96a8a5")
        base = 286 if self.bench.loaded else 282
        c.box((349, base, 166, 8), "#9caeb2")
        c.box((370, base + 8, 124, 7), "#567181")
        progress = 1
        if not c.reduced_motion and self.cargo_move and self.cargo_move[0] == self.index:
            elapsed = c.animation_time - self.cargo_move[1]
            progress = max(0, min(1, elapsed / MOVE_TIME))
        if self.bench.loaded or progress < 1:
            lift = 1 - progress if self.bench.loaded else progress
            clip = c.screen.get_clip()
            c.screen.set_clip(clip.clip(TRAY.inflate(-2, -2)))
            crate(c, base - 34 - round(lift * 58))
            c.screen.set_clip(clip)

    def draw_bench(self):
        c = self.game.c
        screen = c.screen
        screen.blit(cabinet_board(), BOARD)
        c.box(CABINET, "#101f2e", "#87a2ad")
        paint = "#324c69" if self.job == 0 else "#34594f"
        c.box(CABINET.inflate(-16, -16), paint, "#7892a2")
        for x in (CABINET.left + 19, CABINET.right - 19):
            for y in (CABINET.top + 19, CABINET.bottom - 19):
                pg.draw.circle(screen, "#aebfb8", (x, y), 5)
                pg.draw.line(screen, "#34454c", (x - 3, y), (x + 3, y), 2)
        c.text(f"DOCK {DOCK_NAMES[self.index]}", 91, 218, 24, WHITE, True)
        self.draw_scale()
        for post, name in enumerate(POST_NAMES):
            rect = self.post_rect(post)
            x, y = rect.centerx, rect.bottom - 27
            c.box(rect, "#173246", FOAM if post == self.focus else "#6b8291")
            center(c, name, (x, rect.top + 18), 21, WHITE)
            connected = post in self.bench.tips
            pg.draw.circle(screen, SUN if connected else "#8fbbc0", (x, y), 13, 3)
            pg.draw.circle(screen, "#071626", (x, y), 8)
            for probe, (offset, sign, color) in enumerate(((-25, "+", "#ce555c"), (25, "−", "#18232b"))):
                if self.bench.tips[probe] == post:
                    pg.draw.circle(screen, color, (x + offset, y), 13)
                    center(c, sign, (x + offset, y), 19, WHITE)
            c.targets.append((rect, partial(self.seat, post)))
        self.button(EMPTY, "Empty [E]", partial(self.set_load, False), active=not self.bench.loaded)
        self.button(CARGO, "Cargo [T]", partial(self.set_load, True), active=self.bench.loaded)
        self.button(RED_PROBE, "Red + [R]", partial(self.pick_probe, 0), active=self.tip == 0)
        self.button(BLACK_PROBE, "Black − [B]", partial(self.pick_probe, 1), active=self.tip == 1)
        self.button(CLEAR, "Clear [C]", self.clear)
        c.text("Left / Right", 248, 695, 19, FOAM)
        c.text("Choose post", 370, 695, 19, WHITE)
        c.text("Space", 510, 695, 19, FOAM)
        c.text("Place probe", 579, 695, 19, WHITE)

    def draw_meter(self):
        c = self.game.c
        c.box((853, 179, 397, 162), PANEL, EDGE)
        c.text("Red minus black", 872, 187, 18, FOAM)
        c.box((871, 211, 361, 52), DEEP, "#729d99")
        value = "— V" if None in self.bench.tips else volts(self.bench.reading)
        center(c, value, (1051, 238), 30, MINT, True)
        for probe, tip in enumerate(self.bench.tips):
            name = POST_NAMES[tip] if tip is not None else "—"
            color, caption = (RED, "Red +") if probe == 0 else (FOAM, "Black −")
            c.text(f"{caption}   {name}", 874, 267 + probe * 30, 19, color)
        c.box((853, 359, 397, 193), PANEL, EDGE)
        c.text("Volts apart", 870, 370, 20, WHITE, True)
        if self.phase != "measure":
            c.text("Before repair", 1113, 371, 18, FOAM)
        for caption, x in zip(("Dock", "Empty", "Cargo"), (929, 1055, 1181), strict=True):
            center(c, caption, (x, 412), 19, FOAM)
        for dock, bench in enumerate(self.benches):
            y = 450 + 37 * dock
            center(c, DOCK_NAMES[dock], (929, y), 20, SUN)
            for loaded, x in ((False, 1055), (True, 1181)):
                value = bench.difference(loaded)
                center(c, "—" if value is None else volts(abs(value)), (x, y), 20, WHITE)
        c.text(f"Cargo target {MIN_CARGO_V:.2f}–{MAX_CARGO_V:.2f} V apart", 869, 523, 18, FOAM)

    def draw_actions(self):
        if self.phase == "measure":
            for dock, rect in enumerate(CHOOSE):
                self.button(rect, f"Diagnose {DOCK_NAMES[dock]} [{dock + 7}]", partial(self.choose, dock))
            self.button(PRIMARY, "Log reading [Enter]", self.log, active=True)
        elif self.phase == "repair":
            for index, (link, rect) in enumerate(zip(LINKS, REPLACEMENTS, strict=True)):
                self.button(rect, f"{link} [{index + 4}]", partial(self.replace, link), active=link == self.replacement)
            self.button(PRIMARY, "Test scale [Enter]", self.retest, active=True)
        else:
            caption = "Next order [Enter]" if self.job == 0 else "Back to result [Enter]"
            self.button(PRIMARY, caption, self.onward, active=True)
        self.game.c.text(self.feedback, 855, 640, 18, SUN, width=395)

    def draw_receipt(self):
        c = self.game.c
        c.box((440, 548, 392, 128), PANEL, EDGE)
        c.text("Test receipt", 455, 560, 20, WHITE, True)
        c.text("Volts apart", 705, 561, 18, FOAM)
        for caption, x, value in zip(("Empty", "Cargo"), (540, 732), self.receipt, strict=True):
            center(c, caption, (x, 604), 20, FOAM)
            center(c, volts(None if value is None else abs(value)), (x, 640), 23, WHITE, True)
