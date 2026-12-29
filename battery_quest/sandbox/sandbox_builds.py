"""Recent Sandbox circuits, with small previews of the actual saved layouts."""

from functools import partial
from types import SimpleNamespace
from typing import NamedTuple

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import INK, MINT, RED, TILE, WHITE
from battery_quest.common.menu_motion import ease
from battery_quest.island import island_board as board
from battery_quest.island.gate_display import gate_frame, gate_values
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, shark, wrap
from battery_quest.island.island_circuit import pin_holes
from battery_quest.island.island_parts import draw_chip, icon
from battery_quest.sandbox.sandbox_circuit import SandboxCircuit, make_level
from battery_quest.sandbox.sandbox_save import RECENT_LIMIT, same_build

PER_PAGE = 3
COPY_LIST = pg.Rect(233, 218, 814, PER_PAGE * 134 - 12)


class BuildPreview(NamedTuple):
    image: pg.Surface
    status: str
    color: str
    reading: str


def build_status(view):
    """Make saved high, low and undriven outputs legible outside the thumbnail."""
    circuit = view.circuit
    if circuit.short:
        return "Short circuit", RED
    if circuit.bare_leds:
        return f"Missing resistor at {min(circuit.bare_leds)}", RED
    if len(circuit.blocks) == 1:
        gate = circuit.blocks[0]
        values, supply = gate_values(view, gate)
        if gate in circuit.gate_supply_faults:
            pin, _ = circuit.gate_supply_faults[gate]
            return f"Check power at {pin}", SUN
        if gate.enable and not all(supply):
            reason = "EN high" if gate.pins[-1] in circuit.disabled else "EN has no signal"
            return f"NOT off   ·   {reason}", SUN
        label = "NOT enabled" if gate.enable else gate.label
        *inputs, out = ("?" if v is None else str(v) for v in values)
        return f"{label}   ·   IN {' '.join(inputs)}   OUT {out}", MINT if out != "?" else SUN
    if hold := circuit.held_enable:
        return f"NOT off   ·   {hold.source} sends 1 to EN", SUN
    if control := circuit.disabled_by_button:
        return f"NOT off   ·   {control[1]} sends 1 to EN", SUN
    if circuit.error:
        return "Check wiring", SUN
    lamps = [m for m in circuit.parts if m.led]
    if lamps:
        return f"{len(circuit.lit)} / {len(lamps)} lit", MINT if circuit.lit else FOAM
    if circuit.blocks:
        return f"{len(circuit.blocks)} gates", FOAM
    return "Ready to test", FOAM


def preview(state, probes=()):
    """Recompute lamps and wire colors once when the player opens Recent."""
    image = board.plastic().copy()
    page = state["page"]
    level = make_level(state["keys"], state["ids"])
    pins = pin_holes(level, state["slots"])
    circuit = SandboxCircuit(level, pins, state["wires"], state["switch_open"], state["bits"])
    view = SimpleNamespace(
        level=level,
        slots=state["slots"],
        circuit=circuit,
        wires=state["wires"],
        switch_open=state["switch_open"],
        bits=state["bits"],
        live=circuit.rows[0] if circuit.rows else None,
        is_lit=(circuit.lit - circuit.bare_leds).__contains__,
    )
    dx, dy = board.BOARD.topleft
    for wire, route in board.wire_paths(level.modules, state["slots"], page, state["wires"],
                                        state.get("wire_shapes")).items():
        color = board.wire_color(view, wire)
        path = [(x - dx, y - dy) for x, y in route]
        pg.draw.lines(image, color, False, path, 9)
        for pt in (path[0], path[-1]):
            pg.draw.circle(image, color, pt, 10)
    for i, (slot, part) in enumerate(zip(state["slots"], level.modules)):
        if board.on_page(slot, page):
            if part.is_chip:
                # Include the supply pads. An enabled NOT stays green at zero output.
                points = [board.point(pins[p]) for p in part.terminals]
                rect = board.body(view, i).move(-dx, -dy)
                contacts = [(x - dx, y - dy) for x, y in points]
                values, supply = gate_values(view, part)
                face = gate_frame(part, rect, contacts, values, supply, None)
                draw_chip(image, part, contacts, rect, values[-1], face=face)
                continue
            sprite = icon(view, part, scale=2, vertical=board.is_vertical(slot))
            rect = board.part_body(part, slot).move(-dx, -dy)
            if part.led and view.is_lit(part.pins[0]):
                pg.draw.circle(image, SUN, rect.center, 29)
            image.blit(sprite, sprite.get_rect(center=rect.center))
    reading = circuit.row_voltage(view.live, *probes) if len(probes) == 2 and view.live else ""
    return BuildPreview(pg.transform.smoothscale(image, (202, 100)), *build_status(view), reading)


def counts(state):
    """Format a build's board, part and wire counts with singular or plural units."""
    totals = (state["pages"], len(state["keys"]), len(state["wires"]))
    return "   ·   ".join(
        f"{n} {unit}" + ("s" if n != 1 else "") for n, unit in zip(totals, ("board", "part", "wire"))
    )


def can_copy(g, current):
    probes, parked = g.saved_meter
    return not g.empty and not (
        g.copies and same_build(current, g.copies[0].state)
        and (not probes or (probes, parked) == (g.copies[0].probes, g.copies[0].parked))
    )


def open_copy(g, item):
    """Share the current board, probe restore and reopen choices across inputs."""
    if same_build(g.snapshot(), item.state):
        if item.probes and g.saved_meter != (item.probes, item.parked):
            g.recall_probes(item.probes, parked=item.parked)
        else:
            g.back()
    else:
        g.switch_build(item.state, "Build reopened. Undo takes you back.", item.probes, parked=item.parked)


def focus_copy(g, index):
    """Select a thumbnail without replacing the current circuit or its probes."""
    if g.mode != "recent" or index // PER_PAGE != g.recent_page or not 0 <= index < len(g.copies):
        return
    g.recent_index = index
    g.recent_focus = g.c.animation_time


def saved_controls(c, state, x, y):
    """Display the physical input positions even for a board without power."""
    for name, value in state["bits"].items():
        c.box((x, y, 49, 22), SEA, EDGE)
        center(c, name, (x + 12, y + 11), 17, WHITE)
        c.box((x + 23, y + 1, 25, 20), SUN if value else FOAM)
        center(c, str(int(value)), (x + 36, y + 11), 16, INK, True)
        x += 57
    if "switch" in state["keys"]:
        opened = state["switch_open"]
        color = FOAM if opened else MINT
        for offset in (0, 28):
            c.box((x + offset, y + 11, 7, 7), color)
        pg.draw.line(c.screen, color, (x + 4, y + 14), (x + 30, y + (2 if opened else 14)), 3)
        board_text.show(c, (x + 43, y, 80, 22), "Open" if opened else "Closed", color, 17)


def describe_copy(c, item, thumb, y):
    """Separate the part list and input states so similar copies stay distinct."""
    controls = item.state["bits"] or "switch" in item.state["keys"]
    base = item.label.partition("   ·   ")[0] if controls else item.label
    board_text.show(c, (469, y + 3, 352, 23), base, WHITE, 20)
    if controls:
        saved_controls(c, item.state, 469, y + 27)
    board_text.show(c, (469, y + (50 if controls else 33), 352, 23), thumb.status, thumb.color, 18)
    board_text.show(c, (469, y + (73 if controls else 62), 352, 22), counts(item.state), FOAM, 17)
    board_text.show(c, (469, y + 96, 352, 21), item.when.strftime("%b %d, %Y    %H:%M:%S"), SUN, 16)


def recent_key(g, key):
    if key == pg.K_s and can_copy(g, g.snapshot()):
        g.save_copy()
    elif key in (pg.K_RETURN, pg.K_KP_ENTER):
        if g.copies:
            open_copy(g, g.copies[g.recent_index])
        elif g.empty:
            g.open_panel("examples")
    elif key in (pg.K_PAGEUP, pg.K_LEFT, pg.K_PAGEDOWN, pg.K_RIGHT):
        g.turn_recent(g.recent_page + (-1 if key in (pg.K_PAGEUP, pg.K_LEFT) else 1))
    elif g.copies and key in (pg.K_HOME, pg.K_END, pg.K_UP, pg.K_DOWN):
        last = len(g.copies) - 1
        index = {pg.K_HOME: 0, pg.K_END: last, pg.K_UP: g.recent_index - 1, pg.K_DOWN: g.recent_index + 1}[key]
        index = min(last, max(0, index))
        if index // PER_PAGE != g.recent_page:
            g.turn_recent(index // PER_PAGE)
        focus_copy(g, index)


def draw_builds(g):
    """Render a page of saved previews and controls for reopening a build."""
    c = g.c
    c.targets.clear()
    c.menu.panel(c, "recent", pg.Rect(202, 66, 876, 650), MINT, (3, 13, 28, 196))
    c.box((202, 72, 876, 650), DEEP)
    c.box((202, 66, 876, 650), SEA, FOAM)
    c.box((202, 66, 876, 5), MINT)
    c.text("Recent builds", 240, 106, 22, SUN, True)
    current = g.snapshot()
    if not g.empty:
        if not can_copy(g, current):
            center(c, "Copy saved", (925, 116), 17, MINT, True)
        else:
            c.button((815, 94, 216, 44), "Save a copy   [S]", g.save_copy, MINT, INK)
    note = (
        f"Recent keeps your last {RECENT_LIMIT} circuits and their probe positions. We save a copy before you "
        "open an example, start a new build or switch circuits."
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
    if g.copies:
        y = round(c.menu.slide(c, "build", 279 + 134 * (g.recent_index - start)))
        c.box((219, y - 22, 6, 44), SUN)
        center(c, "Up/Down or click   ·   Enter to open", (630, 664), 16, WHITE)
    for i, item in enumerate(g.copies[start : start + PER_PAGE]):
        y = COPY_LIST.y + 134 * i
        active = same_build(current, item.state)
        index = start + i
        row = pg.Rect(COPY_LIST.x, y, COPY_LIST.w, 122)
        region = pg.Rect(233, y, 590, 122)
        hot = region.collidepoint(c.pointer)
        focused = g.recent_index == index
        c.box(row, "#123449" if hot else DEEP, MINT if active else EDGE)
        c.targets.append((region, partial(focus_copy, g, index)))
        if c.press_point and region.collidepoint(c.press_point):
            # Show the press at the corners. Keep the tiny saved values clear.
            c.press_on_button = True
        thumb = g.previews[start + i]
        age = c.animation_time - g.recent_time - i * .03
        shift = 0 if c.reduced_motion else round(8 * (1 - ease(age)))
        c.screen.blit(thumb.image, (245 + shift, y + 11))
        if hot or focused:
            selected = c.animation_time - g.recent_focus
            motion = 1 if c.reduced_motion else ease(selected, .23)
            inset = 0 if hot and not focused else round(5 * (1 - motion))
            for dx, side in ((1, 241 + shift - inset), (-1, 450 + shift + inset)):
                for dy, top in ((1, y + 7 - inset), (-1, y + 114 + inset)):
                    col = SUN if focused else FOAM
                    pg.draw.lines(c.screen, col, False, ((side + 16 * dx, top), (side, top), (side, top + 14 * dy)), 3)
            if focused and motion < 1:
                c.box((245 + round(180 * motion), y + 114, 22, 3), MINT)
        describe_copy(c, item, thumb, y)
        if thumb.reading:
            center(c, thumb.reading, (932, y + 15), 17, SUN if thumb.reading == "FLOAT" else MINT)
        action_rect = pg.Rect(838, y + 32, 188, 40) if item.probes else pg.Rect(838, y + 38, 188, 46)
        if item.probes:
            for j, (name, h) in enumerate(zip(("Red", "Black"), item.probes)):
                c.text(name, 852, y + 78 + j * 20, 14, RED if j == 0 else FOAM)
                c.text(board.address(h), 907, y + 78 + j * 20, 14, WHITE)
        action = partial(open_copy, g, item)
        if active and item.probes and g.saved_meter != (item.probes, item.parked):
            c.button(action_rect, "Restore pair" if item.parked else "Recall probes", action, FOAM, INK)
        elif active:
            c.button(action_rect, "Resume", action, TILE, MINT, picture="back")
        else:
            c.button(action_rect, "Open   >", action, MINT, INK)
        if focused:
            pg.draw.rect(c.screen, SUN, action_rect.inflate(6, 8), 2)
    pages = (len(g.copies) + PER_PAGE - 1) // PER_PAGE
    if pages > 1:
        page = g.recent_page
        if page:
            c.button((236, 644, 56, 42), "<", partial(g.turn_recent, page - 1), TILE)
        center(c, f"{page + 1} / {pages}", (351, 665), 17, WHITE)
        if page + 1 < pages:
            c.button((411, 644, 56, 42), ">", partial(g.turn_recent, page + 1), TILE)
    c.button((799, 642, 246, 44), "Back to board   [Esc]", g.back)
