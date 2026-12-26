"""Try a clock edge on an isolated copy of the marked memory circuit."""

from typing import NamedTuple

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island import capture_pair
from battery_quest.island.gate_display import TRACE, capture_phase, moving_bit, storage_cell
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_pulse import clock_wave, paused_wave
from battery_quest.island.island_trials import undriven_clock_inputs
from battery_quest.island.practice_choice import choose


CHOICES = tuple(pg.Rect(138, 150 + i * 64, 176, 54) for i in range(3))
SOCKETS = tuple(pg.Rect(317, b.centery - 22, 44, 44) for b in CHOICES)
TICK = pg.Rect(941, 200, 193, 68)
ACTIONS = ("Open", "Set 0", "Set 1")
STEPS = 6


def capture_at(game, target):
    """Require a floating memory input. A connected but wrong bit is a different lesson."""
    circuit = game.circuit
    d = circuit.floating_input
    if (not d or circuit.fault_hole != target or game.pins.get(d) != target
            or game.marked_case or circuit.short or circuit.bare_leds or not game.live):
        return
    missing = undriven_clock_inputs(game.level.outputs, game.live)
    if d not in missing:
        return
    chips = {part.pins[0]: part.pins[1] for part in circuit.parts
             if part.label == "D flip-flop" and part.pins[1] in game.bits}
    if d not in chips:
        return
    peer = None
    if set(chips) == {"D1", "D0"}:
        other = "D0" if d == "D1" else "D1"
        peer = PracticeBit(other, chips[other], game.live.levels.get(other), game.bits[chips[other]])
    return CapturePractice(d, chips[d], game.bits[chips[d]], peer)


def tick_pressed(event):
    if event.type == pg.KEYDOWN:
        return (event.key == pg.K_t and not getattr(event, "repeat", False)
                and not getattr(event, "mod", 0) & (pg.KMOD_CTRL | pg.KMOD_ALT | pg.KMOD_GUI))
    return event.type == pg.MOUSEBUTTONDOWN and event.button == 1 and TICK.collidepoint(event.pos)


class Step(NamedTuple):
    action: str
    data: int | None
    saved: int


class PracticeBit:
    """Hold only the input and saved values at the time the guide opened."""

    def __init__(self, d, q, data, saved):
        self.d, self.q = d, q
        self.data, self.saved = data, saved
        self.history = [Step("Start", data, saved)]
        self.previous = None

    def record(self, action):
        if action == "Tick":
            self.saved = self.data
        self.history.append(Step(action, self.data, self.saved))
        if len(self.history) > STEPS:
            self.previous = self.history.pop(0)


class CapturePractice(PracticeBit):
    """The marked bit and its optional neighbor share a single practice clock."""

    def __init__(self, d, q, saved, peer):
        super().__init__(d, q, None, saved)
        self.peer = peer
        self.changed = None
        self.lines = capture_pair.prompts(self) if peer else (
            f"{d} is a memory input. It has no signal. {q} still holds {saved} from before.",
            f"Try Set {1 - saved}, then Tick. Can you change {d} while {q} stays the same?",
            f"Your board still holds {saved} at {q}. Follow the strip at {d}. Where does its signal stop?",
        )

    @property
    def cells(self):
        if not self.peer:
            return (self,)
        return (self, self.peer) if self.d == "D1" else (self.peer, self)

    @property
    def check_summary(self):
        if self.peer and self.peer.data is None:
            return "No signal at D1 and D0. Tick paused."
        return f"No signal at {self.d}. Tick paused."

    def event(self, c, page, event):
        if page != 1:
            return False
        index = choose(event, capture_pair.BUTTONS) if self.peer else choose(event, CHOICES, SOCKETS)
        if index is not None:
            row, option = divmod(index, 3)
            cell = self.cells[row]
            cell.data = (None, 0, 1)[option]
            button = (capture_pair.BUTTONS if self.peer else CHOICES)[index]
            action = ACTIONS[option]
            if self.peer:
                action = f"{cell.d} open" if cell.data is None else f"{cell.d} = {cell.data}"
        elif tick_pressed(event):
            action = "Paused" if any(cell.data is None for cell in self.cells) else "Tick"
            button = TICK
        else:
            return False
        for cell in self.cells:
            cell.record(action)
        self.changed = c.animation_time
        c.press(button.center)
        return True

    def reply(self):
        if self.peer:
            return capture_pair.reply(self.cells)
        action = self.history[-1].action
        if action == "Paused":
            return Reaction(f"Tick paused. The game needs a 0 or 1 at {self.d}. {self.q} still holds {self.saved}.", "!")
        if action == "Open":
            return Reaction(f"The ? means there's no bit at {self.d}. What happened to the bit at {self.q}?", "?")
        if action == "Tick":
            before = self.history[-2].saved
            if before == self.saved:
                return Reaction(f"Tick copied {self.data}. {self.q} already held that bit, so it looks the same.")
            return Reaction(f"At the green arrow, Tick copied {self.data} from {self.d}. "
                            f"{self.q} changed from {before} to {self.saved}.")
        return Reaction(f"{self.d} now reads {self.data}. {self.q} still holds {self.saved}. What will Tick do?", "?")

    def draw(self, c, page, age):
        if page != 1:
            return False
        elapsed = None if c.reduced_motion or self.changed is None else c.animation_time - self.changed
        c.box((97, 72, 1086, 488), DEEP, MINT)
        c.box((105, 80, 1070, 472), SEA, EDGE)
        if self.peer:
            capture_pair.draw(c, self.cells, TICK, elapsed)
            return True
        c.text("Hold a bit", 142, 107, 22, SUN, True)
        c.text("One practice chip   •   Your board stays paused", 630, 104, 21, WHITE)
        self.chip(c, elapsed)
        self.trace(c, elapsed)
        return True

    def chip(self, c, age):
        action = self.history[-1].action
        selected = (None, 0, 1).index(self.data)
        for i, (button, socket) in enumerate(zip(CHOICES, SOCKETS, strict=True)):
            hot = selected == i
            c.game_button(button, f"[{i + 1}] {ACTIONS[i]}", None,
                          GOLD if hot else TILE, INK if hot else WHITE, primary=True)
            pg.draw.circle(c.screen, WHITE if socket.collidepoint(c.pointer) else EDGE, socket.center, 9)
            pg.draw.circle(c.screen, DEEP, socket.center, 5)
        # The selected practice lead is physically separated from the input when open.
        start = SOCKETS[selected].center
        path = (start, (371, start[1]), (371, 235), (443, 235))
        pg.draw.lines(c.screen, TRACE[self.data], False, path, 5)
        if self.data is None:
            c.box((390, 229, 24, 12), SEA)
            for x in (386, 414):
                pg.draw.circle(c.screen, FOAM, (x, 235), 5)
        for x in range(453, 891, 53):
            for y in (147, 319):
                c.box((x, y, 20, 16), FOAM, DEEP)
        c.box((418, 157, 488, 168), DEEP, EDGE)
        c.box((424, 163, 476, 156), "#132743", "#637491")
        center(c, "D flip-flop", (662, 184), 17, "#c997f5", True)

        # Copy immediately at Tick and let the captured bit travel toward the saved output.
        phase = capture_phase(age) if action == "Tick" else None
        storage_cell(c.screen, (662, 235), (543, 235), (781, 235), (self.data, self.saved), phase, large=True)
        if self.data is not None and action != "Tick" and age is not None and age < .43:
            moving_bit(c.screen, (*path, (634, 235)), self.data, age / .43, size=6)
        for x, pin, value, name in ((493, self.d, self.data, "Input"), (831, self.q, self.saved, "Saved")):
            c.box((x - 50, 198, 100, 74), DEEP, TRACE[value])
            center(c, f"{pin} = {'?' if value is None else value}", (x, 233), 25, TRACE[value])
            center(c, name, (x, 293), 20, WHITE)
        if self.data is None:
            paused_wave(c.screen, (608, 275, 108, 23), age)
        elif action == "Tick":
            clock_wave(c.screen, (608, 275, 108, 23), age)
        else:
            c.box((608, 297, 108, 3), EDGE)
        c.game_button(TICK, "Tick [T]", None, MINT, INK, primary=True)
        note = {"Start": "Needs a bit", "Open": "Needs a bit", "Paused": "Clock paused", "Tick": "Copied"}
        center(c, note.get(action, "Ready"), (TICK.centerx, 295), 21, FOAM if self.data is None else MINT)

    def trace(self, c, age):
        """Align each change of Q with a rising edge. Time here is measured in player moves."""
        c.box((132, 355, 1017, 183), DEEP, EDGE)
        for y, name in ((376, "Moves"), (416, self.d + " in"), (462, "Tick"), (508, self.q + " saved")):
            center(c, name, (208, y), 20, SUN if y == 376 else WHITE)
        if len(self.history) <= 3:
            trace_key(c)
        before = self.previous
        width = 142
        for i, step in enumerate(self.history):
            x = 290 + i * width
            last = i == len(self.history) - 1
            if last:
                c.box((x, 360, width, 173), SEA, MINT)
            else:
                c.box((x, 360, 2, 173), EDGE)
            center(c, step.action, (x + width // 2, 378), 19, MINT if last else FOAM)
            if step.action == "Tick":
                clock_wave(c.screen, (x, 452, width, 20), age if last else None)
            elif step.action == "Paused":
                paused_wave(c.screen, (x, 452, width, 20), age if last else None)
            else:
                c.box((x, 471, width, 3), EDGE)
            for y, bit, previous in ((416, step.data, before.data if before else None),
                                     (508, step.saved, before.saved if before else None)):
                draw_bit(c, x, y, width, previous, bit)
            before = step


def trace_key(c):
    """Use the empty end of the chart to teach its symbols before the first few moves."""
    c.box((759, 371, 365, 150), SEA, EDGE)
    center(c, "Read the lines", (942, 395), 20, SUN)
    c.box((789, 448, 45, 4), TRACE[0])
    c.box((833, 422, 4, 30), FOAM)
    c.box((836, 422, 45, 4), TRACE[1])
    c.text("1   High", 914, 411, 20, TRACE[1])
    c.text("0   Low", 914, 438, 20, TRACE[0])
    clock_wave(c.screen, (789, 478, 92, 21))
    c.text("Arrow   •   Copy now", 914, 476, 19, WHITE)


def draw_bit(c, x, y, width, previous, bit):
    """Break the trace at unknown samples. Label both heights for color-independent reading."""
    edge = x + width // 4
    mark = x + width * 2 // 3
    if previous is not None:
        start = y + (9 if previous == 0 else -9)
        pg.draw.line(c.screen, TRACE[previous], (x, start), (edge, start), 3)
    if bit is None:
        center(c, "?", (mark, y), 22, FOAM, True)
        return
    end = y + (9 if bit == 0 else -9)
    if previous is not None:
        pg.draw.line(c.screen, TRACE[bit], (edge, start), (edge, end), 3)
    pg.draw.line(c.screen, TRACE[bit], (edge, end), (x + width, end), 3)
    c.box((mark - 14, end - 13, 28, 26), DEEP)
    center(c, bit, (mark, end), 17, TRACE[bit], True)
