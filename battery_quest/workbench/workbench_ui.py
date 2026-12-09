"""Home, component library, tutorial and rail supply controls."""

import textwrap
import webbrowser
from functools import lru_cache
from math import log10

import pygame as pg

from battery_quest.common.branches import LEDS
from battery_quest.common.console import GOLD, INK, LINE, MINT, MUTED, PANEL, TILE, WHITE, font, pager
from battery_quest.common.logic import OPERATIONS, channels
from battery_quest.common.wiring import (
    BATTERIES,
    BOARDS,
    IC_ART,
    LOGIC,
    LOWER_PLUS,
    MODULES,
    TOP_PLUS,
    Feed,
    Wiring,
    art_of,
    pin_end,
    pins,
)
from battery_quest.planner.battery_packs import pack_name
from battery_quest.workbench.battery_view import draw_pack
from battery_quest.workbench.bench_view import BAND_COLORS, component_image, molded_board, resistor_bands

CATALOG_RECT = pg.Rect(24, 178, 211, 357)
PAGE_SIZE = 6
CATEGORIES = ("All", "Boards", "Sensors", "LEDs", "Passives", "Modules", "Displays", "Outputs", "Logic")


def home(app):
    """Present the planner, saved project, tutorials and adventure launch options."""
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
    c.button((156, 562, 350, 45), "Play breadboard game    >", app.play_island, GOLD, INK)


def category(part):
    """Group a component by its footprint and catalog metadata."""
    if part.art in LOGIC:
        return "Logic"
    if part.art in BOARDS:
        return "Boards"
    if part.art in LEDS:
        return "LEDs"
    if part.art in {"resistor", "capacitor"}:
        return "Passives"
    return MODULES.get(part.art, {}).get("category", "Sensors")


def title(name, part):
    """Expand abbreviated LED names to include their visible color."""
    return {"led": "Red LED WP7113ID", "green_led": "Green LED WP7113GD"}.get(part.art, name)


@lru_cache(maxsize=128)
def part_icon(art, ohms, capacitance_nf, size):
    """Fit a cropped component sprite into the library icon area."""
    image, _ = component_image(art, True, ohms=ohms, capacitance_nf=capacitance_nf)
    sprite = image.subsurface(image.get_bounding_rect())
    bounds = sprite.get_rect().fit(pg.Rect((0, 0), size))
    return pg.transform.smoothscale(sprite, bounds.size)


def draw_part_icon(c, part, rect, *, art_hint=""):
    """Center a value-specific part image in the library row."""
    art = getattr(part, "art", "") or art_hint
    image = part_icon(art, getattr(part, "ohms", 0), getattr(part, "capacitance_nf", 0), rect.size)
    c.screen.blit(image, image.get_rect(center=rect.center))


def search_text(text):
    """Normalize symbols and punctuation for component searches."""
    return (
        text.casefold()
        .replace("²", "2")
        .replace("×", "x")
        .replace(",", "")
        .replace("-", "")
        .replace(" ", "")
        .replace("ω", "ohm")
    )


def part_keywords(name, part):
    """Index names, aliases, categories and part-specific search terms."""
    words = [name, title(name, part), *part.aliases, category(part), part.basis]
    if part.art == "resistor":
        words.append(f"{part.ohms:.0f} ohm")
        if part.ohms >= 1e6:
            words.append(f"{part.ohms / 1e6:g}MΩ")
        elif part.ohms >= 1000:
            words.append(f"{part.ohms / 1000:g}kΩ")
    if any(p.role == "sda" for p in pins(part.art)):
        words.append("I2C")
    return " | ".join(search_text(word) for word in words)


def filtered_parts(app):
    """Apply the selected category and search query to the catalog."""
    query = search_text(app.search.get_text())
    gate = query.upper() if query.upper() in OPERATIONS else None
    items = [
        (name, part)
        for name, part in app.catalog.items()
        if (app.category == "All" or category(part) == app.category)
        and (not gate or LOGIC.get(part.art, {}).get("gate") == gate)
        and (gate or query in app.keywords[name])
    ]
    if app.category == "Passives":
        items.sort(key=lambda item: (item[1].capacitance_nf, item[1].ohms))
    return items


def logic_pinout(app):
    """Show chip contacts, current logic states and the device datasheet link."""
    c, ref, nets = app.canvas, app.pin_ref, app.bench.nets
    profile = app.board[ref].profile
    art = profile.art
    operation = LOGIC[art]["gate"]
    contacts = pins(art)
    c.text(f"{art.upper()}  /  {operation}", 24, 126, 20, WHITE, True)
    c.button((1097, 115, 158, 36), "<  Workbench", app.back)
    c.box((24, 171, 758, 510), PANEL, LINE)
    c.text("DIP-14   ·   Top view", 47, 191, 16, MINT, True)
    c.text("Click a pin to start a jumper.", 48, 225, 16, MUTED)
    c.box((53, 350, 700, 136), "#22282e", "#535b60")
    pg.draw.circle(c.screen, PANEL, (54, 418), 24)
    pg.draw.circle(c.screen, GOLD, (98, 461), 5)
    c.text("SN" + art.upper() + "N", 291, 405, 23, WHITE, True)
    for number, pin in enumerate(contacts, 1):
        x = 58 + 100 * pin.column
        y = 505 if pin.pitch else 267
        c.box((x + 31, 486 if pin.pitch else 331, 28, 19), MUTED)
        end = pin_end(ref, pin.key)
        name = "NC" if pin.role == "reserved" else pin.key
        c.button((x, y, 90, 33), f"{number}  {name}", lambda e=end: app.wire_from_pinout(e))
        if pin.role == "reserved":
            continue
        state = nets.logic_state(ref, pin.key)
        color = {"HIGH": MINT, "LOW": "#93cbff", "?": GOLD}.get(state, MUTED)
        label = font(15).render(state, True, color)
        c.screen.blit(label, label.get_rect(center=(x + 45, y + 51)))
    c.text("Pin 14 = VCC (2–6 V)      Pin 7 = GND      A–D = inputs      Y = output", 49, 602, 16)
    c.text("Tie unused inputs to a defined level. Leave NC pins open.", 49, 637, 15, MUTED)
    c.box((800, 171, 455, 510), PANEL, LINE)
    c.text("Gate states", 825, 191, 16, MINT, True)
    for index, (output, inputs) in enumerate(sorted(channels(contacts).items())):
        y = 240 + index * 41
        values = [nets.logic_state(ref, key) for key in inputs]
        c.text(f"Gate {output[0]}", 825, y, 15, MUTED)
        c.text("  ".join(values), 901, y, 15)
        pg.draw.line(c.screen, GOLD, (1099, y + 9), (1113, y + 9), 2)
        pg.draw.polygon(c.screen, GOLD, [(1110, y + 4), (1117, y + 9), (1110, y + 14)])
        c.text(f"{output}   {nets.logic_state(ref, output)}", 1130, y, 15, GOLD)
    for i, line in enumerate(textwrap.wrap(profile.basis, 45)):
        c.text(line, 825, 497 + 21 * i, 15, WHITE)
    c.text("? means an input or output is unresolved.", 825, 575, 15, MUTED)
    c.button((825, 617, 180, 36), "Edit load", lambda: app.dialogs.edit(app, ref))
    datasheet = f"https://www.ti.com/lit/ds/symlink/sn{art}.pdf"
    c.button((1021, 617, 205, 36), "TI datasheet", lambda: webbrowser.open(datasheet))


def catalog(app):
    """Draw the current page of parts and return the hovered entry."""
    c = app.canvas
    items = filtered_parts(app)
    c.box(CATALOG_RECT, PANEL, LINE)
    c.text("Components", 34, 185, 14, WHITE, True)
    c.text(str(len(items)), 197, 187, 15, MINT)
    if app.search.get_text():
        c.button((198, 210, 27, 28), "×", app.clear_search)
    if not items:
        c.text("No matching parts", 42, 282, 16)
        c.button((43, 320, 171, 32), "Show all parts", app.reset_library)
    hover = None
    start = app.library_page * PAGE_SIZE
    for i, (name, part) in enumerate(items[start : start + PAGE_SIZE]):
        rect = pg.Rect(34, 247 + i * 39, 191, 35)
        active = rect.collidepoint(app.bench.pointer)
        c.box(rect, TILE, MINT if active else None)
        draw_part_icon(c, part, pg.Rect(rect.x + 3, rect.y + 5, 28, 25))
        c.text(title(name, part), rect.x + 35, rect.y, 14, WHITE, width=154)
        detail = {"resistor": "Axial metal film", "capacitor": "Ceramic bypass"}.get(
            part.art,
            f"{part.active_ma:g} mA  ·  {part.rail_v:g} V" if part.rail_v else f"{part.active_ma:g} mA",
        )
        c.text(detail, rect.x + 35, rect.y + 17, 14, MUTED, width=154)
        c.targets.append((rect, lambda n=name: app.pick_part(n)))
        if active:
            hover = name, part
    c.button((151, 495, 74, 28), "Custom", app.custom)
    pager(c, 34, 496, len(items), PAGE_SIZE, app.library_page, lambda n: setattr(app, "library_page", n))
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
    """Arrange the editor actions and indicate active box selection."""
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
    """Draw an editing icon and show its action name on hover."""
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
    """Offer controls to add or remove boards, zoom and fit the workspace."""
    c, bench = app.canvas, app.bench
    c.button((696, 690, 87, 34), "+ Rails", bench.add_board)
    if bench.panels:
        c.button((791, 690, 87, 34), "− Rails", bench.request_remove_board)
    for x, label, scale in ((899, "Zoom out", 0.8), (947, "Zoom in", 1.25)):
        tool_button(app, pg.Rect(x, 690, 40, 34), label, lambda factor=scale: bench.zoom(factor))
    c.text(f"{bench.camera.zoom:.0%}", 999, 698, 15, MINT)
    c.button((1062, 690, 105, 34), "Fit boards", bench.fit_all)


def board_selector(app, x, y):
    """Navigate adjacent pages using their actual board numbers."""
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
    """Display a labeled reading with a twelve-segment relative scale."""
    c.text(name, 1014, y, 13, MUTED)
    c.text(value, 1133, y, 13, WHITE)
    for i in range(12):
        c.box((1015 + i * 18, y + 23, 15, 6), MINT if i < round(12 * fraction) else LINE)


def sidebar(app, hover):
    """Show library filters and specifications for the part under review."""
    c = app.canvas
    c.box((992, 178, 264, 451), PANEL, LINE)
    c.text("Library", 1007, 185, 13, MINT, True)
    c.text("Drag to place", 1131, 187, 14, MUTED)
    for i, name in enumerate(CATEGORIES):
        x, y = 1007 + (i % 3) * 80, 211 + (i // 3) * 35
        on = name == app.category
        c.button(
            (x, y, 76, 28),
            name,
            lambda n=name: app.filter_parts(n),
            MINT if on else TILE,
            INK if on else WHITE,
        )
    c.text("Part stats", 1014, 328, 12, GOLD, True)
    examples = {"Logic": ("Try XOR", app.try_xor), "Boards": ("Try Pico", app.pico_example)}
    if app.category in examples and not app.board and app.board.wiring == Wiring():
        c.button((1141, 321, 100, 28), *examples[app.category], MINT, INK)
    socket = app.board.get(app.bench.selected) if not hover else None
    selected_art = art_of(socket) if socket else ""
    if socket and (socket.profile or selected_art in IC_ART):
        hover = socket.label, socket.profile
    if not hover:
        c.text("Hover over a library part", 1014, 369, 16)
        c.text("to inspect its capabilities.", 1014, 393, 16)
        return
    name, part = hover
    draw_part_icon(c, part, pg.Rect(1013, 351, 56, 40), art_hint=selected_art)
    c.text(title(name, part) if part else name, 1078, 362, 15, WHITE, width=168)
    if part is None:
        c.text("Enter current with Edit load.", 1014, 411, 14, MUTED)
        c.text("Two virtual power contacts.", 1014, 433, 14, MUTED)
        return
    art = selected_art or part.art
    contacts = pins(art)
    value = f"{part.active_ma:g} mA"
    fraction = min(1, log10(1 + part.active_ma) / 2)
    label = "Active draw"
    if part.art == "resistor":
        label, value, fraction = "Resistance", f"{part.ohms:g} Ω", min(1, log10(part.ohms) / 4)
    if part.art == "capacitor":
        label, value, fraction = (
            "Capacitance",
            f"{part.capacitance_nf:g} nF",
            min(1, part.capacitance_nf / 100),
        )
    meter(c, 407, label, value, fraction)
    meter(c, 452, "Power contacts" if art in IC_ART else "Pins", str(len(contacts)), min(1, len(contacts) / 40))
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
    for i, line in enumerate(textwrap.wrap(details, 28)[:6]):
        c.text(line, 1014, 499 + i * 19, 14, MUTED, width=235)


def rail_state(app, lower):
    """Describe the selected rail pair's voltage and return connection."""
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
    """Scale the molded breadboard for the supply configuration preview."""
    return pg.transform.smoothscale(molded_board(), (640, 315))


def supplies_screen(app):
    """Show rail connections and controls for the active board's outputs."""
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
    """Suggest an unused supply identifier for the selected board and rails."""
    index = 1
    while f"S{index}" in layout.feeds:
        index += 1
    return f"S{index}", Feed(f"Output {index}", page, lower)
