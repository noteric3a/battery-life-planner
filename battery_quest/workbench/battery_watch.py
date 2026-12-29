"""A self-contained beacon scheduling challenge, launched from Home."""

from functools import partial

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, MINT, MUTED, RED, TILE, WHITE
from battery_quest.island.island_art import DEEP, EDGE, SEA, SUN, center
from battery_quest.workbench import watch_harbor as harbor
from battery_quest.workbench import watch_save
from battery_quest.workbench.watch_plan import CHARGE, EAST, FERRY, PRACTICE, REEF, RESERVE, WEST, Schedule


HOME = pg.Rect(28, 16, 166, 54)
ROUTE = pg.Rect(766, 16, 226, 54)
TEST = pg.Rect(1004, 16, 248, 54)
UNDO = pg.Rect(28, 699, 179, 60)
CLEAR = pg.Rect(219, 699, 180, 60)
PLAN = pg.Rect(411, 699, 231, 60)
STEP = pg.Rect(654, 699, 284, 60)
RUN = pg.Rect(950, 699, 302, 60)
SHORES = {WEST: "West", EAST: "East"}
MODIFIERS = pg.KMOD_CTRL | pg.KMOD_ALT | pg.KMOD_SHIFT | pg.KMOD_GUI


def column(route, time):
    """Align the inspection buttons, switches and boats for both chart lengths."""
    width = 588 // route.length
    return pg.Rect(202 + (time - 1) * width, 134, width - 8, 44)


def switch(route, shore, time):
    rect = column(route, time)
    return pg.Rect(rect.left, 186 if shore == WEST else 246, rect.width, 54)


def boat_label(route, index):
    shore = route.boats[index].shore
    number = sum(boat.shore == shore for boat in route.boats[:index + 1])
    return f"{SHORES[shore]} {number}"


class BatteryWatch:
    """Keep the beacon plans independent of the campaign and its circuits."""

    def __init__(self, canvas, home, path):
        self.c = canvas
        self.home = home
        self.path = path
        self.drafts = {route: Schedule(route) for route in (FERRY, REEF, PRACTICE)}
        self.route, self.testing = watch_save.load(path, self.drafts)
        self.save_error = False
        self.changed = None

    @property
    def draft(self):
        return self.drafts[PRACTICE if self.testing else self.route]

    @property
    def other(self):
        return REEF if self.route == FERRY else FERRY

    def change_route(self, practice=False):
        self.c.targets.clear()
        if practice:
            self.testing = not self.testing
        else:
            self.route = self.other
            self.testing = False
        self.changed = None
        self.save()

    def save(self):
        """Keep unsaved edits in memory if writing fails, so quitting can offer a retry."""
        try:
            watch_save.save(self.path, self.drafts, self.route, self.testing)
        except OSError:
            self.save_error = True
            return False
        self.save_error = False
        return True

    def edit(self, action, *args):
        action(*args)
        self.save()

    def inspect(self, time):
        self.draft.time = time
        self.changed = self.c.motion_time

    def step(self):
        self.inspect(self.draft.time % self.draft.route.length + 1)

    def back(self):
        if self.draft.time:
            self.inspect(0)
        elif self.testing:
            self.change_route(practice=True)
        else:
            self.home()

    def controls(self):
        d = self.draft
        yield pg.K_n, ROUTE, f"Try {self.other.name}", self.change_route, "N", "swap", False
        label = f"Back to {self.route.name}" if self.testing else "Flash test"
        yield pg.K_t, TEST, label, partial(self.change_route, practice=True), "T", "lab", False
        yield pg.K_z, UNDO, "Undo", partial(self.edit, d.undo), "Z", "undo", not d.history
        yield pg.K_c, CLEAR, "Clear", partial(self.edit, d.clear), "C", "erase", not any(d.plan)
        step = d.time % d.route.length + 1
        yield pg.K_SPACE, STEP, f"Step {step}", self.step, "Space", "step-next", False
        yield pg.K_r, RUN, "Run to dawn", partial(self.inspect, d.route.length), "R", "play", False

    def key(self, event):
        if getattr(event, "mod", 0) & MODIFIERS:
            return
        key = event.key
        d = self.draft
        shore, time = d.focus
        if key in (pg.K_UP, pg.K_DOWN):
            if not d.time:
                d.focus = WEST if key == pg.K_UP else EAST, time
        elif key in (pg.K_LEFT, pg.K_RIGHT):
            direction = 1 if key == pg.K_RIGHT else -1
            target = min(d.route.length, max(1, (d.time or time) + direction))
            if not d.time:
                d.focus = shore, target
            elif target != d.time:
                self.inspect(target)
        elif not getattr(event, "repeat", False):
            if key == pg.K_ESCAPE:
                self.back()
            elif key in (pg.K_RETURN, pg.K_KP_ENTER) and not d.time:
                self.c.press(switch(d.route, shore, time).center)
                self.edit(d.toggle, shore, time)
            elif pg.K_1 <= key < pg.K_1 + d.route.length:
                number = 1 + key - pg.K_1
                self.c.press(column(d.route, number).center)
                self.inspect(number)
            else:
                for shortcut, rect, _, action, _, _, disabled in self.controls():
                    if key == shortcut and not disabled:
                        self.c.press(rect.center)
                        action()
                        return

    def draw(self):
        c, d = self.c, self.draft
        c.screen.fill(DEEP)
        c.box((0, 0, 1280, 82), SEA)
        escape_home = not d.time and not self.testing
        c.game_button(HOME, "Home", self.home, picture="back", shortcut="Esc" if escape_home else None)
        center(c, "BATTERY WATCH", (472, 43), 28, SUN, True)
        center(c, d.route.name, (154, 103), 21, MINT, True)
        goal = f"Guide all {len(d.route.boats)} boats. Run all planned flashes. Save at least {RESERVE} charge."
        board_text.show(c, (300, 84, 940, 38), goal, WHITE, 25)
        chart(c, d, self.inspect, partial(self.edit, d.toggle))
        age = 1 if c.reduced_motion or self.changed is None else c.animation_time - self.changed
        readout(c, d, age)
        message, tint = feedback(d)
        if self.save_error:
            message, tint = f"Watch plan not saved. {message}", RED
        c.box((28, 608, 1224, 74), SEA, tint)
        board_text.show(c, (44, 615, 1192, 60), message, tint, 26, rows=2, centered=True)
        if d.time:
            c.game_button(PLAN, "Edit plan", partial(self.inspect, 0), shortcut="Esc", picture="back")
        else:
            board_text.show(c, PLAN, "Arrows + Enter to edit", WHITE, 21, centered=True)
        for key, rect, label, action, shortcut, icon, disabled in self.controls():
            main = key == pg.K_r
            c.game_button(rect, label, action, MINT if main else TILE, INK if main else WHITE,
                          picture=icon, primary=main, shortcut=shortcut, muted=disabled)


def chart(c, d, inspect, toggle):
    """Switches above each boat's visible stretch of water share a time column."""
    route = d.route
    c.box((28, 124, 866, 468), SEA, EDGE)
    label = pg.Rect(40, 134, 140, 23)
    heading = f"Inspect 1–{route.length}" if d.time else "Inspect"
    board_text.show(c, label, heading, maximum=23, centered=True)
    keys = "Left / Right" if d.time else f"1–{route.length} keys"
    board_text.show(c, label.move(0, label.height), keys, SUN, 20, centered=True)
    center(c, "Guided" if d.time else "Plan", (837, 156), 24, SUN)
    for time in range(1, route.length + 1):
        rect = column(route, time)
        cut = d.beats[time - 1].cut
        if time == d.time:
            c.box((rect.x, 178, rect.w, 408), "#255173")
        color = RED if cut else GOLD if d.time == time else TILE
        c.game_button(rect, str(time), partial(inspect, time), color, WHITE if color == TILE else INK)
        for shore in SHORES:
            cell = switch(route, shore, time)
            planned = bool(d.plan[time - 1] & shore)
            fill = harbor.COLORS[shore] if planned else TILE
            c.game_button(cell, "", partial(toggle, shore, time), fill)
            if planned:
                harbor.signal(c.screen, cell.center, shore, INK, 12)
                if cut:
                    pg.draw.line(c.screen, INK, (cell.centerx - 18, cell.centery + 16),
                                 (cell.centerx + 18, cell.centery - 16), 5)
            else:
                c.box((cell.centerx - 10, cell.centery - 2, 20, 4), WHITE)
                c.box((cell.centerx - 2, cell.centery - 10, 4, 20), WHITE)
            if not d.time and d.focus == (shore, time):
                pg.draw.rect(c.screen, GOLD, cell.inflate(4, 4), 3)
    for shore, label in SHORES.items():
        y = switch(route, shore, 1).centery
        tint = harbor.COLORS[shore]
        harbor.signal(c.screen, (59, y), shore, tint, 12)
        center(c, label, (133, y), 23, tint, True)
    c.box((42, 309, 836, 2), EDGE)
    for index, boat in enumerate(route.boats):
        y = 338 + 46 * index
        tint = harbor.COLORS[boat.shore]
        c.screen.blit(harbor.boat(tint, 2), (44, y - 12))
        center(c, boat_label(route, index), (135, y), 22, tint)
        span = column(route, boat.first).union(column(route, boat.last))
        span.height = 34
        span.centery = y
        c.box(span, DEEP)
        pg.draw.rect(c.screen, tint, span, 2)
        for time in range(boat.first, boat.last + 1):
            x = column(route, time).centerx
            signal = d.beats[time - 1].lit
            selected = time == d.time
            if selected:
                c.box((x - 21, y - 14, 42, 28), TILE)
            if signal & boat.shore:
                harbor.signal(c.screen, (x, y), boat.shore, MINT if time <= d.time else GOLD, 10)
            else:
                harbor.signal(c.screen, (x, y), boat.shore, tint if selected else EDGE, 7)
        if d.time and index in d.current.guided:
            pg.draw.lines(c.screen, MINT, False, ((825, y), (833, y + 8), (850, y - 9)), 5)
        elif d.time >= boat.last:
            for dy in (-10, 10):
                pg.draw.line(c.screen, RED, (827, y - dy), (847, y + dy), 5)
        elif not d.time and index in d.beats[-1].guided:
            pg.draw.circle(c.screen, GOLD, (837, y), 10, 3)
        else:
            c.box((832, y - 2, 10, 4), MUTED)
    if route == PRACTICE:
        center(c, "Safe practice", (460, 489), 22, SUN, True)
        center(c, "Try just one flash. Which boats see it?", (460, 530), 25)
        center(c, "Your route stays as you left it.", (460, 566), 22, MUTED)


def readout(c, d, age):
    """Show actual charge and lamps during inspection, projected cost while editing."""
    current = d.current
    dawn = d.time == d.route.length
    c.box((912, 124, 340, 468), SEA, EDGE)
    harbor.draw(c, (914, 126), current.lit if current else 0, dawn, age)
    title = "Dawn" if dawn else f"Time {d.time}" if current else "Dusk"
    center(c, title, (1082, 338), 23, SUN, True)
    charge = current.remaining if current else CHARGE
    c.box((950, 363, 258, 54), DEEP, WHITE)
    c.box((1208, 377, 9, 26), WHITE)
    for i in range(CHARGE):
        cell = pg.Rect(957 + i * 49, 370, 46, 40)
        c.box(cell, MINT if i < charge else TILE)
        if i < RESERVE:
            pg.draw.rect(c.screen, SUN if charge else RED, cell, 4)
    center(c, f"{charge} charge left", (1082, 441), 24, WHITE if charge else RED)
    if current:
        count = len(current.guided)
        detail = "Flash cut" if current.cut else ("Lights off", "West lit", "East lit", "Both lit")[current.lit]
        tint = RED if current.cut else WHITE
    else:
        count = len(d.beats[-1].guided)
        used = sum(value.bit_count() for value in d.plan)
        detail = f"Plan {used} / {CHARGE - RESERVE} flashes"
        tint = SUN if used <= CHARGE - RESERVE else RED
    center(c, detail, (1082, 483), 24, tint)
    center(c, f"{'Guided' if current else 'Forecast'} {count} / {len(d.route.boats)}", (1082, 526), 24, MINT)
    center(c, "1 flash costs 1 charge", (1082, 567), 21, MUTED)


def feedback(d):
    """A rejected request never counts as a successful night, even with charge left."""
    if not d.time:
        if cut := d.first_cut:
            return f"Not enough charge at time {cut}. Crossed flashes would be blocked.", RED
        if d.beats[-1].remaining < RESERVE:
            return "This plan would drain the battery. Can any flash do two jobs?", RED
        if any(d.plan):
            return "Gold rings show which boats your plan could guide. Choose a time above to inspect it.", SUN
        return "Click a + to flash West or East. The bars show when each boat can see that light.", WHITE
    current = d.current
    if d.time == d.route.length:
        if d.won:
            return "All boats guided! You kept enough charge for dawn.", MINT
        missed = len(d.route.boats) - len(current.guided)
        result = f"Missed {missed} {'boat' if missed == 1 else 'boats'}." if missed else "All boats safe."
        if cut := d.first_cut:
            needed = d.plan[cut - 1].bit_count()
            available = d.beats[cut - 1].remaining
            note = ("No charge left for dawn." if current.remaining < RESERVE
                    else f"Needed {needed} charge, had {available}.")
            return f"{result} Flash cut at time {cut}. {note}", RED
        if missed:
            return f"{result} Check the rows marked X and try another time.", RED
        return "All boats safe, but the battery is empty. Keep 1 charge for dawn.", RED
    if current.cut:
        return "Not enough charge. The relay blocked this whole step, so neither light flashed.", RED
    before = len(d.beats[d.time - 2].guided) if d.time > 1 else 0
    guided = len(current.guided) - before
    cost = current.lit.bit_count()
    missed_now = [boat_label(d.route, index) for index, boat in enumerate(d.route.boats)
                  if boat.last == d.time and index not in current.guided]
    if missed_now:
        names = " and ".join(missed_now)
        return f"Time {d.time}   •   Missed {names}   •   Used {cost} charge, guided {guided}", RED
    return f"Time {d.time}   •   Used {cost} charge   •   Guided {guided} more {'boat' if guided == 1 else 'boats'}", WHITE
