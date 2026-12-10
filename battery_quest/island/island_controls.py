"""Illustrated controls for the campaign and Sandbox breadboards."""

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.common.wiring import hole
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, stars, wrap
from battery_quest.island.island_board import BOARD, arch, plastic, point
from battery_quest.island.island_parts import pixel_part


def example(c, resistor):
    """Use the same resistor, breadboard and hole spacing as the live level."""
    sprite = pixel_part(resistor, scale=2)
    c.box((110, 145, 258, 67), TILE, GOLD)
    c.screen.blit(sprite, sprite.get_rect(center=(168, 178)))
    c.text("Resistor", 229, 154, 17, WHITE)
    c.text(resistor.label, 229, 181, 16, FOAM)
    pg.draw.line(c.screen, GOLD, (383, 178), (414, 178), 5)
    pg.draw.polygon(c.screen, GOLD, [(411, 168), (423, 178), (411, 188)])
    pg.draw.rect(c.screen, GOLD, (438, 159, 142, 38), 2, border_radius=4)
    center(c, "Free holes", (509, 178))

    corner = (110, 232)
    c.screen.blit(plastic(), corner, (0, 0, 470, 390))

    def contact(col, row):
        """Translate a breadboard hole into the controls illustration's coordinate system."""
        x, y = point(hole(0, col, row))
        return x - BOARD.x + corner[0], y - BOARD.y + corner[1]

    for row, color, label in ((-2, "#bb4036", "+5 V"), (-1, "#25689b", "− Return")):
        x, y = contact(10, row)
        c.box((x, y - 10, 118, 21), color)
        center(c, label, (x + 59, y), 15)

    # A jumper can reach R1 through a different hole in its strip.
    path = arch(contact(2, -2), contact(3, 1))
    pg.draw.lines(c.screen, DEEP, False, path, 8)
    pg.draw.lines(c.screen, "#cf4438", False, path, 5)
    for tip in (path[0], path[-1]):
        pg.draw.circle(c.screen, DEEP, tip, 6)
        pg.draw.circle(c.screen, "#cf4438", tip, 4)

    # The two colored banks have the same column number and separate clips.
    for start, color, label in ((0, "#147461", "a–e share a strip"), (5, "#276397", "f–j share another")):
        for row in range(start, start + 5):
            pg.draw.circle(c.screen, color, contact(7, row), 10, 3)
        x, y = contact(7, start + 2)
        pg.draw.line(c.screen, color, (x + 9, y), (x + 30, y), 3)
        c.box((x + 30, y - 16, 158, 32), color)
        center(c, label, (x + 109, y), 15)
    center(c, "The center gap separates the strips.", (345, 464), 17, INK)

    x, y = contact(5, 4)
    for pin, col in zip(resistor.pins, (3, 7)):
        pos = contact(col, 3)
        pg.draw.line(c.screen, "#536771", pos, (pos[0], y), 4)
        pg.draw.circle(c.screen, DEEP, pos, 14)
        pg.draw.circle(c.screen, "#9fdef7", pos, 12)
        center(c, pin, pos, 14, INK)
    c.screen.blit(sprite, sprite.get_rect(center=(x, y)))


def draw_controls(g, *, sandbox_resistor=None):
    """Present illustrated instructions for placing parts and editing jumpers."""
    c = g.c
    c.box((76, 46, 1128, 692), SEA, FOAM)
    c.box((77, 47, 1126, 6), MINT)
    c.text("Breadboard controls", 110, 83, 23, SUN, True)
    c.text("F1 opens this guide on the board.", 619, 83, 16, FOAM)
    c.button((967, 70, 202, 46), "Back to board   >", g.back, MINT, INK)
    example(c, sandbox_resistor or next(m for m in g.level.modules if m.ohms))
    c.text("Select a resistor and press R or click Rotate.", 110, 622, 16, FOAM)
    placement = "Drag parts to free holes. Right-click to return a part."
    if sandbox_resistor or any(m.label == "Closed switch" for m in g.level.modules):
        placement += " Click a switch to flip it. Drag to move it."
    if sandbox_resistor or any(m.label.startswith("Button") for m in g.level.modules):
        placement += " Shift-click a button to hold or release it."
    sections = (
        ("Place and move parts", placement),
        (
            "Connect two points",
            "Click two pins or holes to wire them. The red wire reaches R1 through a hole in the same strip. Hover to trace a connection.",
        ),
        (
            "Edit a wire",
            "Click a wire or click its two ends again. Pick a color or choose Remove wire. Esc brings back the zoom buttons. Undo reverses an edit.",
        ),
        (
            "Look closer",
            "Scroll to zoom. Drag with the middle mouse button or hold Space and drag to pan. Click Fit below the board to see it all.",
        ),
        (
            "Connect boards",
            "Only board 1’s top rails supply power. Add a board with + by the arrows. Start a wire, switch boards, then click the other end.",
        ),
    )
    for i, (title, text) in enumerate(sections):
        y = 145 + 99 * i
        c.text(title, 619, y, 16, MINT, True)
        wrap(c, text, (619, y + 25, 549, 67), 17, WHITE, 3)
    c.box((110, 646, 1059, 67), DEEP, EDGE)
    if g.tips is not None:
        wrap(
            c,
            "Voltage is red minus black. Click two holes to measure. Choose Move red or Move black to change one contact. Right-click to cancel a move or clear both probes. Esc returns to wiring.",
            (134, 656, 1010, 49),
            17,
            FOAM,
            4,
        )
        return
    if sandbox_resistor or not g.number:
        note = (
            "Press D over a part for its datasheet and demo. A gold lock marks a held button. "
            "Run circuit traces your wiring. Sandbox saves your build automatically."
            if sandbox_resistor
            else "The tutorial is for practice. Follow the gold rings to connect the resistor and LED. "
            "Choose Check circuit to trace the current and see what to fix. No stars are at stake."
        )
        wrap(
            c,
            note,
            (134, 656, 1010, 49),
            17,
            FOAM,
            4,
        )
        return
    stars(c, 183, 678, 18, 3)
    wrap(
        c,
        "Check circuit is free. A solution with the fewest wires finishes automatically. Extra wires cost half a star in total. Each hint costs one star. You earn at least one star for finishing.",
        (266, 656, 880, 49),
        17,
        FOAM,
        4,
    )
