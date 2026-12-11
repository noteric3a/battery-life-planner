"""Reusable parts and live inputs for the Signal Island sandbox."""

from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, MUTED, RED, TILE, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, wrap
from battery_quest.island.island_parts import pixel_part
from battery_quest.sandbox.sandbox_circuit import BUTTONS, CATALOG, next_id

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
RUN = pg.Rect(940, 714, 322, 54)
PROBE_LED = pg.Rect(954, 649, 294, 35)
PROBE_WITH_INPUTS = pg.Rect(954, 502, 294, 34)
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
    "not": "NOT flips one input. A 0 becomes 1 and a 1 becomes 0.",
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


def button_rect(i):
    """Locate the indexed input control below the parts library."""
    return pg.Rect(954 + i * 75, 602, 69, 35)


def draw_library(g):
    """Render draggable components, input controls and the run or skip action."""
    c = g.c
    playing = g.mode != "flow"
    c.box((940, 16, 322, 527), SEA, EDGE)
    c.text("Parts library", 954, 28, 15, MINT, True)
    if playing:
        c.button(DATASHEETS, "Datasheets", g.open_sheet, FOAM, INK)
    else:
        center(c, f"{len(g.keys)} placed", (1204, 38), 15, FOAM)
    instruction = "Drag to place · Right-click for info" if playing else "Wiring paused during playback."
    c.text(instruction, 954, 58, 15, FOAM)
    c.text("Logic gates", 954, 291, 15, FOAM)
    c.box((1048, 301, 107 if playing else 200, 1), EDGE)
    if playing:
        center(c, f"{len(g.keys)} placed", (1204, 301), 15, FOAM)
    focus = g.pending if playing else None
    for key, part in CATALOG.items():
        rect = card(key)
        selected = playing and key == g.pending
        hover = playing and rect.collidepoint(g.pointer)
        if hover:
            focus = key
        full = next_id(g.keys, g.ids, key) is None
        fill = DEEP if full else "#195052" if selected else TILE
        c.box(rect, fill, EDGE)
        if selected or hover:
            pg.draw.rect(c.screen, GOLD if selected else MINT, rect, 2)
        image = pixel_part(part)
        c.screen.blit(image, image.get_rect(center=(rect.x + 30, rect.centery)))
        label = {"switch": "Switch", "r1000": "1 kΩ", "button": "Button"}.get(key, part.label)
        c.text(label, rect.x + 60, rect.y + 9, 14, MUTED if full else WHITE, width=81)
        if key == "button":
            c.text(f"{len(g.bits)} / {len(BUTTONS)} placed", 1140, rect.y + 9, 14, FOAM)
        if full:
            pg.draw.lines(
                c.screen,
                MINT,
                False,
                [
                    (rect.right - 16, rect.y + 7),
                    (rect.right - 13, rect.y + 10),
                    (rect.right - 7, rect.y + 4),
                ],
                2,
            )
        if playing:
            c.targets.append((rect, partial(g.add_part, key)))

    c.box((954, 448, 294, 1), EDGE)
    warning = playing and g.alert and g.indication
    hint = None if warning else g.circuit.led_hint
    unpowered = g.circuit.unpowered_buttons
    power_fault = unpowered and g.circuit.fault_hole == g.pins[unpowered[0].power]
    gate_fault = any(g.circuit.fault_hole == g.pins[pin] for pin, _ in g.circuit.gate_supply_faults.values())
    has_inputs = bool(g.bits) or "switch" in g.keys
    assist = playing and hint and g.indication and g.tips is None
    if not playing:
        title, note = "Following the wires", "Gold follows current and logic 1. Logic 0 stays still."
    elif focus:
        title = "Ready to place" if focus == g.pending else "How it works"
        if next_id(g.keys, g.ids, focus) is None:
            title = "Already placed" if focus == "switch" else "Part limit reached"
        note = NOTES[focus]
    elif power_fault:
        title, note = "Power the button", g.circuit.error
    elif gate_fault:
        title, note = "Power the gate", g.circuit.error
    elif warning:
        title = "Wiring check"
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
    elif g.moving_tip is not None:
        color, fixed = ("red", "black") if g.moving_tip == 0 else ("black", "red")
        title = f"Move {color}"
        note = (
            f"Click a new hole. The {fixed} probe stays put. Press Esc to keep both probes where they are."
        )
    elif hint:
        title, note = "Why is it dark?", hint.reason
    elif g.tips is not None:
        title = "Probe voltage"
        note = "Read red minus black. Swap the tips to reverse the sign. Press Esc to wire again."
        if divider := g.circuit.measured_divider(g.tips):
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
    elif len(g.keys) > 2 and all(CATALOG[key].ohms for key in g.keys):
        title = "Compare voltages"
        note = "Try Probe V across a resistor. When both ends are at the same voltage, no current flows through it."
    elif g.keys and all(CATALOG[key].ohms for key in g.keys):
        title = "Try a divider"
        note = "Join two resistors in series across the rails. Use Probe V to compare their midpoint with ground."
    elif any(CATALOG[k].op for k in g.keys):
        title = "Gate pins"
        note = "Power each gate from the red and blue rails. X and Y control the result at O."
    elif "switch" in g.keys:
        title = "Try a switch"
        note = "Put the switch in series with a light. Click the switch to turn the light off."
    else:
        title, note = (
            "Light an LED",
            "Connect top + to a resistor, then to the LED’s A pin. Wire K to top −.",
        )
    c.text(title, 954, 456, 15, SUN, True)
    wrap(c, note, (954, 480, 294, 59), 15, WHITE, 2)

    c.box((940, 554, 322, 145), SEA, EDGE)
    experiment = g.circuit.divider_experiment() if playing else None
    series = playing and hint and hint.count > 1
    if series:
        experiment = "Add the voltage drops of all LEDs in the path. The middle pins have no fixed voltage while the lights are off."
    heading = "Live inputs"
    if not has_inputs:
        if assist:
            heading = "Measure this path"
        elif series:
            heading = "LEDs in series"
        elif experiment:
            heading = "Try an LED"
    c.text(heading, 954, 568, 15, MINT, True)
    if playing and g.truth_inputs:
        c.button(TRUTH, "Generate truth table", g.show_truth_table, FOAM, INK)
    if assist and not has_inputs:
        c.text("Attach both probes in one click.", 954, 605, 16, MUTED)
        c.button(PROBE_LED, f"Probe {hint.anode} to {hint.cathode}", partial(g.probe_led, hint), FOAM, INK)
    elif not has_inputs:
        wrap(
            c,
            experiment or "Place a switch to open a path or add buttons to send signals to logic gates.",
            (954, 601, 294, 86),
            16,
            MUTED,
            4,
        )
    else:
        for i, (pin, value) in enumerate(g.bits.items()):
            label = f"{pin}  {value}"
            rect = button_rect(i)
            if playing:
                c.button(
                    rect, label, partial(g.toggle, pin), MINT if value else TILE, INK if value else WHITE
                )
            else:
                center(c, label, rect.center, 16, MINT if value else MUTED)
        if not g.bits:
            c.text("Add a button to send 0 or 1.", 954, 609, 15, FOAM)
        if "switch" in g.keys:
            state = "open" if g.switch_open else "closed"
            page = g.pins["S1"][1] + 1
            note = f"Switch {state} on B{page}."
            if playing:
                note += " Click it to flip."
            center(c, note, (1101, 667), 15, FOAM)
        elif warning:
            c.text("Check the highlighted pin first.", 954, 657, 15, GOLD)
        else:
            c.text("Shift-click on board to hold or release.", 954, 657, 14, FOAM)
    if playing:
        c.button(RUN, "Run circuit   >", g.check, MINT, INK)
    else:
        c.button(RUN, "Skip animation", g.resolve_check, SUN, INK)


def draw_truth_table(g):
    """Compare placed inputs across every combination and try a row on the board."""
    c = g.c
    c.targets.clear()
    shade = pg.Surface(c.screen.get_size(), pg.SRCALPHA)
    shade.fill((3, 13, 28, 192))
    c.screen.blit(shade, (0, 0))
    outputs = [(m.pins[-1], m.op) for m in g.level.modules if m.op]
    outputs += [(m.pins[0], "LED") for m in g.level.modules if m.led]
    page = g.output_page
    visible = outputs[6 * page : 6 * page + 6]
    rows = g.samples[TRUTH_ROWS * g.row_page : TRUTH_ROWS * (g.row_page + 1)]
    pitch = 30 if len(rows) == TRUTH_ROWS else 43
    height = 239 + len(rows) * pitch
    top = (784 - height) // 2
    c.box((166, top + 6, 948, height), DEEP)
    c.box((166, top, 948, height), SEA, EDGE)
    c.box((166, top, 948, 5), MINT)
    c.text("TRUTH TABLE", 195, top + 27, 21, SUN, True)
    c.button((915, top + 18, 170, 38), "Back to board", g.back)
    c.text("Pick a row to try its inputs. The highlighted row matches the board.", 195, top + 65, 17, WHITE)
    live = "".join(str(value) for value in g.bits.values())
    if "SW" in g.truth_inputs:
        live += str(int(not g.switch_open))
        c.text("SW 0 = open    SW 1 = closed", 643, top + 30, 16, FOAM)
    c.box((194, top + 105, 892, 52), DEEP)
    center(c, "INPUTS", (319, top + 119), 14, FOAM)
    buttons = [310 + (2 * i - len(g.truth_inputs) + 1) * 22 for i in range(len(g.truth_inputs))]
    for x, pin in zip(buttons, g.truth_inputs, strict=True):
        center(c, pin, (x, top + 142), 15, WHITE, True)
    columns = [410 + (2 * i + 1) * 238 // len(visible) for i in range(len(visible))]
    for x, (pin, name) in zip(columns, visible):
        center(c, name, (x, top + 119), 14, FOAM)
        center(c, pin, (x, top + 142), 15, WHITE, True)
    center(c, "Total LEDs on", (986, top + 132), 16, FOAM)
    for i, row in enumerate(rows):
        rect = pg.Rect(194, top + 159 + i * pitch, 892, pitch - 2)
        y = rect.centery
        active = row.inputs == live
        c.box(rect, "#155756" if active else TILE if i % 2 else "#163c54")
        if active:
            c.text("Live", 201, y - 9, 14, MINT)
        if rect.collidepoint(g.pointer) and not row.short:
            pg.draw.rect(c.screen, WHITE, rect, 1)
        if not row.short:
            c.targets.append((rect, partial(g.apply_sample, row)))
        for x, value in zip(buttons, row.inputs, strict=True):
            center(c, value, (x, y), 17, SUN if value == "1" else MUTED)
        if row.short:
            center(c, "Short circuit in this setting", (735, y), 16, RED)
            continue
        for x, (pin, name) in zip(columns, visible):
            if pin in row.unprotected:
                center(c, "Unsafe", (x, y), 15, RED)
            elif name == "LED":
                on = pin in row.lit
                center(c, "On" if on else "Off", (x, y), 16, SUN if on else MUTED)
            else:
                bit = row.levels.get(pin, "?")
                center(c, bit, (x, y), 17, GOLD if bit == 1 else RED if bit == "?" else MUTED)
        if row.unprotected:
            center(c, "Add resistor at " + min(row.unprotected), (986, y), 15, RED)
        else:
            center(c, len(row.lit), (986, y), 17, MINT if row.lit else MUTED)
    y = top + height - 38
    if not outputs:
        note = "Add a logic gate or LED to see what these buttons control."
    elif any(pin not in row.levels for pin, name in visible if name != "LED" for row in rows if not row.short):
        note = "? means an unknown output. Check for loose inputs or loops."
    else:
        note = "Logic outputs use 0 for low and 1 for high." if any(m.op for m in g.level.modules) else ""
    row_pages = (len(g.samples) + TRUTH_ROWS - 1) // TRUTH_ROWS
    c.text(note, 195, y - 10, 15, FOAM, width=397 if row_pages > 1 else 625)
    if row_pages > 1:
        center(c, f"Rows {g.row_page + 1} / {row_pages}", (703, y), 15, WHITE)
        for x, step, label in ((604, -1, "<"), (755, 1, ">")):
            c.button(
                (x, y - 17, 40, 34), label,
                partial(setattr, g, "row_page", (g.row_page + step) % row_pages),
            )
    if len(outputs) > 6:
        pages = (len(outputs) + 5) // 6
        center(c, f"Pins {page + 1} / {pages}", (958, y), 16, WHITE)
        for x, step, label in ((828, -1, "<"), (1036, 1, ">")):
            c.button((x, y - 17, 50, 34), label, partial(setattr, g, "output_page", (page + step) % pages))
