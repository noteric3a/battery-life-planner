"""Local workbench preferences, independent of each saved circuit."""

import json
from math import cos, sin, tau

import pygame as pg

from battery_quest.common.console import GOLD, INK, LINE, MINT, MUTED, PANEL, SIZE, TILE, WHITE

OPTIONS = {
    "labels": ("Part labels", "Show component references on the board.", True),
    "pin_hints": ("Pin hints", "Show pin names and shared contact strips.", True),
    "wire_hover": ("Wire highlights", "Trace a jumper when you point at it.", True),
    "double_speed": ("Start tests at 2×", "Speed up playback without changing estimates.", False),
    "reduced_motion": ("Reduced motion", "Limit animation and switch scenes instantly.", False),
    "confirm_entry": ("Confirm result shortcuts", "Show the Play popup for Next and Replay.", True),
    "entry_animation": ("Entry animations", "Animate world travel and level entry.", True),
}
GEAR = pg.Rect(1212, 22, 48, 48)
MAP_GEAR = pg.Rect(1231, 14, 40, 40)
BAR = pg.Rect(762, 103, 498, 642)
MAP_BAR = pg.Rect(762, 103, 498, 338)
MAP_OPTIONS = ("reduced_motion", "confirm_entry", "entry_animation")


def read_settings(path):
    """Load recognized Boolean preferences with defaults for invalid entries."""
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved = {}
    if not isinstance(saved, dict):
        saved = {}
    return {
        key: saved[key] if type(saved.get(key)) is bool else default
        for key, (_, _, default) in OPTIONS.items()
    }


def toggle(app, key):
    """Apply one setting immediately and attempt to persist it for future runs."""
    settings = app.settings
    settings[key] = not settings[key]
    app.canvas.reduced_motion = settings["reduced_motion"]
    if app.canvas.reduced_motion:
        app.canvas.press_point = None
    if app.lesson and key == "reduced_motion":
        app.lesson.advance(0)
    if key == "double_speed" and app.chart:
        app.speed = 2 if settings[key] else 1
    try:
        path = app.settings_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
        app.settings_error = ""
    except OSError:
        app.settings_error = "Could not save. Changes apply to this session."


def draw(app, gear=GEAR):
    """Render the gear control and the settings panel when open."""
    c = app.canvas
    campaign = gear == MAP_GEAR
    if app.settings_open:
        shade = pg.Surface(SIZE, pg.SRCALPHA)
        shade.fill((5, 12, 21, 160))
        c.screen.blit(shade, (0, 0))
        c.targets.clear()
        panel = MAP_BAR if campaign else BAR
        c.box(panel, PANEL, LINE)
        c.text("Campaign settings" if campaign else "Settings", 790, 131, 19, WHITE, True)
        c.button((1143, 121, 89, 38), "Done", app.toggle_settings, MINT, INK)
        for i, key in enumerate(MAP_OPTIONS if campaign else OPTIONS):
            name, hint, _ = OPTIONS[key]
            y = 176 + i * 76
            on = app.settings[key]
            if key == "entry_animation" and app.settings["reduced_motion"]:
                hint = "Paused while Reduced motion is on."
            c.box((783, y, 455, 68), TILE)
            c.text(name, 799, y + 9, 17, WHITE)
            c.text(hint, 799, y + 40, 14, MUTED)
            c.button(
                (1142, y + 9, 81, 30),
                "On" if on else "Off",
                lambda k=key: toggle(app, k),
                MINT if on else INK,
                INK if on else MUTED,
            )
        c.text(app.settings_error or "Changes save automatically on this computer.", 790, panel.bottom - 32, 15, GOLD)
    c.button(gear, "", app.toggle_settings, MINT if app.settings_open else PANEL)
    face = c.button_face(gear)
    color = INK if app.settings_open else WHITE

    def tooth(i, r):
        """Locate a gear outline vertex at the given radius and angular step."""
        angle = (i + 0.5) * tau / 32
        return (round(face.centerx + cos(angle) * r), round(face.centery + sin(angle) * r))

    pg.draw.polygon(c.screen, color, [tooth(i, (16, 12, 12, 16)[i % 4]) for i in range(32)])
    pg.draw.circle(c.screen, MINT if app.settings_open else PANEL, face.center, 6)
    if gear.collidepoint(pg.mouse.get_pos()) and not app.settings_open:
        c.box((gear.left - 99, gear.centery - 17, 94, 34), INK, MINT)
        c.text("Settings", gear.left - 84, gear.centery - 9, 15)


def event(app, event, gear=GEAR):
    """Handle settings clicks and dismiss the panel on Escape or an outside click."""
    if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE:
        app.toggle_settings()
    if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
        panel = MAP_BAR if gear == MAP_GEAR else BAR
        if not panel.collidepoint(event.pos) and not gear.collidepoint(event.pos):
            app.toggle_settings()
            return
        app.canvas.hit(event.pos)
