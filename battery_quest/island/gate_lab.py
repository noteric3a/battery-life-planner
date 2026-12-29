"""Trace a gate in isolation and collect the rows the player actually tries."""

from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island import gate_paths
from battery_quest.island.clock_art import BUBBLE, PAPER, control
from battery_quest.island.gate_display import TRACE, gate_values, moving_bit, source_caption
from battery_quest.island.gate_practice import RULES
from battery_quest.island.guide_buttons import keycap
from battery_quest.island.guide_reaction import Reaction, reply_pose
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_circuit import FUNCTIONS
from battery_quest.island.island_parts import CHIP_COLORS, ENABLED, lab_symbol
from battery_quest.island.island_pinout import trainer_pins
from battery_quest.island.island_sheet import flip_pin, gate_copy_setup, has_board_view, open_pin


OPEN = pg.Rect(772, 40, 228, 44)
BACK = pg.Rect(1023, 42, 198, 58)
ENABLE = XRAY = pg.Rect(600, 374, 225, 61)
COPY = pg.Rect(1000, 504, 196, 60)
OUTPUT = pg.Rect(683, 199, 142, 128)
CHIP = pg.Rect(344, 172, 264, 182)
QUESTIONS = {
    "AND": "How many 1s does this gate need?",
    "OR": "Can a single 1 change the output?",
    "XOR": "Do matching inputs ever give a 1?",
    "NAND": "Which pair of inputs gives a 0?",
    "NOR": "Which pair of inputs gives a 1?",
    "NOT": "What happens when you flip the input?",
}


def available(game):
    """Only a gate's own reference has a practice circuit to enlarge."""
    if game.number == 14 and game.sheet_return in ("lesson", "selector"):
        return False
    return game.sheet_module.op in QUESTIONS


def inputs(module):
    if module.enable:
        return (pg.Rect(84, 222, 190, 82),)
    return tuple(pg.Rect(84, y, 190, 76) for y in (170, 260))


def rows(module):
    return tuple(pg.Rect(886, 222 + index * 54, 314, 48)
                 for index in range(1 << (len(module.pins) - 1)))


def bits_of(setting, module):
    return tuple((setting >> shift) & 1 for shift in reversed(range(len(module.pins) - 1)))


class GateLab:
    """The sheet owns the practice inputs. The board is always read-only."""

    def __init__(self, game, seen):
        self.module = game.sheet_module
        self.seen = seen
        self.action = "start"
        self.changed = game.time
        self.revealed = False
        self.xray = self.inspecting = self.wait_for_leave = False

    def toggle_xray(self, game):
        """Pin a peek for hands-free tracing, or close it even under the pointer."""
        if game.mode != "gate_lab" or game.gate_lab is not self or self.module.op not in gate_paths.SWITCHES:
            return
        self.xray = not self.xray
        self.wait_for_leave = not self.xray and gate_paths.FACE.collidepoint(game.c.pointer)
        self.action = "xray" if self.xray else "start"
        self.changed = game.time
        self.revealed = False

    def inspect(self, game):
        """A hover keeps the original speech, inputs and discovered results."""
        c = game.c
        if not gate_paths.FACE.collidepoint(c.pointer):
            self.wait_for_leave = False
        target = gate_paths.FACE if self.inspecting else CHIP
        self.inspecting = self.xray or (not self.wait_for_leave and target.collidepoint(c.pointer))
        toggle = partial(self.toggle_xray, game)
        c.targets.append((gate_paths.FACE if self.inspecting else CHIP, toggle))
        caption = "Hide" if self.xray else "Pin view" if self.inspecting else "X-ray"
        control(c, XRAY, caption, toggle, "X", MINT if self.xray else FOAM, 25)
        center(c, "0 low    1 high", (179, 357), 23, FOAM)

    def change(self, game, action, value=0):
        m = self.module
        if game.mode != "gate_lab" or game.gate_lab is not self:
            return
        if action == "copy":
            if gate_copy_setup(game, m) is None:
                return
            game.select_pin_demo(m)
        elif action == "row":
            game.pin_setting = value
            game.pin_started = game.now
        else:
            flip_pin(game, m, value)
        self.action = action
        self.changed = game.time
        self.revealed = False

    def reveal(self):
        self.revealed = True

    def key(self, game, key, index):
        c, m = game.c, self.module
        if key == pg.K_ESCAPE:
            c.press(BACK.center)
            game.back()
        elif key == pg.K_SPACE:
            self.reveal()
        elif key == pg.K_b and gate_copy_setup(game, m) is not None:
            c.press(COPY.center)
            self.change(game, "copy")
        elif key == pg.K_e and m.enable:
            c.press(ENABLE.center)
            self.change(game, "enable")
        elif key == pg.K_x and m.op in gate_paths.SWITCHES:
            c.press(XRAY.center)
            self.toggle_xray(game)
        elif index is not None and index < len(m.pins) - 1:
            c.press(inputs(m)[index].center)
            self.change(game, "flip", 1 << (len(m.pins) - 2 - index))
        elif key in (pg.K_UP, pg.K_DOWN):
            count = 1 << (len(m.pins) - 1)
            setting = (game.pin_setting + (1 if key == pg.K_DOWN else -1)) % count
            c.press(rows(m)[setting].center)
            self.change(game, "row", setting)

    def draw(self, game):
        c, m = game.c, self.module
        bits = bits_of(game.pin_setting, m)
        out = None
        if not m.enable or game.pin_enabled:
            out = int(FUNCTIONS[m.op](bits))
            # Fast key presses can skip a configuration between two painted frames.
            self.seen[game.pin_setting] = out
        c.board_buttons = True
        c.box((35, 22, 1210, 741), DEEP, EDGE)
        c.box((37, 24, 1206, 4), MINT)
        c.text(m.op + " gate", 66, 57, 28, CHIP_COLORS[m.op], True)
        center(c, "Practice    •    Board unchanged", (664, 71), 26, WHITE)
        control(c, BACK, "Back", game.back, "Esc", FOAM, 26)
        age = None if c.reduced_motion else game.time - self.changed
        self.circuit(game, bits, out, age)
        self.table(game, out)
        comparison(game, m)
        self.guide(game, bits, out, age)

    def circuit(self, game, bits, out, age):
        c, m = game.c, self.module
        c.box((60, 119, 788, 337), SEA, EDGE)
        center(c, "Tap an input", (179, 146), 24, WHITE)
        center(c, "Output", (754, 146), 24, WHITE)
        if m.op in gate_paths.SWITCHES:
            self.inspect(game)
        phase = age % 2.4 if age is not None else None
        for i, (bit, button) in enumerate(zip(bits, inputs(m), strict=True)):
            mask = 1 << (len(bits) - i - 1)
            caption = f"{m.pins[i]} = {bit}"
            control(c, button, caption, partial(self.change, game, "flip", mask),
                    str(i + 1), GOLD if bit else FOAM, 31)
        if self.inspecting:
            center(c, "Switch model", (476, 144), 23, MINT)
            gate_paths.draw(c, m, bits, out, OUTPUT.midleft, phase)
        else:
            self.symbol(game, bits, out, phase)
        scan = c.menu.slide(c, ("gate x-ray", m), int(self.inspecting))
        if 0 < scan < 1:
            x = gate_paths.FACE.left + round((gate_paths.FACE.width - 4) * scan)
            c.box((x, gate_paths.FACE.top, 4, gate_paths.FACE.h), MINT)
        c.box(OUTPUT, DEEP, TRACE[out])
        center(c, m.pins[-1], (754, 222), 23, WHITE, True)
        center(c, out if out is not None else "?", (754, 266), 38, TRACE[out], True)
        center(c, "No signal" if out is None else f"{5 * out} V", (754, 307), 22, TRACE[out])
        c.box((84, 380, 230, 50), "#ac3345")
        center(c, f"{m.power}   Power   5 V", (199, 405), 23, WHITE)
        if m.enable:
            on = game.pin_enabled
            level = game.pin_enable_level
            c.box((332, 380, 250, 50), "#205886" if on else TILE)
            center(c, f"{m.enable}   EN   " + (f"{5 * level} V" if level is not None else "off"),
                   (457, 405), 23, WHITE)
            control(c, ENABLE, "Disable" if on else "Enable", partial(self.change, game, "enable"),
                    "E", GOLD if on else MINT, 25)
        else:
            c.box((332, 380, 250, 50), "#205886")
            center(c, f"{m.ground}   Ground   0 V", (457, 405), 23, WHITE)

    def symbol(self, game, bits, out, phase):
        c, m = game.c, self.module
        status = "Enabled" if game.pin_enabled else "Disabled"
        center(c, status if m.enable else m.op, (476, 146), 22, MINT if out is not None else SUN, True)
        edge = CHIP_COLORS[m.op]
        if m.enable:
            edge = ENABLED if game.pin_enabled else EDGE
        pg.draw.rect(c.screen, DEEP, CHIP, border_radius=12)
        pg.draw.rect(c.screen, edge, CHIP, 5, border_radius=12)
        symbol_art = lab_symbol(m.op, out is not None)
        box = symbol_art.get_rect(center=CHIP.center)
        for i, (bit, button) in enumerate(zip(bits, inputs(m), strict=True)):
            y = box.centery if m.enable else box.centery + (-24 if i == 0 else 24)
            path = (button.midright, (309, button.centery), (309, y), (box.left, y))
            pg.draw.lines(c.screen, TRACE[bit], False, path, 7)
            if phase is not None and phase < .74:
                moving_bit(c.screen, path, bit, phase / .74, size=10)
        if out is not None and phase is not None and .74 <= phase < 1.02:
            pg.draw.rect(c.screen, TRACE[out], box.inflate(23, 19), 3, border_radius=8)
        c.screen.blit(symbol_art, box)
        wire = (box.midright, OUTPUT.midleft)
        if out is None:
            for x in range(box.right, OUTPUT.left - 10, 19):
                c.box((x, box.centery - 3, 11, 6), TRACE[None])
        else:
            pg.draw.line(c.screen, TRACE[out], *wire, 7)
            if phase is not None and 1.02 <= phase < 1.76:
                moving_bit(c.screen, wire, out, (phase - 1.02) / .74, size=10)

    def table(self, game, out):
        c, m = game.c, self.module
        choices = rows(m)
        complete = len(self.seen) == len(choices)
        c.box((868, 119, 352, 337), SEA, EDGE)
        c.text("Tap a row", 890, 135, 23, WHITE)
        for x, arrow in ((1033, "Up"), (1076, "Down")):
            cap = keycap(arrow)
            c.screen.blit(cap, cap.get_rect(center=(x, 147)))
        center(c, f"{len(self.seen)}/{len(choices)}", (1147, 148), 22, MINT if complete else FOAM, True)
        width = 312 // len(choices)
        for i in range(len(choices)):
            fill = c.menu.slide(c, ("gate row", m, i), width - 4 if i in self.seen else 0)
            x = 888 + i * width
            c.box((x, 169, width - 4, 6), DEEP)
            if fill:
                c.box((x, 169, round(fill), 6), MINT)
        xs = (955, 1127) if m.enable else (932, 1021, 1137)
        for x, pin in zip(xs, m.pins, strict=True):
            center(c, pin, (x, 199), 21, WHITE, True)
        for i, rect in enumerate(choices):
            c.targets.append((rect, partial(self.change, game, "row", i)))
            current = game.pin_setting == i and out is not None
            c.box(rect, "#205260" if current else DEEP)
            if current or rect.collidepoint(c.pointer):
                pg.draw.rect(c.screen, MINT if current else GOLD, rect, 3)
            for x, value in zip(xs[:-1], bits_of(i, m), strict=True):
                center(c, value, (x, rect.centery + 1), 23, TRACE[value], True)
            x = xs[-1] - 66
            pg.draw.polygon(c.screen, MINT if current else FOAM,
                            ((x, rect.centery - 8), (x + 11, rect.centery), (x, rect.centery + 8)))
            if i in self.seen:
                center(c, self.seen[i], (xs[-1], rect.centery + 1), 24, TRACE[self.seen[i]], True)
            else:
                c.box((xs[-1] - 9, rect.centery - 2, 18, 4), EDGE)
        if m.enable:
            center(c, "While enabled", (1044, 360), 22, MINT)
            center(c, "0 = 0 V      1 = 5 V", (1044, 409), 24)

    def reply(self, bits, out):
        """Ask for a prediction before giving the rule for the completed table."""
        m = self.module
        if out is None:
            return "The gate is off. A ? means no signal.", "Enable it to bring the output back.", "!"
        if self.action == "copy":
            return "I copied the inputs in pin order.", "Try a change here. Your board stays the same.", "?"
        if self.action == "enable":
            return "0 V at EN turns this gate on.", "Try flipping the input again.", "bulb"
        if self.action == "xray":
            return "Match the label to close a switch.", "Which path reaches the output?", "?"
        if self.xray:
            return gate_paths.explain(m, bits, out)
        if len(self.seen) == 1 << len(bits):
            if m.enable:
                return "You tried both rows! NOT flips the input.", "Try disabling the gate. What changes?", "bulb"
            return "You found all four rows!", RULES[m.op], "bulb"
        if self.action == "start":
            return QUESTIONS[m.op], "Try each row and watch the output.", "?"
        # Suggest a new input without predicting the gate's answer for the player.
        if m.enable:
            return f"{m.pins[0]} is {bits[0]}. {m.pins[-1]} sends {out}.", "Try the other input value.", "?"
        remaining = next(i for i in range(4) if i not in self.seen)
        try_next = ("both inputs were 0", f"only {m.pins[1]} were 1",
                    f"only {m.pins[0]} were 1", "both inputs were 1")[remaining]
        return f"{m.pins[-1]} sends {out}.", f"What if {try_next}?", "?"

    def guide(self, game, bits, out, age):
        c = game.c
        first, second, mark = self.reply(bits, out)
        line = first + second
        visible = len(line) if age is None or self.revealed else 6 + int(47 * age)
        pose, lift = reply_pose(game.guide, Reaction(line, mark), age or 0, age is None or self.revealed)
        scale = min(180 / pose.get_width(), 142 / pose.get_height())
        image = pg.transform.scale_by(pose, scale)
        c.screen.blit(image, image.get_rect(midbottom=(136, 748 - lift)))
        c.box(BUBBLE, PAPER, SUN)
        pg.draw.polygon(c.screen, PAPER, ((211, 684), (244, 655), (244, 690)))
        c.text(game.guide.upper(), 264, 623, 19, SEA, True)
        if visible < len(line):
            c.text("Space or tap to reveal", 935, 620, 22, SEA)
            c.targets.append((BUBBLE, self.reveal))
        c.text(first[:visible], 264, 653, 30, INK)
        c.text(second[:max(0, visible - len(first))], 264, 693, 30, INK)


def comparison(game, module):
    """Never substitute the lab's known bits for disconnected board wires."""
    c = game.c
    c.box((60, 474, 1160, 116), SEA, EDGE)
    if not has_board_view(game, module):
        # A lesson example or an unmounted chip has no physical signals to sample.
        pins = trainer_pins(module)
        center(c, "Pin guide", (164, 532), 26, FOAM)
        for i, pin in enumerate(pins):
            x = 272 + (2 * i + 1) * 465 // len(pins)
            half = 465 // len(pins) - 4
            c.box((x - half, 487, 2 * half, 90), DEEP)
            center(c, f"{pin.number}   {pin.board}", (x, 514), 23, WHITE, True)
            center(c, pin.kind, (x, 555), 25, FOAM)
        return
    page = game.pins[module.pins[0]][1] + 1
    center(c, "Your board", (173, 513), 27)
    center(c, f"B{page}", (173, 553), 22, FOAM, True)
    values, supply = gate_values(game, module)
    conflict = game.circuit.short
    pins = module.pins
    if module.enable:
        # The real enable can be high, unwired or driven by another part.
        pins = (pins[0], module.enable, pins[-1])
        enable = game.live.levels.get(module.enable) if game.live else None
        values = (values[0], enable, values[-1])
    if conflict:
        values = (None,) * len(pins)
    for i, (pin, bit) in enumerate(zip(pins, values, strict=True)):
        x = 283 + (2 * i + 1) * 345 // len(values)
        c.box((x - 104, 487, 208, 90), DEEP)
        center(c, f"{pin} = {bit if bit is not None else '?'}", (x, 514), 22, TRACE[bit], True)
        if conflict:
            caption = "Conflict"
        elif pin == module.enable:
            if bit is None:
                caption = "EN open" if open_pin(game.circuit, pin) else source_caption(game.circuit, pin)
            else:
                caption = "EN high" if bit else "EN low"
        elif i < len(values) - 1:
            caption = source_caption(game.circuit, pin)
        elif not supply[0]:
            caption = "No power"
        elif module.ground and not supply[1]:
            caption = "No ground"
        elif module.enable and values[1] == 1:
            caption = "Disabled"
        else:
            caption = "No signal" if bit is None else f"Output   {5 * bit} V"
        center(c, caption, (x, 553), 23, FOAM)
    if gate_copy_setup(game, module) is not None:
        control(c, COPY, "Copy", partial(game.gate_lab.change, game, "copy"), "B", MINT, 27)
    else:
        center(c, "Check wires", COPY.center, 24, SUN)
