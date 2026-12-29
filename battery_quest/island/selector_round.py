"""Play the two selector trials directly against a working, editable board."""

import pygame as pg

from battery_quest.common.console import INK, MINT
from battery_quest.island import lesson_zoom, route_guide
from battery_quest.island.island_art import DEEP, FOAM, center
from battery_quest.island.island_guide import lesson_dialogue
from battery_quest.island.island_trials import input_action

MAP = pg.Rect(62, 720, 172, 52)
KEY = pg.Rect(246, 720, 201, 52)
BOARD = pg.Rect(896, 720, 161, 52)
CHECK = pg.Rect(1069, 720, 149, 52)
SELECTOR_BUTTON = pg.Rect(1069, 421, 179, 35)


class SelectorRound:
    """Use the same diagram as free practice, with real inputs and checked trials."""

    controls = lesson_zoom.LARGE
    index = 14

    def __init__(self, game):
        self.game = game
        self.level = game.level
        self.bits = game.bits
        self.xray_pinned = False
        self.xray_wait_for_leave = False
        self.retry = False
        self.finish_visible = False

    @property
    def result(self):
        # Only working circuits can open this view. Never supply an idealized
        # lamp reading in place of a broken or unpowered board.
        return {"L": int(self.game.live.actual)}

    @property
    def next_input(self):
        """Highlight a setup adjustment only after the check's route is selected."""
        trial = self.game.trial
        if trial and str(self.bits["C"]) == trial[0][2]:
            return input_action(self.bits, trial[0])

    def toggle(self, pin):
        self.game.toggle(pin)
        self.retry = False

    def check(self):
        g = self.game
        if g.ready and not self.finish_visible:
            return  # Queued presses still belong to Check.
        if not (g.can_record or g.ready):
            self.retry = True
            return
        # The selector already traces the chosen path. Run the same checks,
        # scoring and save as the end of a breadboard trace.
        g.resolve_check()
        if g.mode == "play" and g.has_task_help:
            g.mode = "selector"
        elif g.mode not in ("win", "selector_diagnosis"):
            # Wire review can return to editing through confirm, trim or Undo.
            g.selector = None
        self.retry = False

    def board(self):
        g = self.game
        g.selector = None
        g.return_to_board()
        g.message = "Edit the circuit or return to the selector."

    def key(self, key, index):
        c = self.game.c
        if index is not None and index < 3:
            pin = "ABC"[index]
            c.press(lesson_zoom.point(self, route_guide.CONTROLS[pin].center))
            self.toggle(pin)
        elif key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE):
            c.press(CHECK.center)
            self.check()
        elif key == pg.K_x:
            route_guide.toggle_xray(c, self)
        elif key == pg.K_b:
            c.press(BOARD.center)
            self.board()
        elif key == pg.K_d:
            c.press(KEY.center)
            self.game.datasheet()
        elif key == pg.K_ESCAPE:
            self.game.show_map()

    def instruction(self):
        g = self.game
        if g.ready:
            note = ("Try any inputs, or inspect the relay to finish your shift." if g.needs_selector_diagnosis
                    else "Try any inputs, or choose Finish to collect your stars.")
            return "Both routes checked", note
        pick = route_guide.selected(self)
        if g.can_record:
            return f"C picks {pick}", f"The output copies {pick}. Both are {g.live.actual}. Choose Check."
        if (trial := g.trial) and str(self.bits["C"]) != trial[0][2]:
            target = "B" if trial[0][2] == "1" else "A"
            return f"This check uses {target}", f"The lamp copies {pick} now. Watch which line turns gold as C changes."
        if self.retry or g.stage or any(self.bits.values()):
            return f"C picks {pick}", "Set A on and B off. Then the lamp can show which route is selected."
        return "Light the lamp", "Use input A. Leave B off. Selector C chooses which input the lamp copies."

    def draw(self):
        g = self.game
        c = g.c
        c.board_buttons = True
        c.box((48, 0, 1184, 784), DEEP)
        total = len(g.trials)
        badge = "Routes checked" if g.ready else f"Task {g.stage + 1} of {total}"
        lesson_dialogue(c, *self.instruction(), badge, g.stage, total, matched=g.can_record or g.ready, large=True)
        center(c, "Multiplexer", (1101, 46), 17, INK, True)
        with lesson_zoom.circuit(c, self) as area:
            c.box(area, DEEP, FOAM)
            showing_gates = route_guide.circuit(c, self)
        route_guide.draw(c, self, large=True)
        action = "Check"
        if g.ready:
            action = "Inspect relay" if g.needs_selector_diagnosis else "Finish"
        tip = "Hover over the slanted shape to see its gates"
        if showing_gates:
            pick = route_guide.selected(self)
            side = "top" if pick == "A" else "bottom"
            tip = f"NOT flips C to {1 - self.bits['C']}. The {side} AND passes {pick}. OR outputs {g.live.actual}."
        elif self.xray_wait_for_leave:
            tip = "Move away, then hover again"
        center(c, f"1, 2, 3   Change inputs      {tip}      Enter   {action}", (640, 685), 21, FOAM)
        c.button(MAP, "Map [Esc]", g.show_map, picture="back")
        c.button(KEY, "Selector key [D]", g.datasheet, FOAM, INK, picture="book")
        c.button(BOARD, "Wires [B]", self.board)
        self.finish_visible = g.ready
        c.button(CHECK, action, self.check, MINT, INK)
