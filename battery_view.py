"""Product overviews and target-runtime checks for the current breadboard."""

import webbrowser
from dataclasses import dataclass

import pygame as pg

from charts import runtime_text
from console import GOLD, INK, LINE, MINT, MUTED, PANEL, TILE, WHITE, font, info_button
from power_model import Supply, estimate_runtime
from wiring import BATTERIES


@dataclass(frozen=True)
class Fit:
    hours: float
    peak_ma: float | None
    status: str


def assess(pack, case):
    supply = Supply(pack["capacity_mah"], pack["battery_v"], case.supply.rail_v, case.supply.efficiency)
    _, hours = estimate_runtime(supply, case.load_w)
    # Allow simultaneous active loads, using sleep for a schedule that never wakes.
    peak_mw = sum(
        max(p.active_ma if p.duty > 0 else 0, p.sleep_ma if p.duty < 1 else 0) * (p.rail_v or supply.rail_v)
        for p in case.components
    )
    peak = peak_mw / (supply.efficiency * pack["cutoff_v"]) if pack.get("cutoff_v") else None
    status = "Meets target"
    if hours < case.target_h:
        status = "Too little energy"
    if peak is None and hours >= case.target_h:
        status = "Verify discharge rating"
    if peak is not None and peak > pack["continuous_ma"]:
        status = "Exceeds current rating"
    return Fit(hours, peak, status)


def packs_for(supplies):
    packs = dict(BATTERIES)
    for label, supply in zip(("Baseline", "Alternative"), supplies):
        values = (supply.capacity_mah, supply.battery_v)
        if any((p["capacity_mah"], p["battery_v"]) == values for p in packs.values()):
            continue
        packs[f"{label} custom pack"] = {"capacity_mah": values[0], "battery_v": values[1]}
    return packs


def draw_pack(c, box, pack, name):
    """An original top-view illustration, proportioned to each pack's listed dimensions."""
    x, y, w, h = box
    dims = pack.get("size_mm", [36, 52])
    scale = min((w - 100) / dims[0], (h - 80) / dims[1])
    body = pg.Rect(0, 0, round(dims[0] * scale), round(dims[1] * scale))
    body.center = (x + w // 2 - 9, y + h // 2 + 15)
    jack = (body.right + 22, body.top - 24)
    for dx, color in ((0, "#313e48"), (6, "#cc534c")):
        pg.draw.lines(
            c.screen,
            color,
            False,
            [
                (body.centerx + dx, body.top + 12),
                (body.centerx + dx, body.top - 14 - dx),
                (jack[0] + dx, body.top - 14 - dx),
                (jack[0] + dx, jack[1] - 10),
            ],
            4,
        )
    if "cells" in pack:
        c.box((jack[0] - 4, jack[1] - 22, 19, 16), "#e58d37", "#633c21")
        c.box(body.move(3, 4), INK)
        c.box(body, "#313d49", "#77848f")
        stripe = pg.Rect(body.left + 4, body.centery - 37, body.w - 8, 74)
        c.box(stripe, "#e59747", "#ffbb6c")
        for i, text in enumerate((f"{pack['cells']}S", f"{pack['battery_v']:g} V", "LiPo")):
            ink = font(16).render(text, True, INK)
            c.screen.blit(ink, ink.get_rect(midtop=(stripe.centerx, stripe.top+5+i*21)))
        return
    c.box((jack[0] - 4, jack[1] - 22, 17, 16), "#ece8d6", "#819094")
    c.box(body.move(4, 5), "#0b1826")
    c.box(body, "#acb8ba", "#f4f4db")
    c.box(body.inflate(-12, -12), "#cbd2d4", "#8e9a9f")
    for offset, color in ((7, "#eff1ed"), (9, "#e3e8e5"), (12, "#c5cbcd")):
        pg.draw.line(
            c.screen, color, (body.left + offset, body.top + 18), (body.left + offset, body.bottom - 10), 2
        )
    pg.draw.lines(
        c.screen,
        "#e4e9e5",
        False,
        [
            (body.left + 15, body.bottom - 12),
            (body.right - 15, body.bottom - 12),
            (body.right - 10, body.bottom - 18),
        ],
        2,
    )
    for dx in (0, 7):
        c.box((jack[0] - 2 + dx, jack[1] - 20, 4, 7), "#788386")
    c.box((body.centerx - 15, body.top - 3, 29, 10), "#926d42")
    c.box((body.left + 3, body.top + 2, body.width - 6, 13), "#c2974f")
    label = pg.Rect(body.left + 10, body.centery - 25, body.width - 20, 66)
    c.box(label, "#e9eadd")
    for line, yy in (
        (name.split()[-1], label.y + 1),
        (f"{pack['capacity_mah']:g} mAh", label.y + 23),
        (f"{pack['battery_v']:g} V", label.y + 43),
    ):
        ink = font(16).render(line, True, INK)
        c.screen.blit(ink, ink.get_rect(midtop=(label.centerx, yy)))


def draw_batteries(app):
    c = app.canvas
    packs = packs_for(app.supplies)
    name = app.pack_key if app.pack_key in packs else next(iter(packs))
    pack = packs[name]
    results = app.chart.results if app.chart else app.preview_results
    c.text("Battery overview", 32, 124, 21, WHITE, True)
    c.button((1060, 114, 185, 36), "<  Runtime graph" if app.chart else "<  Workbench", app.leave_batteries)
    c.box((32, 176, 270, 512), PANEL, LINE)
    c.text("Pack library", 48, 198, 13, MINT, True)
    for i, (key, item) in enumerate(packs.items()):
        color = MINT if key == name else TILE
        fg = INK if key == name else WHITE
        card = pg.Rect(47, 235 + i * 63, 240, 56)
        c.box(card, color, LINE)
        c.text(f"{key}   ·   {item['capacity_mah']:g} mAh", card.x + 10, card.y + 9, 15, fg, width=220)
        status = "View pack specifications"
        if results:
            fit = assess(item, results[app.battery_case])
            status = f"{fit.status}  ·  {runtime_text(fit.hours)}"
        c.text(status, card.x + 10, card.y + 33, 12, fg, width=220)
        c.targets.append((card, lambda k=key: setattr(app, "pack_key", k)))
    c.box((318, 176, 395, 512), PANEL, LINE)
    c.text(name, 340, 199, 16, WHITE, True, width=350)
    caption = "Protected Li-polymer pouch" if "source" in pack else "User-defined battery"
    if "cells" in pack:
        caption = f"{pack['model']}  ·  {pack['description']}"
    c.text(caption, 340, 232, 16, MUTED)
    draw_pack(c, (333, 258, 360, 266), pack, name)
    c.text(
        f"{pack['battery_v']:g} V nominal    ·    {pack['capacity_mah'] * pack['battery_v'] / 1000:g} Wh",
        340,
        540,
        18,
    )
    if "size_mm" in pack:
        dimensions = " × ".join(f"{n:g}" for n in pack["size_mm"])
        c.text(f"{dimensions} mm    ·    {pack['mass_g']:g} g", 340, 577, 15, MUTED)
        c.text(pack.get("connector", "2-pin JST-PH") + " connector", 340, 606, 15, MUTED)
        c.button((340, 638, 146, 31), "Product page", lambda: webbrowser.open(pack["source"]))
        if "datasheet" in pack:
            c.button((503, 638, 152, 31), "Pack datasheet", lambda: webbrowser.open(pack["datasheet"]))
    c.box((730, 176, 515, 512), PANEL, LINE)
    c.text("Circuit fit", 750, 199, 14, MINT, True)
    c.text(f"Runtime goal    {app.target:g} hours", 750, 239, 18, WHITE)
    if not results:
        c.text("Wire a complete circuit to preview runtime and peak draw.", 750, 301, 15, GOLD)
        c.text(app.preview_error, 750, 334, 14, MUTED, width=470)
        return
    for i, case in enumerate(results):
        active = i == app.battery_case
        c.button(
            (750 + i * 160, 278, 148, 34),
            case.name,
            lambda n=i: setattr(app, "battery_case", n),
            MINT if active else TILE,
            INK if active else WHITE,
        )
    info_button(c,(1090,295), app.dialogs.scenarios)
    case = results[app.battery_case]
    fit = assess(pack, case)
    c.text(runtime_text(fit.hours), 750, 340, 25, WHITE, True, width=470)
    c.text(fit.status, 750, 385, 19, GOLD)
    current = f"{pack['continuous_ma']:g} mA" if "continuous_ma" in pack else "Unknown"
    peak = f"{fit.peak_ma:.1f} mA" if fit.peak_ma is not None else "Needs cell cutoff voltage"
    c.text(f"Peak pack draw at cutoff    {peak}", 750, 432, 15)
    c.text(f"Rated continuous discharge    {current}", 750, 461, 15)
    c.text(f"Average circuit load    {case.load_w * 1000:.2f} mW", 750, 490, 15)
    c.text(f"Conversion efficiency    {case.supply.efficiency:.0%}", 750, 519, 15)
    statuses = {assess(p, case).status for p in packs.values()}
    message = "Use external power or a larger, suitably rated pack."
    if "Verify discharge rating" in statuses:
        message = "Custom pack meets duration. Check its current rating."
    if "Meets target" in statuses:
        message = "A listed pack meets the target without external power."
    c.text(message, 750, 573, 15, MINT, width=478)
    c.text("Assumes a converter for each required rail voltage.", 750, 611, 14, MUTED)
    c.text("Peak assumes simultaneous active loads.", 750, 634, 14, MUTED)
