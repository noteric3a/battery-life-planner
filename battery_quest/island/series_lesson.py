"""Read the voltage and current of the existing series-resistor example."""

import pygame as pg

from battery_quest.common.console import INK, MINT, TILE, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SUN, center
from battery_quest.island.island_branches import series_reading


RESISTORS = "#8ce9d4"
LAMP = "#ffc185"
VOLTAGES = pg.Rect(600, 333, 497, 28)
COMPARISON = pg.Rect(791, 445, 312, 109)
CURRENT_ROWS = tuple(pg.Rect(800, COMPARISON.top + 29 + 37 * i, 294, 30) for i in range(2))


def resistances(level):
    return tuple(module.ohms for module in level.modules if module.ohms)


def draw(c, demo):
    """Show the fixed voltage split and compare both currents on one scale."""
    base, extra = resistances(demo.level)
    led = next(module for module in demo.level.modules if module.led)
    total = base + extra if demo.alternate else base
    drop, first = series_reading(led, base)
    _, second = series_reading(led, base + extra)
    forward = led.profile.forward_v
    supply = drop + forward

    center(c, f"{supply:g} V supply", (VOLTAGES.centerx, 321), 17, WHITE)
    c.box(VOLTAGES.inflate(6, 6), DEEP, EDGE)
    split = VOLTAGES.x + round(VOLTAGES.w * drop / supply)
    resistor_drop = pg.Rect(VOLTAGES.x, VOLTAGES.y, split - VOLTAGES.x, VOLTAGES.h)
    lamp_drop = pg.Rect(split, VOLTAGES.y, VOLTAGES.right - split, VOLTAGES.h)
    for part, label, color in (
        (resistor_drop, f"Resistors {drop:g} V", RESISTORS),
        (lamp_drop, f"LED {forward:g} V", LAMP),
    ):
        c.box(part, color)
        c.box((part.x, part.y, part.w, 2), "#fff4d6")
        center(c, label, part.center, 18, INK)

    center(c, "Resistor volts ÷ ohms", (684, 451), 16, FOAM)
    center(c, f"{drop:g} V ÷ {total} Ω", (684, 474), 20, SUN)
    c.box(COMPARISON, "#122c40", EDGE)
    center(c, f"Emitter drive · Aim {second:.2f} mA", (COMPARISON.centerx, 460), 18, WHITE)
    selected = int(demo.alternate)
    slide = c.menu.motion(c, (demo, "series-current"), selected, .22)
    position = slide.value(c.animation_time)
    travel = slide.target - slide.origin
    progress = (position - slide.origin) / travel if travel else 1
    readings = ((base, first, "Above target", LAMP), (base + extra, second, "On target", MINT))
    for i, ((ohms, current, status, color), row) in enumerate(zip(readings, CURRENT_ROWS, strict=True)):
        active = i == selected
        c.box(row, TILE if active else DEEP, FOAM if active else EDGE)
        label_y = row.top + 11
        center(c, f"{ohms} Ω", (850, label_y), 17, WHITE)
        center(c, f"{round(current, 2):g} mA", (929, label_y), 18, WHITE)
        center(c, status, (1030, label_y), 17, color)
        track = pg.Rect(row.x + 25, row.bottom - 7, 255, 5)
        c.box(track, DEEP, EDGE)
        fill = pg.Rect(track.x, track.y, round(track.w * current / first), track.h)
        c.box(fill, color)
        if active and progress < 1:
            width = min(10, fill.w)
            shine = fill.x + round((fill.w - width) * progress)
            c.box((shine, fill.y + 1, width, fill.h - 2), "#e5fff0")
    x, y = 809 - round(5 * abs(selected - position)), 489 + 37 * selected
    pg.draw.polygon(c.screen, SUN, ((x, y - 6), (x + 9, y), (x, y + 6)))
