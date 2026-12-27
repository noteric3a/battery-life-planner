"""Explain a recorded practice move without ticking or editing either circuit."""

import pygame as pg

from battery_quest.island.capture_display import REVIEW, column_at
from battery_quest.island.guide_reaction import Reaction


def choose_move(c, event, count, selected):
    """Read newest to oldest with R. Shift reverses the order."""
    if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
        if not REVIEW.collidepoint(event.pos):
            return column_at(event.pos, count)
        newer = False
    elif event.type == pg.KEYDOWN and event.key == pg.K_r:
        mods = getattr(event, "mod", 0)
        if getattr(event, "repeat", False) or mods & (pg.KMOD_CTRL | pg.KMOD_ALT | pg.KMOD_GUI):
            return
        newer = mods & pg.KMOD_SHIFT
    else:
        return
    c.press(REVIEW.center)
    if selected is None:
        return 0 if newer else count - 1
    return (selected + (1 if newer else -1)) % count


def explain(cells, index):
    """Reconstruct the chosen instant, including the first visible edge after scrolling."""
    steps = [cell.history[index] for cell in cells]
    action = steps[0].action
    saved = "".join(str(step.saved) for step in steps)
    subject = cells[0].q if len(cells) == 1 else "The pair"
    if action == "Tick":
        before = "".join(str((cell.history[index - 1] if index else cell.previous).saved) for cell in cells)
        if before == saved:
            return Reaction(f"Tick copied {saved}. {subject} already held {saved}.")
        return Reaction(f"Tick copied {saved}. {subject} went from {before} to {saved}.")
    if action in ("Start", "Paused"):
        waiting = " and ".join(cell.d for cell, step in zip(cells, steps, strict=True) if step.data is None)
        if action == "Start":
            ready = "".join(f"{cell.d} was {step.data}. " for cell, step in zip(cells, steps, strict=True)
                            if step.data is not None)
            return Reaction(f"At the start, {waiting} had no bit. {ready}{subject} held {saved}.")
        return Reaction(f"{waiting} had no clear bit. Tick paused. {subject} kept {saved}.", "!")
    # Both lanes record the same action, including which input the student changed.
    lane = 1 if len(cells) == 2 and action.startswith(cells[1].d) else 0
    value = steps[lane].data
    reading = "open" if value is None else str(value)
    return Reaction(f"{cells[lane].d} was {reading}. No Tick on this move. {subject} kept {saved}.")
