"""Show what a single wire edit changed without grading the level or touching the probes."""

from dataclasses import dataclass

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.button_art import icon
from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM
from battery_quest.island.island_circuit import Circuit


CORAL = "#ff9982"
DURATION = 4.5


@dataclass(frozen=True)
class Result:
    circuit: Circuit
    started: float
    pointer: tuple
    message: str
    supply: bool
    title: str
    detail: str
    picture: str


def after_edit(g, before):
    """Compare the actual two builds. Undo may restore a short or remove one."""
    now = g.circuit
    if not (before.short or now.short) or before.pins != now.pins:
        return
    if len(set(before.wires) ^ set(now.wires)) != 1:
        return
    context = now, g.time, g.pointer, g.message
    previous_supply = set(before.short_drivers or ()) == {"+", "-"}
    if now.short:
        if set(now.short_drivers or ()) != {"+", "-"}:
            pair = " and ".join(now.short_drivers).replace("-", "−") if now.short_drivers else ""
            detail = f"{pair} joined" if pair else "Check again"
            return Result(*context, False, "Source conflict", detail, "warning")
        title = "Short remains" if previous_supply else "Short circuit"
        return Result(*context, True, title, "Check again", "warning")

    title = "Short cleared" if previous_supply else "Conflict cleared"
    if now.bare_leds:
        detail, picture = "LED needs a resistor", "resistor"
    elif g.dock and g.dock.needs_first_wire:
        detail, picture = "Start a wire", "aim"
    elif now.error:
        detail, picture = "Check wiring", "tools"
    elif lamps := [m for m in now.parts if m.led]:
        count = sum(g.is_lit(m.pins[0]) for m in lamps)
        detail = f"{count} of {len(lamps)} lamps on"
        if len(lamps) == 1:
            detail = "Lamp on" if count else "Lamp off"
        picture = "lit" if count else "dark"
    else:
        detail = "Wire removed" if len(now.wires) < len(before.wires) else "Wire restored"
        picture = "tools"
    return Result(*context, previous_supply, title, detail, picture)


def link(c, x, y, result, phase):
    """A broken or joined link represents a connection, never current direction."""
    joined = bool(result.circuit.short)
    gap = 0 if joined else 5 + round(9 * phase)
    for direction, fill in ((-1, "#c74242"), (1, "#176db3")):
        pad = x + 34 * direction
        c.box((pad - 13, y - 13, 27, 27), DEEP)
        c.box((pad - 11, y - 11, 23, 23), fill if result.supply else EDGE)
        if result.supply:
            c.box((pad - 8, y - 2, 17, 5), WHITE)
            if direction < 0:
                c.box((pad - 2, y - 8, 5, 17), WHITE)
        else:
            pg.draw.circle(c.screen, WHITE, (pad, y), 5)
        start = x - 21 if direction < 0 else x + gap
        c.box((start, y - 3, 22 - gap, 7), CORAL if joined else FOAM)
    if joined:
        # Bring the student's eye to the unbroken connection without a current arrow.
        for side in (-1, 1):
            d = 6 + round(6 * phase)
            c.box((x - 3, y + side * d - 1, 7, 3), GOLD)
    else:
        # The two end caps travel apart. Leave a visible gap from the first frame.
        for direction in (-1, 1):
            c.box((x + direction * gap - 2, y - 6, 5, 13), MINT)


def outcome(c, name, x, y, phase):
    if name in ("lit", "dark"):
        lit = name == "lit"
        c.box((x - 10, y - 8, 21, 20), DEEP)
        c.box((x - 7, y - 10, 15, 17), MINT if lit else EDGE)
        c.box((x - 3, y - 12, 7, 4), MINT if lit else EDGE)
        c.box((x - 5, y - 7, 4, 6), WHITE)
        c.box((x - 10, y + 5, 21, 4), GOLD if lit else FOAM)
        for dx in (-5, 5):
            c.box((x + dx - 1, y + 9, 3, 6), FOAM)
        if lit:
            for side in (-1, 1):
                d = 10 + round(5 * phase)
                for dy in (-9, 0):
                    c.box((x + side * d - 2, y + dy, 5, 4), GOLD)
    elif name == "resistor":
        c.box((x - 20, y - 2, 41, 5), FOAM)
        c.box((x - 15, y - 9, 31, 19), DEEP)
        c.box((x - 13, y - 7, 27, 15), "#e6ca98")
        for dx in (-9, -2, 5):
            c.box((x + dx, y - 7, 4, 15), "#554331")
    else:
        image = pg.transform.scale_by(icon(name), 1.5)
        c.screen.blit(image, image.get_rect(center=(x, y)))


def draw(g, width):
    result = g.short_result
    if not result or result.circuit is not g.circuit or result.message != g.message or width < 470:
        return False
    age = g.time - result.started
    if not 0 <= age < DURATION:
        return False
    c = g.c
    phase = 1 if c.reduced_motion else 1 - (1 - min(1, age / .4)) ** 3
    divider = 32 + width // 2
    link(c, 80, 695, result, phase)
    ink = CORAL if result.circuit.short else MINT
    board_text.show(c, (139, 678, divider - 149, 34), result.title, ink, 26, centered=True)
    c.box((divider, 681, 3, 29), EDGE)
    outcome(c, result.picture, divider + 34, 695, phase)
    detail = (divider + 62, 678, width - width // 2 - 64, 34)
    board_text.show(c, detail, result.detail, WHITE, 26, centered=True)
    return True
