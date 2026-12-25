"""Physical previews and short transitions for the battery workbench forms."""

from itertools import islice
from math import isfinite

import pygame as pg

from battery_quest.common.button_art import icon
from battery_quest.common.console import BG, GOLD, INK, LINE, MINT, MUTED, PANEL, RED, TILE, WHITE, font
from battery_quest.common.contact_motion import draw_contacts
from battery_quest.common.menu_motion import ease
from battery_quest.common.wiring import BATTERIES
from battery_quest.workbench.bench_view import BAND_COLORS, component_image, resistor_bands
from battery_quest.workbench.workbench_ui import draw_part_icon, rail_preview
from calculations import average_current_ma, ohms_law_current_ma, usable_energy_wh

BOX = pg.Rect(205, 98, 870, 588)
CARD = pg.Rect(759, 173, 290, 362)
SHORT = pg.Rect(271, 209, 738, 366)
IMPORT = pg.Rect(226, 133, 828, 518)
SHADOW_OFFSET = (5, 6)
ICONS = {"battery": "battery", "feed": "bolt", "resistor": "tools", "load": "parts",
         "help": "book", "confirm": "hint", "import": "parts", "leave": "save"}


def action_rect(kind, role):
    if kind == "import":
        return pg.Rect(260 if role == "cancel" else 759, 551, 261, 46)
    if kind == "leave":
        x = {"cancel": 305, "primary": 527, "danger": 758}[role]
        return pg.Rect(x, 483, 198 if role == "cancel" else 216, 44)
    if kind in ("confirm", "help"):
        return pg.Rect(305 if role == "cancel" else 712, 483, 261, 44)
    if role == "cancel":
        return pg.Rect(232, 598, 198, 46)
    if role == "primary":
        return pg.Rect(794, 598, 255, 46)
    return pg.Rect(447, 598, 330, 46)


def sample_rect(kind, index, count):
    width = 486 // count
    return pg.Rect(248 + index * width, 293 if kind == "resistor" else 434, width - 8, 37)


def wrap(c, text, area, size=15, ink=MUTED):
    """Wrap by the measured font width, including long imported names."""
    face = font(size)
    y = area.y
    for paragraph in text.splitlines():
        rest = paragraph.strip()
        while rest and y + face.get_height() <= area.bottom:
            count = min(len(rest), area.width)
            while count > 1 and face.size(rest[:count])[0] > area.w:
                count -= 1
            if count < len(rest):
                space = rest.rfind(" ", 0, count+1)
                if space > 0:
                    count = space
            c.text(rest[:count], area.x, y, size, ink, width=area.w)
            rest = rest[count:].strip()
            y += face.get_linesize() + 3
        y += 7


def center(c, text, y, size=16, color=WHITE):
    width = min(CARD.w - 16, font(size).size(text)[0])
    c.text(text, CARD.centerx - width // 2, y, size, color, width=CARD.w - 16)


def number(form, key, fallback=None):
    value = form.fields[key].get_text().strip()
    if not value:
        return fallback
    try:
        n = float(value)
        return n if isfinite(n) else None
    except ValueError:
        return None


def gauge(c, fraction, color):
    """Slide a row of sixteen blocks to a live percentage without rounding the text."""
    fill = round(c.menu.slide(c, "setup gauge", round(16 * min(1, max(0, fraction)))))
    for i in range(16):
        box = pg.Rect(CARD.x + 18 + i*16, 459, 13, 15)
        c.box(box, color if i < fill else LINE)
        if i < fill:
            c.box((box.left + 1, box.top + 1, 11, 2), WHITE)


def sprite(c, art, lift, ohms=0, nf=100):
    image = component_image(art, True, ohms=ohms, capacitance_nf=nf)[0]
    image = image.subsurface(image.get_bounding_rect())
    box = image.get_rect().fit(pg.Rect(CARD.x + 39, 244 + lift, 212, 118))
    c.screen.blit(pg.transform.scale(image, box.size), box)


def battery(form, c, option, lift):
    capacity, voltage, efficiency = (number(form, k) for k in ("capacity_mah", "battery_v", "efficiency"))
    pack = BATTERIES.get(option, {})
    if form.picker and pack:
        capacity, voltage = pack["capacity_mah"], pack["battery_v"]
    matches = pack and (capacity, voltage) == (pack["capacity_mah"], pack["battery_v"])
    name = option if matches else "Custom pack"
    center(c, name, 225, 16, GOLD)
    cell = pg.Rect(CARD.x + 67, 277 + lift, 148, 69)
    c.box(cell.move(4, 5), "#051729")
    c.box((cell.right - 2, cell.y + 19, 13, 30), MUTED, BG)
    c.box(cell, WHITE)
    c.box(cell.inflate(-6, -6), LINE)
    c.box(cell.inflate(-10, -10), BG)
    valid = capacity and capacity > 0 and voltage and voltage > 0 and efficiency and 0 < efficiency <= 100
    rate = efficiency / 100 if valid else 0
    width = round(c.menu.slide(c, "pack efficiency", rate*128))
    if width:
        c.box((cell.x + 10, cell.y + 10, width, 49), "#3fb997")
        c.box((cell.x + 10, cell.y + 10, width, 7), MINT)
    zap = pg.transform.scale_by(icon("bolt"), 2)
    c.screen.blit(zap, zap.get_rect(center=cell.center))
    center(c, "Usable energy", 372, 15, MUTED)
    wh = usable_energy_wh(capacity, voltage, rate) if valid else None
    center(c, f"{wh:,.4g} Wh" if wh is not None and isfinite(wh) else "—", 400, 23, MINT)
    gauge(c, rate, MINT)
    center(c, f"{efficiency:g}% efficiency" if valid else "Check the pack values", 487)


def load(form, c, option, lift):
    profile = form.app.catalog.get(option, form.original_profile) if form.picker else form.profile
    if profile and profile.art == "resistor":
        center(c, "Resistance", 218, 15, GOLD)
        resistor(c, lift, profile.ohms)
        return
    if form.picker and profile:
        active, sleep, pct = profile.active_ma, profile.sleep_ma, profile.duty * 100
    else:
        active, sleep, pct = (number(form, key) for key in list(form.fields)[1:4])
    name = option if form.picker and option in form.app.catalog else form.fields["name"].get_text()
    center(c, name or "New load", 218, 15, GOLD)
    if profile:
        sprite(c, profile.art, lift, profile.ohms, profile.capacitance_nf)
    else:
        sprite(c, "", lift)
    valid = (active is not None and sleep is not None and min(active, sleep) >= 0
             and pct is not None and 0 <= pct <= 100)
    avg = average_current_ma(active, sleep, pct / 100) if valid else None
    center(c, "Average current", 374, 15, MUTED)
    center(c, f"{avg:,.5g} mA" if avg is not None and isfinite(avg) else "—", 400, 23, MINT)
    gauge(c, pct / 100 if valid else 0, GOLD)
    center(c, f"Active {pct:g}% of the time" if valid else "Enter a current schedule", 487)


def resistor(c, lift, value):
    valid = value and value > 0
    bands = resistor_bands(value) if valid else ()
    sprite(c, "resistor", lift, value if bands else 0)
    center(c, f"{value:,.6g} Ω" if valid else "—", 366, 22, MINT)
    if not bands:
        center(c, "No matching five-band code", 437, 15, GOLD)
        return
    for i, name in enumerate(bands):
        x = CARD.x + 14 + i * 53
        c.box((x, 420, 46, 16), BAND_COLORS[name], MUTED)
        image = font(14).render(name.title(), True, WHITE)
        c.screen.blit(image, image.get_rect(midtop=(x+23, 442 + (i % 2)*19)))
    center(c, "Five bands   ·   ±1%", 490, 15, MUTED)


def feed(form, c, option, lift):
    page = number(form, "page")
    voltage = number(form, "voltage", form.app.supply.rail_v)
    box = pg.Rect(CARD.x+23, 256 + lift, 244, 120)
    c.screen.blit(pg.transform.smoothscale(rail_preview(), box.size), box)
    offset = round(c.menu.slide(c, "feed rails", 97 if option == "Bottom" else 0))
    for i, color in enumerate(("#ff695c", "#539cf5")):
        y = box.top + offset + 8 + 7*i
        c.box((box.left+12, y-2, 219, 5), INK)
        c.box((box.left+12, y-1, 219, 3), color)
        c.box((box.right-24, y-3, 7, 7), color, INK)
    good_page = page and page > 0 and page.is_integer()
    center(c, f"Board {int(page)}" if good_page else "Choose a board", 222, 16, GOLD)
    center(c, f"{option} rails", 392, 16, WHITE)
    center(c, f"{voltage:g} V" if voltage and voltage > 0 else "—", 421, 24, MINT)
    default = not form.fields["voltage"].get_text().strip()
    center(c, "Follows battery setup" if default else "Fixed output", 479, 15, MUTED)


def preview(form, c):
    c.box(CARD, BG, LINE)
    c.box((CARD.x+1, CARD.y+1, CARD.w-2, 34), TILE)
    c.text("LIVE PREVIEW", CARD.x + 49, CARD.y + 10, 16, MINT, True)
    progress = 1 if c.reduced_motion else ease(c.animation_time - max(form.start, form.edited), .2)
    lift = round((1-progress)*8)
    option = form.picker.selected if form.picker else None
    if option is None and form.selector:
        option = form.selector.text
    if form.kind == "resistor":
        resistor(c, lift, number(form, "ohms"))
    else:
        {"battery": battery, "feed": feed, "load": load}[form.kind](form, c, option, lift)
    if progress < 1:
        c.box((CARD.x + 4 + round(progress*(CARD.w-51)), CARD.y, 43, 3), GOLD)


def rows(form, c):
    for label, item in form.rows:
        rect = item.get_abs_rect()
        accent = RED if item is form.invalid else GOLD if item is form.focus else MUTED
        c.text(label, 247, rect.y + 8, 16, accent, width=182)
        if item is form.selector:
            c.button(rect, item.text, lambda: form.activate(item), fold=1)
        else:
            c.box(rect.inflate(4, 5), INK)
        if item is form.invalid or item is form.focus:
            pg.draw.rect(c.screen, accent, rect.inflate(6, 6), 2)
        if item is form.changed and not c.reduced_motion:
            phase = (c.animation_time - form.edited) / .2
            if 0 <= phase < 1:
                c.box((rect.x + round((rect.w-36)*phase), rect.bottom + 1, 36, 2), MINT)
    if form.presets:
        is_resistor = form.kind == "resistor"
        c.text("Try a resistance" if is_resistor else "Quick voltage", 248, 260 if is_resistor else 403,
               15, MINT)
        for button, (field, value) in form.presets.items():
            c.button(button.rect, button.text, lambda b=button: form.activate(b), active=value == field.get_text())
        if is_resistor:
            resistance = number(form, "ohms")
            current = ohms_law_current_ma(1, resistance) if resistance and resistance > 0 else None
            c.box((246, 357, 478, 106), BG, LINE)
            c.text("Example with 1 V across the resistor", 263, 371, 16, WHITE)
            c.text("Current", 263, 416, 16, MUTED)
            reading = f"{current:,.4g} mA" if current is not None and isfinite(current) else "—"
            c.text(reading, 418, 409, 23, MINT, width=288)
    wrap(c, form.blurb, pg.Rect(242, 494, 492, 47))
    preview(form, c)


def import_card(form, c):
    """Show real footprints and distinguish profile matches from missing values."""
    filename, board, missing = form.import_preview
    age = c.animation_time - form.start
    count = len(board)
    title = "1 part" if count == 1 else f"{count} parts"
    c.text(filename, 260, 210, 19, WHITE, width=760)
    c.text(f"{title}    ·    {count - missing} matched", 260, 251, 17, MINT)
    message = "All current values ready"
    if missing:
        message = "1 part needs current data" if missing == 1 else f"{missing} parts need current data"
    c.text(message, 663, 251, 17, GOLD if missing else MINT, width=356)
    # Include both outcomes when there are more parts than preview slots.
    sample = list(islice(board.items(), 3))
    if 0 < missing < count:
        for unknown in (True, False):
            if not any((s.profile is None) == unknown for _, s in sample):
                sample[-1] = next(item for item in board.items() if (item[1].profile is None) == unknown)
    for i, (ref, socket) in enumerate(sample):
        progress = 1 if c.reduced_motion else ease(age - i * .045, .22)
        card = pg.Rect(260 + 257 * i, 286 + round(12 * (1 - progress)), 245, 102)
        color = MINT if socket.profile else GOLD
        c.box(card.move(0, 4), INK)
        c.box(card, BG, LINE)
        c.box((card.x, card.y, card.w, 3), color)
        draw_part_icon(c, socket.profile, pg.Rect(card.x+10, card.y+15, 61, 70), art_hint=socket.art_hint)
        x = card.x + 83
        c.text(ref[:40], x, card.y + 14, 15, color, True, width=149)
        c.text(socket.label[:64], x, card.y + 40, 15, WHITE, width=149)
        c.text("Matched" if socket.profile else "Needs current", x, card.y + 68, 14, color)
    c.text("Replace the current board?", 260, 417, 18, GOLD, True)
    wrap(c, form.blurb, pg.Rect(260, 456, 760, 81), 17, WHITE)


def draw(form, c):
    short = form.kind in ("confirm", "help", "import", "leave")
    panel = IMPORT if form.import_preview else SHORT if short else BOX
    accent = GOLD if form.kind in ("confirm", "import") else MINT
    opening = c.menu.panel(c, ("setup", form.kind), panel, accent, (4, 13, 27, 176))
    c.box(panel.move(SHADOW_OFFSET), "#041324")
    c.box(panel, PANEL, LINE)
    c.box((panel.x + 1, panel.y + 1, panel.w - 2, 61), TILE)
    c.box((panel.x, panel.y, panel.w, 4), accent)
    badge = pg.transform.scale_by(icon(ICONS[form.kind]), 2)
    c.screen.blit(badge, badge.get_rect(center=(panel.x+42, panel.y + 33 - round(8*(1-opening)))))
    c.text(form.title, panel.x+81, panel.y+24, 18, WHITE, True, width=panel.w - 98)
    if form.import_preview:
        import_card(form, c)
    elif short:
        wrap(c, form.blurb, pg.Rect(panel.x+34, panel.y+84, panel.w-68, 126 if form.kind == "leave" else 178), 17, WHITE)
    else:
        rows(form, c)
    hint = "Tab   Next field     Enter   Continue     Ctrl+Enter   Save"
    if short:
        hint = "Enter   Return" if form.kind == "help" else "Left / Right   Choose     Enter   Confirm     Esc   Cancel"
    if form.picker:
        hint = "Up / Down   Browse     Enter   Choose     Esc   Back"
    elif form.primary and form.primary.icon == "swap":
        hint = "Tab   Next field     Ctrl+Enter   Review     Esc   Cancel"
    c.text(hint, panel.x+32, panel.bottom-31, 15, MUTED)
    if form.picker:
        return
    draw_actions(form, c)


def draw_actions(form, c):
    for button in form.actions:
        danger = button.role == "danger"
        fill = "#8c394d" if danger else MINT if button.role == "primary" else TILE
        if button.icon == "swap":
            fill = GOLD
        c.button(button.rect, button.text, lambda b=button: form.activate(b), fill,
                 INK if fill in (MINT, GOLD) else WHITE, picture=button.icon)
    if form.focus and not form.suspended:
        focus = form.focus.get_abs_rect()
        if form.focus in form.actions or form.focus in form.presets:
            pg.draw.rect(c.screen, GOLD, focus.inflate(6, 6), 2)
            phase = ease(c.animation_time - form.focus_time)
            if not c.reduced_motion and phase < 1:
                c.box((focus.x + round((focus.w - 29) * phase), focus.top - 3, 29, 3), WHITE)
        if form.focus in form.actions:
            x, y = focus.left - 16, focus.centery
        else:
            x = 223
            y = round(c.menu.slide(c, ("field", form.kind), focus.centery))
        if form.focus in form.presets:
            for i in range(3):
                c.box((focus.centerx - 9 + i*3, focus.bottom + 5 + 3*i, 18 - i*6, 3), GOLD)
        else:
            for i in range(5):
                c.box((x, y - 7 + 3*i, 11-4*abs(i-2), 3), GOLD)
    if form.issue:
        box = pg.Rect(305, 426, 669, 36) if form.kind == "leave" else pg.Rect(233, 546, 815, 36)
        c.box(box, "#532b40", RED)
        c.text("!", box.x + 13, box.y + 10, 16, RED, True)
        c.text(form.issue, box.x + 43, box.y + 7, 16, WHITE, width=box.w - 57)
        phase = (c.animation_time - form.rejected) / .26
        if not c.reduced_motion and 0 <= phase < 1:
            draw_contacts(c.screen, phase, [(box, RED, True)], [])
