"""Show how the Night Watch inverter drives an output on the player's board."""

from dataclasses import dataclass
from functools import lru_cache
from math import isclose

import pygame as pg

from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.island.gate_display import TRACE, gate_feed_warning, moving_bit
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_branches import miniature
from battery_quest.island.island_levels import Module
from battery_quest.island.island_meter import dc_sources, solve
from battery_quest.island.island_parts import symbol
from battery_quest.island.island_pulse import LOW_TRACE, YELLOW, pulse
from battery_quest.island.island_troubleshooting import checked_contact
from battery_quest.island.practice_choice import choose, draw_choice


CHOICES = tuple(pg.Rect(107 + i * 366, 509, 336, 54) for i in range(3))
LABELS = ("Your board", "A off", "A on")
CHIP = pg.Rect(319, 232, 244, 171)
PORTS = tuple(pg.Rect(*rect) for rect in (
    (129, 275, 149, 84), (608, 275, 148, 84), (332, 159, 218, 53), (332, 427, 218, 52),
))
LAMP = pg.Rect(786, 145, 389, 344)
CHECK = "Choose Check circuit, then Explain, to see where to trace."
SOURCES = {"A": "Button A", "N": "NOT output", "+": "5 V rail", "-": "0 V rail"}


@dataclass(frozen=True)
class NightReading:
    state: str
    gate: Module | None = None
    lamp: Module | None = None
    resistor: Module | None = None
    a: int | None = None
    input: int | None = None
    output: int | None = None
    output_voltage: float | None = None
    drive: int | None = None
    power: int | None = None
    enable: int | None = None
    enabled: bool = False
    powered: bool = False
    lit: bool = False
    lamp_first: bool | None = None
    lamp_source: str | None = None
    missing: tuple = ()


@lru_cache(maxsize=8)
def held_voltage(circuit, inputs):
    """Use the board's meter model for a released terminal pulled through a resistor."""
    row = circuit.rows[int(inputs, 2)]
    measured = solve(circuit, circuit.nodes["N"], dc_sources(circuit, row.levels))
    return measured[0] if measured is not None else None


def observe_night(circuit, row):
    """Distinguish a measured value at OUT from the signal driven by this gate."""
    if circuit.short:
        return NightReading("short")
    nodes = circuit.nodes
    levels = row.levels if row else {}
    gate = next((m for m in circuit.blocks if m.op == "NOT"), None)
    lamp = next((m for m in circuit.parts if m.led), None)
    resistor = next((m for m in circuit.parts if m.ohms), None)
    feed = circuit.led_feed(lamp.pins) if lamp else None
    source = circuit.signal_source(nodes[feed]) if feed else None
    # Keep a complete physical path visible even while the NOT source is unpowered.
    if feed and gate and source is None and nodes[feed] == nodes[gate.pins[-1]]:
        source = gate.pins[-1]
    missing = tuple((pin, rail) for pin, rail in circuit.required_rails.items() if nodes[pin] != nodes[rail])
    enable, data, power, output = (levels.get(p) for p in ("N-", "N1", "N+", "N"))
    powered = bool(gate and gate not in circuit.gate_supply_faults)
    enabled = powered and enable == 0
    drive = output if enabled and data is not None else None
    output_voltage = 5 * output if output is not None else None
    if output is None and gate and row:
        output_voltage = held_voltage(circuit, row.inputs)
        if output_voltage is not None:
            output = next((bit for bit in (0, 1) if isclose(output_voltage, 5 * bit, abs_tol=1e-6)), None)
    lit = bool(row and "L" in row.lit and "L" not in row.unprotected)
    if circuit.bare_leds:
        state = "bypass"
    elif not circuit.error:
        state = "ready"
    elif not all((gate, lamp, resistor, "A" in nodes)):
        state = "parts"
    elif missing:
        state = "power"
    elif any(test.levels.get(gate.enable) != 0 for test in circuit.rows):
        state = "enable"
    elif circuit.signal_source(nodes[gate.pins[0]]) != "A":
        state = "signal"
    elif source != "N":
        state = "load"
    else:
        state = "wiring"
    return NightReading(state, gate, lamp, resistor, levels.get("A"), data, output, output_voltage, drive, power,
                        enable, enabled, powered, lit, feed == "L" if source is not None else None, source, missing)


def night_lines(game, reading, number):
    state = reading.state
    circuit = game.circuit
    check = "Choose Explain to trace the marked connection." if checked_contact(game) else CHECK
    if state == "short":
        return "Two sources share a strip. Clear the conflict before testing.", check
    if game.moving_wire or game.moving is not None:
        return "Finish the move to see what changed.", "On the board, Esc puts it back."
    if state == "parts":
        return ("Look in Parts for the button, NOT gate, watch lamp and 330 Ω resistor.",
                "The gate flips the button’s signal before the lamp sees it.")
    if state == "bypass":
        return ("The watch lamp has a path that skips the 330 Ω resistor.",
                "Trace through the lamp and back to ground. Which route goes around the resistor?")
    if state == "power":
        if warning := gate_feed_warning(circuit, game.evaluate_wiring, reading.missing):
            return warning, check
        if clue := game.power_clue:
            return clue.question, clue.follow_up
        return "Check the button and gate’s power contacts.", check
    if state == "enable":
        pin = reading.gate.enable
        if circuit.wrong_feed(pin, "-"):
            detail = "Trace the existing EN connection before changing it."
        elif warning := gate_feed_warning(circuit, game.evaluate_wiring, ((pin, "-"),), action="changing EN"):
            detail = warning
        else:
            detail = "Follow EN on your board. Does it get a steady low signal?"
        if reading.enable == 0:
            headline = "NOT is enabled now. What happens to EN at the other A setting?"
        elif reading.enable == 1:
            headline = "EN is high. NOT releases its output even with power connected."
        else:
            headline = "EN has no signal. A low signal enables this gate."
        return headline, detail
    if state == "signal":
        return ("NOT needs the button’s signal at IN.",
                "Trace the button toward the gate. What reaches IN when A changes?")
    if state == "load":
        clue = ("Trace the signal through both the lamp and resistor." if number == 1
                else "Follow the path back to 0 V. The resistor can sit on either side of the lamp.")
        return "Check the path from the gate’s output through the lamp.", clue
    if state == "ready":
        return "Enabled NOT flips the input. Try the two A settings in Task help.", (
            game.trial[1] if game.trial else "Choose Finish level."
        )
    return "Follow the signal and its return through the watch lamp.", check


def night_watch_hint(game, number=1, *, task=False):
    actual = observe_night(game.circuit, game.live)
    lines = night_lines(game, actual, number)
    drawing = actual.state != "short" and not game.moving_wire and game.moving is None
    views = (actual,)
    if task or actual.state == "enable":
        pause = game.input_pause
        if not pause and drawing and len(game.circuit.rows) == 2:
            views += tuple(observe_night(game.circuit, row) for row in game.circuit.rows)
        if task:
            if pause:
                note = "Choose Done. " + pause
                drawing = False
            elif game.ready:
                note = "Choose Done, then Finish level."
            elif game.can_record:
                note = "Choose Done, then Check task."
            else:
                setting = "on" if game.trial[0] == "1" else "off"
                note = f"Try the examples. On the board, turn A {setting} for the next check."
            lines = (note,)
    return NightHint(lines, views, task, drawing)


def volts(bit, *, open_text="OPEN"):
    return open_text if bit is None else f"{bit * 5} V"


def out_label(reading):
    if reading.output_voltage is not None:
        value = volts(reading.output) if reading.output is not None else f"{reading.output_voltage:.2f} V"
        return ("Held " if reading.drive is None else "") + value
    return "?" if reading.enabled else "FLOAT"


@dataclass
class NightHint:
    lines: tuple
    views: tuple
    task: bool
    drawing: bool
    selected: int = 0

    @property
    def reading(self):
        return self.views[self.selected]

    @property
    def state(self):
        return self.reading.state

    def interactive(self, page):
        return self.drawing and len(self.views) == 3 and page == (0 if self.task else 1)

    def event(self, c, page, event):
        if not self.interactive(page) or (index := choose(event, CHOICES)) is None:
            return False
        self.selected = index
        c.press(CHOICES[index].center)
        return True

    def reply(self):
        if self.selected == 0:
            return Reaction("These are your board’s current signals.")
        r = self.reading
        if r.drive is not None:
            return Reaction(f"IN is {r.input}. Enabled NOT sends {volts(r.drive)}.")
        if r.output_voltage is not None:
            return Reaction(f"Another connection holds OUT at {r.output_voltage:g} V.", "?")
        if r.enabled:
            return Reaction("The gate is enabled. IN has no signal for it to flip.", "?")
        return Reaction("OUT floats in this case. The gate sends no bit.", "?")

    def draw(self, c, page, age):
        if not self.drawing or page != (0 if self.task else 1):
            return False
        c.box((74, 63, 1132, 523), DEEP, MINT)
        c.box((82, 71, 1116, 507), SEA, EDGE)
        center(c, "Night watch", (640, 105), 33, SUN, True)
        if self.interactive(page):
            center(c, "Practice view" if self.selected else "Your board", (1040, 105), 22, MINT)
        c.box((107, 145, 664, 344), DEEP, EDGE)
        if self.reading.gate is None:
            center(c, "NOT gate in Parts", (439, 317), 30, FOAM)
        else:
            draw_inverter(c, self.reading, age)
        draw_lamp(c, self.reading, age)
        if self.interactive(page):
            for i, (rect, label) in enumerate(zip(CHOICES, LABELS, strict=True)):
                if i == self.selected:
                    draw_choice(c, rect, i + 1, label, MINT)
                else:
                    draw_choice(c, rect, i + 1, label)
        return True


def draw_inverter(c, r, age):
    incoming, outgoing, power, enable = PORTS
    ink = MINT if r.enabled else GOLD
    c.box(CHIP, SEA, ink)
    in_path = (incoming.midright, CHIP.midleft)
    out_path = (CHIP.midright, outgoing.midleft)
    rails = ((power.midbottom, CHIP.midtop, TRACE[r.power]), (CHIP.midbottom, enable.midtop, TRACE[r.enable]))
    for a, b, tint in (*rails, (*in_path, TRACE[r.input]), (*out_path, TRACE[r.drive])):
        pg.draw.line(c.screen, tint, a, b, 5)
    if r.drive is not None and not c.reduced_motion:
        phase = (age % 1.64) / 1.64
        moving_bit(c.screen, in_path, r.input, phase, size=5)
        moving_bit(c.screen, out_path, r.drive, phase, size=5)
    art = pg.transform.scale_by(symbol("NOT"), 9)
    if not r.enabled:
        art = art.copy()
        art.set_alpha(124)
    c.screen.blit(art, art.get_rect(center=(CHIP.centerx, CHIP.centery - 10)))
    state = "ENABLED" if r.enabled else "DISABLED" if r.enable == 1 else "EN open"
    if not r.powered:
        state = "Needs power"
    pg.draw.circle(c.screen, MINT if r.enabled else EDGE, (CHIP.x + 27, CHIP.bottom - 25), 7)
    center(c, state, (CHIP.centerx, CHIP.bottom - 25), 25, ink)
    values = (("IN", volts(r.input), TRACE[r.input]), ("OUT", out_label(r), TRACE[r.output]),
              ("POWER", volts(r.power), MINT if r.powered else GOLD), ("EN", volts(r.enable), TRACE[r.enable]))
    for rect, (label, value, tint) in zip(PORTS, values, strict=True):
        c.box(rect, DEEP, tint)
        if rect.w > rect.h * 2:
            center(c, label, (rect.centerx - 46, rect.centery), 24, WHITE)
            center(c, value, (rect.centerx + 48, rect.centery), 26, tint)
        else:
            center(c, label, (rect.centerx, rect.y + rect.h // 4), 24, WHITE)
            center(c, value, (rect.centerx, rect.bottom - rect.h // 4), 26, tint)


def draw_lamp(c, r, age):
    c.box(LAMP, DEEP, EDGE)
    x, y = LAMP.centerx, 325
    center(c, "Watch lamp", (x, 180), 30, SUN)
    status = "BYPASS" if r.state == "bypass" else "In Parts" if r.lamp is None else "ON" if r.lit else "OFF"
    center(c, status, (x, 231), 32, GOLD if status == "BYPASS" else MINT if r.lit else FOAM)
    if r.state == "bypass":
        center(c, "Path skips 330 Ω", (x, y), 25, GOLD)
    elif r.lamp_first is not None:
        path = ((LAMP.x + 34, y), (LAMP.right - 34, y))
        pg.draw.line(c.screen, YELLOW if r.lit else LOW_TRACE, *path, 6)
        if r.lit:
            steady = (path[0], (LAMP.x + 98, y))
            pulse(c.screen, steady if c.reduced_motion else path,
                  (age % 1.8) / 1.65, steady=c.reduced_motion, radius=6)
        parts = (r.lamp, r.resistor) if r.lamp_first else (r.resistor, r.lamp)
        for dx, part in zip((-67, 67), parts, strict=True):
            art = pg.transform.scale_by(miniature(part, True, r.lit), 3 if part.led else 2)
            c.screen.blit(art, art.get_rect(center=(x + dx, y)))
        source = SOURCES.get(r.lamp_source, r.lamp_source)
        center(c, f"{source} to 0 V  ·  330 Ω", (x, 395), 24, FOAM)
    elif r.lamp:
        art = pg.transform.scale_by(miniature(r.lamp, True, r.lit), 4)
        c.screen.blit(art, art.get_rect(center=(x, y)))
        center(c, "Trace the lamp’s path", (x, 395), 24, GOLD)
    if r.output_voltage is not None and r.drive is None:
        center(c, "OUT held by another connection", (x, 451), 21, FOAM)
