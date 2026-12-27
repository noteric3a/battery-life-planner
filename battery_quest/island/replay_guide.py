"""One question about a real chip at the paused instant in the Guide panel."""

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import INK, WHITE
from battery_quest.island import replay_gates
from battery_quest.island.clock_art import PAPER
from battery_quest.island.gate_display import gate_values
from battery_quest.island.guide_reaction import Reaction, reply_pose, thought
from battery_quest.island.island_art import DEEP, SUN, center
from battery_quest.island.island_pulse import CYAN, YELLOW


def question(op, names, values):
    """Name the actual controlling input even when the two leads are swapped."""
    if op == "NOT":
        return f"IN is {values[0]}. Does NOT copy or flip it?"
    a, b, _ = names
    left, right, _ = values
    if op == "XOR":
        return f"Do {a} and {b} match? What does XOR give?"
    if left == right:
        return f"Both inputs are {left}. Does {op} give {left} too?"
    # In the mixed rows, one pin determines the result regardless of its partner.
    fixed = int(op in ("OR", "NOR"))
    pin = a if left == fixed else b
    return f"If {pin} stays {fixed}, can {op} give {1 - values[-1]}?"


def speaker(g, gate, line):
    """Ask once on selection. Leave the full text readable throughout."""
    c = g.c
    cue = c.menu.motion(c, ("paused gate", gate, line), 1)
    age = c.animation_time - cue.start
    image, lift = reply_pose(g.guide, Reaction(line, "?"), age, c.reduced_motion)
    image = pg.transform.scale_by(image, min(108 / image.get_height(), 190 / image.get_width()))
    pg.draw.ellipse(c.screen, DEEP, (1041, 133, 120, 10))
    c.screen.blit(image, image.get_rect(midbottom=(1101, 139 - lift)))
    badge = thought("?")
    c.screen.blit(badge, badge.get_rect(center=(1212, 66 - lift)))
    center(c, g.guide, (1101, 157), 15, SUN, True)
    box = pg.Rect(952, 175, 298, 91)
    pg.draw.rect(c.screen, PAPER, box, border_radius=10)
    board_text.show(c, box.inflate(-14, -8), line, INK, 26, centered=True, rows=3)


def terminal(c, x, y, name, bit):
    """Stack the two inputs so both leads clearly enter the same chip."""
    rect = pg.Rect(x, y - 22, 88, 44)
    c.box(rect, DEEP)
    c.box((x + 51, y - 22, 37, 44), YELLOW if bit else CYAN)
    board_text.show(c, (x + 2, y - 20, 48, 40), name, WHITE, 26, centered=True)
    center(c, bit, (x + 69, y), 32, INK)


def draw(g, gate):
    c = g.c
    values, _ = gate_values(g, gate)
    names = ("IN", "OUT") if gate.enable else gate.pins
    speaker(g, gate, question(gate.op, names, values))
    for i, bit in enumerate(values[:-1]):
        dy = 0 if gate.enable else (-29 if i == 0 else 29)
        y = 330 + dy
        path = [(1036, y), (1050, y), (1050, 330 + dy // 2), (1062, 330 + dy // 2)]
        pg.draw.lines(c.screen, YELLOW if bit else CYAN, False, path, 5)
        terminal(c, 951, y, names[i], bit)
    chip = pg.Rect(1059, 300, 76, 60)
    c.box(chip, replay_gates.FRAME)
    board_text.show(c, chip.inflate(-6, 0), gate.op, INK, 25, centered=True)
    replay_gates.arrow(c, chip.right, chip.centery)
    terminal(c, 1163, 330, names[-1], values[-1])
