"""Reusable parts and live inputs for the Signal Island sandbox."""

from functools import partial

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, MINT, MUTED, RED, TILE, WHITE
from battery_quest.common.menu_motion import ease
from battery_quest.common.part_tiles import part_tile, pause_mark, placed_tick
from battery_quest.island import island_board as board
from battery_quest.island import switch_control
from battery_quest.island.gate_display import TRACE, button_change_warning, gate_values
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, wrap
from battery_quest.island.island_branches import draw_lamp_links, series_links
from battery_quest.island.island_check import flow_action
from battery_quest.island.island_circuit import rail_name
from battery_quest.island.island_editor import local_pin
from battery_quest.island.island_parts import ENABLED, button_control, pixel_part
from battery_quest.sandbox import live_gate, live_lamp, part_examples, pin_guide, sandbox_guide, supply_guide, truth_gate
from battery_quest.sandbox.sandbox_circuit import BUTTONS, CATALOG, Caution, next_id

# Lamps beside current limiters, then signal sources and their gates.
ROWS = (
    ("red", "r220"),
    ("green", "r330"),
    ("blue", "r680"),
    ("switch", "r1000"),
    ("button",),
    ("not", "and"),
    ("or", "xor"),
    ("nand", "nor"),
)
DATASHEETS = pg.Rect(1124, 22, 124, 32)
TRUTH = pg.Rect(1072, 561, 176, 31)
TRUTH_ROWS = 16
TRUTH_COLS = 6
RUN = pg.Rect(940, 714, 322, 54)
PROBE_LED = pg.Rect(954, 649, 294, 35)
PROBE_WITH_INPUTS = pg.Rect(954, 502, 294, 34)
PROBE_PARTS = (pg.Rect(954, 502, 144, 34), pg.Rect(1104, 502, 144, 34))
PICK_RESISTOR = pg.Rect(954, 645, 294, 39)
NOTES = {
    "red": "Current enters A and leaves K. Put a resistor in series to protect the LED.",
    "green": "Give each LED its own series resistor when wiring parallel branches.",
    "blue": "A blue LED needs more voltage than a red one. Try it with a 330 Ω resistor.",
    "r220": "A 220 Ω resistor limits current. Either end can face the positive rail.",
    "r330": "Try this in series with an LED. It can go before or after the LED.",
    "r680": "Two 680 Ω resistors in parallel have a combined resistance of 340 Ω.",
    "r1000": "1 kΩ means 1,000 ohms. Resistors in series add together.",
    "switch": "A closed switch joins its two pins. Click it on the board to open the path.",
    "button": "Wire the button’s + pin to the top red rail. Shift-click its face to hold or release it.",
    "not": "Power P+ from red + and wire EN to blue −. A green NOT gate flips 0 to 1 and 1 to 0.",
    "and": "AND outputs 1 only when both of its inputs are 1.",
    "or": "OR outputs 1 when either or both inputs are 1.",
    "xor": "XOR outputs 1 when its two inputs differ. Two ones give 0.",
    "nand": "NAND flips AND. It outputs 0 only when both inputs are 1.",
    "nor": "NOR flips OR. It outputs 1 only when both inputs are 0.",
}


def card(key):
    """Return the part's hit box, spanning both columns for a single-item row."""
    for i, row in enumerate(ROWS):
        if key in row:
            y = 81 + i * 42 + (25 if i >= 5 else 0)
            return pg.Rect(954 + row.index(key) * 150, y, 294 if len(row) == 1 else 144, 37)
    raise KeyError(key)


_CARDS = {key: card(key) for key in CATALOG}


def card_key(pos):
    """Use the same two-column layout for hover, keyboard and right-click."""
    return next((key for key, rect in _CARDS.items() if rect.collidepoint(pos)), None)


def library_choice(g, key):
    """Find an exact match during wiring. An ordinary click can still add or swap."""
    rect = card(key)
    held = g.placement_paused
    copies = tuple(i for i, part in enumerate(g.keys) if part == key)
    target = board.next_copy(g, copies) if g.can_frame else None
    full = next_id(g.keys, g.ids, key) is None
    if held or full:
        if target is not None:
            return board.CardChoice(rect, "Find", board.destination(g, copies, target, "Find"), target)
        if held:
            note = "Finish the wire first." if g.start else "Place the probe first."
        else:
            note = "Part limit reached. Remove a part first."
        return board.CardChoice(rect, "Paused", note)
    if target is not None:
        return board.CardChoice(rect, "Place", board.destination(g, copies, target, "F zoom"), target)
    return board.CardChoice(rect, "Place", "")


def button_rect(i):
    """Locate the indexed input control below the parts library."""
    return pg.Rect(954 + i * 75, 602, 69, 35)


def measured_enable(g):
    """A grounded reading on EN can show which button changes it, including a spare hole."""
    if not g.tips or len(g.tips) != 2 or not g.circuit.enable_buttons:
        return None
    red, black = g.tips
    if g.circuit.net(black) != g.circuit.nodes["-"]:
        return None
    contact = local_pin(g.pins, red)
    for gate in g.circuit.blocks:
        output = gate.pins[-1]
        if contact == gate.enable and output in g.circuit.enable_buttons:
            return output, g.circuit.enable_buttons[output]


def inverter_note(g, gate):
    """Keep the case light, the output bit and a separate lamp fault distinct."""
    values, (power, enabled) = gate_values(g, gate)
    pin, output = gate.pins
    circuit = g.circuit
    if not power:
        return "Power NOT", circuit.supply_step(gate.power, "+")
    if not enabled:
        source = circuit.signal_source(circuit.nodes[gate.enable])
        if (hold := circuit.held_enable) and hold.output == output:
            return "NOT is off", f"{hold.source} sends 1 to EN. {hold.advice}"
        if source and gate.enable not in g.live.levels:
            if missing := circuit.floating_input:
                return "Waiting for EN", f"{source} has no signal to send to EN. Check the input at {missing}."
            return "Waiting for EN", f"{source} has no signal to send to EN. Run circuit to check the wiring."
        if source == "+":
            return "NOT is off", f"Red + holds {gate.enable} (EN) high. Choose Run circuit to find the wire to move."
        if button := circuit.idle_button(gate.enable):
            return "No signal at EN", circuit.supply_step(button[1], "+")
        if source:
            return "NOT is off", f"{source} controls EN. It must send 0 for the case to glow green and {output} to work."
        return "Enable NOT", f"{circuit.supply_step(gate.enable, '-')} A button sending 0 can also enable NOT."

    # Put live digits beside the heading, outside the four-pad case.
    for x, label, bit in zip((1104, 1174), ("IN", "OUT"), values, strict=True):
        g.c.box((x, 454, 66, 23), DEEP, TRACE[bit])
        center(g.c, f"{label}  {bit if bit is not None else '?'}", (x + 33, 465), 15, TRACE[bit])
    if values[0] is None:
        note = f"Green means enabled. Send a signal to {pin} (IN) to see it flip at {output}."
    elif gap := circuit.open_gate_path(g.live):
        note = f"{output} sends {values[1]}, but the lamp path is open at {gap[1]}. The resistor is already in place."
    elif button := circuit.enable_buttons.get(output):
        note = button_change_warning(g, button) or (
            f"{button} sends 0 to EN. The gate stays green even when {output} is 0. Click {button} to turn it off."
        )
    elif source := circuit.enable_sources.get(output):
        note = f"{source} sends 0 to EN. The case stays green even when {output} is 0."
    else:
        source = circuit.signal_source(circuit.nodes[pin])
        if source in g.bits:
            note = button_change_warning(g, source) or f"Green means enabled, even at 0. Click {source} to flip {output}."
        else:
            note = f"Green means enabled, even at 0. {output} flips the bit at {pin}."
    return "NOT enabled", note


def draw_library(g, probe_issue=None, lead=None, output_hint=None):
    """Render draggable components, input controls and the run or skip action."""
    c = g.c
    playing = g.mode != "flow"
    focus = (card_key(g.pointer) or g.pending) if playing else None
    # Let the diagram open beneath the last card without moving any part or button.
    compact = g.can_try_example and not focus
    c.box((940, 16, 322, 432 if compact else 527), SEA, EDGE)
    c.text("Parts library", 954, 28, 15, MINT, True)
    if playing:
        c.button(DATASHEETS, "Datasheets", g.open_sheet, FOAM, INK)
    else:
        center(c, f"{len(g.keys)} placed", (1204, 38), 15, FOAM)
    choice = g.part_choice(g.pointer) if playing else None
    instruction = "" if playing else "Wiring paused during playback."
    if choice and choice.note:
        instruction = choice.note
    elif playing and g.placement_paused:
        instruction = board.search_prompt(g)
    c.text(instruction, 954, 58, 15, FOAM, width=294)
    c.text("Logic gates", 954, 291, 15, FOAM)
    c.box((1048, 301, 107 if playing else 200, 1), EDGE)
    if playing:
        center(c, f"{len(g.circuit.blocks)} placed", (1204, 301), 15, FOAM)
    for key, part in CATALOG.items():
        rect = card(key)
        selected = playing and key == g.pending
        hover = playing and rect.collidepoint(g.pointer)
        full = next_id(g.keys, g.ids, key) is None
        paused = (full or g.placement_paused) and (not g.can_frame or key not in g.keys)
        lift = part_tile(c, rect, 57, active=selected or hover, full=full, paused=paused)
        image = pixel_part(part)
        c.screen.blit(image, image.get_rect(center=(rect.x + 30, rect.centery + lift)))
        label = {"switch": "Switch", "r1000": "1 kΩ", "button": "Button"}.get(key, part.label)
        c.text(label, rect.x + 60, rect.y + 9, 14, MUTED if full else WHITE, width=81)
        if key == "button":
            c.text(f"{len(g.bits)} / {len(BUTTONS)} placed", 1140, rect.y + 9, 14, FOAM)
        if paused:
            pause_mark(c, rect)
        elif full:
            placed_tick(c, rect)
        if playing:
            c.targets.append((rect, partial(g.add_part, key)))

    if not compact:
        c.box((954, 448, 294, 1), EDGE)
    warning = playing and g.alert and g.indication
    lamp = g.circuit.first_lamp if playing else None
    links = drops = None
    if lamp and g.moving is None:
        trial = g.wiring_circuit
        hover, _ = board.target_at(g, g.pointer)
        links = series_links(trial, trial.lamp_layouts, g.start, hover)
        if links and all(links.joined) and not g.moving_wire and g.is_lit(lamp.pins[0]):
            pairs = tuple((a[1], b[0]) for a, b in zip(links.pairs, links.pairs[1:]))
            v = g.live.voltages
            nodes = g.circuit.nodes
            drops = tuple(v[nodes[a]] - v[nodes[b]] for a, b in pairs)
    hint = None if warning else g.circuit.led_hint
    unpowered = g.circuit.unpowered_buttons
    power_fault = unpowered and g.circuit.fault_hole == g.pins[unpowered[0].power]
    gate_fault = any(g.circuit.fault_hole == g.pins[pin] for pin, _ in g.circuit.gate_supply_faults.values())
    has_inputs = bool(g.bits) or "switch" in g.keys
    assist = playing and hint and g.indication and g.tips is None
    enable_focus = None
    diagram = None
    lights = None
    clue = None
    roles = g.circuit.inverter_controls()
    enable_tip = measured_enable(g)
    disabled = probe_issue.enable if probe_issue else g.circuit.disabled_by_button if g.tips is None else None
    if enable_tip and enable_tip[0] in g.circuit.disabled:
        disabled = enable_tip
    if not playing:
        title, note = "Following the wires", "Gold follows current and logic 1. Cyan on a gate means 0."
    elif focus:
        status = None
        if next_id(g.keys, g.ids, focus) is None:
            if choice and choice.action == "Find":
                status = "Already placed · Click to find" if focus == "switch" else "All placed · Click to find"
            else:
                status = "Already placed" if focus == "switch" else "Part limit reached"
        part_examples.draw(c, focus, status=status)
    elif g.rail_move and (g.wire_marker or g.moving_wire):
        output_hint = None
        end, target = g.rail_move
        title = "Move the supply end"
        if g.wire_marker:
            note = "Choose the green Move button below the board. The other end stays connected."
        elif g.start == end:
            note = "The wrong rail is still attached. Press X to move the other end of the wire."
        else:
            note = f"Press J to aim at {rail_name(target)}. Enter moves the wire. Esc keeps the old connection."
    elif output_hint:
        sandbox_guide.draw_output_conflict(c, output_hint, warning, g.wire_marker, g.tips is not None)
    elif (g.moving_wire and not warning and g.circuit.wired_output_conflict
          and not g.wiring_circuit.wired_output_conflict):
        title = "One end stays put"
        note = "Choose a new spot for the loose end. Esc keeps the original wire."
    elif clue := pin_guide.read(g):
        pin_guide.draw(c, g.pins, clue)
    elif lead:
        supply_guide.draw_card(c, lead)
    elif power_fault:
        title, note = "Power the button", g.circuit.error
    elif gate_fault:
        title, note = "Power the gate", g.circuit.error
    elif lamp and g.circuit.bare_leds and not g.moving_wire:
        title = "Protect the LED"
        if g.wire_marker:
            note = "Choose Remove wire. Fit a resistor in the gap. The other LED leg stays connected."
        elif warning:
            note = "Disconnect one LED leg from its rail before adding a resistor in the gap."
        else:
            note = "Both legs go straight to the rails. Choose Run circuit to find a wire to lift."
    elif warning and not g.wire_marker and (target := g.circuit.supply_target(g.marked_hole)):
        title = "Find the supply"
        note = f"Start at the marked pin. Look for the gold {g.circuit.rail_label(target)} label on {rail_name(target)}."
    elif warning:
        title = "Wiring check"
        if g.wire_marker and g.tips is not None:
            note = "Choose Remove wire below the board. Your probes stay in place for the next reading."
        else:
            note = "Trace the marked connection. Right-click a wire to remove it, then try the circuit again."
    elif assist:
        title = "Check the voltage"
        red, black = hint.anode, hint.cathode
        if g.pages > 1:
            red += f" (B{g.pins[hint.anode][1] + 1})"
            black += f" (B{g.pins[hint.cathode][1] + 1})"
        note = f"Red on {red}, black on {black}."
        if has_inputs:
            c.button(PROBE_WITH_INPUTS, "Place both probes", partial(g.probe_led, hint), FOAM, INK)
    elif (drops and g.meter_keys_available and g.moving_tip is None and not g.alert
          and (g.tips is None or (len(g.tips) == 2 and not probe_issue))):
        title, note = "Lamp is on", "Compare the two voltage drops."
        for rect, pair in zip(PROBE_PARTS, pairs, strict=True):
            label = "Probe LED" if pair == lamp.pins else "Probe resistor"
            contacts = [g.pins[p] for p in pair]
            active = g.tips == contacts
            if g.tips == contacts[::-1]:
                title, note = "Tips reversed", "Press S to see the positive drop."
            c.button(rect, label, partial(g.probe_pair, g.circuit, pair), MINT if active else FOAM, INK)
    elif g.moving_tip is not None:
        color, fixed = ("red", "black") if g.moving_tip == 0 else ("black", "red")
        title = f"Move {color}"
        note = (
            f"Click a new hole. The {fixed} probe stays put. Press Esc to keep both probes where they are."
        )
    elif probe_issue and probe_issue.move:
        control = probe_issue.move
        title = "Floating probe"
        if control == "Clear tips":
            note = "Choose Clear tips. On board 1, try red on the top + rail and black on the top − rail."
        else:
            fixed = "black" if control == "Move red" else "red"
            note = f"Choose {control}. Touch a connected strip. The {fixed} probe stays where it is."
    elif probe_issue and probe_issue.gate:
        gate = probe_issue.gate
        if gate.enable:
            title, note = inverter_note(g, gate)
            if (hold := g.circuit.held_enable) and hold.output == gate.pins[-1]:
                enable_focus = hold.button
        else:
            title = f"No signal at {gate.pins[-1]}"
            missing = [pin for pin in gate.pins[:-1] if pin not in g.live.levels]
            note = f"Check the input at {' and '.join(missing)}." if missing else "Check the gate wiring."
            note += " Run circuit points to the first fault."
    elif not enable_tip and (diagram := live_gate.read(g)):
        if diagram.bit is None:
            enable_focus = diagram.inputs[1].source
    elif disabled:
        output, enable_focus = disabled
        title = "NOT is off"
        note = f"{enable_focus} sends 1 to EN. The gate goes dark and stops sending a signal at {output}."
        if probe_issue and probe_issue.downstream:
            note = f"{enable_focus} holds {output} off. {probe_issue.downstream} floats because it gets no input."
        elif probe_issue:
            note = f"{enable_focus} sends 1 to EN. FLOAT means the gate has stopped sending a signal at {output}."
    elif enable_tip:
        output, button = enable_tip
        title = "NOT enabled"
        note = button_change_warning(g, button) or (
            f"{button} sends 0 to EN. The gate glows green. Click {button} to switch it off and release {output}."
        )
    elif hold := g.circuit.held_enable:
        title, note = "NOT is off", g.circuit.error
        enable_focus = hold.button
    elif hint:
        title, note = "Why is it dark?", hint.reason
    elif g.tips is not None:
        title = "Probe voltage"
        note = "Each tip reads from ground. The meter shows red minus black. S swaps the two tips."
        if gate := g.circuit.measured_gate(g.tips):
            values = g.live.levels
            output = gate.pins[-1]
            if gate.enable:
                title = "NOT enabled"
                note = f"EN is 0, so the gate glows green. IN is {values[gate.pins[0]]} and OUT is {values[output]}."
                if roles:
                    data, enable = roles
                    if values[output]:
                        note = f"{data} sends 0 to IN. NOT flips it to 1. Click {data} to see OUT drop to 0 V."
                    else:
                        note = f"OUT is 0 V. Green means enabled. Click {enable} to turn NOT off and compare."
            else:
                title = f"{gate.op} output"
                a, b = gate.pins[:-1]
                note = f"{a} is {values[a]} and {b} is {values[b]}. {output} sends {values[output]}. Try another input."
        elif divider := g.circuit.measured_divider(g.tips):
            upper, lower = divider
            if upper.ohms == lower.ohms:
                title = "Change the split"
                replacement = 680 if upper.ohms != 680 else 220
                note = f"Drop a {replacement} Ω resistor on {upper.pins[0]}. The probes stay in place. Will the voltage rise or fall?"
            else:
                title = "Voltage divider"
                larger = upper if upper.ohms > lower.ohms else lower
                side = "below" if larger is upper else "above"
                note = f"{larger.pins[0]} has more resistance, so it takes more of the 5 V. The midpoint sits {side} half."
    elif g.circuit.short and not g.input_pause:
        title, note = "Check the wires", g.circuit.short
    elif len(g.keys) > 2 and all(CATALOG[key].ohms for key in g.keys):
        title = "Compare voltages"
        note = "Try Probe V across a resistor. When both ends are at the same voltage, no current flows through it."
    elif g.keys and all(CATALOG[key].ohms for key in g.keys):
        title = "Try a divider"
        note = "Join two resistors in series across the rails. Use Probe V to compare their midpoint with ground."
    elif (len(g.circuit.blocks) == 1 and g.circuit.blocks[0].enable
          and not g.circuit.short and not g.circuit.bare_leds):
        title, note = inverter_note(g, g.circuit.blocks[0])
    elif g.circuit.enable_buttons and not g.circuit.error:
        output, source = next(iter(g.circuit.enable_buttons.items()))
        title = "NOT enabled"
        note = button_change_warning(g, source) or (
            f"{source} sends 0 to EN. The gate stays green even when {output} is 0. Click {source} to turn it off."
        )
    elif g.circuit.enable_sources:
        gate = next(m for m in g.circuit.blocks if m.pins[-1] in g.circuit.enable_sources)
        title, note = inverter_note(g, gate)
    elif "not" in g.keys:
        title = "Enable NOT"
        note = "P+ powers NOT. A low signal (0 V) on EN enables the gate. OUT flips IN."
    elif any(CATALOG[k].op for k in g.keys):
        title = "Gate pins"
        note = "Power each gate from the red and blue rails. X and Y control the result at O."
    elif not lamp and g.circuit.error and not g.input_pause:
        title, note = "Check the wiring", g.circuit.error
    elif not lamp and g.indication and not g.alert and not g.input_pause and (gap := g.circuit.open_led_end()):
        title, note = f"Check {gap[0]}", "Follow the marked contact. Where does this path stop?"
    elif lights := live_lamp.read(g):
        if isinstance(lights, Caution):
            pin_guide.draw(c, g.pins, lights)
        else:
            live_lamp.draw(c, lights)
    elif "switch" in g.keys:
        title = "Switch open" if g.switch_open else "Switch closed"
        note = g.switch_pause or ("The gap between S1 and S2 breaks this path." if g.switch_open
                                  else "The switch joins S1 and S2. Open it to break this path.")
    elif links:
        if links.conflict:
            title, note = "Check the gap", "Those contacts belong to different links. Try both ends of one gap below."
        elif all(links.joined):
            title, note = "Lamp is on", "The resistor limits the current. Press M and touch both LED pins to measure the voltage."
        else:
            title = "Complete the loop"
            note = "Match the labels below. Each wire closes one gap. The resistor can go on either side."
    elif lamp and g.circuit.error:
        title, note = "Check the lamp", g.circuit.error
    elif lamp and len(g.keys) == 1:
        a, k = lamp.pins
        title = "Add a resistor"
        note = f"Current enters {a} and leaves {k}. Drag a 330 Ω resistor to a free spot on the board."
    elif g.input_pause and g.bits:
        title, note = "Editing the board", g.input_pause
    else:
        title = note = ""
    if diagram:
        live_gate.draw(c, diagram)
    elif not focus and not clue and not lights and not lead and not output_hint and title:
        c.text(title, 954, 456, 15, ENABLED if title == "NOT enabled" else SUN, True)
        wrap(c, note, (954, 480, 294, 59), 15, WHITE, 2)

    # A released gate can have a voltage even when turning it back on would put
    # an unprotected LED directly across the supplies. Leave the button usable.
    unsafe_enable = (enable_focus and any(g.circuit.enable_buttons.get(p) == enable_focus for p in g.circuit.disabled)
                     and enable_focus not in g.circuit.probe_enable_trials)
    if unsafe_enable:
        enable_focus = None
    experiment = g.circuit.divider_experiment() if playing else None
    series = playing and hint and hint.count > 1
    starter = (lamp and len(g.keys) == 1 and not g.circuit.error and not warning
               and g.tips is None and g.meter_keys_available)
    if series:
        experiment = "Add the voltage drops of all LEDs in the path. The middle pins have no fixed voltage while the lights are off."
    heading = "Live inputs"
    if not has_inputs:
        if starter:
            heading = "First lamp"
        elif assist:
            heading = "Measure this path"
        elif series:
            heading = "LEDs in series"
        elif experiment:
            heading = "Try an LED"
    show_inputs = bool(links or has_inputs or starter or assist or series or experiment)
    if show_inputs:
        c.box((940, 554, 322, 145), SEA, EDGE)
    if show_inputs and not links:
        c.text(heading, 954, 568, 15, MINT, True)
    if playing and g.truth_inputs:
        label = "Truth table [T]" if g.input_keys_available else "Truth table"
        c.button(TRUTH, label, g.show_truth_table, FOAM, INK)
    if links:
        resistor = next(m for m in g.level.modules if m.ohms)
        draw_lamp_links(g, links, lamp, resistor, "Lamp path", 569, drops=drops)
    elif starter:
        wrap(c, "Put a resistor between the LED and either supply rail.", (954, 597, 294, 43), 15, WHITE, 2)
        c.button(PICK_RESISTOR, "Choose 330 Ω", partial(g.add_part, "r330"), FOAM, INK)
    elif assist and not has_inputs:
        c.text("Attach both probes in one click.", 954, 605, 16, MUTED)
        c.button(PROBE_LED, f"Probe {hint.anode} to {hint.cathode}", partial(g.probe_led, hint), FOAM, INK)
    elif not has_inputs:
        if experiment:
            wrap(c, experiment, (954, 601, 294, 86), 16, MUTED, 4)
    else:
        keys = () if c.wire_keys else g.numbered_buttons
        if roles:
            c.box((1112, 604, 1, 56), EDGE)
            for j, (pin, role) in enumerate(roles.items()):
                y = 604 + 30 * j
                c.text(pin, 1130, y, 16, MINT, True)
                c.text("Input" if role == "IN" else "Enable", 1160, y, 16, WHITE)
        for i, (pin, value) in enumerate(g.bits.items()):
            key = i + 1 if pin in keys and c.inline_input_keys else None
            label, bg, ink, lamp = button_control(g.circuit, pin, value, key, g.input_pause)
            rect = button_rect(i)
            if playing:
                c.button(rect, label, partial(g.toggle, pin), bg, ink, picture=lamp, age=g.motion.input_age(g, pin))
                if pin in keys:
                    cap = pg.Rect(rect.centerx - 13, 645, 26, 22)
                    c.box(cap, DEEP, GOLD if pin == enable_focus else FOAM)
                    center(c, i + 1, cap.center, 15, WHITE)
                    c.targets.append((cap, partial(g.toggle, pin)))
                if enable_focus == pin:
                    pg.draw.rect(c.screen, GOLD, rect.inflate(6, 6), 2, border_radius=4)
            else:
                center(c, label, rect.center, 16, GOLD if ink == GOLD else MINT if value else MUTED)
        if playing and not g.bits and "switch" in g.keys:
            switch_control.draw(g, switch_control.METER if g.tips is not None else switch_control.LOGIC)
        elif not g.bits:
            c.text("Add a button to send 0 or 1.", 954, 609, 15, FOAM)
        y = 673 if keys else 657
        if warning:
            advice = "Check the marked wire first." if g.wire_marker else "Check the highlighted pin first."
            c.text(advice, 954, y, 15, GOLD)
        elif isinstance(lights, Caution):
            center(c, "Check the wiring first.", (1101, y + 9), 19, GOLD)
        elif unsafe_enable:
            board_text.show(c, (954, y, 294, 22), "Check the LED resistor first.", GOLD, 19)
        elif enable_focus:
            action = f"Press {keys.index(enable_focus) + 1} or click" if enable_focus in keys else "Click"
            c.text(f"{action} {enable_focus} to enable NOT.", 954, y, 15, GOLD)
        elif "switch" in g.keys and g.switch_pause:
            center(c, g.switch_pause, (1101, y + 9), 15, GOLD)
        elif "switch" in g.keys:
            state = "open" if g.switch_open else "closed"
            page = g.pins["S1"][1] + 1
            note = f"Switch {state} on B{page}."
            if playing:
                note += " Click it to flip."
            center(c, note, (1101, y + 9), 15, FOAM)
        elif c.wire_keys:
            c.text("Numbers choose a wire color.", 954, y, 15, FOAM)
    if playing:
        g.draw_check_button(RUN, "Run circuit")
    else:
        c.button(RUN, flow_action(c), g.resolve_check, SUN, INK)


def visible_outputs(g):
    return g.truth_outputs[TRUTH_COLS * g.output_page : TRUTH_COLS * (g.output_page + 1)]


def inverter_table(g):
    """Keep both page arrows under the pointer when the NOT column scrolls away."""
    return any(row.not_volts for row in g.samples)


def truth_layout(g):
    """Share the table bounds with the page turn, excluding the meter and arrows."""
    rows = g.samples[TRUTH_ROWS * g.row_page : TRUTH_ROWS * (g.row_page + 1)]
    illustrate = inverter_table(g)
    pitch = 30 if len(rows) == TRUTH_ROWS else 54 if illustrate else 43
    height = 239 + len(rows) * pitch + (48 if illustrate else 0)
    top = (784 - height) // 2
    return rows, pitch, pg.Rect(166, top, 948, height)


def truth_page(g):
    rows, pitch, panel = truth_layout(g)
    return pg.Rect(194, panel.top + 105, 892, 54 + len(rows) * pitch)


def draw_truth_table(g):
    """Compare placed inputs across every combination and try a row on the board."""
    c = g.c
    c.targets.clear()
    outputs = g.truth_outputs
    page = g.output_page
    visible = visible_outputs(g)
    illustrate = inverter_table(g)
    measuring = g.tips and len(g.tips) == 2
    rows, pitch, panel = truth_layout(g)
    top, height = panel.top, panel.height
    c.menu.panel(c, "truth", panel, MINT, (3, 13, 28, 192))
    c.box(panel.move(0, 6), DEEP)
    c.box(panel, SEA, EDGE)
    c.box((166, top, 948, 5), MINT)
    c.text("TRUTH TABLE", 195, top + 27, 21, SUN, True)
    c.button((915, top + 18, 170, 38), "Back to board [Esc]", g.back)
    if measuring:
        for h, x, label, color in zip(g.tips, (461, 669), ("Red", "Black"), (RED, FOAM), strict=True):
            name = local_pin(g.pins, h) or board.address(h)
            if illustrate:
                board_text.show(c, (x, top + 20, 204, 36), f"{label}  {name}", color, 21)
            else:
                c.text(f"{label}   {name}", x, top + 29, 16, color)
    help_text = "Up or Down selects a row. Enter or click to try it."
    if len(outputs) > TRUTH_COLS:
        help_text += " Left or Right changes pins."
    if illustrate:
        board_text.show(c, (195, top + 59, 662 if "SW" in g.truth_inputs else 888, 38), help_text, WHITE, 21)
    else:
        c.text(help_text, 195, top + 66, 16, WHITE)
    if "SW" in g.truth_inputs:
        c.text("SW   0 = open   1 = closed", 866, top + 66, 16, FOAM)
    c.box((194, top + 105, 892, 52), DEEP)
    heading = 19 if illustrate else 14
    value_size = 22 if illustrate else 17
    if not g.control_roles:
        center(c, "CONTROLS", (338, top + 119), heading, FOAM)
    buttons = [338 + (2 * i - len(g.truth_inputs) + 1) * 20 for i in range(len(g.truth_inputs))]
    for x, pin in zip(buttons, g.truth_inputs, strict=True):
        if pin in g.control_roles:
            center(c, g.control_roles[pin], (x, top + 119), heading, FOAM)
        center(c, pin, (x, top + 142), 15, WHITE, True)
    half = 214 if measuring else 226
    columns = [443 + (2 * i + 1) * half // len(visible) for i in range(len(visible))]
    for x, (pin, name) in zip(columns, visible):
        center(c, name, (x, top + 119), heading, FOAM)
        center(c, pin, (x, top + 142), 15, WHITE, True)
    count_x = 910 if measuring else 986
    center(c, "Lit" if measuring else "Total LEDs on", (count_x, top + 132), 16, FOAM)
    if measuring:
        center(c, "METER", (1015, top + 119), heading, FOAM)
        center(c, "Red − Black", (1015, top + 142), 19 if illustrate else 15, WHITE)
    for i, row in enumerate(rows):
        rect = pg.Rect(194, top + 159 + i * pitch, 892, pitch - 2)
        index = g.row_page * TRUTH_ROWS + i
        y = rect.centery
        active = row.inputs == g.live_inputs
        c.box(rect, "#155756" if active else TILE if i % 2 else "#163c54")
        if active:
            c.text("Live", 201, y - 9, 14, MINT)
        elif g.circuit.held_enable and row.inputs == g.circuit.held_enable.row:
            c.text("Enable", 201, y - 9, 14, MINT)
        if g.truth_index == index:
            pg.draw.rect(c.screen, RED if row.short else GOLD, rect, 2)
            mark = round(c.menu.slide(c, "truth-row", y))
            c.box((181, mark - 10, 6, 20), RED if row.short else GOLD)
            if row.short and g.short_attempt_at is not None and not c.reduced_motion:
                remaining = 1 - ease(c.animation_time - g.short_attempt_at, .22)
                if remaining:
                    offset = 4 + round(22 * (1 - remaining))
                    width = 2 + round(13 * remaining)
                    c.box((rect.left + offset, y - 3, width, 6), RED)
                    c.box((rect.right - offset - width, y - 3, width, 6), RED)
        elif rect.collidepoint(g.pointer):
            pg.draw.rect(c.screen, RED if row.short else WHITE, rect, 1)
        c.targets.append((rect, partial(g.apply_sample, index)))
        for x, value in zip(buttons, row.inputs, strict=True):
            center(c, value, (x, y), value_size, SUN if value == "1" else MUTED)
        if row.short:
            center(c, "Short circuit in this setting. Choose another row.", (752, y), 16, RED)
            continue
        for x, (pin, name) in zip(columns, visible):
            if pin in row.unprotected:
                center(c, "Unsafe", (x, y), 15, RED)
            elif name == "LED":
                on = pin in row.lit
                center(c, "On" if on else "Off", (x, y), 16, SUN if on else MUTED)
            elif pin in row.disabled:
                center(c, "Off", (x, y), 22, FOAM)
            elif pin in row.enabled:
                c.box((x - 20, y - 12, 40, 24), ENABLED, DEEP)
                center(c, row.levels.get(pin, "?"), (x, y), 22, INK)
            else:
                bit = row.levels.get(pin, "?")
                center(c, bit, (x, y), value_size, GOLD if bit == 1 else RED if bit == "?" else MUTED)
        if row.unprotected:
            warning = "Unsafe" if measuring else "Add resistor at " + min(row.unprotected)
            center(c, warning, (count_x, y), 15, RED)
        else:
            center(c, len(row.lit), (count_x, y), 17, MINT if row.lit else MUTED)
        if row.reading:
            color = GOLD if row.reading == "FLOAT" else WHITE
            if illustrate:
                board_text.show(c, (943, y - 12, 140, 25), row.reading, color, 22, centered=True)
            else:
                center(c, row.reading, (1015, y), 16, color)
    y = top + height - 38
    unknown = any(
        pin not in row.levels and pin not in row.disabled
        for pin, name in visible if name != "LED" for row in rows if not row.short
    )
    current = g.samples[g.truth_index]
    example = truth_gate.select(current, visible) if illustrate else None
    if example:
        truth_gate.draw(c, y - 60, example)
    note_color = FOAM
    if current.short:
        note = "This setting would join the supplies. It cannot be applied."
        if g.short_attempt_at is not None:
            note = "Short blocked. This setting would join the supplies."
            note_color = RED
    elif current.unprotected:
        note = "Add a series resistor at " + min(current.unprotected) + " to protect the LED."
    elif ((hold := g.circuit.held_enable) and current.inputs == hold.row
          and (not example or example.pin == hold.output)):
        note = f"{hold.source} sends 0 to EN. This enables NOT and makes {hold.output} send {current.levels[hold.output]}."
    elif example:
        note = example.caption
    elif g.circuit.unpowered_buttons:
        note = "A held button needs power before it can send a signal."
    elif not outputs:
        note = "Add a logic gate or LED to see what these buttons control."
    elif unknown:
        note = "? means unknown. Check power, inputs and EN."
    elif measuring:
        note = "FLOAT means no reference. ≈ marks an LED estimate."
    else:
        note = "Logic outputs use 0 for low and 1 for high." if any(m.op for m in g.level.modules) else ""
    row_pages = (len(g.samples) + TRUTH_ROWS - 1) // TRUTH_ROWS
    if illustrate and not example:
        board_text.show(c, (195, y - 86, 888, 56), note, note_color, 24, rows=2, centered=True)
    elif illustrate:
        width = 397 if row_pages > 1 else 620 if len(outputs) > TRUTH_COLS else 888
        board_text.show(c, (195, y - 26, width, 53), note, note_color, 23, rows=2, centered=True)
    else:
        wrap(c, note, (195, y - 18, 397 if row_pages > 1 else 625, 43), 15, note_color, 2)
    if row_pages > 1:
        center(c, f"Rows {g.row_page + 1} / {row_pages}", (703, y), 15, WHITE)
        for x, step, label in ((604, -1, "<"), (755, 1, ">")):
            c.button(
                (x, y - 17, 40, 34), label,
                partial(g.select_sample, g.truth_index + step * TRUTH_ROWS),
            )
    if len(outputs) > TRUTH_COLS:
        pages = (len(outputs) + TRUTH_COLS - 1) // TRUTH_COLS
        center(c, f"Pins {page + 1} / {pages}", (958, y), 16, WHITE)
        for x, step, label in ((828, -1, "<"), (1036, 1, ">")):
            c.button((x, y - 17, 50, 34), label, partial(g.turn_outputs, step))
