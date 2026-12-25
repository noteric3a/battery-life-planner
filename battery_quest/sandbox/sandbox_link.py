"""Direct access to free play, alongside the battery planner and campaign."""

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island.island_art import EDGE, FOAM, SUN
from battery_quest.island.island_choices import MODIFIERS
from battery_quest.island.island_parts import icon, pixel_part
from battery_quest.sandbox.sandbox_builds import counts
from battery_quest.sandbox.sandbox_circuit import CATALOG


HOME = pg.Rect(152, 666, 976, 59)
MAP = pg.Rect(147, 14, 187, 40)


def shortcut(event):
    """Leave modified shortcuts and key repeats alone."""
    return (event.type == pg.KEYDOWN and event.key == pg.K_l
            and not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & MODIFIERS)


def map_link(c, game):
    """Keep the world tabs, score and Home button in their usual places."""
    for y, line in ((10, "SIGNAL"), (36, "ISLAND")):
        c.text(line, 19, y, 19, SUN, True)
    resume = game.sandbox and not game.sandbox.empty
    c.game_button(MAP, "Resume logic [L]" if resume else "Logic board [L]",
                  game.open_logic_board, FOAM if resume else TILE, INK if resume else WHITE, picture="play")


def save_pending(app):
    """Check only the Logic draft, independently of the battery project's save."""
    logic = app.campaign.sandbox if app.campaign else None
    return bool(logic and logic.unsaved_edits)


def editor_link(app, rect, caption, fill=TILE, color=WHITE, *, picture=None):
    """Keep an unsaved Logic draft visible on the button that reopens it."""
    c = app.canvas
    if save_pending(app):
        c.button(rect, "Logic unsaved", app.open_logic_board, GOLD, INK, picture="warning")
    else:
        c.button(rect, caption, app.open_logic_board, fill, color, picture=picture)


def home_link(app):
    """Display a real part from the current build, with its last input and output."""
    c = app.canvas
    saved = app.campaign.sandbox if app.campaign else None
    resume = saved and not saved.empty
    if resume:
        detail = counts(saved.snapshot())
    else:
        detail = "Wire gates, test switches and light LEDs."
    pending = save_pending(app)
    if pending:
        detail = "Logic unsaved. Open it and choose Retry."
    elif saved and saved.save_error:
        detail = "Save incomplete. Open the board to check it."
    if saved and saved.level.modules:
        part = next((m for m in saved.level.modules if m.op), saved.level.modules[0])
        sprite = icon(saved, part, 2)
    else:
        sprite = pixel_part(CATALOG["not"], (1, 0, True), 2)
    face = c.button_face(HOME)
    hover = HOME.collidepoint(c.pointer)
    c.box(face, TILE, FOAM if hover else EDGE)
    c.screen.blit(sprite, sprite.get_rect(center=(face.left + 67, face.centery)))
    c.text("Logic board", face.left + 140, face.centery - 9, 17, MINT, True)
    c.text(detail, face.left + 358, face.centery - 10, 17, WHITE, width=412)
    action = pg.Rect(face.right - 182, face.top + 9, 169, 41)
    board_buttons.draw(c, action, "Resume [L]" if resume else "Open [L]", GOLD if pending else FOAM, INK,
                       picture="warning" if pending else "play", hot=hover, age=-1)
    c.targets.append((HOME, app.open_logic_board))
