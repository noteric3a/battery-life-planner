"""Fixed on-screen keys for the practice instruments and the real bench."""

from functools import cache

import pygame as pg

from battery_quest.common import board_buttons, board_text
from battery_quest.common.console import GOLD, WHITE
from battery_quest.common.menu_keys import ARROWS
from battery_quest.island.guide_buttons import keycap
from battery_quest.meter_bay.bench_board import pad
from battery_quest.meter_bay.bench_session import shifted_scale


GUIDE = {
    pg.K_LEFT: pg.Rect(76, 675, 76, 61), pg.K_RIGHT: pg.Rect(164, 675, 76, 61),
    pg.K_RETURN: pg.Rect(455, 675, 139, 61), pg.K_ESCAPE: pg.Rect(868, 675, 98, 61),
}
REVIEW = {pg.K_LEFT: pg.Rect(24, 623, 41, 36), pg.K_RIGHT: pg.Rect(68, 623, 41, 36)}
AIM = {pg.K_TAB: pg.Rect(199, 680, 63, 31), pg.K_ESCAPE: pg.Rect(363, 680, 62, 31)}
PAIR = {pg.K_TAB: AIM[pg.K_TAB], pg.K_BACKSPACE: pg.Rect(363, 680, 70, 31)}
SCALE = {pg.K_TAB: AIM[pg.K_TAB], pg.K_LEFT: pg.Rect(363, 680, 39, 31), pg.K_RIGHT: pg.Rect(405, 680, 39, 31)}
SCALE_STEPS = {pg.K_LEFT: -1, pg.K_RIGHT: 1}
CAPTIONS = {pg.K_BACKSPACE: "Bksp", pg.K_PLUS: "+", pg.K_MINUS: "−"}


@cache
def pad_keys(points):
    """The seven widest keys leave the current indicator clear at the right."""
    return {ord(name.lower()): pg.Rect(199 + i * 41, 680, 38, 31) for i, name in enumerate("+-" + points)}


def row(bay):
    """Identify the visible actions before input and after each placement."""
    s = bay.displayed
    if s.logged:
        return "review" if len(s.history) > 1 else None
    if bay.drafts.error or not s.probes_free:
        return None
    if bay.aim.target:
        return "aim"
    if s.next_tip:
        return "pads"
    return "scale" if s.mode == "Scope" else "pair"


def hovered_pad(bay):
    """Point to the matching socket before a tap. The actual meter remains untouched."""
    if row(bay) == "pads":
        for key, box in pad_keys(bay.session.rig.points).items():
            if box.collidepoint(bay.game.pointer):
                return pad(chr(key).upper())


def label(c, area, text):
    board_text.show(c, area, text, WHITE, 19 if c.small_window else 16)


def guide(bay):
    c = bay.c
    keys = bay.guide_keys
    keys.draw(c, GUIDE, bay.tap_key, captions={pg.K_RETURN: "", pg.K_ESCAPE: ""})
    for key, name in ((pg.K_RETURN, "Enter"), (pg.K_ESCAPE, "Esc")):
        age = c.animation_time - keys.since if key == keys.key and not c.reduced_motion else None
        cap = keycap(name)
        x, y = GUIDE[key].center
        c.screen.blit(cap, cap.get_rect(center=(x, y - 2 + board_buttons.face_depth(age))))
    for x, text in ((259, "Preview"), (613, "Try the demo"), (985, "Back to bench")):
        c.text(text, x, 689, 26, WHITE)


def review(bay):
    c = bay.c
    bay.note_keys.draw(c, REVIEW, bay.tap_key)
    label(c, (115, 623, 68, 36), "Review")
    x = round(c.menu.slide(c, "review reading", 367 + 370 * bay.displayed.index))
    c.box((x - 26, 657, 52, 4), GOLD)
    c.box((x - 7, 657, 14, 4), WHITE)


def notes(bay):
    c = bay.c
    group = row(bay)
    if group == "pads":
        s = bay.session
        keys = pad_keys(s.rig.points)
        names = {key: CAPTIONS.get(key, chr(key).upper()) for key in keys}
        bay.note_keys.draw(c, keys, bay.tap_key, captions=names)
        # Only mirror an existing gold ring. Do not reveal an unguided answer.
        if name := s.next_pad():
            selected = keys[ord(name.lower())]
            pg.draw.rect(c.screen, GOLD, selected, 2, border_radius=4)
            marker = round(c.menu.slide(c, "next pad", selected.centerx))
            c.box((marker - 7, 678, 14, 4), GOLD)
            c.box((marker - 3, 678, 6, 4), WHITE)
        x = max(b.right for b in keys.values()) + 7
        color = "#ffb4a7" if s.next_tip == "red" else "#b0e8ff"
        board_text.show(c, (x, 680, 120, 31), f"Place {s.next_tip}", color, 19 if c.small_window else 16)
    elif group in ("aim", "scale", "pair"):
        controls, action = {"aim": (AIM, "Cancel"), "scale": (SCALE, "Time scale"), "pair": (PAIR, "Clear")}[group]
        if group == "scale":
            controls = controls.copy()
            scale = bay.displayed.scale
            for key, step in SCALE_STEPS.items():
                if shifted_scale(scale, step) == scale:
                    board_buttons.draw(c, controls.pop(key), "", picture=ARROWS[key], muted=True, hot=False, age=-1)
        bay.note_keys.draw(c, controls, bay.tap_key, captions=CAPTIONS)
        label(c, (269, 680, 90, 31), "Next pad" if group == "aim" else "Move tip")
        label(c, (451 if group == "scale" else 440, 680, 102, 31), action)
