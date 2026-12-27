"""Follow a Nano pin on a mounted board or explore a separate powered copy."""

from functools import partial
from math import sin

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island import island_dancer, six_seven
from battery_quest.island.gate_display import TRACE, gate_values, moving_bit
from battery_quest.island.guide_buttons import keycap
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, wrap
from battery_quest.island.island_circuit import FUNCTIONS, programmed_output
from battery_quest.island.island_nano import NANO_NAMES
from battery_quest.island.island_parts import nano_image, nano_pad
from battery_quest.island.island_sheet import has_board_view
from battery_quest.island.nano_pads import ROLES
from battery_quest.island.practice_choice import draw_choice

OPEN = pg.Rect(774, 42, 224, 41)
BOARD = pg.Rect(430, 17, 312, 62)
TRY = pg.Rect(760, 17, 252, 62)
BACK = pg.Rect(1030, 17, 216, 62)
PREV, NEXT = pg.Rect(1010, 636, 236, 60), pg.Rect(1010, 707, 236, 60)
BUBBLE = pg.Rect(184, 633, 808, 137)
NANO = pg.Rect(326, 236, 628, 252)
CARDS = {
    "E": pg.Rect(34, 101, 390, 100),
    "J": pg.Rect(445, 101, 390, 100),
    "I": pg.Rect(856, 101, 390, 100),
    "V": pg.Rect(201, 519, 426, 96),
    "G": pg.Rect(653, 519, 426, 96),
}
HOTKEYS = {"V": "V", "G": "G", "I": "1", "J": "2", "E": "E"}
POWER = {"V": "#ff9480", "G": "#84cffa"}
WARNING = "#ff9d86"


def pin_path(pin):
    """Draw separate callouts in header order, even at the adjacent D2–D4 pads."""
    pad = nano_pad(NANO, pin)
    if pin == "J":
        return ((pad[0], CARDS[pin].bottom), pad)
    power = pin in POWER
    xy = CARDS[pin].midtop if power else CARDS[pin].midbottom
    y = 502 if power else 218
    path = (xy, (xy[0], y), (pad[0], y), pad)
    return path[::-1] if pin == "E" else path


class PinLab:
    """A read-only pin tour plus an isolated test. Neither writes to the sheet."""

    def __init__(self, game):
        self.module = m = game.sheet_module
        self.mounted = has_board_view(game, m)
        self.practice = not self.mounted
        self.program = None
        if m.label == "MCU • program":
            self.program = game.example.program if game.sheet_return == "lesson" else game.program
        self.pins = m.pins
        self.pads = {pin: pg.Rect(0, 0, 34, 40) for pin in self.pins}
        for pin, pad in self.pads.items():
            pad.center = nano_pad(NANO, pin)
        self.setting = game.pin_setting
        self.feeds = {"V": True, "G": True}
        self.focus = "V"
        self.changed = game.time
        self.revealed = False
        self.painted = None
        self.goals = (1, None) if self.program == "Always on" else (0, 1, None)
        self.seen = set()
        self.intro = self.practice
        self.celebrating = False
        self.board_faults = {}
        self.board_conflict = None
        if self.mounted:
            self.board_conflict = game.circuit.short_drivers
            for pin, rail in (("V", "+"), ("G", "-")):
                if not self.board_conflict and game.circuit.wrong_feed(pin, rail):
                    self.board_faults[pin] = "Wrong feed"
            values = self.readings(game)
            # Resolve a wrong source before investigating a second, open pin.
            self.focus = next(iter(self.board_faults), None) or next((p for p in self.pins if values[p] is None), "I")

    @property
    def faults(self):
        return {} if self.practice else self.board_faults

    @property
    def conflict(self):
        return None if self.practice else self.board_conflict

    @property
    def finished(self):
        return self.seen.issuperset(self.goals)

    def readings(self, game):
        if not self.practice:
            if game.circuit.short:
                return dict.fromkeys(self.pins)
            bits, feeds = gate_values(game, self.module)
            values = dict(zip(self.pins, bits, strict=True))
            values.update(V=1 if feeds[0] else None, G=0 if feeds[1] else None)
            return values
        values = {"V": 1 if self.feeds["V"] else None, "G": 0 if self.feeds["G"] else None}
        if not all(self.feeds.values()):
            # The isolated trainer shuts its test inputs off with its supply.
            values.update(dict.fromkeys(self.pins[2:]))
            return values
        bits = divmod(self.setting, 2) if "J" in self.pins else (self.setting,)
        values.update(zip(self.pins[2:-1], bits, strict=True))
        values["E"] = (programmed_output(self.program, bits[0]) if self.program
                       else int(FUNCTIONS[self.module.op](bits)))
        return values

    def select(self, game, pin, *, change=False):
        if game.mode != "nano_lab" or self.painted != self.practice:
            return
        self.focus = pin
        self.changed = game.time
        self.revealed = False
        self.intro = self.celebrating = False
        if change and self.practice:
            if pin in self.feeds:
                self.feeds[pin] = not self.feeds[pin]
            elif pin in ("I", "J") and all(self.feeds.values()):
                self.setting ^= 2 if pin == "I" and "J" in self.pins else 1

    def switch(self, game, practice):
        if self.painted != self.practice or self.practice == practice:
            return
        self.select(game, self.focus)
        self.practice = practice
        self.intro = practice and not self.finished
        game.c.targets.clear()

    def step(self, game, offset):
        index = (self.pins.index(self.focus) + offset) % len(self.pins)
        self.select(game, self.pins[index])

    def key(self, game, key):
        if self.painted != self.practice:
            return
        if key == pg.K_ESCAPE:
            game.back()
        elif key == pg.K_SPACE:
            self.revealed = True
        elif key in (pg.K_b, pg.K_p) and (self.mounted or key == pg.K_p):
            game.c.press((BOARD if key == pg.K_b else TRY).center)
            self.switch(game, key == pg.K_p)
        elif key in (pg.K_LEFT, pg.K_RIGHT):
            game.c.press((PREV if key == pg.K_LEFT else NEXT).center)
            self.step(game, -1 if key == pg.K_LEFT else 1)
        else:
            key = {pg.K_KP1: pg.K_1, pg.K_KP2: pg.K_2}.get(key, key)
            for pin in self.pins:
                if key == ord(HOTKEYS[pin].lower()):
                    game.c.press(CARDS[pin].center)
                    self.select(game, pin, change=True)
                    return

    def line(self, game, readings):
        pin = self.focus
        if not self.practice:
            circuit = game.circuit
            if self.conflict:
                a, b = self.conflict
                return f"{a} and {b} share a path. Clear the conflict to read the pins."
            if pin in self.feeds and readings[pin] is None:
                rail = "+" if pin == "V" else "-"
                if circuit.wrong_feed(pin, rail):
                    return "This wire reaches the wrong source. Trace it before adding a wire."
                if pin == "G":
                    return "Check the return path. Does G reach a real 0 V source?"
                return "The Nano needs a power source. Is this strip actually carrying 5 V?"
            if pin in ("I", "J"):
                if circuit.idle_button(pin):
                    return "The button has no power. Can it send a real 0 or 1 yet?"
                if readings[pin] is None:
                    return "? means unknown. Follow the wire back toward its source."
                driver = circuit.signal_source(circuit.nodes[pin])
                if driver:
                    if driver in ("+", "-"):
                        voltage = "5 V" if driver == "+" else "0 V"
                        return f"{voltage} feeds {NANO_NAMES[pin]}. This input stays at {readings[pin]} when you press a button."
                    if pin == "J":
                        return f"{driver} feeds D3. A 1 here blocks the input. Follow the wire back."
                    return f"{driver} feeds D2. Follow its wire. Is that the input you expected?"
            if pin == "E" and readings[pin] is None:
                return "No known output. Check both power pins, then follow each input."
        elif self.intro:
            if self.program == "Always on":
                return "Always on keeps E high. Can you make the test board lose its signal?"
            return "Collect 0, 1 and ? at E. Try an input or a power pin on this copy."
        elif self.celebrating:
            return "You found them all! A 0 is a signal. The ? means unknown."
        elif not all(self.feeds.values()):
            return "Test signals paused. Tap an open power pin to reconnect it."
        if pin == "V":
            return "V is the 5 V supply. Can you find the other side of the power path?"
        if pin == "G":
            return "GND means ground. The 0 V return completes the power path."
        if pin == "I":
            if "J" in self.pins:
                return "D2 reads the input. Watch what reaches E when the block switch is on."
            if self.program == "Always on":
                return "D2 reads the input. This program keeps E high for both input settings."
            if self.program == "Invert":
                return "D2 reads the input. The Invert program sends the opposite bit out of D4."
            return "D2 reads the input. The Copy program sends the same bit out of D4."
        if pin == "J":
            return "When J is 1, it blocks I and E sends 0. When J is 0, E follows I."
        return "D4 sends the result. Follow E to see what it controls."

    def draw(self, game):
        c = game.c
        self.painted = self.practice
        c.board_buttons = True
        values = self.readings(game)
        if self.practice and values["E"] not in self.seen:
            self.seen.add(values["E"])
            self.celebrating = self.finished
        powered = values["V"] is not None and values["G"] is not None
        age = max(0, game.time - self.changed)
        c.screen.fill(DEEP)
        center(c, "Nano pin map", (217, 47), 27, SUN, True)
        if self.mounted:
            draw_choice(c, BOARD, "B", f"Board B{game.pins['V'][1] + 1}", TILE if self.practice else MINT,
                        action=partial(self.switch, game, False))
        draw_choice(c, TRY, "P", "Practice", MINT if self.practice else TILE, action=partial(self.switch, game, True))
        draw_choice(c, BACK, "Esc", "Back", action=game.back)
        c.box((34, 89, 1212, 3), EDGE)
        c.box(NANO.move(0, 6).inflate(-20, 4), "#081422")
        c.screen.blit(nano_image(NANO.size, powered), NANO)
        for pin in self.pins:
            self._lead(game, pin, values[pin], age)
            self._card(game, pin, values[pin], powered)
        if "J" not in self.pins:
            center(c, "Digital pins", (640, 130), 24, FOAM, True)
            center(c, "0 is low     1 is high", (640, 176), 28, WHITE)
        self._power(c, values, powered)
        self._output(c, values["E"], age)
        self._guide(game, values, age)

    def _lead(self, game, pin, bit, age):
        c = game.c
        power = pin in POWER
        pad = nano_pad(NANO, pin)
        path = pin_path(pin)
        ink = POWER.get(pin, TRACE[bit]) if bit is not None else TRACE[None]
        if pin in self.faults:
            ink = WARNING
        active = pin == self.focus
        pg.draw.lines(c.screen, ink, False, path, 7 if active else 4)
        if bit is None:
            x = (path[0][0] + path[-1][0]) // 2
            y = 502 if power else 218
            c.box((x - 14, y - 12, 28, 24), DEEP)
            center(c, "!" if pin in self.faults else "?", (x, y), 22, GOLD, True)
        elif not c.reduced_motion and not power:
            phase = age % 2.2 - (1 if pin == "E" else 0)
            if 0 <= phase <= .94:
                moving_bit(c.screen, path, bit, phase / .94, inset=10, stop=10, size=7)
        target = self.pads[pin]
        hot = target.collidepoint(c.pointer) or CARDS[pin].collidepoint(c.pointer)
        c.box(target, DEEP, WHITE if hot else EDGE)
        pg.draw.circle(c.screen, ink, pad, 10, 5)
        if active:
            radius = 15 if c.reduced_motion else 15 + round(sin(age * 7))
            pg.draw.circle(c.screen, WHITE, pad, radius, 2)
        c.targets.append((target, partial(self.select, game, pin, change=True)))

    def _card(self, game, pin, bit, powered):
        c = game.c
        rect = CARDS[pin]
        focus = pin == self.focus
        hot = self.pads[pin].collidepoint(c.pointer) or rect.collidepoint(c.pointer)
        c.game_button(rect, "", partial(self.select, game, pin, change=True), SEA if focus else TILE, hot=hot)
        face = c.button_face(rect)
        if focus:
            pg.draw.rect(c.screen, SUN, face.inflate(5, 5), 3)
        x, y = face.x + 18, face.centery - 20
        cap = keycap(HOTKEYS[pin])
        c.screen.blit(cap, cap.get_rect(midleft=(x, y)))
        c.text(ROLES[pin], x + 42, y - 18, 28, WHITE)
        center(c, f"{NANO_NAMES[pin]} / {pin}", (x + 84, y + 41), 22, FOAM, True)
        ink = TRACE[bit] if bit is not None else GOLD
        if self.conflict:
            label = "Paused"
        elif pin in self.feeds:
            label = ("+ 5 V" if pin == "V" else "0 V") if bit is not None else "Open"
            ink = POWER[pin] if bit is not None else GOLD
            if pin in self.faults:
                label, ink = self.faults[pin], WARNING
        elif pin == "E":
            label = "No signal" if bit is None else f"{bit}  Out"
        elif self.practice:
            label = ("1   ON" if bit else "0   OFF") if powered else "Paused"
        else:
            driver = game.circuit.signal_source(game.circuit.nodes[pin])
            label = "Unknown"
            if bit is not None:
                source = {"+": "5 V", "-": "0 V"}.get(driver, driver)
                label = f"{source} = {bit}" if source else str(bit)
        status = pg.Rect(face.x + 196, face.centery - 32, face.w - 212, 62)
        c.box(status, DEEP, ink)
        center(c, label, status.center, 28, ink)

    def _power(self, c, values, powered):
        c.box((34, 236, 267, 252), SEA, EDGE)
        if self.conflict:
            # Two outputs may fight on a completely different strip from V or G.
            center(c, "Conflict", (167, 272), 24, WARNING, True)
            for x, name in zip((94, 240), self.conflict, strict=True):
                pg.draw.circle(c.screen, DEEP, (x, 360), 50)
                center(c, name, (x, 360), 29, WHITE, True)
            for d in (-14, 14):
                pg.draw.line(c.screen, WARNING, (153, 360 + d), (181, 360 - d), 7)
            center(c, "Check board", (167, 450), 28, WHITE)
            return
        center(c, "Power", (167, 270), 25, FOAM, True)
        for i, pin in enumerate("VG"):
            y = 329 + 58 * i
            wrong = pin in self.faults
            good = values[pin] is not None
            ink = WARNING if wrong else MINT if good else GOLD
            center(c, pin, (83, y), 27, WHITE, True)
            if wrong:
                # A connection to another source is not an open switch.
                for delta in (-16, 16):
                    pg.draw.line(c.screen, ink, (166, y + delta), (198, y - delta), 8)
            else:
                pg.draw.line(c.screen, ink, (128, y), (236, y if good else y - 28), 6)
            for x in (128, 236):
                pg.draw.circle(c.screen, DEEP, (x, y), 13)
                pg.draw.circle(c.screen, ink, (x, y), 10, 4)
        message = next(iter(self.faults.values()), "Connected" if powered else "Check leads")
        center(c, message, (167, 450), 28, WARNING if self.faults else MINT if powered else GOLD)

    def _output(self, c, bit, age):
        c.box((979, 236, 267, 252), SEA, EDGE)
        title = self.program or ("Mask" if "J" in self.pins else "Copy")
        center(c, title, (1112, 267), 29, FOAM)
        center(c, f"E {bit if bit is not None else '?'}", (1112, 325), 40, TRACE[bit], True)
        label = "Unknown" if bit is None else ("High   5 V" if bit else "Low   0 V")
        center(c, label, (1112, 381), 28, WHITE)
        if self.practice:
            for i, option in enumerate(self.goals):
                x = 1112 + (2 * i + 1 - len(self.goals)) * 38
                seen = option in self.seen
                tile = pg.Rect(x - 29, 417, 58, 53)
                c.box(tile, MINT if seen else DEEP, MINT if seen else EDGE)
                center(c, option if option is not None else "?", tile.center, 26, INK if seen else WHITE, True)
                if option == bit:
                    lift = 0 if c.reduced_motion or age > .36 else round(8 * sin(age * 8.7))
                    pg.draw.rect(c.screen, SUN, tile.inflate(10 + lift, 10 + lift), 4)
        else:
            center(c, "Read only", (1112, 442), 27, MINT)

    def _guide(self, game, values, age):
        c = game.c
        artist = six_seven if game.guide == six_seven.NAME else island_dancer
        message = self.line(game, values)
        count = len(message) if self.revealed or c.reduced_motion else 5 + int(62 * age)
        voice = 0 if count >= len(message) else int(age * 10) % 3
        mood = "alert" if values[self.focus] is None and not self.celebrating else "warm"
        pose = artist.POINT if c.reduced_motion or age < 2.3 else artist.IDLE
        lift = 0
        if self.celebrating:
            pose = island_dancer.LEAP if artist == island_dancer else six_seven.CHEER
            if not c.reduced_motion and age < .5:
                lift = round(19 * sin(age * 6.28))
        sprite = artist.sprite(pose, 141, mood=mood, voice=voice)
        c.screen.blit(sprite, sprite.get_rect(midbottom=(89, 771 - lift)))
        c.box(BUBBLE, "#fff6dc", SUN)
        pg.draw.polygon(c.screen, "#fff6dc", [(162, 702), (190, 682), (190, 709)])
        c.text(artist.NAME, 201, 647, 21, INK, True)
        tip = "Select a pin"
        if self.practice:
            tip = "Found all!" if self.finished else f"Found {len(self.seen)}/{len(self.goals)}"
        center(c, tip, (856, 658), 26, SEA)
        wrap(c, message, (201, 681, 774, 82), 31, INK, gap=3, characters=count, dialogue=True)
        if count < len(message):
            c.targets.append((BUBBLE, partial(self.key, game, pg.K_SPACE)))
        draw_choice(c, PREV, "Left", "Prev pin", action=partial(self.step, game, -1))
        draw_choice(c, NEXT, "Right", "Next pin", MINT, action=partial(self.step, game, 1))
