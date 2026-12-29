"""Task progress, playback and finish choices for Signal Island circuit checks."""

from functools import partial

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import INK, MINT, MUTED, RED, TILE, WHITE
from battery_quest.island import feeder_station, hydrophone_station, message_receiver
from battery_quest.island import packing_counter, replay_controls, replay_gates, replay_guide, task_button, trace_key
from battery_quest.island.aurora_levels import PAIR_GOALS, SINGLE_LABELS, starting_bit
from battery_quest.island.fixture_names import fixture_name
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, stars, wrap
from battery_quest.island.island_board import draw_board, point
from battery_quest.island.island_gauges import instrument, measurement
from battery_quest.island.island_parts import draw_live_part, icon_state, mounted_fixture, ordered_lamps
from battery_quest.island.island_pulse import CYAN, YELLOW
from battery_quest.island.island_trim import PREVIEW
from battery_quest.island.island_trials import input_action

CHECKLIST = pg.Rect(18, 75, 905, 73)


def lit_lamp_summary(level, lit_pages):
    """Keep a split result legible, including densely populated Sandbox boards."""
    lamps = [(m, m.pins[0], lit_pages[m.pins[0]] + 1) for m in ordered_lamps(level) if m.pins[0] in lit_pages]
    if len(lamps) == 1 and lamps[0][0].fixture in ("hydrophone", "feeder_driver"):
        lamp, pin, page = lamps[0]
        name = "Recorder" if lamp.fixture == "hydrophone" else "Feeder"
        return f"{name} drive {pin} on (Board {page})"
    status = "Lit · " + " · ".join(f"{m.label} {pin} (Board {page})" for m, pin, page in lamps)
    size, lines, _, _ = board_text.layout(status, 861, 38, 24, 2)
    if size >= 18 and all(line.endswith(")") for line in lines):
        return status
    compact = [f"{pin}/B{page}" for _, pin, page in lamps]
    for count in range(len(compact), 0, -1):
        more = len(compact) - count
        status = "Lit · " + " · ".join(compact[:count])
        if more:
            status += f" · +{more} more"
        if board_text.layout(status, 861, 38, 24, 2)[0] >= 18:
            return status
    return f"Lit · {len(lamps)} lamps on {len(set(lit_pages.values()))} boards"


def trial_label(g, pattern):
    """Name a task by the switch or button settings the player controls."""
    if g.number == 3:
        return "Open switch" if pattern == "1" else "Close switch"
    if g.number == 8 and pattern == "10":
        return "One key · Lock closed"
    if g.number == 31:
        return "A on · Dock lit" if pattern == "1" else "A off · Boat lit"
    if g.number == 11:
        return "Both on · Clear" if pattern == "11" else "B only · Fog"
    if g.number == 32:
        return "B only · Busy" if pattern == "01" else "Both off · Free"
    if g.number == 33:
        return "A only · Open" if pattern == "10" else "Both on · Shut"
    if g.number == 12:
        return "A only · Feed" if pattern == "100" else "A + C · Full tray"
    if g.number == 35:
        return "A on · Green L1" if pattern == "1" else "A off · Red L0"
    if g.number == 13:
        return "A or B · 1 crate" if pattern == "10" else "Both · 2 crates"
    if g.number == 36:
        return {"10": "A only · L0", "11": "Both · L1", "01": "B only · Dark"}[pattern]
    if g.number == 37:
        return {"001": "Any 1 · Dark", "101": "C + (A or B)", "110": "A + B · C off"}[pattern]
    if g.number == 14:
        return "A only · Pick A" if pattern == "100" else "A + C · Pick B"
    if g.number == 15:
        return "A on · Copy 1" if pattern == "1" else "A off · Copy 0"
    if g.number == 38:
        return "A on · Dark" if pattern == "1" else "A off · Lit"
    if g.number == 16:
        return "Water the plants" if pattern == "10" else "Dry tank · Stop"
    if g.number == 17:
        return "A + B · Muted" if pattern == "110" else "All on · Rescue"
    if g.number == 44:
        return {"10": "A only · Queue mark", "11": "Both on · Send mark", "00": "Both off · Pass"}[pattern[:2]]
    if g.number == 49:
        return f"Target pair {pattern[-2:]}"
    parts = [
        f"{pin} {'on' if bit == '1' else 'off'}"
        for pin, bit in zip(g.bits, pattern, strict=True)
        if not pin.startswith("Q") and bit != "-"
    ]
    if "Q0" in g.bits:
        if list(g.bits)[:2] == ["A", "B"] and len(parts) == 2:
            settings = {"00": "Both off", "01": "B only", "10": "A only", "11": "Both on"}
            parts = [settings[pattern[:2]]]
        parts.append("Tick")
        if g.number == 43 or g.number in PAIR_GOALS:
            action = " · ".join(parts) if len(parts) > 1 else "Tick to"
            return f"{action} {pattern[-2:]}"
    return "  ·  ".join(parts)


def task_list(g):
    """Use the same ordered observations and readings as the completion check."""
    trials = g.trials
    checks = tuple(trial_label(g, bits) for bits, _ in trials)
    if g.number in SINGLE_LABELS:
        checks = SINGLE_LABELS[g.number]
        if g.has_task_help and g.stage < len(checks) and g.bits["Q0"] != (needed := starting_bit(g.number, g.stage)):
            checks = (*checks[:g.stage], f"Restore Q0 to {needed}", *checks[g.stage + 1:])
    if g.number == 44 and g.stage == 1 and g.trial[0] != trials[1][0]:
        checks = (checks[0], "Restore L0", checks[2])
    if g.number == 44 and g.stage == 2 and g.bits["Q0"]:
        checks = (*checks[:2], "Both off · Tick twice")
    if g.number == 42:
        checks = ("Scan · First change", "Listen · Hold", "Scan · Resume")
    if g.number == 45:
        checks = ("A on · Count", "A on · Count again", "A off · Hold", "A on · Resume")
    if "Q0" in g.bits and len(set(checks)) < len(checks):
        checks = tuple(f"{label} {index}" for index, label in enumerate(checks, 1))
    readings = tuple(probe.label for probe in g.probes[1:])
    safe = not g.circuit.error and not g.circuit.bare_leds
    done = 1 + min(g.stage, len(trials)) + g.measured if safe else 0
    return (g.level.goal, *checks, *readings), done


def check_item(g, index):
    """Run the current task's usual check, or show what still needs setting up."""
    _, done = task_list(g)
    if g.mode != "play" or index != done:
        return  # Ignore a second click on a checkbox that was just completed.
    if index and g.number == 3 and (not g.can_record or g.switch_pause):
        return  # A queued toggle retired this Check. Wait for the new switch action.
    if not index or g.can_record or g.can_log_reading:
        g.check()
    elif g.trial:
        if "Q0" in g.bits and input_action(g.bits, g.trial[0])[0] == "Tick":
            g.tick()
        else:
            g.task_help()
    elif g.tips is None:
        if g.probes[index].phase is not None:
            g.scope_sample(index)
        else:
            g.move_probes()
    else:
        g.task_help()


def task_rect(index, count):
    """The editor owns one click target even when the drawer shows a larger face."""
    if not index:
        return pg.Rect(29, 100, 491 if count > 1 else 884, 44)
    row, column = divmod(index - 1, 2)
    return pg.Rect(525 + 193 * column, 100 + 22 * row, 190, 21)


def draw_checklist(g, *, status=None):
    """Show the goal as the first task and let players run the highlighted check."""
    c, box = g.c, CHECKLIST
    labels, done = task_list(g)
    goal_control = g.task_goal_control
    interactive = g.mode == "play"
    switch_pause = g.switch_pause if g.number == 3 and 0 < done < len(labels) else ""
    paused = bool(switch_pause) or (0 < done < len(g.probes) and g.tips is None and not g.meter_keys_available)
    c.box(box, SEA, EDGE)
    if c.small_window:
        c.text("TASKS", 31, 80, 16, MINT, True)
        board_text.show(c, (126, 77, 148, 21), f"{done} / {len(labels)} done", FOAM, 20)
    else:
        c.text("TASK CHECKLIST", 31, 81, 14, MINT, True)
        c.text(f"{done} / {len(labels)} done", 208, 82, 14, FOAM)
    if status is None and interactive:
        if c.wire_keys:
            status = "Choose a color. Esc returns to the task."
        elif g.moving_tip is not None:
            status = "Place the probe or press Esc to cancel the move"
        elif switch_pause:
            status = switch_pause
        elif paused:
            status = "Finish editing before taking a reading"
        elif not done and any(stage or measured for stage, measured, _ in g.experiments.values()):
            status = "Restore the tested wiring to recover checks"
        elif not done:
            status = "Place the parts, then connect the pins" if g.installing else ""
        elif done < len(labels):
            if g.clock_pause_reason:
                status = g.clock_pause_reason
            elif g.can_record:
                status = "Ready to check"
            elif g.pending_switch:
                status = ("Click the marked switch or press 1." if g.switch_located and g.switch_visible
                          and not c.board_drawer_open else "Select the arrow to find the live switch.")
            elif g.number in (8, 13, 37) and g.trial and g.trial[0] is None:
                keys = "   ·   A [1] or B [2]" if g.number == 13 and g.numbered_buttons else ""
                status = g.trial[1] + keys
            elif g.trial and g.bits and (action := input_action(g.bits, g.trial[0])):
                pin, step = action
                if pin == "Tick":
                    tick = "Click Tick or press T" if g.tick_key else "Click Tick"
                    inputs = "D1 and D0" if "Q1" in g.bits else "D0"
                    status = f"{tick} to sample {inputs}"
                elif pin in g.numbered_buttons:
                    key = g.numbered_buttons.index(pin) + 1
                    status = f"{step}   ·   Click {pin} or press {key}"
                else:
                    status = f"{step}   ·   Click {pin}"
            else:
                status = "Click the gold arrow for the next step"
        elif len(labels) > 1:
            handoff = packing_counter.seal_handoff(g)
            action = g.check_caption if g.needs_rescue_clock else "Finish level"
            status = f"All checked · Choose {action}" if handoff is None else handoff
        else:
            status = "Goal met · Choose Check circuit"
    if status:
        if not interactive:
            board_text.show(c, (340, 77, 404, 22), status, FOAM, 20)
        elif c.small_window:
            board_text.show(c, (279, 77, 630, 21), status, FOAM, 20)
        else:
            c.text(status, 525, 82, 14, FOAM, width=383)

    def row(rect, i):
        complete, current = i < done, i == done
        compare_goal = not i and goal_control is not None and interactive
        if compare_goal:
            c.targets.append((rect, goal_control[1]))
        elif current and interactive and not paused:
            action = g.find_task_switch if g.pending_switch else partial(check_item, g, i)
            c.targets.append((rect, action))
        task_button.draw(g, rect, i, 0 if compare_goal else done, enabled=not paused)
        text = labels[i]
        if not i:
            label = goal_control[0] if compare_goal else "Goal"
            area = (rect.x + 29, rect.y + 2, rect.width - 35, rect.height - 4)
            if c.small_window:
                board_text.show(c, area, label + " · " + text, maximum=21, rows=2)
            else:
                wrap(c, label + " · " + text, area, 16, WHITE, 2)
        else:
            color = MINT if complete else SUN if current else MUTED
            width = rect.width - 34
            if g.number == 43 or g.number in PAIR_GOALS:
                # Pair the two digits with the same left-to-right lamps as the live monitor.
                text, pair = text.rsplit(" ", 1)
                for j, bit in enumerate(pair):
                    cell = pg.Rect(rect.right - 48 + 21 * j, rect.y + 2, 18, 17)
                    lit = bit == "1"
                    c.box(cell, SUN if lit else DEEP, SUN if lit else EDGE)
                    center(c, bit, cell.center, 14, INK if lit else WHITE)
                width = rect.width - 78
            if c.small_window:
                board_text.show(c, (rect.x + 29, rect.y + 1, width, 18), text, color, 19)
            else:
                c.text(text, rect.x + 29, rect.y + 2, 14, color, width=width)

    for i in range(len(labels)):
        row(task_rect(i, len(labels)), i)
    return status


def follow_page(flow, phase, current):
    """Follow a jumper across boards at the same instant its spark changes ends."""
    pages = {a[1] for (a, _), stage in flow.strips.items() if stage == int(phase)}
    for (a, b), (source, stage) in flow.wires.items():
        if stage == int(phase):
            dest = b if source == a else a
            pages.add((source if flow.wire_progress(phase, stage) < 0.5 else dest)[1])
    return current if not pages or current in pages else min(pages)


def flow_action(c):
    """Name the action that opens the result of the current trace."""
    return "Show result" if c.reduced_motion else "Skip animation"


def trace_lamp_state(g, lamp):
    """Use the actual trace arrival and electrical result in both layouts."""
    pin = lamp.pins[0]
    if pin not in g.pins:
        return (False,), "Missing", SUN, None
    state = icon_state(g, lamp)
    arrival = g.flow.leds.get(pin)
    row = g.live
    reading = row or g.circuit
    if lamp.fixture == "hydrophone":
        actual = hydrophone_station.drive(g.circuit, row)
    elif lamp.fixture == "message_receiver":
        actual = message_receiver.command(g.circuit, row)
    elif lamp.fixture == "feeder_driver":
        actual = feeder_station.command(g.circuit, row)
    else:
        actual = row.actual[g.level.outputs.index(pin)] if row and pin in g.level.outputs else None
    if pin in reading.unprotected or actual == "!":
        status, ink = "Unsafe", RED
    elif actual == "?":
        status, ink = "Unknown", FOAM
    elif state[0]:
        status, ink = "ON", MINT
    elif arrival is not None:
        status, ink = "Tracing", SUN
    else:
        status, ink = "OFF", MUTED
    portion = None
    if arrival is not None and status in ("ON", "Tracing"):
        # A full track means the slowed trace arrived. Voltage doesn't ramp up.
        portion = 1 if state[0] or not arrival else min(1, max(0, g.flow_phase / arrival))
    return state, status, ink, portion


def trace_device_outcome(g, lamp, status):
    """Describe what the traced case does after its signal reaches the device."""
    if status not in ("ON", "OFF"):
        return status
    signal = "1" if status == "ON" else "0"
    if lamp.fixture == "message_receiver":
        return message_receiver.STATES[signal]
    if lamp.fixture == "hydrophone":
        bits = dict(zip(g.bits, map(int, g.live.inputs), strict=True))
        return hydrophone_station.LABELS[hydrophone_station.state(bits, signal)]
    if lamp.fixture == "feeder_driver":
        return feeder_station.status(signal, g.live.levels.get("C") if g.live else None)
    return status


def trace_lamp_picture(c, lamp, state, at, size):
    if lamp.fixture:
        art = mounted_fixture(lamp, state, size)
        c.screen.blit(art, art.get_rect(center=at))
    else:
        draw_live_part(c, lamp, at, state)


def trace_lamp_track(c, rect, portion, status, ink):
    if portion is None:
        return
    c.box(rect, EDGE)
    end = round(rect.w * portion)
    c.box((rect.x, rect.y, end, rect.h), ink)
    if status == "Tracing":
        pg.draw.circle(c.screen, SUN, (rect.x + end, rect.centery), 6)
        pg.draw.circle(c.screen, WHITE, (rect.x + end, rect.centery), 3)


def lamp_location(g, pin):
    return f"Board {g.pins[pin][1] + 1}" if pin in g.pins else "In Parts"


def trace_lamp(g, lamp, y):
    """Follow the same arrival time, picture and direction as the mounted lamp."""
    c, pin = g.c, lamp.pins[0]
    state, status, ink, portion = trace_lamp_state(g, lamp)
    card = pg.Rect(953, y, 296, 108)
    c.box(card, DEEP, ink if status != "OFF" else EDGE)
    trace_lamp_picture(c, lamp, state, (1011, y + 48), (108, 72))
    board_text.show(c, (1069, y + 6, 174, 28), fixture_name(lamp) or lamp.label, WHITE, 26, centered=True)
    tag = pg.Rect(1069, y + 36, 78, 27)
    c.box(tag, SEA)
    board_text.show(c, tag, f"Pin {pin}", FOAM, 22, centered=True)
    board_text.show(c, (1151, tag.y, 93, tag.h), lamp_location(g, pin), FOAM, 22, centered=True)
    outcome = trace_device_outcome(g, lamp, status)
    center(c, outcome, (1156, y + 75), 26, SUN if outcome == "Interference" else ink)
    trace_lamp_track(c, pg.Rect(969, y + 97, 264, 4), portion, status, ink)


def trace_lamp_strip(g, lamp, rect):
    """Use the full row for one lamp or a compact pair in output order."""
    c, pin = g.c, lamp.pins[0]
    state, status, ink, portion = trace_lamp_state(g, lamp)
    c.box(rect, SEA, ink if status != "OFF" else EDGE)
    trace_lamp_picture(c, lamp, state, (rect.x + 52, rect.centery), (66, 44))
    name = fixture_name(lamp) or lamp.label
    page = lamp_location(g, pin)
    x, y = rect.x + 104, rect.y
    if rect.w > 500:
        board_text.show(c, (x, y + 4, 194, 40), name, WHITE, 28)
        for start, width, label in ((x + 207, 119, f"Pin {pin}"), (x + 339, 139, page)):
            tag = pg.Rect(start, y + 6, width, 36)
            c.box(tag, DEEP)
            board_text.show(c, tag, label, FOAM, 25, centered=True)
        outcome = trace_device_outcome(g, lamp, status)
        if outcome == status:
            center(c, status, (rect.right - 88, rect.centery), 27, ink)
        else:
            board_text.show(c, (rect.right - 167, y + 2, 159, 44), outcome,
                            SUN if outcome == "Interference" else ink, 25, centered=True)
        track = pg.Rect(rect.right - 287, rect.centery - 2, 115, 5)
    else:
        board_text.show(c, (x, y + 2, 207, 22), name, WHITE, 22)
        board_text.show(c, (x, y + 27, 207, 21), f"Pin {pin}  ·  {page}", FOAM, 20)
        status_y = rect.centery if portion is None else y + 17
        center(c, status, (rect.right - 68, status_y), 23, ink)
        track = pg.Rect(rect.right - 125, rect.bottom - 13, 114, 4)
    trace_lamp_track(c, track, portion, status, ink)
    return status


def draw_saved_bits(g, note=None):
    """Show the register independently of the switches and of what the lamps are wired to."""
    c = g.c
    pins = [pin for pin in ("Q1", "Q0") if pin in g.bits]
    x = 1101 - (91 + len(pins) * 94) // 2
    board_text.show(c, (x, 256, 86, 41), "Saved", WHITE, 25)
    for i, pin in enumerate(pins):
        value = g.bits[pin] if pin in g.pins else "?"
        tile = pg.Rect(x + 91 + 94 * i, 256, 88, 41)
        c.box(tile, DEEP)
        board_text.show(c, (tile.x, tile.y, 47, tile.h), pin, WHITE, 25, centered=True)
        digit = pg.Rect(tile.x + 47, tile.y + 3, 37, 35)
        c.box(digit, {1: YELLOW, 0: CYAN, "?": WHITE}[value])
        board_text.show(c, digit, str(value), INK, 30, centered=True)
    if note is None:
        note = "Will either bit change on Tick?" if len(pins) == 2 else "Will Q0 change on the next Tick?"
    board_text.show(c, (958, 302, 286, 80), note, WHITE, 26, rows=2, centered=True)


def draw_lamp_tip(g, lamps, warning):
    c = g.c
    if warning is trace_key.UNSAFE:
        tip = "Can current reach a light without a resistor?"
    elif warning is trace_key.GATE_OFF:
        tip = "Check EN. Is the NOT gate switched on?"
    elif warning is trace_key.MISSING:
        missing = [lamp for lamp in lamps if lamp.pins[0] not in g.pins]
        name = fixture_name(missing[0]) or missing[0].label
        tip = f"Look for {name} in Parts." if len(missing) == 1 else "Look in Parts for both lights."
    elif warning is trace_key.UNKNOWN:
        tip = "A signal is missing. Can you trace it back one step?"
    elif warning and warning.pin:
        tip = "Which part could send a signal here?"
    elif warning:
        draw_saved_bits(g, "Tick waits until each D input has a signal.")
        return
    elif "Q0" in g.bits:
        draw_saved_bits(g)
        return
    elif not c.reduced_motion and any(g.flow_phase < arrival for arrival in g.flow.leds.values()):
        device = {"hydrophone": "the recorder", "message_receiver": "the receiver",
                  "feeder_driver": "the feeder"}.get(lamps[0].fixture)
        tip = (f"Follow the gold dot to {device}." if device
               else "Follow the gold dot. When does the light turn on?")
    elif g.bits:
        tip = "What changes if you flip one input?"
    else:
        tip = "A light needs a complete path through a resistor."
    board_text.show(c, (960, 264, 282, 122), tip, WHITE, 26, rows=3, centered=True)


def mark_open_input(g, warning):
    """Keep the first named input visible without painting over its pin label."""
    h = g.pins.get(warning.pin) if warning and warning.pin else None
    if h is not None and h[1] == g.page:
        pos = point(h)
        pg.draw.circle(g.c.screen, DEEP, pos, 18, 4)
        pg.draw.circle(g.c.screen, SUN, pos, 17, 2)


def draw_flow(g):
    """Show the current trace's progress and a way back to circuit editing."""
    c = g.c
    c.board_buttons = True
    progress = min(1, g.flow_phase / g.flow.stages)
    chips = replay_gates.choices(g)
    if g.flow_paused and c.replay_layout == "guide":
        # The layout button stays at the left edge in both views.
        board_text.show(c, (191, 6, 397, 29), replay_gates.PROMPT if chips else "Circuit check",
                        MINT if chips else SUN, 22, centered=True)
        board_text.show(c, (191, 35, 397, 28), f"{g.level.title}   •   B{g.page + 1}/{g.pages}",
                        WHITE, 20, centered=True)
    else:
        if chips:
            board_text.show(c, (22, 13, 270, 48), replay_gates.PROMPT, MINT, 22, centered=True)
        else:
            c.text("Circuit check", 23, 29, 22, SUN, True)
        board_text.show(c, (302, 6, 278, 29), g.level.title, WHITE, 21, centered=True)
        center(c, f"Board {g.page + 1} / {g.pages}", (441, 49), 18, FOAM)
    replay_controls.draw(g)
    amp = bool(g.flow.output)
    label = "Following signals" if g.bits or amp else "Tracing current"
    if g.flow_paused:
        label = "Paused" if c.reduced_motion else "Paused · Left / Right to step"
    draw_checklist(g, status=f"{label}   {int(progress * 100)}%")
    c.box((760, 88, 147, 5), DEEP)
    c.box((760, 88, int(147 * progress), 5), SUN if g.flow_paused else MINT)
    draw_board(g, ())
    warning = trace_key.replay_warning(g)
    mark_open_input(g, warning)

    c.box((18, 624, 905, 139), SEA, EDGE)
    trace_key.draw_legend(g, 639)
    trace_key.draw_replay_key(g, pg.Rect(34, 700, 871, 36))

    c.box((940, 16, 322, 621), SEA, EDGE)
    lamps = ordered_lamps(g.level)
    if lamps:
        for i, m in enumerate(lamps):
            trace_lamp(g, m, 396 + 119 * i)
    else:
        tip = "A voltmeter reads the difference between its probes. The reading stays fixed while we trace this instant."
        if amp:
            tip = "Pin 3 senses the input. Pin 6 drives the load and feeds back to pin 2. This follower keeps the same voltage."
        # The trace freezes both displays at the instant the player pressed Check.
        instrument(c, (956, 417, 290, 108 if g.number == 5 else 64), *measurement(g))
    # Start the character's question when it first becomes visible.
    if c.replay_layout != "wide":
        if gate := replay_gates.focus(g):
            replay_guide.draw(g, gate)
        else:
            g.portrait(1101, 195)
            center(c, g.guide, (1101, 232), 15, SUN, True)
            if lamps:
                draw_lamp_tip(g, lamps, warning)
            else:
                wrap(c, tip, (963, 273, 276, 118), 17)
    c.button((940, 649, 322, 48), flow_action(c), g.resolve_check, MINT, INK)
    c.button((940, 712, 322, 51), "Back to probes" if g.tips is not None else "Back to wiring", g.stop_check, TILE, WHITE)


def draw_drawbridge_observations(c, y):
    """Recall the two checked states with the finished circuit's score."""
    center(c, "Switch open · lamp off", (485, y), 18, MINT)
    center(c, "Switch closed · lamp on", (795, y), 18, MINT)


def draw_confirmation(g):
    """Ask whether to finish with extra jumpers or keep refining the build."""
    c = g.c
    phase = c.menu.panel(c, "finish", pg.Rect(307, 196, 666, 378), MINT, (3, 13, 28, 193))
    c.box((307, 203, 666, 378), DEEP)
    c.box((307, 196, 666, 378), SEA, FOAM)
    center(c, "Your circuit works!", (640, 239), 22, MINT, True)
    if g.drawbridge_checked:
        draw_drawbridge_observations(c, 265)
    target = g.circuit.effective_par
    center(c, f"{len(g.wires)} wires placed    •    Target {target}",
           (640, 295 if g.drawbridge_checked else 286), 19)
    if g.number:
        stars(c, 640, 333 + round(9 * (1 - phase)), 25, g.rating)
        note = "Reach the target for another half star." if g.hints < 2 else "You still earn one star for finishing."
    else:
        note = "This is a practice round. You can finish with extra wires."
    center(c, note, (640, 382 if g.number else 348), 17, SUN)
    if g.wire_review:
        c.button(PREVIEW, "Preview a shorter route   [F]    •    Free", g.wire_review.open, TILE, FOAM)
    else:
        center(c, "Finish now or keep editing?", (640, 430), 17, FOAM)
    c.button((350, 478, 260, 50), "Keep editing", g.stop_check)
    finish = "Inspect relay" if g.needs_selector_diagnosis else "Finish level" if g.number else "Finish tutorial"
    if g.needs_dock_transfer:
        finish = "Spare lantern"
    elif g.needs_rescue_clock:
        finish = g.check_caption
    c.button((670, 478, 260, 50), finish, g.complete, MINT, INK)
