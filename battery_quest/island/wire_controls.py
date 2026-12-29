"""Show the two physical ends in a fixed order during a one-wire repair."""

from functools import partial

import pygame as pg

from battery_quest.common import board_buttons, board_text
from battery_quest.common.button_art import icon
from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE, font
from battery_quest.common.wiring import LOWER_PLUS, TOP_PLUS, strip
from battery_quest.island import island_board as board
from battery_quest.island.island_art import EDGE, FOAM, SEA, center


OTHER_END = pg.Rect(185, 624, 139, 38)
REMOVE_MARKED = pg.Rect(724, 676, 194, 37)
FIND_MOVE = pg.Rect(603, 624, 119, 38)
SOCKETS = (pg.Rect(329, 623, 132, 40), pg.Rect(466, 623, 132, 40))


def can_offer_trace(g):
    """Offer inspection when the board is free of other wiring actions."""
    c = g.c
    return (bool(getattr(g, "number", 0)) and g.can_reshape and not g.installing
            and not (g.selected or g.alert or g.circuit.short or c.board_drawer_open or c.wire_keys))


def wire_at_socket(g, socket):
    """An exact plug can identify a jumper, even when its electrical net cannot."""
    if socket[1] != g.page or not can_offer_trace(g):
        return None
    attached = [wire for wire in g.wires if socket in wire]
    if len(attached) == 1:
        return attached[0]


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
    if end[1] == other[1] and end[3] in board.RAIL_PADS:
        return "Move " + location
    return f"Move B{end[1] + 1} {location}"


def end_preview(g, wire, area):
    """Match the two Move buttons, even when the physical plugs are on different boards."""
    c = g.c
    selected = g.preview_end
    found = g.located_end if g.located_end in wire else None
    # Keep a separate slide for each end. Reversing the hover must never
    # send a marker across the wire or suggest that the circuit changed.
    x = area.centerx if selected else area.left + 33
    y = area.centery
    ends = []
    for h, dx in zip(wire, (-20, 20), strict=True):
        lift = c.menu.slide(c, ("preview", wire, h), int(h == selected))
        ends.append((x + dx, y + 5 - (round(10 * lift) if h == selected else 0)))
    a, b = ends
    color = board.wire_color(g, wire)
    for width, ink in ((10, INK), (7, WHITE), (4, color)):
        pg.draw.lines(c.screen, ink, False, (a, (x, a[1]), (x, b[1]), b), width)
    for i, (h, pos) in enumerate(zip(wire, ends, strict=True)):
        cx, cy = pos
        active = h == selected
        ink = "#55c4ff" if selected else FOAM
        if active or (not selected and h == found):
            ink = GOLD
        if active:
            c.box((cx - 2, cy + 7, 4, 7), WHITE)
            c.box((cx - 9, cy - 9, 19, 19), INK)
            pg.draw.rect(c.screen, ink, (cx - 8, cy - 8, 17, 17), 4)
        else:
            pg.draw.circle(c.screen, INK, pos, 11)
            pg.draw.circle(c.screen, ink, pos, 10, 4)
        if selected:
            label = pg.Rect(area.left if i == 0 else x + 35, area.top, area.w // 2 - 35, area.h)
            board_text.show(c, label, "Moves" if active else "Stays", ink, 23, centered=True)
    if not selected:
        label = contact_label(g.pins, found) if found else "Pick an end"
        field = pg.Rect(x + 37, area.top, area.right - x - 37, area.h)
        board_text.show(c, field, label, MINT if found else WHITE, 24, centered=True)


def repair_key(c, rect, label, action, fill=TILE, ink=WHITE, *, end=None, picture=None, wire_color=None):
    """Keep addresses legible in the two rows shared by Big board and Guide."""
    c.game_button(rect, "", action, fill)
    pressed = not c.reduced_motion and c.press_point and rect.collidepoint(c.press_point)
    depth = board_buttons.face_depth(c.press_age if pressed else None)
    area = rect.inflate(-14, -12).move(0, depth - 2)
    if wire_color:
        # Two metal plugs and a single insulated jumper, matching the one on the board.
        x, y = area.x + 5, area.centery - 6
        for dx in (0, 24):
            c.box((x + dx - 3, y + 5, 6, 12), "#e2f2fa")
        for width, color in ((12, board_buttons.RIM), (9, WHITE), (6, wire_color)):
            pg.draw.lines(c.screen, color, False, ((x, y + 10), (x, y), (x + 24, y), (x + 24, y + 10)), width)
        area.x += 41
        area.width -= 41
    # Use the printed sign even on an unpowered row. Leave pin names such as N− intact.
    if end and end[3] in board.RAIL_PADS:
        positive = end[3] in (TOP_PLUS, LOWER_PLUS)
        label = label.rsplit(" ", 1)[0].replace(" / ", " ")
        x, y = area.right - 12, area.centery
        c.box((x - 12, y - 12, 24, 24), board_buttons.RIM)
        c.box((x - 10, y - 10, 20, 20), "#b92e36" if positive else "#1665a3")
        c.box((x - 7, y - 2, 14, 4), WHITE)
        if positive:
            c.box((x - 2, y - 7, 4, 14), WHITE)
        area.width -= 27
    if picture:
        badge = icon(picture)
        space = badge.get_width() + 5
        if font(19).size(label)[0] + space <= area.w:
            c.screen.blit(badge, badge.get_rect(midleft=area.midleft))
            area.x += space
            area.width -= space
    board_text.show(c, area, label, ink, 24, centered=True)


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
