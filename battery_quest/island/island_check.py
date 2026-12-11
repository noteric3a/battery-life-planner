"""Task progress, playback and finish choices for Signal Island circuit checks."""

from functools import partial

import pygame as pg

from battery_quest.common.console import INK, MINT, MUTED, TILE, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, stars, wrap
from battery_quest.island.island_board import draw_board
from battery_quest.island.island_gauges import instrument, measurement
from battery_quest.island.island_meter import measurement_goal
from battery_quest.island.island_parts import draw_live_part
from battery_quest.island.island_pulse import PURPLE, YELLOW, spark
from battery_quest.island.island_trials import input_action

CHECKLIST = pg.Rect(18, 75, 905, 73)


def trial_label(g, pattern):
    """Name a task by the switch or button settings the player controls."""
    if g.number == 3:
        return "Open switch" if pattern == "1" else "Close switch"
    parts = [
        f"{pin} {'on' if bit == '1' else 'off'}"
        for pin, bit in zip(g.bits, pattern, strict=True)
        if not pin.startswith("Q") and bit != "-"
    ]
    if "Q0" in g.bits:
        parts.append("Tick")
    return "  ·  ".join(parts)


def task_list(g):
    """Use the same ordered observations and readings as the completion check."""
    trials = g.trials
    checks = tuple(trial_label(g, bits) for bits, _ in trials)
    readings = tuple(probe.label for probe in g.probes[1:])
    safe = not g.circuit.error and not g.circuit.bare_leds
    done = 1 + min(g.stage, len(trials)) + g.measured if safe else 0
    return (g.level.goal, *checks, *readings), done


def check_item(g, index):
    """Run the current task's usual check, or show what still needs setting up."""
    _, done = task_list(g)
    if g.mode != "play" or index != done:
        return  # Ignore a second click on a checkbox that was just completed.
    if not index or g.can_record:
        g.check()
    elif g.trial:
        if "Q0" in g.bits and input_action(g.bits, g.trial[0])[0] == "Tick":
            g.tick()
        else:
            g.show_hint("Next task", (g.trial[1],))
    elif g.tips is None:
        g.move_probes()
    else:
        g.show_hint("Next reading", (measurement_goal(g)[0],))


def draw_checkbox(c, rect, complete, current):
    """Mark a verified task, with a brighter outline on the actionable box."""
    color = MINT if complete else SUN if current else MUTED
    pg.draw.rect(c.screen, MINT if complete else DEEP, rect, border_radius=3)
    pg.draw.rect(c.screen, color, rect, 2, border_radius=3)
    if complete:
        x, y = rect.topleft
        pg.draw.lines(c.screen, INK, False, ((x + 4, y + 8), (x + 7, y + 12), (x + 13, y + 5)), 2)


def draw_checklist(g, *, status=None):
    """Show the goal as the first task and let players run the highlighted check."""
    c, box = g.c, CHECKLIST
    labels, done = task_list(g)
    interactive = g.mode == "play"
    c.box(box, SEA, EDGE)
    c.text("TASK CHECKLIST", 31, 81, 14, MINT, True)
    c.text(f"{done} / {len(labels)} done", 208, 82, 14, FOAM)
    if status is None and interactive:
        if done < len(labels):
            status = "Click the highlighted box to check it"
        elif len(labels) > 1:
            status = "All checked · Choose Finish level"
        else:
            status = "Goal met · Choose Check circuit"
    if status:
        c.text(status, 525, 82, 14, FOAM, width=383)

    def row(rect, i):
        complete, current = i < done, i == done
        if current and interactive:
            c.box(rect, DEEP, SUN if rect.collidepoint(g.pointer) else EDGE)
            c.targets.append((rect, partial(check_item, g, i)))
        draw_checkbox(c, pg.Rect(rect.x + 5, rect.y + 2, 17, 17), complete, current)
        text = labels[i]
        if not i:
            wrap(c, "Goal · " + text, (rect.x + 29, rect.y + 2, rect.width - 35, rect.height - 3), 16, WHITE, 2)
        else:
            color = MINT if complete else SUN if current else MUTED
            c.text(text, rect.x + 29, rect.y + 2, 14, color, width=rect.width - 34)

    row(pg.Rect(29, 100, 491 if len(labels) > 1 else 884, 44), 0)
    for i in range(1, len(labels)):
        x = 525 + 193 * ((i - 1) % 2)
        y = 100 + 22 * ((i - 1) // 2)
        row(pg.Rect(x, y, 190, 21), i)


def follow_page(flow, phase, current):
    """Follow a jumper across boards at the same instant its spark changes ends."""
    pages = {a[1] for (a, _), stage in flow.strips.items() if stage == int(phase)}
    for (a, b), (source, stage) in flow.wires.items():
        if stage == int(phase):
            dest = b if source == a else a
            pages.add((source if flow.wire_progress(phase, stage) < 0.5 else dest)[1])
    return current if not pages or current in pages else min(pages)


def draw_flow(g):
    """Show the current trace's progress and a way back to circuit editing."""
    c = g.c
    progress = min(1, g.flow_phase / g.flow.stages)
    c.text("Circuit check", 23, 29, 22, SUN, True)
    c.text(g.level.title, 350, 27, 20, WHITE, width=395)
    center(c, f"Board {g.page + 1} / {g.pages}", (851, 40), 17, FOAM)
    amp = bool(g.flow.output)
    label = "Following signals" if g.bits or amp else "Tracing current"
    draw_checklist(g, status=f"{label}   {int(progress * 100)}%")
    c.box((760, 88, 147, 5), DEEP)
    c.box((760, 88, int(147 * progress), 5), MINT)
    draw_board(g, ())

    c.box((18, 624, 905, 139), SEA, EDGE)
    c.screen.blit(spark(YELLOW), (30, 642))
    c.text("Current or logic 1" if g.bits else "Input divider" if amp else "Current", 80, 649, 18, SUN)
    if g.bits:
        c.text("Logic 0 · Still at 0 V", 302, 649, 18, MUTED)
        c.text("     ".join(f"{pin} = {value}" for pin, value in g.bits.items()), 525, 649, 18)
    if amp:
        c.screen.blit(spark(PURPLE), (294, 642))
        c.text("Op-amp output and feedback", 344, 649, 18, PURPLE)
    explanation = "The trace slows things down so you can follow each connection."
    if any(m.ohms for m in g.level.modules):
        explanation = (
            "Orange shows energy turning into heat. The same current enters and leaves the resistor."
        )
    if amp:
        explanation = (
            "The colors show signal paths. The input pins sense voltage and draw no current in this model."
        )
    if g.c.reduced_motion:
        explanation = "Active paths are highlighted while reduced motion is on."
    c.text(explanation, 40, 705, 17, MUTED)

    c.box((940, 16, 322, 621), SEA, EDGE)
    g.portrait(1101, 195)
    center(c, g.guide, (1101, 232), 15, SUN, True)
    lamps = [m for m in g.level.modules if m.led]
    if lamps:
        tip = (
            "Watch the light follow the wires. An LED needs a complete path through a resistor to light up."
        )
        if g.bits:
            tip = "This trace shows your current inputs. An LED can stay off when its signal is 0. I’ll check every input combination."
        for i, m in enumerate(lamps):
            y = 426 + 70 * i
            pin = m.pins[0]
            on = g.is_lit(pin)
            draw_live_part(c, m, (996, y), (on,))
            c.text(f"{m.label}  ·  {pin}", 1041, y - 11, 16)
            center(c, "ON" if on else "OFF", (1219, y), 15, MINT if on else MUTED, True)
    else:
        tip = "A voltmeter reads the difference between its probes. The reading stays fixed while we trace this instant."
        if amp:
            tip = "Pin 3 senses the input. Pin 6 drives the load and feeds back to pin 2. This follower keeps the same voltage."
        # The trace freezes both displays at the instant the player pressed Check.
        instrument(c, (956, 417, 290, 108 if g.number == 5 else 64), *measurement(g))
    wrap(c, tip, (963, 273, 276, 118), 17)
    c.button((940, 649, 322, 48), "Skip animation", g.resolve_check, MINT, INK)
    c.button((940, 712, 322, 51), "Back to wiring", g.stop_check, TILE, WHITE)


def draw_confirmation(g):
    """Ask whether to finish with extra jumpers or keep refining the build."""
    c = g.c
    c.box((307, 203, 666, 378), DEEP)
    c.box((307, 196, 666, 378), SEA, FOAM)
    center(c, "Your circuit works!", (640, 252), 22, MINT, True)
    center(c, "You can do it with fewer wires. Finish now or keep editing?", (640, 310), 17)
    if g.number:
        stars(c, 640, 369, 27, g.rating)
        note = "Extra wires cost half a star." if g.hints < 2 else "You still earn one star for finishing."
    else:
        note = "This is a practice round. You can finish with extra wires."
    center(c, note, (640, 421 if g.number else 383), 17, SUN)
    c.button((350, 478, 260, 50), "Keep editing", g.stop_check)
    c.button((670, 478, 260, 50), "Finish level" if g.number else "Finish tutorial", g.complete, MINT, INK)
