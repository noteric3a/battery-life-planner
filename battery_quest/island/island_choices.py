"""Compare programs and logic chips before changing the breadboard."""

from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.common.logic import OPERATIONS
from battery_quest.common.part_tiles import part_tile
from battery_quest.island.gate_display import RULES
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_circuit import MCU_PROGRAMS, PROGRAM_RULES, module_holes, programmed_output
from battery_quest.island.island_levels import extra_gate
from battery_quest.island.island_parts import CHIP_COLORS, pixel_part, symbol


SHORTCUTS = {
    key: i
    for group in ((pg.K_1, pg.K_2, pg.K_3, pg.K_4, pg.K_5, pg.K_6),
                  (pg.K_KP1, pg.K_KP2, pg.K_KP3, pg.K_KP4, pg.K_KP5, pg.K_KP6))
    for i, key in enumerate(group)
}
MODIFIERS = pg.KMOD_CTRL | pg.KMOD_ALT | pg.KMOD_GUI | pg.KMOD_SHIFT
GATE_ROWS = tuple(pg.Rect(185, 244 + 53 * i, 910, 48) for i in range(len(OPERATIONS)))
PROGRAM_ROWS = tuple(pg.Rect(185, 245 + 91 * i, 910, 79) for i in range(len(MCU_PROGRAMS)))


def spare_gate(g, kind):
    """Use an existing unplaced gate before creating another set of contacts."""
    return next((i for i, (m, slot) in enumerate(zip(g.level.modules, g.slots, strict=True))
                 if m.op == kind and slot is None), None)


def output_bit(c, x, y, bit):
    """Pair a number with a filled or empty indicator."""
    rect = pg.Rect(x - 20, y - 16, 40, 32)
    c.box(rect, MINT if bit else DEEP, MINT if bit else EDGE)
    center(c, str(bit), (x, y), 16, INK if bit else FOAM, True)


def gate_row(c, kind, y, lift):
    """Compute the truth table with the same operation the board uses."""
    image = pg.transform.scale_by(symbol(kind), 3)
    c.screen.blit(image, image.get_rect(center=(277, y + lift)))
    c.text(kind, 322, y - 10, 16, CHIP_COLORS[kind], True)
    c.text(RULES.get(kind, "Its input must be 0."), 438, y - 11, 17, WHITE)
    operation = OPERATIONS[kind]
    if kind == "NOT":
        for bit, x in enumerate((809, 1001)):
            center(c, f"IN  {bit}", (x - 30, y), 15, FOAM)
            output_bit(c, x + 29, y, int(operation((bit,))))
    else:
        for pair in range(4):
            output_bit(c, 761 + 96 * pair, y, int(operation(divmod(pair, 2))))


def gate_pins(g, kind):
    """Preview the actual next copy, including its power and low-enable labels."""
    c = g.c
    index = spare_gate(g, kind)
    m = g.level.modules[index] if index is not None else extra_gate(kind, len(g.extra_gates) + 1)
    origin = "From library" if index is not None else "New copy"
    c.text(f"{origin}   •   {kind}", 205, 590, 17, CHIP_COLORS[kind])
    note = "P+ supplies power. EN turns on at 0 V." if m.enable else "VCC to red +. GND to blue −."
    c.text(note, 205, 624, 16, WHITE)
    names = ("IN",) if m.enable else ("IN 1", "IN 2")
    supply, ground = ("P+", "EN") if m.enable else ("VCC", "GND")
    labels = (*names, "OUT", supply, ground)
    colors = {"OUT": "#ffbe56", supply: "#f4a399", ground: "#8cc1ed"}
    contacts = zip(module_holes(m, 1), m.terminals, labels, strict=True)
    for j, (_, pin, name) in enumerate(sorted(contacts)):
        x = 773 + (2 * j + 1 - len(labels)) * 62
        center(c, name, (x, 594), 14, FOAM)
        pg.draw.circle(c.screen, colors.get(name, "#9fdef7"), (x, 632), 22)
        center(c, pin, (x, 632), 14, INK)


def program_row(g, name, y):
    """Show both input states on a reference Nano without editing live wiring."""
    c = g.c
    c.text(name, 253, y - 11, 18, WHITE)
    if name == g.program:
        c.box((383, y - 15, 82, 30), MINT)
        center(c, "Loaded", (424, y), 15, INK)
    c.text(PROGRAM_RULES[name], 498, y - 11, 18, SUN)
    lamp = next(m for m in g.level.modules if m.led)
    for bit, x in enumerate((760, 981)):
        value = programmed_output(name, bit)
        sign = pixel_part(lamp, (value,), 3)
        c.screen.blit(sign, sign.get_rect(center=(x - 30, y)))
        center(c, f"E = {value}", (x + 47, y), 17, GOLD if value else FOAM)


class BoardChoices:
    """Share row targets and keyboard focus between the two board pickers."""

    def __init__(self, g):
        self.firmware = g.mode == "firmware"
        self.items = MCU_PROGRAMS if self.firmware else tuple(OPERATIONS)
        self.rows = PROGRAM_ROWS if self.firmware else GATE_ROWS
        self.focus = None

    def index(self, g):
        if self.focus is not None:
            return self.focus
        return next((i for i, box in enumerate(self.rows) if box.collidepoint(g.pointer)), None)

    def select(self, g, index):
        if self.firmware:
            g.choose_program(self.items[index])
        else:
            g.pick_gate(self.items[index])

    def key(self, g, event):
        shift_tab = event.key == pg.K_TAB and getattr(event, "mod", 0) & pg.KMOD_SHIFT
        if getattr(event, "mod", 0) & (MODIFIERS & ~pg.KMOD_SHIFT if shift_tab else MODIFIERS):
            return
        index = self.index(g)
        if event.key in (pg.K_UP, pg.K_DOWN, pg.K_TAB):
            step = -1 if event.key == pg.K_UP or shift_tab else 1
            if index is None:
                index = -1 if step > 0 else 0
            self.focus = (index + step) % len(self.items)
        elif not getattr(event, "repeat", False):
            if event.key in SHORTCUTS:
                index = SHORTCUTS[event.key]
            elif event.key not in (pg.K_RETURN, pg.K_KP_ENTER):
                return
            if index is not None and index < len(self.items):
                self.select(g, index)

    def draw(self, g):
        c = g.c
        c.board_buttons = True
        c.box((151, 99, 978, 602), DEEP)
        c.box((151, 91, 978, 602), SEA, EDGE)
        c.box((151, 91, 978, 5), GOLD if self.firmware else MINT)
        title = "Program MCU" if self.firmware else "Add a logic gate"
        c.text(title, 185, 126, 21, SUN, True)
        c.button((938, 116, 157, 40), "Back   Esc", g.back)
        if self.firmware:
            c.text("In this preview, A feeds I (D2). Output E (D4) drives the exit sign.", 186, 172, 17, WHITE)
            c.text("PROGRAM", 252, 209, 15, FOAM)
            c.text("RULE", 498, 209, 15, FOAM)
            for x, label in ((760, "A off   •   I = 0"), (981, "A on   •   I = 1")):
                center(c, label, (x, 219), 16, WHITE)
        else:
            c.text("Pick a gate. Click to place it or use arrows and Enter.", 186, 169, 17, WHITE)
            c.text("GATE", 252, 210, 15, FOAM)
            c.text("WHEN OUTPUT IS 1", 438, 210, 15, FOAM)
            center(c, "Input pairs", (905, 181), 16, FOAM)
            for j in range(4):
                center(c, format(j, "02b"), (761 + 96 * j, 220), 15, WHITE, True)
        focus = self.index(g)
        for i, (box, name) in enumerate(zip(self.rows, self.items, strict=True)):
            selected = i == focus
            loaded = self.firmware and name == g.program
            lift = part_tile(c, box, 56 if self.firmware else 124, active=selected, mounted=loaded)
            y = box.centery
            c.button((199, y - 16, 34, 32), str(i + 1), partial(self.select, g, i),
                     GOLD if selected else TILE, INK if selected else WHITE)
            if self.firmware:
                program_row(g, name, y)
            else:
                gate_row(c, name, y, lift)
            c.targets.append((box, partial(self.select, g, i)))
        if focus is not None:
            # The pointer slides to the new row. Its table stays readable while it travels.
            y = round(c.menu.slide(c, "program row" if self.firmware else "gate row", self.rows[focus].centery))
            for j in range(7):
                c.box((165, y - 10 + 3 * j, 14 - 4 * abs(3 - j), 3), GOLD)
        if self.firmware:
            c.box((185, 535, 910, 81), DEEP)
            c.text("EXIT SIGN", 206, 565, 15, GOLD, True)
            c.text("Light the sign when A is off. Keep it dark when A is on.", 405, 563, 18, WHITE)
            center(c, "Click a row or press 1, 2 or 3 to load. Undo restores the previous program.", (640, 653), 16, FOAM)
        else:
            c.box((185, 575, 910, 94), DEEP)
            if focus is None:
                center(c, "Hover over a gate or use Up and Down to see its pins.", (640, 604), 17, WHITE)
                center(c, "Click a row, press its number or choose with Enter.", (640, 641), 16, FOAM)
            else:
                gate_pins(g, self.items[focus])
