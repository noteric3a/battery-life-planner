"""Name each hand probe's physical contact independently of the meter's difference reading."""

from decimal import Decimal

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, MINT, RED, WHITE, font
from battery_quest.common.wiring import strip
from battery_quest.island import island_board as board
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SUN, center
from battery_quest.island.island_editor import local_pin
from battery_quest.island.island_pinout import trainer_pins
from battery_quest.island.probe_motion import TIP_COLORS
from battery_quest.sandbox.sandbox_circuit import LED_ESTIMATE


def contact_role(circuit, h):
    """Name the pin under a tip or sharing its strip, without borrowing a remote part's label."""
    if strip(h)[0] == "bus":
        return {
            "5 V": "Supply", "0 V": "Ground", "LINK": "Linked rail", "FREE": "Free rail",
            "OPEN": "Missing feed", "!": "Conflict",
        }.get(circuit.rail_label(h), "Rail")
    pin = local_pin(circuit.pins, h)
    if not pin:
        return "Jumper" if circuit.probe(h) else "No local pin"
    if pin not in circuit.pins:
        return f"{pin}  ·  Shared strip"
    part = next(m for m in circuit.parts if pin in m.terminals)
    pad = next(p for p in trainer_pins(part) if p.board == pin)
    if part.enable:
        role = f"NOT {pad.name}"
    elif part.op:
        role = f"{part.op} {pad.kind.lower()}"
    elif part.is_button:
        role = f"Button {pad.kind.lower()}"
    elif part.led:
        role = f"{part.label} {'+' if pin == part.pins[0] else '−'}"
    elif part.ohms:
        role = f"{part.ohms} Ω"
    else:
        role = "Switch"
    return f"{pin}  ·  {role}"


LEADS = (pg.Rect(26, 80, 294, 63), pg.Rect(356, 80, 294, 63))
RESULT = pg.Rect(690, 80, 224, 63)


def badge(c, index, x, y, lifted=False):
    """Repeat the signed handle on the board so its color is optional."""
    tint = (RED, FOAM)[index]
    pg.draw.circle(c.screen, MINT if lifted else tint, (x, y), 14)
    pg.draw.circle(c.screen, TIP_COLORS[index], (x, y), 11)
    c.box((x - 7, y - 2, 14, 4), WHITE)
    if not index:
        c.box((x - 2, y - 7, 4, 14), WHITE)
    c.text(("Red", "Black")[index], x + 20, y - 15, 24, tint)


def draw_retest(g):
    """Keep the saved holes in the same left-to-right order when probes are parked."""
    c = g.c
    center(c, "Last pair", (85, 111), 23, MINT)
    for i, h in enumerate(g.last_pair):
        x = 150 + i * 262
        c.box((x, 80, 250, 63), DEEP, EDGE)
        badge(c, i, x + 22, 98)
        board_text.show(c, (x + 10, 114, 230, 26), board.address(h), WHITE, 24)
    c.button(g.retest_button, "Measure again   [V]", g.retest, FOAM, INK)


def highlight(c, rect, key, color):
    """A glint marks a change. The number never rolls through invented voltages."""
    age = c.animation_time - c.menu.motion(c, ("logic-meter", key), 1).start
    c.box((rect.x + 2, rect.bottom - 4, rect.w - 4, 3), color)
    if not c.reduced_motion and 0 <= age < .32:
        x = rect.x + 2 + round((rect.w - 36) * age / .32)
        c.box((x, rect.bottom - 5, 32, 4), WHITE)


def draw_lead(g, index):
    c, rect = g.c, LEADS[index]
    lifted = g.moving_tip == index
    tint = (RED, FOAM)[index]
    c.box(rect, DEEP, MINT if lifted else EDGE)
    x = rect.left
    badge(c, index, x + 22, 98, lifted)
    if index >= len(g.tips):
        active = index == len(g.tips)
        prompt = "Choose a hole" if active else "Place red first"
        board_text.show(c, (x + 10, 113, 274, 26), prompt, WHITE if active else FOAM, 24)
        if active:
            highlight(c, rect, ("pick", index), GOLD)
        return
    h = g.tips[index]
    if h not in g.tip_labels:
        value = "—" if g.circuit.short else g.circuit.row_voltage(g.live, h)
        g.tip_labels[h] = contact_role(g.circuit, h), value
    role, value = g.tip_labels[h]
    board_text.show(c, (x + 113, 82, 175, 31), value, SUN if value == "FLOAT" else WHITE, 29, centered=True)
    address = board.address(h).replace(" / ", "/")
    role = " ".join(role.split())
    size = board_text.layout(f"{address} {role}", 264, 25, 23, 1)[0]
    width = font(size).size(address)[0]
    rest = min(264 - width, font(size).size(role)[0])
    left = rect.centerx - (width + 14 + rest) // 2
    board_text.show(c, (left, 113, width, 25), address, WHITE, size)
    c.box((left + width + 6, 117, 2, 17), EDGE)
    board_text.show(c, (left + width + 14, 113, rest, 25), role, tint, size)
    highlight(c, rect, (index, h, value, lifted), MINT if lifted else tint)
    return value


def rounded_tips(values, reading):
    """Flag visible rounding differences without using the printed digits to drive the meter."""
    if not all(v and v.endswith(" V") for v in (*values, reading)):
        return False
    red, black, result = (Decimal(v.removeprefix(LED_ESTIMATE).removeprefix("≈ ").removesuffix(" V"))
                          for v in (*values, reading))
    return red - black != result


def draw_meter(g):
    """Show tip voltages relative to ground and their difference from the live circuit."""
    c, reading = g.c, g.manual_reading
    # The Try and Measure again buttons just gave way to these readouts.
    if c.press_point and pg.Rect(18, 75, 905, 73).collidepoint(c.press_point):
        c.press_on_button = True
    floating = reading and reading.startswith("Floating")
    if reading and reading.startswith(LED_ESTIMATE):
        reading = "≈ " + reading.removeprefix(LED_ESTIMATE)
    caption = "Red − Black"
    if reading and not floating and not reading.endswith(" V"):
        board_text.show(c, (34, 81, 626, 60), reading, SUN, 28, rows=2)
        caption, reading = "Check wiring", None
    else:
        values = tuple(draw_lead(g, i) for i in (0, 1))
        c.box((328, 109, 20, 5), WHITE)
        c.box((657, 109, 21, 5), WHITE)
        pg.draw.polygon(c.screen, WHITE, ((672, 100), (684, 111), (672, 122)))
        if reading and g.moving_tip is not None:
            caption = "LAST READING"
        elif floating:
            caption = "No fixed voltage"
        elif rounded_tips(values, reading):
            caption = "Tips rounded"
    c.box(RESULT, "#071f2a", EDGE)
    center(c, caption, (802, 91), 20, SUN if floating else FOAM)
    number = "FLOAT" if floating else reading or "— V"
    pixel = font(28, True).size(number)[0] <= RESULT.w - 12
    color = SUN if floating else MINT if reading else FOAM
    center(c, number, (802, 122), 28 if pixel else 34, color, pixel)
    if reading:
        highlight(c, RESULT, (tuple(g.tips), number, caption), color)
