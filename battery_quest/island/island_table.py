"""Compare the trainer outputs with the goal, one input combination at a time."""

from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, MUTED, RED, TILE, WHITE
from battery_quest.island import hydrophone_station, row_coach
from battery_quest.island.fixtures import capture_frame, voter
from battery_quest.island.gate_display import gate_frame
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, wrap
from battery_quest.island.island_binary import CARGO_COUNT
from battery_quest.island.island_editor import INPUT_KEYS
from battery_quest.island.island_levels import button
from battery_quest.island.island_parts import button_control, draw_live_part, icon, ordered_lamps, pixel_part
from battery_quest.island.island_pulse import LOW_TRACE, clock_wave, paused_wave
from battery_quest.island.island_route import difficulty
from battery_quest.island.island_signals import signal_path
from battery_quest.island.island_trials import input_action, tick_trace_label

LIVE_ROW = "#155756"
TABLE_BUTTON = pg.Rect(956, 587, 290, 34)
TEST_CASE_TIME = 0.36
PRACTICE_ROWS = tuple(pg.Rect(577, 357 + i * 43, 306, 39) for i in range(4))
PRACTICE_KEYS = tuple(pg.Rect(x - 29, 333, 58, 33) for x in (940, 1010))
TABLE_INPUT_X = 479
CASE_PANEL = pg.Rect(1082, 144, 184, 499)
CARGO_CRATE = (66, 15, 30, 27)  # One crate above its pallet in the 3× L0 sprite.
RULE_CASES = {14: "Choose a route", 37: "Crew vote"}


def _columns(x, pins, gap):
    """Space the truth table's pin columns evenly around the given center."""
    return [x + (2 * i - len(pins) + 1) * gap // 2 for i in range(len(pins))]


def state_cell(c, pos, bit, part=None, *, scale=2, powered=True):
    """Pair a known bit with its switch or LED, and mark any unavailable result."""
    x, y = pos
    if bit in ("?", "!"):
        border = RED if bit == "!" else LOW_TRACE
        c.box((x - 11, y - 11, 22, 22), DEEP, border)
        center(c, bit, pos, 17, RED if bit == "!" else MUTED)
        return
    if part and bit in ("0", "1"):
        image = pixel_part(part, (int(bit),), scale, powered=powered)
        crop = (14 * scale, 0, 27 * scale, 18 * scale)
        c.screen.blit(image, (x - 10 - 13 * scale, y - 9 * scale), crop)
        # A fixture can reach the very edge of the 27-pixel crop. Keep
        # even the last gold terminal clear of the number beside it.
        pos = x + (15 * scale if part.led else 10 * scale), y
    center(c, bit, pos, 17, SUN if bit == "1" else MUTED)


def draw_and_practice(g, phase, age=None):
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
        elif rect.collidepoint(c.pointer):
            pg.draw.rect(c.screen, WHITE, rect, 1)
        for x, bit, part in ((635, bits[0], button), (708, bits[1], button), (808, target, led)):
            state_cell(c, (x, rect.centery), bit, part)
        c.targets.append((rect, partial(demo.set_inputs, tuple(map(int, bits)))))
    y = round(c.menu.slide(c, (demo, "and row"), PRACTICE_ROWS[selected].centery))
    for i, h in enumerate((18, 14, 10, 6, 2)):
        c.box((564 + 2 * i, y - h // 2, 2, h), GOLD)

    # Use the same two switches, pin badges and padlock as the actual board.
    c.box((900, 322, 218, 207), SEA, EDGE)
    for i, (pin, value) in enumerate((("A", a), ("B", b))):
        pad = PRACTICE_KEYS[i]
        c.button(pad, f"{pin}   [{i + 1}]", partial(demo.toggle, pin),
                 MINT if value else TILE, INK if value else WHITE)
        signal_path(c, phase, value, 0, .2, pad.midbottom, (pad.centerx, 381))
    signal_path(c, phase, on, .8, 1, (1080, 381), (1080, 357))
    draw_live_part(c, led, (1080, 348), (on, capture_frame(age) if on else 0))
    contacts = [(x, -1) for x in (12, 62, 112, 37, 87)]
    progress = (phase - .2) / .6 if not c.reduced_motion and .2 <= phase <= .8 else None
    chip = gate_frame(gate, pg.Rect(0, 0, 124, 42), contacts, (a, b, on), (True, True), progress, inspect=True)
    c.screen.blit(pg.transform.scale(chip, (174, 59)), (923, 381))
    center(c, "L=1  Open" if on else "L=0  Locked", (1009, 466), 15, SUN if on else WHITE, True)
    if on:
        label = "Both switches are closed."
    elif a or b:
        label = "B needs a 1." if a else "A needs a 1."
    else:
        label = "Both switches are open."
    center(c, label, (1009, 502), 15, FOAM)


def live_switch_rect(x, y, index):
    return pg.Rect(x + index * 76, y, 68, 35)


def live_clock_rect(x, y):
    return pg.Rect(x + 154, y, 77, 35)


def live_switch_ready(g, pin):
    return pin in g.pins and pin not in g.circuit.undriven_buttons and not g.circuit.short


def tap_table_switch(g, pin):
    """Give mouse and number keys the same physical cap press after a real toggle."""
    previous = g.bits[pin]
    g.toggle(pin)
    if g.bits[pin] != previous:
        g.motion.press_input(g, pin, table=True)


def table_switch_age(g, pin):
    if not g.c.reduced_motion:
        return g.motion.input_age(g, pin, table=True)


def pulse_live_bit(c, rect, col, bit, age):
    """Light the bit's own slot, leaving its digit and neighboring readings intact."""
    base = pg.Color(LIVE_ROW)
    signal = pg.Color(MINT if bit == "1" else GOLD)
    edge = signal.lerp(base, age / .21)
    c.box((col - 22, rect.top + 3, 40, rect.h - 6), base.lerp(edge, .28), edge)


def draw_live_inputs(g, x, y, *, table=False):
    """Use the same real switches, clock and trial prompts on the board and in the table."""
    c = g.c
    buttons = [pin for pin in g.bits if not pin.startswith("Q")]
    keys = g.numbered_buttons if g.mode == "play" and c.inline_input_keys else ()
    if table:
        keys = buttons
    targets = {}
    for j, pin in enumerate(buttons):
        rect = g.input_rect(j) if g.mode == "play" else live_switch_rect(x, y, j)
        targets[pin] = rect
        if pin not in g.pins:
            c.box(rect, DEEP, EDGE)
            center(c, f"{pin}   —", rect.center, 15, MUTED)
            continue
        key = keys.index(pin) + 1 if pin in keys else None
        label, bg, ink, lamp = button_control(g.circuit, pin, g.bits[pin], key, g.input_pause)
        if table:
            action, age = partial(tap_table_switch, g, pin), table_switch_age(g, pin)
        else:
            action = partial(g.toggle, pin)
            age = g.motion.input_age(g, pin) if g.mode == "play" else None
        c.button(rect, label, action, bg, ink, picture=lamp, age=age)
    clock = live_clock_rect(x, y)
    if "Q0" in g.bits:
        width = 29 if g.mode == "table" else 44
        wave = (clock.right + 10, clock.y + 10, width, 16)
        if g.editing_clock_board:
            g.edit_clock_target = clock.center
            age = None if c.reduced_motion or g.edit_tick_at is None else g.time - g.edit_tick_at
            c.button(clock, "Paused", g.explain_clock_pause, TILE, GOLD if g.clock_instruction else MUTED)
            paused_wave(c.screen, wave, age)
            return
        g.edit_tick_at = None
        if g.mode == "table" and g.next_memory is None:
            c.box(clock, DEEP, EDGE)
            center(c, "Paused", clock.center, 15, MUTED)
            paused_wave(c.screen, wave)
            return
        if g.next_memory is None:
            g.paused_clock = clock.center
            c.button(clock, "Tick", g.tick, TILE, GOLD)
            age = None if c.reduced_motion or g.blocked_tick_at is None else g.time - g.blocked_tick_at
            paused_wave(c.screen, wave, age)
        else:
            if g.tick_key:
                g.tick_key_target = clock.center
            c.button(clock, "Tick [T]" if table or g.tick_key_target else "Tick", g.tick, GOLD, INK)
            age = None if c.reduced_motion or g.tick_pulse_at is None else g.time - g.tick_pulse_at
            clock_wave(c.screen, wave, age)
    if g.trial and not g.circuit.error and not g.circuit.bare_leds:
        action = input_action(g.bits, g.trial[0])
        if action is None:
            return
        pin, step = action
        target = clock if pin == "Tick" else targets[pin]
        pg.draw.rect(c.screen, MINT, target.inflate(6, 6), 2)
        if g.tick_key_target:
            if pin == "Tick":
                return "Press T to store D in Q"
            if pin in g.numbered_buttons and not c.wire_keys:
                return f"{step}   ·   Press {buttons.index(pin) + 1}"
        return step


def memory_strip(g, top):
    """Preview the row a clock edge actually reaches. A target bit never drives Q."""
    c = g.c
    draw_live_inputs(g, TABLE_INPUT_X, top + 18, table=True)
    leds = ordered_lamps(g.level)
    for j, led in enumerate(leds):
        x = 769 + 54 * j
        center(c, led.pins[0], (x, top + 36), 15, WHITE)
        bit = g.live.actual[g.level.outputs.index(led.pins[0])]
        if bit in "?!":
            state_cell(c, (x + 25, top + 36), bit)
        else:
            sprite = icon(g, led)
            c.screen.blit(sprite, sprite.get_rect(center=(x + 25, top + 36)))
    if g.editing_clock_board:
        return None, f"Choose Back to board first. {g.clock_instruction}"
    pending = g.next_memory
    if pending is None:
        held = f"Q1 Q0 stay at {g.memory_value(g.bits):02b}" if "Q1" in g.bits else f"Q0 stays at {g.bits['Q0']}"
        return None, f"No signal at {g.missing_data}. Tick waits. {held}."
    width = len(pending)
    now, after = g.memory_value(g.bits), g.memory_value(pending)
    current = f"Q1 Q0 = {now:02b}" if width == 2 else f"Q0 = {now}"
    upcoming = f"D1 D0 = {after:02b}" if width == 2 else f"D0 = {after}"
    change = "Tick holds Q." if now == after else "Tick copies D into Q."
    inputs = "".join(str(pending.get(pin, bit)) for pin, bit in g.bits.items())
    note = f"Stored {current}  •  Next {upcoming}  •  {change}"
    if g.circuit.failed_cases and can_locate(g):
        note = f"Q = {now:0{width}b}   •   D = {after:0{width}b}   •   Click a failed row or use Up, Down and Enter."
    return g.circuit.rows[int(inputs, 2)], note


def table_layout(count):
    """Share case positions between keyboard navigation, pointer previews and clicks."""
    pitch = 30 if count > 8 else 43
    height = 224 + pitch * count
    top = (784 - height) // 2
    boxes = [pg.Rect(235, top + 155 + pitch * i, 810, pitch - 2) for i in range(count)]
    return top, height, boxes


def focused_case(g, boxes):
    """Keep the keyboard cursor until the player moves the pointer."""
    if g.test_focus is not None:
        return g.test_focus
    return next((i for i, box in enumerate(boxes) if box.collidepoint(g.pointer)), None)


def can_locate(g):
    """Opening the table during an edit must not discard a loose wire, part or probe."""
    return g.moving is None and not g.start and not g.selected and g.tips is None


def can_trace(g, row):
    """Only trace a known mismatch."""
    return row.inputs in g.circuit.failed_cases and can_locate(g)


def reviewed_row(g):
    """Use the sampled or explicitly selected case even if Tick moved the live row."""
    if "Q0" not in g.bits or not can_locate(g):
        return
    if g.missed_tick:
        return g.missed_tick
    if g.alert and g.indication and g.marked_case:
        return g.circuit.rows[int(g.marked_case.inputs, 2)]


def choose_case(g, row):
    """Try button inputs, or locate a failed memory case without clocking the board."""
    if g.mode != "table" or g.testing:
        return
    if "Q0" not in g.bits:
        g.try_inputs(row.inputs)
    elif can_trace(g, row):
        g.return_to_board()
        g.show_fault(row)


def table_live_key(g, event, top):
    """Use the visible live switch or clock, regardless of the highlighted case."""
    if ("Q0" not in g.bits or getattr(event, "repeat", False)
            or getattr(event, "mod", 0) & pg.KMOD_SHIFT):
        return
    if event.key == pg.K_t:
        if g.editing_clock_board or g.next_memory is None:
            return
        clock = live_clock_rect(TABLE_INPUT_X, top + 18)
        if any(rect == clock and action == g.tick for rect, action in g.c.targets):
            g.c.hit(clock.center)
        return
    index = INPUT_KEYS[event.key]
    pins = tuple(pin for pin in g.bits if not pin.startswith("Q"))
    if index < len(pins) and live_switch_ready(g, pins[index]):
        switch = live_switch_rect(TABLE_INPUT_X, top + 18, index)
        if any(rect == switch for rect, _ in g.c.targets):
            g.c.hit(switch.center)


def table_key(g, event):
    """Browse cases without setting buttons until Enter, or start a read-only sweep."""
    rows = g.circuit.rows
    if (g.drawn_mode != "table" or not rows
            or getattr(event, "mod", 0) & (pg.KMOD_CTRL | pg.KMOD_ALT | pg.KMOD_GUI)):
        return
    if event.key == pg.K_SPACE and not getattr(event, "repeat", False):
        g.run_testbench()
        return
    if g.testing:
        return
    top, _, boxes = table_layout(len(rows))
    if event.key == pg.K_t or event.key in INPUT_KEYS:
        table_live_key(g, event, top)
        return
    index = focused_case(g, boxes)
    if event.key in (pg.K_UP, pg.K_DOWN):
        if index is None:
            index = int(g.live.inputs, 2)
        step = -1 if event.key == pg.K_UP else 1
        g.test_focus = (index + step) % len(rows)
    elif index is not None and event.key in (pg.K_RETURN, pg.K_KP_ENTER) and not getattr(event, "repeat", False):
        choose_case(g, rows[index])


def score_strip(c, rows, top, seen):
    """Summarize the cases checked so far without giving away later results during playback."""
    matches = sum(r.passed for r in rows[:seen])
    ink = MINT if matches == seen else GOLD
    c.text(f"{matches} / {seen} match", 496, top + 29, 16, ink)
    pitch = min(20, 222 // len(rows))
    for i, row in enumerate(rows):
        x, y = 626 + i * pitch, top + 31
        rect = pg.Rect(x, y, pitch - 3, 14)
        c.box(rect, DEEP, EDGE)
        if i >= seen:
            continue
        if row.passed:
            pg.draw.lines(c.screen, MINT, False, ((x+1, y+7), (x+4, y+10), (x+rect.w-2, y+3)), 2)
        else:
            pg.draw.line(c.screen, RED, (x+2, y+3), (x+rect.w-2, y+11), 2)
            pg.draw.line(c.screen, RED, (x+2, y+11), (x+rect.w-2, y+3), 2)


def case_note(g, index, row):
    """Describe the highlighted result, separating hypothetical Q from the live stored bit."""
    label = f"Case {index + 1}   •   "
    if row.passed:
        return label + "This case matches. Check the rows marked Different."
    feedback = g.circuit.failed_cases[row.inputs]
    action = feedback.clue
    if can_trace(g, row):
        if g.circuit.program_fault:
            action = f"On the board, press P to compare {g.program} with the other programs."
        elif "Q0" in g.bits:
            action = f"Click the row or press Enter to find {feedback.pin} on the board. Stored bits stay unchanged."
    return label + feedback.result + " " + action


def case_values(c, y, title, pins, values, *, differs=()):
    """Give each bit its own large digit and the pin name above it."""
    x = CASE_PANEL.centerx
    center(c, title, (x, y), 19, FOAM)
    pitch = min(75, (CASE_PANEL.w - 16) // len(pins))
    for col, pin, bit in zip(_columns(x, pins, pitch), pins, values, strict=True):
        bad = pin in differs
        color = RED if bad else SUN if bit == "1" else WHITE
        box = pg.Rect(col - pitch // 2 + 3, y + 14, pitch - 6, 52)
        c.box(box, "#532a44" if bad else DEEP, RED if bad else EDGE)
        center(c, pin, (col, y + 26), 15, FOAM)
        center(c, bit, (col, y + 49), 25, color, True)


def output_faults(pins, actual):
    """Name this row's unsafe loads and keep unknown lamps separate from unknown data."""
    unsafe, lamps, signals = [], [], []
    for pin, bit in zip(pins, actual, strict=True):
        if bit == "!":
            unsafe.append(pin)
        elif bit == "?":
            (lamps if pin.startswith("L") else signals).append(pin)
    return tuple(f"{', '.join(group)} {word}"
                 for group, word in ((unsafe, "unsafe"), (lamps, "unknown"), (signals, "unknown")) if group)


def case_verdict(c, box, lines, ink, edge=EDGE):
    """Leave room for separate faults without shrinking the pin labels."""
    height = max(box.h, 18 * len(lines) + 3)
    box = pg.Rect(box.x, box.bottom - height, box.w, height)
    c.box(box, SEA, edge)
    y = box.centery - 9 * (len(lines) - 1)
    for i, line in enumerate(lines):
        center(c, line, (box.centerx, y + 18 * i), 18 if len(lines) == 1 else 16, ink)


def case_parts(g, switches, state, actual, goal):
    """Show the physical inputs and lamp artwork for the row being inspected."""
    c = g.c
    lamps = {part.pins[0]: part for part in ordered_lamps(g.level)}
    pins = (*switches, *lamps)
    pitch = min(78, (CASE_PANEL.w - 10) // len(pins))
    for pin, x in zip(pins, _columns(CASE_PANEL.centerx, pins, pitch), strict=True):
        lamp = pin in lamps
        value = actual[pin] if lamp else state[pin]
        powered = pin not in g.circuit.undriven_buttons
        bad = lamp and value != goal[pin]
        box = pg.Rect(0, 0, pitch - 3, 82)
        box.center = x, 252
        c.box(box, "#532a44" if bad else DEEP, RED if bad else EDGE)
        center(c, pin, (x, 222), 16, FOAM)
        if value in "01":
            part = lamps.get(pin, button)
            image = pixel_part(part, (int(value),), 2, powered=powered)
            c.screen.blit(image, (x - 27, 232), (28, 0, 54, 36))
            if powered:
                center(c, "On" if value == "1" else "Off", (x, 280), 18, SUN if value == "1" else WHITE)
            else:
                center(c, "No +", (x, 280), 18, GOLD)
        else:
            state_cell(c, (x, 253), value)


def draw_focused_case(g, row, live, reviewed):
    """Explain one row's clock edge without sampling the trainer or changing its inputs."""
    c = g.c
    state = dict(zip(g.bits, row.inputs, strict=True))
    switches = tuple(pin for pin in state if not pin.startswith("Q"))
    stored = tuple(pin for pin in state if pin.startswith("Q"))
    data = tuple("D" + pin[1:] for pin in stored)
    actual = dict(zip(g.level.outputs, row.actual, strict=True))
    goal = dict(zip(g.level.outputs, row.target, strict=True))
    different = tuple(pin for pin in data if actual[pin] != goal[pin])
    last_tick = row is reviewed and g.missed_tick is not None
    if row is reviewed:
        source = "Last tick" if last_tick else "Picked case"
    elif row is live:
        source = "Set switches" if g.circuit.unpowered_buttons else "Live row"
    else:
        source = "Preview only"
    c.box(CASE_PANEL.move(4, 5), DEEP)
    c.box(CASE_PANEL, "#11354e", EDGE)
    c.box((CASE_PANEL.x, CASE_PANEL.y, CASE_PANEL.w, 4), SUN)
    x = CASE_PANEL.centerx
    center(c, f"Case {int(row.inputs, 2) + 1}", (x, 165), 22, SUN, True)
    center(c, source, (x, 195), 22, MINT if row is live else WHITE)
    if len(g.circuit.rows) < 16:
        case_parts(g, switches, state, actual, goal)
    else:
        case_values(c, 225, "Switches", switches, tuple(state[p] for p in switches))
    case_values(c, 309, "Stored before Tick", stored, tuple(state[p] for p in stored))
    wave = (CASE_PANEL.x + 13, 388, 34, 11)
    editing = row is live and g.editing_clock_board
    if editing or any(actual[p] == "?" for p in data):
        change = "Tick paused" if editing else "Tick waits"
        paused_wave(c.screen, wave)
    else:
        change = "Copied D" if last_tick else None
        pulse = row is live and row is not reviewed and g.tick_pulse_at is not None and not c.reduced_motion
        age = g.time - g.tick_pulse_at if pulse else None
        clock_wave(c.screen, wave, age)
    if change:
        center(c, change, (x + 20, 395), 17, WHITE)
    else:
        center(c, "D", (x - 16, 395), 18, WHITE, True)
        c.box((x + 2, 393, 34, 4), MINT)
        pg.draw.polygon(c.screen, MINT, ((x + 32, 387), (x + 44, 395), (x + 32, 403)))
        center(c, "Q", (x + 62, 395), 18, WHITE, True)
    next_bits = "next bit" if len(data) == 1 else "next bits"
    case_values(c, 421, "D at last tick" if last_tick else f"Your {next_bits}", data,
                tuple(actual[p] for p in data), differs=different)
    case_values(c, 505, "Goal at tick" if last_tick else f"Goal {next_bits}", data, tuple(goal[p] for p in data))
    if different:
        verdict = "Saved bits differ" if last_tick else "Next bits differ"
    else:
        verdict = "Matches goal" if row.passed else "Lamp result differs"
    lines = output_faults(g.level.outputs, row.actual) or (verdict,)
    case_verdict(c, pg.Rect(CASE_PANEL.x + 11, 596, CASE_PANEL.w - 22, 33), lines, MINT if row.passed else GOLD)


def cargo_lamps(c, lamps, places, y, bits, goal, age):
    """Compare the same L1 and L0 positions, with a separate mark for each mismatch."""
    for x, lamp, bit, expected in zip(places, lamps, bits, goal, strict=True):
        known = bit in "01"
        bad = bit != expected
        plate = pg.Rect(x - 41, y, 82, 63)
        c.box(plate, "#532a44" if bad else DEEP, RED if bad else EDGE)
        if known:
            on = bit == "1"
            image = pixel_part(lamp, (on, capture_frame(age) if on else 0), 2)
            c.screen.blit(image, (x - 27, y + 1), (28, 0, 54, 36))
        center(c, bit, (x, y + (47 if known else 31)), 22, RED if bad else SUN if bit == "1" else FOAM, True)
        if bad:
            c.box((plate.x + 6, plate.bottom - 4, plate.w - 12, 3), RED)


def draw_cargo_case(g, row, live, running):
    """Connect the selected switch pair to crates and the real two weighted lamps."""
    c = g.c
    lamps = ordered_lamps(g.level)
    x = CASE_PANEL.centerx
    places = _columns(x, lamps, 86)
    index = int(row.inputs, 2)
    slide = c.menu.motion(c, (g, "cargo crates"), index, .20)
    age = c.animation_time - slide.start if slide.origin != index and not c.reduced_motion else None
    c.box(CASE_PANEL.move(4, 5), DEEP)
    c.box(CASE_PANEL, "#11354e", EDGE)
    c.box((CASE_PANEL.x, CASE_PANEL.y, CASE_PANEL.w, 4), SUN)
    center(c, "Cargo count", (x, 168), 23, SUN)
    if running:
        source = f"Testing {row.inputs}"
    elif row is live:
        source = f"{'Inputs set' if g.circuit.unpowered_buttons else 'Live row'}  {row.inputs}"
    else:
        source = f"Preview row  {row.inputs}"
    center(c, source, (x, 196), 19, MINT if row is live else WHITE)

    crate = pixel_part(lamps[-1], (1,), 3)
    for pin, bit, col in zip(g.bits, row.inputs, places, strict=True):
        c.box((col - 37, 215, 74, 84), SEA, EDGE)
        center(c, f"{pin} = {bit}", (col, 231), 21, WHITE)
        if bit == "1":
            lift = 0 if age is None else round(7 * max(0, 1 - age / .20))
            c.screen.blit(crate, (col - 15, 247 - lift), CARGO_CRATE)
        else:
            c.box((col - 15, 247, 30, 27), DEEP, EDGE)
        label = "1 crate" if bit == "1" else "0 crates"
        center(c, label, (col, 287), 16, FOAM)
    center(c, "+", (x, 263), 20, GOLD, True)
    count = row.inputs.count("1")
    center(c, f"{count} {'crate' if count == 1 else 'crates'} to count", (x, 317), 19, SUN)
    pg.draw.polygon(c.screen, SUN, ((x - 6, 333), (x + 6, 333), (x, 340)))

    center(c, "Goal lamps", (x, 354), 20, FOAM)
    for col, lamp, name in zip(places, lamps, ("Twos", "Ones"), strict=True):
        center(c, f"{lamp.pins[0]} · {name}", (col, 381), 17, WHITE)
    cargo_lamps(c, lamps, places, 397, row.target, row.target, age)
    center(c, "Your board", (x, 480), 21, WHITE)
    cargo_lamps(c, lamps, places, 498, row.actual, row.target, age)

    different = [pin for pin, bit, expected in zip(g.level.outputs, row.actual, row.target, strict=True)
                 if bit != expected]
    if len(different) == 2:
        verdict = "Both places differ"
    elif different:
        verdict = f"{different[0]} differs"
    else:
        verdict = "Both places match"
    lines = output_faults(g.level.outputs, row.actual) or (verdict,)
    color = MINT if row.passed else RED
    case_verdict(c, pg.Rect(CASE_PANEL.x + 9, 584, CASE_PANEL.w - 18, 39), lines, color, color)


def draw_rule_case(g, row, live, running):
    """Illustrate what the selected inputs ask for and what the mounted lamp does."""
    c = g.c
    x = CASE_PANEL.centerx
    index = int(row.inputs, 2)
    slide = c.menu.motion(c, (g, "rule case"), index, .24)
    age = c.animation_time - slide.start if slide.origin != index else None
    bounce = 0 if age is None else round(6 * max(0, 1 - age / .24))
    c.box(CASE_PANEL.move(4, 5), DEEP)
    c.box(CASE_PANEL, "#11354e", EDGE)
    c.box((CASE_PANEL.x, CASE_PANEL.y, CASE_PANEL.w, 4), SUN)
    center(c, RULE_CASES[g.number], (x, 168), 21, SUN)
    state = "Testing" if running else "Preview" if row is not live else (
        "Inputs set" if g.circuit.unpowered_buttons else "Live row")
    center(c, f"{state}  {row.inputs}", (x, 195), 18, MINT if row is live else WHITE)
    center(c, "Goal rule", (x, 226), 17, FOAM)

    if g.number == 37:
        for pin, bit, place in zip("ABC", row.inputs, (x - 55, x, x + 55), strict=True):
            yes = bit == "1"
            ink = SUN if yes else FOAM
            c.box((place - 25, 246, 50, 81), SEA, ink if yes else EDGE)
            center(c, f"{pin} = {bit}", (place, 259), 15, ink)
            bird = pg.transform.scale_by(voter(pin, yes), 2)
            c.screen.blit(bird, bird.get_rect(center=(place, 290 - bounce if yes else 290)))
            center(c, "Yes" if yes else "No", (place, 315), 15, ink)
        count = row.inputs.count("1")
        center(c, f"{count} of 3 yes", (x, 350), 22, SUN)
        center(c, "Two or more light L", (x, 375), 16, FOAM)
    else:
        select = int(row.inputs[2])
        center(c, f"C = {select} picks {'AB'[select]}", (x, 259), 21, SUN)
        for i, (pin, bit) in enumerate(zip("AB", row.inputs[:2], strict=True)):
            y = 300 + i * 46
            active = i == select
            ink = SUN if active else FOAM
            c.box((x - 73, y - 16, 75, 32), SEA, ink if active else EDGE)
            center(c, f"{pin} = {bit}", (x - 36, y), 18, ink)
            c.box((x + 3, y - 2, 47, 4), ink if active else EDGE)
            if active:
                pg.draw.polygon(c.screen, ink, ((x + 49, y - 7), (x + 62, y), (x + 49, y + 7)))
                if bounce:
                    c.box((x + 37 - bounce * 5, y - 4, 7, 8), WHITE)
            else:
                c.box((x + 48, y - 4, 8, 8), EDGE)
        center(c, "L follows that input", (x, 375), 16, FOAM)

    undriven = " ".join(pin for pin in "ABC" if pin in g.circuit.undriven_buttons)
    if undriven:
        center(c, f"No power at {undriven}", (x, 404), 16, GOLD)
    lamp, = ordered_lamps(g.level)
    for place, label, bit, direction in (
        (x - 42, "Goal L", row.target, int(row.inputs[2])),
        (x + 42, "Your L", row.actual, row.levels.get("C")),
    ):
        known = bit in "01"
        wrong = bit != row.target
        ink = RED if wrong else SUN if bit == "1" else FOAM
        center(c, label, (place, 437), 18, WHITE)
        c.box((place - 38, 454, 76, 99), DEEP, RED if wrong else EDGE)
        if known:
            on = bit == "1"
            image = pixel_part(lamp, (on, capture_frame(age) if on else 0, direction), 2)
            c.screen.blit(image, (place - 33, 465), (21, 0, 66, 36))
        center(c, bit, (place, 523 if known else 501), 27, ink, True)
    verdict = "Matches goal" if row.passed else "Lamp differs"
    lines = output_faults(g.level.outputs, row.actual) or (verdict,)
    color = MINT if row.passed else RED
    case_verdict(c, pg.Rect(CASE_PANEL.x + 9, 584, CASE_PANEL.w - 18, 39), lines, color, color)


def draw_table(g):
    """Show expected and simulated outputs with feedback for the current wiring."""
    c = g.c
    rows = g.circuit.rows
    memory = "Q0" in g.bits
    recorder = g.number == 30
    status_x = 1004 if recorder else 979
    inputs_placed = g.inputs_placed
    gap, scale = (44, 1) if memory or len(rows) > 8 else (60, 2)
    output_gap = 48 if scale == 1 else 76
    top, height, boxes = table_layout(len(rows))
    c.menu.panel(c, "table", pg.Rect(209, top, 862, height), MINT, (3, 13, 28, 193))
    c.box((209, top + 6, 862, height), DEEP)
    c.box((209, top, 862, height), SEA, EDGE)
    c.box((209, top, 862, 5), MINT)
    c.text("TESTBENCH" if difficulty(g.number) else "TRUTH TABLE", 235, top + 26, 21, SUN, True)
    issue = (g.circuit.error or g.circuit.bare_leds) and can_locate(g)
    reviewed = reviewed_row(g)
    action = "Show issue on board" if issue else "Back to board"
    if reviewed:
        if g.circuit.unused_output or g.missed_tick:
            action = tick_trace_label(g.circuit)
        else:
            action = f"Find {g.marked_case.pin} on board"
    c.button((872, top + 18, 173, 38), action, g.back)
    if not rows:
        wrap(c, g.circuit.error, (237, top + 89, 805, 68), 18, RED)
        c.text("After the repair, reopen the truth table to test the inputs.", 237, top + 168, 16, FOAM)
        return

    upcoming = None
    tested = g.tested_cases
    running = g.testing
    focus = None if running else focused_case(g, boxes)
    if not memory or running:
        score_strip(c, rows, top, tested + 1 if running else len(rows))
    if running:
        note = "Testing every row. Your live inputs and stored bits stay in place."
    elif g.number == CARGO_COUNT or g.number in RULE_CASES:
        note = "Hover or use Up and Down to compare. Click or Enter sets board inputs."
    elif memory:
        upcoming, note = memory_strip(g, top)
    else:
        note = "Click or Enter sets board inputs. Arrows browse. Space tests all."
    if not memory and not running and not inputs_placed:
        note = "Place the input buttons to try the rows on your board."
    c.text(note, 236, top + 66, 17, width=633)
    caption = "Stop tests" if running else "Run again" if tested is not None else "Run all cases"
    c.button((897, top + 60, 148, 32), caption, g.run_testbench, GOLD if running else TILE, INK if running else WHITE)
    c.box((235, top + 101, 810, 52), DEEP)
    groups = (
        (394, "INPUTS" if not memory else "INPUTS + STATE", tuple(g.bits), gap),
        (615, "TARGET", g.level.outputs, output_gap),
        (820, "YOUR BOARD", g.level.outputs, output_gap),
    )
    for x, title, pins, spacing in groups:
        center(c, title, (x, top + 115), 14, FOAM)
        for col, pin in zip(_columns(x, pins, spacing), pins):
            center(c, pin, (col, top + 138), 15, WHITE, True)

    live = g.live if inputs_placed else None
    input_pulses = {}
    if live is not None and not running:
        input_pulses = {pin: table_switch_age(g, pin) for pin in g.bits
                        if not pin.startswith("Q") and live_switch_ready(g, pin)}
    lamps = {m.pins[0]: m for m in g.level.modules if m.led}
    for i, (row, rect) in enumerate(zip(rows, boxes, strict=True)):
        y = rect.centery
        c.box(rect, LIVE_ROW if row is live else TILE if i % 2 else "#163c54")
        marked = row is reviewed and not running
        if marked:
            # Leave the Live and Next labels in place when the clock holds or cycles back.
            pg.draw.polygon(c.screen, SUN, ((216, y-8), (232, y), (216, y+8)))
            label = "Last" if g.missed_tick else "Picked"
            if row is live or row is upcoming:
                center(c, label, (266, y-7), 13, SUN)
            else:
                center(c, label, (266, y), 15, SUN)
        if running and i == tested:
            pg.draw.rect(c.screen, GOLD, rect, 2)
            center(c, "Testing", (266, y), 14, GOLD)
        elif row is live:
            c.box((rect.left, rect.top, 4, rect.height), MINT)
            center(c, "Set" if g.circuit.unpowered_buttons else "Live", (266, y+7 if marked else y),
                   13 if marked else 15, MINT)
        elif row is upcoming:
            pg.draw.rect(c.screen, GOLD, rect, 1)
            center(c, "Next", (266, y+7 if marked else y), 13 if marked else 15, GOLD)
        if not running and ((not memory and inputs_placed) or can_trace(g, row)):
            c.targets.append((rect, partial(choose_case, g, row)))
        if focus == i and (inputs_placed or g.circuit.failed_cases):
            pg.draw.rect(c.screen, WHITE, rect, 1)
        for col, pin, bit in zip(_columns(394, row.inputs, gap), g.bits, row.inputs, strict=True):
            part = None if pin.startswith("Q") else button
            if row is live and (age := input_pulses.get(pin)) is not None:
                pulse_live_bit(c, rect, col, bit, age)
            state_cell(c, (col, y), bit, part, scale=scale, powered=pin not in g.circuit.undriven_buttons)
        shown = row.actual if not running or i <= tested else "—" * len(row.target)
        switches = dict(zip("ABC", map(int, row.inputs), strict=True)) if recorder else None
        for x, bits in ((615, row.target), (820, shown)):
            for col, pin, bit, goal in zip(_columns(x, bits, output_gap), g.level.outputs, bits, row.target, strict=True):
                if x == 820 and bit in "01" and bit != goal:
                    # Mark the exact incorrect bit even in a four-output row.
                    left, width = (col - 66, 188) if recorder else (col - output_gap // 2 + 1, output_gap - 2)
                    cell = pg.Rect(left, rect.top + 1, width, rect.height - 2)
                    c.box(cell, "#532a44")
                    c.screen.fill(RED, (cell.x + 3, cell.bottom - 2, cell.w - 6, 2))
                state_cell(c, (col - 29 if recorder else col, y), bit, lamps.get(pin), scale=scale)
                if recorder and bit != "—":
                    # Interpret the shown row. Its motors can differ from the live board.
                    outcome = hydrophone_station.state(switches, bit)
                    c.text(hydrophone_station.LABELS[outcome], col + 16, y - 10, 17,
                           hydrophone_station.COLORS[outcome], width=108)
        status = "Match" if row.passed else "Different"
        if "!" in row.actual:
            status = "Unsafe"
        elif "?" in row.actual:
            status = "Unknown"
        if running and i > tested:
            center(c, "Waiting", (status_x, y), 15, MUTED)
        elif not memory and (lines := output_faults(g.level.outputs, row.actual)):
            for j, line in enumerate(lines):
                center(c, line, (status_x, y - 8 * (len(lines) - 1) + 16 * j), 14, RED)
        else:
            center(c, status, (status_x, y), 15, MINT if row.passed else RED)

    cargo = g.number == CARGO_COUNT
    rule = g.number in RULE_CASES
    if cargo or rule or (memory and live is not None and not running):
        chosen = (rows[tested] if running else rows[focus] if focus is not None
                  else reviewed or live or g.live)
        chosen_box = boxes[int(chosen.inputs, 2)]
        x, y = chosen_box.right + 4, chosen_box.centery
        pg.draw.polygon(c.screen, SUN, ((x, y - 8), (x + 13, y), (x, y + 8)))
        if cargo:
            draw_cargo_case(g, chosen, live, running)
        elif rule:
            draw_rule_case(g, chosen, live, running)
        else:
            draw_focused_case(g, chosen, live, reviewed)

    note = g.power_clue.question if g.power_clue else g.circuit.error
    if clue := g.enable_clue:
        action = clue.advice if clue.tied_high else "Use Check circuit to mark the connection."
        note = f"{clue.summary} {action}"
    if g.circuit.failed_cases:
        if focus is not None:
            note = case_note(g, focus, rows[focus])
        elif reviewed:
            failure = g.circuit.failed_cases[reviewed.inputs]
            label = "Last tick" if g.missed_tick else "Picked row"
            note = f"{label}   •   {failure.result} {failure.clue}"
        else:
            failure = g.circuit.failed_cases.get(g.live.inputs, g.circuit.logic_feedback)
            note = failure.observation
    elif g.circuit.bare_leds:
        pins = sorted(g.circuit.bare_leds)
        if len(pins) == 1:
            note = f"! {pins[0]} needs a series resistor. Add one on either side of that lamp."
        else:
            note = f"! {', '.join(pins)} need protection. Add one series resistor per lamp."
    elif any("?" in row.actual for row in rows):
        pin = g.circuit.floating_input
        if memory and pin and pin.startswith("D"):
            note = f"? means unknown. {pin} is the next input. How does this pin get its signal?"
        else:
            note = "? means an unknown signal. " + note
    elif note and all(row.passed for row in rows):
        note = "Outputs match. " + note
    elif not note:
        if memory and g.editing_clock_board:
            note = "Run all cases checks the wiring without ticking."
        elif g.can_record or g.ready:
            note = f"Return to the board and choose {g.check_caption}."
        elif g.trial:
            note = g.trial[1]
    if rule and not running and (g.circuit.failed_cases or g.circuit.unused_output):
        clue = row_coach.guide(c, g.number, rows, boxes, int(g.live.inputs, 2), focus)
        if clue:
            note = clue
    if running:
        case = rows[tested]
        verdict = "Match" if case.passed else "Different"
        result = " · ".join(output_faults(g.level.outputs, case.actual) or (verdict,))
        note = f"Testing case {tested + 1} of {len(rows)}   •   {result}"
    elif tested is not None:
        passed = sum(row.passed for row in rows)
        if memory:
            note = f"{passed} of {len(rows)} cases match. " + note
    wrap(c, note, (236, top + height - 53, 807, 48), 16, GOLD if g.circuit.error else FOAM, 3)
