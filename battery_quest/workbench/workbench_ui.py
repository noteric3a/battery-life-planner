"""Component library, tutorial and rail supply controls."""

import textwrap
from functools import lru_cache
from math import log10

import pygame as pg

from battery_quest.common.branches import LEDS
from battery_quest.common.button_art import icon as button_icon
from battery_quest.common.console import GOLD, INK, LINE, MINT, MUTED, PANEL, TILE, WHITE, font, pager
from battery_quest.common.logic import OPERATIONS
from battery_quest.common.part_tiles import part_tile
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
    pins,
)
from battery_quest.planner.battery_packs import pack_name
from battery_quest.workbench.bench_view import BAND_COLORS, component_image, molded_board, resistor_bands
from battery_quest.workbench.supply_controls import BACK, FIND

CATALOG_RECT = pg.Rect(24, 178, 211, 357)
FIT_BOARDS = pg.Rect(1062, 690, 105, 34)
CAMERA_HINT = "Scroll to zoom. Middle-drag to pan."
PAGE_SIZE = 6
CATEGORIES = ("All", "Boards", "Sensors", "LEDs", "Passives", "Modules", "Displays", "Outputs", "Logic")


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
    """Keep both the model and the distinguishing feature on a single card."""
    if name == "TI HDC1080 humidity":
        return "HDC1080 humidity"
    return {"led": "Red LED WP7113ID", "green_led": "Green WP7113GD"}.get(part.art, name)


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


def card_rect(index):
    return pg.Rect(34, 247 + index * 39, 191, 35)


def category_rect(index):
    return pg.Rect(997 + (index % 3) * 85, 211 + (index // 3) * 35, 83, 28)


def catalog(app):
    """Draw the current page of parts and return the hovered entry."""
    c = app.canvas
    if app.planner:
        app.planner.library.sync_query(app)
    items = filtered_parts(app)
    c.box(CATALOG_RECT, PANEL, LINE)
    c.text("Components", 34, 185, 14, WHITE, True)
    c.text(str(len(items)), 197, 187, 15, MINT)
    if app.search.get_text():
        c.button((198, 210, 27, 28), "×", app.clear_search)
    if not items:
        c.text("No matching parts", 42, 282, 16)
        focused = bool(app.planner and app.planner.library.index is not None)
        reset = (lambda: app.planner.library.show_all(app)) if app.planner else app.reset_library
        c.button((43, 320, 171, 32), "Show all [Enter]" if focused else "Show all parts",
                 reset, active=focused)
    hover = None
    index = app.planner.library.index if app.planner else None
    start = app.library_page * PAGE_SIZE
    if app.search.is_focused and app.planner and items:
        # Show the first match's stats while typing. Enter still reviews
        # the result, and a player can hover another card to inspect it.
        index = next((start + i for i in range(min(PAGE_SIZE, len(items) - start))
                      if card_rect(i).collidepoint(app.bench.pointer)), start)
    for i, (name, part) in enumerate(items[start : start + PAGE_SIZE]):
        rect = card_rect(i)
        active = rect.collidepoint(app.bench.pointer) if index is None else index == start + i
        if c.board_buttons:
            lift = part_tile(c, rect, 34, active=active or app.bench.armed == name)
        else:
            lift = 0
            c.box(rect, TILE, MINT if active else None)
        draw_part_icon(c, part, pg.Rect(rect.x + 4, rect.y + 5 + lift, 28, 25))
        c.text(title(name, part), rect.x + 36, rect.y + 1, 14, WHITE, width=150)
        detail = {"resistor": "Axial metal film", "capacitor": "Ceramic bypass"}.get(
            part.art,
            f"{part.active_ma:g} mA  ·  {part.rail_v:g} V" if part.rail_v else f"{part.active_ma:g} mA",
        )
        if part.art == "green_led":
            detail = f"LED  ·  {part.active_ma:g} mA"
        c.text(detail, rect.x + 36, rect.y + 16, 14, MUTED, width=150)
        c.targets.append((rect, lambda n=name: app.pick_part(n)))
        if active:
            hover = name, part
            if index is not None:
                y = round(c.menu.slide(c, "library row", rect.centery))
                for step in range(5):
                    c.box((25, y - 7 + step * 3, 9 - 3 * abs(step - 2), 3), GOLD)
    if not (app.planner and app.edits.swap):
        c.button((151, 495, 74, 28), "Custom", app.custom)
    # The selected row can stay put as a whole page changes underneath it.
    # Move a marker between the cards and pager without shifting a hit area.
    pages = (len(items) + PAGE_SIZE - 1) // PAGE_SIZE
    if app.planner and pages > 1:
        progress = c.menu.slide(c, "catalog page", app.library_page / (pages - 1))
        c.box((36, 484, 187, 3), LINE)
        left = 36 + round(173 * progress)
        c.box((left, 483, 14, 5), MINT)
        c.box((left + 4, 481, 6, 2), WHITE)
    pager(c, 34, 496, len(items), PAGE_SIZE, app.library_page, app.catalog_page)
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


def edit_rect(index):
    x = 24 + index * 49 + 8 * (index >= 3) + 8 * (index >= 5)
    return pg.Rect(x, 652, 43, 38)


PLACE_SEEK = pg.Rect(161, 652, 97, 38)
PLACE = pg.Rect(264, 652, 80, 38)


def edit_toolbar(app):
    """Arrange the editor actions and indicate active box selection."""
    edits = app.edits
    if app.planner and app.bench.armed:
        b, c = app.bench, app.canvas
        tool_button(app, edit_rect(0), "Rotate", edits.rotate)
        c.button((73, 652, 82, 38), "Cancel", b.cancel)
        b.placement.draw_drop(b, PLACE_SEEK, PLACE, compact=True)
        return
    actions = (
        ("Rotate", edits.rotate),
        ("Box select", edits.arm_box),
        ("Delete", edits.delete),
        ("Undo", edits.undo_or_cancel),
        ("Redo", lambda: edits.history(True)),
        ("Paste", edits.paste),
    )
    for i, (label, action) in enumerate(actions):
        tool_button(app, edit_rect(i), label, action, label == "Box select" and edits.box_mode)


def tool_button(app, button, label, action, selected=False):
    """Draw an editing icon and show its action name on hover."""
    c = app.canvas
    hover = button.collidepoint(app.bench.pointer)
    face = c.button_face(button)
    edits = app.edits
    no_delete_target = label == "Delete" and not (app.bench.selected_wire or app.bench.refs())
    muted = (no_delete_target or label == "Undo" and not edits.past and not edits.pending
             or label == "Redo" and not edits.future
             or label == "Paste" and (not edits.clipboard or edits.clipboard_busy))
    if c.board_buttons:
        c.button(button, "", action, active=selected, muted=muted)
    else:
        c.box(button.move(0, 2), INK)
        c.box(face, TILE, MINT if hover or selected else LINE)
        c.targets.append((button, action))
    if no_delete_target:
        icon = button_icon("trash", muted=True)
        label = "Select a part or wire"
    elif c.board_buttons and label in ("Undo", "Redo", "Paste"):
        icon = button_icon(label.lower(), muted)
        if label == "Undo" and edits.pending:
            label = "Cancel"
        elif label == "Paste" and edits.clipboard:
            label = "Finish this edit first" if edits.clipboard_busy else f"Paste {edits.clipboard.summary}"
    else:
        icon = edit_icon(label)
    c.screen.blit(icon, icon.get_rect(center=face.center))
    if hover:
        tip = pg.Rect(0, 0, font(14).size(label)[0] + 18, 24)
        if no_delete_target:
            tip.midbottom = (button.centerx, button.top - 5)
        else:
            tip.midtop = (button.centerx, button.bottom + 5)
        c.box(tip, INK, MINT)
        c.text(label, tip.x + 9, tip.y + 3, 13, WHITE)


def board_tools(app):
    """Offer controls to add or remove boards, zoom and fit the workspace."""
    c, bench = app.canvas, app.bench
    if not bench.panels:
        return
    c.button((696, 690, 87, 34), "+ Board", bench.add_board)
    c.button((791, 690, 87, 34), "− Board", bench.request_remove_board)
    for x, label, scale in ((899, "Zoom out", 0.8), (947, "Zoom in", 1.25)):
        tool_button(app, pg.Rect(x, 690, 40, 34), label, lambda factor=scale: bench.zoom(factor))
    c.text(f"{bench.camera.zoom:.0%}", 999, 698, 15, MINT)
    c.button(FIT_BOARDS, "Fit boards", bench.fit_all)
    if FIT_BOARDS.collidepoint(bench.pointer) and not (bench.pending or bench.cursor.target or bench.armed):
        c.text(CAMERA_HINT, 947, 730, 14, MUTED, width=318)


def step_board(app, direction):
    """Use the current board so a repeated press never follows a stale index."""
    bench = app.bench
    pages = sorted(bench.panels)
    if not pages:
        return
    index = pages.index(bench.page) + direction
    if not 0 <= index < len(pages):
        edge = "first" if direction < 0 else "last"
        app.notice = "Use + to add a board." if len(pages) == 1 else f"This is the {edge} board."
        return
    if bench.cursor.target:
        bench.cursor.change_board(bench, direction)
    elif bench.armed and app.planner:
        key = pg.K_PAGEUP if direction < 0 else pg.K_PAGEDOWN
        bench.placement.adjust(bench, key)
    else:
        bench.page_to(pages[index])


def board_selector(app, x, y):
    """Navigate adjacent pages using their actual board numbers."""
    c, bench = app.canvas, app.bench
    pages = sorted(bench.panels)
    if not pages:
        c.text("No boards", x, y + 4, 14, MUTED)
        return

    i = pages.index(bench.page)
    multiple = len(pages) > 1
    c.text(f"Board {bench.page + 1}", x + 36, y if multiple else y + 4, 14, WHITE, width=65)
    if multiple:
        # Use the position in the list, since removed boards leave gaps in the numbers.
        fraction = c.menu.slide(c, "wire board", i / (len(pages) - 1))
        where = x + 42 + round(50 * fraction)
        c.box((x + 38, y + 21, 60, 3), LINE)
        c.box((where - 4, y + 20, 10, 5), MINT)
        c.box((where - 1, y + 18, 4, 2), WHITE)
    if i > 0:
        c.button((x, y - 2, 33, 30), "<", lambda: step_board(app, -1))
    if i + 1 < len(pages):
        c.button((x + 103, y - 2, 33, 30), ">", lambda: step_board(app, 1))


def meter(c, y, name, value, fraction):
    """Display a labeled reading with a twelve-segment relative scale."""
    c.text(name, 1014, y, 13, MUTED)
    c.text(value, 1133, y, 13, WHITE)
    target = round(12 * fraction)
    filled = round(c.menu.slide(c, ("library gauge", y), target))
    for i in range(12):
        c.box((1015 + i * 18, y + 23, 15, 6), MINT if i < filled else LINE)


def sidebar(app, hover):
    """Show library filters and specifications for the part under review."""
    c = app.canvas
    c.box((992, 178, 264, 451), PANEL, LINE)
    c.text("Library", 1007, 185, 13, MINT, True)
    c.text("Click to preview" if app.planner and app.edits.swap else "Drag to place", 1123, 187, 14, MUTED)
    for i, name in enumerate(CATEGORIES):
        on = name == app.category
        c.button(
            category_rect(i),
            name,
            lambda n=name: app.filter_parts(n),
            MINT if on else TILE,
            INK if on else WHITE,
        )
    if app.planner:
        box = category_rect(CATEGORIES.index(app.category))
        x = round(c.menu.slide(c, "library category x", box.centerx))
        y = round(c.menu.slide(c, "library category y", box.bottom))
        c.box((x - 11, y, 22, 3), GOLD)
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
    for i, line in enumerate(textwrap.wrap(details, 26)[:6]):
        c.text(line, 1014, 499 + i * 19, 14, MUTED, width=235)


def rail_state(app, lower):
    """Describe the selected rail pair's voltage and return connection."""
    nets, page = app.bench.nets, app.power_panel.page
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
    c.button(BACK, "Sandbox", app.back, picture="back")
    c.text("Select the rail pair you want to power.", 25, 164, 17, MUTED)
    c.text("Up / Down   Select rails      Left / Right   Change board", 494, 125, 16, MINT)
    c.box((24, 209, 710, 482), PANEL, LINE)
    panel = app.power_panel
    panel.draw_boards(app)
    if not bench.panels:
        c.text("Add a breadboard to connect a supply.", 55, 339, 18, WHITE)
        return
    c.screen.blit(rail_preview(), (56, 315))
    for lower in (False, True):
        panel.draw_rails(app, lower, rail_state(app, lower))
    c.box((752, 209, 504, 482), PANEL, LINE)
    bank = "Bottom" if app.lower_rails else "Top"
    key, feed = app.rail_output()
    connected = key in bench.layout.feeds
    c.text(f"Board {panel.page + 1}  /  {bank} rails", 778, 233, 16, WHITE, True, width=454)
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
    c.button((783, 406, 200, 36), "Change battery", lambda: app.dialogs.supply(app), picture="battery")
    c.button(FIND, "Find rail [F]", lambda: app.show_rails(panel.page), picture="aim")
    pg.draw.line(c.screen, LINE, (778, 463), (1228, 463))
    if not connected:
        state, _ = rail_state(app, app.lower_rails)
        if state == "No positive supply":
            c.text("Connect an output to add both rail leads.", 782, 498, 17, WHITE)
            c.button(
                (782, 558, 220, 40), "Power these rails", lambda: app.set_rail_voltage(None), MINT, INK,
                picture="bolt",
            )
        else:
            c.text("These rails are wired from another contact.", 782, 499, 16, WHITE)
        return
    setting = "Battery setup defaults" if feed.voltage is None else f"Fixed at {feed.voltage:g} V"
    c.text(feed.name, 782, 481, 18, WHITE, width=218)
    c.text(setting, 1006, 485, 14, MUTED)
    for x, width, label, value in (
        (782, 175, "Use default", None),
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
    c.button((782, 586, 131, 34), "Edit output", app.edit_feed)
    c.button((925, 586, 143, 34), "Remove output", lambda: app.remove_feed(key))
    if not feed.leads(key) <= bench.layout.wires:
        c.button((1080, 586, 147, 34), "Reset both leads", lambda: app.reconnect_feed(key))


def next_feed(layout, page, lower):
    """Suggest an unused supply identifier for the selected board and rails."""
    index = 1
    while f"S{index}" in layout.feeds:
        index += 1
    return f"S{index}", Feed(f"Output {index}", page, lower)
