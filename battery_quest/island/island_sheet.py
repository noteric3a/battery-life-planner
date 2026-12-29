"""Compare a mounted logic part with an isolated copy on the Mini datasheet."""

import pygame as pg

from battery_quest.common.board_text import show
from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.island import island_board as board
from battery_quest.island.bit_trace import Step
from battery_quest.island.gate_display import PERIOD, RULES, TRACE, gate_frame, gate_values, source_caption
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, center, wrap
from battery_quest.island.island_nano import NANO_NAMES
from battery_quest.island.island_parts import ordered_lamps, pixel_part
from battery_quest.island.island_pinout import PAPER, PRINT, RUBY, RULE, TINT, trainer_pins


FULL_REFERENCE = pg.Rect(760, 43, 254, 48)
PART_PRACTICE = pg.Rect(541, 34, 221, 45)


def set_enable(game, module, level):
    """Apply one active-low enable level to the selected practice chip."""
    if game.sheet_module is module:
        game.pin_enable_level = level
        game.pin_enabled = level == 0
        game.pin_started = game.now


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


def next_inputs(game, module, count):
    """Cycle the selected practice inputs even when their supply is disconnected."""
    if game.sheet_module is module:
        game.pin_setting = (game.pin_setting + 1) % (1 << count)
        game.pin_started = game.now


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
    elif module.enable:
        set_enable(game, module, None if game.pin_enabled else 0)
        return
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
    """Start with known inputs in pin order. An unresolved Enable starts practice off."""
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


def gate_copy_setup(game, module):
    """Only offer a direct match when every control has a real level to copy."""
    setup = practice_setup(game, module)
    if setup and module.enable and (not game.live or game.live.levels.get(module.enable) is None):
        return None
    return setup


def gate_readout(game, module, values, supply):
    """Explain a missing source, an open enable or the actual voltage leaving a gate."""
    if game.circuit.short:
        return "Use Check circuit to find where the signals meet."
    if module in game.circuit.gate_supply_faults:
        pin, rail = game.circuit.gate_supply_faults[module]
        if game.circuit.wrong_feed(pin, rail):
            return f"Check the source already connected to {pin}."
        if module.enable:
            return f"Check {pin}. NOT needs 5 V."
        return f"Check {pin}. The gate needs both 5 V and 0 V."
    out = module.pins[-1]
    if module.enable and not supply[1]:
        if button := game.circuit.idle_button(module.enable):
            return f"Button {button[0]} needs power to send a signal to {module.enable}."
        return f"Enable ({module.enable}) turns NOT on at 0 and off at 1."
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
    if not all(supply):
        return f"D4 (E) has no output. {game.power_note(*circuit.controller_fault)}"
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


def memory_forecast(game):
    """Use one real row for all D pins. Never substitute targets for missing signals."""
    if game.circuit.short:
        return None, "Wiring conflict"
    pending = game.next_memory
    if not pending:
        return None, f"No signal at {game.missing_data}"
    return game.row_for({**game.bits, **pending}), ""


def draw_memory_result(game, module, top):
    """Read both real registers from one clock edge, independent of practice."""
    c, circuit = game.c, game.circuit
    d, q = module.pins
    row = None if circuit.short else game.live
    future, paused = memory_forecast(game)
    data = row.levels.get(d) if row else None
    driver = circuit.signal_source(circuit.nodes[d]) if row else None
    feed = f"{driver} to {d}" if driver else d
    page = game.pins[d][1] + 1
    c.box((742, top, 440, 744 - top), DEEP, EDGE)
    c.box((744, top + 2, 436, 43), MINT)
    center(c, f"Your board B{page}", (867, top + 23), 17, INK, True)
    center(c, f"{feed} = {data if data is not None else '?'}", (1082, top + 23), 23, INK)

    lamps = ordered_lamps(game.level)
    registers = [p for p in game.level.inputs.split() if p.startswith("Q")]
    lamp_top, lamp_bottom = top + 120, 645
    y = (lamp_top + lamp_bottom) // 2
    scale = 4 if len(lamps) == 1 and lamp_bottom - lamp_top >= 72 else 3
    if not paused:
        pg.draw.polygon(c.screen, GOLD, ((955, y - 12), (971, y), (955, y + 12)))
    after_tick = "After board Tick" if game.part_reference == "part" else "After Tick"
    for i, (reading, bits) in enumerate(((row, game.bits), (future, game.next_memory))):
        x = 853 + i * 218
        if i and paused:
            center(c, "Tick paused", (x, top + 81), 23, GOLD)
            if circuit.short:
                center(c, paused, (x, top + 120), 21, WHITE)
            else:
                center(c, "No signal at", (x, top + 119), 22, WHITE)
                center(c, game.missing_data, (x, top + 151), 23, WHITE)
            continue
        center(c, after_tick if i else "Now", (x, top + 68), 23, FOAM if i else MINT)
        for j, name in enumerate(registers):
            cx = x + (2 * j - len(registers) + 1) * 51
            center(c, f"{name}={bits[name]}", (cx, top + 103), 24, GOLD if name == q else WHITE)
        for j, lamp in enumerate(lamps):
            pin = lamp.pins[0]
            value = reading.actual[game.level.outputs.index(pin)] if reading else "?"
            cx = x + (2 * j - len(lamps) + 1) * 51
            if value in "01":
                art = pixel_part(lamp, (value == "1",), scale)
                c.screen.blit(art, art.get_rect(center=(cx, y)))
            else:
                center(c, value, (cx, y), 23, GOLD, True)
            center(c, f"{pin}={value}", (cx, 658), 22, GOLD if value == "1" else WHITE)

    if circuit.short:
        note = "Use Check circuit to find the conflict. The stored bits stay put."
    elif paused:
        note = "Every D pin needs a signal before the board can save."
        if idle := circuit.idle_button(d):
            note = f"{idle[0]} has no power. " + game.power_note(idle[1], "+")
    elif circuit.bare_leds:
        note = "Check the lamp resistor before testing the output."
    elif not row.passed:
        pin, bit, target = row.first_difference(game.level.outputs)
        note = f"Your board shows {pin} = {bit}. The highlighted row asks for {target}."
    elif (after := future.levels.get(d)) is not None and after != data:
        note = f"After a board Tick, {d} changes to {after}. Practice keeps its input."
    elif len(registers) == 2:
        note = f"On the board, {q} copies {d}. Both chips save on the same Tick."
    else:
        note = f"On your board, {q} stays at {game.bits[q]} while you practice."
    c.box((744, 680, 436, 62), SEA)
    wrap(c, note, (755, 685, 414, 56), 21, WHITE, 2)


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


def draw_gate_key(c, module, top):
    """Match the trainer's numbered pins to the names printed on this board."""
    roles = {"Power": "+5 V", "Ground": "0 V", "Enable": "0 = on", "Input": "In", "Output": "Out"}
    pins = trainer_pins(module)
    feeds = tuple(pin for pin in pins if pin.kind in ("Power", "Ground", "Enable"))
    signals = tuple(pin for pin in pins if pin.kind in ("Input", "Output"))
    c.box((742, top, 440, 108), PAPER, RULE)
    c.box((742, top, 440, 28), PRINT)
    for x, group in ((742, feeds), (962, signals)):
        columns = ((x + 4, 85), (x + 91, 51), (x + 145, 71))
        for (left, width), label in zip(columns, ("Pin", "Board", "Role"), strict=True):
            show(c, (left, top + 1, width, 26), label, WHITE, 21, centered=True)
        for i, pin in enumerate(group):
            y = top + 28 + i * 78 // len(group)
            height = top + 28 + (i + 1) * 78 // len(group) - y
            if i % 2 == 0:
                c.box((x + 1, y, 218, height), TINT)
            color = RUBY if pin.kind == "Power" else "#205383" if pin.kind in ("Ground", "Enable") else PRINT
            for (left, width), label in zip(columns, (f"{pin.number} {pin.name}", pin.board, roles[pin.kind]), strict=True):
                show(c, (left, y, width, height), label, color, 22, centered=True)
    c.box((961, top + 28, 2, 78), RULE)


def open_pin(circuit, pin):
    """A connected but unpowered source can also leave Enable without a level."""
    return circuit.pin_counts[circuit.nodes[pin]] == 1


def _gate_board_status(circuit, module, values, enable):
    """Describe the actual limiting condition in the live panel's header."""
    if circuit.short:
        return "Wiring conflict"
    if module in circuit.gate_supply_faults:
        pin, rail = circuit.gate_supply_faults[module]
        if circuit.wrong_feed(pin, rail):
            return f"Wrong feed at {pin}"
        return f"No {'5' if rail == '+' else '0'} V at {pin}"
    if module.enable and enable is None:
        return f"{module.enable} open" if open_pin(circuit, module.enable) else f"No signal at {module.enable}"
    if module.enable and enable == 1:
        return "NOT disabled"
    for pin, value in zip(module.pins[:-1], values[:-1], strict=True):
        if value is None:
            return f"No signal at {pin}"
    return "No output signal" if values[-1] is None else ""


def draw_board_view(game, module, start):
    """Keep the real chip readings separate from the controls on its practice copy."""
    c = game.c
    panel = pg.Rect(742, start, 440, 746 - start)
    if not has_board_view(game, module):
        c.box(panel, TINT, RULE)
        c.box((744, start + 2, 436, 34), PAPER)
        show(c, (754, start + 2, 416, 34), "Practice only", PRINT, 26, centered=True)
        note = ("The highlighted row follows the lesson." if game.sheet_return == "lesson"
                else "Place this gate to see its board readings here.")
        show(c, (754, start + 56, 416, 32), "Try your own inputs on the left.", PRINT, 24, centered=True)
        show(c, (754, start + 90, 416, 33), note, PRINT, 22, centered=True)
        return

    circuit = game.circuit
    page = game.pins[module.pins[0]][1] + 1
    values, supply = gate_values(game, module)
    if circuit.short:
        values = (None,) * len(values)
    enable = game.live.levels.get(module.enable) if module.enable and game.live and not circuit.short else None
    issue = _gate_board_status(circuit, module, values, enable)
    c.box(panel, DEEP, EDGE)
    c.box((744, start + 2, 436, 34), SEA)
    title = f"Board B{page}  ·  {module.op}"
    show(c, (752, start + 2, 172 if issue else 420, 34), title, FOAM, 25, centered=True)
    if issue:
        show(c, (934, start + 2, 237, 34), issue, GOLD, 23, centered=True)

    draw_mounted_gate(game, module, values, supply, 865, start + 91)
    rows = [(pin, value, source_caption(circuit, pin))
            for pin, value in zip(module.pins[:-1], values[:-1], strict=True)]
    if module.enable:
        if circuit.short or not supply[0]:
            state = "Conflict" if circuit.short else "No power"
        elif enable is None:
            state = "Open" if open_pin(circuit, module.enable) else source_caption(circuit, module.enable)
        else:
            state = "Disabled" if enable else "Enabled"
        rows.append((module.enable, enable, state))
    output = values[-1]
    rows.append((module.pins[-1], output, "No signal" if output is None else f"Out {output * 5} V"))
    for i, (pin, value, label) in enumerate(rows):
        y = start + 48 + 33 * i
        color = TRACE[value]
        if i == len(rows) - 1:
            c.box((986, y - 2, 191, 30), SEA)
        show(c, (987, y, 49, 26), pin, WHITE, 23, centered=True)
        c.box((1040, y, 28, 26), color)
        center(c, "?" if value is None else value, (1054, y + 13), 22, INK)
        show(c, (1074, y, 100, 26), label, WHITE, 22, centered=True)

    if panel.h >= 198:
        c.box((744, start + 151, 436, panel.h - 153), SEA)
        show(c, (753, start + 153, 418, panel.h - 157), gate_readout(game, module, values, supply),
             WHITE, 23, rows=3, centered=True)
