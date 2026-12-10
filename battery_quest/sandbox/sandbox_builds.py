"""Recent Sandbox circuits, with small previews of the actual saved layouts."""

from functools import partial
from types import SimpleNamespace

import pygame as pg

from battery_quest.common.console import INK, MINT, RED, TILE, WHITE
from battery_quest.island import island_board as board
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, shark, wrap
from battery_quest.island.island_circuit import pin_holes
from battery_quest.island.island_parts import draw_chip, icon, icon_state
from battery_quest.sandbox.sandbox_circuit import SandboxCircuit, make_level
from battery_quest.sandbox.sandbox_save import RECENT_LIMIT, same_build

PER_PAGE = 3


def preview(state):
    """Recompute lamps and wire colors once when the player opens Recent."""
    image = board.plastic().copy()
    page = state["page"]
    level = make_level(state["keys"], state["ids"])
    pins = pin_holes(level, state["slots"])
    circuit = SandboxCircuit(level, pins, state["wires"], state["switch_open"], state["bits"])
    view = SimpleNamespace(
        level=level,
        circuit=circuit,
        wires=state["wires"],
        switch_open=state["switch_open"],
        bits=state["bits"],
        live=circuit.rows[0] if circuit.rows else None,
        is_lit=circuit.lit.__contains__,
    )
    layout = board.wire_layout(level.modules, state["slots"], page)
    dx, dy = board.BOARD.topleft
    for wire in state["wires"]:
        if page not in (wire[0][1], wire[1][1]):
            continue
        color = board.wire_color(view, wire)
        path = [(x - dx, y - dy) for x, y in board.wire_path(wire, page, layout)]
        pg.draw.lines(image, color, False, path, 9)
        for pt in (path[0], path[-1]):
            pg.draw.circle(image, color, pt, 10)
    for slot, part in zip(state["slots"], level.modules):
        if board.on_page(slot, page):
            if part.is_chip:
                points = [board.point(pins[p]) for p in part.pins]
                rect = board.chip_body(points).move(-dx, -dy)
                contacts = [(x - dx, y - dy) for x, y in points]
                draw_chip(image, part, contacts, rect, bool(icon_state(view, part)[0]))
                continue
            sprite = icon(view, part, scale=2)
            rect = board.part_body(part, slot).move(-dx, -dy)
            if part.led and view.is_lit(part.pins[0]):
                pg.draw.circle(image, SUN, rect.center, 29)
            image.blit(sprite, sprite.get_rect(center=rect.center))
    return pg.transform.smoothscale(image, (202, 100))


def counts(state):
    """Format a build's board, part and wire counts with singular or plural units."""
    totals = (state["pages"], len(state["keys"]), len(state["wires"]))
    return "   ·   ".join(
        f"{n} {unit}" + ("s" if n != 1 else "") for n, unit in zip(totals, ("board", "part", "wire"))
    )


def draw_builds(g):
    """Render a page of saved previews and controls for reopening a build."""
    c = g.c
    c.targets.clear()
    shade = pg.Surface(c.screen.get_size(), pg.SRCALPHA)
    shade.fill((3, 13, 28, 196))
    c.screen.blit(shade, (0, 0))
    c.box((202, 72, 876, 650), DEEP)
    c.box((202, 66, 876, 650), SEA, FOAM)
    c.box((202, 66, 876, 5), MINT)
    c.text("Recent builds", 240, 106, 22, SUN, True)
    current = g.snapshot()
    if not g.empty:
        if g.copies and same_build(current, g.copies[0].state):
            center(c, "Copy saved", (925, 116), 17, MINT, True)
        else:
            c.button((815, 94, 216, 44), "Save a copy", g.save_copy, MINT, INK)
    note = (
        f"Recent keeps your last {RECENT_LIMIT} circuits. We save a copy before you open an example, start a new "
        "build or switch circuits. New copies replace the oldest ones."
    )
    wrap(c, g.panel_error or note, (240, 153, 798, 52), 17, RED if g.panel_error else WHITE, 4)
    if not g.copies:
        shark(c, 640, 403, 182, g.now)
        center(c, "No copies yet", (640, 449), 18, WHITE, True)
        if g.empty:
            center(c, "Start with a working circuit, then make it your own.", (640, 496), 17, FOAM)
            c.button((525, 536, 230, 44), "Browse examples", partial(g.open_panel, "examples"), MINT, INK)
        else:
            center(c, "Choose Save a copy before you try a different idea.", (640, 496), 17, FOAM)
    start = PER_PAGE * g.recent_page
    for i, item in enumerate(g.copies[start : start + PER_PAGE]):
        y = 218 + 134 * i
        active = same_build(current, item.state)
        c.box((233, y, 814, 122), DEEP, MINT if active else EDGE)
        c.screen.blit(g.previews[start + i], (245, y + 11))
        c.text(item.label, 469, y + 16, 17, WHITE, width=351)
        c.text(counts(item.state), 469, y + 49, 16, FOAM, width=351)
        c.text(item.when.strftime("%b %d, %Y    %H:%M:%S"), 469, y + 83, 15, SUN)
        if active:
            center(c, "Current build", (932, y + 61), 17, MINT)
        else:
            action = partial(g.switch_build, item.state, "Build reopened. Undo takes you back.")
            c.button((838, y + 38, 188, 46), "Open   >", action, MINT, INK)
    pages = (len(g.copies) + PER_PAGE - 1) // PER_PAGE
    if pages > 1:
        page = g.recent_page
        if page:
            c.button((236, 644, 56, 42), "<", partial(g.turn_recent, page - 1), TILE)
        center(c, f"{page + 1} / {pages}", (351, 665), 17, WHITE)
        if page + 1 < pages:
            c.button((411, 644, 56, 42), ">", partial(g.turn_recent, page + 1), TILE)
    c.button((799, 642, 246, 44), "Back to board", g.back)
