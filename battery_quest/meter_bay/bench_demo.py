"""Play isolated examples in Triple T's lessons using the same board, solver and meter as a lab."""

import pygame as pg

from battery_quest.common.console import GOLD, INK
from battery_quest.common.wiring import hole
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, SUN, center
from battery_quest.island.island_board import point
from battery_quest.island.island_choices import MODIFIERS
from battery_quest.meter_bay import demo_strip
from battery_quest.meter_bay.bench_board import VOLTAGE_CARD, draw_bench, pad
from battery_quest.meter_bay.bench_instruments import (
    GRID, MODE_KEYS, POWER_SWITCH, SCOPE_LESS, SCOPE_MORE, draw_instrument, scope_marks,
)
from battery_quest.meter_bay.bench_paths import TRACE
from battery_quest.meter_bay.bench_motion import MeterMotion
from battery_quest.meter_bay.bench_session import Experiment
from battery_quest.meter_bay.bench_wave import AREA, WaveRuler, enlarged_wave, point_at
from battery_quest.meter_bay.rooftop import NIGHT

TRY = pg.Rect(475, 11, 264, 55)
HIGH = pg.Rect(TRY.left, TRY.top, 128, TRY.height)
LOW = pg.Rect(HIGH.right + 8, TRY.top, 128, TRY.height)
END_DEMO = pg.Rect(751, 11, 172, 55)
PICTURES = {
    pg.K_z: "lens",
    pg.K_UP: "up", pg.K_DOWN: "down", pg.K_s: "swap", pg.K_r: "replay", pg.K_p: "bolt", pg.K_b: "probe_black",
}
UNUSED = hole(0, 10, 7)


def setup_example(mode, page):
    """Rebuild a page directly so Back works even after freezing or swapping the tips."""
    s = Experiment({"V": 1, "Ω": 6, "mA": 11, "Scope": 16}[mode])
    if mode == "Ω":
        s.power()
    s.select(mode)
    if mode == "Scope":
        s.probe(pad("A"))
        s.probe(pad("-"))
        if page == 1:
            s.cycle_scale(-1)
        if page == 3:
            s.freeze()
    elif mode == "mA":
        s.probe(pad("+"))
        s.probe(pad("A"))
        if page == 2:
            s.swap()
        if page:
            s.power()
    elif page:
        s.probe(pad("A"))
        s.probe(UNUSED if mode == "Ω" and page == 2 else pad("B"))
        if mode == "V" and page == 2:
            s.swap()
    return s


def example_labels(s, page, reading):
    """Pair one visual cue with each line of the instrument guide."""
    if s.mode == "V":
        if not page:
            return "Meet the meter", "No contact yet   ·   Three dashes", pg.Rect(1076, 463, 147, 74)
        if page == 1:
            return "Across the part", None, POWER_SWITCH
        return "Swap the tips", None, VOLTAGE_CARD
    if s.mode == "Ω":
        if not page:
            return "Power down", "Supply off   ·   Select Ω", MODE_KEYS["Ω"]
        if reading.error:
            x, y = point(s.black)
            return "Open path", "OL   ·   The test current stops", pg.Rect(x - 12, y - 12, 24, 24)
        return "One resistor", f"{reading.value / 1000:.2f} kΩ  =  {reading.value:,.0f} Ω", TRACE
    if s.mode == "mA":
        if not page:
            return "Bridge the gap", "GAP READY   ·   Supply off", pg.Rect(962, 141, 276, 101)
        if not s.powered:
            if s.current_step() == "swap":
                return "Fix the sign", None, TRACE
            return "Fix the sign", None, POWER_SWITCH
        if reading.value > 0:
            return "Current in red", f"{reading.value:.2f} mA enters red", TRACE
        return "Fix the sign", None, pg.Rect(987, 439, 222, 21)
    if not page:
        return "Find the waveform", "Signal at A   ·   Ground on the blue rail", GRID
    if page == 1:
        return "Time scale", f"10 squares  ×  {s.scale:g} ms  =  {10 * s.scale:g} ms", SCOPE_LESS.union(SCOPE_MORE)
    if page == 2:
        ruler = pg.Rect(GRID.x, GRID.bottom - 23, GRID.w, 23)
        return "Find one cycle", "Mark the start and end of one repeat", ruler
    high, low = (mark.volts for mark in scope_marks(reading, s.scale))
    return "Freeze the wave", f"{high:.2f} V  −  {low:.2f} V  =  {high - low:.2f} Vpp", GRID


class MeterDemo:
    """A guide visit owns its example. No saved probe, hint or real control is touched."""

    exit_button = END_DEMO
    manual_page = 2

    def __init__(self, mode):
        self.mode = mode
        self.page = None
        self.motion = MeterMotion()
        self.ruler = None
        self.blocked_swap = False
        self.shown_step = None

    def controls(self):
        """Offer a small repeatable experiment on the final page of each lesson."""
        if self.mode == "Scope":
            if self.page == 1:
                yield TRY, pg.K_z, "Zoom out [Z]" if self.example.scale == .1 else "Zoom in [Z]"
            elif self.page == 2:
                yield TRY, pg.K_r, "Clear marks [R]"
            elif self.page == 3:
                yield HIGH, pg.K_UP, "High [Up]"
                yield LOW, pg.K_DOWN, "Low [Down]"
        elif self.page == 2:
            s = self.example
            if self.mode == "V":
                yield TRY, pg.K_s, "Swap tips [S]"
            elif self.mode == "Ω":
                yield TRY, pg.K_b, "Reconnect [B]" if s.black == UNUSED else "Try empty strip [B]"
            elif s.current_step() == "power":
                yield TRY, pg.K_p, "Power off [P]" if s.powered else "Power on [P]"
            elif s.current_step() == "swap":
                yield TRY, pg.K_s, "Swap tips [S]"
            else:
                yield TRY, pg.K_r, "Try again [R]"

    def event(self, c, page, event):
        """Only the marked demo actions can edit the example. Never dispatch into the bench."""
        if page != self.page:
            return False
        mouse = event.type == pg.MOUSEBUTTONDOWN and event.button == 1
        if not mouse and (event.type != pg.KEYDOWN or getattr(event, "repeat", False)
                          or getattr(event, "mod", 0) & MODIFIERS):
            return False
        s = self.example
        self.blocked_swap = False
        step = None
        if self.mode == "mA" and page == self.manual_page:
            step = demo_strip.current_index(s)
            # The same button changes from Off to Swap to On. Two presses
            # on the displayed Off button must not swap unseen probes.
            if mouse and step != self.shown_step:
                return False
        if step == 0 and (demo_strip.STEPS[1].collidepoint(event.pos) if mouse else event.key == pg.K_s):
            self.blocked_swap = True
            return True
        if self.ruler and self.ruler.event(c, event):
            return True
        for rect, key, _ in self.controls():
            if mouse:
                hit = rect.collidepoint(event.pos)
                if step is not None and step < len(demo_strip.STEPS):
                    if demo_strip.STEPS[step].collidepoint(event.pos):
                        rect = demo_strip.STEPS[step]
                        hit = True
                if key == pg.K_p:
                    hit |= POWER_SWITCH.collidepoint(event.pos)
                if key == pg.K_b:
                    target = pad("B") if s.black == UNUSED else UNUSED
                    hit |= pg.Vector2(point(target)).distance_to(event.pos) <= 13
                if key in (pg.K_UP, pg.K_DOWN):
                    mark = scope_marks(s.read(), s.scale)[int(key == pg.K_DOWN)]
                    enlarged = point_at(mark.ms, mark.volts, s.scale)
                    hit |= mark.hit(event.pos) or pg.Vector2(enlarged).distance_to(event.pos) <= 28
                if key == pg.K_z:
                    hit |= SCOPE_LESS.union(SCOPE_MORE).collidepoint(event.pos)
                if not hit:
                    continue
            elif key != event.key:
                continue
            c.press(rect.center)
            if key == pg.K_z:
                s.cycle_scale(1 if s.scale == .1 else -1)
            elif key == pg.K_r and self.ruler:
                self.ruler.picked = ()
            elif key == pg.K_s:
                s.swap()
            elif key == pg.K_p:
                s.power()
            elif key == pg.K_r:
                self.example = setup_example(self.mode, page)
            elif key == pg.K_b:
                s.move_tip("black")
                s.probe(pad("B") if s.black == UNUSED else UNUSED)
            else:
                self.cursor = scope_marks(s.read(), s.scale)[int(key == pg.K_DOWN)].pos
            return True
        return mouse and self.mode == "Scope" and page > 0 and AREA.collidepoint(event.pos)

    def reply(self):
        if self.ruler:
            return self.ruler.reply()
        if self.page == self.manual_page:
            s = self.example
            if self.mode == "V":
                if s.read().value < 0:
                    return Reaction("Red is lower again. What changed about the sign when you swapped the tips?", "?")
                return Reaction("Now red is higher. The sign changed, but the two points are still 5 V apart.")
            if self.mode == "Ω":
                if s.read().error:
                    return Reaction("OL again. The test current has no way back. Which strip touches the resistor?", "?")
                return Reaction("The path is complete! The same resistor reads 1 kΩ, or 1,000 Ω.")
            if self.blocked_swap:
                return Reaction("The supply is still on. Switch it off before moving a tip in mA mode.", "!")
            if s.current_step() == "swap":
                return Reaction("Power is off. Swap the tips [S]. Which color will current enter first?", "?")
            if not s.powered:
                return Reaction("Both tips are in place. Predict the sign, then switch on [P].", "?")
            if s.read().value > 0:
                return Reaction("Current enters red now. The sign flipped and the current is still 5 mA.")
        if self.mode == "Scope" and self.page == 1:
            return Reaction("Zoom changes how much time fits on the screen. Did the frequency change?", "?")
        if self.mode == "Scope" and self.page == 3 and self.cursor:
            high, low = scope_marks(self.example.read(), self.example.scale)
            if self.cursor == high.pos:
                return Reaction("That's the top of the wave. How far down is the lowest point?", "?")
            return Reaction("There's the low point. Subtract it from the high point to find the full swing.")

    def draw(self, c, page, t):
        if self.page != page:
            self.example = setup_example(self.mode, page)
            self.page = page
            self.cursor = None
            self.ruler = (WaveRuler(self.example.read(), self.example.scale)
                          if self.mode == "Scope" and page == 2 else None)
        s = self.example
        reading = s.read()
        if self.mode == "mA" and page == self.manual_page:
            self.shown_step = demo_strip.current_index(s)
        title, caption, focus = example_labels(s, page, reading)
        c.screen.fill(NIGHT)
        c.box((18, 18, 127, 40), GOLD)
        pg.draw.polygon(c.screen, INK, ((32, 28), (46, 38), (32, 48)))
        center(c, "DEMO", (95, 38), 18, INK, True)
        c.text(title, 163, 27, 20, SUN, True)
        # HintVisit consumes these clicks above the speech bubble, even over the meter.
        demo_strip.action(c, END_DEMO, "Exit [Esc]", "back", exit_demo=True)
        power = None
        for rect, key, text in self.controls():
            if key == pg.K_p:
                power = s.power
            demo_strip.action(c, rect, text, PICTURES[key])
        self.motion.watch(c, s, cursor=self.cursor)
        demo_strip.draw(c, s, reading, page, caption, self.motion, t)
        if self.mode == "Scope" and page > 0:
            enlarged_wave(c, reading, s.scale, page, None if c.reduced_motion else t, self.ruler, self.cursor)
        else:
            draw_bench(c, s, reading, None, None, t, motion=self.motion)
        draw_instrument(
            c, s.mode, reading, t,
            powered=s.powered, scope_unlocked=False, scale=s.scale, frozen=s.frozen,
            select_mode=None, toggle_power=power, cycle_scale=None, toggle_freeze=None,
            logged=False, pointer=self.cursor or (-1, -1), current_step=s.current_step(),
            knob=self.motion.knob,
        )
        self.motion.instrument(c, s)
        pg.draw.rect(c.screen, DEEP, focus.inflate(10, 10), 5, border_radius=5)
        pg.draw.rect(c.screen, GOLD, focus.inflate(8, 8), 3, border_radius=5)
        return page == self.manual_page or self.mode == "Scope" and page > 0
