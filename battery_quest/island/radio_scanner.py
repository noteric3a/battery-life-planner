"""A two-channel receiver controlled by the trainer's protected driver LED."""

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, center


STOP = 42
CHANNELS = ("West", "East")


def channel(game, row):
    """L=0 selects a valid channel only when the solver found a driver path."""
    if row is None or game.circuit.short or game.circuit.bare_leds:
        return None
    return {"0": 0, "1": 1}.get(row.actual[0])


def readings(game):
    """Read the radio twice with the actual circuit, without advancing its clock."""
    now = channel(game, game.live)
    next_bit = game.next_memory
    if next_bit is None or game.editing_clock_board:
        return now, None
    return now, channel(game, game.row_for({**game.bits, **next_bit}))


def retune_age(game, now):
    """Animate only when the last real sample changed the selected channel."""
    if game.c.reduced_motion or game.tick_pulse_at is None or now is None:
        return None
    before = channel(game, game.row_for({**game.bits, "Q0": game.tick_from}))
    if before is not None and before != now:
        return game.time - game.tick_pulse_at


def receiver(c, area, tuned, age=None):
    """Use a filled window and a link to identify the active station by shape."""
    x, y = area.centerx, area.y
    c.box(area, DEEP, EDGE)
    badge = 42 if area.w < 180 else 60
    for j, name in enumerate(CHANNELS):
        selected = tuned == j
        direction = 2 * j - 1
        station = x + direction * min(area.w // 3, (area.w - badge) // 2 - 3)
        edge = x + direction * 18
        color = MINT if selected else EDGE
        c.box((min(station, edge), y + 28, abs(edge - station) + 1, 3), color)
        for distance in (0, 5, 10):
            c.box((station + distance - 6, y + 15 + distance // 5 * 4, 3, 11 - distance // 5 * 4), color)
        c.box((station - badge // 2, y + 34, badge, 19), MINT if selected else SEA, color)
        label = f"{name} {j}" if badge == 60 else name
        center(c, label, (station, y + 43), 16, INK if selected else FOAM)
        if selected and age is not None and 0 <= age < .38:
            pulse = round(station + (edge - station) * age / .38)
            c.box((pulse - 3, y + 26, 7, 7), GOLD)

    c.box((x - 18, y + 22, 36, 22), "#163c5a", FOAM)
    c.box((x - 1, y + 10, 2, 12), FOAM)
    if tuned is None:
        center(c, "?", (x, y + 33), 18, GOLD, True)
    else:
        for dot in (-9, -4, 1, 6):
            c.box((x + dot, y + 34, 2, 5), FOAM)
        c.box((x - 13, y + 26, 9, 4), MINT)


def draw_pair(c, area, now, following, *, age=None):
    """Keep the physical selection and the forecast in distinct panels."""
    x, y, width, height = area
    y += (height - 81) // 2
    gap = 12
    card = (width - gap) // 2
    for j, (title, selection) in enumerate((("Now", now), ("After Tick", following))):
        left = x + j * (card + gap)
        center(c, title, (left + card // 2, y + 10), 16, MINT if j == 0 else FOAM, True)
        receiver(c, pg.Rect(left, y + 23, card, 58), selection, age if j == 0 else None)


def draw_wide(c, game, area):
    """Leave room for the breadboard by using the existing memory status bar."""
    now, following = readings(game)
    name = CHANNELS[now] if now is not None else "No selection"
    if following is None:
        forecast = "Clock paused" if game.next_memory is None or game.editing_clock_board else "Next unknown"
    else:
        forecast = f"Holds {name}" if following == now else f"Tick to {CHANNELS[following]}"
    age = retune_age(game, now)
    x, y, width, height = area
    half = width // 2
    c.box(area, SEA)
    c.box((x + half, y + 4, 1, height - 8), EDGE)
    current = f"Now {name}" if now is not None else name
    tint = GOLD if now is None or age is not None and 0 <= age < .38 else MINT
    c.box((x + 8, y + 8, 22, 12), DEEP, tint)
    c.box((x + 19, y + 4, 2, 4), tint)
    if now is not None:
        c.box((x + 12 + 9 * now, y + 12, 5, 4), tint)
    board_text.show(c, (x + 36, y, half - 40, height), current, tint, 21)
    board_text.show(c, (x + half + 4, y, half - 8, height), forecast,
                    FOAM if following is not None else GOLD, 21)


def draw_live(c, game, area, *, focus=False):
    """Show the channels alongside the live trainer without inventing a value on missing wiring."""
    now, following = readings(game)
    if area.h >= 81:
        draw_pair(c, area, now, following, age=retune_age(game, now))
    else:
        receiver(c, area, now, retune_age(game, now))
    if focus:
        pg.draw.rect(c.screen, GOLD, area, 2)
