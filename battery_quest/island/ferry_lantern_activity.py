"""Run the two-lantern challenge on a copy of the player's Ferry bell build."""

import json
from pathlib import Path

import pygame as pg

from battery_quest.island.campaign import Campaign
from battery_quest.island.ferry_lantern_goal import FerryLanternGoal
from battery_quest.island.ferry_lanterns import FERRY, copy_ferry_lanterns, ferry_lantern_lesson
from battery_quest.island.island_choices import MODIFIERS
from battery_quest.island.island_drafts import Drafts, capture, valid
from battery_quest.island.island_progress import write_progress
from battery_quest.island.island_results import Button, choices
from battery_quest.island.island_victory import draw_victory


FERRY_SAVE = "ferry-lanterns.json"
BASE = ferry_lantern_lesson()
PRESS = (pg.KEYDOWN, pg.MOUSEBUTTONDOWN, pg.MOUSEWHEEL)


def saved_board(record):
    return isinstance(record, dict) and not record.get("repair") and valid(FERRY, record, base_level=BASE)


class FerryDrafts(Drafts):
    """Retain both the original setup for Rebuild and the editable attempt."""

    def __init__(self, path):
        self.path = path
        self.error = False
        self.boards = {}
        self.completed = {}
        self.seed = None
        try:
            stored = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if not isinstance(stored, dict) or not saved_board(stored.get("seed")):
            return
        self.seed = stored["seed"]
        attempt = stored.get("attempt")
        if not saved_board(attempt):
            attempt = self.seed
        attempts = self.completed if attempt.get("completed") is True else self.boards
        attempts[FERRY] = attempt

    def flush(self):
        attempt = self.boards.get(FERRY) or self.completed.get(FERRY)
        self.error = not write_progress(self.path, {"seed": self.seed, "attempt": attempt})


class FerryLanternActivity(Campaign):
    """Use the campaign editor and checker with independent progress and rules."""

    show_board_story = False
    show_relay_readings = False

    @classmethod
    def open(cls, canvas, output_dir, settings, finished, leave):
        drafts = FerryDrafts(Path(output_dir) / FERRY_SAVE)
        if drafts.seed is not None:
            return cls(canvas, output_dir, settings, drafts, leave)
        if copied := copy_ferry_lanterns(finished):
            return cls(canvas, output_dir, settings, drafts, leave, copied)
        return None

    def __init__(self, canvas, output_dir, settings, drafts, leave, copied=None):
        super().__init__(canvas, Path(output_dir) / "ferry-lanterns", None, settings=settings)
        self.leave = leave
        self.drafts = drafts
        self.goal = None
        self.begin(FERRY, base_level=BASE)
        if copied is None:
            self.drafts.restore(self)
            if FERRY in drafts.completed and self.ready:
                self.won = True
                self.mode = "win"
                self.victory.start()
            return
        self.level = copied.lesson
        self.extra_gates = copied.gates
        self.slots, self.wires = copied.slots, copied.wires
        self.wire_shapes = copied.wire_shapes
        self.pages, self.page = copied.pages, copied.page
        self.bits.update(copied.bits)
        self.update(edited=False, restoring=True)
        drafts.seed = drafts.boards[FERRY] = capture(self)
        drafts.flush()
        self.display_goal()

    @property
    def board_title(self):
        return self.level.title

    @property
    def lesson_control(self):
        return "Goal [U]", self.open_goal

    task_goal_control = lesson_control

    @property
    def has_task_help(self):
        return True

    def display_goal(self):
        case = self.marked_case
        tested = case.inputs if case and case.inputs in self.circuit.failed_cases else None
        self.goal = FerryLanternGoal(self, tested=tested)
        if not self.inputs_placed:
            self.goal.pause = "Place all three inputs first."
        self.mode = "ferry_goal"
        self.c.targets.clear()

    def open_goal(self):
        if (self.mode == self.drawn_mode == "play" and not self.hint_visit
                and self.drag is None and self.switch_press is None and not self.view.space
                and not self.view.pan_button):
            self.display_goal()

    def close_ferry_goal(self, pattern=None):
        if self.mode != self.drawn_mode or self.mode != "ferry_goal":
            return
        self.mode = "play"
        goal, self.goal = self.goal, None
        if self.inputs_placed and not self.input_pause and any(pattern == row for row, _ in goal.cases):
            for pin, value in zip(self.bits, pattern, strict=True):
                if self.bits[pin] != int(value):
                    self.toggle(pin)
            self.drafts.save(self)
        self.c.targets.clear()

    problem = teach = tell = task_help = hint = open_goal

    def event(self, event):
        if self.mode != self.drawn_mode and event.type in PRESS:
            return
        if self.mode == "ferry_goal":
            self.goal.event(event)
        elif (self.mode == "play" and event.type == pg.KEYDOWN and event.key == pg.K_u
              and not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS):
            self.open_goal()
        else:
            super().event(event)

    def draw(self, before_panel=None):
        if self.mode != "ferry_goal":
            super().draw(before_panel)
            return
        self.drawn_mode = self.mode
        self.goal.draw()
        self.c.draw_feedback()

    def resolve_check(self):
        self.stop_check()
        if self.circuit.error or self.circuit.bare_leds:
            self.show_fault()
            self.drafts.save(self)
        else:
            self.complete()

    def complete(self):
        if not self.ready or self.won:
            return
        self.reset_tools()
        self.won = True
        self.mode = "win"
        self.victory.start()
        self.drafts.completed[FERRY] = {**capture(self), "completed": True}
        self.drafts.boards.pop(FERRY, None)
        self.drafts.flush()

    def request_entry(self, i, *, restart=False, bay=False, confirmed=False):
        self.begin(FERRY, base_level=BASE)
        self.drafts.completed.pop(FERRY, None)
        self.drafts.boards[FERRY] = self.drafts.seed
        self.drafts.restore(self)
        self.drafts.flush()
        self.display_goal()

    def show_map(self):
        if self.number is None:
            super().show_map()
            return
        self.drafts.save(self)
        self.resume_mode = "win" if self.won else "play"
        self.mode = "suspended"
        self.goal = None
        self.reset_tools()
        self.leave(self)

    def resume(self):
        if self.mode == "suspended":
            self.mode = self.resume_mode
            if not self.won:
                self.drafts.restore_test(self)
        self.drawn_mode = None

    def victory_route(self):
        return None, "Return to Ferry bell", self.show_map

    def victory_buttons(self):
        _, label, leave = self.victory_route()
        buttons = choices(self, leave, label, leave, finish=True)
        buttons[0] = buttons[0]._replace(label="Back", picture="back")
        if self.drafts.error:
            buttons.append(Button(pg.Rect(787, 698, 150, 38), "Retry save", "save", self.drafts.flush))
        return buttons

    def draw_win(self):
        draw_victory(self, self.level.title, "The dock can answer while the ferry waits.",
                     guide=self.guide, passed_tests=len(self.level.table))
        self.victory.draw(self.pointer)

    def pending_progress_saves(self):
        return [("Ferry lanterns", self.drafts.flush)] if self.drafts.error else []
