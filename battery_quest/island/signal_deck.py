"""Short exercises on an ideal two-input FPGA trainer."""

from functools import partial
from typing import NamedTuple

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island import deck_board, deck_guide
from battery_quest.island.fpga_logic import Board, PulseTrial
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center


# Bit i is the programmed result for switch pair i, with A on the left.
TASKS = (
    ("Freeze the light", "Save a lit lamp. Then turn only the Now lamp off.", 0b1110),
    ("Two keys", "Light Now only when both switches are on.", 0b1000),
    ("Solo signal", "Light Now when exactly one switch is on.", 0b0110),
    ("Launch window", "Light Now only when A is ready and B has no storm.", 0b0100),
    ("Catch the edge", "Catch a pulse with Tick. Let the next pulse slip between ticks.", 0b1110),
)
BACK = pg.Rect(1015, 45, 181, 45)
RESET = pg.Rect(831, 45, 165, 45)
HELP = NEXT = pg.Rect(981, 604, 208, 54)
WORKSHOP = pg.Rect(981, 675, 208, 54)


class EdgeSample(NamedTuple):
    """The real row and latch values at the most recent Tick."""

    row: int
    previous: int
    saved: int


class SignalDeck:
    """Practice lives here, independently of the breadboard, stars and undo stack."""

    def __init__(self):
        self.workshop = None
        self.stage = 0
        self.drawn_stage = None
        self.next_shown = False
        self.restart()

    @property
    def workshop_page(self):
        if self.workshop and self.workshop.replay:
            # Own both the page transition and any double click across it.
            return self.workshop.replay.scene
        return self.workshop.page if self.workshop else None

    def open_workshop(self, game):
        if self.drawn_stage != self.stage:
            return
        if self.workshop is None:
            from battery_quest.island.workshop import Workshop

            self.workshop = Workshop(game)
        self.drawn_stage = None
        self.workshop.visit("yard")

    def restart(self):
        initial = 0 if self.editable else self.target
        self.board = Board(active=initial, draft=initial)
        self.trial = PulseTrial() if self.stage == 4 else None
        self.pair_at = None
        self.last_sample = None
        self.last_capture = None
        self.mark_sample = False
        self.sample_at = None
        self.comparison_revealed = False
        self.sample_shown = False
        self.next_shown = False
        self.done = self.captured = False
        self.action = None
        self.help_page = 1
        self.since = self.signal_at = self.tick_at = None
        self.loaded_at = None
        self.changed_rows = 0
        self.retry_rows = set()
        self.retry_at = None
        self.revealed = False

    @property
    def editable(self):
        return self.stage in (1, 2, 3)

    @property
    def target(self):
        return TASKS[self.stage][2]

    @property
    def verified(self):
        return len(self.board.matched(self.target)) == 4

    def act(self, game, name, index=None):
        if self.drawn_stage != self.stage:
            return  # Wait for the next mission's switches and instructions to appear.
        board = self.board
        now = game.time
        if name == "next":
            if self.done and self.next_shown:
                self.stage = (self.stage + 1) % len(TASKS)
                self.restart()
                game.c.targets.clear()
            return
        if name == "sample":
            if self.sample_shown and self.last_capture is not None:
                self.mark_sample = not self.mark_sample
                self.sample_at = now if self.mark_sample else None
                self.comparison_revealed = False
            return
        # The underline persists after the comparison gives way to normal guidance.
        self.sample_at = None
        if name == "hint":
            if self.done:  # Last frame's Help button may still be under the pointer.
                return
            self.help_page = self.help_page % 3 + 1
        else:
            self.help_page = 1
            self.action = name
        self.since = now
        self.revealed = False
        if name == "pair":
            if self.trial and self.done and self.next_shown:
                self.pair_at = now if self.pair_at is None else None
            return
        self.pair_at = None
        if name == "switch":
            board.flip(index)
            self.signal_at = now
        elif name == "edit":
            board.edit(index)
            if index == board.inputs and index in self.retry_rows:
                self.retry_at = now
        elif name == "load" and board.dirty:
            self.changed_rows = board.active ^ board.draft
            self.signal_at = self.loaded_at = now
            board.load()
            self.captured = False
            if self.mark_sample:
                self.sample_at = now
                self.comparison_revealed = False
        elif name == "check" and not board.dirty:
            if board.check(self.target):
                self.retry_rows.discard(board.inputs)
            else:
                self.retry_rows.add(board.inputs)
                self.retry_at = now
        elif name == "tick":
            self.tick_at = now
            if self.trial is None:
                self.last_capture = EdgeSample(board.inputs, board.q, board.live)
            board.tick()
            self.captured = self.verified and bool(board.q)
        # Once earned, the badge stays while students experiment on this board.
        if self.trial is not None:
            if name in ("switch", "tick"):
                self.trial.observe("Tick" if name == "tick" else "AB"[index], board)
                self.last_sample = now
                self.done = self.trial.phase == "won"
        elif self.stage == 0:
            self.done |= bool(board.q and not board.live)
        elif self.stage == 3:
            self.done |= self.captured and board.inputs == 3 and not board.dirty
        else:
            self.done |= self.verified and not board.dirty

    def controls(self, game):
        def do(name, index=None):
            return partial(self.act, game, name, index)

        for i, rect in enumerate(deck_board.SWITCHES):
            yield rect, (pg.K_a, pg.K_b)[i], do("switch", i)
        if self.editable:
            for row, rect in enumerate(deck_board.EDITS):
                yield rect, pg.K_1 + row, do("edit", row)
            yield deck_board.LOAD, pg.K_l, do("load")
            yield deck_board.CHECK, pg.K_c, do("check")
        yield deck_board.TICK, pg.K_t, do("tick")
        if self.sample_shown:
            yield deck_board.SAMPLE, pg.K_v, do("sample")
        if self.trial and self.done and self.next_shown:
            yield deck_board.COMPARE, pg.K_v, do("pair")
        yield RESET, pg.K_r, self.restart
        yield BACK, pg.K_ESCAPE, game.back
        yield WORKSHOP, pg.K_w, partial(self.open_workshop, game)
        if self.done:
            yield NEXT, pg.K_RETURN, do("next")
        else:
            yield HELP, pg.K_h, do("hint")

    def key(self, game, code):
        if self.workshop_page:
            self.workshop.key(code)
            return
        if self.drawn_stage != self.stage:
            return
        if code == pg.K_SPACE:
            self.reveal(self.sample_at is not None)
            return
        code = {pg.K_KP_ENTER: pg.K_RETURN, pg.K_KP1: pg.K_1, pg.K_KP2: pg.K_2,
                pg.K_KP3: pg.K_3, pg.K_KP4: pg.K_4}.get(code, code)
        for rect, key, action in self.controls(game):
            if code == key:
                game.c.press(rect.center)
                action()
                return

    def advice(self):
        """Give a short observation and two more clues, always about the current board."""
        b = self.board
        if self.pair_at is not None:
            return "think", None, (
                "Follow each dotted line. Was Now still high when the clock rose? Try a switch to go live again.",
            )
        if self.done:
            return "cheer", None, ((
                "You made the lights disagree! Now follows the switches. Saved remembers the last tick.",
                "Both keys together light the lamp. You just built an AND gate!",
                "Exactly one input. That's XOR! You changed the rule without moving a wire.",
                "Your launch signal survived the storm! Next, see what can slip between ticks.",
                "You caught one pulse and missed another! Choose Compare to see what each Tick saved.",
            )[self.stage],)
        if self.trial is not None:
            return deck_guide.pulse_clues(b, self.trial.phase)
        if self.stage == 0:
            if b.q:
                return "think", "switch", (
                    "Saved is lit. Can you turn Now off without another tick?",
                    "Look at the four rows. Which switch pair gives a dark lamp?",
                    "Mark the sampled row to see where Saved got its bit. The switches still control Now.",
                )
            if b.live:
                return "hello", "tick", (
                    "Now is lit! Press Tick to take a snapshot. Watch Saved as the clock rises.",
                    "D is what goes in. Q is the saved answer. What number is at D right now?",
                    "Tick copies Now into Saved. What will happen if you move a switch afterward?",
                )
            return "hello", "switch", (
                "I'm Pip! This FPGA is a chip you can program. Flip A or B and follow the bright row.",
                "0 means off. 1 means on. The two switches pick one of four rows.",
                "Each row has a lamp setting. Can you find two ways to light Now?",
            )
        row = b.inputs
        retry = row in self.retry_rows
        if b.dirty:
            if retry and (b.active ^ b.draft) & (1 << row):
                draft = b.draft >> row & 1
                return "draft", "load", (
                    f"Draft says {draft} for this row. Now still reads {b.live}. Load to try the change.",
                    "The Chip column still controls Now. Compare it with the Draft column on this row.",
                    "Load copies the draft to the chip. Saved still waits for Tick.",
                )
            return "think", "load", (
                "Your draft changed. The chip still uses its old rule. Press Load to try your edits.",
                "Follow the highlighted row from Draft to Chip. Which number is driving Now?",
                "Load copies all four draft settings to the chip. Saved still waits for Tick.",
            )
        if self.verified:
            if self.captured:
                return "think", "switch", (
                    "Saved has the launch signal! Keep A ready and bring in the storm.",
                    "B is the storm switch. Can you change Now without changing Saved?",
                    "A new tick would overwrite the snapshot. Try just the switches.",
                )
            return "hello", "tick" if b.live else "switch", (
                "Four checks! Now save a clear launch with Tick. Then bring in a storm while A stays ready.",
                "Find the switch pair that lights Now. Which lamp will remember it?",
                "Take a snapshot when Now is lit. Changing the weather won't change the snapshot.",
            )
        if row in b.tested and row not in b.matched(self.target):
            a, switch_b = divmod(row, 2)
            return "inspect", row, (
                f"That row missed. A is {a} and B is {switch_b}. Now reads {b.live}. Does that fit the goal?",
                ("", "Count the switches that are on. Does this pair meet the two-key rule?",
                 "Count the switches that are on. Does a pair count as a solo?",
                 "Read A as ready and B as a storm. Is the sky clear?")[self.stage],
                "Try a change in the Draft column. Load it, then check this row again.",
            )
        if retry and row not in b.tested:
            return "loaded", "check", (
                f"Your rule is loaded. Now reads {b.live} on this row. Check it against the goal.",
                "Read A and B again. Compare the Chip column with the light you see.",
                "Check reads Now. Use Tick only when you want Saved to copy it.",
            )
        if self.action is None:
            return "hello", "edit", (
                "Make your own rule! Pick a Draft button or press 1 to 4. Load your changes onto the chip.",
                "A and B pick a row. The chip looks up the lamp setting there. That's a lookup table.",
                "Flip the switches and use Check row on all four pairs. You choose the order.",
            )
        if row in b.tested:
            return "cheer", "switch", (
                "That row works! Change the switches to try a row without a check mark.",
                "Each pair has its own lamp setting. Look for a pair you haven't matched yet.",
                "Only the rows you change need a fresh check after you load.",
            )
        return "hello", "check", (
            "Does Now match the goal? Press Check row to find out.",
            "Check reads the Now lamp. Compare the switches with the highlighted row.",
            "Need a different result? Edit the draft for this pair, then load your changes.",
        )

    def draw(self, game):
        c = game.c
        c.board_buttons = True
        if self.workshop_page:
            self.workshop.draw()
            return
        self.drawn_stage = self.stage
        self.next_shown = self.done
        self.sample_shown = self.last_capture is not None
        if self.since is None:
            self.since = game.time
        actions = {tuple(rect): action for rect, _, action in self.controls(game)}
        c.box((44, 22, 1192, 738), DEEP, EDGE)
        c.text("Signal deck", 82, 56, 24, SUN, True)
        c.text("FPGA", 382, 57, 21, FOAM)
        for i in range(len(TASKS)):
            x = 498 + i * 66
            earned = i < self.stage or (i == self.stage and self.done)
            c.box((x - 26, 48, 52, 36), MINT if earned else SEA, GOLD if self.stage == i else EDGE)
            center(c, str(i + 1), (x, 67), 17, INK if earned else WHITE, True)
        marker = round(c.menu.slide(c, "deck mission", 498 + self.stage * 66))
        c.box((marker - 22, 89, 44, 4), GOLD)
        c.button(RESET, "Reset  [R]", self.restart)
        c.button(BACK, "Back  [Esc]", game.back)
        title, goal, _ = TASKS[self.stage]
        c.box((75, 108, 1130, 46), SEA)
        c.text(title, 94, 124, 16, SUN, True)
        c.text(goal, 408, 117, 21, WHITE)
        mood, focus, hints = self.advice()
        deck_board.draw(game, self, actions, focus if self.sample_at is None else None)
        self.coach(game, actions, mood, hints, focus)

    def coach(self, game, actions, mood, hints, focus):
        c = game.c
        age = game.time - self.since
        retry_age = None if self.retry_at is None else game.time - self.retry_at
        if self.sample_at is not None:
            deck_guide.compare(c, self.last_capture, self.board, game.time - self.sample_at,
                               self.comparison_revealed, partial(self.reveal, True))
        elif isinstance(focus, int):
            deck_guide.retry_pose(c, (329, deck_board.EDITS[focus].centery), mood,
                                  retry_age if self.action == "check" else None, small=True)
            c.box((88, 625, 118, 82), SEA, EDGE)
            center(c, f"Row {focus + 1}", (147, 648), 19, SUN)
            center(c, f"A {focus // 2}   B {focus % 2}", (147, 681), 20, WHITE)
        elif mood in ("draft", "loaded"):
            pose_age = None
            if mood == "draft" and self.action == "edit":
                pose_age = retry_age
            elif mood == "loaded" and self.loaded_at is not None and self.changed_rows & (1 << self.board.inputs):
                pose_age = game.time - self.loaded_at
            deck_guide.retry_pose(c, (147, 664), mood, pose_age)
        else:
            deck_guide.draw_guide(c, (147, 664), mood, age, "right" if mood == "think" else None)
        if self.sample_at is None:
            title = "Mission clear!" if self.done else f"Clue {self.help_page} of 3"
            deck_guide.speech(c, title, hints[self.help_page - 1], age, self.revealed, partial(self.reveal, False))
        c.button(WORKSHOP, "Workshop  [W]", actions[tuple(WORKSHOP)], GOLD, INK)
        if self.done:
            label = "Replay all" if self.stage == len(TASKS) - 1 else "Next"
            c.button(NEXT, f"{label}  [Enter]", actions[tuple(NEXT)], MINT, INK)
        else:
            c.button(HELP, "More help  [H]", actions[tuple(HELP)], TILE, WHITE)

    def reveal(self, comparing):
        # V can change the lesson before the previous bubble leaves the screen.
        if comparing != (self.sample_at is not None):
            return
        if comparing:
            self.comparison_revealed = True
        else:
            self.revealed = True
