"""Shared slow-motion markers for the breadboard and its teaching diagrams."""

from bisect import bisect_left
from functools import cache, lru_cache
from itertools import accumulate, pairwise
from math import dist

import pygame as pg

YELLOW, CYAN, PURPLE = "#ffce29", "#40e9ff", "#ce8aff"
OUTLINE = {YELLOW: "#924808", CYAN: "#075383", PURPLE: "#59238c"}
CLOCK_RISE = "#75efc3"
CLOCK_CAPTURE = 0.45


def draw_strip_flow(game, point):
    """Light the clip between directly connected pins without drawing a fake jumper."""
    flow = game.flow
    for segment, stage in flow.strips.items():
        start, end = segment
        if start[1] != game.page:
            continue
        phase = flow.wire_progress(game.flow_phase, stage)
        if phase < 0:
            continue
        color = PURPLE if segment in flow.output else CYAN if segment in flow.low else YELLOW
        path = point(start), point(end)
        head = pg.Vector2(path[0]).lerp(path[1], min(1, phase))
        pg.draw.line(game.c.screen, OUTLINE[color], path[0], head, 6)
        pg.draw.line(game.c.screen, color, path[0], head, 3)
        pulse(game.c.screen, path, phase, color, steady=game.c.reduced_motion)


def clock_wave(screen, box, age=None):
    """Show one clock cycle per Tick. Only the rising edge samples the inputs."""
    left, top, width, height = box
    rise, fall = left + width // 4, left + 3 * width // 4
    bottom = top + height
    points = [
        (left, bottom),
        (rise, bottom),
        (rise, top),
        (fall, top),
        (fall, bottom),
        (left + width, bottom),
    ]
    active = age is not None and 0 <= age < 1
    # The arrow stays visible between ticks and with reduced motion enabled.
    pg.draw.lines(screen, "#548198", False, points, 3)
    pg.draw.line(screen, CLOCK_RISE, points[1], points[2], 3)
    pg.draw.polygon(screen, CLOCK_RISE, [(rise, top - 4), (rise - 6, top + 4), (rise + 6, top + 4)])
    if not active:
        return
    # Start on the sampling edge. The trip back to low is only a visual reset.
    for i, (start, end, color) in enumerate(
        ((0, 0.17, YELLOW), (0.17, 0.60, YELLOW), (0.60, 0.76, CYAN), (0.76, 1, CYAN)), 1
    ):
        a, b = points[i : i + 2]
        head = pg.Vector2(a).lerp(b, min(1, (age - start) / (end - start)))
        pg.draw.line(screen, CLOCK_RISE if i == 1 else color, a, head, 3)
        if age < end:
            image = spark(color, 5 if width > 60 else 4)
            screen.blit(image, image.get_rect(center=head))
            break


@lru_cache(maxsize=512)
def arc_lengths(path):
    """Accumulate distance at each bend so charge moves uniformly along a path."""
    return tuple(accumulate((dist(a, b) for a, b in pairwise(path)), initial=0))


def along(path, lengths, distance):
    """Locate a point by distance so bends and resistor symbols don't change speed."""
    if distance <= 0:
        return 0, path[0]
    i = bisect_left(lengths, distance)
    f = (distance - lengths[i - 1]) / (lengths[i] - lengths[i - 1])
    pos = pg.Vector2(path[i - 1]).lerp(path[i], f)
    return i, (round(pos.x), round(pos.y))


@cache
def spark(color, radius=10):
    """Build a translucent glow around a charge of the requested color."""
    image = pg.Surface((39, 39), pg.SRCALPHA)
    rgb = pg.Color(color)[:3]
    for scale, alpha in ((1.9, 45), (1.5, 90), (1.2, 155)):
        pg.draw.circle(image, (*rgb, alpha), (19, 19), round(scale * radius))
    for r, ink in ((radius, OUTLINE[color]), (radius - 2, color), (radius // 2, "white")):
        pg.draw.circle(image, ink, (19, 19), r)
    return image


def resistor_body(x, y, half_width=38, *, vertical=False):
    """Locate the resistor body along its current path."""
    if vertical:
        return (x, y - half_width), (x, y + half_width)
    return (x - half_width, y), (x + half_width, y)


def _heat(screen, trace, fraction, fade, color):
    """Sweep a copper zigzag along the part, leaving a few rising pixels of heat."""
    a, b = trace[0], trace[-1]
    sprite = len(trace) == 2
    if sprite:
        # A physical resistor has a straight body. Schematics already have a zigzag.
        side = pg.Vector2(6, 0) if a[0] == b[0] else pg.Vector2(0, 6)
        zigzag = [tuple(pg.Vector2(a).lerp(b, k / 8) + (-1) ** k * side) for k in range(1, 8)]
        trace = (a, *zigzag, b)
    lengths = arc_lengths(trace)
    i, head = along(trace, lengths, lengths[-1] * fraction)
    left, top = min(a[0], b[0]) - 18, min(a[1], b[1]) - 30
    layer = pg.Surface((abs(b[0] - a[0]) + 36, abs(b[1] - a[1]) + 60), pg.SRCALPHA)
    line = [(round(x - left), round(y - top)) for x, y in (*trace[:i], head)]
    if len(line) > 1:
        for width, ink in ((11, (255, 122, 25, 66)), (5, "#bd4214"), (3, "#ff9629"), (1, "#fff3a0")):
            pg.draw.lines(layer, ink, False, line, width)
    if fraction < 1:
        pg.draw.circle(layer, color, line[-1], 6)
        pg.draw.circle(layer, "white", line[-1], 3)
    # Stagger the wisps as the wave reaches each section. Keep diagram labels clear.
    for k in range(3):
        age = fraction - (k + 1) / 4 + fade
        if age <= 0:
            continue
        x, y = pg.Vector2(a).lerp(b, (k + 1) / 4)
        x = round(x - left)
        y = round(y - top - age * 7)
        if a[0] == b[0]:
            x -= 16
        else:
            # Sprites have space above. Horizontal symbols have value labels there.
            y += -11 if sprite else 28
        for j in range(3):
            dx = 2 if (j + k + int(age * 5)) % 2 else 0
            layer.fill("#ffab32" if j else "#ff671c", (x + dx, y - 3 * j, 3, 3))
    layer.set_alpha(round(255 * (1 - fade * fade)))
    screen.blit(layer, (left, top))


def pulse(screen, path, phase, color=YELLOW, *, steady=False, radius=7, resistors=(), cooldown=0.18):
    """Trace a path once, or use a still direction marker for reduced motion."""
    if not steady and not 0 <= phase <= 1 + (cooldown if resistors else 0):
        return
    path = tuple(path)
    lengths = arc_lengths(path)
    if not lengths[-1]:
        return
    distance = lengths[-1] * (0.5 if steady else phase)
    # Spans are inclusive vertex indices in travel order. Only the graphic changes,
    # so a spark still reaches the next wire or LED at the circuit's original time.
    if not steady and resistors:
        inside = False
        for start, end in resistors:
            entry, departure = lengths[start] / lengths[-1], lengths[end] / lengths[-1]
            if entry <= phase < departure + cooldown and departure > entry:
                fraction = min(1, (phase - entry) / (departure - entry))
                fade = (phase - departure) / cooldown if phase > departure else 0
                _heat(screen, path[start : end + 1], fraction, fade, color)
                inside |= phase < departure
        if inside or phase > 1:
            return
    i, head = along(path, lengths, distance)
    if steady:
        forward = (pg.Vector2(path[i]) - path[i - 1]).normalize()
        side = pg.Vector2(-forward.y, forward.x)
        for r, ink in ((radius + 2, OUTLINE[color]), (radius, color)):
            base = head - forward * r
            pg.draw.polygon(screen, ink, [head + forward * r, base + side * r, base - side * r])
        return
    for lag, size in ((4.4, 2), (2.9, 3), (1.5, 4)):
        if distance > lag * radius:
            _, pt = along(path, lengths, distance - lag * radius)
            pg.draw.circle(screen, color, pt, size)
            pg.draw.circle(screen, "white", pt, size - 1)
    image = spark(color, radius)
    screen.blit(image, image.get_rect(center=head))
