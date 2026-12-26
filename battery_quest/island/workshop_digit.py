"""Repair a four-row FPGA decoder beside its running two-bit counter."""

from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, RED, TILE, WHITE
from battery_quest.common.contact_motion import along, arc_lengths
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_pulse import clock_wave
from battery_quest.meter_bay.bench_instruments import DIGITS


SEGMENTS = "abcdefg"
GOALS = tuple(sum(1 << SEGMENTS.index(bar) for bar in DIGITS[str(n)]) for n in range(4))
# One bad segment per row. Some bars are missing and some are extra.
START = tuple(mask ^ (1 << SEGMENTS.index(bar)) for mask, bar in zip(GOALS, "eaaf", strict=True))
ROWS = tuple(pg.Rect(123 + 146 * n, 232, 134, 48) for n in range(4))
LOAD = pg.Rect(509, 516, 196, 45)
TICK = pg.Rect(955, 516, 201, 45)

SHAPES = (
    (39, 0, 124, 33), (165, 25, 36, 66), (165, 111, 36, 66), (39, 170, 124, 33),
    (0, 111, 36, 66), (0, 25, 36, 66), (39, 85, 124, 33),
)
BARS = tuple(pg.Rect(*shape).move(265, 293) for shape in SHAPES)
LIVE_BARS = tuple(pg.Rect(*shape).move(783, 270) for shape in SHAPES)
MINI_BARS = ((5, 1, 15, 3), (20, 4, 4, 9), (20, 16, 4, 9), (5, 25, 15, 3),
             (1, 16, 4, 9), (1, 4, 4, 9), (5, 13, 15, 3))
LIVE_SIGN = pg.Rect(766, 257, 230, 231)
LOADED_ROWS = tuple(pg.Rect(1024, 283 + row * 45, 130, 35) for row in range(4))
PCB, TRACE, GLASS, DIM = "#10454b", "#2b6768", "#081a2a", "#234556"
COPY_LINE, READ_LINE = "#997341", "#59b29d"
KEYS = tuple((pg.K_1 + n, pg.K_KP1 + n, pg.K_a + n) for n in range(7))


def segment_points(rect):
    """Cut the edge of a bar into a pixel-art lens without changing its hit area."""
    x, y, w, h = rect
    cut = 8
    if w > h:
        return ((x, y + h // 2), (x + cut, y), (x + w - cut - 1, y),
                (x + w - 1, y + h // 2), (x + w - cut - 1, y + h - 1), (x + cut, y + h - 1))
    return ((x + w // 2, y), (x + w - 1, y + cut), (x + w - 1, y + h - cut - 1),
            (x + w // 2, y + h - 1), (x, y + h - cut - 1), (x, y + cut))


def draw_segment(c, rect, *, lit, live, focused=False, flash=False):
    points = segment_points(rect)
    bright = MINT if live else GOLD
    pg.draw.polygon(c.screen, bright if lit else DIM, points)
    pg.draw.polygon(c.screen, WHITE if focused or flash else bright if lit else "#416775", points, 4 if flash else 2)
    if lit:
        # A bevel and a bright face also distinguish a lit segment without its hue.
        shade = "#208b82" if live else "#c46934"
        c.box((rect.x + 8, rect.bottom - 7, rect.w - 16, 3), shade)
        c.box((rect.x + 9, rect.y + 7, rect.w - 18, 3), "#fff0a0" if not live else "#d7ffcc")


def check_mark(c, x, y, good):
    badge = pg.Rect(x - 13, y - 13, 27, 27)
    c.box(badge, GLASS, MINT if good else RED if good is False else EDGE)
    if good:
        pg.draw.lines(c.screen, MINT, False, ((x - 7, y), (x - 2, y + 5), (x + 7, y - 5)), 3)
    elif good is False:
        for dy in (-5, 5):
            pg.draw.line(c.screen, RED, (x - 5, y - dy), (x + 5, y + dy), 3)
    else:
        c.box((x - 5, y - 1, 10, 2), FOAM)


def loaded_digit(c, x, y, mask):
    """Show the seven bits actually stored for this row, including extra bars."""
    for i, shape in enumerate(MINI_BARS):
        c.box(pg.Rect(shape).move(x - 12, y - 14), MINT if mask & (1 << i) else DIM)


def trace_pulse(c, path, age, duration, ink):
    if age is not None and 0 <= age < duration:
        lengths = arc_lengths(path)
        _, (x, y) = along(path, lengths, lengths[-1] * age / duration)
        c.box((x - 3, y - 3, 7, 7), ink)
        c.box((x - 1, y - 1, 3, 3), WHITE)


class Digit:
    """Keep the preview, loaded masks, counter, and real Tick checks independent."""

    def __init__(self):
        self.preview = self.q = 0
        self.draft = list(START)
        self.active = START
        self.checks = {}
        self.done = False
        self.action = None
        self.edited = None
        self.copied_rows = ()

    @property
    def dirty(self):
        return tuple(self.draft) != self.active

    @property
    def live(self):
        return self.active[self.q]

    def select(self, row):
        self.preview = row
        self.action = "row"

    def toggle(self, index):
        self.draft[self.preview] ^= 1 << index
        self.edited = index
        self.action = "bar"

    def toggle_painted(self, row, toggle):
        """A bar click belongs to the row whose bars were drawn."""
        if row == self.preview:
            toggle()

    def load(self):
        updated = tuple(self.draft)
        self.copied_rows = tuple(row for row, (old, new) in enumerate(zip(self.active, updated, strict=True))
                                 if old != new)
        self.checks = {row: result for row, result in self.checks.items() if row not in self.copied_rows}
        self.action = "load"
        self.active = updated

    def tick(self):
        self.q = (self.q + 1) % 4
        self.checks[self.q] = self.live == GOALS[self.q]
        self.done |= len(self.checks) == 4 and all(self.checks.values())
        self.action = "tick"

    def controls(self):
        for row, rect in enumerate(ROWS):
            key = (None, pg.K_RIGHT, None, pg.K_LEFT)[(row - self.preview) % 4]
            yield rect, key, partial(self.select, row)
        for index, (rect, aliases) in enumerate(zip(BARS, KEYS, strict=True)):
            for key in aliases:
                yield rect, key, partial(self.toggle, index)
        yield LOAD, pg.K_l, self.load
        yield TICK, pg.K_t, self.tick

    def advice(self):
        if self.done and not self.dirty and len(self.checks) == 4 and all(self.checks.values()):
            return "cheer", (
                "All four digits passed! This sign follows its own counter from 0 to 3 and back to 0.",
                "The counter saves a number. The decoder turns that number into lit bars.",
                "Try changing one draft row. What stays the same until you Load?",
            )
        if self.action == "tick" and not self.checks[self.q]:
            return "oops", (
                f"The loaded sign at count {self.q} looks wrong. Check the draft for row {self.q:02b}.",
                "Compare the shape with the target beside the draft. Look for a gap or an extra stroke.",
                "After your repair, Load and Tick around until the sign reaches that count again.",
            )
        if self.action == "tick":
            next_step = "Load when your draft is ready." if self.dirty else "Each row needs its own check mark."
            return "think", (
                f"Tick moved Q to {self.q:02b}. The decoder read that loaded row. {next_step}",
                "The saved bits pick the live row. You can edit any draft row without moving the count.",
                "If a row fails, change its draft, Load, and then test that count again.",
            )
        if self.dirty:
            return "think", (
                "The draft changed. Load copies it into the decoder. The sign uses the row picked by Q.",
                "Load replaces bar patterns. It leaves the saved count where it is.",
                "After loading, Tick until the counter reaches a row you want to test.",
            )
        if self.action == "load":
            if not self.copied_rows:
                note = f"The draft is already loaded. Q still selects row {self.q:02b}."
            elif self.q in self.copied_rows:
                note = f"{self.copy_receipt()}. Q stayed at {self.q:02b}. The sign reads its new bars."
            else:
                note = f"{self.copy_receipt()}. Q still selects {self.q:02b}, so the sign stayed the same."
            if self.done:
                note = f"Badge kept! {note}"
            return ("cheer" if self.done else "think"), (
                note,
                "Only changed rows need another check. Tick advances Q and checks the row it selects.",
                "The counter wraps from 3 back to 0. You can test the rows in that order.",
            )
        if self.checks:
            return "think", (
                "Tick checks the next loaded digit. Each row needs its own check mark.",
                "The saved bits pick the live row. You can edit any draft row without moving the count.",
                "If a row fails, select it, change its bars, Load, and then test that count again.",
            )
        return "hello", (
            "Some bars are wrong. Select a draft row and tap its bars to match the target digit.",
            "Pick a bar with the mouse, press 1 to 7, or use the letters A to G.",
            "Load your edits. This sign uses its own counter. Tick moves from 0 to 3 and around again.",
        )

    def copy_receipt(self):
        if not self.copied_rows:
            return "Draft already loaded"
        if len(self.copied_rows) == 1:
            return f"Copied row {self.copied_rows[0]:02b}"
        return f"Copied {len(self.copied_rows)} rows"

    def draw(self, c, age, bind=lambda action: action):
        """Present the editable decoder and actual loaded sign on the same trainer."""
        if c.reduced_motion:
            age = None
        c.board_buttons = True
        c.box((75, 166, 1130, 412), PCB, MINT)
        c.box((78, 169, 1124, 406), PCB, TRACE)
        for x in (89, 1190):
            for y in (181, 562):
                c.box((x - 5, y - 5, 10, 10), GLASS, EDGE)
                c.box((x - 3, y - 1, 6, 2), FOAM)
        self.draw_editor(c, age, bind)
        self.draw_live(c, age)
        status = "Draft changes waiting" if self.dirty else "Decoder loaded"
        if self.action == "load":
            status = self.copy_receipt()
            self.draw_copy(c, age)
        c.text(status, 125, 530, 22, SUN if self.dirty or self.action == "load" and self.copied_rows else FOAM)
        c.button(LOAD, "Load draft [L]", bind(self.load), GOLD if self.dirty else TILE,
                 INK if self.dirty else WHITE)
        clock_wave(c.screen, (779, 527, 143, 23), age if self.action == "tick" else None)
        c.button(TICK, "Tick [T]", bind(self.tick), MINT, INK)

    def draw_editor(self, c, age, bind):
        c.box((102, 185, 625, 321), DEEP, TRACE)
        c.text("Draft digits", 125, 199, 24, SUN, True)
        c.text("Choose a row [Left/Right]", 465, 202, 18, FOAM)
        for index, rect in enumerate(ROWS):
            active = self.preview == index
            c.button(rect, f"{index:02b}  ·  {index}", bind(partial(self.select, index)),
                     GOLD if active else TILE, INK if active else WHITE)
            if self.action == "load" and index in self.copied_rows:
                for x in (rect.left + 6, rect.right - 13):
                    c.box((x, rect.top - 5, 7, 2), GOLD)
            if active and self.action == "row" and age is not None and age < .24:
                spread = round((rect.w - 20) * age / .24)
                c.box((rect.x + 10, rect.y + 6, max(8, spread), 3), WHITE)
        # Show a printed numeral and let the learner find the bars that match it.
        c.box((124, 314, 110, 127), SEA, EDGE)
        center(c, "Target", (178, 335), 20, FOAM)
        center(c, self.preview, (178, 388), 60, WHITE, True)
        c.box((247, 286, 237, 213), GLASS, TRACE)
        for index, (bar, rect) in enumerate(zip(SEGMENTS, BARS, strict=True)):
            lit = bool(self.draft[self.preview] & (1 << index))
            tap = self.action == "bar" and self.edited == index and age is not None and age < .25
            draw_segment(c, rect, lit=lit, live=False, focused=rect.collidepoint(c.pointer) or tap,
                         flash=tap and age < .12)
            color = INK if lit else WHITE
            if rect.w < rect.h:
                center(c, bar.upper(), (rect.centerx, rect.centery - 10), 17, color, True)
                center(c, index + 1, (rect.centerx, rect.centery + 10), 17, color, True)
            else:
                center(c, f"{bar.upper()} {index + 1}", rect.center, 17, color, True)
            toggle = bind(partial(self.toggle, index))
            c.targets.append((rect, partial(self.toggle_painted, self.preview, toggle)))
        center(c, "Tap a bar", (598, 367), 24, WHITE, True)
        center(c, "1–7 or A–G", (598, 400), 20, FOAM)

    def draw_live(self, c, age):
        c.box((747, 185, 432, 321), DEEP, TRACE)
        c.text("Live sign", 772, 199, 24, MINT, True)
        c.box((1002, 196, 150, 37), SEA, MINT)
        center(c, f"Q = {self.q:02b}", (1077, 214), 22, WHITE, True)
        read_age = age if self.action == "tick" else None
        show_copy = self.action == "load" and self.q in self.copied_rows
        border = GOLD if show_copy else MINT if read_age is not None and .22 <= read_age < .50 else TRACE
        c.box(LIVE_SIGN, GLASS, border)
        for index, rect in enumerate(LIVE_BARS):
            draw_segment(c, rect, lit=bool(self.live & (1 << index)), live=True)
        center(c, "Loaded rows", (1088, 263), 18, WHITE)
        center(c, "Tick checks", (1088, 477), 17, FOAM)
        for row, rect in enumerate(LOADED_ROWS):
            y = rect.centery
            current = row == self.q
            copied = self.action == "load" and row in self.copied_rows
            c.box(rect, "#174d50" if current else SEA, GOLD if copied else MINT if current else EDGE)
            center(c, f"{row:02b}", (1048, y), 18, MINT if current else WHITE)
            loaded_digit(c, 1083, y, self.active[row])
            check_mark(c, 1128, y, self.checks.get(row))

        # Q addresses the highlighted row; its loaded bits drive the sign.
        x, y = LOADED_ROWS[self.q].midleft
        address = ((1077, 233), (1077, 243), (1011, 243), (1011, y), (x, y))
        read = ((x, y + 7), (LIVE_SIGN.right + 1, y + 7))
        pg.draw.lines(c.screen, READ_LINE, False, address, 2)
        pg.draw.line(c.screen, MINT, *read, 2)
        end, cy = read[-1]
        pg.draw.polygon(c.screen, MINT, ((end + 7, cy - 5), (end, cy), (end + 7, cy + 5)))
        trace_pulse(c, address, read_age, .23, MINT)
        if read_age is not None:
            trace_pulse(c, read, read_age - .23, .14, MINT)

    def draw_copy(self, c, age):
        """Show Load writing masks to the rows that changed, apart from the Q trace."""
        if not self.copied_rows:
            return
        trunk_x = 1166
        path_start = (LOAD.midbottom, (LOAD.centerx, 569), (trunk_x, 569))
        for row in self.copied_rows:
            x, y = LOADED_ROWS[row].midright
            path = (*path_start, (trunk_x, y), (x + 2, y))
            pg.draw.lines(c.screen, COPY_LINE, False, path, 2)
            pg.draw.polygon(c.screen, GOLD, ((x + 9, y - 5), (x + 2, y), (x + 9, y + 5)))
            trace_pulse(c, path, age, .46, GOLD)
