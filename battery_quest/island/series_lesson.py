"""Read the voltage and current of the existing series-resistor example."""

import pygame as pg

from battery_quest.common.console import INK, MINT, TILE, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SUN, center
from battery_quest.island.island_branches import series_reading


RESISTORS = "#8ce9d4"
LAMP = "#ffc185"
VOLTAGES = pg.Rect(600, 333, 497, 28)
COMPARISON = pg.Rect(791, 445, 312, 109)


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
    for i, (ohms, current) in enumerate(((base, first), (base + extra, second))):
        row = pg.Rect(800, 474 + 37 * i, 294, 30)
        active = i == selected
        color = MINT if active else "#83a5bf"
        c.box(row, "#154a47" if active else DEEP, color if active else EDGE)
        center(c, f"{ohms} Ω", (855, row.centery), 17, WHITE)
        center(c, f"{round(current, 2):g} mA", (1043, row.centery), 19, WHITE)
        track = pg.Rect(887, row.centery - 4, 105, 8)
        c.box(track, TILE)
        fill = pg.Rect(track.x, track.y, round(track.w * current / first), track.h)
        c.box(fill, color)
        if active and progress < 1:
            width = min(10, fill.w)
            shine = fill.x + round((fill.w - width) * progress)
            c.box((shine, fill.y + 1, width, fill.h - 2), "#e5fff0")
    x, y = 809 - round(5 * abs(selected - position)), 489 + 37 * selected
    pg.draw.polygon(c.screen, SUN, ((x, y - 6), (x + 9, y), (x, y + 6)))
