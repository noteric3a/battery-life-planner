"""The main menu and the campaign's guide gallery."""

from functools import cache

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, MUTED, PANEL, SIZE, WHITE, font
from battery_quest.island.campaign import WORLD_GUIDES, WORLDS, guide_portrait
from battery_quest.island.island_art import DEEP, EDGE, SEA, SUN, center, wrap
from battery_quest.paths import ASSETS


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


def home(app):
    """Open the campaign, the shared sandbox or the guide gallery."""
    c = app.canvas
    c.screen.blit(backdrop(), (0, 0))
    c.box((124, 419, 1032, 257), DEEP, EDGE)
    c.box((124, 419, 1032, 3), SUN)
    title = font(45, True).render("SIGNAL ISLAND", True, SUN)
    c.screen.blit(title, title.get_rect(center=(640, 470)))
    destinations = (
        ("Campaign", "Follow the breadboard adventure.", app.play_island, GOLD, INK),
        ("Sandbox", "Build freely and test battery life.", app.open_sandbox, MINT, INK),
        ("Characters", "Meet the guides of each world.", app.show_characters, SEA, WHITE),
    )
    for i, (label, description, action, fill, ink) in enumerate(destinations):
        x = 152 + i * 328
        c.button((x, 552, 320, 58), label, action, fill, ink)
        center(c, description, (x + 160, 634), 16, MUTED)


def characters(app):
    """Introduce the guide and teaching focus of each campaign world."""
    c = app.canvas
    c.screen.blit(backdrop(), (0, 0))
    c.box((54, 44, 1172, 696), DEEP, EDGE)
    c.button((83, 72, 109, 41), "< Home", app.home_screen)
    c.text("Characters", 222, 78, 29, SUN, True)
    guides = (
        ("#78e7c3", "Come aboard! I’ll run our line out from the battery, past the switch and lamp, and home again."),
        ("#a0efa1", "A hunch. A gate. A quick test. I’ll count in binary and see which signal gets through my selector."),
        ("#ffb1bf", "Places, please. I’ll power and program our controller. On my count, the clock stores a bit."),
        ("#87d4ff", "I clip on my leads and take a reading. Volts, current, a trace on the scope. Then I track down the fault."),
    )
    for i, (world, name, (accent, description)) in enumerate(
        zip(WORLDS, WORLD_GUIDES, guides, strict=True)
    ):
        x, y = 83 + i % 2 * 568, 147 + i // 2 * 273
        c.box((x, y, 546, 250), PANEL, EDGE)
        c.box((x, y, 546, 3), accent)
        c.box((x + 15, y + 18, 181, 214), DEEP)
        guide_portrait(c, name, x + 105, y + 213, 137, 0)
        c.text(world, x + 214, y + 42, 15, accent, True)
        c.text(name, x + 214, y + 74, 21, WHITE, width=315)
        wrap(c, description, (x + 214, y + 119, 305, 104), size=17, color=MUTED)
