"""Compare the two lanterns on one input row without flipping the live switches."""

from functools import partial

import pygame as pg

from battery_quest.common.console import INK, MINT, RED, TILE, WHITE
from battery_quest.island.clock_art import control
from battery_quest.island.fixtures import capture_frame
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_choices import MODIFIERS, SHORTCUTS
from battery_quest.island.island_parts import mounted_fixture

CASES = (("100", "Dock A calls"), ("010", "Dock B calls"), ("101", "A + permit"),
         ("001", "Permit only"), ("000", "No calls"))
READINGS = {"0": ("0  Off", FOAM), "1": ("1  On", SUN), "?": ("?  Unknown", WHITE), "!": ("!  Unsafe", RED)}
APPLY = pg.Rect(692, 643, 314, 66)
BACK = pg.Rect(1024, 643, 177, 66)


def buttons(small, count=len(CASES)):
    pitch = 236 if small else 220
    if count > len(CASES):
        pitch = 196 if small else 182
    left = 640 - count * pitch // 2
    return tuple(pg.Rect(left + i * pitch + 6, 164, pitch - 12, 68) for i in range(count))


def lamp_card(c, lamp, name, bit, x, frame):
    """Use the mounted lamp art and keep an open signal distinct from a real zero."""
    small = c.small_window
    w = 246 if small else 224
    label, ink = READINGS[bit]
    c.box((x - w // 2, 380, w, 221), DEEP, ink if bit in "1!" else EDGE)
    center(c, f"{name} ({lamp.pins[0]})", (x, 411), 27 if small else 25, WHITE)
    state = (bit == "1", frame if bit == "1" else 0, None, bit == "?")
    image = mounted_fixture(lamp, state, (162, 108) if small else (135, 90))
    c.screen.blit(image, image.get_rect(center=(x, 492)))
    center(c, label, (x, 570), 29 if small else 26, ink)


class FerryLanternGoal:
    """Only Try on board applies a preview. Back leaves the original inputs alone."""

    def __init__(self, game, tested=None):
        self.game = game
        self.lamps = {m.pins[0]: m for m in game.level.modules if m.led}
        self.tested = tested
        self.cases = CASES
        self.index = next((i for i, (pattern, _) in enumerate(self.cases) if pattern == tested), 0)
        if tested is not None and self.cases[self.index][0] != tested:
            self.index = len(self.cases)
            self.cases = (*self.cases, (tested, "Tested row"))
        self.painted = None
        self.entered = game.c.animation_time
        self.pause = game.input_pause

    def select(self, index):
        if index != self.index:
            self.index = index
            self.entered = self.game.c.animation_time

    def close(self, apply=False):
        g = self.game
        if self.painted is None or g.mode != "ferry_goal":
            return
        if apply and (self.painted != self.index or self.pause or g.input_pause):
            return
        self.painted = None
        g.c.targets.clear()
        g.close_ferry_goal(self.cases[self.index][0] if apply else None)

    def event(self, event):
        """Dispatch keys through the displayed buttons. Wait for a changed example before applying."""
        g = self.game
        if self.painted is None or g.mode != "ferry_goal" or g.drawn_mode != g.mode:
            return
        if getattr(event, "repeat", False) or getattr(event, "mod", 0) & MODIFIERS:
            return
        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            g.c.hit(event.pos)
        elif event.type == pg.KEYDOWN:
            index = SHORTCUTS.get(event.key)
            if index is not None and index < len(self.cases):
                g.c.hit(self.choices[index].center)
            elif event.key in (pg.K_RETURN, pg.K_KP_ENTER):
                g.c.hit(APPLY.center)
            elif event.key == pg.K_ESCAPE:
                g.c.hit(BACK.center)

    def draw(self):
        g = self.game
        c, small = g.c, g.c.small_window
        c.targets.clear()
        c.screen.fill(DEEP)
        panel = pg.Rect(22, 21, 1236, 742) if small else pg.Rect(52, 36, 1176, 712)
        c.box(panel, SEA, EDGE)
        center(c, "Two ferry lanterns", (640, 79), 32 if small else 28, SUN, True)
        center(c, "Either dock lights L1. C allows L to light.", (640, 126), 29 if small else 26, FOAM)
        self.choices = buttons(small, len(self.cases))
        size = 25 if small else 23
        if len(self.cases) > len(CASES):
            size -= 2
        for i, (rect, (pattern, label)) in enumerate(zip(self.choices, self.cases, strict=True)):
            fill = SUN if pattern == self.tested else TILE
            if i == self.index:
                fill = MINT
            control(c, rect, label, partial(self.select, i), str(i + 1), fill, size)

        pattern = self.cases[self.index][0]
        if self.tested:
            caption = "Tested inputs" if pattern == self.tested else f"Tested row {self.tested}"
            center(c, caption, (294, 280), 24 if small else 22, SUN)
        for i, (pin, bit) in enumerate(zip("ABC", pattern)):
            x = 640 + (i - 1) * 126
            c.box((x - 54, 254, 108, 52), MINT if bit == "1" else DEEP, EDGE)
            center(c, f"{pin} {bit}", (x, 280), 26, INK if bit == "1" else WHITE)

        position = int(pattern, 2)
        row = g.circuit.rows[position] if g.circuit.rows else None
        target = row.target if row else g.level.table[position]
        actual = row.actual if row else "??"
        live = "".join(str(g.bits[p]) for p in "ABC")
        heading = "This board" if pattern == live else "Board preview"
        frame = 0 if c.reduced_motion else capture_frame(c.animation_time - self.entered)
        gap = 144 if small else 130
        c.box((638, 327, 4, 274), EDGE)
        for x, title, values in ((640 - gap * 2, "Goal", target), (640 + gap * 2, heading, actual)):
            center(c, title, (x, 342), 23 if small else 21, WHITE, True)
            for pin, name, offset in (("L", "Ferry", -gap), ("L1", "Dock", gap)):
                lamp_card(c, self.lamps[pin], name, values[g.level.outputs.index(pin)], x + offset, frame)

        pause = self.pause or g.input_pause
        tip = "Compare a call with C off and on." if row else "Check the short on your board."
        center(c, pause or tip, (381, 666), 27 if small else 25, FOAM)
        center(c, "You're editing a copy of Ferry bell.", (381, 704), 22 if small else 20, WHITE)
        apply = None if pause else partial(self.close, True)
        control(c, APPLY, "Try on board", apply, "Enter" if apply else None, MINT if apply else TILE, 26)
        control(c, BACK, "Back", self.close, "Esc", TILE, 26)
        self.painted = self.index
