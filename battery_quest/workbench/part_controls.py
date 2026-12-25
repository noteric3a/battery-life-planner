"""Card selection and keyboard placement on the same grid used by the mouse."""

import pygame as pg

from battery_quest.common.wiring import strip
from battery_quest.island import island_board as board
from battery_quest.sandbox.sandbox_library import ROWS, card


STEPS = board.ARROW_STEPS
ACCEPT = (pg.K_RETURN, pg.K_KP_ENTER)


def card_rows(g, sandbox):
    if sandbox:
        return [[card(k) for row in group for k in row] for group in (ROWS[:4], ROWS[4:])]
    cards = [board.card(g, i) for i in board.visible_cards(g)]
    columns = 4 if cards and cards[0].w > 200 else 8
    return [cards[i:i + columns] for i in range(0, len(cards), columns)]


def select_card(g, sandbox, key, backwards=False):
    """Use the actual two tray rows, including the double-width sandbox button."""
    rows = card_rows(g, sandbox)
    cards = [box for row in rows for box in row]
    if not cards:
        return
    current = next((i for i, box in enumerate(cards) if box.collidepoint(g.pointer)), None)
    if current is None or key == pg.K_F3:
        # Reopen a shared card on the next mounted copy. With a lead in
        # hand, start on a part that can be reached without dropping it.
        if g.can_frame and g.placement_paused:
            available = [box for box in cards
                         if (option := g.part_choice((box.x + 26, box.centery))) and option.target is not None]
            if available:
                if g.view.framed is not None:
                    box = card(g.keys[g.view.framed]) if sandbox else board.card(g, g.view.framed)
                    if box in available:
                        return box
                return available[0]
        if sandbox:
            return card(g.pending) if g.pending else cards[0]
        for i in board.visible_cards(g):
            copies = board.card_members(g, i)
            if any(g.slots[j] is None and g.level.required(g.level.modules[j]) for j in copies):
                return board.card(g, i)
        return cards[0]
    if key in ACCEPT:
        return cards[current]
    if key in (pg.K_UP, pg.K_DOWN) and len(rows) > 1:
        position = cards[current]
        row = next(i for i, group in enumerate(rows) if position in group)
        dest = (row + STEPS[key][1]) % len(rows)
        def centers(group):
            width = sum(box.w + 6 for box in group)
            x = -width // 2
            for box in group:
                yield x + box.w // 2, box
                x += box.w + 6
        x = next(x for x, box in centers(rows[row]) if box == position)
        return min(centers(rows[dest]), key=lambda item: abs(item[0] - x))[1]
    previous = key in (pg.K_LEFT, pg.K_UP) or key == pg.K_TAB and backwards
    return cards[(current + (-1 if previous else 1)) % len(cards)]


def landing(g, part):
    """Favor open strips. A preview must never install or swap a part by itself."""
    if g.moving < len(g.slots) and board.on_page(g.slots[g.moving], g.page):
        return g.slots[g.moving]
    used = {strip(h) for h in g.pins.values()}
    used.update(strip(h) for wire in g.wires for h in wire)
    first = free = None
    for slot in board.suggested_positions(part, g.page, vertical=g.vertical_placement):
        if first is None:
            first = slot
        if not g.available(g.moving, slot):
            continue
        if free is None:
            free = slot
        pads = board.module_holes(part, slot)
        if used.isdisjoint(map(strip, pads)):
            return slot
    return free if free is not None else first


def aim(g, key=None):
    """Move to a real snap point, keeping the entire preview visible when zoomed."""
    part = g.placement_part(g.moving)
    # The mouse snaps anywhere over a compatible part to its center. Always
    # advance from the cursor so a wide resistor cannot trap a moving arrow.
    slot = board.slot_at(g.pointer, g.page, part, vertical=g.vertical_placement) if key else None
    if slot is None:
        slot = landing(g, part)
    elif key in STEPS:
        dx, dy = STEPS[key]
        _, x, y = board.bay(slot)[:3]
        options = board.positions(part, g.page, vertical=g.vertical_placement)
        slot = min(options, key=lambda s: abs(board.bay(s)[1] - x - dx) + abs(board.bay(s)[2] - y - dy))
    case, *holes = board.footprint(part, board.bay(slot))
    g.view.reveal_area(case.unionall(holes).inflate(8, 8))
    x, y = board.block(slot).center
    if part.is_controller:
        x = board.point(("hole", *board.bay(slot)[:3]))[0]
    g.view.cursor = g.view.screen((x, y))
    g.pointer = g.view.pointer()
    g.copy_notice = g.indication = None
    g.alert = False
    g.message = ""
    return g.view.cursor


def select_at(app, pos):
    """Use the ordinary editor handlers, including tray copies, swaps and draft saves."""
    for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
        app.campaign.event(pg.event.Event(kind, pos=pos, button=1, mod=0))
