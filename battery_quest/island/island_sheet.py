"""Compare a mounted logic part with an isolated copy on the Mini datasheet."""

from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, RED, WHITE
from battery_quest.island import island_board as board
from battery_quest.island.bit_trace import Step
from battery_quest.island.gate_display import PERIOD, RULES, TRACE, gate_frame, gate_values, source_caption
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, center, wrap
from battery_quest.island.island_nano import NANO_NAMES
from battery_quest.island.island_parts import button_offset, draw_button_lock, ordered_lamps, pixel_part


def sheet_keys(module):
    """Use board pin names for a chip, even if its sources have been swapped."""
    if module.led:
        return {"R": ("Move resistor", 0), "SPACE": ("Switch", 1)}
    if module.ohms:
        return {"R": ("Flip", 0), "SPACE": ("Switch", 1), "1": ("Supply", 2)}
    if module.label == "D flip-flop":
        return {"1": (module.pins[0], 1), "T": ("Tick", 0)}
    if not (module.is_button or module.op in RULES or module.enable or module.is_controller):
        return {}
    pins = module.pins if module.is_button else module.pins[:-1]
    if module.is_controller:
        pins = pins[2:]  # The 5V and GND pins are never data inputs.
    keys = {str(i + 1): (pin, 1 << (len(pins) - i - 1)) for i, pin in enumerate(pins)}
    if module.enable:
        keys["E"] = ("Enable", 0)
    elif module.is_button:
        keys["P"] = ("Power", 0)
    return keys


def flip_pin(game, module, mask):
    """Change an input, supply or clock on the selected practice part only."""
    if game.sheet_module is not module:
        return
    if mask:
        game.pin_setting ^= mask
    elif module.label == "D flip-flop":
        # A toggle and a Tick can arrive before the next frame is drawn.
        game.pin_stored = game.pin_setting
        game.pin_tick_at = game.time
    else:
        game.pin_enabled = not game.pin_enabled
    if module.label == "D flip-flop":
        game.pin_steps.append(Step("Change" if mask else "Tick", game.pin_setting, game.pin_stored))
    game.pin_started = game.now


def has_board_view(game, module):
    """Only mounted, interactive parts have signals to compare with practice."""
    return (game.sheet_return == "play" and not (module.led or module.ohms)
            and bool(sheet_keys(module)) and module.pins[0] in game.pins)


def practice_setup(game, module):
    """Copy known inputs in pin order, keeping lesson and board signals separate."""
    if module.is_controller and game.sheet_return == "lesson":
        bits = game.example.bits
        data = bits["A"]
        if game.number == 48:  # SOS cache routes the stored request through OR first.
            data |= bits["Q0"]
        return (2 * data + bits["B"] if "J" in module.pins else data), True
    if not has_board_view(game, module) or game.circuit.short:
        return None
    if module.label == "D flip-flop":
        data = game.live.levels.get(module.pins[0]) if game.live else None
        return (data, True) if data is not None else None
    if module.is_button:
        bits = tuple(game.bits[p] for p in module.pins)
        enabled = module not in game.circuit.unpowered_buttons
    else:
        values, supply = gate_values(game, module)
        bits = values[2:-1] if module.is_controller else values[:-1]
        if None in bits or not supply[0] or not (module.enable or supply[1]):
            return None
        enabled = all(supply)
    return int("".join(map(str, bits)), 2), enabled


def gate_readout(game, module, values, supply):
    """Explain a missing source, an open enable or the actual voltage leaving a gate."""
    if game.circuit.short:
        return "Check the wiring conflict on the board first."
    if module in game.circuit.gate_supply_faults:
        pin, rail = game.circuit.gate_supply_faults[module]
        return game.power_note(pin, rail)
    out = module.pins[-1]
    if module.enable and not supply[1]:
        source = game.circuit.signal_source(game.circuit.nodes[module.enable])
        if source == "+":
            return f"{out} is floating. Move {module.enable} (EN) from red + to blue −."
        if source:
            return f"{out} is floating. {source} must send 0 to {module.enable} (EN) to enable NOT."
        return f"{module.enable} open. {out} is floating. " + game.circuit.supply_step(module.enable, "-")
    for pin, bit in zip(module.pins[:-1], values[:-1], strict=True):
        if bit is None:
            if module.enable:
                return f"Green means enabled. The ? at {pin} means the input has no signal."
            return f"{pin} has no signal. The ? means this input still needs a 0 or a 1."
    if values[-1] is None:
        return f"{out} has no signal. Check the connections on your board."
    state = f"{out} sends {values[-1]} ({5 * values[-1]} V)."
    if module.enable:
        return f"{module.pins[0]} is {values[0]}. {state} Green means enabled."
    return state + " " + RULES[module.op]


def nano_path(game, module, values, supply):
    """Trace the installed Nano and the actual lamp drivers, even on a failing row."""
    circuit = game.circuit
    if circuit.short:
        return "Clear the wiring conflict before reading the Nano."
    for pin, rail, ok in zip("VG", "+-", supply, strict=True):
        if not ok:
            return f"D4 (E) has no output. {circuit.supply_step(pin, rail)}"
    inputs = module.pins[2:-1]
    for pin, bit in zip(inputs, values[2:-1], strict=True):
        if bit is None:
            if idle := circuit.idle_button(pin):
                return f"{idle[0]} has no power. {game.power_note(idle[1], '+')}"
            return f"{NANO_NAMES[pin]} ({pin}) needs a signal. A ? means the value is unknown."
    if [circuit.signal_source(circuit.nodes[p]) for p in inputs] == ["B", "A"]:
        return "B feeds I and A feeds J. Check the order of D2 and D3 on your Nano."
    loads, lamps = [], {}
    for part in circuit.parts:
        if part.led:
            driver = circuit.signal_source(circuit.led_source(part.pins))
            if driver:
                lamps[part.pins[0]] = driver
        elif not part.is_controller and (part.op or part.label == "D flip-flop"):
            loads.extend(pin for pin in part.pins[:-1] if circuit.signal_source(circuit.nodes[pin]) == "E")
    if circuit.bare_leds:
        return "Check the lamp resistor before testing the output."
    route = f"E feeds {', '.join(loads)}." if loads else ""
    if not lamps:
        return (route + " Check the lamp path and its return to ground.").strip()
    if not loads and "E" not in lamps.values():
        route = "E has no destination."
    if circuit.program_fault:
        return "E drives L. Back on the board, press P to compare programs."
    if len(lamps) == 1 and game.live:
        for part in circuit.blocks:
            if part.op not in ("AND", "OR") or part.pins[-1] not in lamps.values():
                continue
            signals = []
            for pin in part.pins[:-1]:
                driver = circuit.signal_source(circuit.nodes[pin]) or pin
                signals.append(f"{driver} = {game.live.levels.get(pin, '?')}")
            route = f"{part.op} reads {' and '.join(signals)}."
    verb = "to" if len(lamps) > 1 else "drives"
    feeds = " ".join(f"{lamps[p]} {verb} {p}." for p in game.level.outputs if p in lamps)
    return f"{route} {feeds}".strip()


def draw_nano_result(game, module):
    """Contrast this row's real outputs with its goal, independent of practice."""
    c, row = game.c, game.live
    values, supply = gate_values(game, module)
    output = values[-1]
    large = len(game.level.table) <= 4
    top = 451 if large else 606
    c.box((742, top, 440, 688 - top), DEEP, EDGE)
    c.box((744, top + 2, 436, 32), SEA)
    c.text(f"Board   E = {output if output is not None else '?'}", 757, top + 8, 16, WHITE)
    labels = game.level.outputs
    actual = row.actual if row and not game.circuit.short else "?" * len(labels)
    index = int("".join(str(game.bits[p]) for p in game.level.inputs.split()), 2)
    target = game.level.table[index]
    note = nano_path(game, module, values, supply)
    if large:
        passed = sum(r.passed for r in game.circuit.rows)
        total = len(game.level.table)
        label = f"{passed} / {total} rows match" if actual == target else "Compare this row"
        center(c, label, (1073, top + 18), 16, MINT if passed == total else GOLD)
        lamp = ordered_lamps(game.level)[0]
        for x, label, bit in ((856, "Your lamp", actual), (1068, "Target", target)):
            center(c, label, (x, 510), 16, FOAM)
            if bit in "01":
                art = pixel_part(lamp, (bit == "1",), 4)
                c.screen.blit(art, art.get_rect(center=(x, 559)))
            else:
                center(c, bit, (x, 559), 32, GOLD, True)
            state = {"0": "0   OFF", "1": "1   ON", "?": "Unknown", "!": "Check resistor"}[bit]
            center(c, f"{labels[0]}   {state}", (x, 609), 17, WHITE if bit in "01" else GOLD)
    else:
        for i, (pin, bit, goal) in enumerate(zip(labels, actual, target, strict=True)):
            x = 890 + round(282 * (i + .5) / len(labels))
            center(c, f"{pin} = {bit}", (x, top + 18), 16, MINT if bit == goal else RED)
        if row and not game.circuit.short and not row.passed:
            pin, bit, goal = row.first_difference(labels)
            if bit in "01":
                note = f"{pin} needs {goal}. " + note
    wrap(c, note, (756, 633 if large else 643, 412, 43), 16, WHITE, 2)


def memory_forecast(game):
    """Use one real row for all D pins. Never substitute targets for missing signals."""
    if game.circuit.short:
        return None, "Wiring conflict"
    pending = game.next_memory
    if not pending:
        return None, f"No signal at {game.missing_data}"
    return game.row_for({**game.bits, **pending}), ""


def draw_memory_result(game, module):
    """Keep a real Tick preview beside the practice chip, even for a 16-row table."""
    c, circuit = game.c, game.circuit
    d, q = module.pins
    row = None if circuit.short else game.live
    future, paused = memory_forecast(game)
    data = row.levels.get(d) if row else None
    driver = circuit.signal_source(circuit.nodes[d]) if row else None
    feed = f"{driver} to {d}" if driver else d
    large = len(game.level.table) <= 4
    top = 451 if large else 574
    page = game.pins[d][1] + 1
    c.box((742, top, 440, 690 - top), DEEP, EDGE)
    c.box((744, top + 2, 436, 31), SEA)
    center(c, f"Board B{page}", (804, top + 17), 15, WHITE, True)
    center(c, f"{feed} = {data if data is not None else '?'}", (951, top + 17), 16, WHITE)
    goal = row.target[game.level.outputs.index(d)] if row else None
    wrong = data is not None and str(data) != goal
    status = f"{d} needs {goal}" if wrong else f"{q} holds {game.bits[q]}"
    center(c, status, (1100, top + 17), 16, GOLD if wrong else FOAM)

    lamps = ordered_lamps(game.level)
    registers = [p for p in game.bits if p.startswith("Q")]
    y = top + (106 if large else 75)
    if not paused:
        pg.draw.polygon(c.screen, GOLD, ((957, y - 8), (969, y), (957, y + 8)))
    for i, (reading, bits) in enumerate(((row, game.bits), (future, game.next_memory))):
        x = 853 + i * 218
        if i and paused:
            center(c, "Tick paused", (x, top + (77 if large else 58)), 15, GOLD, True)
            center(c, paused, (x, top + (110 if large else 87)), 15, WHITE)
            continue
        stored = "".join(str(bits[p]) for p in registers)
        name = "Q" if len(registers) == 2 else "Q0"
        label, ink = ("After Tick", FOAM) if i else ("Now", MINT)
        center(c, f"{label}    {name} = {stored}", (x, top + (57 if large else 48)), 15, ink, True)
        for j, lamp in enumerate(lamps):
            pin = lamp.pins[0]
            value = reading.actual[game.level.outputs.index(pin)] if reading else "?"
            cx = x + (2 * j - len(lamps) + 1) * 52
            if value in "01":
                art = pixel_part(lamp, (value == "1",), 3 if large else 2)
                c.screen.blit(art, art.get_rect(center=(cx, y)))
            else:
                center(c, value, (cx, y), 20, GOLD, True)
            center(c, f"{pin} = {value}", (cx, top + (151 if large else 102)), 16, GOLD if value == "1" else WHITE)
    if not large:
        return
    if circuit.short:
        note = "Choose Check circuit to find the conflict. The stored bits stay put."
    elif paused:
        note = "Every D input needs a signal. A ? on the board means the value is unknown."
        if idle := circuit.idle_button(d):
            note = f"{idle[0]} has no power. " + game.power_note(idle[1], "+")
    elif circuit.bare_leds:
        note = "Check the lamp resistor before testing the output."
    elif not row.passed:
        pin, bit, target = row.first_difference(game.level.outputs)
        note = f"Your board shows {pin} = {bit}. The highlighted row asks for {pin} = {target}."
    elif (after := future.levels.get(d)) is not None and after != data:
        note = f"After Tick, feedback changes {d} to {after}. The practice chip keeps its input fixed."
    elif len(registers) == 2:
        note = "Read Q1 first, then Q0. One Tick on the board stores both D inputs together."
    else:
        note = f"The board keeps {q} at {game.bits[q]} until you press Tick there."
    wrap(c, note, (756, 628, 412, 53), 16, WHITE, 3)


def draw_mounted_gate(game, module, values, supply, x, y):
    """Keep the physical pin order and use the full-height case even on an outer row."""
    c = game.c
    rect = board.body(game, game.level.modules.index(module))
    rect.h = 40
    contacts = [board.point(game.pins[p]) for p in module.terminals]
    phase = None if c.reduced_motion else ((game.now - game.pin_started) % PERIOD) / PERIOD
    face = gate_frame(module, rect, contacts, values, supply, phase, inspect=True)
    face = pg.transform.scale_by(face, 2)
    dy = -1 if contacts[0][1] < rect.top else 1
    case = face.get_rect(center=(x, y - 15 * dy))
    c.screen.blit(face, case)
    edge = case.top if dy < 0 else case.bottom
    for pin, (cx, _) in zip(module.terminals, contacts, strict=True):
        px = case.x + 2 * (cx - rect.x)
        ink = TRACE[game.live.levels.get(pin)] if game.live else FOAM
        if pin == module.power and supply[0]:
            ink = "#ff9787"
        c.box((px - 2, min(edge, edge + 8 * dy), 4, 8), ink)
        center(c, pin, (px, edge + 18 * dy), 16, WHITE)


def draw_mounted_buttons(game, module, powered, x, y):
    """A lock shows the held position independently of the voltage at the terminal."""
    c = game.c
    bits = tuple(game.bits[p] for p in module.pins)
    sprite = pixel_part(module, bits, 4, powered=powered)
    c.screen.blit(sprite, sprite.get_rect(center=(x, y)))
    for i, (pin, bit) in enumerate(zip(module.pins, bits, strict=True)):
        px = x + 4 * button_offset(i, len(bits))
        if bit:
            draw_button_lock(c.screen, pg.Rect(px - 31, y - 32, 62, 64))
        center(c, f"{pin}   {bit * 5} V" if powered else f"{pin}   ?", (px, y + 50), 16, WHITE)


def draw_compact_part(game, module, page):
    """Fit the real chip, drivers and output below all eight or sixteen target rows."""
    c, circuit = game.c, game.circuit
    c.box((742, 574, 440, 116), DEEP, EDGE)
    c.box((998, 576, 182, 28), SEA)

    def reading(y, pin, bit, label):
        center(c, pin, (1019, y), 16)
        color = TRACE[bit] if bit is not None else GOLD
        c.box((1041, y - 10, 23, 21), color)
        center(c, bit if bit is not None else "?", (1052, y), 16, INK)
        center(c, label, (1120, y), 15)

    if module.is_button:
        powered = not circuit.short and module not in circuit.unpowered_buttons
        draw_mounted_buttons(game, module, powered, 870, 622)
        state = "Conflict" if circuit.short else f"{module.power}  {'5 V' if powered else 'off'}"
        center(c, f"B{page}   •   {state}", (1089, 590), 16, WHITE if powered else GOLD)
        for i, pin in enumerate(module.pins):
            y = 646 + (2 * i - len(module.pins) + 1) * 13
            bit = game.bits[pin]
            reading(y, pin, bit if powered else None, "Held" if bit else "Released")
        return

    values, supply = gate_values(game, module)
    draw_mounted_gate(game, module, values, supply, 870, 632)
    center(c, f"Board B{page}   •   {module.label}", (1089, 590), 16)
    for i, pin in enumerate(module.pins[:-1]):
        reading(618 + 26 * i, pin, values[i], source_caption(circuit, pin))
    if module.enable:
        bit = game.live.levels.get(module.enable) if game.live and not circuit.short else None
        label = "Enabled" if all(supply) else "No power" if not supply[0] else "Disabled"
        reading(644, module.enable, bit, label)
    out, bit = module.pins[-1], values[-1]
    if circuit.short:
        result = "Wiring conflict"
    elif module in circuit.gate_supply_faults:
        pin, rail = circuit.gate_supply_faults[module]
        result = f"{pin} needs " + ("red +" if rail == "+" else "blue −")
    elif bit is None:
        result = f"{out}   ?   No signal"
    else:
        result = f"{out}  =  {bit}     •     {bit * 5} V"
    c.box((998, 659, 182, 29), SEA)
    center(c, result, (1089, 673), 16, TRACE[bit] if bit is not None else GOLD)


def draw_board_view(game):
    """Keep the mounted signals visible while the independent practice part changes."""
    c, module = game.c, game.sheet_module
    if not has_board_view(game, module):
        return
    if module.is_controller:
        draw_nano_result(game, module)
        return
    if module.label == "D flip-flop":
        draw_memory_result(game, module)
        return
    page = game.pins[module.pins[0]][1] + 1
    if len(game.level.table) > 4:
        draw_compact_part(game, module, page)
        return
    c.box((742, 451, 440, 237), DEEP, EDGE)
    c.box((744, 453, 436, 49), SEA)
    c.text(f"Your board    •    B{page}", 758, 469, 17, WHITE)
    setup = practice_setup(game, module)
    if setup is None:
        center(c, "Check wiring", (1082, 478), 16, GOLD)
    elif setup == (game.pin_setting, game.pin_enabled):
        label = "Inputs copied" if setup[1] else "Disabled" if module.enable else "No power"
        center(c, label, (1082, 478), 16, FOAM if setup[1] else GOLD)
    else:
        c.button((995, 460, 171, 35), "Copy to practice", partial(game.select_pin_demo, module), MINT, INK)
    if module.is_button:
        powered = bool(setup and setup[1])
        draw_mounted_buttons(game, module, powered, 962, 556)
        note = "Shift-click on the board to hold or release a button. A gold lock means held."
        if not powered:
            note = "Check the wiring conflict." if game.circuit.short else game.power_note(module.power, "+")
    else:
        values, supply = gate_values(game, module)
        draw_mounted_gate(game, module, values, supply, 962, 565)
        note = gate_readout(game, module, values, supply)
    wrap(c, note, (758, 634, 408, 46), 16, WHITE, 3)
