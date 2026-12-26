"""Follow a Nano pin on a mounted board or explore a separate powered copy."""

from functools import partial
from math import sin

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island import island_dancer, six_seven
from battery_quest.island.gate_display import TRACE, gate_values, moving_bit
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, wrap
from battery_quest.island.island_circuit import FUNCTIONS, programmed_output
from battery_quest.island.island_nano import NANO_NAMES
from battery_quest.island.island_parts import nano_image, nano_pad
from battery_quest.island.island_sheet import has_board_view

OPEN = pg.Rect(774, 42, 224, 41)
BOARD = pg.Rect(513, 51, 228, 49)
TRY = pg.Rect(757, 51, 208, 49)
BACK = pg.Rect(983, 51, 199, 49)
PREV, NEXT = pg.Rect(983, 644, 200, 44), pg.Rect(983, 699, 200, 44)
NANO = pg.Rect(340, 261, 576, 231)
CARDS = {
    "E": pg.Rect(100, 133, 330, 85),
    "J": pg.Rect(475, 133, 330, 85),
    "I": pg.Rect(850, 133, 330, 85),
    "V": pg.Rect(223, 528, 352, 82),
    "G": pg.Rect(705, 528, 352, 82),
}
LABELS = {"V": "Power", "G": "Ground", "I": "Input", "J": "Block", "E": "Output"}
HOTKEYS = {"V": "V", "G": "G", "I": "1", "J": "2", "E": "E"}
POWER = {"V": "#ff9480", "G": "#84cffa"}


def pin_path(pin):
    """Draw separate callouts in header order, even at the adjacent D2–D4 pads."""
    pad = nano_pad(NANO, pin)
    if pin == "J":
        return ((pad[0], CARDS[pin].bottom), pad)
    power = pin in POWER
    xy = CARDS[pin].midtop if power else CARDS[pin].midbottom
    y = 509 if power else 238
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
        self.setting = game.pin_setting
        self.feeds = {"V": True, "G": True}
        self.focus = "V"
        self.changed = game.time
        self.revealed = False
        self.painted = None
        self.goals = (1, None) if self.program == "Always on" else (0, 1, None)
        self.seen = set()
        self.intro = self.practice
        self.finished = False
        if self.mounted:
            values = self.readings(game)
            self.focus = next((p for p in self.pins if values[p] is None), "I")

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
        self.intro = self.finished = False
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
        self.intro = practice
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
            if circuit.short:
                return "Two signals share a path. Check the conflict on your board before testing."
            if pin in self.feeds and readings[pin] is None:
                rail = "+" if pin == "V" else "-"
                if circuit.wrong_feed(pin, rail):
                    return "This wire reaches the wrong source. Trace it before adding another connection."
                if pin == "G":
                    return "The return path is missing. A real 0 V connection is different from an open pin."
                return "The Nano needs a power source. Is this strip actually carrying 5 V?"
            if pin in ("I", "J"):
                if circuit.idle_button(pin):
                    return "The button has no power. Can it send a real 0 or 1 yet?"
                if readings[pin] is None:
                    return "A question mark means no known signal. Follow the wire back toward its source."
                driver = circuit.signal_source(circuit.nodes[pin])
                if driver:
                    if pin == "J":
                        return f"{driver} feeds D3. A 1 here blocks the input. Which switch controls it?"
                    return f"{driver} feeds D2. Follow its wire. Is that the input you expected?"
            if pin == "E" and readings[pin] is None:
                return "No known output. Check both power pins, then follow each input."
        elif self.intro:
            if self.program == "Always on":
                return "Always on keeps E high. Can you make the test board lose its signal?"
            return "Can you find all three readings at E? Try a switch or a power lead on this copy."
        elif self.finished:
            return "You found them all! A ? means no known bit. A real 0 is a signal."
        elif not all(self.feeds.values()):
            return "The test signals are paused. Which power lead is open? Tap it to reconnect."
        if pin == "V":
            return "V is the 5 V supply. Can you find the other side of the power path?"
        if pin == "G":
            return "GND means ground. This is the 0 V return. The Nano needs both power leads."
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
        return "D4 sends the result. Follow E to see what it controls. It may feed another chip."

    def draw(self, game):
        c = game.c
        self.painted = self.practice
        c.board_buttons = True
        values = self.readings(game)
        if self.practice and values["E"] not in self.seen:
            self.seen.add(values["E"])
            self.finished = self.seen.issuperset(self.goals)
        powered = values["V"] is not None and values["G"] is not None
        age = max(0, game.time - self.changed)
        c.box((54, 24, 1172, 736), DEEP, EDGE)
        c.text("Nano pin map", 94, 64, 23, SUN, True)
        if self.mounted:
            c.button(BOARD, f"Your board B{game.pins['V'][1] + 1}  [B]", partial(self.switch, game, False),
                     MINT if not self.practice else TILE, WHITE if self.practice else INK)
        c.button(TRY, "Practice  [P]", partial(self.switch, game, True),
                 MINT if self.practice else TILE, INK if self.practice else WHITE)
        c.button(BACK, "Back  [Esc]", game.back, picture="back")
        c.box((90, 115, 1100, 3), EDGE)
        c.box(NANO.move(0, 6).inflate(-20, 4), "#081422")
        c.screen.blit(nano_image(NANO.size, powered), NANO)
        for pin in self.pins:
            self._lead(game, pin, values[pin], age)
            self._card(game, pin, values[pin], powered)
        if "J" not in self.pins:
            center(c, "Digital pins", (640, 171), 19, FOAM, True)
            center(c, "0 is low     1 is high", (640, 202), 19, WHITE)
        self._status(c, values, powered)
        self._guide(game, values, age)

    def _lead(self, game, pin, bit, age):
        c = game.c
        power = pin in POWER
        pad = nano_pad(NANO, pin)
        path = pin_path(pin)
        ink = (POWER.get(pin) or TRACE[bit]) if bit is not None else TRACE[None]
        active = pin == self.focus
        pg.draw.lines(c.screen, ink, False, path, 6 if active else 3)
        if bit is None:
            x = (path[0][0] + path[-1][0]) // 2
            y = 509 if power else 238
            c.box((x - 10, y - 7, 20, 14), DEEP)
            center(c, "?", (x, y), 15, GOLD, True)
        elif not c.reduced_motion and not power:
            phase = age % 2.2 - (1 if pin == "E" else 0)
            if 0 <= phase <= .94:
                moving_bit(c.screen, path, bit, phase / .94, inset=10, stop=10, size=7)
        pg.draw.circle(c.screen, DEEP, pad, 13)
        pg.draw.circle(c.screen, ink, pad, 10, 5)
        if active:
            radius = 16 if c.reduced_motion else 16 + round(1.5 * sin(age * 7))
            pg.draw.circle(c.screen, WHITE, pad, radius, 2)
        target = pg.Rect(0, 0, 34, 34)
        target.center = pad
        c.targets.append((target, partial(self.select, game, pin, change=True)))

    def _card(self, game, pin, bit, powered):
        c = game.c
        rect = CARDS[pin]
        focus = pin == self.focus
        c.button(rect, "", partial(self.select, game, pin, change=True), SEA if focus else TILE)
        face = c.button_face(rect)
        if focus:
            pg.draw.rect(c.screen, SUN, face.inflate(5, 5), 3)
        x, y = face.x + 20, face.y + 16
        c.text(f"{LABELS[pin]}  [{HOTKEYS[pin]}]", x, y, 20, WHITE)
        c.text(f"{NANO_NAMES[pin]}  /  {pin}", x, y + 32, 17, FOAM, True)
        ink = TRACE[bit] if bit is not None else GOLD
        if pin in self.feeds:
            label = ("+ 5 V" if pin == "V" else "0 V") if bit is not None else "Open"
            ink = POWER[pin] if bit is not None else GOLD
            if not self.practice and bit is None:
                if game.circuit.short:
                    label = "Conflict"
                elif game.circuit.wrong_feed(pin, "+" if pin == "V" else "-"):
                    label = "Wrong feed"
        elif pin == "E":
            label = "No signal" if bit is None else f"{bit}  Out"
        elif self.practice:
            label = ("1   ON" if bit else "0   OFF") if powered else "Paused"
        else:
            driver = game.circuit.signal_source(game.circuit.nodes[pin])
            label = f"{driver} = {bit}" if driver and bit is not None else "Unknown"
        status = pg.Rect(face.right - 148, face.centery - 22, 129, 44)
        c.box(status, DEEP, ink)
        center(c, label, status.center, 19, ink)

    def _status(self, c, values, powered):
        c.box((101, 272, 211, 198), SEA, EDGE)
        center(c, "Power", (206, 301), 17, FOAM, True)
        for i, pin in enumerate("VG"):
            y = 349 + 49 * i
            good = values[pin] is not None
            ink = MINT if good else GOLD
            center(c, pin, (141, y), 20, WHITE, True)
            end = (242, y if good else y - 20)
            pg.draw.line(c.screen, ink, (176, y), end, 5)
            for x in (176, 242):
                pg.draw.circle(c.screen, DEEP, (x, y), 9)
                pg.draw.circle(c.screen, ink, (x, y), 7, 3)
        center(c, "Connected" if powered else "Check leads", (206, 445), 20, MINT if powered else GOLD)
        c.box((966, 272, 213, 198), SEA, EDGE)
        bit = values["E"]
        title = self.program or ("Mask" if "J" in self.pins else "Copy")
        center(c, title, (1072, 300), 20, FOAM)
        center(c, f"E {bit if bit is not None else '?'}", (1072, 348), 32, TRACE[bit], True)
        label = "Unknown" if bit is None else ("High   5 V" if bit else "Low   0 V")
        center(c, label, (1072, 392), 21, WHITE)
        if self.practice:
            for i, option in enumerate(self.goals):
                x = 1072 + (2 * i + 1 - len(self.goals)) * 31
                seen = option in self.seen
                c.box((x - 23, 418, 46, 37), MINT if seen else DEEP, MINT if seen else EDGE)
                center(c, option if option is not None else "?", (x, 436), 17, INK if seen else WHITE, True)
        else:
            center(c, "Your circuit", (1072, 437), 18, MINT)

    def _guide(self, game, values, age):
        c = game.c
        artist = six_seven if game.guide == six_seven.NAME else island_dancer
        voice = 0 if c.reduced_motion or age > 1.9 else int(age * 10) % 3
        mood = "alert" if values[self.focus] is None and not self.finished else "warm"
        pose = artist.POINT if c.reduced_motion or age < 2.3 else artist.IDLE
        if self.finished:
            pose = island_dancer.LEAP if artist == island_dancer else six_seven.CHEER
        sprite = artist.sprite(pose, 119, mood=mood, voice=voice)
        c.screen.blit(sprite, sprite.get_rect(midbottom=(149, 748)))
        c.box((241, 632, 716, 116), "#fff6dc", SUN)
        pg.draw.polygon(c.screen, "#fff6dc", [(219, 700), (246, 680), (246, 709)])
        c.text(artist.NAME, 260, 647, 16, INK, True)
        tip = "Read only   /   Select any pin"
        if self.practice:
            tip = f"Found {len(self.seen)}/{len(self.goals)}    /    Tap a pin"
        c.text(tip, 662, 644, 17, SEA)
        message = self.line(game, values)
        count = len(message) if self.revealed or c.reduced_motion else 5 + int(62 * age)
        wrap(c, message, (260, 676, 675, 66), 21, INK, characters=count, dialogue=True)
        if count < len(message):
            c.targets.append((pg.Rect(241, 632, 716, 116), partial(self.key, game, pg.K_SPACE)))
        c.button(PREV, "Previous  [Left]", partial(self.step, game, -1))
        c.button(NEXT, "Next pin  [Right]", partial(self.step, game, 1), MINT, INK)
