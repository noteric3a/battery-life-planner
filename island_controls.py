"""Free, illustrated reference for the pier's breadboard controls."""

import pygame as pg

from console import GOLD, INK, MINT, TILE, WHITE
from island_art import DEEP, EDGE, FOAM, SEA, SUN, center, stars, wrap
from island_board import BOARD, arch, plastic, point
from island_parts import pixel_part
from wiring import hole


def example(c, resistor):
    """Use the same resistor, breadboard and hole spacing as the live level."""
    sprite = pixel_part(resistor, scale=2)
    c.box((110, 145, 258, 67), TILE, GOLD)
    c.screen.blit(sprite, sprite.get_rect(center=(168, 178)))
    c.text("Resistor", 229, 154, 17, WHITE)
    c.text(resistor.label, 229, 181, 16, FOAM)
    pg.draw.line(c.screen, GOLD, (383, 178), (414, 178), 5)
    pg.draw.polygon(c.screen, GOLD, [(411, 168), (423, 178), (411, 188)])
    pg.draw.rect(c.screen, "#277567", (438, 159, 142, 38), border_radius=4)
    center(c, "Place here", (509, 178))

    corner = (110, 232)
    c.screen.blit(plastic(), corner, (0, 0, 470, 390))

    def contact(col, row):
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
    c = g.c
    c.box((76, 46, 1128, 692), SEA, FOAM)
    c.box((77, 47, 1126, 6), MINT)
    c.text("Breadboard controls", 110, 83, 23, SUN, True)
    c.button((967, 70, 202, 46), "Back to board   >", g.back, MINT, INK)
    example(c, sandbox_resistor or next(m for m in g.level.modules if m.ohms))
    sections = (
        (
            "Add a component",
            "The Parts library is on the right. Click a part, then a green slot, or drag the part straight into a slot.",
        ),
        (
            "Move or return a part",
            "Drag the part’s body to move it. Right-click the body to send it back to the library. Wires stay in their original holes.",
        ),
        (
            "Connect two points",
            "Board 1’s top rails supply power. Click two pins or holes to wire them. The red wire reaches R1 through another hole in its strip. Hover to trace a connection.",
        ),
        (
            "Edit and check",
            "Pick a color before wiring, or click a wire to recolor it. Right-click a wire to remove it. Esc cancels a selection. Undo reverses an edit. Run your circuit to trace the wiring and find faults.",
        ),
    )
    for i, (title, text) in enumerate(sections):
        y = 149 + 119 * i
        c.text(title, 619, y, 16, MINT, True)
        wrap(c, text, (619, y + 31, 549, 86), 17, WHITE, 4)
    c.box((110, 646, 1059, 67), DEEP, EDGE)
    if sandbox_resistor:
        wrap(
            c,
            "Sandbox saves your build automatically. Use Live inputs to open the switch or toggle a button. Run circuit shows how your signals travel. Try an example and edit it freely.",
            (134, 656, 1010, 49),
            17,
            FOAM,
            4,
        )
        return
    stars(c, 183, 678, 18, 3)
    wrap(
        c,
        "Circuit checks are free. The shortest solution finishes automatically. Extra wires cost half a star in total. Each hint costs one star. You always earn at least one star for finishing.",
        (266, 656, 880, 49),
        17,
        FOAM,
        4,
    )
