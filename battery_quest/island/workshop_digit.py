"""Repair a four-row FPGA decoder beside its running two-bit counter."""

from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, RED, TILE, WHITE
from battery_quest.common.contact_motion import along, arc_lengths
from battery_quest.island import guide_buttons
from battery_quest.island.clock_art import control
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_pulse import clock_wave
from battery_quest.meter_bay.bench_instruments import DIGITS


SEGMENTS = "abcdefg"
GOALS = tuple(sum(1 << SEGMENTS.index(bar) for bar in DIGITS[str(n)]) for n in range(4))
# One bad segment per row. Some bars are missing and some are extra.
START = tuple(mask ^ (1 << SEGMENTS.index(bar)) for mask, bar in zip(GOALS, "eaaf", strict=True))
ROWS = tuple(pg.Rect(106 + 146 * n, 184, 136, 58) for n in range(4))
ARROWS = (pg.Rect(519, 439, 65, 50), pg.Rect(596, 439, 65, 50))
LOAD = pg.Rect(441, 508, 238, 55)
TICK = pg.Rect(949, 508, 218, 55)

SHAPES = (
    (47, 0, 146, 40), (197, 25, 43, 82), (197, 121, 43, 82), (47, 188, 146, 40),
    (0, 121, 43, 82), (0, 25, 43, 82), (47, 94, 146, 40),
)
BARS = tuple(pg.Rect(shape).move(246, 260) for shape in SHAPES)
LIVE_BARS = tuple(pg.Rect(shape).move(722, 257) for shape in SHAPES)
MINI_BARS = ((5, 1, 15, 3), (20, 4, 4, 9), (20, 16, 4, 9), (5, 25, 15, 3),
             (1, 16, 4, 9), (1, 4, 4, 9), (5, 13, 15, 3))
LIVE_SIGN = pg.Rect(711, 246, 262, 250)
LOADED_ROWS = tuple(pg.Rect(1008, 267 + row * 59, 158, 50) for row in range(4))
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
    pg.draw.polygon(c.screen, WHITE if focused or flash else bright if lit else "#568592", points,
                    8 if flash else 5 if focused else 2)
    if lit:
        # A bevel and a bright face also distinguish a lit segment without its hue.
        shade = "#208b82" if live else "#c46934"
        c.box((rect.x + 8, rect.bottom - 7, rect.w - 16, 3), shade)
        c.box((rect.x + 9, rect.y + 7, rect.w - 18, 3), "#fff0a0" if not live else "#d7ffcc")


def check_mark(c, x, y, good):
    badge = pg.Rect(x - 17, y - 17, 35, 35)
    c.box(badge, GLASS, MINT if good else RED if good is False else EDGE)
    if good:
        pg.draw.lines(c.screen, MINT, False, ((x - 10, y), (x - 3, y + 7), (x + 10, y - 8)), 5)
    elif good is False:
        for dy in (-8, 8):
            pg.draw.line(c.screen, RED, (x - 8, y - dy), (x + 8, y + dy), 5)
    else:
        c.box((x - 5, y - 1, 10, 2), FOAM)


def loaded_digit(c, x, y, mask):
    """Show the seven bits actually stored for this row, including extra bars."""
    for i, shape in enumerate(MINI_BARS):
        c.box(pg.Rect(*(round(n * 1.4) for n in shape)).move(x - 17, y - 20), MINT if mask & (1 << i) else DIM)


def trace_pulse(c, path, age, duration, ink):
    if age is not None and 0 <= age < duration:
        lengths = arc_lengths(path)
        _, (x, y) = along(path, lengths, lengths[-1] * age / duration)
        c.box((x - 5, y - 5, 11, 11), ink)
        c.box((x - 2, y - 2, 5, 5), WHITE)


def pencil(c, x, y):
    for i in range(5):
        xx, yy = x + 3 * i, y - 3 * i
        c.box((xx - 5, yy - 5, 11, 11), INK)
    for i, color in enumerate((WHITE, "#ffab54", GOLD, GOLD, RED)):
        c.box((x + 3 * i - 3, y - 3 * i - 3, 7, 7), color)


def target(c, pos, number, *, zoom=False):
    """A printed numeral leaves the choice of segments to the player."""
    x, y = pos
    box = pg.Rect(0, 0, 190 if zoom else 119, 172 if zoom else 146)
    box.center = pos
    c.box(box, SEA, EDGE)
    center(c, "Target", (x, box.top + 27), 25, FOAM)
    center(c, number, (x, y + 22), 87 if zoom else 67, WHITE, True)


def sign(c, rect, rim):
    """Screws and a recessed face surround the seven lenses."""
    c.box(rect, "#213855", rim)
    c.box(rect.inflate(-10, -10), GLASS, TRACE)
    for x in (rect.left + 9, rect.right - 9):
        for y in (rect.top + 9, rect.bottom - 9):
            c.box((x - 5, y - 5, 10, 10), EDGE, INK)
            c.box((x - 3, y - 1, 6, 2), FOAM)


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

    @property
    def next_row(self):
        return (self.q + 1) % 4

    @property
    def zoom_row(self):
        """A failed Tick offers a shortcut to the row it actually tested."""
        return self.q if self.action == "tick" and not self.checks[self.q] else self.preview

    def select(self, row):
        self.preview = row
        self.action = "row"

    def step(self, direction):
        self.select((self.preview + direction) % len(ROWS))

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
        self.q = self.next_row
        self.checks[self.q] = self.live == GOALS[self.q]
        self.done |= len(self.checks) == 4 and all(self.checks.values())
        self.action = "tick"

    def editor_controls(self, rows, bars):
        for row, rect in enumerate(rows):
            key = (None, pg.K_RIGHT, None, pg.K_LEFT)[(row - self.preview) % 4]
            yield rect, key, partial(self.select, row)
        for index, (rect, aliases) in enumerate(zip(bars, KEYS, strict=True)):
            for key in aliases:
                yield rect, key, partial(self.toggle, index)

    def controls(self):
        yield from self.editor_controls(ROWS, BARS)
        yield LOAD, pg.K_l, self.load
        yield TICK, pg.K_t, self.tick

    def advice(self):
        row = f"{self.q:02b}"
        if self.done and not self.dirty and all(self.checks.values()) and len(self.checks) == 4:
            return "cheer", (
                "All four digits passed! The sign counts up to 3 and starts over at 0.",
                "Q stores the count. The chip uses that number to pick a pattern of bars.",
                "Try changing a draft. What stays the same until you Load?",
            )
        if self.action == "tick" and not self.checks[self.q]:
            if self.draft[self.q] != self.live:
                return "oops", (
                    f"Tick tested the old bars in row {row}. Your changes are waiting for Load.",
                    f"Zoom {self.q} shows both copies. Which version do you want on the sign?",
                    "Load copies every changed row. Tick around to this count to test it again.",
                )
            return "oops", (
                f"Row {row} should show {self.q}. Choose Zoom {self.q} to see its draft.",
                f"Compare the shape in Zoom {self.q} with the target. Is there a gap or an extra bar?",
                "Load your edits, then Tick back to this count to test the sign again.",
            )
        if self.action == "tick":
            return "think", (
                f"Tick moved Q to {row}. The sign shows {self.q} and earned a check!",
                "A check belongs to the bars on the chip. Editing a draft leaves those bars alone.",
                "Tick advances one step. After 3 comes 0.",
            )
        if self.dirty:
            return "think", (
                "The pencil marks an edit. Load copies all your edits to the chip.",
                "Q picks the live digit. Loading a different row leaves the sign alone.",
                "Tick moves to the next row and checks the bars on the chip.",
            )
        if self.action == "load":
            if not self.copied_rows:
                note = f"The draft is already loaded. Q still selects {row}."
            elif self.q in self.copied_rows:
                note = f"{self.copy_receipt()}. Q stayed at {row}. The sign reads its new bars."
            else:
                note = f"{self.copy_receipt()}. Q still selects {row}, so the sign stayed the same."
            if self.done:
                note = f"Badge kept! {note}"
            return ("cheer" if self.done else "think"), (
                note,
                "Only changed rows need a new check. Tick moves Q and tests the next row.",
                "Count from 0 to 3 and back to 0. Each stop needs a check.",
            )
        if self.checks:
            return "think", (
                "Each row needs a check. Tap bars to fix a draft, then Load it.",
                "Q picks the sign on the right. Your draft can show a different row.",
                "Tick tests the next row on the chip. After 3 comes 0.",
            )
        return "hello", (
            f"Can you make a {self.preview}? Tap bars on the draft to turn them on or off.",
            "Choose a row with the arrows. Zoom shows that row beside its copy on the chip.",
            "Use Load to copy your edits. Tick visits the next row and tests its sign.",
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
        status = "Edits waiting" if self.dirty else "Draft on chip"
        if self.action == "load":
            status = self.copy_receipt()
            self.draw_copy(c, age)
        center(c, status, (263, 535), 25, SUN if self.dirty or self.action == "load" else FOAM)
        control(c, LOAD, "Load draft", bind(self.load), "L", GOLD if self.dirty else TILE, 27)
        clock_wave(c.screen, (751, 521, 159, 28), age if self.action == "tick" else None)
        control(c, TICK, f"Tick to {self.next_row:02b}", bind(self.tick), "T", MINT, 28)

    def draw_rows(self, c, rows, age, bind):
        """A pencil means pending edits, independent of the chip's test results."""
        for index, rect in enumerate(rows):
            active = self.preview == index
            c.game_button(rect, "", bind(partial(self.select, index)), GOLD if active else TILE)
            face = c.button_face(rect)
            x, y = face.centerx - 6, face.centery - 2
            ink = INK if active else WHITE
            center(c, f"{index:02b}", (x - 34, y), 24, ink)
            c.box((x - 11, y - 2, 15, 4), ink)
            pg.draw.polygon(c.screen, ink, ((x + 11, y), (x + 3, y - 7), (x + 3, y + 7)))
            center(c, index, (x + 32, y), 24, ink, True)
            if self.active[index] != self.draft[index]:
                pencil(c, face.right - 23, y + 8)
            if active and self.action == "row" and age is not None and age < .24:
                spread = round((rect.w - 20) * age / .24)
                c.box((rect.x + 10, rect.y + 6, max(8, spread), 3), WHITE)

    def draw_arrows(self, c, arrows, bind):
        for rect, name, direction in zip(arrows, ("Left", "Right"), (-1, 1), strict=True):
            c.game_button(rect, "", bind(partial(self.step, direction)))
            cap = guide_buttons.keycap(name)
            c.screen.blit(cap, cap.get_rect(center=c.button_face(rect).move(0, -2).center))

    def draw_bars(self, c, bars, age, bind, *, zoom=False, focus=None):
        for index, rect in enumerate(bars):
            lit = bool(self.draft[self.preview] & (1 << index))
            tap = self.action == "bar" and self.edited == index and age is not None and age < .25
            focused = index == focus if zoom else rect.collidepoint(c.pointer)
            draw_segment(c, rect, lit=lit, live=False, focused=focused or tap, flash=tap and age < .12)
            color = INK if lit else WHITE
            letter = SEGMENTS[index].upper()
            if zoom and rect.w < rect.h:
                center(c, letter, (rect.centerx, rect.centery - 16), 25, color, True)
                center(c, index + 1, (rect.centerx, rect.centery + 16), 25, color)
            else:
                label = f"{letter}  {index + 1}" if zoom else letter
                center(c, label, rect.center, 26 if zoom else 22, color, True)
            toggle = bind(partial(self.toggle, index))
            c.targets.append((rect, partial(self.toggle_painted, self.preview, toggle)))

    def draw_editor(self, c, age, bind):
        c.box((96, 177, 593, 325), DEEP, TRACE)
        self.draw_rows(c, ROWS, age, bind)
        target(c, (168, 354), self.preview)
        sign(c, pg.Rect(235, 249, 262, 250), TRACE)
        self.draw_bars(c, BARS, age, bind)
        center(c, "Draft", (590, 280), 23, SUN, True)
        center(c, "Tap a bar", (590, 321), 25, WHITE)
        center(c, "A–G or 1–7", (590, 355), 22, FOAM)
        c.box((520, 385, 144, 2), TRACE)
        center(c, "Pick a row", (590, 417), 23, WHITE)
        self.draw_arrows(c, ARROWS, bind)

    def draw_live(self, c, age):
        c.box((701, 177, 483, 325), DEEP, TRACE)
        center(c, "Live sign", (842, 211), 23, MINT, True)
        c.box((1008, 186, 158, 42), SEA, MINT)
        center(c, f"Q = {self.q:02b}", (1087, 207), 23, WHITE, True)
        read_age = age if self.action == "tick" else None
        show_copy = self.action == "load" and self.q in self.copied_rows
        border = GOLD if show_copy else MINT if read_age is not None and .22 <= read_age < .50 else TRACE
        sign(c, LIVE_SIGN, border)
        for index, rect in enumerate(LIVE_BARS):
            draw_segment(c, rect, lit=bool(self.live & (1 << index)), live=True)
        center(c, "On chip", (1087, 247), 23, WHITE)
        next_row = self.next_row
        for row, rect in enumerate(LOADED_ROWS):
            y = rect.centery
            current = row == self.q
            copied = self.action == "load" and row in self.copied_rows
            c.box(rect, "#174d50" if current else SEA, GOLD if copied else MINT if current else EDGE)
            address_x = rect.left + 31
            center(c, f"{row:02b}", (address_x, y), 25, MINT if current else WHITE)
            if row == next_row:
                c.box((address_x - 16, y + 15, 32, 4), WHITE)
            loaded_digit(c, 1087, y, self.active[row])
            check_mark(c, 1137, y, self.checks.get(row))

        # Q addresses the highlighted row. Its loaded bits drive the sign.
        x, y = LOADED_ROWS[self.q].midleft
        address = ((1008, 207), (988, 207), (988, y - 6), (x, y - 6))
        read = ((x, y + 7), (LIVE_SIGN.right + 1, y + 7))
        pg.draw.lines(c.screen, READ_LINE, False, address, 4)
        pg.draw.line(c.screen, MINT, *read, 4)
        end, cy = read[-1]
        pg.draw.polygon(c.screen, MINT, ((end + 12, cy - 8), (end, cy), (end + 12, cy + 8)))
        trace_pulse(c, address, read_age, .23, MINT)
        if read_age is not None:
            trace_pulse(c, read, read_age - .23, .14, MINT)

    def draw_copy(self, c, age):
        """Show Load writing masks to the rows that changed, apart from the Q trace."""
        if not self.copied_rows:
            return
        trunk_x = 1178
        path_start = (LOAD.midbottom, (LOAD.centerx, 569), (trunk_x, 569))
        for row in self.copied_rows:
            x, y = LOADED_ROWS[row].midright
            path = (*path_start, (trunk_x, y), (x + 2, y))
            pg.draw.lines(c.screen, COPY_LINE, False, path, 2)
            pg.draw.polygon(c.screen, GOLD, ((x + 9, y - 5), (x + 2, y), (x + 9, y + 5)))
            trace_pulse(c, path, age, .46, GOLD)
