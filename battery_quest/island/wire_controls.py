"""Show the two physical ends in a fixed order during a one-wire repair."""

from functools import partial

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE, font
from battery_quest.common.wiring import strip
from battery_quest.island import island_board as board
from battery_quest.island.island_art import EDGE, FOAM, SEA, center


OTHER_END = pg.Rect(185, 624, 139, 38)
FIND_MOVE = pg.Rect(603, 624, 119, 38)
SOCKETS = (pg.Rect(329, 623, 132, 40), pg.Rect(466, 623, 132, 40))


def local_pin(pins, h):
    """Prefer a pin at the pointer over other contacts sharing the strip or net."""
    if not 0 <= h[3] <= 9:
        return None
    local = [pin for pin, socket in pins.items() if strip(socket) == strip(h)]
    if not local:
        return None
    direct = next((pin for pin in local if pins[pin] == h), None)
    return direct or (local[0] if len(local) == 1 else f"{local[0]} +{len(local) - 1}")


def contact_label(pins, h):
    """Name the actual terminal, or the local strip when pointing at a spare hole."""
    address = board.address(h)
    label = local_pin(pins, h)
    return f"{label}  ({address})" if label else address


def move_label(pins, wire, end):
    """The matching Find key above shows the full address. Leave room for the arrow."""
    pin = local_pin(pins, end)
    other = wire[1] if end == wire[0] else wire[0]
    if pin and pin != local_pin(pins, other):
        return "Move " + (f"pin {pin}" if pin.isdecimal() else pin)
    _, _, location = board.address(end).partition(" / ")
    return f"Move B{end[1] + 1} {location}"


def wrong_end_note(g):
    name = local_pin(g.pins, g.moving_end) or board.address(g.moving_end)
    if name.isdecimal():
        name = f"pin {name}"
    lift = local_pin(g.pins, g.start) or board.address(g.start)
    return f"Keep {name} attached. Press X to lift {lift} instead."


def destination_name(g, target):
    if target == g.pins.get("Z"):
        return "Z"
    if target[3] in board.RAIL_PADS:
        return g.wiring_circuit.rail_label(target)
    return next((pin for pin, h in g.pins.items() if h == target), board.address(target))


def aim_note(g):
    target = g.move_destination
    label = "Z (−5 V)" if target == g.pins.get("Z") else destination_name(g, target)
    if g.c.keyboard_contact == target:
        return f"At {label} on B{target[1] + 1}. Enter connects the gold end. Esc keeps the wire."
    return f"Press J to aim at {label} on B{target[1] + 1}, then Enter to connect the gold end."


def moving(g):
    """Keep the labels still while the square and ring follow the player's choice."""
    c, wire = g.c, g.moving_wire
    index = wire.index(g.moving_end)
    slide = c.menu.motion(c, ("lift", wire), index, .22)
    change = abs(index - slide.value(c.animation_time))
    for i, (rect, h) in enumerate(zip(SOCKETS, wire, strict=True)):
        active = index == i
        ink = GOLD if active else FOAM
        c.box(rect, SEA, ink if active else EDGE)
        label = contact_label(g.pins, h)
        if font(14).size(label)[0] > rect.w - 6:
            label = board.address(h)
        name = "Moving" if active else "Stays"
        if c.small_window:
            board_text.show(c, (rect.x + 26, rect.y + 1, 101, 18), name, ink, 18, centered=True)
            board_text.show(c, (rect.x + 2, rect.y + 20, 128, 18), label, WHITE, 18, centered=True)
        else:
            center(c, name, (rect.centerx, rect.y + 10), 14, ink)
            center(c, label, (rect.centerx, rect.y + 28), 14, WHITE)
        # Lift and seat in separate lanes. No frame travels across a pin name.
        x, y = rect.x + 15, rect.y + 10
        if active:
            y += round(3 * change)
            for size, color in ((16, INK), (12, GOLD)):
                box = pg.Rect(0, 0, size, size)
                box.center = x, y
                pg.draw.rect(c.screen, color, box, 3)
            if change:
                c.box((rect.x, rect.y, max(1, round(rect.w * (1 - change))), 2), WHITE)
        else:
            y += 3 - round(3 * change)
            pg.draw.circle(c.screen, INK, (x, y), 8, 4)
            pg.draw.circle(c.screen, "#55c4ff", (x, y), 6, 3)

    switch = partial(g.other_end, wire, g.start)
    fill, ink = (GOLD, INK) if g.wrong_supply_end else (TILE, WHITE)
    c.button(OTHER_END, "Other end [X]", switch, fill, ink)
    if target := g.move_destination:
        name = destination_name(g, target)
        find = partial(g.find_move_socket, wire, g.start, target)
        c.button(FIND_MOVE, f"Aim {name} [J]", find, MINT, INK)
    else:
        center(c, "Esc cancels", FIND_MOVE.center, 15, FOAM)
