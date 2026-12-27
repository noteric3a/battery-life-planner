"""A shared practice Tick for two memory inputs. Keep D1/Q1 first as on the board."""

import pygame as pg

from battery_quest.common.console import GOLD, MINT, TILE
from battery_quest.island import capture_display
from battery_quest.island.gate_display import GAP, capture_phase, moving_bit, storage_cell
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, EDGE, FOAM, center
from battery_quest.island.island_pulse import clock_wave, paused_wave
from battery_quest.island.practice_choice import draw_choice


LANES = (179, 285)
BUTTONS = tuple(pg.Rect(x, y - 40, w, 80) for y in LANES for x, w in ((48, 158), (222, 110), (348, 110)))


def prompts(marked):
    both = marked.peer.data is None
    opening = ("D1 and D0 have no signal." if both else f"{marked.d} has no signal.")
    return (
        f"{opening} The game pauses Tick. Both Q pins keep their saved bits.",
        "What happens if you press Tick while an input shows a ?",
        f"{marked.q} still holds {marked.saved}. Where does the path to {marked.d} stop?",
    )


def reply(cells):
    action = cells[0].history[-1].action
    held = "".join(str(cell.saved) for cell in cells)
    missing = " and ".join(cell.d for cell in cells if cell.data is None)
    if action == "Paused":
        return Reaction(f"Saved bits stayed at {held}. Check {missing}. Try a 0 or 1.", "!")
    if action == "Tick":
        old = "".join(str(cell.history[-2].saved) for cell in cells)
        if held == old:
            return Reaction(f"Both inputs copied together. The saved bits already matched {held}.")
        return Reaction(f"One Tick copied both inputs. The saved pair went from {old} to {held}.")
    if missing:
        return Reaction(f"Look at {missing}. Can Tick copy the pair while a ? is showing?", "?")
    return Reaction(f"Both inputs are ready. The chips hold {held}. What will Tick save?", "?")


def draw(c, cells, tick, age):
    for x, label in ((253, "Try a value"), (564, "Input"), (894, "Saved")):
        center(c, label, (x, 103), 31, FOAM)
    for row, cell in enumerate(cells):
        lane(c, row, cell, age)
    draw_choice(c, tick, "T", "Tick", MINT, picture="clock-edge")
    action = cells[0].history[-1].action
    waiting = any(cell.data is None for cell in cells)
    wave = (tick.left + 25, 276, tick.width - 50, 34)
    if waiting:
        paused_wave(c.screen, wave, age if action == "Paused" else None)
        caption = "Tick paused" if action == "Paused" else "Waiting"
    elif action == "Tick":
        clock_wave(c.screen, wave, age)
        caption = "Both copied"
    else:
        c.box((wave[0], 309, wave[2], 3), EDGE)
        caption = "Ready"
    center(c, caption, (tick.centerx, 127), 31, GAP if waiting else MINT)


def lane(c, row, cell, age):
    y = LANES[row]
    for i, label in enumerate(("Open", "0", "1")):
        index = row * 3 + i
        picked = cell.data == (None, 0, 1)[i]
        fill = (GAP if i == 0 else GOLD) if picked else TILE
        draw_choice(c, BUTTONS[index], index + 1, label, fill)
    action = cell.history[-1].action
    phase = capture_phase(age) if action == "Tick" else None
    capture_display.panel(c, (478, y - 47, 502, 94), DEEP, MINT if phase is not None else EDGE)
    storage_cell(c.screen, (729, y), (645, y), (813, y), (cell.data, cell.saved), phase, large=True)
    if cell.data is None:
        c.box((664, y - 4, 20, 9), DEEP)
        for x in (663, 684):
            pg.draw.circle(c.screen, GAP, (x, y), 4)
    elif age is not None and age < .4 and action.startswith(cell.d):
        moving_bit(c.screen, ((645, y), (702, y)), cell.data, age / .4, size=5)
    capture_display.pin(c, 564, y, cell.d, cell.data)
    capture_display.pin(c, 894, y, cell.q, cell.saved)
