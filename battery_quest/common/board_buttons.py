"""Raised controls for the breadboard. The art travels inside a fixed hit area."""

from functools import lru_cache

import pygame as pg

from battery_quest.common.button_art import WIDTH, icon, letters
from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE, font


RIM = "#071528"
NAVY = "#102443"
ICE = "#9ee7fa"
DUSK = "#192f44"
# face, top edge, left edge, shadow, lower lip
KEYS = {
    TILE: ("#275071", "#7eaec8", "#507fa4", "#1c385d", "#112a49"),
    MINT: ("#66e3ae", "#d2ffcf", "#9af6c3", "#37c18b", "#167967"),
    ICE: ("#7ed1f3", "#d4faff", "#adf3ff", "#4cadd9", "#28668b"),
    GOLD: ("#ffcf63", "#fff3ae", "#ffe59d", "#f2a142", "#a05a36"),
    DUSK: (DUSK, "#415971", "#324a60", "#15283e", "#0c2032"),
}
PICTURES = {
    "+ Board": "plus", "− Board": "minus",
    "< Map": "back", "< Home": "back", "< Sandbox": "back",
    "Undo": "undo", "Redo": "redo", "Clear wires": "erase", "Clear tips": "tips",
    "Save": "save", "Run test   >": "bolt", "Run circuit   >": "bolt",
    "Parts & tools   F2": "parts", "Log reading    [Enter]": "log",
    "Field guide [F1]": "book", "Wiring guide": "book", "Swap tips [S]": "swap",
}
# Dynamic values, units and prose retain their normal capitalization and typeface.
NORMAL = ("mA", "ms/", "Hz", "mV", "kΩ", "Vpp", "mW", "µ", "Ω", " / ")
CHECK_ACTIONS = {"Run circuit", "Check circuit", "Finish level", "Log reading", "Check task"}


def mix(color, other, amount):
    return pg.Color(color).lerp(pg.Color(other), amount)


@lru_cache(maxsize=96)
def tones(fill):
    if fill in KEYS:
        return KEYS[fill]
    return fill, mix(fill, WHITE, .58), mix(fill, WHITE, .32), mix(fill, RIM, .18), mix(fill, RIM, .44)


def step(screen, box, color, cut):
    """Two square steps on each corner, including the four-pixel shadow."""
    x, y, w, h = box
    screen.fill(color, (x + cut, y, w - cut * 2, h))
    screen.fill(color, (x, y + cut, w, h - cut * 2))
    if cut > 2:
        screen.fill(color, (x + 2, y + 2, w - 4, h - 4))


@lru_cache(maxsize=384)
def shell(size, fill, hover, depth):
    w, h = size
    surface = pg.Surface(size, pg.SRCALPHA)
    base, light, edge, shade, foot = tones(fill)
    if hover:
        base = mix(base, "#ebfffa", .12)
    box = surface.get_rect()
    step(surface, box, "#ffdb76" if hover else RIM, 5)
    step(surface, box.inflate(-4, -4), foot, 3)
    cap = pg.Rect(2, 2 + depth, w - 4, h - 7)
    step(surface, cap, shade, 3)
    step(surface, cap.inflate(0, -2).move(0, -1), base, 3)
    surface.fill(edge, (2, cap.y + 3, 2, cap.h - 6))
    surface.fill(edge, (4, cap.y + 1, 2, 3))
    surface.fill(light, (6, cap.y, w - 12, 2))
    surface.fill(shade, (w - 4, cap.y + 3, 2, cap.h - 6))
    if w >= 38:
        surface.fill("#f1ffff" if hover else light, (7, cap.y + 2, 6, 2))
        surface.fill(light, (15, cap.y + 2, 2, 2))
    return surface


def caption(text, ink, width, height, shadow, primary=False):
    """Keep the two-pixel strokes intact. Retain the full text on narrow controls."""
    label = " ".join(text.split())
    upper = label.upper()
    if (height >= 27 and upper and not any(part in text for part in NORMAL)
            and all(ch in WIDTH[0] for ch in upper)):
        if primary and height >= 39 and font(16, True).size(upper)[0] <= width:
            return font(16, True).render(upper, False, ink)
        for compact, gap in ((0, 2), (1, 2), (1, 1)):
            if sum(WIDTH[compact][ch] for ch in upper) + gap * (len(upper) - 1) <= width:
                return letters(upper, ink, shadow, gap, compact)
    size = 16
    while size > 14 and font(size).size(label)[0] > width:
        size -= 1
    return font(size).render(label, True, ink)


def rim_flash(c, rect, t):
    """Split a press into two pixel highlights that stay inside the bevel."""
    span = max(0, rect.w // 2 - 10)
    dx = round(span * (1 - (1 - t) ** 2))
    size = 2 if t < .75 else 1
    for direction, tint in ((-1, GOLD), (1, MINT)):
        x = rect.centerx + direction * dx
        c.box((x - 2 * size, rect.y + 1, 4 * size, 2), WHITE)
        c.box((x - size, rect.y, 2 * size, 4), tint)
        c.box((x - 2 * size, rect.bottom - 3, 4 * size, 2), tint)


def face_depth(age, active=False, muted=False):
    """Keep movable artwork and the bevel on the same pixel row."""
    depth = 2 if muted else int(bool(active))
    if age is not None and 0 <= age < .14:
        # Settle at the selected depth without popping up and dropping back down.
        depth = max(depth, (3, 3, 2, 1)[min(3, int(age / .035))])
    return depth


def draw(c, rect, label, fill=TILE, ink=WHITE, *, picture=None, fold=0, swatch=None,
         hot=None, age=None, primary=False, active=False, progress=False, muted=False, shortcut=None):
    """Frame a game action. Icons yield space to instructions, never the reverse."""
    if hot is None:
        hot = rect.collidepoint(c.pointer)
    if age is None and c.press_point and rect.collidepoint(c.press_point):
        age = c.press_age
    if c.reduced_motion:
        age = None
    depth = face_depth(age, active, muted)
    fill = ICE if active else fill
    ink = NAVY if active or ink == INK else ink
    if muted:
        fill, ink = DUSK, "#a4bccf"
    shadow = ink == WHITE and fill == TILE
    if shadow:
        ink = "#f5fbff"
    c.screen.blit(shell(rect.size, fill, hot, depth), rect)
    check = label.removesuffix("   >") in CHECK_ACTIONS
    if check or label in ("Undo", "Redo", "Clear wires"):
        # The same key can change from Check to Finish when the probe lands.
        ready = c.menu.slide(c, ("ready", rect.topleft, "check" if check else label), int(not muted))
        if not muted and 0 <= ready < 1 and not c.reduced_motion:
            c.box((rect.x + 6 + round((rect.w - 25) * ready), rect.y + 2 + depth, 13, 2), MINT)
    hover = int(hot) if c.reduced_motion else c.menu.slide(c, ("key", rect.topleft), int(hot))
    # A dropdown's handle settles on the fourth 35 ms step. Finish its
    # highlight then, leaving only the drawer in motion as it slides open.
    flash_time = .14 if fold else .22
    if age is not None and 0 <= age < flash_time:
        rim_flash(c, rect, age / flash_time)
    elif 0 < hover < 1 and rect.w > 40:
        shine = rect.x + 6 + round((rect.w - 26) * hover)
        c.box((shine, rect.y + 2 + depth, 14, 2), "#ffffe2")
    if not label:
        if picture:
            emblem = icon(picture, muted)
            center = (rect.centerx, rect.centery - 1 + depth)
            c.screen.blit(emblem, emblem.get_rect(center=center))
        return
    if label.endswith("   >") and fill == MINT and rect.width >= 280:
        primary = True
        picture = picture or "bolt"
    # Keep a single clear label on narrow history keys. At half size, an
    # extra icon would leave only a pixel between the lettering and the rim.
    compact_edit = rect.w <= 92 and label in ("Undo", "Redo", "Clear wires")
    if compact_edit:
        label = "Clear" if label == "Clear wires" else label
    else:
        picture = picture or PICTURES.get(label)
    board_key = picture in ("plus", "minus")
    if board_key:
        full_label, label = label, "Board"
    if picture == "back":
        label = label.removeprefix("< ")
    if picture == "erase" and label == "Clear wires":
        label = "Clear"
    if label.endswith("   >") and (primary or picture == "bolt"):
        label = label[:-4]
        primary = True
    emblem = icon(picture, muted and picture != "pause") if picture else None
    y = rect.centery - 1 + depth - (2 if progress else 0)
    section = rect.inflate(-12, 0)
    if fold:
        for i, width in enumerate((10, 6, 2)):
            c.box((rect.right - 14 - width // 2, y - 1 + (i - 1) * fold * 3, width, 3), ink)
        section.width -= 16
    if swatch:
        # A little spool with an insulated jacket and two bright metal rims.
        x = section.x + 4
        c.box((x, y - 8, 19, 16), RIM)
        c.box((x + 2, y - 7, 15, 14), swatch)
        for dx in (0, 15):
            c.box((x + dx, y - 10, 4, 20), "#b2d9f3", NAVY)
        for dx in (5, 9, 13):
            c.box((x + dx, y - 6, 1, 12), mix(swatch, WHITE, .48))
        section.x += 28
        section.width -= 28
    if primary and rect.w >= 220 and not shortcut:
        chevron_left = rect.right - 36
        shift = round(4 * hover)
        for dx in (0, 9):
            x = chevron_left + dx + shift
            for i in range(5):
                c.box((x + 3 * (2 - abs(2 - i)), y - 7 + i * 3, 5, 3), ink)
        # Leave the same gap before the chevrons as after the left icon.
        section.width = min(section.width - 24, chevron_left - 8 - section.left)
    if shortcut and not muted:
        key = font(17).render(shortcut, True, WHITE)
        cap = key.get_rect(midright=(section.right - 12, y)).inflate(12, 5)
        c.box(cap, NAVY)
        c.box((cap.x + 3, cap.y + 2, cap.w - 6, 2), "#6f91ae")
        c.screen.blit(key, key.get_rect(center=cap.center))
        section.width = cap.left - section.x - 8
    gap = 8 if rect.w >= 135 else 4
    space = (emblem.get_width() + gap) if emblem else 0
    text = caption(label, ink, section.width - space, rect.h, shadow, primary)
    if space and text.get_width() + space > section.width:
        emblem, space = None, 0
        if board_key:
            label = full_label
        text = caption(label, ink, section.width, rect.h, shadow, primary)
    x = section.centerx - (text.get_width() + space) // 2
    if emblem:
        lift = round(2 * hover) if depth == 0 else 0
        c.screen.blit(emblem, (x, y - emblem.get_height() // 2 - lift))
    c.screen.blit(text, (x + space, y - text.get_height() // 2))
