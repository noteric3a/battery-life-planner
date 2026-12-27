"""Small, read-only wiring examples for the Guide and the wide Parts drawer."""

from functools import cache
from itertools import product

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.common.logic import OPERATIONS
from battery_quest.island.gate_display import TRACE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SUN, center
from battery_quest.island.island_parts import pixel_part
from battery_quest.island.island_polarity import PIN_BLUE, PIN_RED
from battery_quest.sandbox.sandbox_circuit import CATALOG


GUIDE = pg.Rect(952, 450, 298, 91)
CAPTIONS = {
    "red": ("Red LED · 330 Ω example", "A faces +. K faces −."),
    "green": ("Green LED · 330 Ω example", "One resistor per LED path."),
    "blue": ("Blue LED · 330 Ω example", "Needs more volts than red."),
    "r220": ("220 Ω · LED example", "Either end can face +."),
    "r330": ("330 Ω · LED example", "Either side of the LED."),
    "r680": ("Parallel · 680 Ω each", "Half the resistance."),
    "r1000": ("Series · 1 kΩ each", "1 kΩ means 1,000 ohms."),
    "switch": ("Switch · Example", "Click it on the board."),
    "button": ("Button + to B1 top +", "Shift-click to hold or let go."),
    "not": ("NOT · Enabled example", "P+ to 5 V · EN to 0 V"),
}
RULES = {
    "AND": "1 only when both are 1.",
    "OR": "1 if at least one is 1.",
    "XOR": "1 when the inputs differ.",
    "NAND": "0 only when both are 1.",
    "NOR": "1 only when both are 0.",
}


def terminal(c, x, y, positive, pin=""):
    """Use round rails and square lamp legs, as in the full polarity guide."""
    color = PIN_RED if positive else PIN_BLUE
    if pin:
        face = pg.Rect(x - 22, y - 15, 44, 30)
        c.box(face, color, WHITE)
        center(c, pin, (x + 9, y), 23)
        x -= 10
    else:
        pg.draw.circle(c.screen, WHITE, (x, y), 14)
        pg.draw.circle(c.screen, color, (x, y), 12)
    c.box((x - 7, y - 2, 14, 4), WHITE)
    if positive:
        c.box((x - 2, y - 7, 4, 14), WHITE)


@cache
def resistor_icon(resistor):
    return pg.transform.scale(pixel_part(resistor), (78, 26))


def led_path(c, key, x, y):
    """Show a protected path with the resistor on either side of the lamp."""
    part = CATALOG[key]
    lamp = part if part.led else CATALOG["red"]
    resistor = part if part.ohms else CATALOG["r330"]
    after = key in ("green", "r330")
    bulb = x + (-44 if after else 44)
    body = x + (76 if after else -76)
    c.box((x - 128, y - 2, 256, 4), GOLD)
    for sprite, cx in ((resistor_icon(resistor), body), (pixel_part(lamp, (1,), 2), bulb)):
        c.screen.blit(sprite, sprite.get_rect(center=(cx, y)))
    terminal(c, x - 128, y, True)
    terminal(c, x + 128, y, False)
    terminal(c, bulb - 40, y, True, "A")
    terminal(c, bulb + 40, y, False, "K")


def resistor_pair(c, part, x, y, parallel):
    """Two identical resistors. Only parallel branches share both ends."""
    sprite = pixel_part(part)
    if parallel:
        c.box((x - 139, y - 2, 28, 4), FOAM)
        c.box((x - 19, y - 2, 28, 4), FOAM)
        pg.draw.rect(c.screen, FOAM, (x - 112, y - 12, 96, 24), 4)
        positions = ((x - 64, y - 10), (x - 64, y + 10))
        total = f"{part.ohms / 2:g} Ω"
    else:
        c.box((x - 139, y - 2, 148, 4), FOAM)
        positions = ((x - 96, y), (x - 32, y))
        total = f"{2 * part.ohms / 1000:g} kΩ"
    for pos in positions:
        c.screen.blit(sprite, sprite.get_rect(center=pos))
    center(c, "=", (x + 34, y), 28)
    center(c, total, (x + 96, y), 26, MINT)


def mark_case(c, left, y, width, index, age):
    """Scan each example once. The underlying digits never roll or disappear."""
    phase = age / .75 - index
    if 0 <= phase < 1:
        c.box((left + 1, y - 20, width - 2, 40), "#21435b")
        c.box((left + 1, y + 17, round((width - 2) * phase), 3), MINT)


def controls(c, x, y, button, age):
    """Compare both physical states without operating an installed part."""
    for i, left in enumerate((x - 144, x + 2)):
        mark_case(c, left, y, 144, i, age)
        if button:
            cap = pixel_part(CATALOG["button"], (i,), 2)
            c.screen.blit(cap, cap.get_rect(center=(left + 22, y)))
            center(c, ("Up", "Down")[i], (left + 75, y), 21)
            center(c, i, (left + 123, y), 20, TRACE[i], True)
        else:
            a, b = (left + 12, y + 7), (left + 55, y + 7)
            end = (left + 46, y - 11) if not i else b
            pg.draw.line(c.screen, MINT if i else WHITE, a, end, 5)
            for point in (a, b):
                pg.draw.circle(c.screen, GOLD, point, 6)
            center(c, ("Open", "Closed")[i], (left + 102, y), 21, MINT if i else WHITE)


def gate_cases(op):
    """Read every powered input combination using the same logic as the board."""
    for bits in product((0, 1), repeat=1 if op == "NOT" else 2):
        yield bits, int(OPERATIONS[op](bits))


def gate(c, op, x, y, age):
    """Keep all cases visible together, including when motion is reduced."""
    single = op == "NOT"
    pitch = 146 if single else 73
    for i, (bits, output) in enumerate(gate_cases(op)):
        left = x - 146 + i * pitch
        mark_case(c, left, y, pitch, i, age)
        if i:
            c.box((left - 1, y - 14, 2, 28), EDGE)
        if single:
            center(c, f"IN {bits[0]}", (left + 27, y), 22)
            center(c, "OUT", (left + 94, y), 20, FOAM)
        else:
            for j, bit in enumerate(bits):
                center(c, bit, (left + 10 + j * 15, y), 23)
        tip = left + (68 if single else 44)
        pg.draw.polygon(c.screen, MINT, ((tip - 9, y - 8), (tip, y), (tip - 9, y + 8)))
        c.box((left + pitch - 27, y - 14, 24, 28), TRACE[output])
        center(c, output, (left + pitch - 15, y), 24, INK)


def draw(c, key, area=GUIDE, *, status=None):
    """Stack the example in Guide or lay it beside the same two lines in Wide."""
    part = CATALOG[key]
    if part.op in RULES:
        title, note = f"{part.op} · Powered example", RULES[part.op]
    else:
        title, note = CAPTIONS[key]
    if status and key == "button":
        note = "Shift-click on the board."
    if area.w > 500:
        picture = pg.Rect(area.x, area.centery - 21, 292, 42)
        heading = pg.Rect(area.x + 299, area.top, area.w - 299, 22)
        caption = heading.move(0, 22)
    else:
        picture = pg.Rect(area.x, area.centery - 21, area.w, 42)
        heading = pg.Rect(area.x, area.top, area.w, 24)
        caption = heading.move(0, 67)
    board_text.show(c, heading, status or title, SUN, 22, centered=True)
    board_text.show(c, caption, note, WHITE, 22, centered=True)
    c.box(picture, DEEP)
    age = -1 if c.reduced_motion else c.animation_time - c.menu.motion(c, ("part-example", key), 1).start
    if part.op:
        return gate(c, part.op, *picture.center, age)
    if key in ("switch", "button"):
        return controls(c, *picture.center, part.is_button, age)
    if key in ("r680", "r1000"):
        resistor_pair(c, part, *picture.center, key == "r680")
    else:
        led_path(c, key, *picture.center)
    # One reading pass per card. It never changes a value or hides a label.
    if 0 <= age < 1.4:
        left = picture.x + round((picture.w - 36) * age / 1.4)
        c.box((left, picture.bottom - 3, 36, 3), MINT)
