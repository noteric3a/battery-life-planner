"""Illustrated instrument instructions on circuits separate from the live lab."""

from dataclasses import dataclass
from functools import partial
from math import tau

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, SIZE, TILE, WHITE, Console
from battery_quest.island.island_art import FOAM, SUN, center
from battery_quest.island.island_board import BOARD, point
from battery_quest.island.island_scenery import BAY, lesson_frame
from battery_quest.meter_bay import rooftop
from battery_quest.meter_bay.bench_board import draw_bench, draw_probe, pad
from battery_quest.meter_bay.bench_instruments import GRID, draw_instrument
from battery_quest.meter_bay.bench_session import Experiment

BACK_TO_BENCH = pg.Rect(1027, 62, 176, 43)
REPLAY_DEMO = pg.Rect(76, 686, 158, 40)
ASK_TRIPLE_T = pg.Rect(251, 686, 172, 40)
STEP_SECONDS = 2.15
PROBE_SECONDS = 0.72


@dataclass(frozen=True)
class Step:
    """One visual change on the example circuit."""

    caption: str
    pair: str = ""
    powered: bool = True
    linked: bool = False
    mark: str = ""


@dataclass(frozen=True)
class Slide:
    """A tab, an example lab and the instrument used to demonstrate it."""

    title: str
    lab: int
    mode: str
    steps: tuple[Step, ...]


SLIDES = (
    Slide("Probes", 1, "V", (
        Step("Red goes on the + rail first.", "+"),
        Step("Then black goes on the − rail.", "+-"),
        Step("Both tips connected   ·   5.00 V", "+-"),
    )),
    Slide("Voltage (V)", 3, "V", (
        Step("Power stays on. Red touches one end of the resistor.", "A"),
        Step("Black touches the other end. The loop stays intact.", "AB"),
        Step("Red minus black   ·   2.50 V across the resistor", "AB"),
    )),
    Slide("Resistance (Ω)", 11, "Ω", (
        Step("Switch the supply off to measure resistance.", powered=False),
        Step("Red on +. Try measuring across the open link.", "+", powered=False),
        Step("Open path   ·   OL", "+A", powered=False),
        Step("Meter test current   ·   1.00 kΩ across the resistor", "BA", powered=False),
    )),
    Slide("Current (mA)", 11, "mA", (
        Step("Switch off before opening the loop.", powered=False, linked=True),
        Step("Open the link. The meter goes in the gap.", powered=False),
        Step("Red goes on the supply side of the gap.", "+", powered=False),
        Step("Black goes on the other side.", "+A", powered=False),
        Step("Power on   ·   5.00 mA through the meter", "+A"),
    )),
    Slide("Scope", 16, "Scope", (
        Step("Red goes on the signal at A.", "A"),
        Step("Black on the − rail gives a 0 V reference.", "A-"),
        Step("Freeze the wave. One repeat takes 1 ms.", "A-", mark="period"),
        Step("Top minus bottom gives a 4 V peak-to-peak swing.", "A-", mark="swing"),
    )),
)


def probe_motion(step, previous, age):
    """Return the moving tip and its path, leaving other tips attached."""
    if age >= PROBE_SECONDS:
        return None
    for i, name in enumerate(step.pair):
        old = previous[i:i + 1]
        if old == name:
            continue
        end = pg.Vector2(point(pad(name)))
        park = end + (85 if i == 0 else -85, 65)
        start = pg.Vector2(point(pad(old))) if old else park
        fraction = 1 - (1 - age / PROBE_SECONDS) ** 2
        return i, name, start.lerp(end, fraction)


def draw_wave(c, copy, reading, scale, mark):
    """Enlarge a frozen scope trace and mark exactly one quantity."""
    bounds = pg.Rect(77, 255, 811, 383)
    c.screen.blit(pg.transform.scale(copy.subsurface(GRID), bounds.size), bounds)
    c.box((bounds.x, bounds.bottom, bounds.w, 37), rooftop.NIGHT)
    center(c, f"{scale:g} ms per square", (bounds.centerx, bounds.bottom + 18), 17, FOAM)
    period = 1000 / reading.frequency
    # The preview uses the same trigger, amplitude and time base as the bench scope.
    first_peak = ((0.25 - reading.phase / tau) % 1) * period
    x = bounds.left + round(bounds.w * first_peak / (10 * scale))
    y = bounds.bottom - round(bounds.h * (1 + reading.value + reading.amplitude) / 6)
    if mark == "period":
        other = x + round(bounds.w * period / (10 * scale))
        for endpoint in (x, other):
            pg.draw.circle(c.screen, GOLD, (endpoint, y), 7)
        pg.draw.line(c.screen, GOLD, (x, y - 15), (other, y - 15), 3)
        center(c, f"{period:g} ms", ((x + other) // 2, y - 31), 16, GOLD)
    else:
        low = bounds.bottom - round(bounds.h * (1 + reading.value - reading.amplitude) / 6)
        trough = x + round(bounds.w * period / (20 * scale))
        pg.draw.circle(c.screen, GOLD, (x, y), 7)
        pg.draw.circle(c.screen, GOLD, (trough, low), 7)
        bracket = bounds.right - 89
        for endpoint, row in ((x, y), (trough, low)):
            pg.draw.line(c.screen, GOLD, (endpoint, row), (bracket, row), 2)
        pg.draw.line(c.screen, GOLD, (bracket, y), (bracket, low), 3)
        center(c, f"{2 * reading.amplitude:g} V", (bracket + 42, (y + low) // 2), 16, GOLD)


class FieldGuide:
    """Replay a short circuit demonstration while the player's lab is paused."""

    def __init__(self, bay):
        self.bay = bay
        self.preview = Console(pg.Surface(SIZE))
        self.index = self.manual_step = 0
        self.started = 0

    @property
    def slides(self):
        return SLIDES if self.bay.number >= 16 else SLIDES[:-1]

    def show(self, index):
        """Open an available slide and reset its own demonstration."""
        self.index = max(0, min(len(self.slides) - 1, index))
        self.manual_step = 0
        self.started = self.bay.time
        slide = self.slides[self.index]
        self.example = Experiment(slide.lab)
        self.example.mode = slide.mode
        self.bay.c.targets.clear()

    def replay(self):
        """Replay the motion or advance one still image in reduced motion."""
        if self.bay.c.reduced_motion:
            self.manual_step = (self.manual_step + 1) % len(self.slides[self.index].steps)
        else:
            self.started = self.bay.time

    def draw_example(self, c, step, previous, age):
        """Use the bench renderer and solver to show what each probe actually reads."""
        preview = self.preview
        preview.targets.clear()
        preview.reduced_motion = c.reduced_motion
        preview.screen.fill(rooftop.NIGHT)
        example = self.example
        example.powered = step.powered
        if example.linked != step.linked:
            example.linked = step.linked
            example.reconnect()
        motion = None if c.reduced_motion else probe_motion(step, previous, age)
        leads = list(step.pair.ljust(2))
        target = None
        if motion:
            i, target, tip = motion
            leads[i] = " "
        example.red, example.black = (pad(lead) if lead != " " else None for lead in leads)
        reading = example.read()
        draw_bench(preview, example, reading, target, None, self.bay.game.now)
        if motion:
            draw_probe(preview.screen, tip, i == 0, True)
        draw_instrument(
            preview, example.mode, reading, self.bay.game.now,
            powered=example.powered, scope_unlocked=False, scale=example.scale,
            frozen=bool(step.mark), select_mode=None, toggle_power=None,
            cycle_scale=None, toggle_freeze=None, logged=False, pointer=(-1, -1),
        )
        if step.mark:
            draw_wave(c, preview.screen, reading, example.scale, step.mark)
        else:
            board = preview.screen.subsurface(BOARD)
            c.screen.blit(pg.transform.scale(board, (814, 401)), (76, 257))
        instrument = preview.screen.subsurface((938, 18, 324, 561))
        c.screen.blit(pg.transform.scale(instrument, (261, 452)), (942, 213))

    def draw(self):
        """Draw one illustrated topic, with tabs and a way back to the real bench."""
        c = self.bay.c
        c.screen.blit(rooftop.skyline(SIZE), (0, 0))
        lesson_frame(c, (42, 32, 1196, 717), BAY)
        c.text("Field guide", 76, 68, 25, SUN, True)
        c.button(BACK_TO_BENCH, "Back to bench", self.bay.guide)
        width = 1127 // len(self.slides)
        for i, slide in enumerate(self.slides):
            active = i == self.index
            c.button(
                (76 + i * width, 121, width - 9, 44), slide.title, partial(self.show, i),
                MINT if active else TILE, INK if active else WHITE,
            )
        slide = self.slides[self.index]
        elapsed = self.bay.time - self.started
        last = len(slide.steps) - 1
        i = self.manual_step if c.reduced_motion else min(last, int(elapsed / STEP_SECONDS))
        step = slide.steps[i]
        c.text(step.caption, 76, 203, 23, WHITE, width=818)
        self.draw_example(c, step, slide.steps[i - 1].pair if i else "", elapsed - i * STEP_SECONDS)
        replay = "Next action   >" if c.reduced_motion and i < last else "Replay demo"
        c.button(REPLAY_DEMO, replay, self.replay)
        c.button(ASK_TRIPLE_T, "Ask Triple T", partial(self.bay.teach_meter, slide.mode))
        if self.index:
            c.button((929, 686, 122, 40), "<   Back", partial(self.show, self.index - 1))
        if self.index + 1 < len(self.slides):
            c.button((1064, 686, 139, 40), "Next   >", partial(self.show, self.index + 1), MINT, INK)
