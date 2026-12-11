"""One-page Sandbox references with isolated, working demonstration circuits."""

from functools import partial

import pygame as pg

from battery_quest.common.console import INK, MINT, TILE, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, shark, wrap
from battery_quest.island.island_circuit import pin_holes
from battery_quest.island.island_parts import draw_live_part, pixel_part
from battery_quest.island.island_pinout import (
    PAPER,
    PRINT,
    RUBY,
    RULE,
    TINT,
    draw_pin_functions,
    draw_pinout,
    trainer_pins,
)
from battery_quest.island.island_pulse import LOW_TRACE, YELLOW, pulse, resistor_body
from battery_quest.island.island_scenery import LAGOON, PIER, seascape
from battery_quest.island.island_signals import bit_color, signal_path
from battery_quest.sandbox.sandbox_circuit import CATALOG, SandboxCircuit, make_level
from battery_quest.sandbox.sandbox_library import NOTES

BACK = pg.Rect(1056, 45, 158, 39)
REPLAY = pg.Rect(1072, 369, 124, 35)
SWITCH = pg.Rect(428, 474, 148, 44)
GROUPS = (
    ("LEDs", ("red", "green", "blue")),
    ("Resistors", ("r220", "r330", "r680", "r1000")),
    ("Controls", ("switch", "button")),
    ("Logic gates", tuple(k for k, part in CATALOG.items() if part.op)),
)


def part_rect(key):
    """Locate a device in the grouped datasheet sidebar."""
    y = 74
    for _, keys in GROUPS:
        y += 31
        if key in keys:
            return pg.Rect(45, y + 35 * keys.index(key), 211, 33)
        y += 35 * len(keys)
    raise KeyError(key)


def name(key):
    """Return the compact display name used in the datasheet index."""
    return {"switch": "Switch", "r1000": "1 kΩ"}.get(key, CATALOG[key].label)


class Datasheet:
    """Solve a small, protected LED branch once per part or switch change.

    Local demo names stay fixed even when inspecting a later copy on the board.
    The pin guide and controls show the selected copy's actual contact names.
    """

    def __init__(self, key, now, module=None):
        """Prepare an isolated demonstration with an initially lit LED."""
        self.key = key
        self.module = module or make_level([key]).modules[0]
        self.led = key if self.module.led else "red"
        self.resistor = key if self.module.ohms else "r330"
        self.started = now
        self.switch_open = False
        self.solve()
        # Start with a lit example, even for inverted gates.
        self.row = next(row for row in self.rows if row.lit)

    def solve(self):
        """Build the device's example circuit and evaluate its input combinations."""
        keys = [self.resistor, self.led]
        pairs = [("T1", "A1"), ("K1", "-")]
        if self.module.op:
            keys += [self.key, "button"]
            pairs += [("A", "X1"), ("O1", "R1")]
            if len(self.module.pins) == 3:
                keys.append("button")
                pairs.append(("B", "Y1"))
        elif self.key == "button":
            keys.append("button")
            pairs.append(("A", "R1"))
        else:
            keys.append("switch")
            pairs += [("+", "S1"), ("S2", "R1")]
        level = make_level(keys)
        pairs.extend((rail, pin) for m in level.modules for pin, rail in m.supply)
        pins = pin_holes(level, range(len(keys)))
        wires = [(pins[a], pins[b]) for a, b in pairs]
        self.circuit = SandboxCircuit(level, pins, wires, self.switch_open)
        self.rows = tuple(self.circuit.input_rows())
        self.row = self.rows[0]

    @property
    def current_ma(self):
        """Estimate LED current in milliamps from the series resistor's voltage drop."""
        if not self.row.lit:
            return 0.0
        nodes = self.circuit.nodes
        v = self.row.voltages
        return (v[nodes["R1"]] - v[nodes["T1"]]) * 1000 / CATALOG[self.resistor].ohms

    def toggle_switch(self, now):
        """Recompute the circuit with the switch flipped and restart playback."""
        self.switch_open = not self.switch_open
        self.solve()
        self.started = now

    def select(self, row, now):
        """Show one input combination and restart its flow animation."""
        self.row = row
        self.started = now

    def toggle(self, index, now):
        """Flip one input bit and select the matching precomputed row."""
        bits = list(self.row.inputs)
        bits[index] = "0" if bits[index] == "1" else "1"
        self.select(next(row for row in self.rows if row.inputs == "".join(bits)), now)

    def replay(self, now):
        """Restart the animation without changing the demonstrated inputs."""
        self.started = now


def _reference(c, demo, now):
    """Draw the pin guide and electrical or logic details for the selected device."""
    m = demo.module
    pins = trainer_pins(m)
    c.text("Pin configuration", 332, 146, 15, RUBY, True)
    body = pg.Rect(414, 183, 79, 108)
    draw_pinout(c, body, pins)
    state = int(bool(demo.row.lit)) if demo.key != "switch" else demo.switch_open
    sprite = pixel_part(m, (state,), 1 if m.is_chip or m.ohms else 2)
    c.screen.blit(sprite, sprite.get_rect(center=body.center))
    c.text("Trainer pin numbers", 332, 310, 14, PRINT)
    c.text("Pin functions", 584, 146, 15, RUBY, True)
    end = draw_pin_functions(c, (584, 178), 310, pins)
    if m.power and not m.ground:
        tip = "Wire VIN to the top red rail. VOUT reads 5 V when pressed and 0 V when released."
    elif m.led:
        tip = "Connect A toward + and K toward ground. Add a resistor in series to limit current."
    elif m.ohms:
        tip = f"{NOTES[demo.key]} Either end can face the supply."
    elif m.op:
        tip = f"{NOTES[demo.key]} Wire VCC to + and GND to −."
    else:
        tip = "Place the switch in series. Closing it joins SW1 and SW2 to complete the path."
    wrap(c, tip, (584, end + 13, 310, 329 - end - 13), 16, PRINT, 3)
    if demo.row.inputs:
        c.text("Truth table", 937, 146, 15, RUBY, True)
        labels = tuple(p.name for p in pins if p.kind in ("Input", "Output")) if m.op else ("Button", "VOUT")
        xs = [937 + round((i + 0.5) * 277 / len(labels)) for i in range(len(labels))]
        for x, label in zip(xs, labels):
            center(c, label, (x, 187), 15, PRINT, True)
        for i, row in enumerate(demo.rows):
            rect = pg.Rect(937, 201 + i * 32, 277, 30)
            c.box(rect, MINT if row is demo.row else TINT)
            output = row.levels["O1" if m.op else "A"]
            for x, value in zip(xs, (*row.inputs, output)):
                center(c, value, (x, rect.centery), 17, PRINT)
            c.targets.append((rect, partial(demo.select, row, now)))
    else:
        c.text("Example circuit", 937, 146, 15, RUBY, True)
        values = (
            ("Supply", "5 V"),
            ("Resistance", name(demo.resistor)),
            ("LED drop", f"{CATALOG[demo.led].profile.forward_v:g} V"),
        )
        for i, (label, value) in enumerate(values):
            y = 182 + 37 * i
            c.box((937, y, 277, 34), TINT)
            c.text(label, 948, y + 6, 16, PRINT)
            c.text(value, 1121, y + 6, 16, PRINT)
        c.text("Nominal drop when lit", 937, 301, 15, PRINT)


def _navigation(g, demo):
    """Draw the grouped datasheet list and register links to other devices."""
    c = g.c
    c.box((29, 24, 244, 736), SEA, EDGE)
    c.text("Datasheets", 48, 52, 18, MINT, True)
    for heading, keys in GROUPS:
        c.text(heading, 49, part_rect(keys[0]).top - 26, 15, FOAM)
        for key in keys:
            rect = part_rect(key)
            active = key == demo.key
            hover = rect.collidepoint(g.pointer)
            c.box(rect, MINT if active else TILE if hover else DEEP)
            icon = pixel_part(CATALOG[key])
            c.screen.blit(icon, icon.get_rect(center=(rect.x + 35, rect.centery)))
            c.text(name(key), rect.x + 72, rect.y + 6, 16, INK if active else WHITE)
            if not active:
                c.targets.append((rect, partial(g.open_sheet, key)))


def _device(c, key, x, y, on, caption):
    """Draw a labeled component in its current demonstration state."""
    draw_live_part(c, CATALOG[key], (x, y), (on,))
    center(c, caption, (x, y - 40), 16, WHITE)


def _switch(c, demo, now):
    """Draw the actual gap so an open switch visibly breaks the path."""
    closed = not demo.switch_open
    x, y = SWITCH.center
    left, right = (x - 32, y), (x + 32, y)
    color = YELLOW if closed else EDGE
    c.box(SWITCH, TILE, FOAM)
    center(c, "Switch closed" if closed else "Switch open", (x, y - 40), 16, WHITE)
    for a, b in (((384, y), left), (right, (SWITCH.right, y))):
        pg.draw.line(c.screen, color, a, b, 3)
    pg.draw.line(c.screen, YELLOW if closed else FOAM, left, right if closed else (x + 25, y - 16), 4)
    for pt in (left, right):
        pg.draw.circle(c.screen, WHITE, pt, 6)
        pg.draw.circle(c.screen, color, pt, 4)
    c.targets.append((SWITCH, partial(demo.toggle_switch, now)))


def _demo(c, demo, now):
    """Separate logic propagation from conventional current through the load."""
    m, row = demo.module, demo.row
    pins = trainer_pins(m)
    inputs = [p for p in pins if p.kind == "Input"]
    phase = 1 if c.reduced_motion else ((now - demo.started) % 4.2) / 3.5
    y = 496
    on = bool(row.lit)
    gate = bool(m.op)
    digital = bool(row.inputs)
    c.box((328, 351, 888, 283), DEEP, EDGE)
    c.text("Flow demo", 351, 379, 16, MINT, True)
    c.text(
        "Gold = high or current      Gray = low (0 V)" if digital else "Gold follows current from + to ground",
        559,
        376,
        16,
        FOAM,
    )
    if not c.reduced_motion:
        c.button(REPLAY, "Replay", partial(demo.replay, now))
    start = 705 if gate else 576
    button_supply = demo.key == "button"
    if button_supply:
        pg.draw.circle(c.screen, "#bf4e46", (365, y), 19)
        center(c, "+", (365, y), 21, WHITE)
        center(c, "5 V", (365, y - 37), 16, WHITE)
        center(c, "VIN", (411, y + 19), 14, FOAM)
        pg.draw.line(c.screen, YELLOW, (384, y), (428, y), 3)
        if on:
            signal_path(c, phase, 1, 0, 0.22, (384, y), (428, y))
    if digital:
        for i, bit in enumerate(row.inputs):
            iy = y + (2 * i - len(row.inputs) + 1) * 33
            value = int(bit)
            rect = pg.Rect(356 if gate else 428, iy - 22, 140 if gate else 148, 44)
            label = f"{inputs[i].name}     {bit}" if gate else ("Pressed" if value else "Released")
            c.button(
                rect,
                label,
                partial(demo.toggle, i, now),
                MINT if value else TILE,
                INK if value else WHITE,
            )
            if gate:
                signal_path(c, phase, value, 0, 0.32, (rect.right, iy), (601, iy))
        if gate:
            c.box((601, y - 55, 104, 110), SEA, FOAM)
            pg.draw.line(c.screen, YELLOW, (653, y - 76), (653, y - 55), 3)
            pg.draw.line(c.screen, FOAM, (653, y + 55), (653, y + 68), 3)
            c.text("VCC", 663, y - 78, 14, YELLOW)
            c.text("GND", 663, y + 53, 14, FOAM)
            _device(c, demo.key, 653, y, on, "")
            center(c, m.label, (653, y + 32), 15, WHITE, True)
            center(c, f"Y = {int(on)}", (754, y - 40), 16, bit_color(on))
        else:
            center(c, f"VOUT  {5 if on else 0} V", (660, y - 26), 16, bit_color(on))
    else:
        pg.draw.circle(c.screen, "#bf4e46", (365, y), 19)
        center(c, "+", (365, y), 21, WHITE)
        center(c, "5 V", (365, y - 40), 16, WHITE)
        _switch(c, demo, now)

    # This path always includes the series resistor and the return to ground.
    end = 1157
    pg.draw.line(c.screen, YELLOW if on else LOW_TRACE, (start, y), (end, y), 3)
    _device(c, demo.resistor, 858, y, False, name(demo.resistor))
    _device(c, demo.led, 1017, y, on, name(demo.led))
    pg.draw.circle(c.screen, "#2973b3", (end, y), 19)
    center(c, "−", (end, y), 21, WHITE)
    center(c, "Ground", (end, y - 40), 16, WHITE)
    if on:
        begin = 0.33 if gate else 0.22 if button_supply else 0
        progress = (phase - begin) / (1 - begin)
        source = start if digital else 384
        if c.reduced_motion:
            if not digital:
                pulse(c.screen, ((384, y), (SWITCH.left, y)), 1, steady=True)
            for a, b in ((start, 806), (910, 986), (1048, 1138)):
                pulse(c.screen, ((a, y), (b, y)), 1, steady=True)
        else:
            pulse(c.screen, ((source, y), *resistor_body(858, y), (1138, y)), progress, resistors=((1, 2),))
            if abs(source + (1138 - source) * progress - 1017) < 32:
                pg.draw.circle(c.screen, SUN, (1017, y), 31, 2)
    if m.led:
        for x, pin in zip((969, 1065), pins, strict=True):
            center(c, pin.name, (x, y + 29), 15, FOAM)
    elif m.ohms:
        for x, pin in zip((806, 910), pins, strict=True):
            center(c, pin.name, (x, y + 29), 15, FOAM)
    elif demo.key == "switch":
        for x, pin in zip((SWITCH.left, SWITCH.right), pins, strict=True):
            center(c, pin.name, (x, y + 39), 15, FOAM)
    c.box((350, 571, 844, 1), EDGE)
    status = "LED on" if on else "LED off"
    c.text(f"{status}    •    {demo.current_ma:.2f} mA", 352, 593, 15, SUN, True)
    tip = (
        "Click an input or a truth table row."
        if digital
        else "Click the switch to break or restore the loop."
    )
    c.text(tip, 770, 592, 17, WHITE)


def draw_sheet(g):
    """Compose the device reference, live example and its interactive controls."""
    c, demo = g.c, g.sheet
    c.targets.clear()
    c.screen.blit(seascape(LAGOON if demo.row.inputs else PIER), (0, 0))
    _navigation(g, demo)
    c.box((295, 24, 954, 736), PAPER)
    c.box((295, 24, 954, 7), RUBY)
    c.text("SIGNAL ISLAND    /    SANDBOX", 332, 52, 15, RUBY, True)
    title = name(demo.key)
    if demo.module.op:
        title += " gate"
    elif demo.module.ohms:
        title += " resistor"
    c.text(title, 330, 79, 30, PRINT)
    c.button(BACK, "< Sandbox", g.back)
    c.box((332, 122, 882, 2), RULE)
    _reference(c, demo, g.now)
    _demo(c, demo, g.now)
    c.box((328, 648, 888, 87), SEA)
    shark(c, 396, 728, 94, g.now)
    if demo.module.op:
        *inputs, output = (p for p in trainer_pins(demo.module) if p.kind in ("Input", "Output"))
        values = " and ".join(f"{p.name} is {v}" for p, v in zip(inputs, demo.row.inputs, strict=True))
        result = demo.row.levels["O1"]
        note = f"{values}, so {demo.module.label} sends {result} to {output.name}. "
        note += (
            "At 5 V, the output drives current through the resistor and LED to ground."
            if result
            else "The output and ground are both at 0 V. No current flows through the LED."
        )
    elif demo.key == "button":
        note = "The red rail powers VIN. Click the button to change VOUT and watch the LED follow the signal."
    elif demo.module.ohms:
        note = "Choose another resistor on the left. A larger resistance lets less current through the same red LED. Watch the mA reading."
    elif demo.module.led:
        note = "Try another LED color. Blue needs a bigger voltage drop than red, leaving less voltage across the same resistor."
    elif demo.switch_open:
        note = "See the gap? It stops current everywhere in the loop, even on the ground side of the LED. Click the switch to close it."
    else:
        note = "The closed switch joins its contacts. Follow the gold pulse through the resistor and LED, then click the switch to open it."
    wrap(c, note, (476, 667, 717, 60), 17, WHITE, 4)
