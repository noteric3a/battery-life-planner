"""Show what actually lands in the sockets of one breadboard strip."""

import pygame as pg

from battery_quest.common.console import INK, WHITE, font
from battery_quest.common.wiring import strip
from battery_quest.island import island_board as board
from battery_quest.island.island_art import DEEP, SUN


def plug(screen, pos, color, radius=15):
    """Match the round ends in the two-rail close-up, including on black wires."""
    for size, ink in ((radius, INK), (round(.73 * radius), color), (round(.30 * radius), WHITE)):
        pg.draw.circle(screen, ink, pos, size)


def pin(screen, pos):
    """Leave the metal tab visible beside a wire attached directly to the pin."""
    x, y = pos
    pg.draw.rect(screen, DEEP, (x - 11, y - 11, 23, 23))
    pg.draw.rect(screen, DEEP, (x, y - 7, 48, 15))
    pg.draw.rect(screen, "#859fb5", (x - 7, y - 7, 15, 15))
    pg.draw.rect(screen, "#859fb5", (x, y - 4, 45, 9))
    pg.draw.rect(screen, WHITE, (x - 7, y - 7, 15, 5))
    pg.draw.rect(screen, WHITE, (x + 7, y - 4, 38, 4))


class StripSockets:
    """Freeze the actual contacts alongside the photo. Crossing a hole leaves it alone."""

    def __init__(self, game, target):
        group = strip(target)
        # + and - name the two supply rails. They are not installed part pins.
        self.pins = {h for name, h in game.pins.items() if name not in ("+", "-") and strip(h) == group}
        self.plugs = {}
        # Match the board's topmost plug at a shared socket, including the marked wire.
        for wire in board.paths(game, page=target[1]):
            for h in wire:
                if strip(h) == group:
                    self.plugs[h] = board.wire_color(game, wire)
        self.example = self.plugs.get(target) or next(iter(self.plugs.values()), None)

    def draw(self, screen, h, pos, *, small=False):
        if h in self.pins:
            pin(screen, pos)
        if h in self.plugs:
            plug(screen, pos, self.plugs[h], 4 if small else 15)

    def legend(self, c, mid, y):
        entries = [("Same hole", "ring")]
        if self.plugs:
            entries.append(("Wire end", "plug"))
        if self.pins:
            entries.append(("Part pin", "pin"))
        else:
            entries.append(("No plug", "hole"))
        for i, (label, kind) in enumerate(entries):
            x = mid + (2 * i + 1 - len(entries)) * 141 - 115
            pg.draw.rect(c.screen, SUN, (x, y - 24, 66, 48), border_radius=7)
            pos = (x + 33, y)
            if kind == "plug":
                plug(c.screen, pos, self.example, 20)
            elif kind == "pin":
                pin(c.screen, (x + 15, y))
            else:
                r = 8 if kind == "ring" else 13
                c.box((pos[0] - r, y - r, 2 * r + 1, 2 * r + 1), INK)
                if kind == "ring":
                    pg.draw.circle(c.screen, DEEP, pos, 22, 3)
                    pg.draw.circle(c.screen, "#ff643d", pos, 19, 4)
            image = font(33).render(label, True, WHITE)
            c.screen.blit(image, image.get_rect(midleft=(x + 80, y)))
