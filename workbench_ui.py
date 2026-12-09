"""Home, component library, tutorial and rail supply controls."""

import textwrap
from functools import lru_cache
from math import log10

import pygame as pg

from battery_view import draw_pack
from bench_view import component_image
from console import GOLD, INK, LINE, MINT, MUTED, PANEL, TILE, WHITE, pager
from wiring import BATTERIES, BOARDS, Feed, pins


def home(app):
    c = app.canvas
    c.box((96, 172, 1088, 464), PANEL, LINE)
    c.text("Breadboard lab", 154, 236, 31, WHITE, True)
    c.text("Build a circuit and see how long its battery will last.", 156, 298, 20, MUTED)
    for i, (caption, callback) in enumerate(
        (("Create", app.create_board), ("Open previous", app.restore), ("Demo", app.demo))
    ):
        c.button(
            (156, 367 + i * 65, 350, 45), caption, callback, MINT if not i else TILE, INK if not i else WHITE
        )
    draw_pack(c, (730, 207, 320, 372), BATTERIES["Adafruit #328"], "Adafruit #328")


def category(part):
    if part.art in BOARDS:
        return "Boards"
    if part.art in {"led", "green_led"}:
        return "LEDs"
    if part.art in {"resistor", "capacitor"}:
        return "Passives"
    return "Sensors"


def title(name, part):
    return {"led": "Red LED · WP7113ID"}.get(part.art, name)


@lru_cache(maxsize=128)
def part_icon(art, ohms, size):
    image, _ = component_image(art, True, ohms=ohms)
    sprite = image.subsurface(image.get_bounding_rect())
    bounds = sprite.get_rect().fit(pg.Rect((0, 0), size))
    return pg.transform.smoothscale(sprite, bounds.size)


def draw_part_icon(c, part, rect):
    image = part_icon(part.art, part.ohms, rect.size)
    c.screen.blit(image, image.get_rect(center=rect.center))


def catalog(app):
    c = app.canvas
    items = [(n, p) for n, p in app.catalog.items() if app.category == "All" or category(p) == app.category]
    c.box((24, 178, 211, 357), PANEL, LINE)
    c.text("Components", 36, 197, 12, WHITE, True)
    c.text(f"{app.category}   /   Drag to place", 36, 221, 13, MUTED)
    hover = None
    for i, (name, part) in enumerate(items[app.library_page * 6 : app.library_page * 6 + 6]):
        rect = pg.Rect(34, 247 + i * 39, 191, 35)
        active = rect.collidepoint(app.bench.pointer)
        c.box(rect, TILE, MINT if active else None)
        draw_part_icon(c, part, pg.Rect(rect.x + 4, rect.y + 5, 32, 25))
        c.text(title(name, part), rect.x + 42, rect.y + 1, 13, WHITE, width=145)
        detail = {"resistor": "Axial metal film", "capacitor": "Ceramic bypass"}.get(
            part.art, f"{part.active_ma:g} mA active"
        )
        c.text(detail, rect.x + 42, rect.y + 18, 12, MUTED, width=145)
        c.targets.append((rect, lambda n=name: app.pick_part(n)))
        if active:
            hover = name, part
    c.button((151, 495, 74, 28), "Custom", app.custom)
    pager(c, 34, 496, len(items), 6, app.library_page, lambda n: setattr(app, "library_page", n))
    return hover


def meter(c, y, name, value, fraction):
    c.text(name, 1014, y, 13, MUTED)
    c.text(value, 1133, y, 13, WHITE)
    for i in range(12):
        c.box((1015 + i * 18, y + 23, 15, 6), MINT if i < round(12 * fraction) else LINE)


def sidebar(app, hover):
    c = app.canvas
    c.box((992, 178, 264, 451), PANEL, LINE)
    c.text("Library", 1013, 197, 13, MINT, True)
    for i, name in enumerate(("All", "Boards", "Sensors", "LEDs", "Passives")):
        x, y = 1007 + (i % 3) * 80, 229 + (i // 3) * 37
        on = name == app.category
        c.button(
            (x, y, 76, 29),
            name,
            lambda n=name: app.filter_parts(n),
            MINT if on else TILE,
            INK if on else WHITE,
        )
    c.text("Part stats", 1014, 328, 12, GOLD, True)
    ref = app.bench.selected
    if not hover and ref in app.board and app.board[ref].profile:
        hover = app.board[ref].label, app.board[ref].profile
    if not hover:
        c.text("Hover over a library part", 1014, 369, 16)
        c.text("to inspect its capabilities.", 1014, 393, 16)
        return
    name, part = hover
    draw_part_icon(c, part, pg.Rect(1013, 351, 56, 40))
    c.text(title(name, part), 1078, 362, 15, WHITE, width=168)
    contacts = pins(part.art)
    value = f"{part.active_ma:g} mA"
    fraction = min(1, log10(1 + part.active_ma) / 2)
    label = "Active draw"
    if part.art == "resistor":
        label, value, fraction = "Resistance", f"{part.ohms:g} Ω", min(1, log10(part.ohms) / 4)
    if part.art == "capacitor":
        label, value, fraction = "Capacitance", "100 nF", 1
    meter(c, 407, label, value, fraction)
    meter(c, 452, "Pins", str(len(contacts)), min(1, len(contacts) / 40))
    abilities = {
        "pico": "RP2040 controller with PWM, I²C and SPI.",
        "nano": "ATmega328P controller with analog inputs and PWM.",
        "esp32": "Wi-Fi and Bluetooth microcontroller.",
        "bme280": "Measures humidity, air pressure and temperature over I²C.",
        "tmp117": "Precision digital temperature sensor with I²C output.",
        "led": "Red light indicator. Connect A to the driver and K to return.",
        "green_led": "Green light indicator. Connect A to the driver and K to return.",
    }
    details = abilities.get(part.art, part.basis)
    for i, line in enumerate(textwrap.wrap(details, 32)[:5]):
        c.text(line, 1014, 508 + i * 19, 13, MUTED)


LESSONS = [
    (
        "Follow the power",
        "Trace the two leads at the right of the top rails. Hover over a wire to highlight its path.",
        (869, 183, 103, 55),
    ),
    (
        "Explore a part",
        "Select the Pico body, then Pinout to inspect its GPIO. The red LED is wired to GP15.",
        (338, 274, 415, 181),
    ),
    (
        "Build a branch",
        "Choose LEDs or Passives in the library. Drag a part onto open holes and click two contacts to wire it.",
        (991, 176, 266, 137),
    ),
    (
        "Run the board",
        "Run test plots remaining energy. Use 2× to speed it up, then Next for battery fit.",
        (806, 592, 155, 35),
    ),
]


def tutorial(app):
    c = app.canvas
    title_text, text, rect = LESSONS[app.lesson]
    pg.draw.rect(c.screen, GOLD, rect, 3, border_radius=4)
    c.box((24, 646, 1232, 84), PANEL, GOLD)
    c.text(f"Demo {app.lesson + 1}/4   {title_text}", 42, 660, 13, GOLD, True)
    c.text(text, 42, 691, 15, WHITE, width=895)
    c.button((962, 669, 111, 34), "Skip tutorial", lambda: setattr(app, "lesson", None))
    c.button((1087, 669, 151, 34), "Finish" if app.lesson == 3 else "Next lesson", app.next_lesson, MINT, INK)


def supplies_screen(app):
    c, layout = app.canvas, app.board.wiring
    c.text("Power supplies", 32, 126, 20, WHITE, True)
    c.button((1028, 115, 218, 36), "<  Workbench", app.back)
    c.text(
        "Each regulated output adds positive and return leads to a rail pair. All outputs use the scenario battery.",
        34,
        181,
        17,
        MUTED,
    )
    c.button((34, 225, 175, 36), "+  Add output", lambda: app.edit_feed(None), MINT, INK)
    items = list(layout.feeds.items())
    app.feed_page = min(app.feed_page, max(0, (len(items) - 1) // 6))
    pager(c, 252, 228, len(items), 6, app.feed_page, lambda n: setattr(app, "feed_page", n))
    for i, (key, feed) in enumerate(items[app.feed_page * 6 : app.feed_page * 6 + 6]):
        y = 287 + i * 61
        c.box((34, y, 1210, 51), PANEL, LINE)
        c.text(feed.name, 52, y + 14, 17, WHITE, width=280)
        c.text(f"Board {feed.page + 1} · {'bottom' if feed.lower else 'top'} rails", 345, y + 15, 15, MUTED)
        voltage = f"{feed.voltage:g} V" if feed.voltage else "Scenario rail voltage"
        c.text(voltage, 595, y + 15, 15, MINT)
        c.button((863, y + 9, 110, 31), "Show rails", lambda p=feed.page: app.show_rails(p))
        c.button((984, y + 9, 110, 31), "Configure", lambda k=key: app.edit_feed(k))
        c.button((1105, y + 9, 122, 31), "Remove", lambda k=key: app.remove_feed(k))


def next_feed(layout):
    occupied = {(f.page, f.lower) for f in layout.feeds.values()}
    page, lower = next(
        (page, lower)
        for page in range(len(occupied) + 1)
        for lower in (False, True)
        if (page, lower) not in occupied
    )
    i = 1
    while f"S{i}" in layout.feeds:
        i += 1
    return f"S{i}", Feed(f"Output {i}", page, lower)
