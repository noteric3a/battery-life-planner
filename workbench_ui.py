"""Home, component library, tutorial and rail supply controls."""

import textwrap
from functools import lru_cache
from math import log10

import pygame as pg

from battery_packs import pack_name
from battery_view import draw_pack
from bench_view import BAND_COLORS, component_image, molded_board, resistor_bands
from console import GOLD, INK, LINE, MINT, MUTED, PANEL, TILE, WHITE, font, pager
from wiring import BATTERIES, BOARDS, LOWER_PLUS, TOP_PLUS, Feed, pins


def home(app):
    c = app.canvas
    c.box((96, 172, 1088, 464), PANEL, LINE)
    c.text("Breadboard lab", 154, 236, 31, WHITE, True)
    c.text("Build a circuit and see how long its battery will last.", 156, 298, 20, MUTED)
    for i, (caption, callback) in enumerate(
        (("Create", app.create_board), ("Open previous", app.restore), ("Demo", app.demo))
    ):
        c.button(
            (156, 367 + i * 65, 350, 45),
            caption,
            callback,
            MINT if not i else TILE,
            INK if not i else WHITE,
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
    return {"led": "Red LED WP7113ID", "green_led": "Green LED WP7113GD"}.get(part.art, name)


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
        draw_part_icon(c, part, pg.Rect(rect.x + 3, rect.y + 5, 28, 25))
        c.text(title(name, part), rect.x + 35, rect.y, 14, WHITE, width=154)
        detail = {"resistor": "Axial metal film", "capacitor": "Ceramic bypass"}.get(
            part.art, f"{part.active_ma:g} mA active"
        )
        c.text(detail, rect.x + 35, rect.y + 17, 14, MUTED, width=154)
        c.targets.append((rect, lambda n=name: app.pick_part(n)))
        if active:
            hover = name, part
    c.button((151, 495, 74, 28), "Custom", app.custom)
    pager(c, 34, 496, len(items), 6, app.library_page, lambda n: setattr(app, "library_page", n))
    return hover


@lru_cache(maxsize=12)
def edit_icon(label):
    """Small pixel-art tools, drawn once on a transparent 26-pixel grid."""
    icon = pg.Surface((26, 26), pg.SRCALPHA)
    if label in ("Zoom out", "Zoom in"):
        pg.draw.circle(icon, WHITE, (10, 10), 7, 2)
        pg.draw.line(icon, WHITE, (15, 15), (23, 23), 4)
        pg.draw.line(icon, MINT, (6, 10), (14, 10), 2)
        if label == "Zoom in":
            pg.draw.line(icon, MINT, (10, 6), (10, 14), 2)
        return icon
    if label in ("Undo", "Redo"):
        pg.draw.lines(
            icon, WHITE, False, [(5, 9), (15, 9), (19, 10), (21, 13), (21, 17), (19, 20), (16, 21)], 3
        )
        pg.draw.polygon(icon, WHITE, [(2, 9), (10, 2), (10, 16)])
        return pg.transform.flip(icon, label == "Redo", False)
    if label == "Rotate":
        pg.draw.lines(icon, WHITE, False, [(3, 13), (3, 8), (7, 4), (15, 4), (19, 7), (20, 10)], 2)
        pg.draw.polygon(icon, WHITE, [(15, 9), (24, 8), (21, 15)])
        pg.draw.polygon(icon, MINT, [(5, 18), (10, 13), (17, 20), (12, 25)], 2)
    if label == "Box select":
        for offset in (3, 10, 17):
            for edge in (3, 21):
                pg.draw.line(icon, WHITE, (offset, edge), (offset + 4, edge), 2)
                pg.draw.line(icon, WHITE, (edge, offset), (edge, offset + 4), 2)
        pg.draw.polygon(icon, MINT, [(12, 10), (12, 21), (15, 18), (18, 24), (21, 22), (18, 17), (22, 17)])
    if label == "Delete":
        pg.draw.rect(icon, WHITE, (6, 8, 14, 15), 2, border_radius=2)
        pg.draw.line(icon, WHITE, (3, 6), (22, 6), 2)
        pg.draw.rect(icon, WHITE, (10, 2, 7, 5), 2)
        for x in (10, 15):
            pg.draw.line(icon, WHITE, (x, 11), (x, 19), 2)
    if label == "Paste":
        pg.draw.rect(icon, WHITE, (4, 5, 16, 19), 2, border_radius=2)
        pg.draw.rect(icon, MINT, (8, 2, 8, 5), border_radius=1)
        pg.draw.rect(icon, TILE, (11, 11, 12, 14))
        pg.draw.rect(icon, WHITE, (11, 11, 12, 14), 2)
        pg.draw.line(icon, MINT, (14, 16), (19, 16))
        pg.draw.line(icon, MINT, (14, 20), (19, 20))
    return icon


def edit_toolbar(app):
    edits = app.edits
    actions = (
        ("Rotate", edits.rotate),
        ("Box select", edits.arm_box),
        ("Delete", edits.delete),
        ("Undo", edits.history),
        ("Redo", lambda: edits.history(True)),
        ("Paste", edits.paste),
    )
    for i, (label, action) in enumerate(actions):
        x = 24 + i * 49 + 8 * (i >= 3) + 8 * (i >= 5)
        button = pg.Rect(x, 652, 43, 38)
        tool_button(app, button, label, action, label == "Box select" and edits.box_mode)


def tool_button(app, button, label, action, selected=False):
    c = app.canvas
    hover = button.collidepoint(app.bench.pointer)
    c.box(button.move(0, 2), INK)
    face = c.button_face(button)
    c.box(face, TILE, MINT if hover or selected else LINE)
    icon = edit_icon(label)
    c.screen.blit(icon, icon.get_rect(center=face.center))
    c.targets.append((button, action))
    if hover:
        tip = pg.Rect(0, 0, font(14).size(label)[0] + 18, 24)
        tip.midtop = (button.centerx, button.bottom + 5)
        c.box(tip, INK, MINT)
        c.text(label, tip.x + 9, tip.y + 3, 13, WHITE)


def board_tools(app):
    c, bench = app.canvas, app.bench
    c.button((696, 690, 87, 34), "+ Rails", bench.add_board)
    if bench.panels:
        c.button((791, 690, 87, 34), "− Rails", bench.request_remove_board)
    for x, label, scale in ((899, "Zoom out", 0.8), (947, "Zoom in", 1.25)):
        tool_button(app, pg.Rect(x, 690, 40, 34), label, lambda factor=scale: bench.zoom(factor))
    c.text(f"{bench.camera.zoom:.0%}", 999, 698, 15, MINT)
    c.button((1062, 690, 105, 34), "Fit boards", bench.fit_all)


def board_selector(app, x, y):
    c, bench = app.canvas, app.bench
    pages = sorted(bench.panels)
    if not pages:
        c.text("No boards", x, y + 4, 14, MUTED)
        return
    i = pages.index(bench.page)
    c.text(f"Board {bench.page + 1}", x + 36, y + 4, 14, WHITE)
    if i > 0:
        c.button((x, y, 29, 25), "<", lambda: bench.page_to(pages[i - 1]))
    if i + 1 < len(pages):
        c.button((x + 105, y, 29, 25), ">", lambda: bench.page_to(pages[i + 1]))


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
    if part.art == "resistor":
        bands = resistor_bands(part.ohms)
        if not bands:
            c.text("Custom value outside the five-band code", 1014, 509, 13, MUTED, width=232)
            return
        c.text("Color bands  ·  ±1%", 1014, 509, 14, WHITE)
        for i, name in enumerate(bands):
            x = 1014 + i * 46
            c.box((x, 539, 37, 16), BAND_COLORS[name], MUTED)
            c.text(name.title(), x, 564 + (i % 2) * 20, 14, WHITE)
        return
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
        "Run test plots remaining energy. Use 2× to speed it up, then check the recommended battery.",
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
    c.button(
        (1087, 669, 151, 34), "Finish" if app.lesson == 3 else "Next lesson", app.next_lesson, MINT, INK
    )


def rail_state(app, lower):
    nets, page = app.bench.nets, app.bench.page
    row = LOWER_PLUS if lower else TOP_PLUS
    positive = nets.root(("bus", page, row))
    returned = nets.root(("bus", page, row + 1)) == nets.ground
    if positive == nets.ground and positive in nets.drives:
        return "Power short", GOLD
    if positive not in nets.drives:
        return "No positive supply", MUTED
    if not returned:
        return "Ground disconnected", GOLD
    return f"{nets.drives[positive]:g} V  ·  grounded", MINT


@lru_cache(maxsize=1)
def rail_preview():
    return pg.transform.smoothscale(molded_board(), (640, 315))


def supplies_screen(app):
    c, bench = app.canvas, app.bench
    c.text("Power supplies", 24, 125, 20, WHITE, True)
    c.button((1084, 115, 172, 36), "<  Workbench", app.back)
    c.text("Select the rail pair you want to power.", 25, 164, 17, MUTED)
    c.box((24, 209, 710, 482), PANEL, LINE)
    board_selector(app, 51, 232)
    c.button((565, 225, 140, 34), "+ Add board", bench.add_board)
    if not bench.panels:
        c.text("Add a breadboard to connect a supply.", 55, 339, 18, WHITE)
        return
    c.screen.blit(rail_preview(), (56, 315))
    for lower, y in ((False, 320), (True, 582)):
        selected = app.lower_rails == lower
        button = pg.Rect(61, y, 628, 42)
        if selected:
            pg.draw.rect(c.screen, "#008678", button, 3, border_radius=5)
        c.targets.append((button, lambda bank=lower: setattr(app, "lower_rails", bank)))
        status, color = rail_state(app, lower)
        label_y = 279 if not lower else 642
        c.text("Bottom rails" if lower else "Top rails", 60, label_y, 18, WHITE)
        c.text(status, 204, label_y + 3, 15, color)
        c.targets.append(
            (pg.Rect(56, label_y - 5, 640, 32), lambda bank=lower: setattr(app, "lower_rails", bank))
        )
    c.box((752, 209, 504, 482), PANEL, LINE)
    bank = "Bottom" if app.lower_rails else "Top"
    key, feed = app.rail_output()
    connected = key in bench.layout.feeds
    c.text(f"Board {bench.page + 1}  /  {bank} rails", 778, 233, 16, WHITE, True, width=454)
    c.text("Battery pack", 783, 290, 16, WHITE)
    c.text("Regulated output", 1010, 290, 16, WHITE)
    supply = app.supply
    c.text(pack_name(supply), 783, 330, 19, WHITE, width=180)
    c.text(f"{supply.battery_v:g} V  ·  {supply.capacity_mah:g} mAh", 783, 366, 15, MUTED)
    pg.draw.line(c.screen, LINE, (971, 365), (991, 365), 2)
    pg.draw.polygon(c.screen, MINT, [(995, 365), (987, 360), (987, 370)])
    voltage = f"{feed.voltage or supply.rail_v:g} V" if connected else "Unassigned"
    c.text(voltage, 1010, 333, 23, MINT if connected else MUTED)
    c.text(f"{supply.efficiency:.0%} conversion efficiency", 1010, 370, 14, MUTED)
    c.button((783, 407, 170, 31), "Change battery", lambda: app.dialogs.supply(app))
    pg.draw.line(c.screen, LINE, (778, 463), (1228, 463))
    if not connected:
        state, _ = rail_state(app, app.lower_rails)
        if state == "No positive supply":
            c.text("Connect an output to add both rail leads.", 782, 498, 17, WHITE)
            c.button(
                (782, 558, 220, 40), "Power these rails", lambda: app.set_rail_voltage(None), MINT, INK
            )
        else:
            c.text("These rails are wired from another contact.", 782, 499, 16, WHITE)
            c.button((782, 558, 217, 40), "Inspect board wiring", lambda: app.show_rails(bench.page))
        return
    setting = "Battery setup defaults" if feed.voltage is None else f"Fixed at {feed.voltage:g} V"
    c.text(feed.name, 782, 481, 18, WHITE, width=218)
    c.text(setting, 1006, 485, 14, MUTED)
    for x, width, label, value in (
        (782, 175, "Use setup defaults", None),
        (969, 100, "3.3 V", 3.3),
        (1081, 100, "5 V", 5),
    ):
        active = feed.voltage == value
        c.button(
            (x, 526, width, 35),
            label,
            lambda v=value: app.set_rail_voltage(v),
            MINT if active else TILE,
            INK if active else WHITE,
        )
    c.button((782, 586, 131, 34), "Edit output…", app.edit_feed)
    c.button((925, 586, 143, 34), "Remove output", lambda: app.remove_feed(key))
    if not feed.leads(key) <= bench.layout.wires:
        c.button((1080, 586, 147, 34), "Reset both leads", lambda: app.reconnect_feed(key))
    c.button((782, 640, 182, 30), "View on workbench", lambda: app.show_rails(bench.page))


def next_feed(layout, page, lower):
    index = 1
    while f"S{index}" in layout.feeds:
        index += 1
    return f"S{index}", Feed(f"Output {index}", page, lower)
