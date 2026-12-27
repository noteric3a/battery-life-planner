"""Fixed, clickable controls for the socket cursor in both breadboard layouts."""

import pygame as pg

from battery_quest.common import board_buttons, board_text
from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE, font
from battery_quest.common.menu_keys import ARROWS, CAPTIONS
from battery_quest.island import island_board as board
from battery_quest.island.wire_controls import contact_label, local_pin


AIM = {pg.K_w: pg.Rect(608, 678, 124, 34)}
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
    c.contact_buttons = KEYS
    for key, box in KEYS.items():
        color = GOLD if key == primary else TILE
        age = g.time - g.motion.key_at if key == g.motion.contact_button else -1
        board_buttons.draw(c, box, CAPTIONS.get(key, ""), color, INK if key == primary else WHITE,
                           picture=ARROWS.get(key), hot=box.collidepoint(c.contact_pointer),
                           age=age, muted=key == pg.K_RETURN and occupied)


def show(g, width, text, color=WHITE, *, brief=None):
    start = KEYS[pg.K_ESCAPE].right + 14
    available = width + 30 - start
    if brief and not board_text.split(" ".join(text.split()), font(16), available):
        text = brief
    board_text.show(g.c, (start, 676, available, 38), text, color, 19 if g.c.small_window else 17, rows=2)


def aimed(g, status, width, action):
    """Keep the action and the name of its physical contact together."""
    c, h = g.c, g.c.keyboard_contact
    occupied = g.tips is not None and g.occupied_tip(h)
    check_first = g.dock and g.tips is None and not g.start and (g.circuit.short or g.circuit.fault_wire)
    buttons(g, occupied=occupied, primary=pg.K_ESCAPE if check_first else pg.K_RETURN)
    if g.input_message:
        show(g, width, g.input_message, GOLD)
    elif occupied:
        show(g, width, f"{board.address(h)}   •   A probe is here. Choose another hole.", GOLD)
    elif check_first:
        show(g, width, f"Esc ends Aim   •   {board.address(h)}", GOLD)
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


def preview(g, end, advice, *, prefer_advice=False):
    """Keep warnings readable, even on a cross-board move or a short."""
    buttons(g)
    notice = g.input_message
    if notice and (not advice or not (prefer_advice or g.wire_preview_notice)):
        show(g, 704, notice, GOLD)
    elif advice:
        show(g, 704, advice.replace("Click to", "Enter to").replace("Click the original end", "Enter on this end"), GOLD)
    else:
        labels = [contact_label(g.pins, h) for h in (g.start, end)]
        action = "Move end" if g.moving_wire else "Connect"
        show(g, 704, f"{action}   •   {labels[0]}   to   {labels[1]}", MINT)
