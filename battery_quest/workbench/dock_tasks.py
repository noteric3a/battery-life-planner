"""One current task beside the instruments, with a full checklist and live board close-up."""

import pygame as pg

from battery_quest.common import board_buttons, board_text
from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.island import island_board as board
from battery_quest.island import task_sheet
from battery_quest.island.fixture_names import fixture_name
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_check import task_list, task_rect
from battery_quest.island.island_editor import pin_function, rail_readout
from battery_quest.island.island_hint import HELP_BUTTON
from battery_quest.island.wire_controls import contact_label
from battery_quest.workbench import drawer_keys, drawer_layout
from battery_quest.workbench.bench_motion import crosshair


HANDLE = pg.Rect(18, 71, 191, 80)
PROGRESS = pg.Rect(HANDLE.x + 11, HANDLE.bottom - 17, HANDLE.w - 20, 7)
CURRENT = pg.Rect(221, 71, 702, 80)
CLOSE = pg.Rect(1056, 4, 204, 41)
SHEET = pg.Rect(18, 50, 1244, 278)
BOARD = board.BOARD.copy()
BOARD.top = SHEET.bottom + 5
LENS = pg.Rect(944, BOARD.top, 318, BOARD.h)


def ribbon(workspace, g):
    """Leave one generous target in place of several tiny rows. Keep the original action."""
    c = g.c
    labels, done = task_list(g)
    total = len(labels)
    c.box(drawer_keys.CHECKLIST, DEEP)
    if workspace.drawer:
        # The closed ribbon is also the backdrop for Explain and paid help.
        board_buttons.draw(c, HANDLE, "", hot=False)
    else:
        workspace.button(c, HANDLE, "", name="tasks")
    center(c, "TASKS", (HANDLE.x + 63, HANDLE.y + 21), 19, MINT, True)
    center(c, "[F4]", (HANDLE.x + 137, HANDLE.y + 21), 21, WHITE)
    center(c, f"{done} / {total} done", (HANDLE.centerx, HANDLE.y + 47), 22, WHITE)
    pitch = PROGRESS.w // total
    value = c.menu.motion(c, ("dock checks", g.number), done, .24).value(c.animation_time)
    for i in range(total):
        bar = pg.Rect(PROGRESS.x + pitch * i, PROGRESS.y, pitch - 4, PROGRESS.h)
        c.box(bar, DEEP)
        bar.w = round(bar.w * min(1, max(0, value - i)))
        c.box(bar, MINT)

    index = min(done, total - 1)
    native = task_rect(index, total)
    enabled = any(rect == native for rect, _ in c.targets)
    color = task_sheet.face(g, native, CURRENT, index, done, enabled=enabled)
    text = labels[index]
    left, right = CURRENT.left + 46, CURRENT.right - 14
    if index:
        text, right = task_sheet.step_art(g, index, CURRENT, text)
    else:
        text = "Goal  ·  " + text
    board_text.show(c, (left, CURRENT.y + 5, right - left, 45), text, color, 27, rows=2)
    board_text.show(c, (left, CURRENT.y + 51, right - left, 23), g.task_status or "", SUN, 22)
    if enabled:
        return native


def focus(workspace, g):
    """Start on a visible held contact or instrument. Only inspect what is already on screen."""
    for h in drawer_layout.contacts(g, workspace.contacts.target):
        if h and h[1] == g.page and g.view.crop.collidepoint(board.point(h)):
            return g.view.screen(board.point(h))
    if workspace.landing_cursor and g.moving is not None:
        return workspace.landing_cursor
    for i, slot in enumerate(g.slots):
        part = g.level.modules[i]
        if board.on_page(slot, g.page) and (part.led or part.label == "Meter"):
            pos = board.body(g, i).center
            if g.view.crop.collidepoint(pos):
                return g.view.screen(pos)
    return board.BOARD.center


def pin_note(g, pin):
    """Translate a few common labels without guessing the state of an unpowered part."""
    for part in g.circuit.parts:
        if pin not in part.terminals:
            continue
        if part.led:
            if pin == part.pins[0]:
                return "+  Current enters a lit LED here."
            return "−  Current leaves a lit LED here."
        if part.ohms:
            return "Either end of a resistor works."
        if part.label == "D flip-flop":
            return "D is the bit to save on Tick." if pin == part.pins[0] else "Q holds the last bit saved on Tick."
        if pin == part.enable:
            return "EN turns the gate on at 0 V."
        if part.enable and pin == part.power:
            return "P+ supplies power to the gate."
        break
    return pin_function(g.circuit, pin)


def caption(g, pos):
    """A socket behind an opaque part isn't a contact the player can reach."""
    world = g.view.world(pos)
    part = board.part_at(g, world)
    if part is not None:
        module = g.level.modules[part]
        if signal := board.lamp_signal(g, module):
            name = f"{fixture_name(module)}  ·  {module.pins[0]} = {signal}"
            return name, board.lamp_note(g, module, signal)
        return fixture_name(module) or module.label, "Hover over a pin to see its job."
    h = board.mounted_contact(g, world)
    if h is None:
        return f"Board {g.page + 1}", "Hover over the board to see a closer view."
    if h[3] in board.RAIL_PADS:
        return board.address(h), rail_readout(g.circuit, h)
    pin = next((key for key, socket in g.pins.items() if socket == h), None)
    note = pin_note(g, pin) if pin else "Five holes share this metal strip."
    return contact_label(g.pins, h), note


def magnify(workspace, g, original, dest):
    """Enlarge a live crop, including the player's zoom, without moving the real camera."""
    c = g.c
    if dest == BOARD and dest.collidepoint(workspace.cursor):
        workspace.detail = (workspace.cursor[0], workspace.cursor[1] - dest.y + board.BOARD.y)
    if workspace.detail is None:
        workspace.detail = focus(workspace, g)
    x, y = workspace.detail
    crop = pg.Rect(0, 0, 146, 146)
    crop.center = (x, y)
    crop.clamp_ip(board.BOARD)
    box = LENS.move(0, dest.top - BOARD.top)
    c.box(box, SEA, EDGE)
    center(c, "2× DETAIL", (box.centerx, box.y + 27), 20, MINT, True)
    view = pg.Rect(box.x + 13, box.y + 54, 292, 292)
    c.box(view.inflate(8, 8), DEEP)
    c.screen.blit(pg.transform.scale(original.subsurface(crop), view.size), view)
    label, note = caption(g, (x, y))
    board_text.show(c, (box.x + 9, view.bottom + 10, box.w - 18, 34), label, SUN, 26, centered=True)
    board_text.show(c, (box.x + 9, box.bottom - 50, box.w - 18, 44), note, FOAM, 23, centered=True, rows=2)
    size = round(16 * g.view.zoom)
    clip = c.screen.get_clip()
    for area, pos, radius in ((dest, (x, y + dest.y - board.BOARD.y), size),
                              (view, (view.x + 2 * (x - crop.x), view.y + 2 * (y - crop.y)), size * 2)):
        c.screen.set_clip(area)
        crosshair(c, pos, radius, GOLD, workspace.drawer_at)
    c.screen.set_clip(clip)


def header(workspace, g):
    c, keys = g.c, workspace.menu_keys
    board_text.show(c, (22, 4, 335, 40), g.level.title, MINT, 26)
    area = pg.Rect(368, 5, 670, 38)
    if keys.focus == HELP_BUTTON and not g.has_task_help and g.hints < 2:
        board_text.show(c, area, "Enter spends one star. Tab changes the choice.", SUN, 24)
    else:
        choose = (("LEFT/RIGHT", "Hints"), ("TAB", "Choose")) if g.hints else (drawer_keys.CHOOSE,)
        keys.legend(c, (*choose, keys.task_accept(g)), area)
    workspace.button(c, CLOSE, "Back [Esc]", name="tasks", accent=True, picture="back")
