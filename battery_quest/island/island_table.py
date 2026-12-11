"""Compare the trainer outputs with the goal, one input combination at a time."""

from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, MUTED, RED, TILE, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, wrap
from battery_quest.island.island_levels import button
from battery_quest.island.island_parts import draw_live_part, icon, pixel_part
from battery_quest.island.island_pulse import LOW_TRACE, clock_wave
from battery_quest.island.island_signals import signal_path
from battery_quest.island.island_trials import input_action

LIVE_ROW = "#155756"
TEST_CASE_TIME = 0.36
PRACTICE_ROWS = tuple(pg.Rect(577, 357 + i * 43, 306, 39) for i in range(4))


def _columns(x, pins, gap):
    """Space the truth table's pin columns evenly around the given center."""
    return [x + (2 * i - len(pins) + 1) * gap // 2 for i in range(len(pins))]


def state_cell(c, pos, bit, part=None, *, scale=2):
    """Pair a known bit with its switch or LED, and mark any unavailable result."""
    x, y = pos
    if bit in ("?", "!"):
        border = RED if bit == "!" else LOW_TRACE
        c.box((x - 11, y - 11, 22, 22), DEEP, border)
        center(c, bit, pos, 17, RED if bit == "!" else MUTED)
        return
    if part and bit in ("0", "1"):
        image = pixel_part(part, (int(bit),), scale)
        crop = (17 * scale, 0, 21 * scale, 18 * scale)
        c.screen.blit(image, (x - 10 - 10 * scale, y - 9 * scale), crop)
        pos = x + 10 * scale, y
    center(c, bit, pos, 17, SUN if bit == "1" else MUTED)


def draw_and_practice(g, phase):
    """Let the player try each input pair on the guide's working AND gate."""
    c, demo = g.c, g.example
    led = next(m for m in demo.level.modules if m.led)
    gate = next(m for m in demo.level.modules if m.op == "AND")
    a, b = demo.bits["A"], demo.bits["B"]
    on = demo.result["L"]
    selected = 2 * a + b

    c.box((577, 322, 306, 31), SEA)
    for x, label in ((635, "A"), (708, "B"), (808, "Target L")):
        center(c, label, (x, 338), 15, WHITE)
    for i, (rect, target) in enumerate(zip(PRACTICE_ROWS, demo.level.table, strict=True)):
        bits = format(i, "02b")
        c.box(rect, LIVE_ROW if i == selected else TILE if i % 2 else "#163c54")
        if i == selected:
            pg.draw.rect(c.screen, MINT, rect, 2)
        elif rect.collidepoint(g.pointer):
            pg.draw.rect(c.screen, WHITE, rect, 1)
        for x, bit, part in ((635, bits[0], button), (708, bits[1], button), (808, target, led)):
            state_cell(c, (x, rect.centery), bit, part)
        c.targets.append((rect, partial(demo.set_inputs, tuple(map(int, bits)))))

    c.box((900, 322, 218, 207), SEA, EDGE)
    center(c, "Practice gate", (1009, 345), 16, FOAM)
    c.text(f"A  {a}", 910, 385, 15)
    c.text(f"B  {b}", 910, 435, 15)
    signal_path(c, phase, a, 0, 0.4, (943, 394), (951, 394), (951, 410), (966, 410))
    signal_path(c, phase, b, 0, 0.4, (943, 444), (951, 444), (951, 430), (966, 430))
    c.box((966, 396, 62, 48), DEEP, EDGE)
    gate_sprite = pixel_part(gate, (on,))
    c.screen.blit(gate_sprite, gate_sprite.get_rect(center=(997, 420)))
    signal_path(c, phase, on, 0.48, 0.92, (1028, 420), (1068, 420))
    draw_live_part(c, led, (1081, 420), (on,))
    center(c, "L on · 1" if on else "L off · 0", (1073, 464), 16, SUN if on else MUTED)
    center(c, "Both buttons are on." if on else "It takes both buttons.", (1009, 504), 15, FOAM)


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
    gap, scale = (44, 1) if memory or len(rows) > 8 else (60, 2)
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
    tested = g.tested_cases
    running = tested is not None and tested < len(rows)
    if running:
        note = "Watch the lamp and signal values for each test case."
    elif g.number == 13:
        note = "Pick a row. Read L1 then L0. Binary 01 is one crate and 10 is two."
    elif memory:
        upcoming, note = memory_strip(g, top)
    else:
        note = "Pick a row to try its inputs. Compare Target with Your board."
    if not memory and not running and not inputs_placed:
        note = "Place the input buttons to try the rows on your board."
    c.text(note, 236, top + 66, 17, width=633)
    caption = "Stop tests" if running else "Run again" if tested is not None else "Run all cases"
    c.button((897, top + 60, 148, 32), caption, g.run_testbench, GOLD if running else TILE, INK if running else WHITE)
    c.box((235, top + 101, 810, 52), DEEP)
    groups = (
        (394, "INPUTS" if not memory else "INPUTS + STATE", tuple(g.bits)),
        (615, "TARGET", g.level.outputs),
        (820, "YOUR BOARD", g.level.outputs),
    )
    for x, title, pins in groups:
        center(c, title, (x, top + 115), 14, FOAM)
        for col, pin in zip(_columns(x, pins, gap), pins):
            center(c, pin, (col, top + 138), 15, WHITE, True)

    live = g.live if inputs_placed else None
    lamps = {m.pins[0]: m for m in g.level.modules if m.led}
    for i, row in enumerate(rows):
        rect = pg.Rect(235, top + 155 + pitch * i, 810, pitch - 2)
        y = rect.centery
        c.box(rect, LIVE_ROW if row is live else TILE if i % 2 else "#163c54")
        if running and i == tested:
            pg.draw.rect(c.screen, GOLD, rect, 2)
            center(c, "Testing", (266, y), 14, GOLD)
        elif row is live:
            c.box((rect.left, rect.top, 4, rect.height), MINT)
            center(c, "Live", (266, y), 15, MINT)
        elif row is upcoming:
            pg.draw.rect(c.screen, GOLD, rect, 1)
            center(c, "Next", (266, y), 15, GOLD)
        if not (memory or running) and inputs_placed:
            if rect.collidepoint(g.pointer):
                pg.draw.rect(c.screen, WHITE, rect, 1)
            c.targets.append((rect, partial(g.try_inputs, row.inputs)))
        for col, pin, bit in zip(_columns(394, row.inputs, gap), g.bits, row.inputs, strict=True):
            state_cell(c, (col, y), bit, None if pin.startswith("Q") else button, scale=scale)
        shown = row.actual if not running or i <= tested else "—" * len(row.target)
        for x, bits in ((615, row.target), (820, shown)):
            for col, pin, bit in zip(_columns(x, bits, gap), g.level.outputs, bits, strict=True):
                state_cell(c, (col, y), bit, lamps.get(pin), scale=scale)
        status = "Match" if row.passed else "Different"
        if "!" in row.actual:
            status = "Unsafe"
        elif "?" in row.actual:
            status = "Unknown"
        if running and i > tested:
            center(c, "Waiting", (979, y), 15, MUTED)
        else:
            center(c, status, (979, y), 15, MINT if row.passed else RED)

    note = g.circuit.error
    if g.circuit.bare_leds:
        note = "! means the LED has no series resistor. Add one on either side of the LED."
    elif any("?" in row.actual for row in rows):
        note = "? means the output has no known value. " + note
    elif note and all(row.passed for row in rows):
        note = "Outputs match. " + note
    elif not note:
        if g.can_record or g.ready:
            note = f"Return to the board and choose {g.check_caption}."
        elif g.trial:
            note = g.trial[1]
    if running:
        note = f"Testing case {tested + 1} of {len(rows)}"
    elif tested is not None:
        passed = sum(row.passed for row in rows)
        note = f"{passed} of {len(rows)} cases match. " + note
    wrap(c, note, (236, top + height - 53, 807, 48), 16, GOLD if g.circuit.error else FOAM, 3)
