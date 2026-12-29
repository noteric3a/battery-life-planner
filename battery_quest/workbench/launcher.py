"""The main menu and the campaign's guide gallery."""

from functools import cache, partial

import pygame as pg

from battery_quest.common import board_buttons, board_text
from battery_quest.common.console import GOLD, INK, MINT, MUTED, PANEL, SIZE, WHITE, font
from battery_quest.island.campaign import WORLD_GUIDES, WORLDS, guide_portrait, stop_name
from battery_quest.island.fixtures import capture_frame
from battery_quest.island.island_art import DEEP, EDGE, SEA, SUN, wrap
from battery_quest.island.island_labs import ALL_LEVELS
from battery_quest.island.island_parts import pixel_part
from battery_quest.paths import ASSETS
from battery_quest.sandbox import sandbox_link

HOME_CARDS = tuple(pg.Rect(152 + 328 * i, 552, 320, 58) for i in range(3))
WATCH = pg.Rect(808, 343, 320, 58)
HOME_KEYS = {
    pg.K_LEFT: pg.Rect(355, 502, 44, 39), pg.K_RIGHT: pg.Rect(402, 502, 44, 39),
    pg.K_RETURN: pg.Rect(597, 502, 86, 39), pg.K_F10: pg.Rect(767, 502, 65, 39),
}
GUIDE_KEYS = {
    pg.K_LEFT: pg.Rect(755, 72, 42, 41), pg.K_RIGHT: pg.Rect(800, 72, 42, 41),
    pg.K_UP: pg.Rect(845, 72, 42, 41), pg.K_DOWN: pg.Rect(890, 72, 42, 41),
    pg.K_SPACE: pg.Rect(1004, 72, 95, 41),
}
GUIDE_CARDS = tuple(pg.Rect(83 + i % 2 * 568, 140 + i // 2 * 194, 1114 if i == 4 else 546, 180)
                    for i in range(len(WORLDS)))
GUIDE_PARTS = (
    (4, "Red LED", "Buoy off", "Buoy lit"),
    (7, "NOT", "0 in  1 out", "1 in  0 out"),
    (39, "Red LED", "Closed", "Open"),
    (5, "Meter", "Low", "High"),
    (50, "Red LED", "Ready", "Launch"),
)


@cache
def backdrop():
    """Frame the island art and shade it behind the navigation and gallery."""
    image = pg.image.load(ASSETS / "island.png").convert()
    width, height = SIZE
    scale = max(width / image.get_width(), height / image.get_height())
    image = pg.transform.scale_by(image, scale)
    view = pg.Surface(SIZE)
    view.blit(image, image.get_rect(center=(width // 2, height // 2)))
    shade = pg.Surface((1, height), pg.SRCALPHA)
    for y in range(height):
        shade.set_at((0, y), (5, 20, 34, min(210, 36 + y // 3)))
    view.blit(pg.transform.scale(shade, SIZE), (0, 0))
    return view


def destinations(app):
    """Use the same choices for keyboard and pointer input."""
    g = app.campaign
    campaign = "Start with a guided circuit."
    if g and (g.best or g.bay.best or g.drafts.boards or g.bay.drafts.entries):
        stop = f"Level {g.bay.focus}" if g.world == 3 else stop_name(g.focus)
        campaign = f"{WORLDS[g.world]}   •   {stop}"
    sandbox = "Open your saved battery board." if app.has_battery_save else "Build freely and test battery life."
    return (
        ("Campaign", campaign, app.play_island, GOLD, INK),
        ("Sandbox", sandbox, app.open_sandbox, MINT, INK),
        ("Characters", "Meet the guides of each world.", app.show_characters, SEA, WHITE),
    )


def tap_key(app, key):
    """Use the window's normal handler, including the settings shortcut."""
    app.event(pg.event.Event(pg.KEYDOWN, key=key, mod=0))


def home_key(app, event):
    """Move the menu cursor or open its destination."""
    mod = getattr(event, "mod", 0)
    if mod & (pg.KMOD_CTRL | pg.KMOD_ALT | pg.KMOD_GUI) or (mod & pg.KMOD_SHIFT and event.key != pg.K_TAB):
        return
    if getattr(event, "repeat", False) and event.key not in (pg.K_LEFT, pg.K_RIGHT):
        return
    options = destinations(app)
    if sandbox_link.shortcut(event):
        app.canvas.press(sandbox_link.HOME.center)
        app.open_logic_board()
    elif event.key == pg.K_w:
        app.canvas.press(WATCH.center)
        app.open_watch()
    elif event.key in (pg.K_LEFT, pg.K_RIGHT, pg.K_TAB):
        back = event.key == pg.K_LEFT or (event.key == pg.K_TAB and getattr(event, "mod", 0) & pg.KMOD_SHIFT)
        app.home_index = (app.home_index + (-1 if back else 1)) % len(options)
        app.home_keys.press(app.canvas, pg.K_LEFT if back else pg.K_RIGHT)
    elif event.key in (pg.K_RETURN, pg.K_KP_ENTER):
        options[app.home_index][2]()


def home(app):
    """Open the campaign, the shared sandbox or the guide gallery."""
    c = app.canvas
    c.screen.blit(backdrop(), (0, 0))
    c.box((124, 419, 1032, 322), DEEP, EDGE)
    c.box((124, 419, 1032, 3), SUN)
    title = font(45, True).render("SIGNAL ISLAND", True, SUN)
    c.screen.blit(title, title.get_rect(center=(640, 470)))
    app.home_keys.draw(c, HOME_KEYS, partial(tap_key, app))
    size = 20 if c.small_window else 17
    for x, w, label in ((455, 135, "Choose mode"), (692, 68, "Open"), (841, 98, "Settings")):
        board_text.show(c, (x, 502, w, 38), label, WHITE, size)
    for i, (label, description, action, fill, ink) in enumerate(destinations(app)):
        rect = HOME_CARDS[i]
        selected = i == app.home_index
        c.game_button(rect, label, action, fill, ink, hot=selected, primary=selected,
                      picture=("map", "battery", "guides")[i])
        board_text.show(c, (rect.x, 620, rect.width, 34), description, MUTED, size, centered=True)
    x = round(c.menu.slide(c, "home", HOME_CARDS[app.home_index].centerx))
    c.box((x - 32, 616, 64, 4), GOLD)
    c.box((x - 10, 616, 20, 4), WHITE)
    sandbox_link.home_link(app)
    c.game_button(WATCH, "Battery Watch", app.open_watch, MINT, INK, picture="ferry", shortcut="W")


def try_part(app, index):
    """Operate a miniature display. Nothing here changes the saved circuits."""
    if index < len(GUIDE_CARDS) - 1:
        app.guide_column = index % 2
    app.guide_index = index
    app.guide_keys.press(app.canvas, pg.K_SPACE)
    app.guide_inputs[index] = not app.guide_inputs[index]
    if not app.canvas.reduced_motion:
        app.guide_changed[index] = app.canvas.animation_time


def guide_key(app, event):
    key, mod = event.key, getattr(event, "mod", 0)
    if mod & (pg.KMOD_CTRL | pg.KMOD_ALT | pg.KMOD_GUI) or (mod & pg.KMOD_SHIFT and key != pg.K_TAB):
        return True
    if key == pg.K_TAB and getattr(event, "repeat", False):
        return True
    i = app.guide_index
    if key in (pg.K_LEFT, pg.K_RIGHT, pg.K_TAB):
        backwards = key == pg.K_LEFT or mod & pg.KMOD_SHIFT
        app.guide_index = (i + (-1 if backwards else 1)) % len(GUIDE_CARDS)
        app.guide_keys.press(app.canvas, pg.K_LEFT if backwards else pg.K_RIGHT)
    elif key in (pg.K_UP, pg.K_DOWN):
        last = len(GUIDE_CARDS) - 1
        # The last card spans both columns. Return to the card directly above it.
        if key == pg.K_DOWN:
            app.guide_index = min(last, i + 2)
        elif i == last:
            app.guide_index = last - 2 + app.guide_column
        elif i >= 2:
            app.guide_index -= 2
        edge = "Top" if key == pg.K_UP else "End"
        app.guide_keys.press(app.canvas, key, edge if app.guide_index == i else "")
    elif key in (pg.K_SPACE, pg.K_RETURN, pg.K_KP_ENTER):
        if not getattr(event, "repeat", False):
            try_part(app, i)
    else:
        return False
    if app.guide_index < len(GUIDE_CARDS) - 1:
        app.guide_column = app.guide_index % 2
    return True


def guide_part(app, index, rect, accent):
    """Use the same pixel parts and enable lamp as the actual breadboard."""
    c = app.canvas
    number, label, off, on = GUIDE_PARTS[index]
    part = next(m for m in ALL_LEVELS[number].modules if m.label == label)
    active = app.guide_inputs[index]
    age = c.animation_time - app.guide_changed.get(index, -1)
    frame = 0 if c.reduced_motion else capture_frame(age)
    value = c.menu.slide(c, ("guide", index), int(active))
    if part.enable:
        state = (not active, active, True)
    elif label == "Meter":
        state = (active, round(16 * value))
    else:
        state = (active, frame)
    sprite = pixel_part(part, state, 2)
    x, y = rect.right - 71, rect.y + 12
    panel = pg.Rect(x - 58, y, 116, 64)
    c.box(panel, DEEP, accent if active else EDGE)
    c.screen.blit(sprite, sprite.get_rect(center=(x, y + 21)))
    if not c.reduced_motion and 0 <= age < .3:
        board_buttons.rim_flash(c, panel, age / .3)
        if part.enable:
            # Trace from input to output below the bits without covering the enable light.
            dx = round(62 * age / .3)
            c.box((x - 35 + dx, y + 35, 8, 2), SUN)
            c.box((x - 33 + dx, y + 35, 4, 2), WHITE)
    shift = round(11 * value)
    c.box((x - 47, y + 47, 23, 9), accent if active else EDGE)
    c.box((x - 45 + shift, y + 44, 8, 15), WHITE)
    board_text.show(c, (x - 21, y + 40, 76, 22), on if active else off,
                    accent if active else WHITE, 16, centered=True)


def characters(app):
    """Introduce the guide and teaching focus of each campaign world."""
    c = app.canvas
    c.screen.blit(backdrop(), (0, 0))
    c.box((54, 44, 1172, 696), DEEP, EDGE)
    c.game_button((83, 72, 149, 41), "Home [Esc]", app.home_screen, picture="back")
    c.text("Characters", 251, 81, 24, SUN, True)
    notice = app.guide_keys.draw(c, GUIDE_KEYS, partial(tap_key, app))
    size = 19 if c.small_window else 17
    board_text.show(c, (516, 72, 230, 41), "Click a card to try its part", WHITE, size)
    board_text.show(c, (939, 72, 60, 41), notice or "Move", SUN if notice else WHITE, size)
    board_text.show(c, (1108, 72, 89, 41), "Switch", WHITE, size)
    guides = (
        ("#78e7c3", "Come aboard! I’ll run our line out from the battery, past the switch and lamp, and home again."),
        ("#a0efa1", "A hunch. A gate. A quick test. I’ll count in binary and see which signal gets through my selector."),
        ("#ffb1bf", "Places, please. I’ll power and program our controller. On my count, the clock stores a bit."),
        ("#87d4ff", "I clip on my leads and take a reading. Volts, current, a trace on the scope. Then I track down the fault."),
        ("#7cffe0", "Six! Seven! I’ll catch changes, save a distress call and steer the sky ferry by two orbit lights."),
    )
    for i, (world, name, (accent, description)) in enumerate(
        zip(WORLDS, WORLD_GUIDES, guides, strict=True)
    ):
        rect = GUIDE_CARDS[i]
        x, y, width, _ = rect
        c.targets.append((rect, partial(try_part, app, i)))
        selected = app.guide_index == i
        c.box(rect, PANEL, SUN if selected else EDGE)
        c.box((x, y, width, 3), accent)
        c.box((x + 12, y + 13, 154, 154), DEEP)
        guide_portrait(c, name, x + 89, y + 154, 116, c.motion_time or 0)
        c.text(world, x + 185, y + 18, 15, accent, True)
        size = 21 if font(21).size(name)[0] <= width - 323 else 19
        c.text(name, x + 185, y + 48, size, WHITE)
        wrap(c, description, (x + 185, y + 83, width - 204, 91), size=17, color=MUTED)
        guide_part(app, i, rect, accent)
        if rect.collidepoint(c.pointer):
            pg.draw.rect(c.screen, WHITE, rect, 2)
    target = GUIDE_CARDS[app.guide_index]
    choice = c.menu.slide(c, "guide", app.guide_index)
    half = 45 - round(38 * min(1, abs(app.guide_index - choice)))
    c.box((target.x + 89 - half, target.bottom + 3, half * 2, 5), SUN)
