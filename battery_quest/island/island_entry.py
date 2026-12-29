"""A shared level preview and skippable pixel transition for the campaign maps."""

from functools import cache

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, MINT, MUTED, SIZE, WHITE, font
from battery_quest.island import (
    feeder_station, hydrophone_station, inspection_belt, island_scenery as scenery, message_receiver,
    optical_bench, packing_counter, reef_check, tag_reader,
)
from battery_quest.island.aurora_levels import TRIALS as ATOLL_TRIALS, guide_trial
from battery_quest.island.fixtures import fixture_name
from battery_quest.island.island_art import DEEP, EDGE, SEA, SUN, center, wrap
from battery_quest.island.island_board import address
from battery_quest.island.island_branches import branch_picture, last_series_gap, pier_repair
from battery_quest.island.island_choices import MODIFIERS
from battery_quest.island.island_circuit import score
from battery_quest.island.island_drafts import (
    failure_preview, saved_circuit, saved_meter_preview, saved_pier_check, saved_probes, saved_tick,
    saved_wire_end, wiring_preview,
)
from battery_quest.island.island_meter import (
    LIVE, PROBES, difference, joined_taps, lead_voltages, meter, preview_note, readout,
)
from battery_quest.island.island_parts import ordered_lamps, pixel_part, scene_lamps
from battery_quest.island.island_route import ROUTES, difficulty
from battery_quest.island.island_trials import TRIALS, signal_settings, tick_trace_label, undriven_clock_inputs
from battery_quest.island.pier_instruments import station, station_preview, station_values
from battery_quest.island.pump_station import pump_status
from battery_quest.meter_bay.bench_badges import badge

DURATION = 0.86
CANCEL = pg.Rect(344, 461, 166, 62)
START_OVER = pg.Rect(524, 461, 180, 62)
ENTER = pg.Rect(718, 461, 218, 62)
POSTCARD = pg.Rect(298, 254, 684, 276)
POSTCARD_ART = (266, 182)


@cache
def postcard_landmark(coast):
    """Use the same local landmark players will see when they arrive."""
    scene = scenery.landscape(coast)
    area = pg.Rect(coast.landmark)
    # Include more sky or shoreline to keep the wider lesson art in proportion.
    height = round(area.w * POSTCARD_ART[1] / POSTCARD_ART[0])
    area.inflate_ip(0, height - area.h)
    area.clamp_ip(scene.get_rect())
    return pg.transform.scale(scene.subsurface(area), POSTCARD_ART)


def star_goal(score):
    """A goal for improving the best run, independent of the most recent save."""
    if score == 2.5:
        return "Use fewer wires"
    if score == 1.5:
        return "Fewer wires, no paid hints"
    if 0 < score < 3:
        return "Skip paid hints"
    return ""


def progress_line(level, record, bay):
    """Describe only the setup that will actually be recovered."""
    if not record:
        return ""
    if bay:
        rows = record["steps"]
        if record.get("completed"):
            # A replay deliberately opens before the final measurement, even in a one-step lab.
            return f"Saved probe setup   •   {rows[-1]['mode']}"
        count = len(rows) - (record["phase"] == "bench")
        return f"Saved   •   {count}/{len(level.tasks)} logged   •   {rows[-1]['mode']}"
    parts = sum(slot is not None for slot in record["slots"])
    wires = len(record["wires"])
    return f"Saved   •   {parts} part{'s' if parts != 1 else ''}   •   {wires} wire{'s' if wires != 1 else ''}"


def pier_readings(number, record):
    """Count only accepted observations on this circuit, never a previous layout."""
    count = record["measured"]
    total = len(PROBES[number]) - 1  # The first view is the live meter.
    status = f"Readings   {count}/{total}"
    tips = saved_probes(record.get("meter_tips"), record["pages"])
    if tips:
        status += "    •    " + "    ".join(f"{color} {address(h)}" for color, h in zip(("Red", "Black"), tips))
    elif number == 23 and count:
        status += "    •    " + ("Crest recorded" if count == 1 else "Crest and trough recorded")
    elif count:
        status += "    •    " + PROBES[number][count].label
    elif record["repair"]:
        status += "    •    Repair in progress"
    if count == total:
        return status, "All readings recorded. Choose Finish level to collect your stars."
    if number == 23 and count == 1:
        lead = "Return to the meter. " if tips else ""
        return status, lead + "Press Down to hold the trough, the lowest point of the wave."
    return status, ""


def preview_value(circuit, reading):
    """Keep the meter's open and short displays distinct from a measured zero."""
    if circuit.short:
        return "SHORT"
    return "OPEN" if reading is None else readout(reading, 0)


def pier_resume(number, record, circuit=None):
    """Describe the lamps and the check the player will actually return to."""
    circuit = circuit or saved_circuit(number, record)
    lights = circuit.lit - circuit.unprotected
    status, action = "", ""
    paths = display = None
    if "M" in circuit.lesson.pins:
        probe = PROBES[number][1] if number in (24, 25) else LIVE
        leads = lead_voltages(circuit, probe)
        levels = station_values(number, leads)[0] if number != 23 else ()
        display = station(number, not circuit.error, levels, 0, bypass=number == 24 and joined_taps(circuit))
        if number == 5:
            status = "M to ground    •    " + preview_value(circuit, difference(leads))
    if number in PROBES:
        status, action = pier_readings(number, record)
        if (probe := saved_meter_preview(number, circuit, record)) and not saved_probes(
                record.get("meter_tips"), record["pages"]):
            reading = meter(circuit, probe)
            status = f"Preview only  •  {probe.label}  •  {preview_value(circuit, reading)}"
            action = preview_note(circuit, probe, reading)
    elif number == 4 and len(circuit.unprotected) == 2:
        status = "Both buoys need resistors"
    elif number == optical_bench.STOP:
        label, current, _ = optical_bench.reading(circuit)
        status = label if current is None else f"{label} · {current:.2f} mA"
    elif display is None:
        values = []
        for lamp in ordered_lamps(circuit.lesson):
            pin = lamp.pins[0]
            state = "needs a resistor" if pin in circuit.unprotected else "on" if pin in lights else "off"
            values.append(f"{fixture_name(lamp)} {state}")
        status = "    •    ".join(values)
        if number in (6, 21) and lights and (picture := branch_picture(number, circuit)):
            paths = picture[0].side_lights()
            status += "    •    " + ("2 paths" if all(paths) else "1 path")
    if saved_pier_check(circuit, record):
        wire, end, action = circuit.fault_wire, circuit.fault_hole, circuit.error
        if repair := pier_repair(number, circuit):
            wire, end, action = repair.wire, repair.end, repair.message
        elif circuit.bare_leds and not circuit.short:
            action = f"Add a series resistor at {min(circuit.bare_leds)} before checking the lamp."
        elif (not number and not wire and not circuit.short and len(circuit.parts) == len(circuit.lesson.modules)
              and circuit.open_groups(circuit.nodes)):
            # The dock guides the next wire, which may differ from the solver's first loose pin.
            end = None
            action = "Follow the gold rings in the dock picture to finish the next wire."
        end = saved_wire_end(wire, record) or end
        if end:
            status += "    •    " + address(end)
    elif number in (2, 4) and (gap := last_series_gap(circuit)):
        names = {"+": "red +", "-": "blue −"}
        a, b = (names.get(p, p) for p in gap)
        action = f"One gap left. Use Find to locate {a} and {b}, then connect them on the board."
    elif number == 3 and not circuit.error and not circuit.bare_leds:
        opened, stage = record["switch_open"], record["stage"]
        status += f"    •    Switch {'open' if opened else 'closed'}    •    Tasks   {stage}/2"
        if stage == 2:
            action = "Both tasks checked. Choose Finish level to save your stars."
        elif opened == (stage == 0):
            action = "Choose Check task to record this switch position."
        else:
            change = "close" if opened else "open"
            action = f"Press 1 to {change} the switch, then choose Check task."
    elif number == 0:
        if None in record["slots"]:
            part = circuit.lesson.modules[record["slots"].index(None)]
            name = "lantern" if part.led else "330 Ω resistor"
            action = f"Open Parts [F3], choose the {name}, then place it on the board."
        elif not circuit.error and not circuit.bare_leds and lights:
            action = "Choose Check circuit to finish the tutorial."
    icons = objective_icons(circuit.lesson, number, False, lights_on=lights, paths=paths, display=display)
    return icons, status, action


def saved_row(circuit, bits):
    """Evaluate the stored inputs in board order, regardless of JSON key order."""
    if circuit.rows:
        pattern = "".join(str(bits[pin]) for pin in circuit.lesson.inputs.split())
        return circuit.rows[int(pattern, 2)]


def saved_lights(circuit, bits):
    """Show the lamps powered by the saved circuit."""
    if row := saved_row(circuit, bits):
        return {p for p, v in zip(circuit.lesson.outputs, row.actual, strict=True) if v == "1"}
    return set()


def pump_resume(record):
    """Show the driver command and the saved tank condition on the Resume card."""
    circuit = saved_circuit(16, record)
    bits = record["bits"]
    row = saved_row(circuit, bits)
    command = "!" if circuit.short else row.actual if row else "?"
    dry = bool(bits["B"])
    tank = "dry" if dry else "full"
    return {"L"} if command == "1" else set(), f"Tank {tank} · {pump_status(command, dry)}"


def hydrophone_resume(record):
    circuit, bits = saved_circuit(30, record), record["bits"]
    drive = hydrophone_station.drive(circuit, saved_row(circuit, bits))
    label = hydrophone_station.LABELS[hydrophone_station.state(bits, drive)]
    return {"L"} if drive == "1" else set(), f"Recorder · {label}"


def feeder_resume(record):
    circuit = saved_circuit(feeder_station.STOP, record)
    row = saved_row(circuit, record["bits"])
    drive = feeder_station.command(circuit, row)
    full = row.levels.get("C") if row else None
    return {"L"} if drive == "1" else set(), f"Feeder · {feeder_station.status(drive, full)}"


def receiver_resume(record):
    """Preview the saved receiver and the next message test on a working circuit."""
    number = message_receiver.STOP
    circuit = saved_circuit(number, record)
    row = saved_row(circuit, record["bits"])
    command = message_receiver.command(circuit, row)
    lights = {"L"} if command == "1" else set()
    status = f"Receiver · {message_receiver.STATES[command]}"
    if command in ("?", "!") or circuit.error:
        return lights, status, ""
    trials, done = TRIALS[number], record["stage"]
    status += f"    •    Message tests {done}/{len(trials)}"
    if done == len(trials):
        return lights, status, "Both message tests checked. Choose Finish level to save your stars."
    target, _ = trials[done]
    if row.inputs == target:
        return lights, status, "Choose Check task to record this message."
    return lights, status, f"Try the next message with {signal_settings(circuit.lesson.inputs.split(), target)}."


def clock_readings(number, record, *, circuit=None):
    """Show the saved lights, even before the first task or just after a bad clock edge."""
    if "Q0" not in record["bits"] or not record["wires"]:
        return
    circuit = circuit or saved_circuit(number, record)
    level = circuit.lesson
    bits = {p: record["bits"][p] for p in level.inputs.split()}
    row = saved_row(circuit, bits)
    if problem := saved_tick(number, circuit, record):
        _, status = problem
        if circuit.memory_bypass:
            action = f"Choose {tick_trace_label(circuit)} to follow the path into D0."
        elif unused := circuit.unused_output:
            action = f"Choose Find unused {unused} to locate the bypassed output."
        else:
            action = "Choose Trace last tick to follow the old inputs. The lights show what’s stored now."
    elif (None not in record["slots"] and not circuit.short and not circuit.bare_leds
          and (missing := undriven_clock_inputs(level.outputs, row))):
        state = "    ".join(f"{pin}={bit}" for pin, bit in bits.items() if pin.startswith("Q"))
        status = f"Clock paused    •    {state}"
        action = f"Restore the signal at {' and '.join(missing)} before pressing Tick."
    elif number == inspection_belt.STOP:
        states = (f"{pin} {inspection_belt.label(pin, inspection_belt.output(circuit, row, pin))}"
                  for pin in ("L0", "L1"))
        status = "   ·   ".join(states)
        action = level.goal
    elif number == 45:
        count = 2 * bits["Q1"] + bits["Q0"]
        status = f"Cartons {count}/4" + ("" if bits["A"] else "   ·   Paused")
        action = level.goal
        if circuit.error or circuit.bare_leds:
            action = "Check the saved connections before counting."
        elif record["stage"] == len(TRIALS[number]):
            pending = {"Q1": row.levels.get("D1"), "Q0": row.levels.get("D0")} if row else None
            action = ("After Resume, one more Tick seals the batch." if packing_counter.will_seal(bits, pending)
                      else "Resume to finish the level or keep counting.")
    elif number in ATOLL_TRIALS and not circuit.error and not circuit.bare_leds:
        stage, total = record["stage"], len(ATOLL_TRIALS[number])
        state = "    ".join(f"{pin}={bit}" for pin, bit in bits.items())
        status = f"Tick tasks   {stage}/{total}    •    {state}"
        action = ("All tasks checked. Choose Finish level to save your stars." if stage == total
                  else guide_trial(number, stage, bits)[1])
        if number == 49 and not action:
            action = f"Target pair {ATOLL_TRIALS[number][stage][0]}."
    else:
        return
    return saved_lights(circuit, bits), status, action


def objective_icons(level, number, bay, *, lights_on=None, paths=None, display=None, lamp_states=None):
    """Match the part art and pin order used in the live readout."""
    if bay:
        return [(pg.transform.scale(badge(number), (60, 60)), "")]
    lights = scene_lamps(level, number)
    if lights:
        icons = []
        for m in lights:
            state = (lights_on is None or m.pins[0] in lights_on,)
            if lamp_states and m.pins[0] in lamp_states:
                state = lamp_states[m.pins[0]]
            elif paths is not None:
                state += (0, paths)
            pins = "  ".join(m.pins)
            if number == 20:
                pins = f"{m.fixture[0].upper()} {' '.join(m.pins)}"
            icons.append((pixel_part(m, state, 2), pins))
        return icons
    meter = next(m for m in level.modules if m.label == "Meter")
    return [(display or station_preview(number), f"Meter   {meter.pins[0]}")]


def replay_preview(number, bay, record, best, goal):
    """A lower-scoring replay can replace the setup while leaving the record intact."""
    heading = f"Best   {best:g} / 3 stars"
    if bay:
        hints = sum(step["tried_hint"] for step in record["steps"])
        saved = max(1, 3 - hints)
        return None, f"{heading}    •    Saved setup   {saved:g} / 3", goal

    circuit = saved_circuit(number, record)
    if circuit.lesson.networks:
        icons, _, _ = pier_resume(number, record, circuit)
    else:
        lights = saved_lights(circuit, record["bits"]) if circuit.rows else set()
        icons = objective_icons(circuit.lesson, number, False, lights_on=lights)
    if circuit.error or circuit.bare_leds:
        return icons, heading, "Check the saved connections before finishing this build."
    target = circuit.effective_par
    saved = score(len(circuit.wires), target, record["hints"])
    if len(circuit.wires) > target and not record["hints"]:
        tasks = number in PROBES or (number in TRIALS and difficulty(number) != "Super hard")
        check = "Finish level" if tasks else "Check circuit"
        goal = f"Use {target} wires for three stars. Choose {check} to review your wiring."
    return icons, f"{heading}    •    Saved build   {saved:g} / 3", goal


class LevelEntry:
    """Keep the current screen intact until the player accepts a destination."""

    def __init__(self, game, world, label, number, level, goal, action, verb, *, record=None, start_over=None):
        """Capture the exact stop and callback, including resume and replay actions."""
        self.game = game
        self.world = world
        self.coast = scenery.WORLD_COASTS[world]
        self.accent = GOLD if verb == "Restart" else self.coast.accent
        self.label = label
        self.title = level.title
        self.progress = progress_line(level, record, world == 3)
        self.held = ""
        self.meter_resume = None
        lights_on = icons = None
        if world == 3 and verb == "Resume" and (saved := game.bay.resume_info(number)):
            self.held = "    •    ".join(filter(None, (saved.latest, saved.current, saved.tips)))
            if saved.current:
                self.meter_resume = saved
            if not game.bay.drafts.used_hint(number):
                goal = saved.action
        if world == 0 and verb == "Resume" and record and level.networks:
            icons, self.held, next_step = pier_resume(number, record)
            if next_step and not record["hints"]:
                goal = next_step
        if world != 3 and verb == "Resume" and record and (failure := failure_preview(number, record)):
            row, case = failure
            lights_on = {p for p, v in zip(level.outputs, row.actual, strict=True) if v == "1"}
            state = "  ".join(f"{pin}={bit}" for pin, bit in zip(level.inputs.split(), row.inputs, strict=True))
            pin, bit, target = row.first_difference(level.outputs)
            self.held = f"Last test    •    {state}    •    {pin} was {bit}, needs {target}"
            if not record["hints"]:
                goal = case.clue
        elif world != 3 and verb == "Resume" and record and (wiring := wiring_preview(number, record)):
            h, lamps, issue = wiring
            lights_on = {p for p, bit in lamps.items() if bit == "1"}
            values = "    ".join(f"{p} = {bit}" for p, bit in lamps.items())
            self.held = f"Wiring check    •    {address(h)}    •    {values}"
            if not record["hints"]:
                goal = issue
        elif world != 3 and number == 16 and verb == "Resume" and record:
            lights_on, self.held = pump_resume(record)
        elif world != 3 and number == 30 and verb == "Resume" and record:
            lights_on, self.held = hydrophone_resume(record)
        elif world != 3 and number == feeder_station.STOP and verb == "Resume" and record:
            lights_on, self.held = feeder_resume(record)
        elif world != 3 and number == message_receiver.STOP and verb == "Resume" and record:
            lights_on, self.held, next_step = receiver_resume(record)
            if best := game.best.get(number):
                self.held += f"    •    Best {best:g} / 3 stars"
            if next_step and not record["hints"]:
                goal = next_step
        elif world != 3 and verb == "Resume" and record:
            device = number in (40, inspection_belt.STOP, reef_check.STOP, tag_reader.STOP)
            circuit = saved_circuit(number, record) if device else None
            if clock := clock_readings(number, record, circuit=circuit):
                lights_on, self.held, next_step = clock
                if not record["hints"]:
                    goal = next_step
            if number == inspection_belt.STOP:
                row = saved_row(circuit, record["bits"])
                lamp_states = {
                    pin: inspection_belt.art_state(inspection_belt.output(circuit, row, pin))
                    for pin in inspection_belt.FIXTURES
                }
                icons = objective_icons(level, number, False, lamp_states=lamp_states)
            elif number == tag_reader.STOP and not self.held:
                trigger = tag_reader.command(circuit, saved_row(circuit, record["bits"]))
                lamp_states = {"L": (trigger == "1", 0, None, trigger == "?")}
                icons = objective_icons(level, number, False, lamp_states=lamp_states)
                self.held = tag_reader.STATES[trigger]
                if best := game.best.get(number):
                    self.held += f"    •    Best {best:g} / 3 stars"
            elif number == 40 and not self.held and not circuit.error and not circuit.bare_leds:
                lights_on = saved_lights(circuit, record["bits"])
                self.held = f"Stored Q0={record['bits']['Q0']}"
                if best := game.best.get(number):
                    self.held += f"    •    Best {best:g} / 3 stars"
            timing = record.get("rescue_clock") if number == 40 else None
            if isinstance(timing, dict) and timing.get("open") is True:
                self.held = "Rescue signal test saved"
                goal = "Pick up the timing test with your original board intact."
                if best := game.best.get(number):
                    self.held += f"    •    Best {best:g} / 3 stars"
            reef = record.get("reef_check") if number == reef_check.STOP else None
            if isinstance(reef, dict) and reef.get("open") is True and circuit and not circuit.error:
                self.held = "Lamp current tests saved"
                goal = "Continue testing the inspection light and boat signal."
        if number and verb in ("Replay", "Resume") and not self.held:
            best = (game.bay.best if world == 3 else game.best).get(number)
            if best:
                if verb == "Replay" and record and record.get("completed"):
                    icons, self.held, goal = replay_preview(number, world == 3, record, best, goal)
                else:
                    self.held = f"Best   {best:g} / 3 stars    •    {star_goal(best) or 'All stars earned'}"
        self.icons = icons or objective_icons(level, number, world == 3, lights_on=lights_on)
        self.goal = goal
        self.action = action
        self.verb = verb
        # A player may have chosen Map on the previous island, or relaunched on this shore.
        self.first_stop = verb == "Play" and number in ROUTES[world][:1]
        self.start_over = start_over
        self.elapsed = None
        game.c.targets.clear()
        # A marker or book row may share its pixels with the new controls.
        # Don't make Play look pressed when the player only asked to preview.
        if game.c.press_point and any(box.collidepoint(game.c.press_point) for box in (CANCEL, START_OVER, ENTER)):
            game.c.press_point = None

    def accept(self):
        """Close the preview and start the wipe, respecting either motion preference."""
        self.game.star_book = None
        self.game.c.targets.clear()
        self.game.c.press_point = None
        if self.game.start_voyage(self.world, self.enter, first_stop=self.first_stop):
            self.close()
            return
        self.elapsed = 0
        if self.game.c.reduced_motion or not self.game.settings.get("entry_animation", True):
            self.advance(DURATION)

    def close(self):
        """Release the overlay without leaving any clickable regions underneath it."""
        if self.world == 3 and self.elapsed is not None and self.game.mode == "bay":
            # The last frame can still show the preview over the new bench.
            self.game.drawn_mode = None
        self.game.entry = None
        self.game.c.targets.clear()

    def advance(self, seconds):
        """Change scenes once, when the moving shutters completely cover the board."""
        if self.elapsed is None:
            return
        self.elapsed += seconds
        if self.elapsed >= DURATION / 2:
            self.enter()
        if self.elapsed >= DURATION:
            self.close()

    def enter(self):
        """Open the chosen stop once and save any build resumed by the transition."""
        if self.action is None:
            return
        action, self.action = self.action, None
        action()
        # Timer-driven entries bypass the normal event-based autosave.
        if self.game.mode in ("play", "story", "selector"):
            self.game.drafts.save(self.game)

    def event(self, event):
        """Consume modal input, allowing Escape to cancel and a tap to skip the wipe."""
        click = event.type == pg.MOUSEBUTTONDOWN and event.button == 1
        key = event.key if event.type == pg.KEYDOWN else None
        if self.elapsed is not None:
            if click or key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE, pg.K_ESCAPE):
                self.advance(DURATION)
        elif key == pg.K_ESCAPE:
            self.close()
        elif (key == pg.K_r and self.start_over and not getattr(event, "repeat", False)
              and not getattr(event, "mod", 0) & MODIFIERS):
            self.start_over()
        elif key in (pg.K_RETURN, pg.K_KP_ENTER):
            self.accept()
        elif click:
            self.game.c.hit(event.pos)

    def draw(self):
        """Replace the active targets with the preview, or block them during travel."""
        c = self.game.c
        c.targets.clear()
        if self.elapsed is not None:
            self.draw_wipe(c, self.elapsed / DURATION)
            return
        panel = pg.Rect(312, 222, 656, 340)
        phase = c.menu.panel(c, "entry-" + self.verb, panel, self.accent, (3, 12, 26, 183))
        c.box(panel.move(0, 8).inflate(10, 10), "#061320")
        c.box(panel, SEA, self.accent)
        c.box((panel.x, panel.y, panel.w, 5), self.accent)
        c.text(self.coast.name.upper(), 344, 249, 15, self.accent, True)
        if self.progress:
            saved = font(16).render(self.progress, True, self.accent)
            c.screen.blit(saved, saved.get_rect(topright=(936, 246)))
        destination = "the tutorial" if self.label == "Tutorial" else self.label.lower()
        board_text.show(c, (344, 283, 436, 36), f"{self.verb} {destination}?", WHITE, 25)
        board_text.show(c, (344, 333, 436, 33), self.title, SUN, 23 if c.small_window else 20)
        c.box((791, 282, 145, 81), DEEP, EDGE)
        for index, (sprite, pins) in enumerate(self.icons):
            x = 863 + (2 * index - len(self.icons) + 1) * 34
            x += round(7 * (1 - phase))
            c.screen.blit(sprite, sprite.get_rect(center=(x, 311 if pins else 322)))
            if pins:
                center(c, pins, (x, 345), 15, self.accent)
        top = 377
        if self.meter_resume:
            saved = self.meter_resume
            readings = "    •    ".join(filter(None, (saved.latest, saved.current)))
            board_text.show(c, (344, 369, 592, 22), readings, self.accent, maximum=20 if c.small_window else 18)
            board_text.show(c, (344, 392, 592, 19), saved.tips, WHITE, maximum=17)
            top = 413
        elif self.held:
            board_text.show(c, (344, 373, 592, 26), self.held, self.accent, 19 if c.small_window else 17)
            top = 400
        wrap(c, self.goal, (344, top, 592, 455 - top), 19 if c.small_window else 17, MUTED, 3)
        c.game_button(CANCEL, "Cancel [Esc]", self.close, picture="back")
        if self.start_over:
            c.game_button(START_OVER, "Start over [R]", self.start_over, DEEP, SUN, picture="replay")
        restart = self.verb == "Restart"
        c.game_button(ENTER, self.verb + " [Enter]", self.accept, GOLD if restart else MINT, INK,
                      picture="warning" if restart else "play")

    def draw_wipe(self, c, phase):
        """Open the destination behind the staggered shutters and its postcard."""
        width, height = SIZE
        cover = min(1, min(phase, 1 - phase) / 0.36)
        scenery_image = scenery.seascape(self.coast)
        for i, y in enumerate(range(0, height, 28)):
            length = round(cover * (width + 128)) - (32, 64, 32, 0, 64, 96)[i % 6]
            if length <= 0:
                continue
            x = 0 if phase < 0.5 else width - length
            band = pg.Rect(x, y, length, 28).clip(c.screen.get_rect())
            c.screen.blit(scenery_image, band, band)
            c.box((length - 8 if phase < 0.5 else x, y, 8, 28), self.accent)
        if phase < .96:
            self.draw_postcard(c, phase)

    def draw_postcard(self, c, phase):
        """Carry the preview's art and stop name into the landing."""
        arrive = min(1, phase / .18)
        leave = max(0, (phase - .76) / .20)
        panel = POSTCARD.move(0, round(26 * (leave**2 - (1 - arrive)**2)))
        c.box(panel.move(0, 7).inflate(8, 8), "#061320")
        c.box(panel, DEEP, self.accent)
        c.box((panel.x, panel.y, panel.w, 5), self.accent)
        art = pg.Rect(panel.x + 22, panel.y + 24, *POSTCARD_ART)
        c.box(art.inflate(8, 8), SEA, EDGE)
        c.screen.blit(postcard_landmark(self.coast), art)

        column = panel.x + 313
        board_text.show(c, (column, panel.y + 25, 347, 24),
                        f"{self.coast.name}  ·  {self.label}", self.accent, maximum=20)
        board_text.show(c, (column, panel.y + 55, 347, 61), self.title, WHITE, maximum=30, rows=2)
        rack = pg.Rect(column, panel.y + 128, 347, 78)
        c.box(rack, SEA, EDGE)
        for i, (sprite, pins) in enumerate(self.icons):
            x = rack.centerx + (2 * i - len(self.icons) + 1) * 58
            c.screen.blit(sprite, sprite.get_rect(center=(x, rack.y + 27 if pins else rack.centery)))
            if pins:
                center(c, pins, (x, rack.bottom - 16), 17, self.accent)

        rail = pg.Rect(panel.x + 26, panel.bottom - 32, 386, 3)
        x = rail.x + round(rail.w * phase)
        c.box(rail, EDGE)
        c.box((rail.x, rail.y, x - rail.x, rail.h), self.accent)
        for node in (rail.x, rail.x + rail.w // 2, rail.right):
            c.box((node - 3, rail.y - 3, 8, 8), self.accent if node <= x else EDGE)
        c.box((x - 2, rail.y - 4, 4, 11), SUN)
        c.box((x - 4, rail.y - 1, 8, 5), WHITE)
        board_text.show(c, (panel.x + 443, panel.bottom - 49, 217, 35), "Click or Esc to skip", MUTED, maximum=19)
