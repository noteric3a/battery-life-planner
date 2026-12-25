"""Shared input and transport controls for the board's battery test and lesson."""

import pygame as pg

from battery_quest.common.console import GOLD, INK, LINE, MINT, MUTED, TILE, WHITE
from battery_quest.workbench.battery_view import battery_key


TEST_SECONDS = 12
PLOT_RECT = pg.Rect(31, 223, 626, 409)
POINT = pg.Rect(363, 664, 190, 41)
SPEED = pg.Rect(567, 664, 97, 41)
PLAY = pg.Rect(679, 664, 122, 41)
EXPORT = pg.Rect(817, 664, 158, 41)
PACKS = pg.Rect(996, 664, 243, 41)
BACK = pg.Rect(1097, 114, 159, 39)
LOAD_ORIGIN = (1007, 456)
LOAD_PAGE = pg.Rect(999, 236, 248, 215)


def inspect(app, key=pg.K_TAB, reverse=False):
    """Move a reading independently of playback, including during a pause."""
    marks = app.chart.landmarks()
    current = app.hover_hours()
    if key == pg.K_TAB:
        if current is None:
            current = 0
        if reverse:
            value = next((t for t in reversed(marks) if t < current), marks[-1])
        else:
            value = next((t for t in marks if t > current), 0)
    elif key == pg.K_HOME:
        value = 0
    elif key == pg.K_END:
        value = marks[-1]
    else:
        if current is None:
            current = app.hours
        step = marks[-1] / 100
        value = min(marks[-1], max(0, current + (step if key == pg.K_RIGHT else -step)))
    app.read_hour = value
    app.graph_pointer = None
    if app.lesson:
        app.lesson.record_reading()


def reading_label(chart, hour):
    """Explain the point without asking players to infer it from line colors."""
    if hour == 0:
        return "Full charge"
    empty = [i for i, case in enumerate(chart.series) if case.runtime_h == hour]
    if hour == chart.results[0].target_h:
        return "Goal and cutoff" if empty else "Runtime goal"
    if len(empty) == 2:
        return "Both packs empty"
    if empty:
        return "Your pack empty" if empty[0] == 0 else "Recommended empty"
    return ""


def runtime_key(app, event):
    """Only visible controls can change playback, the current guide or the pack."""
    key, mod = event.key, getattr(event, "mod", 0)
    if mod & (pg.KMOD_CTRL | pg.KMOD_ALT | pg.KMOD_GUI) or mod & pg.KMOD_SHIFT and key != pg.K_TAB:
        return
    if getattr(event, "repeat", False) and key not in (pg.K_LEFT, pg.K_RIGHT, pg.K_UP, pg.K_DOWN):
        return
    if app.view == "batteries":
        battery_key(app, key)
        return
    c = app.canvas
    playing = app.elapsed < TEST_SECONDS
    if key in (pg.K_HOME, pg.K_END, pg.K_LEFT, pg.K_RIGHT, pg.K_TAB):
        c.press(POINT.center)
        inspect(app, key, mod & pg.KMOD_SHIFT)
    elif key == pg.K_ESCAPE:
        if app.read_hour is not None:
            app.read_hour = None
            c.press(POINT.center)
        elif app.lesson:
            app.lesson.dismiss()
        else:
            c.press(BACK.center)
            app.back()
    elif key == pg.K_SPACE and (playing or not app.lesson):
        c.press(PLAY.center)
        if playing:
            app.pause()
        else:
            app.start_test()
    elif key == pg.K_s and playing:
        c.press(SPEED.center)
        app.toggle_speed()
    elif key == pg.K_b and not app.lesson:
        c.press(PACKS.center)
        app.show_batteries()
    elif key in (pg.K_PAGEUP, pg.K_PAGEDOWN):
        forward = key == pg.K_PAGEDOWN
        page = app.breakdown_page + (1 if forward else -1)
        if 0 <= page * 4 < len(app.chart.results[0].power_w):
            x, y = LOAD_ORIGIN
            c.press((x + 14 + 83 * forward, y + 13))
            app.breakdown_page = page
    elif key in (pg.K_RETURN, pg.K_KP_ENTER) and app.lesson:
        app.lesson.advance_prompt()


def draw_transport(app):
    """Keep important controls in place across pause, resume and completion."""
    c = app.canvas
    playing = app.elapsed < TEST_SECONDS
    c.box((24, 651, 1232, 67), TILE, LINE)
    status = "PAUSED" if app.paused else "TESTING" if playing else "COMPLETE"
    color = GOLD if app.paused else MINT
    c.text(status, 40, 666, 14, color, True)
    c.text(f"{app.hours:,.1f} / {app.chart.horizon:,.1f} h", 165, 664, 15, WHITE, width=181)
    # The moving tip tracks the simulation. A pause or the end holds it still.
    c.box((40, 692, 300, 10), INK)
    c.box((340, 694, 4, 6), INK)
    filled = round(296 * app.elapsed / TEST_SECONDS)
    if filled:
        c.box((42, 694, filled, 6), color)
        c.box((42, 694, filled, 2), WHITE)
    for x in range(61, 338, 20):
        c.box((x, 694, 2, 6), INK)
    c.button(POINT, "Key point [Tab]", lambda: inspect(app), picture="chart",
             active=app.read_hour is not None)
    if playing:
        c.button(SPEED, "2x [S]" if app.speed == 1 else "1x [S]", app.toggle_speed,
                 picture="speed", active=app.speed == 2)
        if app.paused:
            c.button(PLAY, "Resume", app.pause, MINT, INK, picture="play")
        else:
            c.button(PLAY, "Pause", app.pause, GOLD, INK, picture="pause")
    elif not app.lesson:
        c.button(PLAY, "Run again", app.start_test, picture="replay")
        c.button(EXPORT, "Export", app.export, picture="save")
    if app.lesson:
        if playing:
            c.text("Space   Pause / resume", 826, 676, 15, WHITE)
        c.text("Enter   " + app.lesson.action_label(), 1042, 676, 15, MINT, width=196)
    else:
        if playing:
            c.text("Space   Play / pause", 821, 676, 15, MUTED, width=165)
        c.button(PACKS, "Battery fit [B]", app.show_batteries, MINT, INK, picture="battery")
