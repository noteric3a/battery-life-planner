"""Signal Island. A standalone breadboarding campaign inside the planner's game loop."""

import json
from functools import partial
from pathlib import Path

import pygame as pg

import island_board as board
from console import GOLD, INK, MINT, MUTED, RED, TILE, WHITE, palette
from island_art import (
    DEEP,
    EDGE,
    FOAM,
    SEA,
    STOPS,
    SUN,
    center,
    finn,
    schematic,
    stars,
    trail,
    wrap,
)
from island_circuit import Circuit, pin_holes, score
from island_guide import Example, draw_datasheet, draw_lesson
from island_levels import LESSONS
from wiring import normalized_wire, strip


def chapter(i):
    if not i:
        return "Tutorial"
    if i <= 6:
        return "01   /   Pier basics"
    if i <= 14:
        return "02   /   Logic Lagoon"
    if i <= 17:
        return "03   /   Chip Cove"
    return "04   /   Memory Point"


def progress(path):
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    result = {}
    for i in range(len(LESSONS)):
        value = data.get(str(i))
        if type(value) not in (float, int) or value not in ((0,) if i == 0 else (1, 1.5, 2, 2.5, 3)):
            break
        result[i] = value
    return result


class Campaign:
    def __init__(self, canvas, output_dir, home):
        self.c = canvas
        self.path = Path(output_dir) / "signal-island.json"
        self.home = home
        self.best = progress(self.path)
        self.save_error = ""
        self.time = 0
        self.jump_until = 0
        self.pointer = (-1, -1)
        self.ink = "Auto"
        self.number = None
        self.show_map()

    @property
    def current(self):
        return min(len(self.best), len(LESSONS) - 1)

    @property
    def now(self):
        return 0 if self.c.reduced_motion else self.time

    def show_map(self):
        self.reset_tools()
        self.mode = "map"
        self.focus = self.current
        self.c.targets.clear()

    def choose(self, i):
        self.focus = i
        if i > self.current:
            return
        if i == self.number and not self.won:
            self.mode = "play"
            self.c.targets.clear()
            return
        self.begin(i)
        if i not in self.best:
            self.teach()

    def begin(self, i):
        self.c.targets.clear()
        self.number = i
        self.level = LESSONS[i]
        self.mode = "play"
        self.won = False
        self.installing = i == 0
        self.switch_open = False
        count = len(self.level.modules)
        self.slots = [1, 6, 2][:count] if count <= 3 else list(range(count))
        self.wires = {}
        self.pages = 1
        self.page = 0
        self.hints = 0
        self.shown_hint = 0
        self.bits = dict.fromkeys(self.level.inputs.split(), 0)
        self.past = []
        self.future = []
        self.reset_tools()
        self.update()
        self.jump_until = self.time + 0.7

    def teach(self):
        self.example = Example(self.level)
        self.mode = "lesson"
        self.c.targets.clear()

    def datasheet(self):
        modules = self.level.modules
        self.sheet_module = next(
            (m for m in modules if m.op in ("MASK", "COPY") or m.pins[0] == "D0"),
            next(m for m in modules if m.op),
        )
        self.sheet_return = self.mode
        self.mode = "sheet"
        self.c.targets.clear()

    def reset_tools(self):
        self.start = self.selected = self.moving = None
        self.drag = None
        self.message = ""
        self.alert = False

    def update(self):
        self.pins = pin_holes(self.level, self.slots)
        self.circuit = Circuit(self.level, self.pins, self.wires)

    def snapshot(self):
        return self.wires.copy(), self.slots.copy(), self.pages, self.page

    def record(self):
        self.past.append(self.snapshot())
        self.future.clear()

    def history(self, redo=False):
        src, dst = (self.future, self.past) if redo else (self.past, self.future)
        self.reset_tools()
        if not src:
            self.message = "No more changes in that direction."
            return
        dst.append(self.snapshot())
        self.wires, self.slots, self.pages, self.page = src.pop()
        self.update()

    def set_page(self, page):
        self.alert = False
        if page == self.pages:
            self.record()
            self.pages += 1
        self.page = page
        self.drag = self.selected = None
        self.message = (
            "The extra board has independent rails. Wire between boards using the arrows." if page else ""
        )

    def pick_color(self, color):
        if not self.selected:
            self.ink = color
            return
        if self.wires[self.selected] != color:
            self.record()
            self.wires[self.selected] = color

    def remove(self, wire):
        if wire in self.wires:
            self.record()
            del self.wires[wire]
            self.reset_tools()
            self.update()

    def connect(self, h):
        self.selected = None
        self.message = ""
        self.alert = False
        if self.start is None:
            self.start = h
            return
        start, self.start = self.start, None
        if start == h:
            return
        w = normalized_wire(start, h)
        if w in self.wires:
            self.selected = w
            return
        self.record()
        self.wires[w] = self.ink
        self.update()
        if strip(start) == strip(h):
            self.message = "These holes share a strip already. Undo to save a jumper."
        if self.circuit.error.startswith("Short"):
            self.message = self.circuit.error
            self.alert = True

    def relocate(self, slot):
        if self.moving is None:
            return
        if slot in self.slots:
            self.reset_tools()
            return
        self.record()
        self.slots[self.moving] = slot
        self.reset_tools()
        self.update()
        self.message = "Module moved. Jumpers stay in their original holes."

    def tutorial_targets(self):
        if self.installing or self.number or not self.circuit.error:
            return set()
        target = (
            "+" if self.start is None or self.circuit.net(self.start) != self.circuit.nodes["+"] else "L"
        )
        return {strip(self.pins[target])}

    def speech(self):
        if self.installing:
            return "I'm Finn! A storm cut power to the lighthouse. First, click any green slot to plug in our dock lamp. Its return is already connected."
        if self.shown_hint:
            return self.level.hints[self.shown_hint - 1]
        if self.number:
            return self.level.dialogue
        if not self.circuit.error:
            return "The lamp is on! The top rail runs sideways. Each numbered strip links five holes vertically. Click Check circuit to finish."
        if self.start:
            if self.circuit.net(self.start) == self.circuit.nodes["+"]:
                return "Now click L or a hole in its gold strip. The other lamp lead is already grounded. The center gap separates the two banks."
            if self.circuit.net(self.start) == self.circuit.nodes["L"]:
                return "Starting at the lamp works too! Click any gold ring on the top red rail to finish the wire."
            return "Start on the top red rail. Press Esc to cancel this end, then try a gold ring."
        if self.wires:
            return "That didn't reach L. Right-click the wire to remove it, or click Undo. Start on the top red rail."
        return "The red rail runs sideways. Click any gold ring on it to start your first wire. Pick a color below the board if you like."

    def review(self, direction):
        self.shown_hint = (self.shown_hint + direction) % (self.hints + 1)

    def hint(self):
        self.hints = min(2, self.hints + 1)
        self.shown_hint = self.hints
        self.jump_until = self.time + 0.7
        self.message = ""
        self.alert = False

    @property
    def rating(self):
        return score(len(self.wires), self.level.par, self.hints) if self.number else 0

    @property
    def live(self):
        if not self.circuit.rows:
            return None
        return self.circuit.rows[int("".join(map(str, self.bits.values())), 2)]

    def is_lit(self, pin):
        if self.level.networks:
            return not self.circuit.error and not self.switch_open
        return self.live is not None and self.live.levels.get(pin) == 1

    def toggle(self, pin):
        self.bits[pin] ^= 1

    def tick(self):
        if self.live is None:
            self.message = "Separate the outputs before clocking the memory."
            return
        levels = self.live.levels
        state = [p for p in self.bits if p.startswith("Q")]
        if any("D" + p[1:] not in levels for p in state):
            self.message = "Connect the D inputs before tapping Tick."
            return
        for p in state:
            self.bits[p] = levels["D" + p[1:]]
        self.message = "Tick! The flip-flops captured their D inputs together."

    def check(self):
        if self.installing:
            self.message = "Plug in the lamp first. Click any green slot."
            return
        if self.circuit.error:
            self.alert = True
            self.message = self.circuit.error
            return
        self.reset_tools()
        self.won = True
        self.mode = "win"
        self.jump_until = self.time + 2
        self.best[self.number] = max(self.rating, self.best.get(self.number, 0))
        self.c.targets.clear()
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp = self.path.with_suffix(".tmp")
            temp.write_text(json.dumps(self.best))
            temp.replace(self.path)
            self.save_error = ""
        except OSError:
            self.save_error = "Progress is in memory. Could not write the save file."

    def handle_board(self, pos, button):
        slot = next(
            (s for s in range(self.page * 8, self.page * 8 + 8) if board.block(s).collidepoint(pos)), None
        )
        if self.installing:
            if slot is not None and button == 1:
                self.slots = [slot]
                self.installing = False
                self.reset_tools()
                self.update()
            return
        wire = board.wire_at(self, pos)
        if button == 3:
            if self.start or self.moving is not None:
                self.reset_tools()
            else:
                self.remove(wire)
            return
        if self.moving is not None and slot is not None:
            self.relocate(slot)
            return
        h = board.contact(pos, self.page)
        if wire and pg.key.get_mods() & pg.KMOD_SHIFT:
            self.reset_tools()
            self.selected = wire
            return
        if slot in self.slots and self.start:
            self.alert = True
            self.message = "That is a module title. Click a round pin or an exposed hole on its strip."
            return
        if slot in self.slots:
            self.reset_tools()
            self.moving = self.slots.index(slot)
            self.drag = pos
            return
        self.moving = None
        if h and (
            self.start
            or not wire
            or h in self.pins.values()
            or h in wire
            or pg.Vector2(pos).distance_to(board.point(h)) <= 6
        ):
            self.connect(h)
            return
        self.reset_tools()
        self.selected = wire

    def back(self):
        if self.mode == "map":
            self.home()
        elif self.mode == "sheet":
            self.mode = self.sheet_return
        elif self.mode in ("table", "schematic", "lesson"):
            self.mode = "play"
        elif self.mode == "play" and (self.start or self.selected or self.moving is not None):
            self.reset_tools()
        else:
            self.show_map()
        self.c.targets.clear()

    def event(self, event):
        if event.type == pg.MOUSEMOTION:
            self.pointer = event.pos
            return
        if event.type == pg.KEYDOWN:
            if event.key == pg.K_ESCAPE or (self.mode in ("lesson", "sheet") and event.key == pg.K_RETURN):
                self.back()
            elif self.mode == "play":
                if event.key == pg.K_z and event.mod & (pg.KMOD_CTRL | pg.KMOD_GUI):
                    self.history(bool(event.mod & pg.KMOD_SHIFT))
                elif event.key in (pg.K_DELETE, pg.K_BACKSPACE):
                    self.remove(self.selected)
                elif event.key == pg.K_RETURN:
                    self.check()
            return
        if event.type == pg.MOUSEBUTTONUP and event.button == 1 and self.mode == "play" and self.drag:
            slot = next(
                (
                    s
                    for s in range(self.page * 8, self.page * 8 + 8)
                    if board.block(s).collidepoint(event.pos)
                ),
                None,
            )
            if slot is not None and slot not in self.slots:
                self.relocate(slot)
            self.drag = None
            return
        if event.type != pg.MOUSEBUTTONDOWN:
            return
        self.pointer = event.pos
        if self.mode == "play" and board.BOARD.collidepoint(event.pos) and event.button in (1, 3):
            self.handle_board(event.pos, event.button)
        elif event.button == 1:
            self.c.hit(event.pos)

    def draw(self):
        self.c.targets.clear()
        self.c.screen.fill(DEEP)
        if self.mode == "map":
            self.draw_map()
        else:
            self.draw_level()
        if self.mode in ("win", "table", "schematic", "lesson", "sheet"):
            self.c.targets.clear()
            shade = pg.Surface(self.c.screen.get_size(), pg.SRCALPHA)
            shade.fill((3, 13, 28, 193))
            self.c.screen.blit(shade, (0, 0))
            overlays = {
                "win": self.draw_win,
                "schematic": lambda: schematic(self.c, self.level, self.back),
                "table": self.draw_table,
                "lesson": lambda: draw_lesson(self),
                "sheet": lambda: draw_datasheet(self),
            }
            overlays[self.mode]()
        self.c.draw_feedback()

    def draw_map(self):
        c = self.c
        c.text("SIGNAL ISLAND", 25, 23, 24, SUN, True)
        c.text("Breadboard adventure", 405, 22, 19, FOAM)
        star_count = sum(self.best.values())
        c.text(
            f"{max(0, len(self.best) - 1)} / 20 cleared     •     {star_count:g} / 60 stars",
            738,
            23,
            17,
            WHITE,
        )
        c.button((1147, 14, 110, 40), "Home", self.home)
        trail(c, LESSONS, self.current, self.best, self.focus, self.now)
        for i, (x, y) in enumerate(STOPS):
            c.targets.append((pg.Rect(x - 56, y - 32, 112, 87), partial(self.choose, i)))
        c.box((946, 70, 334, 714), SEA, EDGE)
        finn(c, 1113, 263, 206, self.now)
        center(c, "FINN", (1113, 293), 16, SUN, True)
        i = self.focus
        intro = "I'm Finn. Let's bring the lighthouse back to life! Start at the dock and follow the trail up the island."
        if self.current:
            intro = (
                "The beacon is back! Replay any stop to improve your stars."
                if 20 in self.best
                else "Follow the lit trail. Select a numbered stop to play, or replay a cleared stop for a better score."
            )
        wrap(c, intro, (972, 318, 285, 110), 17)
        c.box((968, 434, 291, 175), DEEP, EDGE)
        c.text(chapter(i), 985, 447, 15, FOAM)
        c.text(LESSONS[i].title, 985, 481, 15, WHITE, True)
        wrap(c, LESSONS[i].goal, (985, 510, 255, 92), 15, MUTED, 3)
        if i > self.current:
            center(
                c,
                "Finish the tutorial first" if not self.current else f"Clear level {i - 1} to unlock",
                (1113, 650),
                17,
                SUN,
            )
            c.button(
                (970, 691, 287, 44), "Back to current stop", lambda: setattr(self, "focus", self.current)
            )
        else:
            label = "Play tutorial" if not i else f"Play level {i}"
            if i == self.number and not self.won:
                label = "Resume"
            c.button((970, 624, 287, 49), label, partial(self.choose, i), MINT, INK)
            if self.current:
                c.button((970, 691, 287, 44), "Replay tutorial", partial(self.choose, 0))
        center(c, "Gold stars mark your best run.", (1113, 760), 14, FOAM)

    def draw_level(self):
        c = self.c
        i = self.number
        c.button((18, 16, 98, 40), "< Map", self.show_map)
        c.text(f"{i:02}   {self.level.title}" if i else "Tutorial   First jumper", 138, 27, 19, SUN, True)
        c.button((618, 16, 148, 40), "Finn's lesson", self.teach)
        if self.level.inputs:
            c.button((776, 16, 147, 40), "Mini datasheet", self.datasheet, FOAM, INK)
        c.box((18, 75, 905, 73), SEA, EDGE)
        c.text("GOAL", 35, 103, 16, MINT, True)
        text = (
            "Place the dock lamp on either side of the center gap." if self.installing else self.level.goal
        )
        wrap(c, text, (126, 89, 776, 52), 18)
        board.draw_board(self)
        self.draw_coach()
        self.draw_tools()
        self.draw_instruments()

    def draw_coach(self):
        c = self.c
        c.box((940, 16, 322, 432), SEA, EDGE)
        finn(c, 1101, 144, 144, self.now, self.time < self.jump_until)
        center(
            c,
            "FINN" if not self.shown_hint else f"FINN  /  HINT {self.shown_hint}",
            (1101, 169),
            16,
            SUN,
            True,
        )
        if self.hints:
            c.button((954, 151, 31, 29), "<", lambda: self.review(-1))
            c.button((1216, 151, 31, 29), ">", lambda: self.review(1))
        wrap(c, self.speech(), (960, 199, 281, 130), 17, WHITE, 4)
        if self.number:
            if self.hints < 2:
                c.button((961, 342, 280, 38), "Hint from Finn  •  −1 star", self.hint, GOLD, INK)
            elif self.level.networks:
                c.button((961, 342, 280, 38), "View schematic", self.open_reference)
            else:
                center(c, "Both hints used", (1101, 362), 16, GOLD)
            stars(c, 1009, 409, 13, self.rating)
            c.text(f"{len(self.wires)} wires  /  best {self.level.par}", 1065, 400, 15, WHITE)
        else:
            wrap(
                c,
                "Practice is free. After this, use the fewest jumpers and no hints to earn all three stars.",
                (960, 341, 278, 98),
                16,
                FOAM,
            )
        c.box((940, 462, 322, 237), SEA, EDGE)
        if not self.installing:
            c.button((940, 715, 322, 49), "Check circuit    >", self.check, MINT, INK)

    def draw_tools(self):
        c = self.c
        if self.installing:
            c.box((18, 629, 905, 70), SEA, EDGE)
            center(c, "Step 1    •    Click a green slot to place the dock lamp.", (470, 663), 18, SUN)
            return
        c.button((18, 625, 76, 35), "Undo", self.history)
        c.button((101, 625, 76, 35), "Redo", partial(self.history, True))
        c.button((185, 625, 87, 35), "Clear", self.clear)
        c.text("Wire color" if not self.selected else "Recolor", 294, 633, 15, FOAM)
        palette(c, 384, 627, self.wires.get(self.selected, self.ink), self.pick_color)
        c.button((736, 625, 35, 35), "<", partial(self.set_page, max(0, self.page - 1)))
        center(c, f"B{self.page + 1}/{self.pages}", (808, 643), 16)
        c.button((844, 625, 35, 35), ">", partial(self.set_page, min(self.pages - 1, self.page + 1)))
        c.button((886, 625, 36, 35), "+", partial(self.set_page, self.pages))
        status = "Click two holes to wire. Click a wire to recolor it. Right-click to remove it."
        if self.message:
            status = self.message
        if self.start:
            status = f"From {board.address(self.start)}    •    Click the second hole. Esc cancels. Use < or > to cross boards."
        if self.selected:
            status = "Wire selected. Choose a color, press Delete to remove it or Esc to deselect."
        if self.moving is not None:
            status = "Choose a green slot to move the module. The jumpers stay put. Esc cancels."
        if self.alert and self.message:
            status = self.message
        c.box((18, 679, 905, 47), SEA, EDGE)
        c.text(status, 33, 692, 16, RED if self.alert else WHITE, width=875)
        note = "Drag module titles to move them.  + adds a board.  Extra wires cost ½ star total.  Finish for at least 1 star."
        c.text(note, 19, 744, 15, MUTED, width=905)

    def clear(self):
        self.reset_tools()
        if self.wires:
            self.record()
            self.wires.clear()
            self.update()
            self.message = "Wires cleared. Undo restores them. Hints still count."

    def draw_instruments(self):
        c = self.c
        if self.installing:
            center(c, "Inventory", (1100, 503), 16, FOAM)
            icon = board.component_badge(self, self.level.modules[0])
            c.screen.blit(pg.transform.scale_by(icon, 3), (1055, 542))
            center(c, "Dock lamp   × 1", (1100, 640), 18)
            return
        h = board.contact(self.pointer, self.page)
        probe = "Hover over a hole to probe"
        if h:
            names = self.circuit.probe(h)
            probe = board.address(h) + "   " + (" · ".join(names) or "Free strip")
            if self.live and names:
                probe += f"  = {self.live.levels.get(names[0], '?')}"
        c.text(probe, 956, 477, 15, FOAM, width=293)
        if self.level.networks:
            ok = not self.circuit.error and not self.switch_open
            pg.draw.circle(c.screen, MINT if ok else EDGE, (977, 544), 13)
            c.text("Circuit complete" if ok else "Waiting for a path", 1005, 533, 17, WHITE)
            if self.number == 3:
                c.button(
                    (961, 589, 280, 36),
                    "Close switch" if self.switch_open else "Open switch",
                    self.flip_switch,
                )
                center(c, "Open breaks the current path.", (1101, 661), 15, MUTED)
                return
            if self.number == 5 and ok:
                wrap(
                    c,
                    "M reads 50% of the supply. Each 1k resistor drops half the total voltage.",
                    (958, 584, 286, 99),
                    16,
                    MUTED,
                )
                return
            wrap(
                c,
                "Only the top rails on B1 have power. A–E share one strip per number. F–J share a separate strip.",
                (958, 584, 286, 99),
                16,
                MUTED,
            )
            return
        c.text("Amber sends  •  Blue receives", 956, 504, 15, MUTED)
        for i, p in enumerate(k for k in self.bits if not k.startswith("Q")):
            c.button(
                (956 + i * 76, 539, 67, 34),
                f"{p}  {self.bits[p]}",
                partial(self.toggle, p),
                MINT if self.bits[p] else TILE,
                INK if self.bits[p] else WHITE,
            )
        if "Q0" in self.bits:
            c.button((1110, 539, 77, 34), "Tick", self.tick, GOLD, INK)
        values = self.live.actual if self.live else "?" * len(self.level.outputs)
        c.text("  ".join(f"{p}={b}" for p, b in zip(self.level.outputs, values)), 956, 588, 16)
        if self.live:
            c.text(
                "Target  " + "  ".join(self.live.target) + "   •   In  " + self.live.inputs,
                956,
                614,
                15,
                FOAM,
            )
        c.button((956, 646, 288, 35), "Truth table  /  live test", self.open_reference)

    def flip_switch(self):
        self.switch_open = not self.switch_open
        self.message = "Open switch. The LED is off." if self.switch_open else "Switch closed."

    def open_reference(self):
        self.mode = "schematic" if self.level.networks else "table"
        self.c.targets.clear()

    def draw_table(self):
        c = self.c
        c.box((285, 40, 710, 704), SEA, FOAM)
        c.text("Live test", 317, 70, 20, SUN, True)
        c.button((829, 60, 133, 37), "Back", self.back)
        explanation = (
            "Q is stored state. D is the next state."
            if "Q0" in self.bits
            else "Each row tests one switch combination."
        )
        c.text(explanation + "  ? means no signal.", 316, 114, 16, MUTED)
        out = "  ".join(self.level.outputs)
        for x, text in ((419, self.level.inputs), (633, "Target   " + out), (866, "Live   " + out)):
            center(c, text, (x, 170), 15, FOAM)
        if not self.circuit.rows:
            wrap(c, self.circuit.error, (325, 218, 635, 140), 18, RED)
        for i, row in enumerate(self.circuit.rows):
            y = 204 + i * 31
            if row is self.live:
                c.box((310, y - 14, 660, 30), EDGE)
            for x, value in ((419, row.inputs), (633, row.target), (866, row.actual)):
                center(c, "    ".join(value), (x, y), 16, MINT if x == 866 and row.passed else WHITE)
        center(c, "The highlighted row follows the switches and clock.", (640, 714), 15, MUTED)

    def draw_win(self):
        c = self.c
        c.box((327, 97, 626, 591), SEA, FOAM)
        finn(c, 640, 260, 175, self.now, True)
        final = self.number == 20
        title = "Lighthouse online!" if final else "Circuit complete!"
        center(c, title, (640, 310), 22, SUN, True)
        if self.number:
            stars(c, 640, 378, 35, self.rating)
            center(
                c,
                f"{self.rating:g} / 3 stars    •    {len(self.wires)} jumpers    •    {self.hints} hints",
                (640, 452),
                18,
            )
            note = (
                "Perfect wiring!"
                if self.rating == 3
                else f"Try {self.level.par} wires and no hints for all three stars."
            )
            if final:
                note = "Four states, one lighthouse. The boats are safe again!"
            elif self.number in (6, 14, 17):
                note = f"New area unlocked!  {chapter(self.number + 1).split('/')[-1].strip()}"
            center(c, note, (640, 496), 17, FOAM)
        else:
            center(c, "You're ready for the pier!", (640, 406), 21, MINT)
            center(c, "Level 1 unlocked. Let's light our first LED.", (640, 460), 17)
        center(
            c,
            self.save_error or "Your best score is saved on the map.",
            (640, 544),
            16,
            RED if self.save_error else MUTED,
        )
        c.button((356, 594, 136, 48), "Map", self.show_map)
        c.button((509, 594, 136, 48), "Retry", partial(self.begin, self.number))
        c.button(
            (662, 594, 258, 48),
            "Finish adventure" if final else f"Level {self.number + 1}    >",
            self.show_map if final else partial(self.choose, self.number + 1),
            MINT,
            INK,
        )
        if not c.reduced_motion:
            for i in range(22):
                c.box(
                    (344 + (i * 139) % 582, 108 + int((i * 57 + self.time * 60) % 158), 5, 7),
                    [GOLD, MINT, FOAM][i % 3],
                )
