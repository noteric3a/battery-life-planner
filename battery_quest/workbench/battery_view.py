"""Product overviews and target-runtime checks for the current breadboard."""

import webbrowser

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.console import GOLD, INK, LINE, MINT, MUTED, PANEL, TILE, WHITE, font, info_button
from battery_quest.common.wiring import BATTERIES
from battery_quest.planner.battery_packs import assess, pack_name, packs_for
from battery_quest.planner.charts import runtime_text
from calculations import nominal_energy_wh, watts_to_milliwatts

PACK_ACTION = pg.Rect(47, 636, 240, 37)
PACK_BACK = pg.Rect(1060, 114, 185, 39)


def pack_card(index, count):
    stride = min(63, 393 // count)
    return pg.Rect(47, 235 + index * stride, 240, stride - 5)


def battery_key(app, key):
    """Browse without editing the circuit. Only the explicit action applies a pack."""
    c = app.canvas
    packs = packs_for(app.supply)
    names = list(packs)
    selected = names.index(app.pack_key)
    if key == pg.K_ESCAPE:
        if app.lesson:
            app.lesson.dismiss()
        else:
            c.press(PACK_BACK.center)
            app.leave_batteries()
    elif key in (pg.K_UP, pg.K_DOWN, pg.K_HOME, pg.K_END):
        index = {pg.K_UP: selected - 1, pg.K_DOWN: selected + 1, pg.K_HOME: 0, pg.K_END: -1}[key]
        index %= len(names)
        c.press(pack_card(index, len(names)).center)
        app.graph_pointer = None
        app.preview_pack(names[index])
    elif key in (pg.K_RETURN, pg.K_KP_ENTER):
        if app.lesson and app.lesson.step == 0:
            c.press(pack_card(selected, len(names)).center)
            app.preview_pack(app.pack_key)
        elif app.lesson:
            c.press(PACK_ACTION.center)
            app.lesson.start()
        elif app.pack_key != pack_name(app.supply):
            c.press(PACK_ACTION.center)
            app.choose_pack(app.pack_key, packs[app.pack_key])
        else:
            c.press(PACK_BACK.center)
            app.leave_batteries()


def recommendation_text(results):
    """Explain the actual catalog decision once per simulation."""
    chosen = results[0]
    required = chosen.load_w * chosen.target_h / chosen.supply.efficiency
    if len(results) == 1:
        longest = max(assess(pack, chosen).hours for pack in BATTERIES.values())
        reason = "Packs that last long enough lack a sufficient verified current rating."
        if longest < chosen.target_h:
            reason = (
                f"The longest estimate is {runtime_text(longest)}. Your target is {chosen.target_h:g} h."
            )
        return (
            "No catalog pack meets both requirements",
            reason,
            f"Need {required:,.2f} Wh. Try a larger rated pack or external power.",
        )

    recommended = results[1]
    pack = BATTERIES[recommended.supply.product]
    fit = assess(pack, chosen)
    energy = nominal_energy_wh(pack["capacity_mah"], pack["battery_v"])
    return (
        f"Need {required:,.2f} Wh at {chosen.supply.efficiency:.0%} efficiency. {energy:g} Wh is the smallest fit.",
        f"{runtime_text(fit.hours)} estimated  /  {chosen.target_h:g} h target",
        f"{fit.peak_ma:,.2f} mA peak  /  {pack['continuous_ma']:,g} mA rated",
    )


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
            ink = font(14 if stripe.w < 60 else 16).render(text, True, INK)
            c.screen.blit(ink, ink.get_rect(midtop=(stripe.centerx, stripe.top + 5 + i * 21)))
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
    """Render pack choices, fit information and any active battery lesson."""
    c = app.canvas
    packs = packs_for(app.supply)
    name = app.pack_key if app.pack_key in packs else next(iter(packs))
    pack = packs[name]
    results = app.chart.results if app.chart else app.preview_results
    if not app.lesson:
        c.text("Battery overview", 32, 124, 21, WHITE, True)
        c.text("Up / Down   Preview      Enter   Confirm      Esc   Back", 458, 124, 16, MUTED)
        c.button(PACK_BACK, "Runtime graph" if app.chart else "Sandbox", app.leave_batteries, picture="back")
    c.box((32, 176, 270, 512), PANEL, LINE)
    c.text("Pack library", 48, 198, 13, MINT, True)
    index = list(packs).index(name)
    selected = pack_card(index, len(packs))
    focus = round(c.menu.slide(c, "battery focus", selected.centery))
    for n in range(5):
        c.box((35, focus - 7 + n * 3, 10 - 3 * abs(n - 2), 3), GOLD)
    for i, (key, item) in enumerate(packs.items()):
        color = MINT if key == name else TILE
        fg = board_buttons.NAVY if key == name else WHITE
        card = pack_card(i, len(packs))
        board_buttons.draw(c, card, "", color, fg)
        face = c.button_face(card)
        label = f"{key} · {item['capacity_mah']:g} mAh"
        size = 14 if font(15).size(label)[0] > 224 else 15
        c.text(label, face.x + 8, face.y + 6, size, fg, width=224)
        status = "View pack specifications"
        if results:
            fit = assess(item, results[0])
            status = f"{fit.status}  ·  {runtime_text(fit.hours)}"
        c.text(status, face.x + 8, face.bottom - 26, 14, fg, width=224)
        c.targets.append((card, lambda k=key: app.preview_pack(k)))
    if app.lesson:
        app.lesson.draw_pack_action()
    elif name == pack_name(app.supply):
        c.button(PACK_ACTION, "Keep battery [Enter]", app.leave_batteries, picture="log")
    else:
        label = "Test pack [Enter]" if app.chart else "Use battery [Enter]"
        c.button(PACK_ACTION, label, lambda: app.choose_pack(name, pack), MINT, INK, picture="bolt")
    c.box((318, 176, 395, 512), PANEL, LINE)
    c.text(name, 340, 199, 16, WHITE, True, width=268)
    current = name == pack_name(app.supply)
    c.text("In use" if current else "Preview", 620, 198, 16, MINT if current else GOLD)
    caption = "Protected Li-polymer pouch" if "source" in pack else "User-defined battery"
    if "cells" in pack:
        caption = f"{pack['model']}  ·  {pack['description']}"
    c.text(caption, 340, 232, 16, MUTED)
    lift = min(8, abs(focus - selected.centery) // 4)
    draw_pack(c, (333, 258 - lift, 360, 266), pack, name)
    energy_wh = nominal_energy_wh(pack["capacity_mah"], pack["battery_v"])
    c.text(
        f"{pack['battery_v']:g} V nominal    ·    {energy_wh:g} Wh",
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
    recommendation = pack_name(results[1].supply) if len(results) > 1 else "No catalog pack qualifies"
    c.text(f"Recommended   ·   {recommendation}", 750, 284, 16, GOLD, width=450)
    info_button(c, (1220, 293), app.dialogs.battery_help)
    case = results[0]
    fit = assess(pack, case)
    c.text(runtime_text(fit.hours), 750, 332, 25, WHITE, True, width=470)
    color = MINT if fit.status == "Meets target" else GOLD
    c.text(fit.status, 750, 386, 19, color)
    # The estimate is immediate. Only the segmented duration gauge eases to the new value.
    pct = min(1, fit.hours / case.target_h)
    width = round(470 * c.menu.slide(c, "battery duration", pct))
    c.box((750, 370, 470, 9), INK)
    if width:
        c.box((750, 370, width, 9), color)
        c.box((750, 370, width, 2), WHITE)
    for dx in range(47, 470, 47):
        c.box((750 + dx, 370, 3, 9), PANEL)
    duration = "Full duration"
    if pct < 1:
        duration = "<1% of goal" if pct < .01 else f"{int(pct * 100)}% of goal"
    c.text(duration, 1090, 391, 15, MUTED)
    current = f"{pack['continuous_ma']:g} mA" if "continuous_ma" in pack else "Unknown"
    peak = f"{fit.peak_ma:.1f} mA" if fit.peak_ma is not None else "Needs cell cutoff voltage"
    c.text(f"Peak pack draw at cutoff    {peak}", 750, 432, 15)
    c.text(f"Rated continuous discharge    {current}", 750, 461, 15)
    c.text(f"Average circuit load    {watts_to_milliwatts(case.load_w):.2f} mW", 750, 490, 15)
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
    if app.lesson:
        app.lesson.draw()
