"""Fixed, clickable controls for the socket cursor in both breadboard layouts."""

import pygame as pg

from battery_quest.common import board_buttons, board_text
from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE, font
from battery_quest.common.contact_motion import draw_contacts
from battery_quest.common.menu_keys import ARROWS, CAPTIONS
from battery_quest.island import island_board as board
from battery_quest.island.wire_controls import contact_label, local_pin, wire_at_socket


KEEP_WIRE = "Click the original end to keep this wire."


AIM = {pg.K_w: pg.Rect(608, 678, 124, 34)}
FIND = pg.Rect(409, 678, 57, 34)
KEYS = {
    pg.K_LEFT: pg.Rect(25, 678, 34, 34), pg.K_UP: pg.Rect(67, 678, 34, 34),
    pg.K_DOWN: pg.Rect(109, 678, 34, 34), pg.K_RIGHT: pg.Rect(151, 678, 34, 34),
    pg.K_TAB: pg.Rect(197, 678, 54, 34), pg.K_RETURN: pg.Rect(261, 678, 76, 34),
    pg.K_ESCAPE: pg.Rect(347, 678, 54, 34),
}


def offer(g):
    c = g.c
    c.contact_buttons = AIM
    rect = AIM[pg.K_w]
    board_buttons.draw(c, rect, "Aim [W]", picture="aim", hot=rect.collidepoint(c.contact_pointer))


def buttons(g, *, occupied=False, primary=pg.K_RETURN):
    """Move the faces without moving a target or turning a hover into a board edit."""
    c = g.c
    c.contact_buttons = {**KEYS, pg.K_j: FIND} if primary == pg.K_j else KEYS
    for key, box in c.contact_buttons.items():
        color = GOLD if key == primary else TILE
        age = g.time - g.motion.key_at if key == g.motion.contact_button else -1
        board_buttons.draw(c, box, "Find J" if key == pg.K_j else CAPTIONS.get(key, ""),
                           color, INK if key == primary else WHITE,
                           picture=ARROWS.get(key), hot=box.collidepoint(c.contact_pointer),
                           age=age, muted=key == pg.K_RETURN and occupied)


def show(g, width, text, color=WHITE, *, brief=None, second_line=None, second_color=GOLD):
    edge = FIND.right if pg.K_j in g.c.contact_buttons else KEYS[pg.K_ESCAPE].right
    start = edge + 14
    available = width + 30 - start
    if brief and not board_text.split(" ".join(text.split()), font(16), available):
        text = brief
    maximum = 19 if g.c.small_window else 17
    if second_line:
        board_text.show(g.c, (start, 676, available, 18), text, color, maximum)
        board_text.show(g.c, (start, 694, available, 20), second_line, second_color, maximum)
    else:
        board_text.show(g.c, (start, 676, available, 38), text, color, maximum, rows=2)


def aimed(g, status, width, action, reading):
    """Keep the action and the name of its physical contact together."""
    c, h = g.c, g.c.keyboard_contact
    occupied = g.tips is not None and g.occupied_tip(h)
    check_first = g.dock and g.tips is None and not g.start and (g.circuit.short or g.circuit.fault_wire)
    release_for_check = (not g.dock and g.tips is None and not g.start
                         and not (c.board_drawer_open or c.wire_keys or g.check_paused)
                         and (getattr(g, "ready", False) or getattr(g, "can_record", False)))
    step = g.dock.next_step() if g.dock and g.start == h else None
    primary = pg.K_ESCAPE if check_first or release_for_check else (step.held_key if step else None) or pg.K_RETURN
    buttons(g, occupied=occupied, primary=primary)
    trace_cue = None
    if (width >= 690 and not g.input_message and not KEYS[pg.K_ESCAPE].collidepoint(c.contact_pointer)
            and not KEYS[pg.K_TAB].collidepoint(c.contact_pointer)
            and (not release_for_check or g.check_caption == "Finish level")
            and (wire := wire_at_socket(g, h))):
        g.drawn_trace_wire = h, wire
        trace_cue = "Select wire [S] • Finish [Esc, Enter]" if release_for_check else "Select wire [S]"
    if g.input_message:
        show(g, width, g.input_message, GOLD)
    elif occupied:
        show(g, width, f"{board.address(h)}   •   A probe is here. Choose another hole.", GOLD)
    elif check_first:
        show(g, width, f"Esc ends Aim   •   {board.address(h)}", GOLD)
    elif trace_cue:
        line = f"{action} • {contact_label(g.pins, h)}" + (f" • {reading}" if reading else "")
        show(g, width, line, second_line=trace_cue)
    elif release_for_check:
        check = g.check_caption
        if g.bits:
            # Keep the live reading and Enter's current wire action while offering the handoff.
            name = local_pin(g.pins, h) or board.address(h)
            line = f"{action} • {name}" + (f" • {reading}" if reading else "")
            show(g, width, line, second_line=f"{check} • Esc, then Enter")
        else:
            show(g, width, f"Esc ends Aim. Then Enter to {check.lower()}.   •   {board.address(h)}",
                 GOLD, brief=f"Esc, then Enter   •   {check}")
    elif step and primary == pg.K_j and (pin := g.dock.aim_pin(step)):
        show(g, width, f"Find {contact_label(g.pins, g.pins[pin])}", GOLD)
    elif step and step.held_key is not None:
        show(g, width, step.action, MINT)
    elif KEYS[pg.K_ESCAPE].collidepoint(c.contact_pointer):
        text = "Cancel move" if g.moving_tip is not None else "Keep wire" if g.moving_wire else (
            "Let go" if g.start else "Stop aiming")
        show(g, width, f"Esc   •   {text}", MINT)
    elif width < 550:
        # A supply shortcut can share the row with an in-progress wire.
        name = local_pin(g.pins, h) or board.address(h)
        show(g, width, f"{name}   •   {action}")
    elif g.start:
        show(g, width, status)
    elif KEYS[pg.K_TAB].collidepoint(c.contact_pointer):
        show(g, width, f"{contact_label(g.pins, h)}   •   Tab goes to the next pin.", MINT)
    else:
        # Keep the socket and live warning when the net also lists many connected pins.
        name = contact_label(g.pins, h)
        detail = status.rsplit("•", 1)[-1].strip()
        show(g, width, f"{action}   •   {status}", brief=f"{action} • {name} • {detail}")


def preview(g, end, advice, *, aim_advice=None, click_advice=None):
    """Keep warnings readable, even on a cross-board move or a short."""
    step = g.dock.next_step() if g.dock else None
    primary = (step.held_key if step else None) or pg.K_RETURN
    buttons(g, primary=primary)
    notice = g.input_message
    enter_warning = aim_advice
    if advice and advice != KEEP_WIRE and not enter_warning:
        enter_warning = advice.partition(". ")[0]
    click_warning = click_advice.partition(". ")[0] if click_advice else None
    enter_cancels = not g.moving_wire and end == g.start
    if primary == pg.K_j and enter_cancels and click_warning and click_warning.startswith("Short circuit!"):
        click_warning = "Short circuit!"
    split_warning = g.c.wire_drop and (enter_warning or click_warning)
    if notice and not (split_warning or advice and (aim_advice or g.wire_preview_notice)):
        show(g, 704, notice, GOLD)
    elif primary == pg.K_j and not (enter_cancels and g.c.wire_drop):
        warning = advice or "These pins need to stay separate."
        show(g, 704, warning.split(". ", 1)[0].rstrip(".") + ".", GOLD)
    elif primary == pg.K_ESCAPE:
        show(g, 704, "Esc lets go. The board stays as it is.", GOLD)
    elif g.c.wire_drop:
        click, rect = g.c.wire_drop
        draw_contacts(g.c.screen, 0, ((rect, WHITE, True),), ())
        enter = f"Enter {drop_address(end)}"
        if advice == KEEP_WIRE:
            enter += " (keep wire)"
        elif enter_cancels:
            enter = "Enter cancels"
        click_line = f"Click {drop_address(click)}"
        if split_warning:
            if click_warning:
                click_line += f"   •   {click_warning}"
            if enter_warning:
                enter += f"   •   {enter_warning}"
            show(g, 704, click_line, GOLD if click_warning else WHITE,
                 second_line=enter, second_color=GOLD if enter_warning else WHITE)
        else:
            show(g, 704, f"{click_line}   •   {enter}")
    elif advice:
        show(g, 704, advice.replace("Click to", "Enter to").replace("Click the original end", "Enter on this end"), GOLD)
    else:
        labels = [contact_label(g.pins, h) for h in (g.start, end)]
        action = "Move end" if g.moving_wire else "Connect"
        show(g, 704, f"{action}   •   {labels[0]}   to   {labels[1]}", MINT)


def drop_address(h):
    label = board.address(h).rpartition(" / ")[2]
    return f"{label} {h[2] + 1}" if h[3] in board.RAIL_PADS else label
