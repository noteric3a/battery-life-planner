"""Pixel flames for powered LEDs on the breadboard and in live demonstrations."""

from functools import cache

import pygame as pg

PALETTES = {
    "led": ("#d94729", "#ff942e", "#ffce58", "#fff5c0"),
    "green_led": ("#0b9656", "#35db65", "#a9ff87", "#efffd6"),
    "blue_led": ("#345fe6", "#299cfa", "#86eaff", "#e8fbff"),
    "yellow_led": ("#ce751a", "#fcb526", "#ffe464", "#fff6ba"),
    "white_led": ("#819ab6", "#bbdbef", "#e1f4ff", "#ffffff"),
    "ir_led": ("#7143b8", "#b273ed", "#e3b7ff", "#fff1ff"),
}
# Tip height and sway are staggered so successive frames flicker without blinking out.
POSES = ((5, -2), (4, -1), (6, 1), (5, 3), (7, 2), (6, 1), (4, -1), (7, -3))
ORIGIN = (12, 25)


@cache
def flame_frame(art, frame, scale):
    """Build a small transparent sprite with a hot center and rising embers."""
    edge, middle, bright, hot = PALETTES[art]
    peak, sway = (6, 0) if frame is None else POSES[frame % len(POSES)]
    sprite = pg.Surface((24, 30), pg.SRCALPHA)
    glow = pg.Color(middle)[:3]
    pg.draw.ellipse(sprite, (*glow, 48), (1, 14, 22, 16))
    pg.draw.ellipse(sprite, (*glow, 82), (4, 16, 16, 12))

    pg.draw.polygon(sprite, edge, (
        (5, 22), (4, 18), (6, 12), (9, 16), (9, 12), (12 + sway, peak),
        (12 + sway, peak + 5), (15, 14), (16, 17), (19, 13), (20, 19),
        (18, 23), (15, 25), (8, 25),
    ))
    pg.draw.polygon(sprite, middle, (
        (6, 21), (7, 16), (9, 19), (10, 14), (12 + sway, peak + 3),
        (12 + sway, peak + 7), (15, 16), (16, 20), (18, 17), (18, 21),
        (15, 24), (9, 24),
    ))
    pg.draw.polygon(sprite, bright, (
        (8, 22), (10, 18), (12 + sway // 2, peak + 8), (13 + sway // 2, 17),
        (16, 21), (15, 24), (10, 24),
    ))
    pg.draw.polygon(sprite, hot, ((10, 23), (12, 18), (14, 22), (13, 24), (11, 24)))

    if frame is not None:
        for i, dx in enumerate((-6, 4, -1)):
            age = (frame + i * 7) % 24
            if age < 13:
                x = ORIGIN[0] + dx + age // 6 * (-1 if dx < 0 else 1)
                y = 16 - age
                size = 2 if age < 5 else 1
                sprite.fill((*pg.Color(bright)[:3], 240 - age * 14), (x, y, size, size))
    return pg.transform.scale_by(sprite, scale) if scale != 1 else sprite


def draw_led_flame(screen, origin, art, time, *, scale=2):
    """Paint above a lit emitter. A missing clock selects a still flame."""
    x, y = origin
    frame = None if time is None else int(time * 12 + x / 13 + y / 17) % 24
    sprite = flame_frame(art if art in PALETTES else "led", frame, scale)
    screen.blit(sprite, (x - ORIGIN[0] * scale, y - ORIGIN[1] * scale))
