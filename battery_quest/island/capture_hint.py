"""Try a clock edge on an isolated copy of the marked memory circuit."""

import pygame as pg

from battery_quest.common.console import GOLD, MINT, TILE, WHITE
from battery_quest.island import capture_display, capture_pair, capture_review
from battery_quest.island.bit_trace import Step
from battery_quest.island.gate_display import TRACE, capture_phase, moving_bit, storage_cell
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, center
from battery_quest.island.island_pulse import clock_wave, paused_wave
from battery_quest.island.island_trials import open_memory_pin, undriven_clock_inputs
from battery_quest.island.practice_choice import choose, draw_choice


CHOICES = tuple(pg.Rect(48, 95 + i * 83, 211, 70) for i in range(3))
SOCKETS = tuple(pg.Rect(265, b.centery - 32, 64, 64) for b in CHOICES)
TICK = pg.Rect(1002, 166, 230, 90)
ACTIONS = ("Open", "Set 0", "Set 1")
STEPS = 6


def capture_at(game, target):
    """Require a floating memory input. A connected but wrong bit is a different lesson."""
    circuit = game.circuit
    d = open_memory_pin(circuit, target)
    if not d or game.marked_case or not game.live:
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
        self.review = self.reviewed_at = None
        self.chart_visible = False
        self.lines = capture_pair.prompts(self) if peer else (
            f"{d} is a memory input. It has no signal. {q} still holds {saved} from before.",
            f"Try Set {1 - saved}. Which changes first, the input {d} or the saved bit {q}?",
            f"{q} still holds {saved}. Trace {d}. Where does its signal stop?",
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
        if self.chart_visible:
            move = capture_review.choose_move(c, event, len(self.history), self.review)
            if move is not None:
                self.review = move
                self.reviewed_at = c.animation_time
                return True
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
        self.review = None
        self.chart_visible = False  # A queued click must not read a column that just scrolled away.
        self.changed = c.animation_time
        c.press(button.center)
        return True

    def reply(self):
        if self.review is not None:
            return capture_review.explain(self.cells, self.review)
        if self.peer:
            return capture_pair.reply(self.cells)
        action = self.history[-1].action
        if action == "Paused":
            return Reaction(f"Tick paused. The game needs a 0 or 1 at {self.d}. {self.q} still holds {self.saved}.", "!")
        if action == "Open":
            return Reaction(f"The ? means no bit at {self.d}. What did {self.q} keep?", "?")
        if action == "Tick":
            before = self.history[-2].saved
            if before == self.saved:
                return Reaction(f"Tick copied {self.data}. {self.q} already held that bit, so it looks the same.")
            return Reaction(f"At the green arrow, Tick copied {self.data} from {self.d}. "
                            f"{self.q} changed from {before} to {self.saved}.")
        return Reaction(f"{self.d} is {self.data}. {self.q} still holds {self.saved}. What will Tick save?", "?")

    def draw(self, c, page, age):
        if page != 1:
            self.chart_visible = False
            self.review = None
            return False
        elapsed = None if c.reduced_motion or self.changed is None else c.animation_time - self.changed
        capture_display.frame(c, self.peer is not None, self.review, len(self.history))
        if self.peer:
            capture_pair.draw(c, self.cells, TICK, elapsed)
        else:
            self.chip(c, elapsed)
        since = None if c.reduced_motion or self.review is None else c.animation_time - self.reviewed_at
        capture_display.history(c, self.cells, elapsed, self.review, since)
        self.chart_visible = True
        return True

    def chip(self, c, age):
        action = self.history[-1].action
        selected = (None, 0, 1).index(self.data)
        for i, (button, socket) in enumerate(zip(CHOICES, SOCKETS, strict=True)):
            draw_choice(c, button, i + 1, ACTIONS[i], GOLD if selected == i else TILE, contact=socket)
            pg.draw.circle(c.screen, WHITE if socket.collidepoint(c.pointer) else EDGE, socket.center, 13)
            pg.draw.circle(c.screen, DEEP, socket.center, 8)

        for x in range(413, 960, 64):
            for y in (91, 317):
                c.box((x, y, 24, 18), FOAM, DEEP)
        capture_display.panel(c, (382, 105, 598, 216), DEEP)
        capture_display.panel(c, (389, 112, 584, 202), "#132743", "#637491")
        center(c, "D flip-flop", (681, 142), 26, "#c997f5", True)
        # The practice lead stops at a visible gap while the input is open.
        start = SOCKETS[selected].center
        path = (start, (345, start[1]), (345, 213), (413, 213))
        pg.draw.lines(c.screen, TRACE[self.data], False, path, 5)
        if self.data is None:
            c.box((355, 206, 20, 14), SEA)
            for x in (354, 376):
                pg.draw.circle(c.screen, FOAM, (x, 213), 5)

        # Only the bit captured at Tick travels out of the storage cell.
        phase = capture_phase(age) if action == "Tick" else None
        storage_cell(c.screen, (681, 213), (561, 213), (801, 213), (self.data, self.saved), phase, large=True)
        if self.data is not None and action != "Tick" and age is not None and age < .43:
            moving_bit(c.screen, (*path, (654, 213)), self.data, age / .43, size=6)
        for x, pin, value, name in ((483, self.d, self.data, "Input"), (879, self.q, self.saved, "Saved")):
            capture_display.pin(c, x, 213, pin, value)
            center(c, name, (x, 278), 31, WHITE)
        if self.data is None:
            paused_wave(c.screen, (605, 262, 152, 31), age)
        elif action == "Tick":
            clock_wave(c.screen, (605, 262, 152, 31), age)
        else:
            c.box((605, 292, 152, 3), EDGE)
        draw_choice(c, TICK, "T", "Tick", MINT, picture="clock-edge")
        note = {"Start": "Needs a bit", "Open": "Needs a bit", "Paused": "Clock paused", "Tick": "Copied"}
        center(c, note.get(action, "Ready"), (TICK.centerx, 296), 31, FOAM if self.data is None else MINT)
