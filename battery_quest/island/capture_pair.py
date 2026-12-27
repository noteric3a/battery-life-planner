"""A shared practice Tick for two memory inputs. Keep D1/Q1 first as on the board."""

import pygame as pg

from battery_quest.common.console import GOLD, MINT, TILE, WHITE
from battery_quest.island.gate_display import GAP, TRACE, capture_phase, moving_bit, storage_cell
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_pulse import clock_wave, paused_wave
from battery_quest.island.practice_choice import draw_choice


LANES = (208, 295)
BUTTONS = tuple(pg.Rect(x, y - 27, w, 54) for y in LANES for x, w in ((132, 136), (280, 89), (381, 89)))


def prompts(marked):
    both = marked.peer.data is None
    opening = ("D1 and D0 have no signal." if both else f"{marked.d} has no signal.")
    return (
        f"{opening} The game pauses Tick. Both Q pins keep their saved bits.",
        "Try Tick with a ? showing. Then give both inputs a 0 or 1 and try Tick again.",
        f"Back on your board, {marked.q} still holds {marked.saved}. Where does the path to {marked.d} stop?",
    )


def reply(cells):
    action = cells[0].history[-1].action
    held = "".join(str(cell.saved) for cell in cells)
    missing = " and ".join(cell.d for cell in cells if cell.data is None)
    if action == "Paused":
        return Reaction(f"Tick paused. Check {missing}. Q1 and Q0 still read {held}.", "!")
    if action == "Tick":
        old = "".join(str(cell.history[-2].saved) for cell in cells)
        if held == old:
            return Reaction(f"Both inputs copied together. The saved bits already matched {held}.")
        return Reaction(f"One Tick copied both inputs. The saved pair went from {old} to {held}.")
    if missing:
        return Reaction(f"Look at {missing}. Can the game copy both bits while a ? is showing?", "?")
    return Reaction(f"Both inputs are ready. Q1 and Q0 still read {held}. What will Tick save?", "?")


def draw(c, cells, tick, age):
    c.text("One clock, two bits", 138, 103, 21, SUN, True)
    c.text("Practice copy   •   Your board stays put", 730, 102, 21, WHITE)
    for x, label in ((301, "Try a value"), (557, "Input"), (827, "Saved")):
        center(c, label, (x, 152), 25, FOAM)
    for row, cell in enumerate(cells):
        lane(c, row, cell, age)
    draw_choice(c, tick, "T", "Tick", MINT, picture="clock-edge")
    action = cells[0].history[-1].action
    waiting = any(cell.data is None for cell in cells)
    wave = (tick.left + 21, 287, tick.width - 42, 24)
    if waiting:
        paused_wave(c.screen, wave, age if action == "Paused" else None)
        caption = "Tick paused" if action == "Paused" else "Waiting"
    elif action == "Tick":
        clock_wave(c.screen, wave, age)
        caption = "Both copied"
    else:
        c.box((wave[0], 310, wave[2], 3), EDGE)
        caption = "Ready"
    center(c, caption, (tick.centerx, 168), 25, GAP if waiting else MINT)
    history(c, cells, age)


def lane(c, row, cell, age):
    y = LANES[row]
    for i, label in enumerate(("Open", "0", "1")):
        index = row * 3 + i
        picked = cell.data == (None, 0, 1)[i]
        fill = (GAP if i == 0 else GOLD) if picked else TILE
        draw_choice(c, BUTTONS[index], index + 1, label, fill)
    action = cell.history[-1].action
    copying = action == "Tick"
    phase = capture_phase(age) if copying else None
    c.box((489, y - 36, 405, 72), DEEP, MINT if phase is not None else EDGE)
    storage_cell(c.screen, (692, y), (613, y), (771, y), (cell.data, cell.saved), phase, large=True)
    if cell.data is None:
        c.box((630, y - 4, 18, 9), DEEP)
        for x in (629, 648):
            pg.draw.circle(c.screen, GAP, (x, y), 4)
    elif age is not None and age < .4 and action.startswith(cell.d):
        moving_bit(c.screen, ((613, y), (665, y)), cell.data, age / .4, size=5)
    for x, pin, bit in ((557, cell.d, cell.data), (827, cell.q, cell.saved)):
        ink = GAP if bit is None else TRACE[bit]
        c.box((x - 56, y - 26, 112, 52), SEA, ink)
        center(c, f"{pin} = {'?' if bit is None else bit}", (x, y), 24, ink)


def history(c, cells, age):
    """One column per move, with the same rising edge for both stored bits."""
    c.box((132, 355, 1017, 183), DEEP, EDGE)
    for y, label in ((377, "Moves"), (416, "D1   D0"), (462, "Tick"), (507, "Q1   Q0")):
        center(c, label, (208, y), 24, SUN if y == 377 else WHITE)
    count = len(cells[0].history)
    if count <= 3:
        c.box((750, 373, 370, 148), SEA, EDGE)
        paused_wave(c.screen, (773, 401, 92, 22))
        clock_wave(c.screen, (773, 466, 92, 22))
        c.text("Wait for both", 890, 396, 26, FOAM)
        c.text("Copy together", 890, 460, 26, MINT)
    for i, pair in enumerate(zip(cells[0].history, cells[1].history, strict=True)):
        x = 290 + i * 142
        last = i == count - 1
        if last:
            c.box((x, 360, 142, 173), SEA, MINT)
        else:
            c.box((x, 360, 2, 173), EDGE)
        action = pair[0].action
        center(c, action, (x + 71, 377), 24, MINT if last else FOAM)
        if action in ("Tick", "Paused"):
            draw_wave = clock_wave if action == "Tick" else paused_wave
            draw_wave(c.screen, (x, 452, 142, 20), age if last else None)
        else:
            c.box((x, 471, 142, 3), EDGE)
        for j, step in enumerate(pair):
            for y, bit in ((416, step.data), (507, step.saved)):
                col = x + 46 + 50 * j
                ink = GAP if bit is None else TRACE[bit]
                c.box((col - 18, y - 16, 36, 32), DEEP, ink)
                center(c, "?" if bit is None else bit, (col, y), 22, ink, True)
