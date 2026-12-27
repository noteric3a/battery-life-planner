"""Large action words and keyboard cues for the campaign guide."""

from functools import cache

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.button_art import icon, letters
from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.island.island_art import SEA


@cache
def keycap(name, small=False):
    """Keep the shortcut visually separate from the action it triggers."""
    if name in ("Left", "Right", "Up", "Down"):
        symbol = {"Left": "back", "Right": "forward"}.get(name, name.lower())
        image = pg.transform.scale_by(icon(symbol), 1.5)
    else:
        image = pg.transform.scale_by(letters(name.upper(), INK, False, 2, True), 1.2 if small else 1.5)
    cap = pg.Surface((image.get_width() + 14, 32), pg.SRCALPHA)
    bounds = cap.get_rect()
    board_buttons.step(cap, bounds, board_buttons.RIM, 4)
    board_buttons.step(cap, bounds.inflate(-4, -4), "#83b8d1", 2)
    board_buttons.step(cap, bounds.inflate(-4, -8).move(0, -2), "#effaff", 2)
    cap.blit(image, image.get_rect(center=(bounds.centerx, bounds.centery - 1)))
    return cap


@cache
def artwork(label, width):
    """Scale the two-pixel alphabet to whole three- or four-pixel strokes."""
    if label in ("Next", "Done"):
        picture = icon("forward" if label == "Next" else "log")
        word = letters(label.upper(), board_buttons.NAVY, False, 2, width < 260)
        scale = 2 if width >= 260 else 1.5
        if width < 190:
            return pg.transform.scale_by(word, scale), keycap("Enter", True)
        return pg.transform.scale_by(picture, scale), pg.transform.scale_by(word, scale), keycap("Enter", width < 260)
    if label == "Other end":
        return pg.transform.scale_by(letters("OTHER END", WHITE, False, 2, True), 1.5), keycap("Tab")
    if label in ("Zoom", "Board"):
        word = pg.transform.scale_by(letters(label.upper(), WHITE, False, 2, True), 1.5)
        return icon("lens" if label == "Zoom" else "back"), word, keycap("Z")
    if label == "Close" and width < 100:
        return (keycap("Esc"),)
    wide = width >= 164
    compact = not wide or label == "Close"
    word = pg.transform.scale_by(letters(label.upper(), WHITE, False, 2, compact), 1.5)
    if label == "Close":
        return keycap("Esc"), word
    if label == "Back":
        return (keycap("Left") if wide else pg.transform.scale_by(icon("back"), 1.5)), word
    symbol = icon("pause" if label == "Pause" else "play")
    return symbol.subsurface(symbol.get_bounding_rect()), word, keycap("P")


def draw(c, rect, label, action, *, shortcut=True):
    """Move the art with the existing button bevel. Its whole face is one target."""
    primary = label in ("Next", "Done")
    c.game_button(rect, "", action, MINT if primary else SEA)
    pressed = not c.reduced_motion and c.press_point and rect.collidepoint(c.press_point)
    depth = board_buttons.face_depth(c.press_age if pressed else None)
    images = artwork(label, rect.width)
    if not shortcut:
        # In the meter demo P belongs to the instrument, never the timer.
        images = images[:-1]
    gap = 6
    if rect.width >= 260:
        gap = 16
    elif not primary and rect.width >= 164:
        gap = 9
    width = sum(image.get_width() for image in images) + gap * (len(images) - 1)
    x, y = rect.centerx - width // 2, rect.centery - 2 + depth
    for image in images:
        c.screen.blit(image, image.get_rect(midleft=(x, y)))
        x += image.get_width() + gap


def steps(c, bar, count, position):
    """Slide a gold underline between steps without taking space from the text."""
    pitch = bar.w / count
    c.box(bar, SEA)
    for index in range(count):
        part = pg.Rect(bar.x + round(index * pitch) + 3, bar.y, round(pitch) - 6, bar.h)
        c.box(part, MINT if index < position else "#658698")
    x = bar.x + round(position * pitch) + 3
    c.box((x, bar.y, round(pitch) - 6, bar.h), GOLD)
