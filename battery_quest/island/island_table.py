"""Compare the trainer outputs with the goal, one input combination at a time."""

from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, MUTED, RED, TILE, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, wrap
from battery_quest.island.island_parts import icon
from battery_quest.island.island_pulse import clock_wave
from battery_quest.island.island_trials import TRIALS, input_action


def _columns(x, pins):
    """Space the truth table's pin columns evenly around the given center."""
    return [x + (2 * i - len(pins) + 1) * 22 for i in range(len(pins))]


def draw_live_inputs(g, x, y):
    """Use the same real switches, clock and trial prompts on the board and in the table."""
    c = g.c
    buttons = [pin for pin in g.bits if not pin.startswith("Q")]
    for j, pin in enumerate(buttons):
        rect = pg.Rect(x + j * 76, y, 68, 35)
        if pin not in g.pins:
            c.box(rect, DEEP, EDGE)
            center(c, f"{pin}   —", rect.center, 15, MUTED)
            continue
        value = g.bits[pin]
        c.button(
            rect,
            f"{pin}   {value}",
            partial(g.toggle, pin),
            MINT if value else TILE,
            INK if value else WHITE,
        )
    clock = pg.Rect(x + 154, y, 77, 35)
    if "Q0" in g.bits:
        if g.mode == "table" and g.next_memory is None:
            c.box(clock, DEEP, EDGE)
            center(c, "Tick", clock.center, 15, MUTED)
            return
        c.button(clock, "Tick", g.tick, GOLD, INK)
        age = None if c.reduced_motion or g.tick_at is None else g.time - g.tick_at
        width = 29 if g.mode == "table" else 44
        clock_wave(c.screen, (clock.right + 10, clock.y + 10, width, 16), age)
    if g.trial and not g.circuit.error and not g.circuit.bare_leds:
        action = input_action(g.bits, g.trial[0])
        if action is None:
            return
        pin, step = action
        target = clock if pin == "Tick" else pg.Rect(x + buttons.index(pin) * 76, y, 68, 35)
        pg.draw.rect(c.screen, MINT, target.inflate(6, 6), 2)
        return step


def memory_strip(g, top):
    """Preview the row a clock edge actually reaches. A target bit never drives Q."""
    c = g.c
    draw_live_inputs(g, 491, top + 18)
    leds = sorted((m for m in g.level.modules if m.led), key=lambda m: m.pins[0], reverse=True)
    for j, led in enumerate(leds):
        x = 779 + 50 * j
        center(c, led.pins[0], (x, top + 36), 15, WHITE)
        sprite = icon(g, led)
        c.screen.blit(sprite, sprite.get_rect(center=(x + 23, top + 36)))
    pending = g.next_memory
    if pending is None:
        return None, "Q holds the stored value. Connect each D input to enable Tick."
    width = len(pending)
    now, after = g.memory_value(g.bits), g.memory_value(pending)
    current = f"Q1 Q0 = {now:02b} ({now})" if width == 2 else f"Q0 = {now}"
    upcoming = f"D1 D0 = {after:02b} ({after})" if width == 2 else f"D0 = {after}"
    change = "Tick holds Q." if now == after else "Tick copies D into Q."
    inputs = "".join(str(pending.get(pin, bit)) for pin, bit in g.bits.items())
    return g.circuit.rows[int(inputs, 2)], f"Stored  {current}   •   Next  {upcoming}   •   {change}"


def draw_table(g):
    """Show expected and simulated outputs with feedback for the current wiring."""
    c = g.c
    rows = g.circuit.rows
    memory = "Q0" in g.bits
    inputs_placed = g.inputs_placed
    pitch = 30 if len(rows) > 8 else 43
    height = 224 + pitch * len(rows)
    top = (784 - height) // 2
    c.box((209, top + 6, 862, height), DEEP)
    c.box((209, top, 862, height), SEA, EDGE)
    c.box((209, top, 862, 5), MINT)
    c.text("TRUTH TABLE", 235, top + 26, 21, SUN, True)
    issue = g.circuit.error or g.circuit.bare_leds
    c.button((872, top + 18, 173, 38), "Show issue on board" if issue else "Back to board", g.back)
    if not rows:
        wrap(c, g.circuit.error, (237, top + 89, 805, 68), 18, RED)
        c.text("After the repair, reopen the truth table to test the inputs.", 237, top + 168, 16, FOAM)
        return

    upcoming = None
    if g.number == 13:
        note = "Pick a row. Read L1 then L0. Binary 01 is one crate and 10 is two."
    elif memory:
        upcoming, note = memory_strip(g, top)
    else:
        note = "Pick a row to try its inputs. 0 means off and 1 means on."
    if not memory and not inputs_placed:
        note = "Place the input buttons to try the rows on your board."
    c.text(note, 236, top + 66, 17)
    c.box((235, top + 101, 810, 52), DEEP)
    groups = (
        (394, "INPUTS" if not memory else "INPUTS + STATE", tuple(g.bits)),
        (615, "TARGET", g.level.outputs),
        (820, "YOUR BOARD", g.level.outputs),
    )
    for x, title, pins in groups:
        center(c, title, (x, top + 115), 14, FOAM)
        for col, pin in zip(_columns(x, pins), pins):
            center(c, pin, (col, top + 138), 15, WHITE, True)

    live = g.live if inputs_placed else None
    for i, row in enumerate(rows):
        rect = pg.Rect(235, top + 155 + pitch * i, 810, pitch - 2)
        y = rect.centery
        c.box(rect, "#155756" if row is live else TILE if i % 2 else "#163c54")
        if row is live:
            center(c, "Live", (266, y), 15, MINT)
        elif row is upcoming:
            pg.draw.rect(c.screen, GOLD, rect, 1)
            center(c, "Next", (266, y), 15, GOLD)
        if not memory and inputs_placed:
            if rect.collidepoint(g.pointer):
                pg.draw.rect(c.screen, WHITE, rect, 1)
            c.targets.append((rect, partial(g.try_inputs, row.inputs)))
        for col, bit in zip(_columns(394, row.inputs), row.inputs):
            center(c, bit, (col, y), 17, SUN if bit == "1" else MUTED)
        for col, bit in zip(_columns(615, row.target), row.target):
            center(c, bit, (col, y), 17, WHITE)
        for col, actual, target in zip(_columns(820, row.actual), row.actual, row.target):
            center(c, actual, (col, y), 17, MINT if actual == target else RED)
        status = "Match" if row.passed else "Different"
        if "!" in row.actual:
            status = "Unsafe"
        elif "?" in row.actual:
            status = "Unknown"
        center(c, status, (979, y), 15, MINT if row.passed else RED)

    note = g.circuit.error
    if g.circuit.bare_leds:
        note = "! means the LED has no series resistor. Add one on either side of the LED."
    elif any("?" in row.actual for row in rows):
        note = "? means no signal. " + note
    elif note and all(row.passed for row in rows):
        note = "Outputs match. " + note
    elif not note:
        if g.can_record or g.ready:
            note = f"Return to the board and choose {g.check_caption}."
        elif g.trial:
            note = f"Try it   {g.stage + 1}/{len(TRIALS[g.number])}    {g.trial[1]}"
    wrap(c, note, (236, top + height - 53, 807, 48), 16, GOLD if g.circuit.error else FOAM, 3)
