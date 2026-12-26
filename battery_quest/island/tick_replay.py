"""Step through a real board clock edge without ticking it again."""

from functools import partial
from typing import NamedTuple

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island import island_dancer, six_seven
from battery_quest.island.gate_display import TRACE, capture_phase, moving_bit, storage_cell
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, wrap
from battery_quest.island.island_pulse import clock_wave


OPEN = pg.Rect(548, 42, 208, 41)
BOARD = pg.Rect(410, 678, 185, 34)
BACK = pg.Rect(979, 59, 198, 50)
TABS = tuple(pg.Rect(103 + 364 * i, 135, 346, 55) for i in range(3))
NEXT = pg.Rect(936, 638, 233, 60)
BUBBLE = pg.Rect(285, 588, 619, 143)
STEPS = ("Before Tick", "Clock rises", "Board now")
PAPER = "#fff6dd"
COPPER = "#bd723e"


class Reading(NamedTuple):
    q: str
    d: str
    switches: tuple


def read(game):
    """Take a value copy in display order. A later button press can change D."""
    pins = ("Q1", "Q0") if "Q1" in game.bits else ("Q0",)
    row = game.live
    levels = row.levels if row else {}
    incoming = (levels.get("D" + p[1]) for p in pins)
    return Reading(
        "".join(str(game.bits[p]) for p in pins),
        "".join("?" if bit is None else str(bit) for bit in incoming),
        tuple((p, bit) for p, bit in game.bits.items() if p not in pins),
    )


def available(game):
    if game.last_sample is None:
        return False
    if game.mode == "sheet":
        return game.sheet_return == "play"
    return game.can_inspect and not game.editing_clock_board and not game.wire_marker


class Replay:
    """The first two pages share the snapshot, the third uses the current signals."""

    def __init__(self, game):
        self.origin = game.mode
        self.before = game.last_sample
        self.now = read(game)
        self.page = 0
        self.started = game.time
        self.revealed = False
        self.pins = ("1", "0") if len(self.before.q) == 2 else ("0",)
        circuit = game.circuit
        self.sources = tuple(circuit.signal_source(circuit.nodes["D" + i]) for i in self.pins)
        self.gates = {part.pins[-1]: part.op for part in circuit.blocks}
        self.loop = self.feedback(circuit)

    def feedback(self, circuit):
        """Follow one changed Q back to D, directly or via an actual inverter."""
        if "?" in self.now.d:
            return
        inverters = {gate.pins[-1]: circuit.signal_source(circuit.nodes[gate.pins[0]])
                     for gate in circuit.blocks if gate.op == "NOT"}
        for dest, pin in enumerate(self.sources):
            source = inverters.get(pin, pin)
            if source in ("Q0", "Q1") and self.before.d[dest] != self.now.d[dest]:
                return self.pins.index(source[1]), dest

    def select(self, game, page):
        self.page = page
        self.started = game.time
        self.revealed = False

    def reveal(self):
        self.revealed = True

    def key(self, game, key):
        if key == pg.K_ESCAPE:
            game.c.press(BACK.center)
            game.back()
            return
        if key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE, pg.K_RIGHT):
            index = (self.page + 1) % 3
            target = NEXT
        else:
            index = {pg.K_LEFT: (self.page - 1) % 3, pg.K_1: 0, pg.K_2: 1, pg.K_3: 2,
                     pg.K_KP1: 0, pg.K_KP2: 1, pg.K_KP3: 2}.get(key)
            if index is None:
                return
            target = TABS[index]
        game.c.press(target.center)
        self.select(game, index)

    def guide(self):
        old, new = self.before, self.now
        pair = len(self.pins) == 2
        if self.page == 0:
            return ("What will Q save?", f"D has {old.d} ready. Q still holds {old.q}. Follow each line from D to Q.")
        if self.page == 1:
            action = "Both chips read D together." if pair else "The chip reads D when the clock rises."
            result = f"Q stays at {old.q}." if old.q == old.d else f"Q changes from {old.q} to {old.d}."
            return ("One rising edge", f"{action} {result}")
        if "?" in new.d:
            if new.d == "??":
                return ("Clock paused", f"D1 and D0 have no signal. Q stays at {new.q}. Restore both inputs, then try Tick.")
            pin = self.pins[new.d.index("?")]
            return ("Clock paused", f"D{pin} has no signal. Q stays at {new.q}. Restore the signal, then try Tick.")
        if self.loop:
            origin, dest = self.loop
            q, d = self.pins[origin], self.pins[dest]
            if self.sources[dest] != "Q" + q:
                return ("Follow the loop", f"Q{q} now holds {new.q[origin]}. NOT flips it to {new.d[dest]} at D{d}. "
                        f"Q{d} waits for another Tick.")
            return ("Follow the loop", f"Q{d} copied the old Q{q} value, {old.d[dest]}. "
                    f"Now Q{q} sends {new.d[dest]} to D{d}. Q{d} waits for another Tick.")
        if new.d != old.d:
            return ("Ready for another Tick", f"D changed to {new.d}. Q still holds {new.q}. What would the next Tick save?")
        return ("Same bits", f"D and Q both read {new.q}. What would happen if you pressed Tick again?")

    def source_label(self, src):
        if src in ("Q0", "Q1"):
            return f"Old {src}" if self.page < 2 else src
        if src in self.gates:
            op = self.gates[src]
            return f"{src} · {'Nano' if op in ('MASK', 'COPY') else op}"
        if src in ("+", "-"):
            return "+5 V" if src == "+" else "0 V"
        return f"Button {src}" if src else "?"

    def draw(self, game):
        c = game.c
        c.board_buttons = True
        age = None if c.reduced_motion else game.time - self.started
        c.box((69, 36, 1142, 716), DEEP, FOAM)
        c.box((73, 40, 1134, 708), DEEP, EDGE)
        c.text("Last Tick", 106, 68, 29, SUN, True)
        center(c, "Replay only    •    Your board stays put", (664, 85), 22, WHITE)
        c.button(BACK, "Back  [Esc]", game.back, picture="back")
        for i, rect in enumerate(TABS):
            active = self.page == i
            c.button(rect, f"[{i + 1}]  {STEPS[i]}", partial(self.select, game, i),
                     MINT if active else TILE, INK if active else WHITE, active=active)
        x = round(c.menu.slide(c, (self, "replay"), TABS[self.page].centerx))
        c.box((x - 67, 196, 134, 4), MINT)
        self.diagram(c, age)
        self.summary(c)
        self.dialogue(game, age)
        caption = "Again" if self.page == 2 else "Next"
        c.button(NEXT, f"{caption} [Enter]", partial(self.select, game, (self.page + 1) % 3),
                 MINT, INK, picture="play")

    def diagram(self, c, age):
        before, current = self.before, self.now
        sample = current if self.page == 2 else before
        saved = before.q if self.page == 0 else current.q
        c.box((103, 213, 741, 351), SEA, EDGE)
        for x, label in ((207, "Source"), (365, "Input D"), (558, "Flip-flop"), (751, "Saved Q")):
            center(c, label, (x, 246), 21, FOAM)
        clock = age if self.page == 1 else None
        rows = (321, 423) if len(self.pins) == 2 else (373,)
        for index, y in enumerate(rows):
            src = self.sources[index]
            pin = self.pins[index]
            data = None if sample.d[index] == "?" else int(sample.d[index])
            stored = int(saved[index])
            c.box((123, y - 45, 701, 90), DEEP, EDGE)
            c.box((144, y - 26, 126, 52), SEA, FOAM)
            center(c, self.source_label(src), (207, y), 20, WHITE)
            wire = ((270, y), (301, y))
            pg.draw.line(c.screen, TRACE[data], *wire, 4)
            pg.draw.polygon(c.screen, TRACE[data], ((290, y - 7), (302, y), (290, y + 7)))
            c.box((441, y - 32, 234, 64), "#192d47", MINT if self.page == 1 else EDGE)
            storage_cell(c.screen, (558, y), (426, y), (688, y), (data, stored),
                         capture_phase(clock), large=True, inspector=True)
            delay = .83 if self.page == 2 and self.loop and index == self.loop[1] else 0
            if self.page != 1 and data is not None and age is not None and delay <= age < delay + .57:
                moving_bit(c.screen, ((426, y), (521, y)), data, (age - delay) / .57, size=6)
            for x, label, bit in ((365, "D" + pin, data), (751, "Q" + pin, stored)):
                ink = TRACE[bit]
                c.box((x - 62, y - 30, 124, 60), SEA, ink)
                center(c, label, (x - 31, y), 23, WHITE)
                center(c, "?" if bit is None else bit, (x + 26, y), 28, ink, True)

        if self.page == 2 and self.loop:
            origin, dest = self.loop
            bit = int(saved[origin])
            gutter = 372 if len(rows) == 2 else 293
            path = ((813, rows[origin]), (833, rows[origin]), (833, gutter),
                    (113, gutter), (113, rows[dest]), (143, rows[dest]))
            pg.draw.lines(c.screen, TRACE[bit], False, path, 3)
            y = rows[dest]
            pg.draw.polygon(c.screen, TRACE[bit], ((131, y - 7), (144, y), (131, y + 7)))
            if age is not None and 0 <= age < .83:
                moving_bit(c.screen, path, bit, age / .83, size=5)
        c.box((124, 486, 700, 62), DEEP)
        switches = "     ".join(f"{key} = {value}" for key, value in sample.switches)
        if switches:
            center(c, switches, (261, 517), 22, WHITE)
        else:
            center(c, "No buttons", (261, 517), 22, FOAM)
        if self.page == 1:
            clock_wave(c.screen, (411, 504, 127, 25), clock)
        else:
            c.box((411, 528, 127, 3), EDGE)
        title = ("Before the edge", "Clock rises", "Clock paused" if "?" in sample.d else "Waiting for Tick")[self.page]
        center(c, title, (680, 517), 21, MINT if self.page == 1 else WHITE)

    def summary(self, c):
        c.box((859, 213, 318, 351), SEA, EDGE)
        center(c, "Your signals", (1018, 248), 18, SUN, True)
        names = ("Old Q", "D at Tick", "D now")
        for i, bits in enumerate((self.before.q, self.before.d, self.now.d)):
            y = 305 + 80 * i
            lit = self.page == i
            rect = pg.Rect(875, y - 32, 286, 64)
            c.box(rect, DEEP, MINT if lit else EDGE)
            if lit:
                c.box((rect.x, rect.y, 5, rect.h), MINT)
            c.text(names[i], 895, y - 14, 22, MINT if lit else WHITE)
            for j, value in enumerate(bits):
                x = 1123 - (len(bits) - j - 1) * 49
                color = TRACE[None if value == "?" else int(value)]
                c.box((x - 20, y - 21, 40, 42), SEA, color)
                center(c, value, (x, y), 23, color, True)
        center(c, "Bit 1 first, then bit 0" if len(self.pins) == 2 else "One stored bit", (1018, 528), 19, FOAM)

    def dialogue(self, game, age):
        c = game.c
        title, line = self.guide()
        count = None if age is None or self.revealed else int(age * 46)
        speaking = count is not None and count < len(line)
        voice = (0, 1, 2, 1)[count // 4 % 4] if speaking else 0
        mood = ("think", "warm", "think")[self.page]
        if game.guide == six_seven.NAME:
            pose = six_seven.POINT if self.page != 1 else six_seven.CHEER
            actor = six_seven.sprite(pose, 127, True, mood=mood, voice=voice)
        else:
            pose = island_dancer.POINT if self.page != 1 else island_dancer.LEAP
            actor = island_dancer.sprite(pose, 133, mood=mood, voice=voice)
        c.screen.blit(actor, actor.get_rect(midbottom=(180, 725)))
        c.box(BUBBLE, PAPER, COPPER)
        pg.draw.polygon(c.screen, PAPER, ((291, 649), (255, 676), (291, 670)))
        c.text(title, 306, 606, 19, INK, True)
        wrap(c, line, (306, 641, 580, 78), 21, INK, 4, characters=count, dialogue=True)
        c.targets.append((BUBBLE, self.reveal))
        center(c, "Left / Right", (NEXT.centerx, 609), 20, FOAM)
