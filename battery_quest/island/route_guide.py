"""A two-input selector and the shared key for both routing lessons."""

from functools import partial
from math import pi, sin

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.common.contact_motion import along, arc_lengths
from battery_quest.island import guide_reaction, island_elephant, lesson_zoom, selector_xray
from battery_quest.island.fixtures import capture_frame
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, center
from battery_quest.island.island_signals import prompt_ring, signal_lamp

XRAY = pg.Rect(947, 511, 173, 48)
SELECTOR_CENTER = (842, 405)
CONTROLS = {
    "A": pg.Rect(586, 341, 134, 48),
    "B": pg.Rect(586, 421, 134, 48),
    "C": pg.Rect(769, 511, 146, 48),
}


def selected(demo):
    return "B" if demo.bits["C"] else "A"


def toggle_xray(c, demo):
    """Pin the diagram or hide it until the pointer leaves."""
    demo.xray_pinned = not demo.xray_pinned
    demo.xray_wait_for_leave = not demo.xray_pinned
    c.press(lesson_zoom.point(demo, XRAY.center))


def prompt(demo):
    """Keep the question about the current selection, including out-of-order taps."""
    choice = selected(demo)
    if demo.step == demo.last_step:
        other = "B" if choice == "A" else "A"
        return f"Try changing {other}. Does the output change?"
    if demo.next_input:
        pin, _ = demo.next_input
        if pin == "C":
            return "Watch the gold path. Which input will reach the lamp?"
        if pin != choice:
            return f"C picks {choice}. Changing {pin} won’t change the lamp."
        return f"C picks {choice}. Watch the lamp copy {choice}."
    return f"The lamp copies {choice}. Both are {demo.result['L']}. Choose Next."


def changed(c, demo, pin):
    """Play one response to a changed bit. Reduced motion always shows the final state."""
    slide = c.menu.motion(c, (demo, "selector", pin), demo.bits[pin], .46)
    if slide.origin == slide.target:
        return 1.0
    return min(1.0, (c.animation_time - slide.start) / slide.duration)


def symbol(c, x, y, select):
    """Draw a two-to-one multiplexer, with the selector entering from below."""
    corners = ((x - 73, y - 83), (x + 73, y - 45), (x + 73, y + 45), (x - 73, y + 83))
    pg.draw.polygon(c.screen, "#071829", [(u + 4, v + 5) for u, v in corners])
    pg.draw.polygon(c.screen, "#123b4b", corners)
    pg.draw.lines(c.screen, FOAM, True, corners, 4)
    for index, dy in enumerate((-40, 40)):
        active = index == select
        ink = GOLD if active else "#7794a6"
        pg.draw.line(c.screen, ink, (x - 73, y + dy), (x - 37, y + dy), 5)
        center(c, str(index), (x - 53, y + dy // 2), 15, GOLD if active else FOAM, True)
        c.box((x - 42, y + dy - 5, 11, 11), ink)
    lift = 40 if select else -40
    path = ((x - 37, y + lift), (x + 35, y), (x + 73, y))
    pg.draw.lines(c.screen, GOLD, False, path, 5)
    pg.draw.circle(c.screen, GOLD, path[1], 7)
    pg.draw.circle(c.screen, DEEP, path[1], 3)
    c.box((x - 5, y + 59, 11, 11), MINT)


def circuit(c, demo):
    """Show two clickable inputs, one selector and one output in both zoom sizes."""
    picked, select = selected(demo), demo.bits["C"]
    value = demo.result["L"]
    ages = {pin: changed(c, demo, pin) for pin in "ABC"}
    travel = min(ages["C"], ages[picked])
    center(c, "Inputs", (653, 323), 18, FOAM)
    for pin in ("A", "B"):
        rect = CONTROLS[pin]
        ink = GOLD if pin == picked else "#7794a6"
        pg.draw.line(c.screen, ink, rect.midright, (769, rect.centery), 5)
    x, y = SELECTOR_CENTER
    if demo.xray_wait_for_leave and not selector_xray.FACE.move(x, y).collidepoint(c.pointer):
        demo.xray_wait_for_leave = False
    scan = selector_xray.reveal(c, demo, x, y, demo.xray_pinned, allow_hover=not demo.xray_wait_for_leave)
    pg.draw.line(c.screen, MINT, (842, 469), CONTROLS["C"].midtop, 4)
    center(c, "Selector", (670, 535), 18, MINT, True)
    pg.draw.line(c.screen, GOLD, (915, 405), (994, 405), 5)
    pg.draw.polygon(c.screen, GOLD, ((979, 395), (996, 405), (979, 415)))
    if scan is not None:
        bits = (demo.bits["A"], demo.bits["B"], select)
        gates = selector_xray.live(demo.game) if hasattr(demo, "game") else selector_xray.example(*bits)
        selector_xray.draw(c, x, y, bits, gates, scan, ages=ages)
    else:
        symbol(c, x, y, select)
    if scan is None and travel < 1:
        y = CONTROLS[picked].centery
        path = ((720, y), (805, y), (877, 405), (988, 405))
        lengths = arc_lengths(path)
        _, (x, y) = along(path, lengths, lengths[-1] * travel)
        c.box((x - 6, y - 6, 13, 13), DEEP)
        c.box((x - 4, y - 4, 9, 9), WHITE)

    ink = MINT if value else FOAM
    c.box((1002, 340, 118, 130), SEA, ink)
    center(c, "Output", (1061, 358), 18, WHITE)
    signal_lamp(c, demo, 1061, 402, value == 1, False,
                frame=capture_frame(travel * .72) if value else 0)
    center(c, f"{value}  {'On' if value else 'Off'}", (1061, 447), 16, ink, True)
    caption = "X-ray [X]"
    if demo.xray_pinned:
        caption = "Hide [X]"
    elif scan is not None:
        caption = "Pin [X]"
    c.button(XRAY, caption, partial(toggle_xray, c, demo),
             MINT if demo.xray_pinned else TILE, INK if demo.xray_pinned else WHITE, picture="lens")
    action = demo.next_input
    for index, (pin, rect) in enumerate(CONTROLS.items(), 1):
        bit = demo.bits[pin]
        c.button(rect, f"{pin} = {bit}   [{index}]", partial(demo.toggle, pin),
                 MINT if bit else TILE, INK if bit else WHITE, picture="high" if bit else "low")
        prompt_ring(c, demo, rect, bool(action and action[0] == pin))
    return scan is not None


def draw(c, demo, *, large=False):
    """Give the guide one visual key instead of a second circuit."""
    split = demo.index == 36
    selector = "B" if split else "C"
    options = ("L0", "L1") if split else ("A", "B")
    choice = options[demo.bits[selector]]
    ages = {pin: changed(c, demo, pin) for pin in demo.bits}
    reaction = min(ages.values())
    pose = island_elephant.POINT if reaction < 1 or c.reduced_motion else island_elephant.IDLE
    if large:
        c.box((478, 724, 394, 44), SEA, EDGE)
        center(c, f"{selector} = {demo.bits[selector]} picks {choice}", (634, 746), 19, GOLD, True)
        image = island_elephant.sprite(pose, 58)
        c.screen.blit(image, image.get_rect(midbottom=(825, 767)))
        return

    lift = round(6 * sin(pi * reaction))
    pg.draw.ellipse(c.screen, DEEP, (285, 361, 98, 12))
    image = island_elephant.sprite(pose, 150)
    c.screen.blit(image, image.get_rect(midbottom=(334, 369 - lift)))
    if reaction < 1:
        image = guide_reaction.thought("bulb" if any(demo.result.values()) else "?")
        c.screen.blit(image, image.get_rect(center=(445, 271 - lift)))

    c.box((142, 391, 385, 189), DEEP, EDGE)
    title = "B picks one lamp" if split else "C picks one input"
    center(c, title, (334, 421), 18, WHITE, True)
    for index, pin in enumerate(options):
        # Follow the symbol top to bottom. Uplink (L1) is the upper dock.
        y = 476 + 58 * (1 - index if split else index)
        active = choice == pin
        ink = GOLD if active else FOAM
        c.box((167, y - 23, 335, 46), SEA if active else DEEP, ink if active else EDGE)
        center(c, f"{selector} = {index}", (253, y), 19, ink, True)
        pg.draw.line(c.screen, ink, (315, y), (360, y), 4)
        pg.draw.polygon(c.screen, ink, ((354, y - 8), (366, y), (354, y + 8)))
        center(c, pin, (415, y), 20, ink, True)
        if active:
            pg.draw.polygon(c.screen, GOLD, ((181, y - 8), (192, y), (181, y + 8)))
