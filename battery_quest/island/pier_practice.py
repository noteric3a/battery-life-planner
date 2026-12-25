"""Hands-on controls and short mechanical movements in the first seven lessons."""

import pygame as pg

from battery_quest.common.button_art import letters
from battery_quest.common.console import GOLD, INK, MINT, WHITE, font
from battery_quest.common.wiring import hole
from battery_quest.island import lesson_zoom
from battery_quest.island.island_art import DEEP, FOAM, SUN
from battery_quest.island.island_pulse import CYAN, pulse


ACTION = pg.Rect(592, 496, 183, 44)
SWITCHES = {
    3: (pg.Rect(704, 367, 108, 56),),
    4: (pg.Rect(704, 339, 108, 56), pg.Rect(704, 408, 108, 56)),
}
STEPS = {pg.K_LEFT: (-1, 0), pg.K_RIGHT: (1, 0), pg.K_UP: (0, -1), pg.K_DOWN: (0, 1)}
COLUMNS = range(2, 9)


def point(column, row):
    """The center groove is insulating plastic, never a selectable socket."""
    return 860 + (column - 2) * 35, 342 + row * 19 + (27 if row >= 5 else 0)


def key(c, demo, key, index, repeat):
    """Respond to a second action even before the new page has painted its targets."""
    n = demo.index
    if n == 0 and key in STEPS:
        _, _, column, row = demo.contact
        dx, dy = STEPS[key]
        col = max(COLUMNS.start, min(COLUMNS.stop - 1, column + dx))
        row = max(0, min(9, row + dy))
        if not repeat or (col, row) != demo.contact[2:]:
            demo.trace_hole(hole(0, col, row))
            c.press(lesson_zoom.point(demo, point(col, row)))
    elif not repeat:
        if key == pg.K_SPACE:
            index = 0
        if index is None:
            return
        if n in SWITCHES:
            if 0 <= index < len(SWITCHES[n]):
                c.press(lesson_zoom.point(demo, SWITCHES[n][index].center))
                demo.toggle_path(index)
        elif index == 0:
            c.press(lesson_zoom.point(demo, ACTION.center))
            if n == 0:
                demo.bridge_gap()
            else:
                demo.toggle()


def shortcuts(c, demo):
    """Keep controls in a fixed strip between the diagram and the page buttons."""
    options = []
    if demo.index == 0:
        options.append(("ARROWS", "Pick a hole"))
    if demo.index == 4:
        options.extend((("1", "Red switch"), ("2", "Green switch")))
    else:
        verb = ("Bridge", "Flip LED", "Resistor", "Switch", "", "Resistor", "Path")[demo.index]
        if demo.index == 0 and demo.alternate:
            verb = "Remove"
        options.append(("SPACE", verb))
    large = demo.controls is lesson_zoom.LARGE
    options.append(("BACKSPACE", "Back") if demo.step else ("ESC", "Zoom out" if large else "Skip"))
    options.append(("ENTER", "Build" if demo.step == demo.last_step else "Next"))
    if large:
        lesson_zoom.shortcuts(c, demo, options)
    else:
        key_strip(c, options)


def key_strip(c, options, x=848, y=597):
    """Align real actions and their keyboard equivalents under the example."""
    keys = [(letters(k, INK, False, 1, 1), label, GOLD if k == "ENTER" else FOAM) for k, label in options]
    widths = [im.get_width() + 18 + font(14).size(label)[0] for im, label, _ in keys]
    x -= (sum(widths) + 16 * (len(keys) - 1)) // 2
    for (image, label, color), width in zip(keys, widths, strict=True):
        rect = image.get_rect(midleft=(x + 5, y))
        c.box(rect.inflate(10, 4), color)
        c.screen.blit(image, rect)
        c.text(label, rect.right + 12, y - 9, 14, WHITE)
        x += width + 16


def position(c, demo, item, target, duration=.26):
    """Each moving part reverses from its current pose, independently of the others."""
    return c.menu.motion(c, (demo, item), float(target), duration).value(c.animation_time)


def bridge(c, demo):
    """Seat the jumper in its own column, even after the player moves to a neighbor."""
    for col in COLUMNS:
        extent = position(c, demo, col, demo.bridge_column == col)
        if extent <= 0:
            continue
        x, top = point(col, 4)
        bottom = point(col, 5)[1]
        tip = top + round((bottom - top) * extent)
        for width, color in ((10, INK), (6, "#b93923")):
            pg.draw.line(c.screen, color, (x, top), (x, tip), width)
        c.box((x - 1, top, 2, tip - top), "#f58a46")
        for y in (top, tip):
            pg.draw.circle(c.screen, INK, (x, y), 7)
            pg.draw.circle(c.screen, "#eb6b3c", (x, y), 5)
            c.box((x - 2, y - 3, 4, 2), "#ffdb89")


def trace(c, col, row, start, end, phase):
    """Light the clip outward from the actual choice. Stop at an unbridged gap."""
    origin = point(col, row)
    for edge in (start, end):
        distance = abs(edge[1] - origin[1])
        if distance:
            pulse(c.screen, (origin, edge), phase * 470 / distance, CYAN, steady=c.reduced_motion, radius=5)
    # A hollow selection leaves both the hole and a seated tip readable.
    radius = 11 if c.reduced_motion else 11 + max(0, 4 - int(phase * 52))
    pg.draw.circle(c.screen, "#a5520e", origin, radius, 3)
    pg.draw.circle(c.screen, GOLD, origin, radius - 2, 2)


def lever(c, demo, lane, opened):
    """Swing the hinged contact. The current and lamp already reflect the action."""
    amount = position(c, demo, ("switch", lane), opened)
    c.box((717, lane - 3, 82, 7), DEEP)
    tip = 799 - round(6 * amount * amount), lane - round(32 * amount)
    ink = SUN if opened else MINT
    pg.draw.line(c.screen, ink, (717, lane), tip, 5)
    pg.draw.circle(c.screen, ink, tip, 4)
    for x in (717, 799):
        pg.draw.circle(c.screen, FOAM, (x, lane), 6)
        pg.draw.circle(c.screen, INK, (x, lane), 3)


def contact_glint(c, demo, area):
    """A pair of copper corner marks settle around the newly changed component."""
    slide = c.menu.motion(c, (demo, "fitted"), int(demo.alternate), .32)
    if c.reduced_motion or slide.origin == slide.target:
        return
    phase = (c.animation_time - slide.start) / slide.duration
    if not 0 <= phase < 1:
        return
    pad = round(18 * (1 - phase) ** 2)
    rect = pg.Rect(area).inflate(pad, pad)
    for x, y, dx, dy in ((rect.left, rect.top, 1, 1), (rect.right, rect.bottom, -1, -1)):
        pg.draw.lines(c.screen, GOLD if phase < .55 else MINT, False,
                      ((x + 10 * dx, y), (x, y), (x, y + 9 * dy)), 3)
