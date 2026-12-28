"""One-page Sandbox references with isolated, working demonstration circuits."""

from functools import partial

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island import island_board as board
from battery_quest.island.gate_display import gate_frame, gate_values
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, shark, wrap
from battery_quest.island.island_circuit import module_holes, pin_holes
from battery_quest.island.island_parts import draw_live_part, pixel_part
from battery_quest.island.island_polarity import polarity_key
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

SHEET = pg.Rect(295, 24, 954, 736)
BACK = pg.Rect(1056, 45, 158, 39)
REPLAY = pg.Rect(1072, 369, 124, 35)
SWITCH = pg.Rect(428, 474, 148, 44)
ENABLE = pg.Rect(350, 413, 152, 36)
RESTORE = pg.Rect(839, 62, 194, 36)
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


def input_rect(gate, count, index):
    y = 496 + (2 * index - count + 1) * 33
    return pg.Rect(356 if gate else 428, y - 22, 140 if gate else 148, 44)


def truth_rect(index):
    return pg.Rect(937, 201 + index * 32, 277, 30)


def practice_key(g, key):
    """Use the current example even if several keys arrive between rendered frames."""
    demo, c = g.sheet, g.c
    if key in (pg.K_UP, pg.K_DOWN):
        keys = tuple(k for _, group in GROUPS for k in group)
        i = keys.index(demo.key) + (1 if key == pg.K_DOWN else -1)
        part = keys[i % len(keys)]
        c.press(part_rect(part).center)
        g.open_sheet(part)
    elif key in (pg.K_LEFT, pg.K_RIGHT) and demo.row.inputs:
        i = (demo.rows.index(demo.row) + (1 if key == pg.K_RIGHT else -1)) % len(demo.rows)
        c.press(truth_rect(i).center)
        demo.select(demo.rows[i].inputs, g.now)
    elif key == pg.K_r and not c.reduced_motion:
        c.press(REPLAY.center)
        demo.replay(g.now)
    elif key == pg.K_c and demo.source and demo.source != (demo.row.inputs, demo.enabled):
        c.press(RESTORE.center)
        demo.copy_inputs(g.now)
    elif key == pg.K_e and demo.module.enable:
        c.press(ENABLE.center)
        demo.flip_enable(g.now)
    elif key == pg.K_SPACE and not demo.row.inputs:
        c.press(SWITCH.center)
        demo.toggle_switch(g.now)
    elif key in (pg.K_1, pg.K_KP1, pg.K_2, pg.K_KP2):
        i = int(key in (pg.K_2, pg.K_KP2))
        if i < len(demo.row.inputs):
            c.press(input_rect(demo.module.op, len(demo.row.inputs), i).center)
            demo.toggle(i, g.now)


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
        self.enabled = True
        self.source = None
        self.mounted_slot = None
        self.solve()
        # Start with a lit example, even for inverted gates.
        self.row = next(row for row in self.rows if row.lit)

    def inspect(self, g):
        """Only copy known inputs. The sample still works if the installed part has no power."""
        self.mounted_slot = g.slots[g.level.modules.index(self.module)]
        values, supply = gate_values(g, self.module)
        if not supply[0] or None in values[:-1] or g.circuit.short:
            return
        if self.module.enable:
            if not g.live or g.live.levels.get(self.module.enable) is None:
                return
        elif not supply[1]:
            return
        self.source = "".join(map(str, values[:-1])), all(supply)
        self.copy_inputs(g.now)

    def copy_inputs(self, now):
        bits, enabled = self.source
        if self.enabled != enabled:
            self.enabled = enabled
            self.solve()
        self.select(bits, now)

    def flip_enable(self, now):
        """Drive EN high or low in the isolated example, preserving the same IN bit."""
        bits = self.row.inputs
        self.enabled = not self.enabled
        self.solve()
        self.select(bits, now)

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
        for m in level.modules:
            for pin, rail in m.supply:
                pairs.append(("+" if pin == m.enable and not self.enabled else rail, pin))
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

    def select(self, bits, now):
        """An enable change can replace every solved row since the last draw."""
        self.row = next(row for row in self.rows if row.inputs == bits)
        self.started = now

    def toggle(self, index, now):
        """Flip one input bit and select the matching precomputed row."""
        bits = list(self.row.inputs)
        bits[index] = "0" if bits[index] == "1" else "1"
        self.select("".join(bits), now)

    def replay(self, now):
        """Restart the animation without changing the demonstrated inputs."""
        self.started = now


def _trainer_contacts(c, demo, pins):
    """Show trainer numbers and board aliases in the mounted contact positions."""
    module = demo.module
    slot = demo.mounted_slot if demo.mounted_slot is not None else 2
    holes = module_holes(module, slot)
    numbered = {pin.board: pin for pin in pins}
    columns = tuple(hole[2] for hole in holes)
    first_column, last_column = min(columns), max(columns)
    above = board.point(holes[0])[1] < board.part_body(module, slot).top
    direction = 1 if above else -1
    pad_y = 247 - 12 * direction
    case_y = 247 + 23 * direction
    c.box((332, 178, 242, 139), TINT, RULE)
    c.box((335, case_y - 19, 236, 38), DEEP, EDGE)
    center(c, module.label, (453, case_y + 10 * direction), 16, MINT, True)
    for terminal, column in zip(module.terminals, columns, strict=True):
        pin = numbered[terminal]
        x = 357 + round(192 * (column - first_column) / (last_column - first_column))
        pg.draw.line(c.screen, PRINT, (x, pad_y), (x, case_y - 19 * direction), 2)
        pg.draw.circle(c.screen, PRINT, (x, pad_y), 6)
        pg.draw.circle(c.screen, PAPER, (x, pad_y), 4)
        center(c, pin.board, (x, pad_y - 17 * direction), 18, PRINT)
        center(c, pin.name, (x, case_y - 9 * direction), 18, WHITE)
        center(c, pin.number, (x, pad_y - 38 * direction), 17, PRINT)
    c.text("Trainer pin numbers", 332, 322, 14, PRINT)


def _reference(c, demo, now):
    """Draw the pin guide and electrical or logic details for the selected device."""
    m = demo.module
    pins = trainer_pins(m)
    c.text("Board contacts" if m.op else "Pin configuration", 332, 146, 15, RUBY, True)
    if m.op:
        _trainer_contacts(c, demo, pins)
    elif m.led:
        c.box((332, 178, 242, 141), DEEP, EDGE)
        polarity_key(c, m, (453, 243), bool(demo.row.lit))
        for x, label, pin in zip((369, 537), ("In", "Out"), pins, strict=True):
            center(c, label, (x, 202), 17)
            center(c, f"Pin {pin.number}", (x, 289), 15, FOAM)
    else:
        body = pg.Rect(414, 183, 79, 108)
        draw_pinout(c, body, pins)
        state = int(bool(demo.row.lit)) if demo.key != "switch" else demo.switch_open
        sprite = pixel_part(m, (state,), 1 if m.is_chip or m.ohms else 2)
        c.screen.blit(sprite, sprite.get_rect(center=body.center))
        c.text("Trainer pin numbers", 332, 310, 14, PRINT)
    c.text("Pin functions", 584, 146, 15, RUBY, True)
    end = draw_pin_functions(c, (584, 178), 310, pins)
    if m.is_button:
        tip = "Wire VIN to the top red rail. VOUT reads 5 V when pressed and 0 V when released."
    elif m.led:
        tip = "Keep a resistor in the same path as the LED. It can go on either side."
    elif m.ohms:
        tip = f"{NOTES[demo.key]} Either end can face the supply."
    elif m.enable:
        tip = "Power P+ from red +. Wire EN to blue − to turn the gate green. OUT flips the bit at IN."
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
        active = demo.rows.index(demo.row)
        cursor = round(c.menu.slide(c, ("practice truth", demo.key), active * 32))
        for i, row in enumerate(demo.rows):
            rect = truth_rect(i)
            c.box(rect, MINT if row is demo.row else TINT)
            if rect.collidepoint(c.pointer):
                pg.draw.rect(c.screen, EDGE, rect, 2)
            output = row.levels.get("O1" if m.op else "A", "?")
            for x, value in zip(xs, (*row.inputs, output)):
                center(c, value, (x, rect.centery), 17, PRINT)
            c.targets.append((rect, partial(demo.select, row.inputs, now)))
        c.box((937, 201 + cursor, 5, 30), SEA)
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
            board_buttons.draw(c, rect, "", MINT if active else TILE, hot=hover)
            face = c.button_face(rect)
            icon = pixel_part(CATALOG[key])
            c.screen.blit(icon, icon.get_rect(center=(face.x + 35, face.centery - 1)))
            c.text(name(key), face.x + 72, face.y + 5, 16, INK if active else WHITE)
            if not active:
                c.targets.append((rect, partial(g.open_sheet, key)))
    y = round(c.menu.slide(c, "practice part", part_rect(demo.key).centery))
    for i, h in enumerate((14, 10, 6, 2)):
        c.box((35 + 3 * i, y - h // 2, 3, h), GOLD)
    center(c, "Up / Down    Choose a part", (151, 739), 14, FOAM)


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
    board_buttons.draw(c, SWITCH, "")
    center(c, "Switch closed" if closed else "Switch open", (x, y - 40), 16, WHITE)
    for a, b in (((384, y), left), (right, (SWITCH.right, y))):
        pg.draw.line(c.screen, color, a, b, 3)
    lift = c.menu.slide(c, "practice switch", int(not closed))
    end = (right[0] - round(7 * lift), y - round(16 * lift))
    pg.draw.line(c.screen, YELLOW if closed else FOAM, left, end, 4)
    for pt in (left, right):
        pg.draw.circle(c.screen, WHITE, pt, 6)
        pg.draw.circle(c.screen, color, pt, 4)
    c.targets.append((SWITCH, partial(demo.toggle_switch, now)))


def _gate(c, demo, phase, now):
    """Enlarge the same cutaway and signal badges as the trainer on the board."""
    m = demo.module
    # The practice circuit uses slot 2, after the series resistor and LED.
    local = demo.circuit.lesson.modules[2]
    body = board.part_body(local, 2)
    contacts = [board.point(demo.circuit.pins[pin]) for pin in local.terminals]
    levels = tuple(demo.row.levels.get(pin) for pin in local.pins)
    trace = None if c.reduced_motion else (phase - .18) / .28
    face = gate_frame(local, body, contacts, levels, (True, demo.enabled), trace, inspect=True)
    face = pg.transform.scale_by(face, 2)
    rect = face.get_rect(center=(656, 496))
    c.screen.blit(face, rect)
    center(c, m.label, (656, 435), 16, WHITE, True)
    if m.enable:
        label = "Disable [E]" if demo.enabled else "Enable [E]"
        c.button(ENABLE, label, partial(demo.flip_enable, now), TILE if demo.enabled else GOLD,
                 WHITE if demo.enabled else INK)
        note = "P+    EN 0    Enabled" if demo.enabled else "P+    EN 1    Disabled"
    else:
        note = "VCC 5 V     GND 0 V"
    center(c, note, (656, 552), 15, MINT if demo.enabled else GOLD)
    out = levels[-1]
    center(c, f"{m.pins[-1]} = {out}" if out is not None else "No signal",
           (801, 435), 16, bit_color(out) if out is not None else FOAM)
    return rect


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
        c.button(REPLAY, "Replay [R]", partial(demo.replay, now), picture="replay")
    case = _gate(c, demo, phase, now) if gate else None
    start = case.right if gate else 576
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
            value = int(bit)
            rect = input_rect(gate, len(row.inputs), i)
            iy = rect.centery
            level = "High" if value else "Low"
            label = f"{inputs[i].name} {level} [{i+1}]" if gate else ("Pressed [1]" if value else "Released [1]")
            c.button(
                rect,
                label,
                partial(demo.toggle, i, now),
                MINT if value else TILE,
                INK if value else WHITE,
                picture="high" if value else "low",
            )
            if gate:
                signal_path(c, phase, value, 0, .18, (rect.right, iy), (case.left, iy))
        if not gate:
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
        begin = .46 if gate else 0.22 if button_supply else 0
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
        for x, sign, pin in zip((969, 1065), ("+", "−"), pins, strict=True):
            center(c, f"{sign} {pin.board}", (x, y + 29), 17, FOAM)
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
        "Left / Right    Try a truth table row"
        if digital
        else "Space    Open or close the switch"
    )
    c.text(tip, 770, 592, 17, WHITE)


def draw_sheet(g):
    """Compose the device reference, live example and its interactive controls."""
    c, demo = g.c, g.sheet
    c.board_buttons = True
    c.targets.clear()
    c.screen.blit(seascape(LAGOON if demo.row.inputs else PIER), (0, 0))
    _navigation(g, demo)
    c.box(SHEET, PAPER)
    c.box((295, 24, 954, 7), RUBY)
    c.text("SIGNAL ISLAND    /    SANDBOX", 332, 52, 15, RUBY, True)
    title = name(demo.key)
    if demo.module.op:
        title += " gate"
    elif demo.module.ohms:
        title += " resistor"
    c.text(title, 330, 79, 30, PRINT)
    c.button(BACK, "< Sandbox", g.back)
    if demo.source:
        bits, enabled = demo.source
        copied = (demo.row.inputs, demo.enabled) == demo.source
        source = f"IN {bits}    EN {int(not enabled)}" if demo.module.enable else f"Inputs   {bits}"
        center(c, "Your board", (740, 63), 15, PRINT)
        center(c, source, (740, 89), 16, PRINT)
        if copied:
            center(c, "Inputs copied", RESTORE.center, 16, PRINT)
        else:
            c.button(RESTORE, "Copy inputs [C]", partial(demo.copy_inputs, g.now), picture="copy")
    elif demo.module.op:
        label = "Sample inputs   ·   Check board wiring" if demo.mounted_slot is not None else "Sample inputs"
        center(c, label, (853, 81), 16, PRINT)
    c.box((332, 122, 882, 2), RULE)
    _reference(c, demo, g.now)
    _demo(c, demo, g.now)
    c.box((328, 648, 888, 87), SEA)
    shark(c, 396, 728, 94, g.now)
    if not demo.enabled:
        note = "EN is high (1), so OUT is disconnected. The LED is dark. Press E to bring EN low and try the same input again."
    elif demo.module.op:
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
