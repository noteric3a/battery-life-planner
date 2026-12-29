"""Verify two lamp-current ranges using a safe copy of the repaired fork."""

from functools import partial

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_branches import BreakTest, draw_path, series_reading
from battery_quest.island.island_choices import MODIFIERS
from battery_quest.island.island_trials import experiment_key


STOP = 6
JOBS = (("Inspection light", "L", 4, 5), ("Boat signal", "S", 8, 10))
TESTS = (pg.Rect(856, 310, 352, 47), pg.Rect(856, 538, 352, 47))
SWITCHES = (pg.Rect(74, 548, 318, 52), pg.Rect(421, 548, 318, 52))
BACK = pg.Rect(65, 681, 250, 52)
MAP = pg.Rect(338, 681, 180, 52)
FINISH = pg.Rect(929, 679, 278, 56)


class ReefCheck(BreakTest):
    """Keep separate work-order readings while the player tries each configuration."""

    def __init__(self, game):
        super().__init__(game)
        self.opened.clear()
        self.lamp = next(part for part in self.current.components if part.led)
        self.signature = experiment_key(game.circuit)
        self.receipts = [None, None]
        self.last_test = None
        self.confirmed = False
        self.painted = None

    @classmethod
    def start(cls, game):
        if not game.ready or not game.branch_picture:
            return
        actual, goal = game.branch_picture
        if goal is None and len(actual.lanes) == 2 and all(len(lane) == 1 and lane[0].ohms for lane in actual.lanes):
            return cls(game)

    def same_board(self, circuit):
        return self.signature is not None and self.signature == experiment_key(circuit)

    def mask(self):
        return sum(1 << i for i, part in enumerate(self.resistors) if part in self.opened)

    def parts_for(self, mask):
        return {part for i, part in enumerate(self.resistors) if mask & (1 << i)}

    def reading(self, mask):
        ohms = self.current.resistance(self.parts_for(mask))
        return series_reading(self.lamp, ohms)[1] if ohms else 0.0

    def qualifies(self, job, mask):
        low, high = JOBS[job][2:]
        return low <= self.reading(mask) <= high

    @property
    def finished(self):
        return all(mask is not None for mask in self.receipts)

    @property
    def state(self):
        return self.mask(), tuple(self.receipts), self.last_test

    def toggle(self, part):
        super().toggle(part)
        self.last_test = None

    def test(self, game, job):
        if not self.visible(game):
            return
        mask = self.mask()
        passed = self.qualifies(job, mask)
        self.last_test = job, mask, passed
        if passed:
            self.receipts[job] = mask

    def finish(self, game):
        if self.finished and self.visible(game):
            self.confirmed = True
            game.complete()

    def visible(self, game):
        return (game.mode == "reef_check" and game.ready and self.same_board(game.circuit)
                and self.painted == self.state and bool(game.c.targets))

    def capture(self, is_open):
        return {"opened": self.mask(), "receipts": self.receipts.copy(), "open": is_open}

    @classmethod
    def restore(cls, game, data):
        if not isinstance(data, dict) or (check := cls.start(game)) is None:
            return
        opened = data.get("opened")
        if type(opened) is int and 0 <= opened <= 3:
            check.opened = check.parts_for(opened)
        receipts = data.get("receipts")
        if isinstance(receipts, list) and len(receipts) == len(JOBS):
            for job, mask in enumerate(receipts):
                if type(mask) is int and 0 <= mask <= 3 and check.qualifies(job, mask):
                    check.receipts[job] = mask
        return check

    def event(self, game, event):
        if not self.visible(game):
            return
        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            game.c.hit(event.pos)
        elif (event.type == pg.KEYDOWN and not getattr(event, "repeat", False)
              and not getattr(event, "mod", 0) & MODIFIERS):
            rect = {
                pg.K_1: SWITCHES[0], pg.K_KP1: SWITCHES[0], pg.K_2: SWITCHES[1], pg.K_KP2: SWITCHES[1],
                pg.K_l: TESTS[0], pg.K_s: TESTS[1], pg.K_RETURN: FINISH, pg.K_KP_ENTER: FINISH,
                pg.K_ESCAPE: BACK, pg.K_m: MAP,
            }.get(event.key)
            if rect is not None:
                game.c.hit(rect.center)

    def draw(self, game):
        c = game.c
        self.painted = self.state
        c.board_buttons = True
        c.box((30, 24, 1220, 736), INK, EDGE)
        c.box((31, 25, 1218, 102), SEA)
        c.text("CORAL FORK", 62, 48, 28, SUN, True)
        c.text("Log both readings. Use less current for inspection than for the boat signal.", 62, 88, 23, FOAM)
        c.box((60, 151, 696, 365), DEEP, EDGE)
        center(c, "Test copy of your circuit", (408, 184), 23, WHITE)
        draw_path(game, self.current, 331, 102, 715, opened=self.opened, preview=self)
        reading = self.reading(self.mask())
        center(c, f"Lamp current   {reading:.2f} mA", (408, 459), 31, MINT if reading else FOAM)
        c.box((208, 485, 400, 9), TILE, EDGE)
        if reading:
            c.box((210, 487, round(min(reading, 10) * 39.6), 5), MINT)
        for i, part in enumerate(self.resistors):
            opened = part in self.opened
            action = "Reconnect" if opened else "Disconnect"
            plug = "–".join(part.pins)
            c.game_button(SWITCHES[i], f"{action} {plug}   [{i + 1}]", partial(self.toggle, part),
                          GOLD if opened else TILE, INK if opened else WHITE)
        if self.opened:
            note = ("One path lights the lamp with less current than two." if reading
                    else "Both paths are open. No current reaches the lamp.")
            board_text.show(c, (66, 607, 682, 45), note, FOAM, 23, centered=True)
        for job, (name, key, low, high) in enumerate(JOBS):
            self.draw_job(game, job, name, key, low, high)
        c.game_button(BACK, "Back to board   [Esc]", game.back, TILE, WHITE, picture="back")
        c.game_button(MAP, "Map   [M]", game.show_map, TILE, WHITE, picture="map")
        c.game_button(FINISH, "Finish level   [Enter]", partial(self.finish, game),
                      MINT if self.finished else TILE, INK if self.finished else FOAM,
                      picture="bolt", muted=not self.finished)

    def draw_job(self, game, job, name, key, low, high):
        c = game.c
        rect = TESTS[job]
        y = rect.top - 144
        logged = self.receipts[job]
        c.box((825, y, 409, 202), SEA, MINT if logged is not None else EDGE)
        center(c, name, (1029, y + 28), 24, SUN)
        center(c, f"Target {low}–{high} mA", (1029, y + 63), 23, WHITE)
        status, ink = ("Untested", FOAM) if logged is None else (f"Logged {self.reading(logged):.2f} mA", MINT)
        board_text.show(c, (848, y + 80, 361, 31), status, ink, 23, centered=True)
        if self.last_test and self.last_test[0] == job and not self.last_test[2]:
            value = self.reading(self.last_test[1])
            feedback = f"{value:.2f} mA is {'above' if value > high else 'below'} target"
            board_text.show(c, (848, y + 112, 361, 29), feedback, GOLD, 21, centered=True)
        c.game_button(rect, f"Test   [{key}]", partial(self.test, game, job), TILE, WHITE, picture="meter")
