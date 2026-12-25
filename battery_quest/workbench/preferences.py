"""Local workbench preferences, independent of each saved circuit."""

import json
from functools import partial
from math import cos, sin, tau
from pathlib import Path
from tempfile import TemporaryDirectory

import pygame as pg

from battery_quest.common.console import GOLD, INK, LINE, MINT, MUTED, PANEL, TILE, WHITE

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
MODIFIERS = pg.KMOD_CTRL | pg.KMOD_ALT | pg.KMOD_GUI | pg.KMOD_SHIFT


def choices(app, gear):
    """Only show battery testing options while using the battery planner."""
    if gear == MAP_GEAR or app.view == "home":
        return MAP_BAR, MAP_OPTIONS
    return BAR, tuple(OPTIONS)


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
    save_settings(app)


def save_settings(app):
    """Commit all options together and allow retry without toggling them again."""
    try:
        path = app.settings_path
        path.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=path.parent) as folder:
            draft = Path(folder) / "settings.json"
            draft.write_text(json.dumps(app.settings, indent=2) + "\n", encoding="utf-8")
            draft.replace(path)
        app.settings_error = ""
    except OSError:
        app.settings_error = "Unsaved. Changes apply this session."


def activate(app, keys, index):
    app.setting_index = index
    toggle(app, keys[index])


def draw_switch(c, rect, key, on, action):
    """Move the thumb while the label and contrast reflect the new value immediately."""
    c.button(rect, "", action, MINT if on else INK)
    face = c.button_face(rect)
    ink = INK if on else WHITE
    c.box((face.x + 8, face.y + 9, 28, 12), INK if on else LINE)
    shift = round(14 * c.menu.slide(c, ("option", key), int(on)))
    c.box((face.x + 10 + shift, face.y + 6, 10, 18), WHITE if on else MUTED)
    c.text("On" if on else "Off", face.x + 44, face.y + 5, 16, ink)


def draw(app, gear=GEAR):
    """Render the gear control and the settings panel when open."""
    c = app.canvas
    campaign = gear == MAP_GEAR
    if app.settings_open:
        c.pointer_override = app.settings_pointer
        panel, keys = choices(app, gear)
        phase = c.menu.panel(c, "settings", panel, MINT, (5, 12, 21, 160))
        app.settings_covers = (panel, *c.menu.visible["settings"].corner_covers(1 - phase))
        c.targets.clear()
        c.box(panel, PANEL, LINE)
        title = "Campaign settings" if campaign and app.settings_scene is None else "Settings"
        c.text(title, 790, 121, 19, WHITE, True)
        c.text("Up / Down   ·   Space to switch   ·   Esc to close", 790, 149, 14, MUTED, width=340)
        c.button((1143, 121, 89, 38), "Done", app.toggle_settings, MINT, INK)
        for i, key in enumerate(keys):
            name, hint, _ = OPTIONS[key]
            y = 176 + i * 76
            on = app.settings[key]
            if key == "entry_animation" and app.settings["reduced_motion"]:
                hint = "Paused while Reduced motion is on."
            row = pg.Rect(783, y, 455, 68)
            c.box(row, TILE, GOLD if i == app.setting_index else LINE)
            c.text(name, 799, y + 9, 17, WHITE)
            c.text(hint, 799, y + 40, 14, MUTED)
            action = partial(activate, app, keys, i)
            draw_switch(c, pg.Rect(1142, y + 9, 81, 30), key, on, action)
            c.targets.append((row, action))
        y = round(c.menu.slide(c, "setting", 210 + app.setting_index * 76))
        height = 4 + round(15 * phase)
        c.box((774, y - height, 5, height * 2), GOLD)
        if app.settings_error:
            c.text(app.settings_error, 790, panel.bottom - 32, 15, GOLD)
            c.button((1110, panel.bottom - 41, 126, 34), "Retry   [R]", partial(save_settings, app), GOLD, INK)
        else:
            c.text("Changes save automatically on this computer.", 790, panel.bottom - 32, 15, GOLD)
    if app.settings_scene is not None:
        return  # Done and F10 return to the board. Keep the Guide handle visible behind the shade.
    c.button(gear, "", app.toggle_settings, MINT if app.settings_open else PANEL)
    face = c.button_face(gear)
    color = INK if app.settings_open else WHITE

    def tooth(i, r):
        """Locate a gear outline vertex at the given radius and angular step."""
        angle = (i + 0.5) * tau / 32
        return (round(face.centerx + cos(angle) * r), round(face.centery + sin(angle) * r))

    pg.draw.polygon(c.screen, color, [tooth(i, (16, 12, 12, 16)[i % 4]) for i in range(32)])
    pg.draw.circle(c.screen, MINT if app.settings_open else PANEL, face.center, 6)
    if gear.collidepoint(c.pointer) and not app.settings_open:
        c.box((gear.left - 132, gear.centery - 17, 127, 34), INK, MINT)
        c.text("Settings   F10", gear.left - 121, gear.centery - 9, 15)


def event(app, event, gear=GEAR):
    """Keep all pointer and keyboard actions inside the open panel."""
    panel, keys = choices(app, gear)
    if event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN):
        app.settings_pointer = event.pos
    if event.type == pg.KEYDOWN:
        key, mod = event.key, getattr(event, "mod", 0)
        if mod & (pg.KMOD_CTRL | pg.KMOD_ALT | pg.KMOD_GUI) or (mod & pg.KMOD_SHIFT and key != pg.K_TAB):
            return
        if key in (pg.K_UP, pg.K_DOWN, pg.K_TAB):
            back = key == pg.K_UP or mod & pg.KMOD_SHIFT
            app.setting_index = (app.setting_index + (-1 if back else 1)) % len(keys)
        elif key in (pg.K_HOME, pg.K_END):
            app.setting_index = 0 if key == pg.K_HOME else len(keys) - 1
        elif not getattr(event, "repeat", False):
            if key in (pg.K_ESCAPE, pg.K_F10):
                app.toggle_settings()
            elif key == pg.K_r and app.settings_error:
                app.canvas.press((1173, panel.bottom - 24))
                save_settings(app)
            elif key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE):
                activate(app, keys, app.setting_index)
    if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
        if not panel.collidepoint(event.pos) and (app.settings_scene is not None or not gear.collidepoint(event.pos)):
            app.toggle_settings()
            return
        app.canvas.hit(event.pos)
