"""Rendering and hit testing share one scaled copy of the planner breadboard."""

from functools import cache, lru_cache
from itertools import pairwise

import pygame as pg

from bench_view import SHELL, component_image, molded_board, near_segment, route, xy
from console import GOLD, INK, MINT
from island_art import DEEP, center
from island_circuit import bay
from wiring import ROWS, TOP_MINUS, TOP_PLUS, WIRE_COLORS, hole, strip, valid_hole

BOARD = pg.Rect(18, 162, 905, 446)
CONTACTS = tuple(
    hole(0, col, row) for col in range(30) for row in range(-2, 12) if valid_hole(hole(0, col, row))
)


def point(h):
    x, y = xy(h)
    return BOARD.x + round((x - SHELL.x) * 1.25), BOARD.y + round((y - SHELL.y) * 1.25)


@cache
def plastic():
    return pg.transform.smoothscale(molded_board(), BOARD.size)


@cache
def dots():
    return [(point(h), h[2], h[3]) for h in CONTACTS]


def contact(pos, page):
    if not BOARD.collidepoint(pos):
        return None
    for (x, y), col, row in dots():
        if (x - pos[0]) ** 2 + (y - pos[1]) ** 2 <= 12**2:
            return hole(page, col, row)
    return None


def block(slot):
    page, col, row = bay(slot)
    x, y = point(hole(page, col, 4 if row == 3 else 5))
    return pg.Rect(x - 77, y - 13, 154, 27)


def address(h):
    _, page, col, row = h
    rail = {-2: "Top +", -1: "Top −", 10: "Bottom +", 11: "Bottom −"}
    name = rail[row] if row in rail else f"{ROWS[row]}{col + 1}"
    return f"B{page + 1} / {name}"


@lru_cache(maxsize=512)
def arch(a, b):
    """Vary the loop height with span so branches stay visible."""
    x, y = a
    dx, dy = b[0] - x, b[1] - y
    rise = min(85, 16 + abs(dx) * 0.14)
    bend_x, bend_y = 0, 0
    if abs(dx) < abs(dy) * 0.4:
        bend_x = 22 if x < 470 else -22
    else:
        bend_y = rise if y + b[1] > 770 else -rise
    pts = []
    for i in range(25):
        t = i / 24
        f = 4 * t * (1 - t)
        px = x + t * dx + f * bend_x
        py = y + t * dy + f * bend_y
        pts.append((round(px), round(max(173, min(598, py)))))
    return pts


def wire_path(wire, page):
    a, b = wire
    if a[1] == b[1]:
        return arch(point(a), point(b))
    here = a if a[1] == page else b
    x, y = point(here)
    return [(x, y), (x + 12, y - 12), (x + 12, y - 27)]


def paths(game):
    return {w: wire_path(w, game.page) for w in game.wires if game.page in (w[0][1], w[1][1])}


def wire_at(game, pos):
    for w, path in reversed(list(paths(game).items())):
        if any(near_segment(pos, a, b) for a, b in pairwise(path)):
            return w
    return None


def wire_color(game, wire):
    color = game.wires[wire]
    if color in WIRE_COLORS:
        return WIRE_COLORS[color]
    net = game.circuit.net(wire[0])
    for p, name in (("+", "Red"), ("-", "Blue")):
        if game.circuit.nodes[p] == net:
            return WIRE_COLORS[name]
    signals = [p for p in game.level.drivers if game.circuit.nodes[p] == net]
    if signals:
        index = game.level.drivers.index(signals[0]) - 2
        return WIRE_COLORS[("Green", "Violet", "Orange", "Pink", "Black", "Blue", "Red")[index % 7]]
    return WIRE_COLORS["Green"]


def draw_board(g):
    c = g.c
    screen = c.screen
    screen.blit(plastic(), BOARD)
    page = g.page
    if page == 0:
        for row, name, col in ((TOP_PLUS, "+", "#bf4539"), (TOP_MINUS, "−", "#2872aa")):
            _, y = point(hole(0, 0, row))
            pg.draw.line(screen, col, (18, y), (72, y), 5)
            pg.draw.circle(screen, col, (34, y), 10)
            center(c, name, (34, y), 15)
    hover = contact(g.pointer, page)
    targets = g.tutorial_targets()
    traced = {g.circuit.net(h) for h in (hover, g.start) if h}
    for pt, col, row in dots():
        h = hole(page, col, row)
        if g.circuit.net(h) in traced:
            pg.draw.circle(screen, "#159a84", pt, 9, 3)
        if strip(h) in targets:
            pg.draw.circle(screen, "#e39315", pt, 10, 3)
    if g.installing:
        for slot in range(8):
            rect = block(slot)
            pg.draw.rect(screen, "#187468", rect, border_radius=4)
            center(c, "Place lamp", rect.center, 15)
        return
    draw_wires(g)
    for slot in range(page * 8, page * 8 + 8):
        rect = block(slot)
        if slot not in g.slots:
            if g.moving is not None:
                pg.draw.rect(screen, "#277f71", rect, border_radius=4)
                center(c, "Place here", rect.center, 15)
            continue
        idx = g.slots.index(slot)
        module = g.level.modules[idx]
        selected = idx == g.moving or rect.collidepoint(g.pointer)
        pg.draw.rect(screen, DEEP, rect.move(0, 2), border_radius=5)
        pg.draw.rect(screen, "#127867" if module.op else "#304d67", rect, border_radius=5)
        if selected:
            pg.draw.rect(screen, GOLD, rect, 2, border_radius=5)
        icon = component_badge(g, module)
        if icon:
            screen.blit(icon, icon.get_rect(midleft=(rect.left + 4, rect.centery)))
        for pin in module.pins:
            h = g.pins[pin]
            for w in g.wires:
                if h in w:
                    x, y = point(h)
                    direction = 1 if h[3] == 3 else -1
                    pg.draw.line(screen, wire_color(g, w), (x, y), (x, y + direction * 16), 4)
                    break
        label = "Open switch" if module.label == "Closed switch" and g.switch_open else module.label
        center(c, label, (rect.centerx + (14 if icon else 0), rect.centery), 14)
    # Keep all pin names above the wires, even on the most densely wired levels.
    for pin, h in g.pins.items():
        if h[1] != page or pin in ("+", "-"):
            continue
        pt = point(h)
        source = bool(g.level.inputs) and pin in g.level.drivers
        col = "#ffbe56" if source else "#9fdef7"
        if pin.startswith("L") and g.is_lit(pin):
            col = MINT
            pg.draw.circle(screen, "#17b892", pt, 15, 4)
        if strip(h) in targets or h == g.start or hover == h:
            col = "#ffe44f"
        pg.draw.circle(screen, DEEP, pt, 13)
        pg.draw.circle(screen, col, pt, 11)
        center(c, pin, pt, 14, INK)
    if g.start and g.start[1] == page:
        pg.draw.circle(screen, "#e79012", point(g.start), 15, 3)
        if BOARD.collidepoint(g.pointer):
            pg.draw.lines(screen, WIRE_COLORS.get(g.ink, INK), False, route(point(g.start), g.pointer), 3)
    if g.drag and g.moving is not None and g.pointer != g.drag:
        label = g.level.modules[g.moving].label
        rect = pg.Rect(0, 0, 162, 30)
        rect.center = g.pointer
        c.box(rect, INK, GOLD)
        center(c, label, g.pointer)


def draw_wires(g):
    c = g.c
    screen = c.screen
    page = g.page
    hovered = wire_at(g, g.pointer)
    for w, path in sorted(paths(g).items(), key=lambda item: item[0] in (hovered, g.selected)):
        col = wire_color(g, w)
        pg.draw.lines(
            screen,
            GOLD if w in (g.selected, hovered) else "#6e797b",
            False,
            path,
            9 if w in (g.selected, hovered) else 7,
        )
        pg.draw.lines(screen, col, False, path, 5)
        if w[0][1] != w[1][1]:
            other = next(e for e in w if e[1] != page)
            pg.draw.circle(screen, INK, path[-1], 12)
            center(c, str(other[1] + 1), path[-1], 14)
        for h in w:
            if h[1] == page:
                pg.draw.circle(screen, DEEP, point(h), 6)
                pg.draw.circle(screen, col, point(h), 4)


def component_badge(g, m):
    if "ohm" in m.label:
        ohms = int(m.label.split()[0].replace("k", "000"))
        image, _ = component_image("resistor", False, ohms=ohms)
        return pg.transform.smoothscale(image, (44, 18))
    if "LED" in m.label or "lamp" in m.label or "Beacon" in m.label:
        lit = any(g.is_lit(p) for p in m.pins)
        image, _ = component_image("led", lit)
        return pg.transform.scale(image, (31, 21))
    if m.op or "flip-flop" in m.label:
        image = pg.Surface((28, 23), pg.SRCALPHA)
        for i in range(4):
            pg.draw.rect(image, "#dbc588", (4 + i * 6, 1, 3, 21))
        pg.draw.rect(image, "#121e2b", (1, 4, 26, 15))
        pg.draw.circle(image, "#98b6bd", (6, 9), 2)
        return image
    return None
