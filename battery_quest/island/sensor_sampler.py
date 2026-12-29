"""A sensor that takes a reading on the rising edge of Backbeat's L output."""

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, center


STOP = 41
SAMPLE = "Sample taken"
REARM = "Sensor ready"
HOLD = "No new sample"


def edge(before, after):
    """Only low to high records a sample; held high does not sample again."""
    if before is None or after is None:
        return None
    if before == after:
        return HOLD
    return SAMPLE if after else REARM


def level(game, row):
    if row is not None and not (game.circuit.short or game.circuit.bare_leds):
        return {"0": 0, "1": 1}.get(row.actual[0])


def readings(game):
    """Look up real results without clocking the circuit or changing observations."""
    now = level(game, game.live)
    pending = game.next_memory
    paused = pending is None or game.editing_clock_board
    after = None if paused else level(game, game.row_for({**game.bits, **pending}))
    # Campaign.update clears the pulse on topology edits and on restore.
    before = (level(game, game.row_for({**game.bits, "Q0": game.tick_from}))
              if game.tick_pulse_at is not None else None)
    return before, now, after, paused


def forecast(now, after, paused):
    if paused:
        return "Clock paused"
    change = edge(now, after)
    return {SAMPLE: "Takes sample", REARM: "Gets ready", HOLD: "No new sample"}.get(change, "No clock signal")


def draw_wide(c, game, area):
    """Fit the sensor result and next action in the board's existing memory strip."""
    before, now, after, paused = readings(game)
    x, y, width, height = area
    half = width // 2
    receipt = edge(before, now)
    c.box(area, SEA)
    c.box((x + half, y + 4, 1, height - 8), EDGE)
    color = GOLD if now == 1 else MINT if now == 0 else FOAM
    c.box((x + 6, y + 3, 34, height - 6), color)
    center(c, f"L {now if now is not None else '?'}", (x + 23, y + height // 2), 17, INK)
    board_text.show(c, (x + 45, y, half - 49, height), f"Last: {receipt}" if receipt else "Sensor", FOAM, 20)
    label = forecast(now, after, paused)
    board_text.show(c, (x + half + 6, y, half - 10, height), f"Tick: {label}", GOLD if paused else FOAM, 20)


def draw(c, area, before, now, after, *, paused=False, age=None, focus=False):
    """Pair the last real reading with a diagram of the next clock edge."""
    area = pg.Rect(area)
    c.box(area, DEEP, GOLD if focus else EDGE)
    receipt = edge(before, now)
    label = forecast(now, after, paused)
    center(c, "SENSOR CLOCK", (area.centerx, area.y + 14), 17, MINT, True)
    if area.h >= 85:
        x, y = area.center
        color = GOLD if label == "Takes sample" else FOAM
        if now is not None and after is not None:
            y0, y1 = y + 10 - now * 17, y + 10 - after * 17
            pg.draw.lines(c.screen, color, False, ((x - 36, y0), (x, y0), (x, y1), (x + 36, y1)), 3)
            if now != after:
                pg.draw.circle(c.screen, color, (x, y1), 4)
        center(c, f"L {now if now is not None else '?'}", (x - 88, y), 20, WHITE)
        center(c, f"L {after if after is not None else '?'}", (x + 88, y), 20, WHITE)
        center(c, "Now", (x - 88, y - 18), 15, FOAM)
        center(c, "After Tick", (x + 88, y - 18), 15, FOAM)
        center(c, "Last Tick", (x - area.w // 4, area.bottom - 38), 15, FOAM)
        center(c, "Next Tick", (x + area.w // 4, area.bottom - 38), 15, FOAM)
        if receipt == SAMPLE and age is not None and 0 <= age < .36:
            size = round(12 + 14 * age / .36)
            pg.draw.rect(c.screen, MINT, pg.Rect(x - 88 - size, y - 12, size * 2, 24), 2)
    left = receipt or (f"L {now if now is not None else '?'}" if area.h < 85 else "—")
    board_text.show(c, (area.x + 6, area.bottom - 24, area.w // 2 - 12, 21), left,
                    MINT if receipt == SAMPLE else FOAM, 20, centered=True)
    following = label if area.h >= 85 else f"Tick: {label}"
    board_text.show(c, (area.centerx + 6, area.bottom - 24, area.w // 2 - 12, 21), following,
                    GOLD if label == "Takes sample" or paused else FOAM, 20, centered=True)
    c.box((area.centerx - 1, area.bottom - 25, 1, 17), EDGE)


def draw_live(c, game, area, *, focus=False):
    before, now, after, paused = readings(game)
    age = (game.time - game.tick_pulse_at
           if not c.reduced_motion and game.tick_pulse_at is not None else None)
    draw(c, area, before, now, after, paused=paused, age=age, focus=focus)
