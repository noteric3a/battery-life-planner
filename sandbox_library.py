"""Reusable parts and live inputs for the Signal Island sandbox."""

from functools import partial

import pygame as pg

from console import GOLD, INK, MINT, MUTED, TILE, WHITE
from island_art import DEEP, EDGE, FOAM, SEA, SUN, center, wrap
from island_parts import pixel_part
from sandbox_circuit import BUTTONS, CATALOG, next_id

# Lamps beside current limiters, then signal sources and their gates.
ROWS = (
    ("red", "r220"),
    ("green", "r330"),
    ("blue", "r680"),
    ("switch", "r1000"),
    ("button",),
    ("not", "and"),
    ("or", "xor"),
    ("nand", "nor"),
)
SWITCH = pg.Rect(954, 649, 294, 35)
RUN = pg.Rect(940, 714, 322, 54)
NOTES = {
    "red": "Current enters A and leaves K. Put a resistor in series to protect the LED.",
    "green": "Give each LED its own series resistor when wiring parallel branches.",
    "blue": "A blue LED needs more voltage than a red one. Try it with a 330 Ω resistor.",
    "r220": "A 220 Ω resistor limits current. Either end can face the positive rail.",
    "r330": "Try this in series with an LED. It can go before or after the LED.",
    "r680": "Two 680 Ω resistors in parallel have a combined resistance of 340 Ω.",
    "r1000": "1 kΩ means 1,000 ohms. Resistors in series add together.",
    "switch": "A closed switch joins its two pins. Open it below to break the path.",
    "button": "Each button sends a 0 or 1 to a gate. Change its value under Live inputs.",
    "not": "NOT flips one input. A 0 becomes 1 and a 1 becomes 0.",
    "and": "AND outputs 1 only when both of its inputs are 1.",
    "or": "OR outputs 1 when either or both inputs are 1.",
    "xor": "XOR outputs 1 when its two inputs differ. Two ones give 0.",
    "nand": "NAND flips AND. It outputs 0 only when both inputs are 1.",
    "nor": "NOR flips OR. It outputs 1 only when both inputs are 0.",
}


def card(key):
    for i, row in enumerate(ROWS):
        if key in row:
            y = 81 + i * 42 + (25 if i >= 5 else 0)
            return pg.Rect(954 + row.index(key) * 150, y, 294 if len(row) == 1 else 144, 37)
    raise KeyError(key)


def button_rect(i):
    return pg.Rect(954 + i * 75, 602, 69, 35)


def draw_library(g):
    c = g.c
    playing = g.mode == "play"
    c.box((940, 16, 322, 527), SEA, EDGE)
    c.text("Parts library", 954, 28, 15, MINT, True)
    center(c, f"{len(g.keys)} placed", (1204, 38), 15, FOAM)
    instruction = "Click a part, then a slot, or drag it." if playing else "Wiring paused during playback."
    c.text(instruction, 954, 54, 15, FOAM)
    c.text("Logic gates", 954, 291, 15, FOAM)
    c.box((1048, 301, 200, 1), EDGE)
    focus = g.pending if playing else None
    for key, part in CATALOG.items():
        rect = card(key)
        selected = playing and key == g.pending
        hover = playing and rect.collidepoint(g.pointer)
        if hover:
            focus = key
        full = next_id(g.keys, g.ids, key) is None
        fill = DEEP if full else "#195052" if selected else TILE
        c.box(rect, fill, EDGE)
        if selected or hover:
            pg.draw.rect(c.screen, GOLD if selected else MINT, rect, 2)
        image = pixel_part(part)
        c.screen.blit(image, image.get_rect(center=(rect.x + 30, rect.centery)))
        label = {"switch": "Switch", "r1000": "1 kΩ", "button": "Button"}.get(key, part.label)
        c.text(label, rect.x + 60, rect.y + 9, 14, MUTED if full else WHITE, width=81)
        if key == "button":
            c.text(f"{len(g.bits)} / {len(BUTTONS)} placed", 1140, rect.y + 9, 14, FOAM)
        if full:
            pg.draw.lines(
                c.screen,
                MINT,
                False,
                [
                    (rect.right - 16, rect.y + 7),
                    (rect.right - 13, rect.y + 10),
                    (rect.right - 7, rect.y + 4),
                ],
                2,
            )
        if playing:
            c.targets.append((rect, partial(g.add_part, key)))

    c.box((954, 448, 294, 1), EDGE)
    if not playing:
        title, note = "Following the wires", "Gold follows current and logic 1. Cyan marks logic 0."
    elif focus:
        title = "Ready to place" if focus == g.pending else "How it works"
        if next_id(g.keys, g.ids, focus) is None:
            title = "Already placed" if focus == "switch" else "Part limit reached"
        note = NOTES[focus]
    elif g.tips is not None:
        title = "Probe voltage"
        note = "Read red minus black. Swap the tips to reverse the sign. Press Esc to wire again."
    elif g.keys and all(CATALOG[key].ohms for key in g.keys):
        title = "Try a divider"
        note = "Join two resistors in series across the rails. Use Probe V to compare their midpoint with ground."
    elif any(CATALOG[k].op for k in g.keys):
        title = "Gate pins"
        note = "Send a signal to each X or Y input. The O pin carries the result."
    elif "switch" in g.keys:
        title = "Try a switch"
        note = "Put the switch in series with a light. Open it below to turn the light off."
    else:
        title, note = (
            "Light an LED",
            "Connect top + to a resistor, then to the LED’s A pin. Wire K to top −.",
        )
    c.text(title, 954, 456, 15, SUN, True)
    wrap(c, note, (954, 480, 294, 59), 15, WHITE, 2)

    c.box((940, 554, 322, 145), SEA, EDGE)
    c.text("Live inputs", 954, 568, 15, MINT, True)
    if not g.bits and "switch" not in g.keys:
        wrap(
            c,
            "Place a switch to open a path or add buttons to send signals to logic gates.",
            (954, 601, 294, 86),
            16,
            MUTED,
            4,
        )
    else:
        for i, (pin, value) in enumerate(g.bits.items()):
            label = f"{pin}  {value}"
            rect = button_rect(i)
            if playing:
                c.button(
                    rect, label, partial(g.toggle, pin), MINT if value else TILE, INK if value else WHITE
                )
            else:
                center(c, label, rect.center, 16, MINT if value else MUTED)
        if not g.bits:
            c.text("Add a button to send 0 or 1.", 954, 609, 15, FOAM)
        if "switch" in g.keys:
            if playing:
                caption = "Open    •    Close switch" if g.switch_open else "Closed    •    Open switch"
                c.button(SWITCH, caption, g.flip_switch)
            else:
                center(c, "Switch open" if g.switch_open else "Switch closed", SWITCH.center, 16, MUTED)
        else:
            c.text("Click a button to change its value.", 954, 657, 15, FOAM)
    if playing:
        c.button(RUN, "Run circuit   >", g.check, MINT, INK)
    else:
        c.button(RUN, "Skip animation", g.resolve_check, SUN, INK)
