"""Try the checked circuit's truth-table readings without touching the live controls."""

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, MINT, RED, TILE, WHITE
from battery_quest.island import message_receiver
from battery_quest.island.fixture_names import fixture_name
from battery_quest.island.fixtures import capture_frame, flash_state
from battery_quest.island.guide_buttons import keycap
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_parts import mounted_fixture
from battery_quest.island.practice_choice import choose, draw_choice


RESET = pg.Rect(981, 77, 210, 56)
MEMORY = "#d7baff"
READOUT = "#142e47"


def row_at(game, target):
    """The marker can be several wires away from the first mismatched output."""
    case, circuit = game.marked_case, game.circuit
    if (not case or circuit.failed_cases.get(case.inputs) is not case
            or target != game.pins[case.pin]):
        return
    return RowPractice(circuit, case, game.live, sos_cache=game.number == 48)


def flip_bit(bits, index):
    return bits[:index] + ("0" if bits[index] == "1" else "1") + bits[index + 1:]


class RowPractice:
    """Keep the selected test fixed. A second row can explore one change at a time."""

    def __init__(self, circuit, case, live=None, *, sos_cache=False):
        level = circuit.lesson
        self.inputs = level.inputs.split()
        self.rows = {r.inputs: r for r in circuit.rows}
        self.checked = self.preview = self.rows[case.inputs]
        self.on_board = live.inputs if live and live.inputs != self.checked.inputs else None
        self.outputs = level.outputs
        self.lamps = {m.pins[0]: m for m in circuit.parts if m.led}
        first = self.checked.first_difference(self.outputs)[0]
        self.column = self.initial = self.outputs.index(first)
        n = len(self.outputs)
        self.tabs = tuple(pg.Rect(646 + (2 * i - n) * 76, 504, 140, 60)
                          for i in range(n)) if n > 1 else ()
        count = len(self.inputs)
        pitch = min(136, 436 // count)
        self.controls = tuple(pg.Rect(412 + (2 * i - count) * pitch // 2 + 5, 347, pitch - 10, 133)
                              for i in range(count))
        self.previous = self.changed = None
        self.memory = "Q0" in self.inputs
        self.selector = self.lamp is not None and self.lamp.fixture == "signpost"
        self.sos_next = sos_cache and self.output == "D0"
        prompt = "Try a different saved bit" if self.memory else "Flip a switch in the bottom row"
        if self.selector:
            setting, picked = self.selector_pick(self.checked)
            prompt = f"Keep C at {setting}. Change {picked}"
            clue = f"The check asked for {picked}. Follow {case.pin}. What reaches {self.output}?"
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
        question = "Which outputs match below?" if self.tabs else f"Does {self.output} change with the goal?"
        if self.sos_next:
            prompt = self.sos_prompt()
            question = "Does D0 follow the goal?"
        self.lines = (case.result, f"{prompt}. {question}", clue)

    def sos_prompt(self):
        """Suggest one change that separates the goal from the tested signal."""
        checked = self.checked
        j = self.initial
        if checked.actual[j] in "01":
            for pin in ("Q0", "A", "B"):
                trial = self.rows[flip_bit(checked.inputs, self.inputs.index(pin))]
                if trial.target[j] != checked.target[j] and trial.actual[j] == checked.actual[j]:
                    return f"Change just {pin}"
        return "Change one bit"

    def practice_line(self, page):
        """Describe the retained SOS preview when the player returns to it."""
        if self.sos_next and page == 1:
            return self.reply().line

    def selector_pick(self, row):
        """Describe the requested route for this row of inputs."""
        setting = row.inputs[self.inputs.index("C")]
        return setting, "A" if setting == "0" else "B"

    @property
    def output(self):
        return self.outputs[self.column]

    @property
    def lamp(self):
        return self.lamps.get(self.output)

    @property
    def matches(self):
        return tuple(a == b for a, b in zip(self.preview.actual, self.preview.target, strict=True))

    def draw_tested_row(self, c, box, age):
        """Put the captured test beside its result without replacing the visible circuit."""
        row = self.checked
        pin = self.outputs[self.initial]
        lamp = self.lamps.get(pin)
        pitches = tuple(62 if len(pin) > 1 else 44 for pin in self.inputs)
        left_width = min(max(236, 112 + sum(pitches)), box.width - 242)
        left = pg.Rect(box.x, box.y + 5, left_width, box.height - 12)
        center_y = left.y + 18 if self.on_board else left.centery
        self.draw_tested_inputs(c, left, center_y, "Tested", row.inputs, pitches)
        if self.on_board:
            self.draw_tested_inputs(c, left, left.bottom - 17, "Board now", self.on_board, pitches, current=True)
        # Only the tested inputs point to the readings. The second line names the board's switches.
        x = left.right + 5
        pg.draw.polygon(c.screen, DEEP, [(x, center_y - 5), (x + 8, center_y), (x, center_y + 5)])
        width = (box.right - x - 23) // 2
        yours = pg.Rect(x + 16, left.y, width, left.height)
        goal = yours.move(width + 7, 0)
        draw_tested_result(c, yours, f"Tested {pin}", lamp, row, row.actual[self.initial], age)
        draw_tested_result(c, goal, "Goal", lamp, row, row.target[self.initial], None)

    def draw_tested_inputs(self, c, area, y, name, bits, pitches, *, current=False):
        ink = DEEP if current else INK
        label_width = min(112, area.width - sum(pitches))
        board_text.show(c, (area.x, y - 15, label_width - 4, 30), name, ink, 23)
        extra = (area.width - label_width - sum(pitches)) // max(1, len(pitches))
        x = area.x + label_width
        for index, (pin, bit, pitch) in enumerate(zip(self.inputs, bits, pitches, strict=True)):
            tile = pg.Rect(x, y - 15, pitch + extra - 4, 30)
            x += pitch + extra
            different = self.on_board and self.on_board[index] != self.checked.inputs[index]
            c.box(tile, READOUT, SUN if different and not current else EDGE)
            tint = MEMORY if pin.startswith("Q") else FOAM
            value = tile.right - 12
            board_text.show(c, (tile.x + 3, tile.y, tile.width - 25, tile.height), pin, tint, 18, centered=True)
            c.box((value - 9, y - 11, 18, 22), MINT if bit == "1" else "#adc2d7")
            center(c, bit, (value, y), 19, INK, True)

    def event(self, c, page, event):
        if page != 1:
            return False
        keydown = event.type == pg.KEYDOWN
        mods = getattr(event, "mod", 0)
        if keydown and (getattr(event, "repeat", False) or mods & (pg.KMOD_CTRL | pg.KMOD_ALT | pg.KMOD_GUI)):
            return False
        click = event.type == pg.MOUSEBUTTONDOWN and event.button == 1
        tab = None
        if click:
            tab = next((i for i, rect in enumerate(self.tabs) if rect.collidepoint(event.pos)), None)
        elif self.tabs and keydown and event.key == pg.K_TAB:
            step = -1 if mods & pg.KMOD_SHIFT else 1
            tab = (self.column + step) % len(self.tabs)
        if tab is not None:
            self.column = tab
            c.press(self.tabs[tab].center)
            return True
        index = choose(event, self.controls)
        if index is not None:
            key = flip_bit(self.preview.inputs, index)
            button = self.controls[index]
        elif (keydown and event.key == pg.K_r) or (click and RESET.collidepoint(event.pos)):
            key, button = self.checked.inputs, RESET
            self.column = self.initial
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
        actual, goal = after.actual[j], after.target[j]
        if actual == "!":
            return Reaction(f"{self.output} is unsafe here. The game keeps the light off to protect it.", "!")
        if actual == "?":
            return Reaction(f"{self.output} has no reading here. A missing reading is different from 0.", "?")
        moves = before.actual[j] != actual
        wanted = before.target[j] != goal
        sos_data = self.sos_next and j == self.initial
        if sos_data and not changes:
            return Reaction(self.lines[1], "?")
        if sos_data and len(changes) == 1 and before.actual[j] in "01" and moves != wanted:
            pin = changes[0]
            if wanted:
                return Reaction(f"Goal changed with {pin}. D0 stayed at {actual}.")
            return Reaction(f"D0 changed with {pin}. Goal stayed at {goal}.")
        if self.tabs and actual == goal and not (sos_data and len(changes) > 1):
            if after.passed:
                return Reaction("This row matches. Which output differs in the top row?")
            other = after.first_difference(self.outputs)[0]
            return Reaction(f"{self.output} matches on the bottom row. Look at {other}. What’s different?", "?")
        if not changes:
            if self.tabs:
                return Reaction(f"{self.output} differs in this test. What happens if you change just one bit?", "?")
            return Reaction("Both rows show the original test again. Try changing just one bit.", "?")
        if len(changes) > 1:
            result = "matches" if actual == goal else "differs from"
            return Reaction(f"{len(changes)} bits changed. {self.output} {result} the goal below. Try switching just one back.", "?")
        pin = changes[0]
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
        keys = "1" if len(self.inputs) == 1 else f"1–{len(self.inputs)}"
        prompt = f"Tap a bit or press {keys}"
        hint = "Q = saved bit. Preview only. No Tick." if self.memory else "Preview only. Your board stays put."
        top = 16 if self.tabs else 0
        c.text("Spot the change", 94, 92 - top, 25, SUN, True)
        subject = fixture_name(self.lamp) if self.lamp else "Memory input"
        center(c, f"{self.output}   /   {subject}", (730, 106 - top), 29, WHITE)
        if self.tabs:
            c.text(prompt, 94, 109, 24, WHITE)
            center(c, hint, (730, 123), 22, FOAM)
        draw_choice(c, RESET, "R", "Reset", picture="undo")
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
                    cap = keycap(str(j + 1))
                    c.screen.blit(cap, cap.get_rect(center=(x, y + 40)))
                phase = elapsed if i and self.previous and row.inputs[j] != self.previous.inputs[j] else None
                draw_input(c, x, y - 14 if i else y, row.inputs[j], saved, phase)
            for x, field in ((749, "actual"), (957, "target")):
                bit = getattr(row, field)[self.column]
                changed = i and self.previous and bit != getattr(self.previous, field)[self.column]
                draw_reading(c, self.lamp, x, y, row, bit, elapsed if changed else None)
            match = row.actual[self.column] == row.target[self.column]
            draw_match(c, 1130, y, match, elapsed if i else None)

        if self.tabs:
            self.draw_outputs(c)
            return True
        if self.selector:
            setting, picked = self.selector_pick(self.preview)
            hint = f"Preview    •    C = {setting} picks {picked} for the goal."
        c.text(prompt, 97, 518, 25, WHITE)
        center(c, hint, (916, 533), 24, FOAM)
        return True

    def draw_outputs(self, c):
        """Keep every Try result visible while the two large readings follow one pin."""
        matches = self.matches
        center(c, "Try matches", (159, 534), 23, SUN)
        center(c, f"{sum(matches)} / {len(matches)}", (282, 534), 27, WHITE)
        center(c, "Next output [Tab]", (1080, 534), 24, WHITE)
        for pin, button, match in zip(self.outputs, self.tabs, matches, strict=True):
            selected = pin == self.output
            c.game_button(button, "", None, GOLD if selected else TILE)
            x, y = button.center
            center(c, pin, (x - 24, y), 24, INK if selected else WHITE, True)
            badge(c, x + 34, y, match, 5)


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


def draw_tested_result(c, rect, name, lamp, row, bit, age):
    """Show the reported state, including unsafe and unknown values."""
    c.box(rect, READOUT, EDGE)
    if age is not None and 0 <= age < .36:
        pg.draw.rect(c.screen, SUN, rect, 3 if age < .2 else 2)
    board_text.show(c, (rect.x + 4, rect.y + 2, rect.w - 8, 29),
                    name, WHITE, 22, centered=True)
    area = pg.Rect(rect.x + 4, rect.y + 32, rect.w - 8, rect.h - 36)
    if lamp and bit in "01":
        # Use the fixture from this level so the result matches the one on the board.
        state = (bit == "1", 0, flash_state(lamp, row)[1])
        art = mounted_fixture(lamp, state, (48, 36))
        c.screen.blit(art, art.get_rect(midleft=area.midleft))
        area.x += 49
        area.width -= 49
        if lamp.fixture == "message_receiver":
            label = f"{message_receiver.STATES[bit]} ({bit})"
        else:
            label = "1 On" if bit == "1" else "0 Off"
    else:
        label = {"1": "1 High", "0": "0 Low", "?": "No reading", "!": "Unsafe"}[bit]
    tint = MINT if bit == "1" else FOAM if bit == "0" else RED
    board_text.show(c, area, label, tint, 23, centered=True)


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
        if lamp.fixture == "message_receiver":
            art = mounted_fixture(lamp, state, (92, 64))
            c.screen.blit(art, art.get_rect(center=(x - 45, y)))
            center(c, bit, (x + 50, y - 14), 28, ink, True)
            board_text.show(c, (x + 8, y + 4, 84, 36), message_receiver.STATES[bit], WHITE, 25, centered=True)
            return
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
    rise = 0 if age is None else max(0, round(7 * (1 - abs(age / .15 - 1))))
    badge(c, x, y - rise, match, 8)


def badge(c, x, y, match, unit):
    pg.draw.circle(c.screen, MINT if match else RED, (x, y), unit * 4)
    d = round(unit * 1.6)
    if match:
        pg.draw.lines(c.screen, INK, False, ((x - 2 * unit, y), (x - unit // 2, y + d),
                                           (x + 2 * unit, y - d)), unit)
    else:
        for sign in (-1, 1):
            pg.draw.line(c.screen, INK, (x - d, y + sign * d), (x + d, y - sign * d), unit)
