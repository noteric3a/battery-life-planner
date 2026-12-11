"""Pixel artwork and HUD elements for Signal Island."""

from functools import cache
from itertools import pairwise
from math import cos, hypot, pi, sin

import pygame as pg

from battery_quest.common.console import GOLD, MINT, MUTED, WHITE, font
from battery_quest.island.island_map import MAP, SCENERY_SIZE, VIEWPORT, extend_trail, map_target
from battery_quest.island.island_pulse import YELLOW, pulse
from battery_quest.island.island_route import ROUTES, display_number, is_lab
from battery_quest.paths import ASSETS

GUIDE = "Tralalero Tralala"
SEA, DEEP, EDGE, FOAM = "#113349", "#0b2136", "#376481", "#98dce5"
SUN = "#ffe094"
# Stop positions follow each winding trail in play order. Index the resulting
# map by permanent save key so clicks, labels and draft markers always agree.
TRAILS = (
    (
        (100, 693),
        (298, 618),
        (482, 672),
        (686, 609),
        (837, 502),
        (629, 442),
        (446, 488),
        (247, 405),
        (105, 278),
        (333, 195),
        (575, 271),
        (801, 170),
    ),
    (
        (104, 683),
        (291, 641),
        (473, 688),
        (654, 642),
        (836, 673),
        (804, 490),
        (627, 461),
        (441, 514),
        (265, 464),
        (105, 503),
        (139, 327),
        (310, 300),
        (495, 341),
        (682, 311),
        (842, 346),
        (797, 169),
        (606, 145),
        (448, 190),
        (266, 151),
        (92, 175),
    ),
    (
        (836, 681),
        (633, 622),
        (465, 688),
        (288, 630),
        (101, 675),
        (142, 467),
        (313, 419),
        (484, 486),
        (688, 405),
        (835, 470),
        (779, 236),
        (553, 179),
        (359, 250),
        (143, 169),
    ),
)
STOPS = {
    level: point
    for route, positions in zip(ROUTES, TRAILS, strict=True)
    for level, point in zip(route, extend_trail(positions), strict=True)
}
FERRY = (138, STOPS[6][1] + 24)


def center(c, label, pos, size=16, color=WHITE, bold=False):
    """Draw a label around its midpoint so different captions share the same anchor."""
    image = font(size, bold).render(str(label), True, color)
    c.screen.blit(image, image.get_rect(center=pos))


def wrap(c, text, box, size=17, color=WHITE, gap=5, *, visible=None):
    """Lay out the complete text before revealing individual letters."""
    x, y, w, h = box
    face = font(size)
    lines = []
    for word in text.split():
        if not lines or face.size(lines[-1] + " " + word)[0] > w:
            lines.append(word)
        else:
            lines[-1] += " " + word
    if len(lines) * (face.get_height() + gap) - gap > h and size > 14:
        return wrap(c, text, box, size - 1, color, gap - 1, visible=visible)
    for line in lines:
        if visible is None:
            c.text(line, x, y, size, color)
        elif visible > 0:
            c.text(line[:visible], x, y, size, color)
            visible -= len(line) + 1
        y += face.get_height() + gap
    return y


def pixel_scenery(source, size):
    """Limit scenery detail to a three-pixel grid without softening the UI over it."""
    grid = tuple(round(n / 3) for n in size)
    # Light filtering before pixel sampling preserves highlights on small details.
    half = pg.transform.smoothscale(source, tuple(2 * n for n in grid))
    return pg.transform.scale(pg.transform.scale(half, grid), size)


@cache
def sprite(width, jumping):
    """Scale the shark's standing or jumping pose while retaining its pixel edges."""
    original = pg.image.load(
        ASSETS / ("tralalero-jump.png" if jumping else "tralalero.png")
    ).convert_alpha()
    small = pg.transform.smoothscale(original, (100, 72))
    return pg.transform.scale(small, (width, round(width * 0.72)))


def shark(c, x, floor, width, time, excited=False):
    """Animate the guide and nearby bubbles, respecting the reduced motion setting."""
    t = 0 if c.reduced_motion else time
    lift = round(3 + 3 * sin(4 * t)) if not excited else round(16 * abs(sin(5 * t)))
    if c.reduced_motion:
        lift = 0
    shadow = pg.Rect(0, 0, round(width * 0.8) - lift, 9)
    shadow.center = (x, floor)
    pg.draw.ellipse(c.screen, "#071c32", shadow)
    image = sprite(width, excited and lift > 8)
    c.screen.blit(image, image.get_rect(midbottom=(x, floor - lift)))
    for i in range(4):
        f = (t * 0.38 + i / 4) % 1
        side = 1 if i % 2 else -1
        pos = (round(x + side * (width * 0.52 + 6 * sin(f * 7))), round(floor - f * width * 0.77))
        pg.draw.circle(c.screen, EDGE, pos, 3 + i, 1)
        pg.draw.circle(c.screen, FOAM, (pos[0] - 1, pos[1] - 2), 1)


@cache
def pointing_pose(right, raised, reach):
    """Draw a jointed pectoral fin on the same pixel grid as the walking sprite."""
    pose = pg.Surface((124, 80), pg.SRCALPHA)
    pose.blit(sprite(100, False), (24, 0))
    # Sweep below the jaw to point back up at the power rails without covering the eye.
    low = [
        (72, 34),
        (65, 33),
        (57, 39),
        (46, 46),
        (13, 56),
        (12, 58),
        (31, 58),
        (51, 55),
        (67, 50),
        (75, 42),
    ]
    high = [
        (72, 34),
        (64, 34),
        (54, 41),
        (42, 42),
        (13, 24),
        (12, 26),
        (25, 44),
        (40, 53),
        (59, 54),
        (74, 44),
    ]
    outline = high if raised else low

    # Retract the tip toward the shoulder and lower it between pointing beats.
    def bend(x, y):
        """Retract points near the fin tip while keeping the shoulder anchored."""
        pull = (6 - reach) * max(0, 64 - x) / 52
        return round(x + 3 * pull), round(y + pull * (3 if raised else 1))

    path = [bend(x, y) for x, y in outline]
    pg.draw.polygon(pose, "#374362", path)
    pg.draw.polygon(pose, "#606e90", path[:5] + [bend(44, 49 if raised else 51), (67, 44)])
    pg.draw.lines(pose, "#a1badd", False, path[:5], 2)
    pg.draw.lines(pose, "#111835", False, path, 2)
    pg.draw.lines(pose, "#90b2d5", False, [(66, 37), (61, 41), (57, 43)], 1)
    if right:
        pose = pg.transform.flip(pose, True, False)
    return pg.transform.scale_by(pose, 2)


def point_out(c, target, age, pointer, *, gesture=None, face_right=None):
    """Indicate one specific contact. Leave it clickable and step aside for the mouse."""
    x, y = target
    t = 0 if c.reduced_motion else age
    radius = 17 + round(2 * sin(8 * t))
    for delta, color in ((2, DEEP), (0, "#ff643d"), (-2, "#fff3b7")):
        pg.draw.circle(c.screen, color, target, radius + delta, 2)
    if age > 4:
        return
    if gesture:
        gesture(c, target, t, pointer)
        return
    right = x > 470 if face_right is None else face_right
    raised = y < 316
    reach = 6 if c.reduced_motion else min(6, round(24 * age), round(5 + 1.5 * sin(8 * t)))
    pose = pointing_pose(right, raised, reach)
    rect = pose.get_rect(topleft=(x - pose.get_width() if right else x, y - (34 if raised else 139)))
    rect.y += round(3 * sin(4 * t))
    if not rect.inflate(-54, -16).collidepoint(pointer):
        c.screen.blit(pose, rect)


def star(surface, x, y, r, fraction):
    """Clip the gold fill to the earned fraction of a single outlined star."""
    points = [
        (
            x + round(r * (1 if i % 2 == 0 else 0.49) * sin(i * pi / 5)),
            y - round(r * (1 if i % 2 == 0 else 0.49) * cos(i * pi / 5)),
        )
        for i in range(10)
    ]
    pg.draw.polygon(surface, "#8294a1", points)
    clip = surface.get_clip()
    if fraction > 0:
        surface.set_clip(clip.clip(pg.Rect(x - r, y - r, round((r * 2 + 1) * min(1, fraction)), 2 * r + 1)))
        pg.draw.polygon(surface, "#ffce43", points)
        surface.set_clip(clip)
    pg.draw.polygon(surface, "#132438", points, max(2, r // 10))


def stars(c, x, y, r, amount):
    """Arrange the three score stars in an arc and distribute any half star."""
    for i in range(3):
        star(c.screen, x + (i - 1) * (2 * r + 2), y + abs(i - 1) * 3, r, amount - i)


@cache
def region_image(world, size=MAP.size):
    """Prepare the map background for a particular world."""
    asset = ("island.png", "berry-forest.png", "clockwork-theatre.png")[world]
    source = pg.image.load(ASSETS / asset).convert()
    if size != MAP.size:
        # Keep the shapes of landmarks when cropping the taller trail backdrop.
        crop = source.get_rect()
        crop.width = min(crop.width, round(crop.height * size[0] / size[1]))
        crop.centerx = source.get_width() // 2
        source = source.subsurface(crop)
    image = pixel_scenery(source, size)
    if world:
        # Keep the trail and unearned stars readable on the brighter new maps.
        image.fill("#abc3be" if world == 1 else "#c8bdd8", special_flags=pg.BLEND_RGB_MULT)
    return image


def trail(c, lessons, view, unlocked, best, focus, t, world):
    """Connect the route stops and draw their progress markers over the island."""
    view.backdrop(c.screen, region_image(world, SCENERY_SIZE))
    for i, k in pairwise(view.stops):
        x, y = view.point(i)
        u, v = view.point(k)
        if min(y, v) > VIEWPORT.bottom or max(y, v) + 12 < VIEWPORT.top:
            continue
        steps = max(2, round(hypot(u - x, v - y) / 20))
        for j in range(1, steps):
            f = j / steps
            dot = (round(x + (u - x) * f), round(y + (v - y) * f + sin(pi * f) * 12))
            # Leave breathing room for badges, stars and the title plates
            # where the route doubles back onto the next row.
            if any(
                (abs(dot[0] - cx) < 35 and -54 <= dot[1] - cy <= 29)
                or (abs(dot[0] - cx) < 71 and 23 <= dot[1] - cy <= 58)
                for cx, cy in ((x, y), (u, v))
            ):
                continue
            pg.draw.circle(c.screen, DEEP, dot, 5)
            pg.draw.circle(c.screen, SUN if i in best or is_lab(k) else WHITE, dot, 3)
    for i in view.stops:
        x, y = view.point(i)
        if not VIEWPORT.top - 55 <= y <= VIEWPORT.bottom + 55:
            continue
        open_level = unlocked(i)
        fill = "#e2732e" if open_level else "#405773"
        if is_lab(i) and open_level:
            fill = "#80549e"
        if i in best:
            fill = "#168477"
        if i == focus:
            pg.draw.circle(c.screen, WHITE, (x, y), 30 + round(2 * sin(t * 4)), 3)
        for dy, rad, col in (
            (4, 25, DEEP),
            (0, 25, DEEP),
            (0, 22, SUN if open_level else MUTED),
            (0, 19, fill),
        ):
            pg.draw.circle(c.screen, col, (x, y + dy), rad)
        pg.draw.line(c.screen, WHITE, (x - 9, y - 14), (x + 5, y - 14), 2)
        badge = str(display_number(i)) if i else "GO"
        if is_lab(i):
            badge = f"B{display_number(i)}"
        center(c, badge, (x, y + 1), 15, WHITE, True)
        if i:
            stars(c, x, y - 37, 10, best.get(i, 0))
        label = lessons[i].title if i else "Tutorial"
        img = font(14).render(label, True, WHITE if open_level else MUTED)
        rect = img.get_rect(center=(x, y + 40))
        pg.draw.rect(c.screen, DEEP, rect.inflate(14, 6), border_radius=5)
        c.screen.blit(img, rect)


def ferry(c, view, action, unlocked, t):
    """Show the fork in the route even before the first logic stop is unlocked."""
    x, y = view.translate(FERRY)
    dock_x, dock_y = view.point(6)
    dock_x -= 31
    for j in range(1, 12):
        f = j / 12
        dot = (round(dock_x + (x - dock_x) * f), round(dock_y + (y - dock_y) * f + 12 * sin(pi * f)))
        pg.draw.circle(c.screen, DEEP, dot, 5)
        pg.draw.circle(c.screen, FOAM, dot, 3)
    deck = y + round(2 * sin(3 * t))
    pg.draw.polygon(
        c.screen, DEEP, [(x - 30, deck - 5), (x + 31, deck - 5), (x + 18, deck + 11), (x - 19, deck + 11)]
    )
    pg.draw.polygon(
        c.screen,
        SUN if unlocked else FOAM,
        [(x - 25, deck - 3), (x + 24, deck - 3), (x + 15, deck + 6), (x - 16, deck + 6)],
    )
    c.box((x - 2, deck - 40, 4, 36), DEEP)
    pg.draw.polygon(c.screen, WHITE, [(x - 4, deck - 38), (x - 4, deck - 9), (x - 23, deck - 9)])
    pg.draw.polygon(c.screen, "#eb9352", [(x + 3, deck - 34), (x + 22, deck - 9), (x + 3, deck - 9)])
    rect = pg.Rect(x - 89, y + 17, 178, 30)
    c.box(rect, DEEP, FOAM)
    center(c, "Ferry to Logic Grove", rect.center, 15, WHITE)
    map_target(c, pg.Rect(rect.x, y - 40, rect.w, 89), action)


def schematic(c, lesson, back, time=0, *, switch_open=False, toggle_switch=None):
    """Draw one valid topology from the passive lesson's actual junctions."""
    c.box((230, 140, 820, 510), SEA, FOAM)
    c.text("Circuit schematic", 263, 175, 20, SUN, True)
    c.button((882, 161, 130, 41), "Back", back)
    c.text("Each line is a connection. You can use any free hole on the same strip.", 265, 225, 16, MUTED)
    # Mirror the wiring tip below, even where another valid layout comes first.
    first = {"S1"} if any("switch" in m.label for m in lesson.modules) else {"R1"}
    if "A2" in lesson.pins:
        first.add("T1")
    groups = next((plan for plan in lesson.networks if first.issubset(plan[0])), lesson.networks[0])
    nodes = {p: i for i, group in enumerate(groups) for p in group}
    twin = "A2" in nodes
    step = 610 // (len(groups) - 1)
    y = 408
    # Parallel lanes start together and meet before the next component.
    stages = 2 if twin else len(groups) - 1
    phase = (time / 1.45) % (stages + 0.35)
    legend = "Yellow follows current from + to − through each part."
    if "S1" in nodes and toggle_switch:
        legend = (
            "The gap stops current. Click the switch to close it."
            if switch_open else "Click the switch to break the path and turn off the LED."
        )
    elif twin or any(len(group) > 2 and "M" not in group for group in groups):
        legend = "Current splits at the fork, then rejoins on its way to −."
    elif "M" in nodes:
        legend = "The meter reads voltage at M without drawing current."
    pg.draw.circle(c.screen, YELLOW, (273, 272), 6)
    c.text(legend, 292, 261, 16, SUN)
    traces = []

    def line(*points):
        """Trace a schematic wire through the given bends."""
        pg.draw.lines(c.screen, FOAM, False, points, 3)

    def junction(x):
        """Mark a shared node on the schematic's main horizontal path."""
        pg.draw.circle(c.screen, SUN, (x, y), 6)

    for i, sign in ((0, "+"), (len(groups) - 1, "−")):
        x = 335 + step * i
        pg.draw.circle(c.screen, DEEP, (x, y), 23)
        center(c, sign, (x, y), 22, SUN)
    lanes = {}
    for m in lesson.modules:
        if len(m.pins) == 2:
            key = tuple(nodes[p] for p in m.pins)
            lanes.setdefault(key, []).append(m)
    for (a, b), parts in lanes.items():
        left, right = 335 + step * a, 335 + step * b
        if twin:
            left = 335 if a == 0 else 640
            right = 945 if b == 3 else 640
        mid = (left + right) // 2
        start = left + 23 if a == 0 else left
        end = right - 23 if b == len(groups) - 1 else right
        diagram_phase = phase - (int(a != 0) if twin else a)
        if len(parts) > 1:
            # Both branches use the same entry and exit leads. Animate those leads once.
            for shared, progress in (
                (((start, y), (start + 26, y)), diagram_phase / 0.12),
                (((end - 26, y), (end, y)), (diagram_phase - 0.88) / 0.12),
            ):
                line(*shared)
                traces.append((shared, progress, ()))
        for j, m in enumerate(parts):
            row = y + int(132 * (j - (len(parts) - 1) / 2))
            if twin:
                row = y + (-66 if 1 in (a, b) else 66)
            incoming = (
                (start, row if twin and a else y),
                (start + 26, row if twin and a else y),
                (start + 26, row),
                (mid - 40, row),
            )
            outgoing = (
                (mid + 40, row),
                (end - 26, row),
                (end - 26, row if twin and b != 3 else y),
                (end, row if twin and b != 3 else y),
            )
            progress = diagram_phase
            if len(parts) > 1:
                incoming, outgoing = incoming[1:], outgoing[:-1]
                progress = (diagram_phase - 0.12) / 0.76
            line(*incoming)
            line(*outgoing)
            interior = ()
            if len(parts) > 1 or (twin and not a):
                junction(start + 26)
            if len(parts) > 1 or (twin and b == 3):
                junction(end - 26)
            if m.ohms:
                interior = tuple((mid - 30 + 10 * k, row + 12 * (-1) ** k) for k in range(7))
                line(incoming[-1], *interior, outgoing[0])
            elif "switch" in m.label:
                tip = (mid + 19, row - 24) if switch_open else (mid + 25, row)
                line((mid - 40, row), (mid - 25, row), tip)
                line((mid + 25, row), (mid + 40, row))
                if toggle_switch:
                    lever = pg.Rect(mid - 34, row - 34, 68, 52)
                    pg.draw.rect(c.screen, MINT, lever, 2, border_radius=5)
                    c.targets.append((lever, toggle_switch))
                for dx in (-25, 25):
                    pg.draw.circle(c.screen, GOLD, (mid + dx, row), 6)
            else:
                on = not switch_open and (c.reduced_motion or progress >= 0.5)
                color = "#62f59c" if m.profile.art == "green_led" else "#ff796d"
                if on:
                    glow = pg.Surface((72, 72), pg.SRCALPHA)
                    for r, alpha in ((35, 30), (28, 60), (22, 100)):
                        pg.draw.circle(glow, (*pg.Color(color)[:3], alpha), (36, 36), r)
                    c.screen.blit(glow, (mid - 36, row - 36))
                line((mid - 40, row), (mid - 17, row))
                pg.draw.polygon(
                    c.screen,
                    color if on else EDGE,
                    [(mid - 17, row - 16), (mid - 17, row + 16), (mid + 14, row)],
                )
                line((mid + 14, row - 17), (mid + 14, row + 17))
                line((mid + 14, row), (mid + 40, row))
                for dx in (-8, 5):
                    line((mid + dx, row - 16), (mid + dx + 10, row - 26), (mid + dx + 10, row - 21))
            label = "Open switch" if switch_open and "switch" in m.label else m.label
            center(c, label, (mid, row + 42), 15, WHITE)
            for dx, pin in zip((-45, 45), m.pins):
                center(c, pin, (mid + dx, row - 25), 15, SUN)
            if a and not twin and len(groups[a]) == 2:
                junction(left)
            spans = ((len(incoming) - 1, len(incoming) + len(interior)),) if m.ohms else ()
            traces.append(
                (outgoing[:2] if c.reduced_motion else incoming + interior + outgoing, progress, spans)
            )
    if "M" in nodes:
        x = 335 + step * nodes["M"]
        line((x, y), (x, y + 65))
        pg.draw.circle(c.screen, DEEP, (x, y + 84), 20)
        center(c, "M", (x, y + 84), 17, GOLD)
        junction(x)
    if not switch_open:
        for path, progress, spans in traces:
            pulse(c.screen, path, progress, steady=c.reduced_motion, resistors=spans)
    wrap(c, lesson.hints[1], (265, 552, 745, 70), 17, WHITE)
