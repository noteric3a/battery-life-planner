"""Task progress, playback and finish choices for a Signal Island circuit check."""

import pygame as pg

from battery_quest.common.console import INK, MINT, MUTED, TILE, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, stars, wrap
from battery_quest.island.island_board import draw_board
from battery_quest.island.island_meter import volts
from battery_quest.island.island_parts import draw_live_part
from battery_quest.island.island_pulse import CYAN, PURPLE, YELLOW, spark

CHECKLIST = pg.Rect(473, 75, 450, 73)


def trial_label(g, pattern):
    """Name the switch or input settings the player controls for this task."""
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
    """Show construction, tests and readings in the order needed to win."""
    checks = tuple(trial_label(g, pattern) for pattern, _ in g.trials)
    readings = tuple(probe.label for probe in g.probes[1:])
    if not (checks or readings):
        return (), 0
    safe = not g.circuit.error and not g.circuit.bare_leds
    done = 1 + min(g.stage, len(checks)) + g.measured if safe else 0
    return ("Build circuit", *checks, *readings), done


def draw_checklist(g, labels, done):
    """Draw the whole list with completed boxes and a highlighted next task."""
    c, box = g.c, CHECKLIST
    c.box(box, SEA, EDGE)
    c.text("TASK CHECKLIST", box.x + 12, box.y + 7, 14, MINT, True)
    center(c, f"{done} / {len(labels)} done", (box.right - 64, box.y + 15), 14, FOAM)
    columns = (len(labels) + 1) // 2
    width = (box.width - 20) // columns
    for i, label in enumerate(labels):
        x = box.x + 9 + i % columns * width
        y = box.y + 25 + i // columns * 22
        complete, current = i < done, i == done
        color = MINT if complete else SUN if current else MUTED
        if current:
            c.box((x, y, width - 5, 20), DEEP, EDGE)
        c.box((x + 6, y + 5, 11, 11), SEA, color)
        if complete:
            pg.draw.lines(c.screen, MINT, False, ((x + 8, y + 10), (x + 10, y + 12), (x + 15, y + 7)), 2)
        c.text(label, x + 24, y + 2, 14, color, width=width - 31)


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
    labels, done = task_list(g)
    width = CHECKLIST.left - 26 if labels else 905
    c.box((18, 75, width, 73), SEA, EDGE)
    amp = bool(g.flow.output)
    label = "Following signals" if g.bits or amp else "Tracing current"
    c.text(label, 38, 85, 17, WHITE)
    center(c, f"{int(progress * 100)}%", (width - 37, 96), 17, SUN)
    c.box((38, 119, width - 40, 10), DEEP)
    c.box((38, 119, int((width - 40) * progress), 10), MINT)
    if labels:
        draw_checklist(g, labels, done)
    draw_board(g, ())

    c.box((18, 624, 905, 139), SEA, EDGE)
    c.screen.blit(spark(YELLOW), (30, 642))
    c.text("Current or logic 1" if g.bits else "Input divider" if amp else "Current", 80, 649, 18, SUN)
    if g.bits:
        c.screen.blit(spark(CYAN), (294, 642))
        c.text("Logic 0", 344, 649, 18, FOAM)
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
        probe = g.probes[g.probe_index]
        center(c, probe.label, (1101, 441), 17, FOAM)
        value = round(volts(g.reading, g.sample_time), 2) if g.reading is not None else None
        center(c, "— V" if value is None else f"{value or 0:.2f} V", (1101, 488), 22, MINT)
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
