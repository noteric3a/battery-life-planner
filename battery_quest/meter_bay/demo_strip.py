"""Large instrument actions and probe diagrams above the example circuit."""

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.button_art import icon
from battery_quest.common.console import INK, MINT, TILE, WHITE, font
from battery_quest.island.guide_buttons import keycap
from battery_quest.island.island_art import DEEP, FOAM, SUN, center
from battery_quest.meter_bay.bench_board import pad
from battery_quest.meter_bay.rooftop import EDGE, PANEL

RED = "#ffaba0"
STEPS = tuple(pg.Rect(446 + i * 164, 89, 124, 48) for i in range(3))


def action(c, rect, caption, picture, *, exit_demo=False):
    """Use the same keycaps and press depth as the guide below the board."""
    fill, ink = (TILE, WHITE) if exit_demo else (MINT, INK)
    board_buttons.draw(c, rect, "", fill)
    pressed = not c.reduced_motion and c.press_point and rect.collidepoint(c.press_point)
    depth = board_buttons.face_depth(c.press_age if pressed else None)
    label, shortcut = caption[:-1].rsplit(" [", 1)
    cap = keycap(shortcut)
    image = pg.transform.scale_by(icon(picture), 1.5)
    room = rect.w - cap.get_width() - 28
    if image.get_width() + 8 + font(22).size(label)[0] <= room:
        room -= image.get_width() + 8
    else:
        image = None
    size = 26
    while size > 18 and font(size).size(label)[0] > room:
        size -= 1
    word = font(size).render(label, True, ink)
    parts = (image, word, cap) if image else (word, cap)
    width = sum(p.get_width() for p in parts) + 8 * (len(parts) - 1)
    x = rect.centerx - width // 2
    for part in parts:
        c.screen.blit(part, part.get_rect(midleft=(x, rect.centery - 2 + depth)))
        x += part.get_width() + 8


def probe(c, x, name, tip, picture, color, motion):
    """Read the actual demo contacts, including the spare strip in resistance mode."""
    label = next((k for k in "+-AB" if pad(k) == tip), "empty") if tip else "free"
    image = pg.transform.scale_by(icon(picture), 2)
    lift = round(8 * (1 - motion.progress(name.lower())))
    c.screen.blit(image, image.get_rect(center=(x, 113 - lift)))
    center(c, name, (x + 57, 113), 23, color)
    size = 26 if len(label) == 1 else 21
    center(c, label.replace("-", "−"), (x + 129, 113), size, WHITE)


def current_index(s):
    """Treat the two different uses of P as separate steps."""
    step = s.current_step()
    return {"swap": 1, "log": 3, "power": 0 if s.powered else 2}[step]


def current_steps(c, s, t):
    """The same two keys do three jobs. Highlight the next safe action."""
    index = current_index(s)
    for i, (shortcut, label) in enumerate((("P", "Off"), ("S", "Swap"), ("P", "On"))):
        x = STEPS[i].x
        ink = MINT if i < index else SUN if i == index else FOAM
        hot = i == index and STEPS[i].collidepoint(c.pointer)
        c.box(STEPS[i], "#305675" if hot else DEEP, WHITE if hot else ink)
        if i < index:
            pg.draw.lines(c.screen, MINT, False, ((x + 13, 113), (x + 21, 121), (x + 35, 105)), 4)
        else:
            cap = keycap(shortcut)
            c.screen.blit(cap, cap.get_rect(center=(x + 24, 113)))
        center(c, label, (x + 82, 113), 24, ink)
        if i < 2:
            arrow = icon("forward")
            c.screen.blit(arrow, arrow.get_rect(center=(x + 144, 113)))
        if i == index:
            width = 124 if c.reduced_motion else round(124 * min(1, t / .32))
            c.box((x, 139, width, 4), SUN)
        elif not c.reduced_motion and c.press_point and STEPS[i].collidepoint(c.press_point):
            board_buttons.rim_flash(c, STEPS[i], min(1, c.press_age / .22))


def draw(c, s, reading, page, caption, motion, t):
    c.box((18, 78, 905, 70), PANEL, EDGE)
    for x in (207, 421):
        c.box((x, 93, 2, 40), EDGE)
    probe(c, 44, "Red", s.red, "probe", RED, motion)
    probe(c, 241, "Black", s.black, "probe_black", FOAM, motion)
    if s.mode == "mA" and page == 2:
        current_steps(c, s, t)
    elif s.mode == "V" and page:
        red, black = reading.tip_volts
        values = ((493, f"{red:g} V", RED), (565, "−", WHITE), (641, f"{black:g} V", FOAM),
                  (719, "=", WHITE), (820, f"{reading.value:g} V".replace("-", "−"), MINT))
        for x, value, ink in values:
            center(c, value, (x, 113), 32, ink)
    else:
        size = 26
        while size > 18 and font(size).size(caption)[0] > 472:
            size -= 1
        center(c, caption, (672, 113), size, MINT)
