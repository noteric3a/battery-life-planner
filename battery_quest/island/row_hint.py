"""Try the checked circuit's truth-table readings without touching the live controls."""

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, RED, TILE, WHITE
from battery_quest.island.fixture_names import fixture_name
from battery_quest.island.fixtures import capture_frame, flash_state
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_parts import mounted_fixture
from battery_quest.island.practice_choice import choose


RESET = pg.Rect(981, 77, 210, 56)
MEMORY = "#d7baff"
READOUT = "#142e47"


def row_at(game, target):
    """The marker can be several wires away from the first mismatched output."""
    case, circuit = game.marked_case, game.circuit
    if (not case or circuit.failed_cases.get(case.inputs) is not case
            or target != game.pins[case.pin]):
        return
    return RowPractice(circuit, case)


class RowPractice:
    """Keep the selected test fixed. A second row can explore one change at a time."""

    def __init__(self, circuit, case):
        level = circuit.lesson
        self.inputs = level.inputs.split()
        self.rows = {r.inputs: r for r in circuit.rows}
        self.checked = self.preview = self.rows[case.inputs]
        self.output = self.checked.first_difference(level.outputs)[0]
        self.column = level.outputs.index(self.output)
        self.lamp = next((m for m in circuit.parts if m.led and m.pins[0] == self.output), None)
        count = len(self.inputs)
        pitch = min(136, 436 // count)
        self.controls = tuple(pg.Rect(412 + (2 * i - count) * pitch // 2 + 5, 347, pitch - 10, 133)
                              for i in range(count))
        self.previous = self.changed = None
        self.memory = "Q0" in self.inputs
        self.selector = self.lamp is not None and self.lamp.fixture == "signpost"
        prompt = "Try a different saved bit" if self.memory else "Flip a switch in the bottom row"
        if self.selector:
            prompt = "Try changing C, the selector"
            clue = f"Look at {case.pin}. When C picks A, what should happen if only B changes?"
        elif circuit.program_fault:
            clue = "A reaches the Nano. What should E do when A changes? After this, try P to compare programs."
        elif case.pin in self.inputs:
            clue = f"Look at {case.pin}. Is anything listening to it? Where would you expect its signal to go?"
        elif case.pin.startswith("D"):
            clue = f"Look at {case.pin} just before Tick. Which signal is waiting there?"
        elif case.pin == self.output:
            clue = f"Start at {case.pin}. Which signal reaches it? Try tracing the path backwards."
        else:
            clue = f"Look at {case.pin}. Which signal reaches it? When should {self.output} change?"
        self.lines = (case.result, f"{prompt}. Does {self.output} change with the goal?", clue)

    def event(self, c, page, event):
        if page != 1:
            return False
        index = choose(event, self.controls)
        if index is not None:
            bits = self.preview.inputs
            key = bits[:index] + ("0" if bits[index] == "1" else "1") + bits[index + 1:]
            button = self.controls[index]
        elif ((event.type == pg.KEYDOWN and event.key == pg.K_r and not getattr(event, "repeat", False)
               and not getattr(event, "mod", 0) & (pg.KMOD_CTRL | pg.KMOD_ALT | pg.KMOD_GUI))
              or (event.type == pg.MOUSEBUTTONDOWN and event.button == 1 and RESET.collidepoint(event.pos))):
            key, button = self.checked.inputs, RESET
        else:
            return False
        self.previous, self.preview = self.preview, self.rows[key]
        self.changed = c.animation_time
        c.press(button.center)
        return True

    def reply(self):
        """Compare the two visible rows, including after a series of changes."""
        before, after, j = self.checked, self.preview, self.column
        changes = [pin for pin, a, b in zip(self.inputs, before.inputs, after.inputs, strict=True) if a != b]
        if not changes:
            return Reaction("Both rows show the original test again. Try changing just one bit.", "?")
        actual, goal = after.actual[j], after.target[j]
        if actual == "!":
            return Reaction(f"{self.output} is unsafe here. The game keeps the light off to protect it.", "!")
        if actual == "?":
            return Reaction(f"{self.output} has no reading here. A missing reading is different from 0.", "?")
        if len(changes) > 1:
            result = "matches" if actual == goal else "differs from"
            return Reaction(f"{len(changes)} bits changed. {self.output} {result} the goal below. Try switching just one back.", "?")
        pin = changes[0]
        moves = before.actual[j] != actual
        wanted = before.target[j] != goal
        if moves != wanted:
            if wanted:
                return Reaction(f"The goal changed with {pin}, but {self.output} stayed at {actual}. Where does {pin} lead?")
            return Reaction(f"{self.output} changed with {pin}. The goal stayed at {goal}. Which path did {pin} take?")
        observation = f"Both changed with {pin}." if moves else f"Neither changed with {pin}."
        return Reaction(f"{observation} {self.output} still differs from the goal. What do you notice?", "?")

    def draw(self, c, page, age):
        if page != 1:
            return False
        elapsed = None if c.reduced_motion or self.changed is None else c.animation_time - self.changed
        c.box((53, 51, 1174, 533), DEEP, MINT)
        c.box((61, 59, 1158, 517), SEA, EDGE)
        c.text("Spot the change", 94, 92, 25, SUN, True)
        subject = fixture_name(self.lamp) if self.lamp else "Memory input"
        center(c, f"{self.output}   /   {subject}", (730, 106), 29, WHITE)
        c.game_button(RESET, "Reset [R]", None, TILE, WHITE, primary=True)
        c.box((88, 145, 1104, 3), EDGE)
        for x, heading in ((749, f"Your {self.output}"), (957, "Goal"), (1130, "Match?")):
            center(c, heading, (x, 179), 22, WHITE, True)
        for name, button in zip(self.inputs, self.controls, strict=True):
            center(c, name, (button.centerx, 179), 23, MEMORY if name.startswith("Q") else WHITE, True)

        for i, row in enumerate((self.checked, self.preview)):
            y = 261 if not i else 414
            band = pg.Rect(84, y - 59, 1112, 118) if not i else pg.Rect(84, y - 78, 1112, 156)
            c.box(band, DEEP, GOLD if i else EDGE)
            center(c, "Try" if i else "Checked", (140, y), 24, SUN if i else FOAM)
            for j, (pin, button) in enumerate(zip(self.inputs, self.controls, strict=True)):
                x = button.centerx
                saved = pin.startswith("Q")
                if i:
                    c.game_button(button, "", None, TILE)
                    if row.inputs[j] != self.checked.inputs[j]:
                        pg.draw.rect(c.screen, GOLD, button.inflate(-4, -4), 3)
                    center(c, f"[{j + 1}]", (x, y + 40), 19, WHITE, True)
                phase = elapsed if i and self.previous and row.inputs[j] != self.previous.inputs[j] else None
                draw_input(c, x, y - 14 if i else y, row.inputs[j], saved, phase)
            for x, field in ((749, "actual"), (957, "target")):
                bit = getattr(row, field)[self.column]
                changed = i and self.previous and bit != getattr(self.previous, field)[self.column]
                draw_reading(c, self.lamp, x, y, row, bit, elapsed if changed else None)
            match = row.actual[self.column] == row.target[self.column]
            draw_match(c, 1130, y, match, elapsed if i else None)

        keys = "1" if len(self.inputs) == 1 else f"1–{len(self.inputs)}"
        if self.selector:
            selector = self.preview.levels["C"]
            hint = f"Preview    •    C = {selector} picks {'B' if selector else 'A'} for the goal."
        else:
            hint = "Q = saved bit. Preview only. No Tick." if self.memory else "Preview only. Your board stays put."
        c.text(f"Tap a bit or press {keys}", 97, 518, 25, WHITE)
        center(c, hint, (916, 533), 24, FOAM)
        return True


def draw_input(c, x, y, bit, saved, elapsed):
    """Switch levers slide. A saved Q is a separate sample, never a board switch."""
    value = int(bit)
    tint = MEMORY if saved else MINT
    ink = tint if value else WHITE
    if saved:
        if elapsed is not None:
            y -= max(0, round(5 * (1 - abs(elapsed / .13 - 1))))
        for dx in (-25, 0, 25):
            c.box((x + dx - 4, y - 36, 8, 72), FOAM)
        c.box((x - 39, y - 29, 78, 58), DEEP)
        pg.draw.rect(c.screen, tint, (x - 36, y - 26, 72, 52), 3)
        center(c, bit, (x, y + 2), 26, ink, True)
        return
    slide = 1 if elapsed is None else 1 - (1 - min(1, elapsed / .19)) ** 3
    offset = round((2 * value - 1) * 20 * (2 * slide - 1))
    c.box((x - 40, y - 32, 80, 64), "#061725")
    c.box((x - 37, y - 28, 74, 56), "#175d59" if value else "#315570")
    c.box((x + offset - 17, y - 24, 34, 48), ink)
    c.box((x + offset - 17, y + 18, 34, 6), "#409989" if value else "#98b4cb")
    center(c, bit, (x + offset, y - 2), 21, INK, True)


def draw_reading(c, lamp, x, y, row, bit, age):
    """Use the real level artwork or show the data waiting at a memory input."""
    ink = MINT if bit == "1" else FOAM if bit == "0" else RED
    panel = pg.Rect(x - 98, y - 53, 196, 106)
    c.box(panel, READOUT, EDGE)
    if age is not None and age < .36:
        pg.draw.rect(c.screen, ink, panel, 4 if age < .2 else 2)
    if bit in "?!":
        center(c, bit, (x, y - 15), 28, ink, True)
        center(c, "Unsafe" if bit == "!" else "No reading", (x, y + 22), 25, WHITE)
        return
    if lamp:
        state = (bit == "1", capture_frame(age) if bit == "1" else 0, flash_state(lamp, row)[1])
        art = mounted_fixture(lamp, state, (108, 72))
        c.screen.blit(art, art.get_rect(center=(x - 35, y)))
        label = "On" if bit == "1" else "Off"
    else:
        # A level at D is not yet the stored Q. Show it waiting at the chip edge.
        c.box((x - 86, y - 37, 91, 74), DEEP, EDGE)
        level = y - 18 if bit == "1" else y + 18
        c.box((x - 75, level - 3, 61, 6), ink)
        c.box((x - 16, y - 29, 8, 58), MEMORY)
        label = "High" if bit == "1" else "Low"
    center(c, bit, (x + 53, y - 14), 28, ink, True)
    center(c, label, (x + 53, y + 22), 25, WHITE)


def draw_match(c, x, y, match, age):
    """A match refers only to this output on this row, never to the whole solution."""
    tint = MINT if match else RED
    rise = 0 if age is None else max(0, round(7 * (1 - abs(age / .15 - 1))))
    y -= rise
    pg.draw.circle(c.screen, tint, (x, y), 32)
    if match:
        pg.draw.lines(c.screen, INK, False, ((x - 17, y), (x - 4, y + 13), (x + 17, y - 12)), 8)
    else:
        for sign in (-1, 1):
            pg.draw.line(c.screen, INK, (x - 13, y + sign * 13), (x + 13, y - sign * 13), 8)
